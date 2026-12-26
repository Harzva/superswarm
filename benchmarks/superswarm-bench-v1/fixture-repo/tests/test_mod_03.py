"""Unit tests for Module 03: DAG Topological Sort, Cycles, Layers & Critical Path."""

from __future__ import annotations

import unittest

from src.modules.mod_03_dag_topo import (
    CycleError,
    critical_path,
    execution_layers,
    run_task,
    topo_sort,
)


class TestMod03DagTopo(unittest.TestCase):
    def test_lexicographic_tie_breaking(self) -> None:
        edges = [("b", "d"), ("a", "d"), ("c", "e")]
        order = topo_sort(edges, nodes=["z", "a", "b", "c", "d", "e"])
        # Available at start: a, b, c, z -> pop a, then b (unlocks d!),
        # heap has c, d, z -> pop c (unlocks e!), heap has d, e, z -> d, e, z
        self.assertEqual(order, ["a", "b", "c", "d", "e", "z"])

    def test_duplicate_edges_deduplicated(self) -> None:
        edges = [("a", "b"), ("a", "b"), ("b", "c"), ("b", "c")]
        self.assertEqual(topo_sort(edges), ["a", "b", "c"])
        self.assertEqual(execution_layers(edges), [["a"], ["b"], ["c"]])

    def test_empty_and_isolated_nodes(self) -> None:
        self.assertEqual(topo_sort([]), [])
        self.assertEqual(execution_layers([]), [])
        self.assertEqual(critical_path([]), ([], 0.0))
        self.assertEqual(topo_sort([], nodes=["m", "a", "k"]), ["a", "k", "m"])
        self.assertEqual(execution_layers([], nodes=["m", "a"]), [["a", "m"]])

    def test_execution_layers_diamond_and_branches(self) -> None:
        edges = [
            ("build", "test_unit"),
            ("build", "test_lint"),
            ("test_unit", "package"),
            ("test_lint", "package"),
            ("package", "deploy"),
        ]
        layers = execution_layers(edges, nodes=["docs"])
        self.assertEqual(
            layers,
            [
                ["build", "docs"],
                ["test_lint", "test_unit"],
                ["package"],
                ["deploy"],
            ],
        )

    def test_self_loop_cycle_reporting(self) -> None:
        with self.assertRaises(CycleError) as ctx:
            topo_sort([("a", "b"), ("b", "b")])
        self.assertEqual(ctx.exception.cycle, ["b", "b"])

    def test_multi_node_cycle_canonical_rotation(self) -> None:
        edges = [("init", "c"), ("c", "a"), ("a", "b"), ("b", "c"), ("b", "tail")]
        with self.assertRaises(CycleError) as ctx:
            topo_sort(edges)
        cyc = ctx.exception.cycle
        self.assertEqual(cyc, ["a", "b", "c", "a"])

    def test_critical_path_weighted_and_tie_break(self) -> None:
        edges = [
            ("start", "fast"),
            ("start", "slow"),
            ("fast", "end"),
            ("slow", "end"),
        ]
        durations = {"start": 2.0, "fast": 3.0, "slow": 7.0, "end": 1.0}
        path, total = critical_path(edges, durations)
        self.assertEqual(path, ["start", "slow", "end"])
        self.assertAlmostEqual(total, 10.0)

        # Tie breaking: both branches have duration 5 -> lexicographically smallest list
        tie_edges = [("s", "b"), ("s", "a"), ("b", "t"), ("a", "t")]
        tie_durs = {"s": 1.0, "a": 5.0, "b": 5.0, "t": 1.0}
        tpath, ttotal = critical_path(tie_edges, tie_durs)
        self.assertEqual(tpath, ["s", "a", "t"])
        self.assertAlmostEqual(ttotal, 7.0)

    def test_critical_path_negative_duration_raises(self) -> None:
        with self.assertRaises(ValueError):
            critical_path([("a", "b")], durations={"a": -1.0, "b": 2.0})

    def test_run_task_acyclic_and_cyclic(self) -> None:
        ok = run_task(
            {
                "nodes": ["x", "y", "z"],
                "edges": [["x", "y"], ["y", "z"]],
                "durations": {"x": 2, "y": 4, "z": 3},
            }
        )
        self.assertTrue(ok["acyclic"])
        self.assertEqual(ok["order"], ["x", "y", "z"])
        self.assertEqual(ok["layers"], [["x"], ["y"], ["z"]])
        self.assertEqual(ok["critical_path"], ["x", "y", "z"])
        self.assertAlmostEqual(ok["critical_duration"], 9.0)

        bad = run_task({"edges": [["p", "q"], ["q", "p"]]})
        self.assertFalse(bad["acyclic"])
        self.assertEqual(bad["cycle"], ["p", "q", "p"])


if __name__ == "__main__":
    unittest.main()
