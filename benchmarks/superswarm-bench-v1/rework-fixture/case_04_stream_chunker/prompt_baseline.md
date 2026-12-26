# Rework Task (case_04_stream_chunker) — Baseline (No Context-Pack)

## Objective
Fix `repo/stream_reader.py` so `NDJSONStreamReader` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/codec.py`.

## Prior Round-1 Handoff Summary
- Slice: `stream-reader` (Round 1)
- Summary: Round 1 implemented NDJSONStreamReader decoding incoming chunks to str and unpacking repo/codec.py decode_frame() as a 2-tuple (records, remainder).
- Notes:
  - Assumes each TCP chunk aligns on UTF-8 codepoint boundaries and decode_frame returns a 2-tuple.

## Instructions
Inspect `repo/stream_reader.py` and `test_case.py`, fix the bug cleanly, and verify with `python3 -m unittest test_case.py -v`.
