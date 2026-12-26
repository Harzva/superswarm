"""Shared retry clock utilities (UPDATED by sibling slice after Round 1)."""

from __future__ import annotations

import hashlib
from email.utils import parsedate_to_datetime
from typing import Optional


def parse_retry_after(
    header_value: Optional[str],
    now_epoch_ms: int = 0,
) -> Optional[int]:
    """Parse HTTP Retry-After header and return delay in MILLISECONDS (int).

    Supports:
    - Non-negative integer seconds string (e.g. ``"3"`` -> ``3000`` ms)
    - RFC 2822 HTTP-date string (returns ``max(0, target_epoch_ms - now_epoch_ms)``)
    Returns ``None`` if header is empty or unparseable.
    """
    if header_value is None:
        return None
    raw = header_value.strip()
    if not raw:
        return None
    if raw.isdigit():
        return int(raw) * 1000
    try:
        dt = parsedate_to_datetime(raw)
        target_ms = int(dt.timestamp() * 1000)
        return max(0, target_ms - int(now_epoch_ms))
    except Exception:
        return None


def deterministic_jitter(attempt: int, base_ms: int, seed: str = "default") -> int:
    """Return a deterministic SIGNED millisecond jitter offset in ``[-span, +span]``
    where ``span = base_ms // 4``.
    """
    span = max(0, int(base_ms) // 4)
    if span == 0:
        return 0
    digest = hashlib.sha256(f"{seed}:{attempt}".encode("utf-8")).digest()
    val = int.from_bytes(digest[:4], "big")
    return (val % (2 * span + 1)) - span
