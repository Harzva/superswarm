"""Unit tests for Module 08: Prefix Trie Autocomplete Ranker."""

from __future__ import annotations

import unittest

from src.modules.mod_08_trie_ranker import TrieRanker, run_task


class TestMod08TrieRanker(unittest.TestCase):
    def test_validation_errors(self) -> None:
        tr = TrieRanker()
        with self.assertRaises(ValueError):
            tr.insert("", 1.0)
        with self.assertRaises(ValueError):
            tr.insert("abc", 0.0)
        with self.assertRaises(ValueError):
            tr.insert("abc", -2.0)
        with self.assertRaises(ValueError):
            tr.top_k("a", k=-1)
        with self.assertRaises(ValueError):
            tr.decay(0.0)
        with self.assertRaises(ValueError):
            tr.decay(1.5)
        with self.assertRaises(ValueError):
            tr.decay(0.5, min_weight=-1.0)

    def test_insert_accumulate_and_deterministic_tie_break(self) -> None:
        tr = TrieRanker()
        self.assertAlmostEqual(tr.insert("apple", 2.0), 2.0)
        self.assertAlmostEqual(tr.insert("APPLE", 3.0), 5.0)
        tr.insert("app", 5.0)
        tr.insert("application", 5.0)
        tr.insert("apricot", 8.0)
        self.assertEqual(tr.size(), 4)
        self.assertIn("Apple", tr)

        # Tie on weight 5.0 -> lexicographical: "app", "apple", "application"
        self.assertEqual(
            tr.top_k("ap", k=4),
            [
                ("apricot", 8.0),
                ("app", 5.0),
                ("apple", 5.0),
                ("application", 5.0),
            ],
        )
        self.assertEqual(tr.top_k("app", k=2), [("app", 5.0), ("apple", 5.0)])
        self.assertEqual(tr.top_k("app", k=0), [])

    def test_case_sensitive_mode(self) -> None:
        tr = TrieRanker(case_sensitive=True)
        tr.insert("Go", 3.0)
        tr.insert("go", 5.0)
        self.assertEqual(tr.size(), 2)
        self.assertEqual(tr.top_k("G", k=5), [("Go", 3.0)])
        self.assertEqual(tr.top_k("g", k=5), [("go", 5.0)])
        self.assertNotIn("GO", tr)

    def test_empty_prefix_returns_global_top_k(self) -> None:
        tr = TrieRanker()
        tr.insert("zeta", 10.0)
        tr.insert("alpha", 10.0)
        tr.insert("beta", 3.0)
        self.assertEqual(
            tr.top_k("", k=2),
            [("alpha", 10.0), ("zeta", 10.0)],
        )

    def test_delete_and_prefix_isolation(self) -> None:
        tr = TrieRanker()
        tr.insert("deploy", 4.0)
        tr.insert("deploy-canary", 2.0)
        self.assertFalse(tr.delete("dep"))
        self.assertTrue(tr.delete("deploy"))
        self.assertFalse(tr.delete("deploy"))
        self.assertNotIn("deploy", tr)
        self.assertIn("deploy-canary", tr)
        self.assertEqual(tr.size(), 1)
        self.assertEqual(tr.top_k("dep", k=5), [("deploy-canary", 2.0)])
        self.assertTrue(tr.delete("deploy-canary"))
        self.assertEqual(tr.size(), 0)
        self.assertEqual(tr.top_k("d", k=5), [])

    def test_decay_and_threshold_pruning(self) -> None:
        tr = TrieRanker()
        tr.insert("hot", 10.0)
        tr.insert("warm", 4.0)
        tr.insert("cold", 1.0)
        # factor=0.5 -> hot=5.0, warm=2.0 (kept: not strictly < 2.0), cold=0.5 (pruned!)
        pruned = tr.decay(0.5, min_weight=2.0)
        self.assertEqual(pruned, 1)
        self.assertEqual(tr.size(), 2)
        self.assertNotIn("cold", tr)
        self.assertEqual(tr.top_k("", k=5), [("hot", 5.0), ("warm", 2.0)])

    def test_non_matching_prefix(self) -> None:
        tr = TrieRanker()
        tr.insert("metrics", 3.0)
        self.assertEqual(tr.top_k("xyz", k=3), [])

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "entries": [
                    ["status", 5.0],
                    ["start", 5.0],
                    ["stop", 2.0],
                    ["scale", 1.0],
                ],
                "deletes": ["stop"],
                "decay": {"factor": 0.5, "min_weight": 1.0},
                "queries": [{"prefix": "st", "k": 5}, {"prefix": "sc", "k": 5}],
            }
        )
        self.assertEqual(out["pruned"], 1)  # scale -> 0.5 < 1.0 pruned
        self.assertEqual(out["size"], 2)
        self.assertEqual(
            out["results"][0],
            {"prefix": "st", "matches": [["start", 2.5], ["status", 2.5]]},
        )
        self.assertEqual(out["results"][1], {"prefix": "sc", "matches": []})


if __name__ == "__main__":
    unittest.main()
