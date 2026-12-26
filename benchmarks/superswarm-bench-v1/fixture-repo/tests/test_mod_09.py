"""Unit tests for Module 09: Deterministic Unified Diff & Strict Patch Applier."""

from __future__ import annotations

import unittest

from src.modules.mod_09_line_diff import (
    PatchError,
    apply_patch,
    format_unified_diff,
    generate_hunks,
    parse_unified_diff,
    reverse_patch,
    run_task,
)


class TestMod09LineDiff(unittest.TestCase):
    def test_identical_inputs_produce_empty_diff(self) -> None:
        lines = ["a", "b", "c"]
        self.assertEqual(generate_hunks(lines, lines), [])
        self.assertEqual(format_unified_diff(lines, lines), "")
        self.assertEqual(apply_patch(lines, ""), lines)

    def test_negative_context_raises(self) -> None:
        with self.assertRaises(ValueError):
            generate_hunks(["a"], ["b"], context=-1)

    def test_single_hunk_replace_and_roundtrip(self) -> None:
        old = [f"line{i}" for i in range(1, 10)]
        new = list(old)
        new[4] = "LINE5_MODIFIED"
        hunks = generate_hunks(old, new, context=2)
        self.assertEqual(len(hunks), 1)
        h = hunks[0]
        self.assertEqual((h.old_start, h.old_count, h.new_start, h.new_count), (3, 5, 3, 5))
        patch = format_unified_diff(old, new, fromfile="old.txt", tofile="new.txt", context=2)
        self.assertTrue(patch.startswith("--- old.txt\n+++ new.txt\n@@ -3,5 +3,5 @@\n"))
        self.assertEqual(apply_patch(old, patch), new)

    def test_two_separate_hunks_when_far_apart_and_merged_when_close(self) -> None:
        old = [f"L{i}" for i in range(1, 16)]
        new = list(old)
        new[1] = "L2_X"
        new[13] = "L14_Y"
        hunks_sep = generate_hunks(old, new, context=2)
        self.assertEqual(len(hunks_sep), 2)
        patch = format_unified_diff(old, new, context=2)
        self.assertEqual(apply_patch(old, patch), new)

        # Close edits (gap of 2 unchanged lines with context=2 -> must merge into 1 hunk!)
        new_close = list(old)
        new_close[2] = "L3_X"
        new_close[5] = "L6_Y"
        hunks_merged = generate_hunks(old, new_close, context=2)
        self.assertEqual(len(hunks_merged), 1)
        self.assertEqual(
            apply_patch(old, format_unified_diff(old, new_close, context=2)),
            new_close,
        )

    def test_pure_insertion_from_empty_and_pure_deletion_to_empty(self) -> None:
        p_ins = format_unified_diff([], ["first", "second"], context=1)
        h_ins = parse_unified_diff(p_ins)
        self.assertEqual(len(h_ins), 1)
        self.assertEqual((h_ins[0].old_start, h_ins[0].old_count), (0, 0))
        self.assertEqual((h_ins[0].new_start, h_ins[0].new_count), (1, 2))
        self.assertEqual(apply_patch([], p_ins), ["first", "second"])

        p_del = format_unified_diff(["only"], [], context=1)
        h_del = parse_unified_diff(p_del)
        self.assertEqual((h_del[0].old_start, h_del[0].old_count), (1, 1))
        self.assertEqual((h_del[0].new_start, h_del[0].new_count), (0, 0))
        self.assertEqual(apply_patch(["only"], p_del), [])

    def test_reverse_patch_inverts_multi_hunk_change(self) -> None:
        old = ["h1", "a", "b", "c", "d", "e", "f", "g", "h", "i", "j"]
        new = ["h1", "a_new", "b", "c", "d", "e", "f", "g", "h", "i_1", "i_2", "j"]
        patch = format_unified_diff(old, new, fromfile="v1", tofile="v2", context=1)
        self.assertEqual(apply_patch(old, patch), new)
        rev = reverse_patch(patch)
        self.assertTrue(rev.startswith("--- v2\n+++ v1\n"))
        self.assertEqual(apply_patch(new, rev), old)

    def test_parse_omitted_count_shorthand(self) -> None:
        patch = "--- a\n+++ b\n@@ -2 +2 @@\n-old\n+new\n"
        hunks = parse_unified_diff(patch)
        self.assertEqual(len(hunks), 1)
        self.assertEqual((hunks[0].old_start, hunks[0].old_count), (2, 1))
        self.assertEqual(apply_patch(["keep1", "old", "keep3"], patch), ["keep1", "new", "keep3"])

    def test_malformed_hunk_and_context_mismatch_raise_patch_error(self) -> None:
        # Declared old_count=3, actual=2
        bad_counts = "@@ -1,3 +1,2 @@\n same\n-gone\n+added\n"
        with self.assertRaises(PatchError):
            parse_unified_diff(bad_counts)

        # Valid patch applied to drifted target must raise PatchError
        old = ["x", "y", "z"]
        patch = format_unified_diff(old, ["x", "Y", "z"], context=1)
        with self.assertRaises(PatchError):
            apply_patch(["x", "DRIFTED", "z"], patch)

    def test_run_task_diff_and_apply_modes(self) -> None:
        out = run_task(
            {
                "old_lines": ["port=8080", "debug=false"],
                "new_lines": ["port=9090", "debug=false", "workers=4"],
                "context": 1,
            }
        )
        self.assertEqual(out["hunk_count"], 1)
        self.assertTrue(out["roundtrip_ok"])
        applied = run_task(
            {
                "mode": "apply",
                "old_lines": ["port=8080", "debug=false"],
                "patch": out["patch"],
            }
        )
        self.assertEqual(applied["lines"], ["port=9090", "debug=false", "workers=4"])


if __name__ == "__main__":
    unittest.main()
