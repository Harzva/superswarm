"""Unit tests for Module 11: Custom Glob Pattern Compiler (No fnmatch shortcuts)."""

from __future__ import annotations

import ast
import inspect
import unittest

import src.modules.mod_11_glob_matcher as mod_11
from src.modules.mod_11_glob_matcher import (
    compile_glob,
    expand_braces,
    glob_match,
    run_task,
)


class TestMod11GlobMatcher(unittest.TestCase):
    def test_no_fnmatch_or_stdlib_glob_shortcut(self) -> None:
        tree = ast.parse(inspect.getsource(mod_11))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertNotIn("fnmatch", imported)
        self.assertNotIn("glob", imported)

    def test_star_and_question_do_not_cross_slash(self) -> None:
        self.assertTrue(glob_match("src/*.py", "src/app.py"))
        self.assertFalse(glob_match("src/*.py", "src/sub/app.py"))
        self.assertTrue(glob_match("file_?.txt", "file_a.txt"))
        self.assertFalse(glob_match("file_?.txt", "file_/.txt"))
        self.assertFalse(glob_match("file_?.txt", "file_ab.txt"))

    def test_globstar_zero_one_and_many_segments(self) -> None:
        self.assertTrue(glob_match("a/**/b", "a/b"))
        self.assertTrue(glob_match("a/**/b", "a/x/b"))
        self.assertTrue(glob_match("a/**/b", "a/x/y/z/b"))
        self.assertFalse(glob_match("a/**/b", "a/x/c"))

        self.assertTrue(glob_match("**/*.py", "main.py"))
        self.assertTrue(glob_match("**/*.py", "src/core/cli.py"))
        self.assertFalse(glob_match("**/*.py", "src/core/cli.pyc"))

        self.assertTrue(glob_match("src/**", "src/a.py"))
        self.assertTrue(glob_match("src/**", "src/deep/nested/file.txt"))
        self.assertFalse(glob_match("src/**", "tests/a.py"))

    def test_character_classes_and_negation_never_match_slash(self) -> None:
        self.assertTrue(glob_match("mod_[0-9][0-9].py", "mod_04.py"))
        self.assertFalse(glob_match("mod_[0-9][0-9].py", "mod_ab.py"))
        self.assertTrue(glob_match("log_[!0-9].txt", "log_a.txt"))
        self.assertFalse(glob_match("log_[!0-9].txt", "log_5.txt"))
        self.assertFalse(glob_match("log_[!0-9].txt", "log_/.txt"))
        self.assertTrue(glob_match("v[^a-z].bin", "v1.bin"))
        self.assertFalse(glob_match("v[^a-z].bin", "v/.bin"))

    def test_brace_expansion_nested_and_empty_alt(self) -> None:
        self.assertEqual(
            expand_braces("{src,tests}/{a,{b,c}}.py"),
            [
                "src/a.py",
                "src/b.py",
                "src/c.py",
                "tests/a.py",
                "tests/b.py",
                "tests/c.py",
            ],
        )
        self.assertEqual(expand_braces("app{.min,}.js"), ["app.min.js", "app.js"])
        pat = compile_glob("assets/*.{png,svg,webp}")
        self.assertEqual(
            pat.filter(["assets/a.png", "assets/b.jpg", "assets/c.svg", "assets/sub/d.png"]),
            ["assets/a.png", "assets/c.svg"],
        )

    def test_backslash_escaping_literals(self) -> None:
        self.assertTrue(glob_match(r"price_\*.txt", "price_*.txt"))
        self.assertFalse(glob_match(r"price_\*.txt", "price_99.txt"))
        self.assertTrue(glob_match(r"dir/\{a,b\}.json", "dir/{a,b}.json"))
        self.assertFalse(glob_match(r"dir/\{a,b\}.json", "dir/a.json"))
        self.assertTrue(glob_match(r"item_\[1\].md", "item_[1].md"))

    def test_invalid_syntax_raises_value_error(self) -> None:
        for bad in ("src/[a-z.py", "src/{a,b.py", "src/a,b}.py", "src/{a,{b,c}.py"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    compile_glob(bad)

    def test_run_task_pipeline_contract(self) -> None:
        out = run_task(
            {
                "pattern": "src/**/{mod_[0-9][0-9],cli}.py",
                "paths": [
                    "src/core/cli.py",
                    "src/modules/mod_01.py",
                    "src/modules/mod_ab.py",
                    "tests/test_cli.py",
                ],
            }
        )
        self.assertEqual(out["matched"], ["src/core/cli.py", "src/modules/mod_01.py"])
        self.assertEqual(out["count"], 2)


if __name__ == "__main__":
    unittest.main()
