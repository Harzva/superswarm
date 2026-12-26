"""Unit tests for Module 01: LRU + TTL Key-Value Cache."""

from __future__ import annotations

import unittest

from src.modules.mod_01_kv_ttl import LRUTTLCache, run_task


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, dt: float) -> None:
        self.now += dt


class TestMod01KvTtl(unittest.TestCase):
    def test_invalid_capacity_and_ttl_raise(self) -> None:
        with self.assertRaises(ValueError):
            LRUTTLCache(0)
        with self.assertRaises(ValueError):
            LRUTTLCache(-3)
        with self.assertRaises(ValueError):
            LRUTTLCache(2, default_ttl=0.0)
        with self.assertRaises(ValueError):
            LRUTTLCache(2, default_ttl=-5.0)
        cache = LRUTTLCache(2, clock=FakeClock())
        with self.assertRaises(ValueError):
            cache.set("k", 1, ttl=0.0)
        with self.assertRaises(ValueError):
            cache.set("k", 1, ttl=-1.0)

    def test_basic_set_get_and_lru_eviction(self) -> None:
        clk = FakeClock()
        cache = LRUTTLCache(2, clock=clk)
        cache.set("a", 1)
        cache.set("b", 2)
        self.assertEqual(cache.keys(), ["a", "b"])
        # Access 'a' -> 'b' becomes LRU
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.keys(), ["b", "a"])
        # Insert 'c' -> 'b' evicted
        cache.set("c", 3)
        self.assertEqual(cache.keys(), ["a", "c"])
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.stats()["evictions"], 1)

    def test_update_existing_key_refreshes_recency_without_evicting(self) -> None:
        clk = FakeClock()
        cache = LRUTTLCache(2, default_ttl=10.0, clock=clk)
        cache.set("a", 1)
        cache.set("b", 2)
        clk.advance(5.0)
        cache.set("a", 10, ttl=20.0)
        self.assertEqual(cache.keys(), ["b", "a"])
        self.assertEqual(cache.stats()["evictions"], 0)
        clk.advance(6.0)  # t=11: 'b' expired (t=10), 'a' live until t=25
        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("a"), 10)

    def test_inclusive_ttl_expiry_boundary(self) -> None:
        clk = FakeClock(100.0)
        cache = LRUTTLCache(3, default_ttl=5.0, clock=clk)
        cache.set("x", "val")
        clk.advance(4.999)
        self.assertEqual(cache.get("x"), "val")
        clk.advance(0.001)  # exact t=105.0 -> expired!
        self.assertEqual(cache.get("x", "MISS"), "MISS")
        st = cache.stats()
        self.assertEqual(st["hits"], 1)
        self.assertEqual(st["misses"], 1)
        self.assertEqual(st["expirations"], 1)

    def test_expired_entries_purged_before_capacity_eviction(self) -> None:
        clk = FakeClock()
        cache = LRUTTLCache(2, clock=clk)
        cache.set("short", 1, ttl=2.0)
        cache.set("long", 2, ttl=20.0)
        clk.advance(3.0)
        # 'short' is expired, so inserting 'fresh' must NOT evict 'long'
        cache.set("fresh", 3, ttl=20.0)
        self.assertEqual(cache.keys(), ["long", "fresh"])
        st = cache.stats()
        self.assertEqual(st["evictions"], 0)
        self.assertEqual(st["expirations"], 1)

    def test_delete_live_missing_and_expired_keys(self) -> None:
        clk = FakeClock()
        cache = LRUTTLCache(3, clock=clk)
        cache.set("live", 1, ttl=10.0)
        cache.set("soon", 2, ttl=2.0)
        self.assertFalse(cache.delete("never"))
        self.assertTrue(cache.delete("live"))
        self.assertFalse(cache.delete("live"))
        clk.advance(5.0)
        self.assertFalse(cache.delete("soon"))
        self.assertEqual(cache.stats()["expirations"], 1)

    def test_purge_expired_and_size(self) -> None:
        clk = FakeClock()
        cache = LRUTTLCache(5, clock=clk)
        cache.set("a", 1, ttl=1.0)
        cache.set("b", 2, ttl=2.0)
        cache.set("c", 3, ttl=None)
        clk.advance(2.5)
        removed = cache.purge_expired()
        self.assertEqual(removed, 2)
        self.assertEqual(cache.size(), 1)
        self.assertEqual(cache.keys(), ["c"])

    def test_none_value_stored_distinct_from_miss(self) -> None:
        clk = FakeClock()
        cache = LRUTTLCache(2, clock=clk)
        cache.set("nil", None)
        sentinel = object()
        self.assertIsNone(cache.get("nil", default=sentinel))
        self.assertIs(cache.get("missing", default=sentinel), sentinel)
        st = cache.stats()
        self.assertEqual(st["hits"], 1)
        self.assertEqual(st["misses"], 1)

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "capacity": 2,
                "default_ttl": 10.0,
                "start_time": 0.0,
                "ops": [
                    {"op": "set", "key": "k1", "value": "v1"},
                    {"op": "set", "key": "k2", "value": "v2", "ttl": 3.0},
                    {"op": "advance", "dt": 4.0},
                    {"op": "get", "key": "k2", "default": "expired"},
                    {"op": "set", "key": "k3", "value": "v3"},
                    {"op": "get", "key": "k1"},
                ],
            }
        )
        self.assertEqual(out["results"][3], "expired")
        self.assertEqual(out["results"][5], "v1")
        self.assertEqual(out["keys"], ["k3", "k1"])
        self.assertEqual(out["stats"]["expirations"], 1)
        self.assertEqual(out["stats"]["evictions"], 0)


if __name__ == "__main__":
    unittest.main()
