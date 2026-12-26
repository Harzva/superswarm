"""Unit tests for Module 07: Streaming Percentile / Quantile Histogram."""

from __future__ import annotations

import math
import unittest

from src.modules.mod_07_histogram import (
    DEFAULT_BUCKET_BOUNDS,
    StreamingHistogram,
    run_task,
)


class TestMod07Histogram(unittest.TestCase):
    def test_invalid_bounds_and_non_finite_observations(self) -> None:
        with self.assertRaises(ValueError):
            StreamingHistogram([10.0, 10.0])
        with self.assertRaises(ValueError):
            StreamingHistogram([20.0, 10.0])
        with self.assertRaises(ValueError):
            StreamingHistogram([1.0, math.inf])
        h = StreamingHistogram()
        with self.assertRaises(ValueError):
            h.observe(float("nan"))
        with self.assertRaises(ValueError):
            h.observe(float("inf"))
        with self.assertRaises(ValueError):
            h.observe(float("-inf"))

    def test_empty_histogram_summary_and_quantile_error(self) -> None:
        h = StreamingHistogram([10.0, 50.0])
        self.assertEqual(h.count(), 0)
        with self.assertRaises(ValueError):
            h.quantile(0.5)
        s = h.summary()
        self.assertEqual(s["count"], 0)
        self.assertIsNone(s["p50"])
        self.assertIsNone(s["mean"])
        self.assertEqual(
            s["buckets"],
            [{"le": 10.0, "count": 0}, {"le": 50.0, "count": 0}, {"le": "+Inf", "count": 0}],
        )

    def test_exact_r7_linear_interpolation_quantiles(self) -> None:
        h = StreamingHistogram()
        # Sorted: [10, 20, 30, 40, 50] -> n=5
        # pos = q * 4: p50 -> idx 2 -> 30; p25 -> idx 1 -> 20; p90 -> 3.6 -> 46.0
        h.observe_many([50.0, 10.0, 40.0, 20.0, 30.0])
        self.assertAlmostEqual(h.quantile(0.0), 10.0)
        self.assertAlmostEqual(h.quantile(0.25), 20.0)
        self.assertAlmostEqual(h.quantile(0.50), 30.0)
        self.assertAlmostEqual(h.quantile(0.90), 46.0)
        self.assertAlmostEqual(h.quantile(0.95), 48.0)
        self.assertAlmostEqual(h.quantile(0.99), 49.6)
        self.assertAlmostEqual(h.quantile(1.0), 50.0)

    def test_invalid_quantile_argument_raises(self) -> None:
        h = StreamingHistogram()
        h.observe(5.0)
        with self.assertRaises(ValueError):
            h.quantile(-0.01)
        with self.assertRaises(ValueError):
            h.quantile(1.01)

    def test_cumulative_buckets_inclusive_boundary(self) -> None:
        h = StreamingHistogram([5.0, 10.0, 20.0])
        h.observe_many([1.0, 5.0, 10.0, 15.0, 25.0])
        b = h.buckets()
        self.assertEqual(
            b,
            [(5.0, 2), (10.0, 3), (20.0, 4), (math.inf, 5)],
        )

    def test_mean_and_population_stddev(self) -> None:
        h = StreamingHistogram([10.0])
        h.observe_many([2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0])
        s = h.summary()
        self.assertAlmostEqual(s["mean"], 5.0)
        self.assertAlmostEqual(s["stddev"], 2.0)
        self.assertAlmostEqual(s["min"], 2.0)
        self.assertAlmostEqual(s["max"], 9.0)

    def test_merge_is_immutable_and_validates_bounds(self) -> None:
        h1 = StreamingHistogram([10.0, 100.0])
        h2 = StreamingHistogram([10.0, 100.0])
        h1.observe_many([5.0, 15.0])
        h2.observe_many([25.0, 120.0])
        merged = h1.merge(h2)
        self.assertEqual(h1.count(), 2)
        self.assertEqual(h2.count(), 2)
        self.assertEqual(merged.count(), 4)
        self.assertAlmostEqual(merged.quantile(0.5), 20.0)
        self.assertEqual(
            merged.buckets(),
            [(10.0, 1), (100.0, 3), (math.inf, 4)],
        )

        h3 = StreamingHistogram([5.0, 100.0])
        with self.assertRaises(ValueError):
            h1.merge(h3)

    def test_single_observation_edge_case(self) -> None:
        h = StreamingHistogram()
        h.observe(42.5)
        s = h.summary()
        self.assertEqual(s["count"], 1)
        self.assertAlmostEqual(s["p50"], 42.5)
        self.assertAlmostEqual(s["p99"], 42.5)
        self.assertAlmostEqual(s["stddev"], 0.0)
        self.assertEqual(len(s["buckets"]), len(DEFAULT_BUCKET_BOUNDS) + 1)

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "values": [12.0, 4.0, 8.0, 16.0],
                "bucket_bounds": [5.0, 10.0, 20.0],
            }
        )
        self.assertEqual(out["count"], 4)
        self.assertAlmostEqual(out["mean"], 10.0)
        self.assertAlmostEqual(out["p50"], 10.0)
        self.assertEqual(
            out["buckets"],
            [
                {"le": 5.0, "count": 1},
                {"le": 10.0, "count": 2},
                {"le": 20.0, "count": 4},
                {"le": "+Inf", "count": 4},
            ],
        )


if __name__ == "__main__":
    unittest.main()
