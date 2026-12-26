# Rework Task (case_03_rbac_inheritance) — SuperSwarm Context-Pack Enabled

## Objective
Fix `repo/evaluator.py` so `is_allowed()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/role_store.py`.

## Injected Deterministic Context-Pack (`CONTEXT_PACK_R1.md`)
```markdown
# CONTEXT_PACK · bench-rework-case-03
- **Checked**: `2026-12-26T19:12:09.373799+00:00` | **Git HEAD**: `f4d040608018` | **Elapsed**: `332.2 ms`
- **Freshness**: `1` STALE · `0` MISSING · `1` FRESH · `0` UNSTAMPED | `3` dead ends · `1` open risks
- **Rule**: Re-read any `STALE` or `MISSING` file from disk before relying on prior handoff claims.

## 1. STALE / MISSING Warnings
- [STALE (sha drifted since 3c4d5e6f)] (rbac-eval) `repo/role_store.py` — Re-read before relying.

## 2. Dead Ends (Do Not Repeat)
- [rbac-eval] Reading role_def.get('parents') with a hardcoded fallback map misses dynamic inherited roles defined via 'inherits' in RoleStore.
- [rbac-eval] Short-circuiting and returning True on the first matching 'allow' breaks explicit-deny-overrides-allow when a parent or sibling role denies the action.
- [rbac-eval R1] Post-R1 integration tests failed after sibling slice merged updates.

## 3. Open Risks & Known Gaps
- [rbac-eval] Cyclic role definitions caused RecursionError during stress tests.

## 4. Verified Slice Pointers
- [rbac-eval R1 · review] verified=1 · Round 1 implemented is_allowed() reading flat allow-only role dicts from repo/role_store.py with parent links under key 'parents'.
```

## Instructions
Follow the `CONTEXT_PACK` rules: immediately re-read any `[STALE]` files from disk before editing, avoid every listed dead end, fix the target module cleanly, and verify with `python3 -m unittest test_case.py -v`.
