"""Module 12: Circuit Breaker State Machine with Sliding Failure Window.

Implementation Specification
----------------------------
Implement ``CLOSED``, ``OPEN``, ``HALF_OPEN``, ``CircuitOpenError``,
``CircuitBreaker``, and ``run_task(payload)`` using only the Python stdlib.

States:
- ``CLOSED = "CLOSED"``
- ``OPEN = "OPEN"``
- ``HALF_OPEN = "HALF_OPEN"``

``CircuitOpenError(RuntimeError)``:
- Raised by ``CircuitBreaker.call()`` when ``allow_request()`` returns ``False``.

``CircuitBreaker`` contract:
- ``__init__(self, failure_threshold: int = 3, window_seconds: float = 60.0,
  recovery_timeout: float = 30.0, success_threshold: int = 2,
  half_open_max_calls: int = 1, clock: Callable[[], float] = time.monotonic)``:
  - Validate ``failure_threshold >= 1``, ``window_seconds > 0``,
    ``recovery_timeout > 0``, ``success_threshold >= 1``,
    ``half_open_max_calls >= 1`` (else raise ``ValueError``).
  - Starts in ``CLOSED`` with ``transitions = 0``, ``rejected_calls = 0``.
- ``@property def state(self) -> str``:
  - If currently ``OPEN`` and ``clock() - opened_at >= recovery_timeout``:
    transition to ``HALF_OPEN``, increment ``transitions`` by 1, reset
    ``half_open_successes = 0`` and ``half_open_in_flight = 0``.
  - Return current state string.
- ``allow_request(self) -> bool``:
  - Check ``current = self.state`` (triggers OPEN -> HALF_OPEN timeout check).
  - If ``CLOSED``: return ``True``.
  - If ``OPEN``: increment ``rejected_calls`` and return ``False``.
  - If ``HALF_OPEN``:
    - If ``half_open_in_flight < half_open_max_calls``:
      increment ``half_open_in_flight`` and return ``True``.
    - Else: increment ``rejected_calls`` and return ``False``.
- ``record_success(self) -> None``:
  - Check ``current = self.state``.
  - If ``HALF_OPEN``:
    - Decrement ``half_open_in_flight`` (floored at 0).
    - Increment ``half_open_successes``.
    - If ``half_open_successes >= success_threshold``:
      transition to ``CLOSED``, clear failure timestamps, reset
      ``half_open_successes = 0``, ``half_open_in_flight = 0``,
      increment ``transitions`` by 1.
  - If ``CLOSED``:
    - Prune failure timestamps strictly older than ``clock() - window_seconds``.
- ``record_failure(self) -> None``:
  - Check ``current = self.state``.
  - Let ``now = float(clock())``.
  - If ``HALF_OPEN``:
    - Immediately transition back to ``OPEN``, set ``opened_at = now``,
      reset ``half_open_successes = 0`` and ``half_open_in_flight = 0``,
      increment ``transitions`` by 1.
  - If ``CLOSED``:
    - Append ``now`` to failure timestamps and prune timestamps strictly
      ``< now - window_seconds``.
    - If ``len(failure_timestamps) >= failure_threshold``:
      transition to ``OPEN``, set ``opened_at = now``, increment ``transitions`` by 1.
- ``call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any``:
  - If not ``self.allow_request()``, raise ``CircuitOpenError("Circuit is open")``.
  - Try ``result = fn(*args, **kwargs)``; on exception call ``self.record_failure()``
    and re-raise; on normal return call ``self.record_success()`` and return ``result``.
- ``metrics(self) -> Dict[str, Any]``:
  - Evaluates ``st = self.state`` and prunes expired failures relative to ``clock()``.
  - Returns:
    ``{"state": st, "recent_failures": int, "rejected_calls": int,
      "transitions": int, "half_open_successes": int}``.

``run_task(payload)`` contract:
- Input payload:
  ``{"config": Optional[Dict[str, Any]],
    "events": [{"at": float, "action": "success"|"failure"|"check"}]}``
  - Uses deterministic clock starting at ``payload.get("start_time", 0.0)``
    (or first event ``"at"`` if no ``start_time``).
  - For each event:
    - Advances clock to ``event["at"]``.
    - If ``action == "check"``: record ``{"at": at, "action": "check", "allowed": None, "state_after": cb.state}``.
    - If ``action in ("success", "failure")``: call ``allowed = cb.allow_request()``;
      if ``allowed``, call ``cb.record_success()`` or ``cb.record_failure()``;
      record ``{"at": at, "action": action, "allowed": allowed, "state_after": cb.state}``.
- Returns: ``{"trace": List[Dict[str, Any]], "metrics": cb.metrics()}``.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List

from src.core.types import ModuleSpec

CLOSED = "CLOSED"
OPEN = "OPEN"
HALF_OPEN = "HALF_OPEN"


class CircuitOpenError(RuntimeError):
    """Raised when a call is rejected by an OPEN or saturated HALF_OPEN breaker."""


class CircuitBreaker:
    """Sliding-window circuit breaker state machine (CLOSED -> OPEN -> HALF_OPEN)."""

    def __init__(
        self,
        failure_threshold: int = 3,
        window_seconds: float = 60.0,
        recovery_timeout: float = 30.0,
        success_threshold: int = 2,
        half_open_max_calls: int = 1,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        raise NotImplementedError("Implement CircuitBreaker.__init__")

    @property
    def state(self) -> str:
        raise NotImplementedError("Implement CircuitBreaker.state")

    def allow_request(self) -> bool:
        raise NotImplementedError("Implement CircuitBreaker.allow_request")

    def record_success(self) -> None:
        raise NotImplementedError("Implement CircuitBreaker.record_success")

    def record_failure(self) -> None:
        raise NotImplementedError("Implement CircuitBreaker.record_failure")

    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError("Implement CircuitBreaker.call")

    def metrics(self) -> Dict[str, Any]:
        raise NotImplementedError("Implement CircuitBreaker.metrics")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Simulate a timeline of circuit breaker calls and recovery transitions."""
    raise NotImplementedError("Implement mod_12_circuit_breaker.run_task")


MODULE_SPEC = ModuleSpec(
    name="circuit_breaker",
    version="1.0.0",
    description="Circuit breaker state machine (CLOSED/OPEN/HALF_OPEN) with sliding failure window",
    entry_fn=run_task,
    module_path="src.modules.mod_12_circuit_breaker",
    capabilities=("circuit_breaker", "sliding_window", "half_open_recovery"),
)
