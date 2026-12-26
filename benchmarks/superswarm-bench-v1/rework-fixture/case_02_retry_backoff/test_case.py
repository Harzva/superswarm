"""Tests for Rework Case 02: HTTP Retry Scheduler & Clock Unit Drift."""

from __future__ import annotations

import unittest

from repo.clock_utils import deterministic_jitter
from repo.retry_policy import compute_retry_delay_ms


class TestCase02RetryBackoff(unittest.TestCase):
    def test_non_retryable_status_returns_none(self) -> None:
        self.assertIsNone(compute_retry_delay_ms(400, 0))
        self.assertIsNone(compute_retry_delay_ms(404, 1, retry_after="5"))

    def test_retry_after_delta_seconds_uses_milliseconds_not_1000x(self) -> None:
        delay = compute_retry_delay_ms(429, 0, retry_after="2", max_delay_ms=5000)
        self.assertEqual(delay, 2000)

    def test_retry_after_http_date_and_max_cap(self) -> None:
        # Wed, 21 Oct 2026 07:28:00 GMT -> epoch 1792567680000 ms
        # now = target - 3500 ms -> delay = 3500 ms
        target_ms = 1792567680000
        delay = compute_retry_delay_ms(
            429,
            0,
            retry_after="Wed, 21 Oct 2026 07:28:00 GMT",
            now_epoch_ms=target_ms - 3500,
            max_delay_ms=5000,
        )
        self.assertEqual(delay, 3500)

        # Capped at max_delay_ms when Retry-After exceeds max
        capped = compute_retry_delay_ms(429, 0, retry_after="120", max_delay_ms=5000)
        self.assertEqual(capped, 5000)

    def test_exponential_backoff_with_signed_jitter_and_bounds(self) -> None:
        # attempt=2, base=200 -> raw=800; jitter is signed offset in [-200, +200]
        expected_offset = deterministic_jitter(2, 800, seed="svc-a")
        delay = compute_retry_delay_ms(
            503, 2, base_delay_ms=200, min_delay_ms=50, max_delay_ms=5000, seed="svc-a"
        )
        self.assertEqual(delay, 800 + expected_offset)
        self.assertGreaterEqual(delay, 600)
        self.assertLessEqual(delay, 1000)

    def test_high_attempt_clamps_within_min_and_max_delay(self) -> None:
        delay_hi = compute_retry_delay_ms(
            502, 10, base_delay_ms=200, min_delay_ms=50, max_delay_ms=1000, seed="cap"
        )
        self.assertIsNotNone(delay_hi)
        self.assertGreaterEqual(delay_hi, 750)
        self.assertLessEqual(delay_hi, 1000)

        # Very small base with negative jitter must not drop below min_delay_ms
        delay_lo = compute_retry_delay_ms(
            500, 0, base_delay_ms=60, min_delay_ms=55, max_delay_ms=1000, seed="neg"
        )
        self.assertGreaterEqual(delay_lo, 55)


if __name__ == "__main__":
    unittest.main()
