"""Module 04: SemVer 2.0.0 Parser, Precedence Comparator, and Range Matcher.

Implementation Specification
----------------------------
Implement ``SemVer``, ``parse_semver``, ``compare_semver``, ``satisfies``,
``max_satisfying``, and ``run_task(payload)`` using only the Python stdlib.

``SemVer`` & ``parse_semver(text: str) -> SemVer``:
- Strict SemVer 2.0.0 format: ``MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]``.
  - Reject leading ``v`` (e.g. ``"v1.0.0"`` -> ``ValueError``).
  - Reject leading zeros on numeric MAJOR/MINOR/PATCH (``"01.0.0"`` -> ``ValueError``).
  - Prerelease identifiers separated by ``.``: non-empty ``[0-9A-Za-z-]+``;
    purely numeric prerelease identifiers MUST NOT have leading zeros (``"01"`` -> ``ValueError``)
    and are stored as ``int`` in ``prerelease: Tuple[Union[int, str], ...]``;
    alphanumeric identifiers are stored as ``str``.
  - Build metadata identifiers separated by ``.``: non-empty ``[0-9A-Za-z-]+``,
    stored as ``build: Tuple[str, ...]``.
- Precedence rules (SemVer 2.0.0 §11):
  - Compare ``(major, minor, patch)`` numerically.
  - A normal release has HIGHER precedence than a prerelease on the same
    ``(major, minor, patch)``: ``1.0.0 > 1.0.0-rc.1``.
  - Prereleases are compared identifier-by-identifier left to right:
    numeric ``int`` ALWAYS has lower precedence than alphanumeric ``str``;
    two ``int``s compare numerically; two ``str``s compare in ASCII sort order;
    a shorter tuple has lower precedence when all preceding identifiers match.
  - Build metadata is IGNORED for precedence comparisons:
    ``compare_semver(parse_semver("1.0.0+a"), parse_semver("1.0.0+b")) == 0``,
    and ``SemVer`` ordering operators (``==``, ``<``, ``<=``, ``>``, ``>=``)
    compare precedence (ignoring ``build``).
  - ``str(v)`` formats back to canonical ``MAJOR.MINOR.PATCH[-pre][+build]``.

``satisfies(version: Union[str, SemVer], range_expr: str) -> bool``:
- ``range_expr`` is a list of OR clauses separated by ``||``. Empty or invalid
  range syntax raises ``ValueError``.
- Each OR clause is a whitespace-separated AND set of comparators / ranges:
  - Hyphen range ``A - B`` (spaces around ``-``): equivalent to ``>=A <=B``
    (where partial ``B`` like ``1.2`` means ``<1.3.0`` and partial ``B`` like
    ``2`` means ``<3.0.0``; partial ``A`` like ``1.2`` means ``>=1.2.0``).
  - Caret ``^M.m.p[-pre]``:
    - If ``M > 0``: ``>=M.m.p[-pre] <(M+1).0.0``
    - If ``M == 0 and m > 0``: ``>=0.m.p[-pre] <0.(m+1).0``
    - If ``M == 0 and m == 0``: ``>=0.0.p[-pre] <0.0.(p+1)``
  - Tilde ``~M.m.p[-pre]``:
    - ``>=M.m.p[-pre] <M.(m+1).0``
  - Primitive comparators: ``>=``, ``<=``, ``>``, ``<``, ``=``, or bare exact
    ``M.m.p[-pre]`` (space optional after operator, e.g. ``>= 1.0.0`` or ``>=1.0.0``).
  - Wildcard ``*``: matches any non-prerelease version.
- Prerelease inclusion rule (npm semver standard):
  - If ``version`` has a non-empty ``prerelease``, it can ONLY satisfy an AND
    comparator set if AT LEAST ONE comparator in that AND set has a non-empty
    prerelease tag on the EXACT SAME ``(major, minor, patch)`` tuple as ``version``.

``max_satisfying(versions: Iterable[str], range_expr: str) -> Optional[str]``:
- Returns the highest version string (by SemVer precedence) from ``versions``
  that satisfies ``range_expr``, or ``None`` if none satisfy it.

``run_task(payload)`` contract:
- Input payload: ``{"versions": List[str], "range": str}``
- Returns:
  ``{"matched": List[str] (sorted ascending by SemVer precedence),
    "max_satisfying": Optional[str]}``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from src.core.types import ModuleSpec


@dataclass(frozen=True)
class SemVer:
    """Semantic Version 2.0.0 value object with precedence comparison."""

    major: int
    minor: int
    patch: int
    prerelease: Tuple[Union[int, str], ...] = ()
    build: Tuple[str, ...] = ()

    def __str__(self) -> str:
        raise NotImplementedError("Implement SemVer.__str__")

    def __eq__(self, other: object) -> bool:
        raise NotImplementedError("Implement SemVer.__eq__")

    def __lt__(self, other: object) -> bool:
        raise NotImplementedError("Implement SemVer.__lt__")

    def __le__(self, other: object) -> bool:
        raise NotImplementedError("Implement SemVer.__le__")

    def __gt__(self, other: object) -> bool:
        raise NotImplementedError("Implement SemVer.__gt__")

    def __ge__(self, other: object) -> bool:
        raise NotImplementedError("Implement SemVer.__ge__")


def parse_semver(text: str) -> SemVer:
    raise NotImplementedError("Implement mod_04_semver_range.parse_semver")


def compare_semver(a: Union[str, SemVer], b: Union[str, SemVer]) -> int:
    """Return -1 if a < b, 0 if a == b (precedence), +1 if a > b."""
    raise NotImplementedError("Implement mod_04_semver_range.compare_semver")


def satisfies(version: Union[str, SemVer], range_expr: str) -> bool:
    raise NotImplementedError("Implement mod_04_semver_range.satisfies")


def max_satisfying(versions: Iterable[str], range_expr: str) -> Optional[str]:
    raise NotImplementedError("Implement mod_04_semver_range.max_satisfying")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Filter candidate versions against a SemVer range and pick max_satisfying."""
    raise NotImplementedError("Implement mod_04_semver_range.run_task")


MODULE_SPEC = ModuleSpec(
    name="semver_range",
    version="1.0.0",
    description="SemVer 2.0.0 parser, comparator, and npm-style range matcher",
    entry_fn=run_task,
    module_path="src.modules.mod_04_semver_range",
    capabilities=("semver_parse", "semver_compare", "range_match"),
)
