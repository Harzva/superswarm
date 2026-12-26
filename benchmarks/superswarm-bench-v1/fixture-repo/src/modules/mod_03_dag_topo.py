"""Module 03: DAG Topological Sort, Cycle Path Reporting, Parallel Layers & Critical Path.

Implementation Specification
----------------------------
Implement ``CycleError``, ``topo_sort``, ``execution_layers``, ``critical_path``,
and ``run_task(payload)`` using only the Python standard library.

Graph conventions:
- Directed edge ``(u, v)`` means ``u`` MUST execute before ``v`` (``u -> v``).
- The full node set is the union of all endpoints appearing in ``edges`` plus
  any nodes provided in ``nodes`` (if not ``None``).
- Duplicate edges MUST be deduplicated cleanly (must not inflate in-degrees).

``CycleError(ValueError)``:
- Stores ``self.cycle: List[str]``, a valid directed cycle ``[v0, v1, ..., vk, v0]``
  where every consecutive pair ``(vi, v_{i+1})`` is an edge in the graph, all
  intermediate nodes ``v0..vk`` are distinct, and the cycle is canonically
  rotated so ``v0 == min(v0, ..., vk)`` lexicographically.
- For a self-loop ``(a, a)``, ``cycle == ["a", "a"]``.

Functions:
- ``topo_sort(edges: Sequence[Tuple[str, str]], nodes: Optional[Iterable[str]] = None) -> List[str]``:
  - Returns a deterministic topological order using Kahn's algorithm with a
    min-heap so whenever multiple nodes have in-degree 0, the lexicographically
    smallest node is chosen next.
  - Raises ``CycleError`` with a valid canonical ``cycle`` if the graph contains
    any cycle.
- ``execution_layers(edges: Sequence[Tuple[str, str]], nodes: Optional[Iterable[str]] = None) -> List[List[str]]``:
  - Partitions the DAG into parallel execution waves:
    - Layer 0: all nodes with in-degree 0, sorted lexicographically.
    - Layer k: all nodes whose predecessors all appear in layers ``< k`` (and
      at least one predecessor in layer ``k - 1``), sorted lexicographically.
  - Empty graph returns ``[]``. Raises ``CycleError`` if cyclic.
- ``critical_path(edges: Sequence[Tuple[str, str]], durations: Optional[Dict[str, float]] = None, nodes: Optional[Iterable[str]] = None) -> Tuple[List[str], float]``:
  - Computes the longest weighted directed path where each node ``u`` has
    weight ``float((durations or {}).get(u, 1.0))``.
  - Raises ``ValueError`` if any node duration is ``< 0``.
  - Raises ``CycleError`` if the graph is cyclic.
  - Empty graph returns ``([], 0.0)``.
  - Deterministic tie-breaking: if multiple paths achieve the exact same
    maximum total duration, return the lexicographically smallest node list.

``run_task(payload)`` contract:
- Input payload:
  ``{"nodes": Optional[List[str]], "edges": List[List[str]], "durations": Optional[Dict[str, float]]}``
- If acyclic, returns:
  ``{"acyclic": True, "order": List[str], "layers": List[List[str]],
    "critical_path": List[str], "critical_duration": float}``
- If cyclic, returns:
  ``{"acyclic": False, "cycle": List[str]}``.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from src.core.types import ModuleSpec


class CycleError(ValueError):
    """Raised when a directed graph contains at least one cycle."""

    def __init__(self, cycle: List[str], message: Optional[str] = None) -> None:
        self.cycle = list(cycle)
        super().__init__(message or f"Cycle detected: {' -> '.join(self.cycle)}")


def topo_sort(
    edges: Sequence[Tuple[str, str]],
    nodes: Optional[Iterable[str]] = None,
) -> List[str]:
    raise NotImplementedError("Implement mod_03_dag_topo.topo_sort")


def execution_layers(
    edges: Sequence[Tuple[str, str]],
    nodes: Optional[Iterable[str]] = None,
) -> List[List[str]]:
    raise NotImplementedError("Implement mod_03_dag_topo.execution_layers")


def critical_path(
    edges: Sequence[Tuple[str, str]],
    durations: Optional[Dict[str, float]] = None,
    nodes: Optional[Iterable[str]] = None,
) -> Tuple[List[str], float]:
    raise NotImplementedError("Implement mod_03_dag_topo.critical_path")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze a directed task graph (topo sort, parallel layers, critical path, or cycle)."""
    raise NotImplementedError("Implement mod_03_dag_topo.run_task")


MODULE_SPEC = ModuleSpec(
    name="dag_topo",
    version="1.0.0",
    description="DAG topological sort with lexicographic tie-breaking, cycle reporting, and layers",
    entry_fn=run_task,
    module_path="src.modules.mod_03_dag_topo",
    capabilities=("topo_sort", "cycle_detection", "execution_layers", "critical_path"),
)
