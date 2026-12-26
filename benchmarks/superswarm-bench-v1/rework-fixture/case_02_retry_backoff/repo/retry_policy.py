"""HTTP Retry Policy (BROKEN: still uses pre-drift Round-1 seconds & multiplier assumptions)."""

from __future__ import annotations

from typing import Optional

from repo.clock_utils import deterministic_jitter, parse_retry_after

RETRYABLE_STATUSES = frozenset({408, 429, 500, 502, 503, 504})


def compute_retry_delay_ms(
    status_code: int,
    attempt: int,
    *,
    retry_after: Optional[str] = None,
    now_epoch_ms: int = 0,
    base_delay_ms: int = 200,
    min_delay_ms: int = 50,
    max_delay_ms: int = 5000,
    seed: str = "default",
) -> Optional[int]:
    """Compute retry delay in milliseconds or ``None`` if status is not retryable.

    Specification:
    - If ``status_code`` is not in ``RETRYABLE_STATUSES``: return ``None``.
    - If ``retry_after`` parses via ``parse_retry_after(retry_after, now_epoch_ms)``
      to a non-None millisecond integer ``ra_ms``: return ``min(max_delay_ms, max(0, ra_ms))``.
    - Otherwise compute capped exponential backoff:
      ``capped = min(max_delay_ms, base_delay_ms * (2 ** attempt))``
      add signed jitter ``deterministic_jitter(attempt, capped, seed=seed)``,
      and clamp result to ``[min_delay_ms, max_delay_ms]``.
    """
    if status_code not in RETRYABLE_STATUSES:
        return None

    if retry_after is not None:
        sec = parse_retry_after(retry_after, now_epoch_ms)
        if sec is not None:
            return int(sec * 1000)

    exp_ms = base_delay_ms * (2 ** attempt)
    jitter_mult = deterministic_jitter(attempt, exp_ms, seed=seed)
    return int(exp_ms * jitter_mult)
