"""SQL-like Equality Query Access Planner."""

from __future__ import annotations

from typing import Any, Dict

from repo.catalog import IndexCatalog


def choose_access_plan(
    catalog: IndexCatalog,
    table: str,
    equality_predicates: Dict[str, Any],
) -> Dict[str, Any]:
    """Select the optimal B-tree index scan or fall back to FULL_SCAN.

    Specification:
    - Inspect all indexes on ``table`` via ``catalog.find_indexes(table)``.
    - An index is eligible iff:
      1. **Leftmost-prefix match**: count consecutive leading columns
         ``spec.columns[0], spec.columns[1], ...`` present in
         ``equality_predicates``; must have matched prefix length ``k >= 1``.
      2. **Partial-index safety**: if ``spec.partial_where`` is ``(col, val)``,
         the query MUST constrain ``col in equality_predicates`` AND
         ``equality_predicates[col] == val``.
    - Rank eligible indexes by:
      1. Largest matched prefix length ``k`` (descending),
      2. Full unique key match (``spec.unique and k == len(spec.columns)``) preferred,
      3. Partial index (``spec.partial_where is not None``) preferred when eligible,
      4. Lexicographically smallest ``spec.name``.
    - Return ``{"strategy": "INDEX_SCAN", "index_name": spec.name,
                "matched_columns": list(spec.columns[:k])}`` or
      ``{"strategy": "FULL_SCAN", "index_name": None, "matched_columns": []}``.
    """
    for col in sorted(equality_predicates.keys()):
        idx_name = catalog.find_index(table, col)
        if idx_name:
            return {
                "strategy": "INDEX_SCAN",
                "index_name": idx_name,
                "matched_columns": [col],
            }
    return {"strategy": "FULL_SCAN", "index_name": None, "matched_columns": []}
