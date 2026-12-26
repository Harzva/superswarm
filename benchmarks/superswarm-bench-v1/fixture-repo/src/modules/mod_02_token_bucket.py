"""Module 02: Token-Bucket Rate Limiter with Deterministic Clock.

Implementation Specification
----------------------------
Implement ``TokenBucket`` and ``run_task(payload)`` using only the Python
standard library.

``TokenBucket`` contract:
- ``__init__(self, capacity: float, refill_rate: float,
  initial_tokens: Optional[float] = None,
  clock: Callable[[], float] = time.monotonic)``
  - ``capacity`` must be ``> 0`` (else raise ``ValueError``).
  - ``refill_rate`` (tokens per second) must be ``>= 0`` (else raise ``ValueError``).
  - ``initial_tokens`` defaults to ``capacity``; must satisfy
    ``0 <= initial_tokens <= capacity`` (else raise ``ValueError``).
  - Records initial clock timestamp ``last_ts = float(clock())``.
- Refill rule:
  - Whenever inspecting or consuming tokens, read ``now = float(clock())``.
  - If ``now > last_ts``: add ``(now - last_ts) * refill_rate`` tokens, capped
    at ``capacity``, and set ``last_ts = now``.
  - Backward clock jumps (``now < last_ts``) MUST NOT remove tokens or move
    ``last_ts`` backward.
- ``tokens(self) -> float``:
  - Performs refill and returns current available tokens (float).
- ``consume(self, cost: float = 1.0) -> bool``:
  - If ``cost < 0``, raise ``ValueError``.
  - Performs refill first.
  - If ``cost == 0``, return ``True``.
  - If ``cost > capacity``, return ``False`` without modifying tokens.
  - If ``available + 1e-12 >= cost``: deduct ``cost`` (clamped to ``>= 0.0``)
    and return ``True``; otherwise deduct nothing and return ``False``.
- ``wait_time(self, cost: float = 1.0) -> float``:
  - If ``cost < 0``, raise ``ValueError``.
  - If ``cost > capacity``, raise ``ValueError("cost exceeds bucket capacity")``.
  - Performs refill first.
  - If ``available + 1e-12 >= cost``, return ``0.0``.
  - If ``refill_rate == 0``, return ``math.inf``.
  - Otherwise return ``(cost - available) / refill_rate``.
- ``consume_or_wait(self, cost: float = 1.0) -> Tuple[bool, float]``:
  - If ``cost < 0``, raise ``ValueError``.
  - If ``cost > capacity``, return ``(False, math.inf)`` (do NOT raise).
  - If ``consume(cost)`` returns ``True``, return ``(True, 0.0)``.
  - Otherwise return ``(False, self.wait_time(cost))``.

``run_task(payload)`` contract:
- Input payload:
  ``{"capacity": float, "refill_rate": float, "initial_tokens": Optional[float],
    "start_time": float (default 0.0),
    "requests": [{"at": float, "cost": float (default 1.0)}]}``
  - For each request, advances internal clock to ``req["at"]`` and calls
    ``consume_or_wait(cost)``.
  - If returned wait time is ``math.inf``, serialize ``"wait_time"`` as ``None``
    in the JSON-friendly dict; otherwise float rounded or exact float.
- Returns:
  ``{"outcomes": [{"at": float, "cost": float, "allowed": bool,
                   "wait_time": Optional[float], "remaining": float}],
    "allowed_count": int, "denied_count": int}``.
"""

from __future__ import annotations

import math
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.core.types import ModuleSpec


class TokenBucket:
    """Deterministic token-bucket rate limiter supporting burst cap and wait calculation."""

    def __init__(
        self,
        capacity: float,
        refill_rate: float,
        initial_tokens: Optional[float] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        raise NotImplementedError("Implement TokenBucket.__init__")

    def tokens(self) -> float:
        raise NotImplementedError("Implement TokenBucket.tokens")

    def consume(self, cost: float = 1.0) -> bool:
        raise NotImplementedError("Implement TokenBucket.consume")

    def wait_time(self, cost: float = 1.0) -> float:
        raise NotImplementedError("Implement TokenBucket.wait_time")

    def consume_or_wait(self, cost: float = 1.0) -> Tuple[bool, float]:
        raise NotImplementedError("Implement TokenBucket.consume_or_wait")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Simulate a sequence of timestamped rate-limit requests."""
    raise NotImplementedError("Implement mod_02_token_bucket.run_task")


MODULE_SPEC = ModuleSpec(
    name="token_bucket",
    version="1.0.0",
    description="Token-bucket rate limiter with burst cap, refill rate, and wait-time calc",
    entry_fn=run_task,
    module_path="src.modules.mod_02_token_bucket",
    capabilities=("rate_limit", "burst", "wait_time"),
)
