# Rework Task (case_02_retry_backoff) — SuperSwarm Context-Pack Enabled

## Objective
Fix `repo/retry_policy.py` so `compute_retry_delay_ms()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/clock_utils.py`.

## Injected Deterministic Context-Pack (`CONTEXT_PACK_R1.md`)
```markdown
# CONTEXT_PACK · bench-rework-case-02
- **Checked**: `2026-12-26T19:12:07.678660+00:00` | **Git HEAD**: `f4d040608018` | **Elapsed**: `169.83 ms`
- **Freshness**: `1` STALE · `0` MISSING · `1` FRESH · `0` UNSTAMPED | `3` dead ends · `1` open risks
- **Rule**: Re-read any `STALE` or `MISSING` file from disk before relying on prior handoff claims.

## 1. STALE / MISSING Warnings
- [STALE (sha drifted since 2b3c4d5e)] (retry-policy) `repo/clock_utils.py` — Re-read before relying.

## 2. Dead Ends (Do Not Repeat)
- [retry-policy] Clamping final delay to >= 0 after multiplying exp_ms * deterministic_jitter() masks the signed-ms unit mismatch and fails the bounded jitter range and max_delay_ms cap tests.
- [retry-policy] Ignoring Retry-After headers on HTTP 429 and falling back to exponential backoff fails the server-directed Retry-After delta and HTTP-date precedence tests.
- [retry-policy R1] Post-R1 integration tests failed after sibling slice merged updates.

## 3. Open Risks & Known Gaps
- [retry-policy] HTTP-date Retry-After headers and max_delay_ms clamping need full unit verification.

## 4. Verified Slice Pointers
- [retry-policy R1 · review] verified=1 · Round 1 implemented compute_retry_delay_ms() assuming repo/clock_utils.py parse_retry_after() returns seconds (float) and deterministic_jitter() returns a [0.0, 1.0] multiplier.
```

## Instructions
Follow the `CONTEXT_PACK` rules: immediately re-read any `[STALE]` files from disk before editing, avoid every listed dead end, fix the target module cleanly, and verify with `python3 -m unittest test_case.py -v`.
