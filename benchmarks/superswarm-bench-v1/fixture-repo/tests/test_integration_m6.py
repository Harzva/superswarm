"""Cross-module integration tests for Scale M-6 (mod_01..mod_06 via core.registry)."""

from __future__ import annotations

import unittest

from src.core.registry import discover_default_registry
from src.core.types import PipelineStep


class TestIntegrationM6(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = discover_default_registry()

    def test_release_orchestration_pipeline_across_six_modules(self) -> None:
        # 1. Plan DAG waves with dag_topo
        dag_out = self.reg.invoke(
            "dag_topo",
            {
                "nodes": ["lint", "build", "migrate", "deploy", "notify"],
                "edges": [
                    ["lint", "build"],
                    ["build", "migrate"],
                    ["migrate", "deploy"],
                    ["deploy", "notify"],
                ],
                "durations": {"lint": 2, "build": 5, "migrate": 3, "deploy": 4, "notify": 1},
            },
        )
        self.assertTrue(dag_out["acyclic"])
        self.assertEqual(dag_out["order"], ["lint", "build", "migrate", "deploy", "notify"])
        self.assertAlmostEqual(dag_out["critical_duration"], 15.0)

        # 2. Pick max compatible release version with semver_range
        ver_out = self.reg.invoke(
            "semver_range",
            {
                "versions": ["1.9.0", "2.0.0-rc.1", "2.1.4", "2.3.1", "3.0.0"],
                "range": "^2.0.0",
            },
        )
        self.assertEqual(ver_out["max_satisfying"], "2.3.1")

        # 3. Compute next 2 maintenance rollout timestamps with cron_expand
        cron_out = self.reg.invoke(
            "cron_expand",
            {
                "expr": "0 3 * * 1,4",
                "start_iso": "2026-06-01T00:00:00+00:00",
                "count": 2,
            },
        )
        self.assertEqual(len(cron_out["occurrences"]), 2)
        self.assertEqual(cron_out["occurrences"][0], "2026-06-01T03:00:00+00:00")

        # 4. Gate rollout API burst with token_bucket & cache rollout manifest in kv_ttl
        tb_out = self.reg.invoke(
            "token_bucket",
            {
                "capacity": 2.0,
                "refill_rate": 0.5,
                "requests": [
                    {"at": 0.0, "cost": 1.0},
                    {"at": 0.0, "cost": 1.0},
                    {"at": 0.0, "cost": 1.0},
                ],
            },
        )
        self.assertEqual(tb_out["allowed_count"], 2)
        self.assertEqual(tb_out["denied_count"], 1)

        # 5. Chain kv_ttl -> secret_redactor via registry.run_pipeline with bind_from_prev
        manifest_record = {
            "release": ver_out["max_satisfying"],
            "next_window": cron_out["occurrences"][0],
            "steps": dag_out["order"],
            "operator": "release-bot@internal.example.com",
            "api_key": "sk-secret_release_token_12345678",
            "note": "Bearer prod_deploy_token_9876543210",
        }
        pipe = self.reg.run_pipeline(
            [
                PipelineStep(
                    module="kv_ttl",
                    payload={
                        "capacity": 4,
                        "default_ttl": 60.0,
                        "ops": [
                            {"op": "set", "key": "active_release", "value": manifest_record},
                            {"op": "get", "key": "active_release"},
                        ],
                    },
                ),
                PipelineStep(
                    module="secret_redactor",
                    payload={},
                    bind_from_prev={"record": "results.1"},
                ),
            ]
        )
        self.assertTrue(pipe.ok, pipe.error)
        red = pipe.outputs[1]
        self.assertEqual(red["redacted"]["release"], "2.3.1")
        self.assertEqual(red["redacted"]["operator"], "[REDACTED:EMAIL]")
        self.assertEqual(red["redacted"]["api_key"], "[REDACTED:FIELD]")
        self.assertEqual(red["redacted"]["note"], "Bearer [REDACTED:BEARER]")
        self.assertEqual(red["total"], 3)


if __name__ == "__main__":
    unittest.main()
