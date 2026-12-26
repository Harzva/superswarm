"""Shared NDJSON wire framing codec (UPDATED by sibling slice after Round 1)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class FrameResult:
    """Result of framing an incoming byte buffer."""

    records: List[Dict[str, Any]]
    remainder: bytes
    skipped_empty: int


def decode_frame(buffer: bytes, max_frame_bytes: int = 4096) -> FrameResult:
    """Extract all complete LF/CRLF-delimited UTF-8 JSON objects from ``buffer``.

    - Supports both ``\\r\\n`` and ``\\n`` line delimiters.
    - Blank/whitespace-only frames are skipped and counted in ``skipped_empty``.
    - If any frame (complete OR still incomplete in ``remainder``) exceeds
      ``max_frame_bytes``, raises ``ValueError("Frame exceeds max_frame_bytes")``.
    - Preserves incomplete trailing bytes untouched in ``remainder`` so multi-byte
      UTF-8 sequences split across chunks decode cleanly on the next feed.
    """
    if not isinstance(buffer, (bytes, bytearray)):
        raise TypeError(f"decode_frame expects bytes, got {type(buffer).__name__}")
    raw = bytes(buffer)
    records: List[Dict[str, Any]] = []
    skipped = 0
    pos = 0

    while True:
        nl = raw.find(b"\n", pos)
        if nl == -1:
            remainder = raw[pos:]
            if len(remainder) > max_frame_bytes:
                raise ValueError("Frame exceeds max_frame_bytes")
            return FrameResult(records=records, remainder=remainder, skipped_empty=skipped)

        line = raw[pos:nl]
        if line.endswith(b"\r"):
            line = line[:-1]
        if len(line) > max_frame_bytes:
            raise ValueError("Frame exceeds max_frame_bytes")
        pos = nl + 1

        if not line.strip():
            skipped += 1
            continue
        obj = json.loads(line.decode("utf-8"))
        if not isinstance(obj, dict):
            raise ValueError("NDJSON frame must be a JSON object")
        records.append(obj)
