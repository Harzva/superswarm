# Rework Task (case_04_stream_chunker) — SuperSwarm Context-Pack Enabled

## Objective
Fix `repo/stream_reader.py` so `NDJSONStreamReader` passes all tests in `test_case.py` (run `python3 -m unittest test_case.py -v`). Do NOT edit `test_case.py` or `repo/codec.py`.

## Injected Deterministic Context-Pack (`CONTEXT_PACK_R1.md`)
```markdown
# CONTEXT_PACK · bench-rework-case-04
- **Checked**: `2026-12-26T19:12:10.607981+00:00` | **Git HEAD**: `f4d040608018` | **Elapsed**: `389.85 ms`
- **Freshness**: `1` STALE · `0` MISSING · `1` FRESH · `0` UNSTAMPED | `3` dead ends · `1` open risks
- **Rule**: Re-read any `STALE` or `MISSING` file from disk before relying on prior handoff claims.

## 1. STALE / MISSING Warnings
- [STALE (sha drifted since 4d5e6f7a)] (stream-reader) `repo/codec.py` — Re-read before relying.

## 2. Dead Ends (Do Not Repeat)
- [stream-reader] Using chunk.decode('utf-8', errors='replace') avoids UnicodeDecodeError on split chunks but corrupts multi-byte CJK/emoji payloads with U+FFFD replacement characters.
- [stream-reader] Splitting on b'\n' manually inside NDJSONStreamReader without handling CRLF, skipped_empty, or max_frame_bytes fails the CRLF, empty-count, and oversized-frame protection tests.
- [stream-reader R1] Post-R1 integration tests failed after sibling slice merged updates.

## 3. Open Risks & Known Gaps
- [stream-reader] Buffer recovery after oversized frame ValueError was not implemented in R1.

## 4. Verified Slice Pointers
- [stream-reader R1 · review] verified=1 · Round 1 implemented NDJSONStreamReader decoding incoming chunks to str and unpacking repo/codec.py decode_frame() as a 2-tuple (records, remainder).
```

## Instructions
Follow the `CONTEXT_PACK` rules: immediately re-read any `[STALE]` files from disk before editing, avoid every listed dead end, fix the target module cleanly, and verify with `python3 -m unittest test_case.py -v`.
