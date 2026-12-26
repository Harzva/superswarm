"""Shared immutable contracts and pipeline types (OFF-LIMITS)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


class ToolkitError(Exception):
    """Base exception for SuperSwarm-Bench toolkit core operations."""


class RegistryError(ToolkitError):
    """Raised when registering or looking up a toolkit module fails."""


class PipelineError(ToolkitError):
    """Raised when a cross-module pipeline step fails or binding is invalid."""


@dataclass(frozen=True)
class ModuleSpec:
    """Declarative specification exported by each module in ``src.modules``."""

    name: str
    version: str
    description: str
    entry_fn: Callable[[Dict[str, Any]], Dict[str, Any]]
    module_path: str = ""
    capabilities: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "module_path": self.module_path,
            "capabilities": list(self.capabilities),
        }


@dataclass(frozen=True)
class PipelineStep:
    """One invocation step in a cross-module registry pipeline."""

    module: str
    payload: Dict[str, Any] = field(default_factory=dict)
    bind_from_prev: Optional[Dict[str, str]] = None


@dataclass
class PipelineResult:
    """Structured result returned by ``ModuleRegistry.run_pipeline``."""

    ok: bool
    steps_executed: int
    outputs: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "steps_executed": self.steps_executed,
            "outputs": self.outputs,
            "error": self.error,
        }


def resolve_dotted(data: Dict[str, Any], dotted_path: str) -> Any:
    """Resolve a dot-separated path against nested dicts/lists.

    Examples:
        resolve_dotted({"stats": {"hits": 3}}, "stats.hits") -> 3
        resolve_dotted({"items": ["a", "b"]}, "items.1") -> "b"
    """
    if not dotted_path:
        raise PipelineError("Binding path must be non-empty")
    current: Any = data
    for segment in dotted_path.split("."):
        if isinstance(current, dict) and segment in current:
            current = current[segment]
        elif isinstance(current, (list, tuple)) and segment.isdigit():
            idx = int(segment)
            if 0 <= idx < len(current):
                current = current[idx]
            else:
                raise PipelineError(
                    f"Index {idx} out of range while resolving {dotted_path!r}"
                )
        else:
            raise PipelineError(
                f"Cannot resolve segment {segment!r} in binding path {dotted_path!r}"
            )
    return current
