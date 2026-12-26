"""End-to-end integration tests for Scale L-12 (all 12 modules via core.registry & core.cli)."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from src.core.cli import main as cli_main
from src.core.registry import discover_default_registry
from src.core.types import PipelineStep

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestIntegrationL12(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = discover_default_registry()

    def test_full_twelve_module_platform_workflow(self) -> None:
        # 1. glob_matcher: select changed service config files
        glob_out = self.reg.invoke(
            "glob_matcher",
            {
                "pattern": "services/**/{config,slo}.{yaml,md}",
                "paths": [
                    "services/auth/config.yaml",
                    "services/auth/slo.md",
                    "services/auth/notes.txt",
                    "README.md",
                ],
            },
        )
        self.assertEqual(glob_out["count"], 2)

        # 2. line_diff: compute & verify roundtrip config patch
        diff_out = self.reg.invoke(
            "line_diff",
            {
                "old_lines": ["replicas: 2", "timeout_ms: 500"],
                "new_lines": ["replicas: 4", "timeout_ms: 500", "circuit_breaker: true"],
                "context": 1,
            },
        )
        self.assertTrue(diff_out["roundtrip_ok"])
        self.assertEqual(diff_out["hunk_count"], 1)

        # 3. md_table: parse & validate service SLO table
        md_out = self.reg.invoke(
            "md_table",
            {
                "markdown": (
                    "| Service | Version | P99BudgetMs | Enabled |\n"
                    "| :--- | :---: | ---: | :---: |\n"
                    "| auth | 2.4.1 | 120.5 | true |\n"
                    "| edge | 2.5.0 | 80.0 | true |\n"
                ),
                "schema": {
                    "Service": {"type": "str", "required": True},
                    "Version": {"type": "str", "required": True},
                    "P99BudgetMs": {"type": "float", "required": True},
                    "Enabled": {"type": "bool", "required": True},
                },
            },
        )
        self.assertTrue(md_out["valid"])

        # 4. semver_range: verify highest service version in table matches ^2.0.0
        versions = [row[1] for row in md_out["rows"]]
        sv_out = self.reg.invoke("semver_range", {"versions": versions, "range": "^2.0.0"})
        self.assertEqual(sv_out["max_satisfying"], "2.5.0")

        # 5. dag_topo: order deployment steps
        dag_out = self.reg.invoke(
            "dag_topo",
            {
                "edges": [["auth", "edge"], ["edge", "gateway"]],
                "durations": {"auth": 3.0, "edge": 2.0, "gateway": 1.0},
            },
        )
        self.assertEqual(dag_out["order"], ["auth", "edge", "gateway"])

        # 6. cron_expand: next maintenance window
        cron_out = self.reg.invoke(
            "cron_expand",
            {"expr": "30 4 * * *", "start_iso": "2026-07-01T00:00:00+00:00", "count": 1},
        )
        self.assertEqual(cron_out["occurrences"], ["2026-07-01T04:30:00+00:00"])

        # 7. trie_ranker: rank operator CLI commands
        trie_out = self.reg.invoke(
            "trie_ranker",
            {
                "entries": [["deploy-auth", 5], ["deploy-edge", 8], ["drain-edge", 2]],
                "queries": [{"prefix": "deploy", "k": 2}],
            },
        )
        self.assertEqual(
            trie_out["results"][0]["matches"],
            [["deploy-edge", 8.0], ["deploy-auth", 5.0]],
        )

        # 8. token_bucket: rate-limit probe requests
        tb_out = self.reg.invoke(
            "token_bucket",
            {
                "capacity": 3.0,
                "refill_rate": 1.0,
                "requests": [{"at": 0.0, "cost": 1.0}, {"at": 0.5, "cost": 1.0}],
            },
        )
        self.assertEqual(tb_out["allowed_count"], 2)

        # 9. circuit_breaker: downstream fault -> OPEN -> HALF_OPEN -> CLOSED
        cb_out = self.reg.invoke(
            "circuit_breaker",
            {
                "config": {
                    "failure_threshold": 2,
                    "recovery_timeout": 10.0,
                    "success_threshold": 1,
                },
                "events": [
                    {"at": 0.0, "action": "failure"},
                    {"at": 1.0, "action": "failure"},
                    {"at": 12.0, "action": "success"},
                ],
            },
        )
        self.assertEqual(cb_out["metrics"]["state"], "CLOSED")

        # 10. histogram: aggregate probe latencies
        hist_out = self.reg.invoke(
            "histogram",
            {"values": [12.0, 18.0, 24.0, 30.0, 96.0], "bucket_bounds": [20.0, 50.0, 100.0]},
        )
        self.assertAlmostEqual(hist_out["p50"], 24.0)

        # 11 + 12. Pipeline kv_ttl -> secret_redactor on assembled audit report
        audit_payload = {
            "selected_files": glob_out["matched"],
            "release": sv_out["max_satisfying"],
            "window": cron_out["occurrences"][0],
            "deploy_order": dag_out["order"],
            "top_cmd": trie_out["results"][0]["matches"][0][0],
            "p50_ms": hist_out["p50"],
            "breaker_state": cb_out["metrics"]["state"],
            "contact": "oncall@platform.example.org",
            "access_token": "tok_sensitive_audit_9999",
        }
        pipe = self.reg.run_pipeline(
            [
                PipelineStep(
                    module="kv_ttl",
                    payload={
                        "capacity": 4,
                        "default_ttl": 120.0,
                        "ops": [
                            {"op": "set", "key": "report", "value": audit_payload},
                            {"op": "get", "key": "report"},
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
        self.assertEqual(red["redacted"]["contact"], "[REDACTED:EMAIL]")
        self.assertEqual(red["redacted"]["access_token"], "[REDACTED:FIELD]")
        self.assertEqual(red["total"], 2)

    def test_cli_end_to_end_pipeline_subprocess(self) -> None:
        # Exercise src.core.cli directly in-process and as real subprocess
        spec = [
            {
                "module": "semver_range",
                "payload": {"versions": ["1.0.0", "1.4.2", "2.0.0"], "range": "^1.0.0"},
            },
            {
                "module": "secret_redactor",
                "payload": {},
                "bind_from_prev": {"record": "matched"},
            },
        ]
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["pipeline", "--spec", json.dumps(spec)])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["outputs"][0]["max_satisfying"], "1.4.2")

        proc = subprocess.run(
            [sys.executable, "-m", "src.core.cli", "list", "--json"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listed = json.loads(proc.stdout)
        self.assertEqual(listed["count"], 12)


if __name__ == "__main__":
    unittest.main()
