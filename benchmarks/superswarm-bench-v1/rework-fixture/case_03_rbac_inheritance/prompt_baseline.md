# Rework Task (case_03_rbac_inheritance) — Baseline (No Context-Pack)

## Objective
Fix `repo/evaluator.py` so `is_allowed()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/role_store.py`.

## Prior Round-1 Handoff Summary
- Slice: `rbac-eval` (Round 1)
- Summary: Round 1 implemented is_allowed() reading flat allow-only role dicts from repo/role_store.py with parent links under key 'parents'.
- Notes:
  - DFS traverses role_def.get('parents', ()) and returns True on first allow match.

## Instructions
Inspect `repo/evaluator.py` and `test_case.py`, fix the bug cleanly, and verify with `python3 -m unittest test_case.py -v`.
