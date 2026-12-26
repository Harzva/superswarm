"""Shared Index Catalog (UPDATED by sibling slice after Round 1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class IndexSpec:
    """Composite / partial B-tree index definition."""

    name: str
    table: str
    columns: Tuple[str, ...]
    unique: bool = False
    partial_where: Optional[Tuple[str, Any]] = None


class IndexCatalog:
    """Catalog of table indexes supporting composite keys and partial predicates."""

    def __init__(self) -> None:
        self._by_table: Dict[str, List[IndexSpec]] = {}

    def add_index(self, spec: IndexSpec) -> None:
        self._by_table.setdefault(spec.table, []).append(spec)

    def find_indexes(self, table: str) -> List[IndexSpec]:
        """Return all indexes registered on ``table``."""
        return list(self._by_table.get(table, ()))

    def find_index(self, table: str, columns: Sequence[str]) -> List[IndexSpec]:
        """Return candidate IndexSpecs on ``table`` whose leading column is in ``columns``."""
        col_set = set(columns)
        return [
            spec
            for spec in self._by_table.get(table, ())
            if spec.columns and spec.columns[0] in col_set
        ]
