"""Auto-discovering plugin registry and pipeline runner (OFF-LIMITS)."""

from __future__ import annotations

import copy
import importlib
import pkgutil
from typing import Any, Dict, List, Optional, Sequence

from src.core.types import (
    ModuleSpec,
    PipelineError,
    PipelineResult,
    PipelineStep,
    RegistryError,
    resolve_dotted,
)


class ModuleRegistry:
    """Registry that discovers and executes independent toolkit modules."""

    def __init__(self) -> None:
        self._specs: Dict[str, ModuleSpec] = {}

    def register(self, spec: ModuleSpec, *, overwrite: bool = False) -> ModuleSpec:
        if not isinstance(spec, ModuleSpec):
            raise RegistryError(f"Expected ModuleSpec, got {type(spec).__name__}")
        if not spec.name or not isinstance(spec.name, str):
            raise RegistryError("ModuleSpec.name must be a non-empty string")
        if not callable(spec.entry_fn):
            raise RegistryError(f"ModuleSpec {spec.name!r} entry_fn is not callable")
        if spec.name in self._specs and not overwrite:
            raise RegistryError(f"Module {spec.name!r} is already registered")
        self._specs[spec.name] = spec
        return spec

    def has(self, name: str) -> bool:
        return name in self._specs

    def get(self, name: str) -> ModuleSpec:
        if name not in self._specs:
            raise RegistryError(f"Unknown module: {name!r}")
        return self._specs[name]

    def list_specs(self) -> List[ModuleSpec]:
        return [self._specs[k] for k in sorted(self._specs.keys())]

    def list_names(self) -> List[str]:
        return sorted(self._specs.keys())

    def invoke(self, name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        spec = self.get(name)
        if not isinstance(payload, dict):
            raise PipelineError(
                f"Payload for module {name!r} must be a dict, got {type(payload).__name__}"
            )
        result = spec.entry_fn(copy.deepcopy(payload))
        if not isinstance(result, dict):
            raise PipelineError(
                f"Module {name!r} must return a dict, got {type(result).__name__}"
            )
        return result

    def run_pipeline(
        self,
        steps: Sequence[PipelineStep],
        *,
        raise_on_error: bool = False,
    ) -> PipelineResult:
        outputs: List[Dict[str, Any]] = []
        for idx, step in enumerate(steps):
            merged_payload = copy.deepcopy(step.payload)
            try:
                if step.bind_from_prev:
                    if idx == 0:
                        raise PipelineError(
                            f"Step 0 ({step.module!r}) cannot use bind_from_prev"
                        )
                    prev_output = outputs[-1]
                    for target_key, source_path in step.bind_from_prev.items():
                        merged_payload[target_key] = copy.deepcopy(
                            resolve_dotted(prev_output, source_path)
                        )
                out = self.invoke(step.module, merged_payload)
                outputs.append(out)
            except Exception as exc:
                if raise_on_error:
                    raise
                return PipelineResult(
                    ok=False,
                    steps_executed=idx,
                    outputs=outputs,
                    error=f"step {idx} ({step.module}): {type(exc).__name__}: {exc}",
                )
        return PipelineResult(ok=True, steps_executed=len(outputs), outputs=outputs)

    def discover(
        self,
        package_name: str = "src.modules",
        *,
        overwrite: bool = False,
    ) -> List[str]:
        """Auto-discover all ``mod_*`` plugins in ``package_name``."""
        pkg = importlib.import_module(package_name)
        pkg_path = getattr(pkg, "__path__", None)
        if pkg_path is None:
            raise RegistryError(f"Package {package_name!r} has no __path__")

        discovered: List[str] = []
        for mod_info in sorted(pkgutil.iter_modules(pkg_path), key=lambda m: m.name):
            if not mod_info.name.startswith("mod_"):
                continue
            full_name = f"{package_name}.{mod_info.name}"
            module = importlib.import_module(full_name)
            spec: Optional[ModuleSpec] = None
            if hasattr(module, "get_spec") and callable(module.get_spec):
                spec = module.get_spec()
            elif hasattr(module, "MODULE_SPEC"):
                spec = module.MODULE_SPEC
            if spec is None:
                raise RegistryError(
                    f"Module {full_name!r} does not expose MODULE_SPEC or get_spec()"
                )
            if not spec.module_path:
                spec = ModuleSpec(
                    name=spec.name,
                    version=spec.version,
                    description=spec.description,
                    entry_fn=spec.entry_fn,
                    module_path=full_name,
                    capabilities=spec.capabilities,
                )
            self.register(spec, overwrite=overwrite)
            discovered.append(spec.name)
        return sorted(discovered)


def discover_default_registry(package_name: str = "src.modules") -> ModuleRegistry:
    """Create a fresh ``ModuleRegistry`` populated via auto-discovery."""
    reg = ModuleRegistry()
    reg.discover(package_name=package_name)
    return reg
