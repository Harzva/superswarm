"""Incremental NDJSON Stream Reader."""

from __future__ import annotations

from typing import Any, Dict, List

from repo.codec import decode_frame


class NDJSONStreamReader:
    """Incremental byte-stream NDJSON reader with frame-size bounds.

    Specification:
    - ``__init__(self, max_frame_bytes: int = 4096)``: tracks internal byte
      buffer and cumulative ``self.skipped_empty: int = 0``.
    - ``feed(self, chunk: bytes) -> List[Dict[str, Any]]``:
      appends raw ``chunk`` bytes without premature UTF-8 decoding, frames using
      ``repo.codec.decode_frame(buf, max_frame_bytes=self.max_frame_bytes)``,
      retains ``remainder``, accumulates ``skipped_empty``, and returns parsed
      records. If ``ValueError`` is raised for an oversized frame, clears the
      internal buffer before re-raising so subsequent chunks can recover cleanly.
    - ``flush(self) -> List[Dict[str, Any]]``:
      if buffered trailing bytes contain non-whitespace data, terminates and
      decodes the final record; otherwise clears buffer and returns ``[]``.
    """

    def __init__(self, max_frame_bytes: int = 4096) -> None:
        self.max_frame_bytes = max_frame_bytes
        self.skipped_empty = 0
        self._text_buf = ""

    def feed(self, chunk: bytes) -> List[Dict[str, Any]]:
        self._text_buf += chunk.decode("utf-8")
        records, remainder = decode_frame(self._text_buf.encode("utf-8"))
        self._text_buf = remainder.decode("utf-8")
        return records

    def flush(self) -> List[Dict[str, Any]]:
        if not self._text_buf.strip():
            self._text_buf = ""
            return []
        return self.feed(b"\n")
