"""Zero-dependency CLI runner for discovered toolkit modules and pipelines (OFF-LIMITS)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.registry import ModuleRegistry, discover_default_registry
from src.core.types import PipelineStep


def _parse_steps(raw_steps: Any) -> List[PipelineStep]:
    if not isinstance(raw_steps, list):
        raise ValueError("Pipeline spec must be a JSON list of step objects")
    steps: List[PipelineStep] = []
    for idx, item in enumerate(raw_steps):
        if not isinstance(item, dict) or "module" not in item:
            raise ValueError(f"Step {idx} must be an object containing 'module'")
        steps.append(
            PipelineStep(
                module=str(item["module"]),
                payload=dict(item.get("payload") or {}),
                bind_from_prev=(
                    dict(item["bind_from_prev"])
                    if item.get("bind_from_prev") is not None
                    else None
                ),
            )
        )
    return steps


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="toolkit-cli",
        description="SuperSwarm-Bench v1 plugin toolkit CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List auto-discovered toolkit modules")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output")

    p_run = sub.add_parser("run", help="Invoke a single module with a JSON payload")
    p_run.add_argument("module", help="Registered module name (e.g. kv_ttl)")
    p_run.add_argument(
        "--payload",
        default="{}",
        help="Inline JSON object payload",
    )

    p_pipe = sub.add_parser("pipeline", help="Run a multi-step cross-module pipeline")
    group = p_pipe.add_mutually_exclusive_group(required=True)
    group.add_argument("--spec", help="Inline JSON array of pipeline steps")
    group.add_argument("--spec-file", help="Path to JSON file with pipeline steps")

    return parser


def main(
    argv: Optional[List[str]] = None,
    *,
    registry: Optional[ModuleRegistry] = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    reg = registry if registry is not None else discover_default_registry()

    if args.command == "list":
        specs = [s.to_dict() for s in reg.list_specs()]
        if args.json:
            print(json.dumps({"modules": specs, "count": len(specs)}, indent=2))
        else:
            for item in specs:
                print(f"{item['name']} ({item['version']}): {item['description']}")
        return 0

    if args.command == "run":
        try:
            payload: Dict[str, Any] = json.loads(args.payload)
            result = reg.invoke(args.module, payload)
        except Exception as exc:
            print(
                json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}),
                file=sys.stderr,
            )
            return 1
        print(json.dumps({"ok": True, "module": args.module, "output": result}, indent=2))
        return 0

    if args.command == "pipeline":
        try:
            raw_text = (
                Path(args.spec_file).read_text(encoding="utf-8")
                if args.spec_file
                else str(args.spec)
            )
            steps = _parse_steps(json.loads(raw_text))
        except Exception as exc:
            print(
                json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}),
                file=sys.stderr,
            )
            return 1
        res = reg.run_pipeline(steps)
        print(json.dumps(res.to_dict(), indent=2))
        return 0 if res.ok else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
