# Rework Task (case_02_retry_backoff) — Baseline (No Context-Pack)

## Objective
Fix `repo/retry_policy.py` so `compute_retry_delay_ms()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/clock_utils.py`.

## Prior Round-1 Handoff Summary
- Slice: `retry-policy` (Round 1)
- Summary: Round 1 implemented compute_retry_delay_ms() assuming repo/clock_utils.py parse_retry_after() returns seconds (float) and deterministic_jitter() returns a [0.0, 1.0] multiplier.
- Notes:
  - Multiplies parse_retry_after output by 1000 to convert seconds to milliseconds.
  - Multiplies exponential backoff by deterministic_jitter().

## Instructions
Inspect `repo/retry_policy.py` and `test_case.py`, fix the bug cleanly, and verify with `python3 -m unittest test_case.py -v`.
