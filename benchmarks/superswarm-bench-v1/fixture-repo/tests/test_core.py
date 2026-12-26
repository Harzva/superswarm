"""Baseline core framework tests — MUST PASS on baseline and after all edits."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from src.core.cli import main as cli_main
from src.core.registry import ModuleRegistry, discover_default_registry
from src.core.types import (
    ModuleSpec,
    PipelineError,
    PipelineStep,
    RegistryError,
    resolve_dotted,
)


class TestCoreTypes(unittest.TestCase):
    def test_resolve_dotted_nested_dicts_and_lists(self) -> None:
        data = {"stats": {"hits": 4, "items": ["first", {"code": 200}]}}
        self.assertEqual(resolve_dotted(data, "stats.hits"), 4)
        self.assertEqual(resolve_dotted(data, "stats.items.0"), "first")
        self.assertEqual(resolve_dotted(data, "stats.items.1.code"), 200)

    def test_resolve_dotted_invalid_paths_raise(self) -> None:
        with self.assertRaises(PipelineError):
            resolve_dotted({}, "")
        with self.assertRaises(PipelineError):
            resolve_dotted({"a": 1}, "b")
        with self.assertRaises(PipelineError):
            resolve_dotted({"a": [1]}, "a.5")


class TestCoreRegistryAndPipeline(unittest.TestCase):
    def _build_dummy_registry(self) -> ModuleRegistry:
        reg = ModuleRegistry()
        reg.register(
            ModuleSpec(
                name="double",
                version="1.0.0",
                description="Doubles input value",
                entry_fn=lambda p: {"val": p["x"] * 2, "meta": {"src": "double"}},
            )
        )
        reg.register(
            ModuleSpec(
                name="add_one",
                version="1.0.0",
                description="Adds one to value",
                entry_fn=lambda p: {"final": p["n"] + 1, "from": p.get("src")},
            )
        )
        return reg

    def test_register_duplicate_rejected_unless_overwrite(self) -> None:
        reg = self._build_dummy_registry()
        dup = ModuleSpec(
            name="double",
            version="2.0.0",
            description="Triples instead",
            entry_fn=lambda p: {"val": p["x"] * 3},
        )
        with self.assertRaises(RegistryError):
            reg.register(dup)
        reg.register(dup, overwrite=True)
        self.assertEqual(reg.invoke("double", {"x": 4})["val"], 12)

    def test_pipeline_binds_previous_outputs(self) -> None:
        reg = self._build_dummy_registry()
        res = reg.run_pipeline(
            [
                PipelineStep(module="double", payload={"x": 7}),
                PipelineStep(
                    module="add_one",
                    payload={},
                    bind_from_prev={"n": "val", "src": "meta.src"},
                ),
            ]
        )
        self.assertTrue(res.ok)
        self.assertEqual(res.steps_executed, 2)
        self.assertEqual(res.outputs[-1], {"final": 15, "from": "double"})

    def test_pipeline_captures_error_cleanly(self) -> None:
        reg = self._build_dummy_registry()
        res = reg.run_pipeline(
            [
                PipelineStep(module="double", payload={"x": 3}),
                PipelineStep(module="missing_mod", payload={}),
            ]
        )
        self.assertFalse(res.ok)
        self.assertEqual(res.steps_executed, 1)
        self.assertIn("RegistryError", res.error or "")

    def test_auto_discovery_finds_all_12_modules(self) -> None:
        reg = discover_default_registry()
        expected = [
            "circuit_breaker",
            "cron_expand",
            "dag_topo",
            "glob_matcher",
            "histogram",
            "kv_ttl",
            "line_diff",
            "md_table",
            "secret_redactor",
            "semver_range",
            "token_bucket",
            "trie_ranker",
        ]
        self.assertEqual(reg.list_names(), expected)

    def test_cli_list_and_pipeline_on_dummy_registry(self) -> None:
        reg = self._build_dummy_registry()
        out_buf = io.StringIO()
        with redirect_stdout(out_buf):
            rc = cli_main(["list", "--json"], registry=reg)
        self.assertEqual(rc, 0)
        parsed = json.loads(out_buf.getvalue())
        self.assertEqual(parsed["count"], 2)

        pipe_buf = io.StringIO()
        spec = json.dumps(
            [
                {"module": "double", "payload": {"x": 5}},
                {
                    "module": "add_one",
                    "payload": {},
                    "bind_from_prev": {"n": "val"},
                },
            ]
        )
        with redirect_stdout(pipe_buf):
            rc2 = cli_main(["pipeline", "--spec", spec], registry=reg)
        self.assertEqual(rc2, 0)
        self.assertEqual(json.loads(pipe_buf.getvalue())["outputs"][-1]["final"], 11)

    def test_cli_run_unknown_module_returns_nonzero(self) -> None:
        reg = self._build_dummy_registry()
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc = cli_main(["run", "nope", "--payload", "{}"], registry=reg)
        self.assertEqual(rc, 1)
        self.assertIn("RegistryError", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
