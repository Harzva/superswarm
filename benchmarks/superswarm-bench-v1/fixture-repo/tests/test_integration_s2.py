"""Cross-module integration tests for Scale S-2 (mod_01 + mod_02 via core.registry)."""

from __future__ import annotations

import unittest

from src.core.registry import discover_default_registry
from src.core.types import PipelineStep


class TestIntegrationS2(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = discover_default_registry()

    def test_rate_limited_cache_admission_workflow(self) -> None:
        # Step 1: Gate incoming write requests with token_bucket via registry
        tb_out = self.reg.invoke(
            "token_bucket",
            {
                "capacity": 2.0,
                "refill_rate": 1.0,
                "initial_tokens": 2.0,
                "start_time": 0.0,
                "requests": [
                    {"at": 0.0, "cost": 1.0},  # allowed -> write k1
                    {"at": 0.0, "cost": 1.0},  # allowed -> write k2
                    {"at": 0.2, "cost": 1.0},  # denied (only 0.2 tokens)
                    {"at": 1.5, "cost": 1.0},  # allowed -> write k3
                ],
            },
        )
        self.assertEqual(tb_out["allowed_count"], 3)
        self.assertEqual(tb_out["denied_count"], 1)

        # Step 2: Only admitted requests populate the LRU+TTL cache
        ops = []
        last_t = 0.0
        for idx, outcome in enumerate(tb_out["outcomes"]):
            dt = outcome["at"] - last_t
            if dt > 0:
                ops.append({"op": "advance", "dt": dt})
                last_t = outcome["at"]
            if outcome["allowed"]:
                ops.append({"op": "set", "key": f"req_{idx}", "value": outcome["remaining"]})
        ops.append({"op": "get", "key": "req_0"})
        ops.append({"op": "get", "key": "req_2", "default": "DENIED"})

        kv_out = self.reg.invoke(
            "kv_ttl",
            {"capacity": 2, "default_ttl": 5.0, "start_time": 0.0, "ops": ops},
        )
        # req_0 was evicted when req_3 arrived (capacity=2), req_2 was never inserted
        self.assertEqual(kv_out["stats"]["evictions"], 1)
        self.assertEqual(kv_out["keys"], ["req_1", "req_3"])
        self.assertIsNone(kv_out["results"][-2])
        self.assertEqual(kv_out["results"][-1], "DENIED")

    def test_s2_registry_pipeline_binding(self) -> None:
        res = self.reg.run_pipeline(
            [
                PipelineStep(
                    module="token_bucket",
                    payload={
                        "capacity": 3.0,
                        "refill_rate": 1.0,
                        "requests": [{"at": 0.0, "cost": 1.0}, {"at": 0.0, "cost": 2.0}],
                    },
                ),
                PipelineStep(
                    module="kv_ttl",
                    payload={
                        "default_ttl": 10.0,
                        "ops": [
                            {"op": "set", "key": "a", "value": 1},
                            {"op": "set", "key": "b", "value": 2},
                            {"op": "get", "key": "a"},
                        ],
                    },
                    # Bind capacity directly from previous allowed_count (== 2)
                    bind_from_prev={"capacity": "allowed_count"},
                ),
            ]
        )
        self.assertTrue(res.ok, res.error)
        self.assertEqual(res.steps_executed, 2)
        self.assertEqual(res.outputs[1]["stats"]["capacity"], 2)
        self.assertEqual(res.outputs[1]["results"][-1], 1)


if __name__ == "__main__":
    unittest.main()
