"""Unit tests for Module 02: Token-Bucket Rate Limiter."""

from __future__ import annotations

import math
import unittest

from src.modules.mod_02_token_bucket import TokenBucket, run_task


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, dt: float) -> None:
        self.now += dt


class TestMod02TokenBucket(unittest.TestCase):
    def test_constructor_validation(self) -> None:
        with self.assertRaises(ValueError):
            TokenBucket(0, 1.0)
        with self.assertRaises(ValueError):
            TokenBucket(-5, 1.0)
        with self.assertRaises(ValueError):
            TokenBucket(5, -0.1)
        with self.assertRaises(ValueError):
            TokenBucket(5, 1.0, initial_tokens=-1.0)
        with self.assertRaises(ValueError):
            TokenBucket(5, 1.0, initial_tokens=6.0)

    def test_burst_and_steady_refill(self) -> None:
        clk = FakeClock(10.0)
        tb = TokenBucket(capacity=5.0, refill_rate=2.0, clock=clk)
        self.assertAlmostEqual(tb.tokens(), 5.0)
        self.assertTrue(tb.consume(3.0))
        self.assertAlmostEqual(tb.tokens(), 2.0)
        self.assertFalse(tb.consume(3.0))
        self.assertAlmostEqual(tb.tokens(), 2.0)  # failed consume does not deduct
        clk.advance(0.5)  # +1.0 token -> 3.0
        self.assertTrue(tb.consume(3.0))
        self.assertAlmostEqual(tb.tokens(), 0.0)

    def test_refill_caps_at_capacity(self) -> None:
        clk = FakeClock()
        tb = TokenBucket(capacity=4.0, refill_rate=10.0, initial_tokens=1.0, clock=clk)
        clk.advance(100.0)
        self.assertAlmostEqual(tb.tokens(), 4.0)

    def test_backward_clock_jump_ignored(self) -> None:
        clk = FakeClock(50.0)
        tb = TokenBucket(capacity=10.0, refill_rate=2.0, initial_tokens=4.0, clock=clk)
        clk.advance(1.0)  # t=51 -> 6.0 tokens
        self.assertAlmostEqual(tb.tokens(), 6.0)
        clk.now = 40.0  # backward jump
        self.assertAlmostEqual(tb.tokens(), 6.0)
        clk.now = 52.0  # only +1s past last_ts=51 -> +2 tokens => 8.0
        self.assertAlmostEqual(tb.tokens(), 8.0)

    def test_wait_time_calculations(self) -> None:
        clk = FakeClock()
        tb = TokenBucket(capacity=10.0, refill_rate=4.0, initial_tokens=2.0, clock=clk)
        self.assertAlmostEqual(tb.wait_time(2.0), 0.0)
        self.assertAlmostEqual(tb.wait_time(6.0), 1.0)
        with self.assertRaises(ValueError):
            tb.wait_time(11.0)
        with self.assertRaises(ValueError):
            tb.wait_time(-1.0)

    def test_zero_refill_rate_behavior(self) -> None:
        clk = FakeClock()
        tb = TokenBucket(capacity=3.0, refill_rate=0.0, initial_tokens=2.0, clock=clk)
        self.assertTrue(tb.consume(2.0))
        self.assertFalse(tb.consume(1.0))
        self.assertTrue(math.isinf(tb.wait_time(1.0)))
        allowed, wait = tb.consume_or_wait(1.0)
        self.assertFalse(allowed)
        self.assertTrue(math.isinf(wait))

    def test_cost_zero_and_cost_exceeds_capacity(self) -> None:
        clk = FakeClock()
        tb = TokenBucket(capacity=3.0, refill_rate=1.0, initial_tokens=0.0, clock=clk)
        self.assertTrue(tb.consume(0.0))
        self.assertFalse(tb.consume(5.0))
        allowed, wait = tb.consume_or_wait(5.0)
        self.assertFalse(allowed)
        self.assertTrue(math.isinf(wait))
        with self.assertRaises(ValueError):
            tb.consume(-0.5)

    def test_fractional_float_precision_boundary(self) -> None:
        clk = FakeClock()
        tb = TokenBucket(capacity=1.0, refill_rate=0.1, initial_tokens=0.0, clock=clk)
        for _ in range(3):
            clk.advance(1.0)  # 0.1 + 0.1 + 0.1 = 0.30000000000000004 or ~0.3
        self.assertTrue(tb.consume(0.3))
        self.assertGreaterEqual(tb.tokens(), 0.0)

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "capacity": 3.0,
                "refill_rate": 1.0,
                "initial_tokens": 2.0,
                "start_time": 0.0,
                "requests": [
                    {"at": 0.0, "cost": 2.0},
                    {"at": 0.5, "cost": 1.0},
                    {"at": 1.0, "cost": 1.0},
                    {"at": 1.0, "cost": 5.0},
                ],
            }
        )
        self.assertEqual(out["allowed_count"], 2)
        self.assertEqual(out["denied_count"], 2)
        self.assertTrue(out["outcomes"][0]["allowed"])
        self.assertFalse(out["outcomes"][1]["allowed"])
        self.assertAlmostEqual(out["outcomes"][1]["wait_time"], 0.5)
        self.assertTrue(out["outcomes"][2]["allowed"])
        self.assertFalse(out["outcomes"][3]["allowed"])
        self.assertIsNone(out["outcomes"][3]["wait_time"])


if __name__ == "__main__":
    unittest.main()
