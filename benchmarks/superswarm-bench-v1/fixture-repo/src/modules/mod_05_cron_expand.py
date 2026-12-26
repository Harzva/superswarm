"""Module 05: 5-Field Cron Expression Parser & Next-N Occurrence Iterator.

Implementation Specification
----------------------------
Implement ``CronSchedule``, ``parse_cron``, ``matches``, ``next_occurrences``,
and ``run_task(payload)`` using only the Python standard library.

Cron syntax (5 whitespace-separated fields):
  ``minute hour day_of_month month day_of_week``
- Valid numeric bounds:
  - ``minute``:       0..59
  - ``hour``:         0..23
  - ``day_of_month``: 1..31
  - ``month``:        1..12
  - ``day_of_week``:  0..6 (Sunday=0, Monday=1, ..., Saturday=6; accept ``7`` as
    alias for ``0`` Sunday, normalized to ``0``). Note: Python ``dt.weekday()``
    uses Monday=0..Sunday=6, so cron DOW is ``(dt.weekday() + 1) % 7``.
- Per-field item syntax (comma-separated list, no empty items):
  - ``*``            -> all values in ``[min_val, max_val]``
  - ``*/step``       -> ``range(min_val, max_val + 1, step)``
  - ``a``            -> single integer ``a``
  - ``a-b``          -> inclusive range ``a..b`` (raise ``ValueError`` if ``a > b``)
  - ``a-b/step``     -> ``range(a, b + 1, step)``
  - ``a/step``       -> ``range(a, max_val + 1, step)``
  - ``step`` MUST be a positive integer ``>= 1``; out-of-range values or invalid
    field count (!= 5) raise ``ValueError``.
- Vixie Cron DOM / DOW interaction rule:
  - Track ``dom_wildcard = (raw_dom_field == "*")`` and
    ``dow_wildcard = (raw_dow_field == "*")``.
  - If BOTH ``dom_wildcard`` and ``dow_wildcard`` are ``False`` (both restricted),
    a calendar day matches if ``(dt.day in days_of_month) OR (cron_dow in days_of_week)``.
  - Otherwise (at least one is ``"*"``), a calendar day matches iff
    ``(dt.day in days_of_month) AND (cron_dow in days_of_week)``.

Functions:
- ``parse_cron(expr: str) -> CronSchedule``
- ``matches(schedule: Union[str, CronSchedule], dt: datetime) -> bool``:
  - Checks whether ``dt``'s month, day (with DOM/DOW rule), hour, and minute
    match ``schedule``.
- ``next_occurrences(expr: str, start: datetime, count: int) -> List[datetime]``:
  - If ``count < 0`` raise ``ValueError``; if ``count == 0`` return ``[]``.
  - Starts searching STRICTLY AFTER ``start``: specifically at
    ``start.replace(second=0, microsecond=0) + timedelta(minutes=1)``,
    preserving ``start.tzinfo``.
  - Must skip non-matching months/days/hours efficiently so sparse schedules
    like ``"0 0 29 2 *"`` (leap day) resolve quickly.
  - If no match exists within an 8-year search horizon (e.g. ``"0 0 31 2 *"``),
    raise ``ValueError("No matching timestamp within search horizon")``.

``run_task(payload)`` contract:
- Input payload: ``{"expr": str, "start_iso": str, "count": int}``
- Returns: ``{"occurrences": [dt.isoformat() for dt in next_occurrences(...)]}``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, FrozenSet, List, Union

from src.core.types import ModuleSpec


@dataclass(frozen=True)
class CronSchedule:
    """Parsed 5-field cron schedule."""

    minutes: FrozenSet[int]
    hours: FrozenSet[int]
    days_of_month: FrozenSet[int]
    months: FrozenSet[int]
    days_of_week: FrozenSet[int]
    dom_wildcard: bool
    dow_wildcard: bool


def parse_cron(expr: str) -> CronSchedule:
    raise NotImplementedError("Implement mod_05_cron_expand.parse_cron")


def matches(schedule: Union[str, CronSchedule], dt: datetime) -> bool:
    raise NotImplementedError("Implement mod_05_cron_expand.matches")


def next_occurrences(expr: str, start: datetime, count: int) -> List[datetime]:
    raise NotImplementedError("Implement mod_05_cron_expand.next_occurrences")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Expand the next N matching ISO timestamps for a 5-field cron expression."""
    raise NotImplementedError("Implement mod_05_cron_expand.run_task")


MODULE_SPEC = ModuleSpec(
    name="cron_expand",
    version="1.0.0",
    description="5-field Vixie cron parser and next-N matching timestamp iterator",
    entry_fn=run_task,
    module_path="src.modules.mod_05_cron_expand",
    capabilities=("cron_parse", "cron_match", "next_occurrences"),
)
