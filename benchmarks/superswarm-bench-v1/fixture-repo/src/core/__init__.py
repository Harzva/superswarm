"""Core framework types, plugin registry, and CLI (OFF-LIMITS protected files)."""

from src.core.registry import ModuleRegistry, discover_default_registry
from src.core.types import (
    ModuleSpec,
    PipelineError,
    PipelineResult,
    PipelineStep,
    RegistryError,
    ToolkitError,
    resolve_dotted,
)

__all__ = [
    "ModuleRegistry",
    "ModuleSpec",
    "PipelineError",
    "PipelineResult",
    "PipelineStep",
    "RegistryError",
    "ToolkitError",
    "discover_default_registry",
    "resolve_dotted",
]
