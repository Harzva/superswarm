# Rework Task (case_05_query_planner) — SuperSwarm Context-Pack Enabled

## Objective
Fix `repo/planner.py` so `choose_access_plan()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/catalog.py`.

## Injected Deterministic Context-Pack (`CONTEXT_PACK_R1.md`)
```markdown
# CONTEXT_PACK · bench-rework-case-05
- **Checked**: `2026-12-26T19:12:12.329873+00:00` | **Git HEAD**: `f4d040608018` | **Elapsed**: `194.2 ms`
- **Freshness**: `1` STALE · `0` MISSING · `1` FRESH · `0` UNSTAMPED | `3` dead ends · `1` open risks
- **Rule**: Re-read any `STALE` or `MISSING` file from disk before relying on prior handoff claims.

## 1. STALE / MISSING Warnings
- [STALE (sha drifted since 5e6f7a8b)] (query-planner) `repo/catalog.py` — Re-read before relying.

## 2. Dead Ends (Do Not Repeat)
- [query-planner] Selecting any composite index whose columns tuple merely contains a queried column violates B-tree leftmost-prefix rules and fails the non-leftmost FULL_SCAN test.
- [query-planner] Ignoring IndexSpec.partial_where when selecting an index returns silently missing rows and fails the partial-index safety tests when the partial predicate is absent or contradicted.
- [query-planner R1] Post-R1 integration tests failed after sibling slice merged updates.

## 3. Open Risks & Known Gaps
- [query-planner] Tie-breaking between full unique composite keys and non-unique indexes was unimplemented in R1.

## 4. Verified Slice Pointers
- [query-planner R1 · review] verified=1 · Round 1 implemented choose_access_plan() assuming IndexCatalog.find_index(table, col) returns a single-column index name string or None.
```

## Instructions
Follow the `CONTEXT_PACK` rules: immediately re-read any `[STALE]` files from disk before editing, avoid every listed dead end, fix the target module cleanly, and verify with `python3 -m unittest test_case.py -v`.
