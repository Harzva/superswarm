"""Module 09: Deterministic Unified Diff Generator & Strict Hunk Patch Applier.

Implementation Specification
----------------------------
Implement ``PatchError``, ``DiffHunk``, ``generate_hunks``,
``format_unified_diff``, ``parse_unified_diff``, ``apply_patch``,
``reverse_patch``, and ``run_task(payload)`` using only the Python stdlib.

Line convention:
- Input ``old_lines`` and ``new_lines`` are sequences of strings WITHOUT
  trailing newline characters (e.g. ``["alpha", "beta"]``).

``PatchError(ValueError)``:
- Raised when parsing a malformed unified diff or when applying a patch whose
  hunk ranges, counts, context lines, or removed lines do not match ``old_lines``.

``DiffHunk`` dataclass:
- ``old_start: int`` (1-based line number; ``0`` when ``old_count == 0`` on pure insert at file start)
- ``old_count: int``
- ``new_start: int`` (1-based line number; ``0`` when ``new_count == 0`` on pure delete to empty)
- ``new_count: int``
- ``lines: Tuple[str, ...]`` — each element starts with ``" "`` (context),
  ``"-"`` (deleted from old), or ``"+"`` (inserted in new).

Functions:
- ``generate_hunks(old_lines: Sequence[str], new_lines: Sequence[str], context: int = 3) -> List[DiffHunk]``:
  - ``context < 0`` raises ``ValueError``.
  - If ``list(old_lines) == list(new_lines)``, returns ``[]``.
  - Computes a deterministic LCS-based diff and groups edits into unified diff
    hunks with up to ``context`` unchanged lines before and after each edit
    block; adjacent/overlapping context regions MUST merge into a single hunk.
  - Line numbering follows standard unified diff rules:
    - For a non-empty range starting at 0-based index ``idx``, start is ``idx + 1``.
    - For a 0-length old range inserted before 0-based index ``idx``, ``old_start = idx``
      (so inserting at the very beginning of a file has ``old_start = 0, old_count = 0``).
    - Similarly for a 0-length new range at 0-based index ``idx``, ``new_start = idx``.
- ``format_unified_diff(old_lines, new_lines, fromfile="a", tofile="b", context=3) -> str``:
  - Returns ``""`` if there are no hunks.
  - Otherwise emits:
    ``--- {fromfile}\\n+++ {tofile}\\n`` followed by each hunk header
    ``@@ -{h.old_start},{h.old_count} +{h.new_start},{h.new_count} @@`` and its
    prefixed lines joined by ``"\\n"`` (ending with a trailing ``"\\n"``).
- ``parse_unified_diff(patch_text: str) -> List[DiffHunk]``:
  - Empty/whitespace-only input returns ``[]``.
  - Skips optional ``--- `` / ``+++ `` file headers.
  - Parses each ``@@ -old_start[,old_count] +new_start[,new_count] @@`` header
    (omitted count defaults to ``1``).
  - Validates that every hunk body line starts with ``" "``, ``"-"``, or ``"+"``,
    and that ``count(" " or "-") == old_count`` and ``count(" " or "+") == new_count``
    (else raises ``PatchError``).
- ``apply_patch(old_lines: Sequence[str], patch_text: str) -> List[str]``:
  - Empty patch returns ``list(old_lines)``.
  - Strictly verifies every hunk's position (no out-of-bounds, no overlapping
    hunks) and verifies EVERY context (``" "``) and removal (``"-"``) line equals
    the corresponding line in ``old_lines`` (else raises ``PatchError``).
  - Returns the patched ``List[str]``.
- ``reverse_patch(patch_text: str) -> str``:
  - Produces the exact inverse unified diff: swaps ``--- ``/``+++ `` header
    names (if present), swaps ``old`` and ``new`` hunk coordinates, and flips
    ``"-"`` <-> ``"+"`` lines so ``apply_patch(new, reverse_patch(p)) == old``.

``run_task(payload)`` contract:
- Default mode (``payload.get("mode", "diff") == "diff"``):
  - Input: ``{"old_lines": List[str], "new_lines": List[str], "context": int (default 3),
              "fromfile": str (default "a"), "tofile": str (default "b")}``
  - Returns: ``{"patch": str, "hunk_count": int, "roundtrip_ok": bool}``.
- Apply mode (``payload.get("mode") == "apply"``):
  - Input: ``{"mode": "apply", "old_lines": List[str], "patch": str}``
  - Returns: ``{"lines": List[str]}``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence, Tuple

from src.core.types import ModuleSpec


class PatchError(ValueError):
    """Raised when a unified diff is malformed or fails hunk validation."""


@dataclass(frozen=True)
class DiffHunk:
    """Single unified diff hunk."""

    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: Tuple[str, ...]


def generate_hunks(
    old_lines: Sequence[str],
    new_lines: Sequence[str],
    context: int = 3,
) -> List[DiffHunk]:
    raise NotImplementedError("Implement mod_09_line_diff.generate_hunks")


def format_unified_diff(
    old_lines: Sequence[str],
    new_lines: Sequence[str],
    fromfile: str = "a",
    tofile: str = "b",
    context: int = 3,
) -> str:
    raise NotImplementedError("Implement mod_09_line_diff.format_unified_diff")


def parse_unified_diff(patch_text: str) -> List[DiffHunk]:
    raise NotImplementedError("Implement mod_09_line_diff.parse_unified_diff")


def apply_patch(old_lines: Sequence[str], patch_text: str) -> List[str]:
    raise NotImplementedError("Implement mod_09_line_diff.apply_patch")


def reverse_patch(patch_text: str) -> str:
    raise NotImplementedError("Implement mod_09_line_diff.reverse_patch")


def run_task(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Generate or apply deterministic unified line diffs."""
    raise NotImplementedError("Implement mod_09_line_diff.run_task")


MODULE_SPEC = ModuleSpec(
    name="line_diff",
    version="1.0.0",
    description="Deterministic unified diff generator, hunk parser, strict patch applier & reverser",
    entry_fn=run_task,
    module_path="src.modules.mod_09_line_diff",
    capabilities=("unified_diff", "parse_hunks", "apply_patch", "reverse_patch"),
)
