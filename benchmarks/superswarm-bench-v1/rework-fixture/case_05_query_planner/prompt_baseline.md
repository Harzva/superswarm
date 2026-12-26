# Rework Task (case_05_query_planner) — Baseline (No Context-Pack)

## Objective
Fix `repo/planner.py` so `choose_access_plan()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/catalog.py`.

## Prior Round-1 Handoff Summary
- Slice: `query-planner` (Round 1)
- Summary: Round 1 implemented choose_access_plan() assuming IndexCatalog.find_index(table, col) returns a single-column index name string or None.
- Notes:
  - Iterates equality predicate keys and picks the first index string returned by find_index().

## Instructions
Inspect `repo/planner.py` and `test_case.py`, fix the bug cleanly, and verify with `python3 -m unittest test_case.py -v`.
