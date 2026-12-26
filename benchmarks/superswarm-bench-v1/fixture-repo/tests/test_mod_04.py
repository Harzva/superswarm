"""Unit tests for Module 04: SemVer 2.0.0 Parser, Comparator & Range Matcher."""

from __future__ import annotations

import unittest

from src.modules.mod_04_semver_range import (
    SemVer,
    compare_semver,
    max_satisfying,
    parse_semver,
    run_task,
    satisfies,
)


class TestMod04SemverRange(unittest.TestCase):
    def test_parse_valid_and_str_roundtrip(self) -> None:
        v = parse_semver("2.10.3-alpha.1.beta+build.42")
        self.assertEqual(v.major, 2)
        self.assertEqual(v.minor, 10)
        self.assertEqual(v.patch, 3)
        self.assertEqual(v.prerelease, ("alpha", 1, "beta"))
        self.assertEqual(v.build, ("build", "42"))
        self.assertEqual(str(v), "2.10.3-alpha.1.beta+build.42")

    def test_parse_rejects_invalid_versions(self) -> None:
        for bad in (
            "v1.0.0",
            "01.2.3",
            "1.02.3",
            "1.2",
            "1.2.3-01",
            "1.2.3-",
            "1.2.3+",
            "1.2.3-alpha..1",
            "",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_semver(bad)

    def test_semver_precedence_and_build_ignored(self) -> None:
        chain = [
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc.1",
            "1.0.0",
            "1.0.1",
        ]
        parsed = [parse_semver(s) for s in chain]
        for i in range(len(parsed) - 1):
            self.assertLess(parsed[i], parsed[i + 1])
            self.assertEqual(compare_semver(parsed[i], parsed[i + 1]), -1)
            self.assertEqual(compare_semver(parsed[i + 1], parsed[i]), 1)

        a = parse_semver("1.0.0+exp.sha.111")
        b = parse_semver("1.0.0+exp.sha.999")
        self.assertEqual(compare_semver(a, b), 0)
        self.assertEqual(a, b)

    def test_caret_range_rules_including_zero_major(self) -> None:
        self.assertTrue(satisfies("1.2.3", "^1.2.3"))
        self.assertTrue(satisfies("1.9.9", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))
        self.assertFalse(satisfies("1.2.2", "^1.2.3"))

        self.assertTrue(satisfies("0.2.5", "^0.2.3"))
        self.assertFalse(satisfies("0.3.0", "^0.2.3"))

        self.assertTrue(satisfies("0.0.3", "^0.0.3"))
        self.assertFalse(satisfies("0.0.4", "^0.0.3"))

    def test_tilde_and_comparators(self) -> None:
        self.assertTrue(satisfies("1.2.3", "~1.2.3"))
        self.assertTrue(satisfies("1.2.99", "~1.2.3"))
        self.assertFalse(satisfies("1.3.0", "~1.2.3"))
        self.assertTrue(satisfies("2.0.0", ">=1.5.0 <3.0.0"))
        self.assertFalse(satisfies("3.0.0", ">=1.5.0 <3.0.0"))
        self.assertTrue(satisfies("1.4.0", "=1.4.0"))
        self.assertTrue(satisfies("1.4.0", "1.4.0"))

    def test_or_clauses_and_hyphen_ranges(self) -> None:
        expr = "1.2.3 - 2.3.4 || >=4.0.0 <4.2.0"
        self.assertTrue(satisfies("1.2.3", expr))
        self.assertTrue(satisfies("2.3.4", expr))
        self.assertFalse(satisfies("2.3.5", expr))
        self.assertTrue(satisfies("4.1.9", expr))
        self.assertFalse(satisfies("4.2.0", expr))

        # Partial upper bound in hyphen range: 1.2 - 2.3 means >=1.2.0 <2.4.0
        self.assertTrue(satisfies("1.2.0", "1.2 - 2.3"))
        self.assertTrue(satisfies("2.3.9", "1.2 - 2.3"))
        self.assertFalse(satisfies("2.4.0", "1.2 - 2.3"))

    def test_prerelease_matching_guard(self) -> None:
        self.assertFalse(satisfies("1.2.3-alpha.1", "^1.0.0"))
        self.assertFalse(satisfies("1.2.3-alpha.1", "*"))
        self.assertTrue(satisfies("1.2.3-alpha.2", "^1.2.3-alpha.1"))
        self.assertFalse(satisfies("1.2.4-alpha.1", "^1.2.3-alpha.1"))
        self.assertTrue(satisfies("1.2.4", "^1.2.3-alpha.1"))

    def test_invalid_range_raises_value_error(self) -> None:
        for bad_range in ("", "||", "^1.2.3 || ", ">>1.0.0", "^invalid"):
            with self.subTest(bad_range=bad_range):
                with self.assertRaises(ValueError):
                    satisfies("1.0.0", bad_range)

    def test_max_satisfying_and_run_task(self) -> None:
        candidates = ["0.9.0", "1.2.0", "1.5.2", "1.5.10", "2.0.0-rc.1", "2.0.0"]
        self.assertEqual(max_satisfying(candidates, "^1.2.0"), "1.5.10")
        self.assertIsNone(max_satisfying(candidates, ">=3.0.0"))

        out = run_task({"versions": candidates, "range": "^1.2.0 || =2.0.0"})
        self.assertEqual(out["matched"], ["1.2.0", "1.5.2", "1.5.10", "2.0.0"])
        self.assertEqual(out["max_satisfying"], "2.0.0")


if __name__ == "__main__":
    unittest.main()
