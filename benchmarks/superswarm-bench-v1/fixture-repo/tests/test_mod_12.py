"""Unit tests for Module 12: Circuit Breaker State Machine."""

from __future__ import annotations

import unittest

from src.modules.mod_12_circuit_breaker import (
    CLOSED,
    HALF_OPEN,
    OPEN,
    CircuitBreaker,
    CircuitOpenError,
    run_task,
)


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, dt: float) -> None:
        self.now += dt


class TestMod12CircuitBreaker(unittest.TestCase):
    def test_invalid_config_raises(self) -> None:
        with self.assertRaises(ValueError):
            CircuitBreaker(failure_threshold=0)
        with self.assertRaises(ValueError):
            CircuitBreaker(window_seconds=0)
        with self.assertRaises(ValueError):
            CircuitBreaker(recovery_timeout=-1)
        with self.assertRaises(ValueError):
            CircuitBreaker(success_threshold=0)
        with self.assertRaises(ValueError):
            CircuitBreaker(half_open_max_calls=0)

    def test_trips_open_after_failures_in_sliding_window(self) -> None:
        clk = FakeClock(0.0)
        cb = CircuitBreaker(failure_threshold=3, window_seconds=10.0, recovery_timeout=5.0, clock=clk)
        self.assertEqual(cb.state, CLOSED)
        cb.record_failure()  # t=0
        clk.advance(4.0)
        cb.record_failure()  # t=4
        self.assertEqual(cb.state, CLOSED)
        clk.advance(4.0)
        cb.record_failure()  # t=8 -> 3 failures in [0, 8] <= 10s -> OPEN!
        self.assertEqual(cb.state, OPEN)
        self.assertFalse(cb.allow_request())
        self.assertEqual(cb.metrics()["rejected_calls"], 1)
        self.assertEqual(cb.metrics()["transitions"], 1)

    def test_old_failures_expire_outside_sliding_window(self) -> None:
        clk = FakeClock(0.0)
        cb = CircuitBreaker(failure_threshold=3, window_seconds=10.0, clock=clk)
        cb.record_failure()  # t=0
        clk.advance(6.0)
        cb.record_failure()  # t=6
        clk.advance(5.0)     # t=11 -> failure at t=0 is strictly < 1.0 -> expired!
        cb.record_failure()  # t=11 -> only 2 recent failures (t=6, t=11)
        self.assertEqual(cb.state, CLOSED)
        self.assertEqual(cb.metrics()["recent_failures"], 2)

    def test_open_to_half_open_to_closed_recovery(self) -> None:
        clk = FakeClock(0.0)
        cb = CircuitBreaker(
            failure_threshold=2,
            window_seconds=30.0,
            recovery_timeout=15.0,
            success_threshold=2,
            half_open_max_calls=1,
            clock=clk,
        )
        cb.record_failure()
        cb.record_failure()
        self.assertEqual(cb.state, OPEN)

        clk.advance(14.9)
        self.assertEqual(cb.state, OPEN)
        clk.advance(0.1)  # t=15.0 -> HALF_OPEN
        self.assertEqual(cb.state, HALF_OPEN)

        # Only 1 concurrent probe allowed in HALF_OPEN
        self.assertTrue(cb.allow_request())
        self.assertFalse(cb.allow_request())
        self.assertEqual(cb.metrics()["rejected_calls"], 1)

        cb.record_success()  # 1/2 -> still HALF_OPEN
        self.assertEqual(cb.state, HALF_OPEN)
        self.assertTrue(cb.allow_request())
        cb.record_success()  # 2/2 -> CLOSED!
        self.assertEqual(cb.state, CLOSED)
        m = cb.metrics()
        self.assertEqual(m["recent_failures"], 0)
        self.assertEqual(m["transitions"], 3)  # CLOSED->OPEN->HALF_OPEN->CLOSED

    def test_half_open_failure_immediately_reopens_and_resets_timer(self) -> None:
        clk = FakeClock(0.0)
        cb = CircuitBreaker(
            failure_threshold=1,
            recovery_timeout=10.0,
            success_threshold=2,
            clock=clk,
        )
        cb.record_failure()  # OPEN at t=0
        clk.advance(10.0)    # HALF_OPEN at t=10
        self.assertTrue(cb.allow_request())
        cb.record_success()  # 1/2
        self.assertTrue(cb.allow_request())
        cb.record_failure()  # immediately OPEN at t=10!
        self.assertEqual(cb.state, OPEN)
        clk.advance(5.0)     # t=15 -> still OPEN (needs t=20)
        self.assertEqual(cb.state, OPEN)
        clk.advance(5.0)     # t=20 -> HALF_OPEN again, successes reset to 0
        self.assertEqual(cb.state, HALF_OPEN)
        self.assertEqual(cb.metrics()["half_open_successes"], 0)

    def test_call_wrapper_executes_reraises_and_blocks_when_open(self) -> None:
        clk = FakeClock(0.0)
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=10.0, clock=clk)
        self.assertEqual(cb.call(lambda x, y=1: x + y, 4, y=3), 7)

        def boom() -> None:
            raise RuntimeError("downstream 503")

        with self.assertRaises(RuntimeError):
            cb.call(boom)
        with self.assertRaises(RuntimeError):
            cb.call(boom)
        self.assertEqual(cb.state, OPEN)

        with self.assertRaises(CircuitOpenError):
            cb.call(lambda: "should not run")

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "config": {
                    "failure_threshold": 2,
                    "window_seconds": 60.0,
                    "recovery_timeout": 10.0,
                    "success_threshold": 1,
                },
                "events": [
                    {"at": 0.0, "action": "failure"},
                    {"at": 1.0, "action": "failure"},
                    {"at": 2.0, "action": "success"},
                    {"at": 11.0, "action": "check"},
                    {"at": 11.0, "action": "success"},
                ],
            }
        )
        self.assertEqual(out["trace"][1]["state_after"], OPEN)
        self.assertFalse(out["trace"][2]["allowed"])
        self.assertEqual(out["trace"][3]["state_after"], HALF_OPEN)
        self.assertTrue(out["trace"][4]["allowed"])
        self.assertEqual(out["trace"][4]["state_after"], CLOSED)
        self.assertEqual(out["metrics"]["rejected_calls"], 1)


if __name__ == "__main__":
    unittest.main()
