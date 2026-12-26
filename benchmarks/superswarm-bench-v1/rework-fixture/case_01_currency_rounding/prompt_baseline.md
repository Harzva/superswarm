# Rework Task (case_01_currency_rounding) — Baseline (No Context-Pack)

## Objective
Fix `repo/invoice.py` so `calculate_invoice()` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/money.py`.

## Prior Round-1 Handoff Summary
- Slice: `invoice-calc` (Round 1)
- Summary: Round 1 implemented calculate_invoice() using repo/money.py where to_minor_units(amount) returned raw integer cents (int) and apply_rate(cents, bps) took integer cents with 2-decimal formatting.
- Notes:
  - Assumes repo/money.py to_minor_units() returns int cents and apply_rate() accepts raw int.
  - Formats totals with 2 decimal places for USD/EUR invoices.

## Instructions
Inspect `repo/invoice.py` and `test_case.py`, fix the bug cleanly, and verify with `python3 -m unittest test_case.py -v`.
