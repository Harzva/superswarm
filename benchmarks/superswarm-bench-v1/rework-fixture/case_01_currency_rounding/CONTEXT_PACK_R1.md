# CONTEXT_PACK · bench-rework-case-01
- **Checked**: `2026-12-26T19:12:05.976761+00:00` | **Git HEAD**: `f4d040608018` | **Elapsed**: `227.41 ms`
- **Freshness**: `1` STALE · `0` MISSING · `1` FRESH · `0` UNSTAMPED | `3` dead ends · `1` open risks
- **Rule**: Re-read any `STALE` or `MISSING` file from disk before relying on prior handoff claims.

## 1. STALE / MISSING Warnings
- [STALE (sha drifted since 1a2b3c4d)] (invoice-calc) `repo/money.py` — Re-read before relying.

## 2. Dead Ends (Do Not Repeat)
- [invoice-calc] Casting Money.units to int and passing raw int to money.apply_rate() fails TypeError and breaks multi-currency JPY (0 decimals) and KWD (3 decimals) formatting.
- [invoice-calc] Computing tax on summed Python float prices instead of integer minor-unit Money objects fails the penny-exact 0.10 + 0.20 + 0.05 rounding regression test.
- [invoice-calc R1] Post-R1 integration tests failed after sibling slice merged updates.

## 3. Open Risks & Known Gaps
- [invoice-calc] Zero-decimal (JPY) and three-decimal (KWD) currencies were not covered in R1 smoke tests.

## 4. Verified Slice Pointers
- [invoice-calc R1 · review] verified=1 · Round 1 implemented calculate_invoice() using repo/money.py where to_minor_units(amount) returned raw integer cents (int) and apply_rate(cents, bps) took integer cents with 2-decim
