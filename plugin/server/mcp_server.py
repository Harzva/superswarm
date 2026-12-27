#!/usr/bin/env python3
"""Zero-dependency stdio JSON-RPC 2.0 MCP App server for SuperSwarm Observatory."""

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SERVER_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SERVER_DIR.parent
REPO_ROOT = PLUGIN_ROOT.parent

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

with contextlib.redirect_stdout(sys.stderr):
    import swarm_scanner  # noqa: E402

APP_MIME = "text/html;profile=mcp-app"
OBSERVATORY_URI = "ui://superswarm/observatory.html"
LIVE_CARD_URI = "ui://superswarm/live-card.html"
SERVER_NAME = "superswarm"
SERVER_VERSION = "1.0.0"
DEFAULT_PROTOCOL_VERSION = "2025-06-18"
MAX_STRUCTURED_BYTES = 700_000  # Keep comfortably below Antigravity's 1 MiB trajectory limit.

RESOURCES_META: Dict[str, Dict[str, Any]] = {
    OBSERVATORY_URI: {
        "name": "SuperSwarm Observatory",
        "description": "4-state swarm cockpit, 12-cap live audit, directed collaboration graph, +/++/+++/uncapped launcher, and Stuck/Waiting first-aid.",
        "path": PLUGIN_ROOT / "ui" / "observatory.html",
        "_meta": {"ui": {"prefersBorder": False}},
    },
    LIVE_CARD_URI: {
        "name": "SuperSwarm Live Card",
        "description": "Compact inline chat progress card with 4-state rollup and quick actions.",
        "path": PLUGIN_ROOT / "ui" / "live-card.html",
        "_meta": {
            "ui": {"prefersBorder": False},
            "com.google.antigravity/ui": {"scrollable": False},
        },
    },
}

TOOLS_SPEC: List[Dict[str, Any]] = [
    {
        "name": "open_superswarm_observatory",
        "title": "SuperSwarm",
        "description": "Open the SuperSwarm Observatory (4-state cockpit, 12-cap audit, collaboration graph, launcher & first-aid) in the side pane or global view.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "swarm_id": {
                    "type": "string",
                    "description": "Optional swarm ID or session ID (defaults to active or latest swarm).",
                }
            },
            "additionalProperties": False,
        },
        "_meta": {
            "ui": {"resourceUri": OBSERVATORY_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {
                        "type": "aux_pane",
                        "title": "SuperSwarm",
                        "hideFloatingComposer": True,
                    },
                    {
                        "type": "global",
                        "title": "SuperSwarm",
                    },
                ]
            },
        },
    },
    {
        "name": "superswarm_live_card",
        "title": "SuperSwarm Live Card",
        "description": "Render an inline 4-state SuperSwarm progress card bound to the active Conversation ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "swarm_id": {
                    "type": "string",
                    "description": "Required active Conversation ID / swarm ID so the card stays bound to this conversation.",
                }
            },
            "required": ["swarm_id"],
            "additionalProperties": False,
        },
        "_meta": {
            "ui": {"resourceUri": LIVE_CARD_URI},
        },
    },
    {
        "name": "app_list_swarms",
        "title": "List Swarms",
        "description": "Internal MCP App tool returning detected native Antigravity swarms with 4-state rollups.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of swarms to return (1-100).",
                },
                "include_demo": {
                    "type": "boolean",
                    "description": "Include bundled demo swarm when no real sessions match or for preview.",
                },
            },
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_get_swarm",
        "title": "Get Swarm Detail",
        "description": "Internal MCP App tool returning full 4-state rollup, 12-cap audit, directed graph, and board swimlane for a swarm.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "swarm_id": {"type": "string", "description": "Swarm ID or session ID."},
            },
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_compose_command",
        "title": "Compose SuperSwarm Command",
        "description": "Internal MCP App tool composing a /superswarm prompt, single-owner roster, and plan.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "preset": {"type": "string"},
                "mode": {"type": "string"},
                "workers": {"type": ["integer", "null"]},
                "goal": {"type": ["string", "null"]},
                "workspace": {"type": "string"},
                "stack_goal": {"type": "boolean"},
            },
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_first_aid_action",
        "title": "Build First-Aid Action",
        "description": "Internal MCP App tool generating ready-to-send recovery prompts and model context for stuck or waiting swarms.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "swarm_id": {"type": "string"},
                "action": {
                    "type": "string",
                    "enum": [
                        "hot_swap_model",
                        "nudge_worker",
                        "resume_monitor",
                        "enable_missing_caps",
                    ],
                },
                "member": {"type": ["string", "null"]},
                "model": {"type": ["string", "null"]},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_fleet_action",
        "title": "SuperSwarm Fleet Action",
        "description": "Internal MCP App tool for SSS v2 multi-session fleet refresh, Layer-3 validation, Layer-4 report, confirmed archive, and safe rework/reassign command generation or execution.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "fleet_refresh",
                        "fleet_validate",
                        "fleet_report",
                        "fleet_archive_done",
                        "fleet_rework_cmd",
                        "fleet_accept",
                        "fleet_unarchive",
                    ],
                },
                "fleet_id": {"type": ["string", "null"]},
                "swarm_id": {"type": ["string", "null"]},
                "slice": {"type": ["string", "null"]},
                "mode": {
                    "type": ["string", "null"],
                    "enum": ["rework", "reassign", "handoff-spawn", "accept", "archive", "unarchive", None],
                },
                "reason": {"type": ["string", "null"]},
                "task": {"type": ["string", "null"]},
                "channel": {
                    "type": ["string", "null"],
                    "enum": ["auto", "cli-resume", "handoff-spawn", "in-place-only", None],
                },
                "confirm": {"type": "boolean"},
                "execute": {"type": "boolean"},
                "unarchive": {"type": "boolean"},
                "write": {"type": "boolean"},
                "query_rpc": {"type": "boolean"},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]

_CLI_MOD: Any = None
_CLI_LOADED = False

MODE_ALIASES = {
    "+": "plus",
    "plus": "plus",
    "++": "pro",
    "pro": "pro",
    "turbo": "pro",
    "狂暴": "pro",
    "+++": "ultra",
    "ultra": "ultra",
    "超载": "ultra",
    "max": "uncapped",
    "uncapped": "uncapped",
    "不设限": "uncapped",
    "custom": "custom",
}

TIER_SPEC = {
    "plus": {"symbol": "+", "floor": 6, "default": 8, "build_jobs": "-j4"},
    "pro": {"symbol": "++", "floor": 8, "default": 12, "build_jobs": "-j4"},
    "ultra": {"symbol": "+++", "floor": 16, "default": 24, "build_jobs": "-j2"},
    "uncapped": {"symbol": "uncapped", "floor": 8, "default": 32, "build_jobs": "-j2"},
    "custom": {"symbol": "", "floor": 1, "default": 8, "build_jobs": "-j4"},
}

BUILTIN_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "fullstack-feature",
        "name_zh": "全栈功能闪电战",
        "name_en": "Full-Stack Feature Blitz",
        "mode": "pro",
        "default_workers": 8,
        "workspace": "share",
        "channels": ["core", "ui", "qa"],
        "goal_en": "Ship backend APIs, frontend UI, test suite, and independent verification in parallel",
        "roles": [
            {"name": "contract-lead", "channel": "core", "owns": "shared/types/, openapi.yaml", "task": "Lock shared contract & runnable skeleton as first [checkpoint]", "workspace": "share"},
            {"name": "api-builder", "channel": "core", "owns": "server/routes/, server/services/", "task": "Implement core API endpoints, validation, and error paths", "workspace": "share"},
            {"name": "data-layer", "channel": "core", "owns": "server/db/, migrations/", "task": "Implement persistence schema, queries, and idempotency guards", "workspace": "share"},
            {"name": "ui-views", "channel": "ui", "owns": "src/views/, src/components/", "task": "Build accessible responsive views bound to real API responses", "workspace": "share"},
            {"name": "ui-state", "channel": "ui", "owns": "src/state/, src/api/", "task": "Implement client state, error boundaries, and optimistic rollback", "workspace": "share"},
            {"name": "test-harness", "channel": "qa", "owns": "tests/", "task": "Author integration & boundary regression tests across API and UI", "workspace": "inherit"},
            {"name": "verifier-core", "channel": "qa", "owns": "(read-only)", "task": "Independent read-only API, schema, security & concurrency audit", "workspace": "inherit"},
            {"name": "verifier-ui", "channel": "qa", "owns": "(read-only)", "task": "Independent read-only UI, responsive & accessibility verification", "workspace": "inherit"},
        ],
    },
    {
        "id": "deep-code-audit",
        "name_zh": "多维只读代码会诊",
        "name_en": "Multi-Angle Read-Only Code Audit",
        "mode": "pro",
        "default_workers": 8,
        "workspace": "inherit",
        "channels": ["security", "quality"],
        "goal_en": "Run 8 parallel read-only auditors across security, perf, concurrency, API contracts, and tests",
        "roles": [
            {"name": "sec-auth", "channel": "security", "owns": "(read-only)", "task": "Audit auth boundaries, session handling, privilege escalation", "workspace": "inherit"},
            {"name": "sec-input", "channel": "security", "owns": "(read-only)", "task": "Audit injection, SSRF, path traversal, deserialization, secrets", "workspace": "inherit"},
            {"name": "perf-hotpath", "channel": "quality", "owns": "(read-only)", "task": "Find O(n^2) loops, blocking I/O, N+1 queries, memory churn", "workspace": "inherit"},
            {"name": "concurrency", "channel": "quality", "owns": "(read-only)", "task": "Trace races, deadlocks, stale reads, cancellation leaks", "workspace": "inherit"},
            {"name": "api-contract", "channel": "quality", "owns": "(read-only)", "task": "Check schemas, status codes, backward compatibility, error paths", "workspace": "inherit"},
            {"name": "test-gaps", "channel": "quality", "owns": "(read-only)", "task": "List untested failure modes and flaky assumptions", "workspace": "inherit"},
            {"name": "synthesizer", "channel": "security", "owns": "docs/audit-report.md", "task": "Deduplicate #seq findings and rank P0/P1/P2 with reproduction proof", "workspace": "inherit"},
            {"name": "verifier-audit", "channel": "security", "owns": "(read-only)", "task": "Verify every cited file:line and reject speculative false positives", "workspace": "inherit"},
        ],
    },
]


def _log(msg: str) -> None:
    print(f"[{SERVER_NAME}] {msg}", file=sys.stderr, flush=True)


def _brain_root_override() -> Optional[Path]:
    env_root = os.environ.get("SUPERSWARM_BRAIN_ROOT", "").strip()
    return Path(env_root).expanduser() if env_root else None


def _fleets_registry_override() -> Optional[Path]:
    env_reg = os.environ.get("SUPERSWARM_FLEETS_REGISTRY", "").strip()
    return Path(env_reg).expanduser() if env_reg else None


def _resolve_fleet_script() -> Optional[Path]:
    env_script = os.environ.get("SUPERSWARM_FLEET_SCRIPT", "").strip()
    if env_script:
        p = Path(env_script).expanduser()
        if p.is_file():
            return p
    for cand in (
        Path.home() / ".agents" / "skills" / "superswarm" / "scripts" / "swarm_fleet.py",
        Path.home() / ".gemini" / "config" / "skills" / "superswarm" / "scripts" / "swarm_fleet.py",
    ):
        if cand.is_file():
            return cand
    return None


def _ensure_fleet_lineage_graph(
    fleet: Optional[Dict[str, Any]],
    brain_root: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    if not isinstance(fleet, dict):
        return fleet
    existing = fleet.get("lineage_graph")
    if isinstance(existing, dict) and existing.get("schema") == swarm_scanner.FLEET_LINEAGE_SCHEMA:
        return fleet
    builder = getattr(swarm_scanner, "build_fleet_lineage_graph", None)
    if not callable(builder):
        return fleet
    out = dict(fleet)
    try:
        out["lineage_graph"] = builder(fleet, brain_root=brain_root)
    except TypeError:
        out["lineage_graph"] = builder(fleet)
    return out


def _scan_fleets(
    brain_root: Optional[Path] = None,
    fleets_registry: Optional[Path] = None,
    query_rpc: bool = False,
) -> List[Dict[str, Any]]:
    with contextlib.redirect_stdout(sys.stderr):
        return swarm_scanner.scan_fleets(
            brain_root=brain_root if brain_root is not None else _brain_root_override(),
            fleets_registry=fleets_registry if fleets_registry is not None else _fleets_registry_override(),
            query_rpc=query_rpc,
        )


def _load_cli_module() -> Any:
    global _CLI_MOD, _CLI_LOADED
    if _CLI_LOADED:
        return _CLI_MOD
    _CLI_LOADED = True
    cli_path = REPO_ROOT / "superswarm.py"
    if not cli_path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location("superswarm_cli_adjacent", str(cli_path))
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(sys.stderr):
            spec.loader.exec_module(mod)
        _CLI_MOD = mod
    except Exception as exc:
        _log(f"adjacent superswarm.py load failed, using fallback composer: {exc}")
        _CLI_MOD = None
    return _CLI_MOD


def _read_presets() -> List[Dict[str, Any]]:
    for p in (REPO_ROOT / "presets" / "presets.json", PLUGIN_ROOT / "presets" / "presets.json"):
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                presets = data.get("presets") if isinstance(data, dict) else None
                if isinstance(presets, list) and presets:
                    return presets
            except Exception as exc:
                _log(f"failed to load presets from {p.name}: {exc}")
    return BUILTIN_PRESETS


def _compact_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure structuredContent stays comfortably under Antigravity's 1 MiB trajectory limit."""
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if len(encoded) <= MAX_STRUCTURED_BYTES:
        return payload
    out = dict(payload)
    swarm = out.get("swarm")
    if isinstance(swarm, dict):
        sw = dict(swarm)
        lane = sw.get("swimlane")
        if isinstance(lane, list) and len(lane) > 30:
            sw["swimlane"] = lane[-30:]
            sw["swimlane_truncated"] = True
        out["swarm"] = sw
    swarms = out.get("swarms")
    if isinstance(swarms, list) and len(swarms) > 25:
        out["swarms"] = swarms[:25]
    encoded = json.dumps(out, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_STRUCTURED_BYTES and isinstance(out.get("fleets"), list):
        slim_fleets = []
        for fl in out["fleets"][:15]:
            if not isinstance(fl, dict):
                continue
            fl_copy = dict(fl)
            slim_sessions = []
            for s in (fl.get("sessions") or []):
                if not isinstance(s, dict):
                    continue
                s_copy = dict(s)
                ho = s_copy.get("handoff")
                if isinstance(ho, dict):
                    ho_copy = dict(ho)
                    ho_copy["test_summary"] = str(ho_copy.get("test_summary") or "")[:240]
                    ho_copy["files_created"] = list(ho_copy.get("files_created") or [])[:12]
                    s_copy["handoff"] = ho_copy
                slim_sessions.append(s_copy)
            fl_copy["sessions"] = slim_sessions
            slim_fleets.append(fl_copy)
        out["fleets"] = slim_fleets
    encoded = json.dumps(out, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_STRUCTURED_BYTES and isinstance(out.get("swarm"), dict):
        sw = dict(out["swarm"])
        sw["swimlane"] = []
        sw["swimlane_truncated"] = True
        out["swarm"] = sw
    return out


def _compose_command_fallback(
    preset_id: str,
    raw_mode: str,
    workers: Optional[int],
    goal: Optional[str],
    workspace: str,
    stack_goal: bool,
) -> Dict[str, Any]:
    presets = _read_presets()
    preset = next((p for p in presets if p.get("id") == preset_id), presets[0])
    mode = MODE_ALIASES.get((raw_mode or "pro").lower(), "pro")
    spec = TIER_SPEC[mode]
    target_n = int(workers) if workers is not None else max(spec["floor"], spec["default"])
    if target_n < 1:
        target_n = 1
    warning = ""
    if target_n > 32:
        warning = (
            f"Requested {target_n} workers (>32). Antigravity has no hard horizontal cap, "
            "but prefer wave-pooling <=24 for coupled code writers."
        )

    roles = [dict(r) for r in (preset.get("roles") or [])]
    if target_n < len(roles):
        verifiers = [r for r in roles if str(r.get("name", "")).startswith("verifier")]
        builders = [r for r in roles if not str(r.get("name", "")).startswith("verifier")]
        keep_v = 1 if (target_n >= 3 and verifiers) else 0
        roles = builders[: target_n - keep_v] + verifiers[:keep_v]
    else:
        extra = 1
        while len(roles) < target_n:
            ch = (preset.get("channels") or ["core"])[0]
            if (len(roles) + 1) % 4 == 0:
                roles.append(
                    {
                        "name": f"verifier-extra-{extra}",
                        "channel": "qa",
                        "owns": "(read-only)",
                        "task": "Independent read-only verification for added vertical slices",
                        "workspace": "inherit",
                    }
                )
            else:
                roles.append(
                    {
                        "name": f"slice-extra-{extra}",
                        "channel": ch,
                        "owns": f"modules/extra-{extra}/",
                        "task": f"Parallel vertical slice {extra} against frozen contract",
                        "workspace": "share" if workspace in ("auto", "share") else "inherit",
                    }
                )
            extra += 1

    for r in roles:
        if r.get("owns") == "(read-only)":
            r["workspace"] = "inherit"
        elif workspace in ("share", "inherit"):
            r["workspace"] = workspace

    goal_text = (goal or "").strip() or str(preset.get("goal_en") or "Execute parallel isolated slices.")
    prefix = "/goal /superswarm" if stack_goal else "/superswarm"
    flag = str(len(roles)) if mode == "uncapped" else (spec["symbol"] or str(len(roles)))

    grouped: Dict[str, List[str]] = {}
    for r in roles:
        grouped.setdefault(str(r.get("channel") or "core"), []).append(str(r["name"]))
    qa_key = "qa" if "qa" in grouped else next(iter(grouped.keys()), "core")
    grouped.setdefault(qa_key, []).append("monitor")

    plan_tasks = {str(r["name"]): str(r["task"]) for r in roles}
    plan_tasks["monitor"] = "Stall monitor (3-min cron watchdog)"
    title_words = str(f"{preset.get('name_en', 'SuperSwarm')} parallel delivery plan").split()[:8]
    line_words = goal_text.split()[:12]
    plan = {
        "goal": {"title": " ".join(title_words), "line": " ".join(line_words)},
        "tasks": plan_tasks,
        "threads": [
            {
                "id": f"t-{ch}",
                "title": f"{ch.title()} Workstream",
                "goal": f"Complete and verify all #{ch} slices.",
                "tasks": members,
            }
            for ch, members in list(grouped.items())[:6]
        ],
    }

    lines = [
        f"{prefix} {flag} {goal_text}",
        "",
        f"Configuration: tier={mode} ({flag}) | {len(roles)} task workers + 1 monitor | channels: {', '.join('#' + c for c in grouped)} | workspace: {workspace} | build cap: {spec['build_jobs']}",
        "",
        "Strict Single-Owner Roster:",
    ]
    for r in roles:
        lines.append(
            f"- {r['name']} (#{r.get('channel', 'core')}, workspace:{r.get('workspace', 'inherit')}): owns {r.get('owns', '(unspecified)')} — {r.get('task', '')}"
        )
    lines.append("- monitor: 3-minute cron stall watchdog (swarm_monitor skill)")
    if warning:
        lines.append(f"\nNote: {warning}")

    return {
        "command": "\n".join(lines),
        "mode": mode,
        "symbol": flag,
        "worker_count": len(roles),
        "monitor_count": 1,
        "channels": list(grouped.keys()),
        "warning": warning,
        "roles": roles,
        "plan": plan,
        "preset_id": preset.get("id", preset_id),
        "source": "standalone_fallback",
    }


def _list_swarms(limit: int = 50, include_demo: bool = True) -> List[Dict[str, Any]]:
    limit = max(1, min(100, int(limit or 50)))
    with contextlib.redirect_stdout(sys.stderr):
        return swarm_scanner.list_swarms(
            limit=limit,
            brain_root=_brain_root_override(),
            include_demo=include_demo,
        )


_PLACEHOLDER_SWARM_IDS = frozenset({"conversation_id", "current", "swarm_id", "none", "null", "undefined"})


def _sanitize_swarm_id(raw_value: Any) -> str:
    if not isinstance(raw_value, str):
        return ""
    val = raw_value.strip()
    if not val:
        return ""
    if (val.startswith("<") and val.endswith(">")) or val.lower() in _PLACEHOLDER_SWARM_IDS:
        return ""
    return val


def _initializing_swarm_skeleton(swarm_id: str) -> Dict[str, Any]:
    return {
        "meta": {
            "id": swarm_id,
            "title": "Initializing Swarm…",
            "backend": "local",
            "created_at": "",
            "updated_at": "",
            "is_demo": False,
            "initializing": True,
        },
        "states": {
            "moving": 0,
            "waiting": 0,
            "stuck": 0,
            "not_started": 0,
            "done": 0,
            "members": [],
        },
        "threads": [],
        "capabilities": [],
        "graph": {"nodes": [], "edges": [], "stats": {}},
        "swimlane": [],
        "alerts": [],
    }


def _get_swarm(swarm_id: Optional[str]) -> Optional[Dict[str, Any]]:
    with contextlib.redirect_stdout(sys.stderr):
        return swarm_scanner.get_swarm_detail(
            swarm_id=swarm_id,
            brain_root=_brain_root_override(),
        )


def _handle_open_or_card(args: Dict[str, Any], include_list: bool = True) -> Dict[str, Any]:
    swarm_id = _sanitize_swarm_id(args.get("swarm_id"))

    if not include_list and not swarm_id:
        msg = "Pass the active Conversation ID as swarm_id so this card stays bound to the current conversation."
        return {
            "content": [{"type": "text", "text": msg}],
            "structuredContent": {
                "swarm": None,
                "requested_swarm_id": "",
                "error_code": "missing_swarm_id",
                "message": msg,
            },
        }

    if swarm_id:
        try:
            detail = _get_swarm(swarm_id)
        except FileNotFoundError:
            detail = _initializing_swarm_skeleton(swarm_id)
    else:
        detail = _get_swarm(None)

    sc: Dict[str, Any] = {
        "swarm": detail,
        "requested_swarm_id": swarm_id or "",
    }
    if include_list:
        sc["swarms"] = _list_swarms(limit=30, include_demo=True)

    fleets = _scan_fleets(query_rpc=False)
    lookup_id = swarm_id or str(((detail or {}).get("meta") or {}).get("id") or "")
    active_fleet = swarm_scanner.find_active_fleet(fleets, lookup_id) if lookup_id else None
    sc["fleets"] = fleets
    sc["active_fleet"] = active_fleet

    if detail:
        meta = detail.get("meta") or {}
        if meta.get("initializing"):
            summary = f"SuperSwarm `{meta.get('id') or swarm_id}` initializing…"
        else:
            states = detail.get("states") or {}
            caps = detail.get("capabilities") or []
            caps_active = sum(1 for c in caps if isinstance(c, dict) and c.get("active"))
            summary = (
                f"SuperSwarm `{meta.get('title') or meta.get('id') or 'swarm'}` "
                f"(moving={states.get('moving', 0)}, waiting={states.get('waiting', 0)}, "
                f"stuck={states.get('stuck', 0)}, caps={caps_active}/{len(caps) or 12})"
            )
            if active_fleet:
                summary += (
                    f" | Fleet `{active_fleet.get('title') or active_fleet.get('fleet_id')}` "
                    f"({active_fleet.get('progress_pct', 0)}%, {active_fleet.get('status')})"
                )
    else:
        summary = "No swarm sessions found."
    return {
        "content": [{"type": "text", "text": summary}],
        "structuredContent": _compact_payload(sc),
    }


def _handle_app_list_swarms(args: Dict[str, Any]) -> Dict[str, Any]:
    limit = int(args.get("limit") or 50)
    include_demo = bool(args.get("include_demo", True))
    swarms = _list_swarms(limit=limit, include_demo=include_demo)
    return {
        "content": [{"type": "text", "text": f"{len(swarms)} swarm(s)"}],
        "structuredContent": _compact_payload(
            {
                "swarms": swarms,
                "active_count": sum(1 for s in swarms if int(s.get("active_count") or 0) > 0),
                "brain_root_override": _brain_root_override() is not None,
            }
        ),
    }


def _handle_app_get_swarm(args: Dict[str, Any]) -> Dict[str, Any]:
    swarm_id = _sanitize_swarm_id(args.get("swarm_id"))
    if swarm_id:
        try:
            detail = _get_swarm(swarm_id)
        except FileNotFoundError:
            detail = _initializing_swarm_skeleton(swarm_id)
    else:
        detail = _get_swarm(None)
    meta = (detail or {}).get("meta") or {}
    fleets = _scan_fleets(query_rpc=False)
    lookup_id = swarm_id or str(meta.get("id") or "")
    active_fleet = swarm_scanner.find_active_fleet(fleets, lookup_id) if lookup_id else None
    return {
        "content": [{"type": "text", "text": str(meta.get("id") or "none")}],
        "structuredContent": _compact_payload(
            {
                "swarm": detail,
                "requested_swarm_id": swarm_id,
                "active_fleet": active_fleet,
            }
        ),
    }


def _handle_app_compose_command(args: Dict[str, Any]) -> Dict[str, Any]:
    preset_id = str(args.get("preset") or "fullstack-feature")
    raw_mode = str(args.get("mode") or "pro")
    raw_workers = args.get("workers")
    workers = int(raw_workers) if isinstance(raw_workers, (int, float)) and not isinstance(raw_workers, bool) else None
    goal = str(args.get("goal")) if args.get("goal") is not None else None
    workspace = str(args.get("workspace") or "auto")
    if workspace not in ("auto", "share", "inherit"):
        workspace = "auto"
    stack_goal = bool(args.get("stack_goal", False))

    cli = _load_cli_module()
    if cli is not None and hasattr(cli, "_load_presets") and hasattr(cli, "_build_composition"):
        try:
            with contextlib.redirect_stdout(sys.stderr):
                presets = cli._load_presets()
                preset = next((p for p in presets if p.get("id") == preset_id), presets[0])
                comp = cli._build_composition(
                    preset=preset,
                    raw_mode=raw_mode,
                    requested_workers=workers,
                    goal=goal,
                    workspace_pref=workspace,
                    stack_goal=stack_goal,
                )
            comp["preset_id"] = preset.get("id", preset_id)
            comp["source"] = "superswarm_cli"
            return {
                "content": [{"type": "text", "text": f"Composed {comp.get('worker_count')} worker plan ({comp.get('mode')})"}],
                "structuredContent": _compact_payload(comp),
            }
        except Exception as exc:
            _log(f"adjacent composer failed, falling back: {exc}")

    comp = _compose_command_fallback(preset_id, raw_mode, workers, goal, workspace, stack_goal)
    return {
        "content": [{"type": "text", "text": f"Composed {comp.get('worker_count')} worker plan ({comp.get('mode')})"}],
        "structuredContent": _compact_payload(comp),
    }


def _handle_app_first_aid_action(args: Dict[str, Any]) -> Dict[str, Any]:
    swarm_id = args.get("swarm_id") if isinstance(args.get("swarm_id"), str) else None
    action = str(args.get("action") or "").strip()
    member = str(args.get("member") or "").strip() or "worker"
    model = str(args.get("model") or "").strip() or "auto"
    detail = _get_swarm(swarm_id)
    meta = (detail or {}).get("meta") or {}
    title = str(meta.get("title") or swarm_id or "active swarm")
    target_id = str(meta.get("id") or swarm_id or "active")

    if action == "hot_swap_model":
        prompt = (
            f"In swarm `{title}` ({target_id}), switch @{member} in-place to model `{model}` "
            f"using `swarm{{action:\"model\", name:\"{member}\", model:\"{model}\"}}` "
            "without killing or losing its conversation history, then verify it resumes."
        )
        context = f"[SuperSwarm First-Aid] action=hot_swap_model swarm={target_id} member={member} model={model}"
    elif action == "nudge_worker":
        prompt = (
            f"In swarm `{title}` ({target_id}), wake @{member} with a concise board mention "
            "requesting current status, blocker (if any), and next checkpoint."
        )
        context = f"[SuperSwarm First-Aid] action=nudge_worker swarm={target_id} member={member}"
    elif action == "resume_monitor":
        prompt = (
            f"In swarm `{title}` ({target_id}), resume or respawn `@monitor` with the `swarm_monitor` skill "
            "on a 3-minute cron interval to detect stuck or waiting stalls without polling in a loop."
        )
        context = f"[SuperSwarm First-Aid] action=resume_monitor swarm={target_id}"
    elif action == "enable_missing_caps":
        missing = [
            str(c.get("key") or c.get("title") or c.get("id"))
            for c in ((detail or {}).get("capabilities") or [])
            if isinstance(c, dict) and not c.get("active")
        ]
        missing_str = ", ".join(missing) if missing else "all native capabilities"
        prompt = (
            f"In swarm `{title}` ({target_id}), enable and follow these missing native Antigravity swarm "
            f"capabilities: {missing_str}. Keep plan.json updated, cite #seq posts, use @name doorbell mentions, "
            "and ensure @monitor is active."
        )
        context = f"[SuperSwarm First-Aid] action=enable_missing_caps swarm={target_id} missing={missing_str}"
    else:
        return {
            "content": [{"type": "text", "text": f"Unknown first-aid action: {action}"}],
            "structuredContent": {"error": f"Unknown first-aid action: {action}"},
            "isError": True,
        }

    return {
        "content": [{"type": "text", "text": prompt}],
        "structuredContent": {
            "ok": True,
            "action": action,
            "swarm_id": target_id,
            "member": member,
            "model": model,
            "prompt": prompt,
            "model_context": context,
        },
    }


def _clean_single_line(raw: Any, max_len: int = 400) -> str:
    if raw is None:
        return ""
    text = str(raw).replace("\x00", " ").replace("\r", " ").replace("\n", " ")
    text = swarm_scanner.RE_SECRET.sub("<REDACTED_SECRET>", text)
    text = " ".join(text.split()).strip()
    return text[:max_len]


def _format_cmd(argv: List[str]) -> str:
    return " ".join(shlex.quote(arg) for arg in argv)


def _run_fleet_cli(argv: List[str], timeout: int = 30) -> Dict[str, Any]:
    try:
        proc = subprocess.run(
            argv,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "executed": True,
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": _clean_single_line(proc.stdout, 1200),
            "stderr": _clean_single_line(proc.stderr, 1200),
        }
    except subprocess.TimeoutExpired:
        return {
            "executed": True,
            "ok": False,
            "returncode": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s",
        }
    except OSError as exc:
        return {
            "executed": False,
            "ok": False,
            "returncode": -1,
            "stdout": "",
            "stderr": str(exc),
        }


def execute_fleet_action(
    args: Dict[str, Any],
    brain_root: Optional[Path] = None,
    fleets_registry: Optional[Path] = None,
) -> Dict[str, Any]:
    """Safe, validated SSS v2 fleet action dispatcher shared by MCP server and HTTP bridge."""
    action = str(args.get("action") or "").strip()
    fleet_id = str(args.get("fleet_id") or "").strip()
    swarm_id = _sanitize_swarm_id(args.get("swarm_id"))
    raw_slice = str(args.get("slice") or "").strip()
    confirm = args.get("confirm") is True
    execute = args.get("execute") is True
    query_rpc = args.get("query_rpc") is True
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    fleets = _scan_fleets(
        brain_root=brain_root,
        fleets_registry=fleets_registry,
        query_rpc=query_rpc,
    )

    if action == "fleet_refresh":
        active_fleet = (
            swarm_scanner.find_active_fleet(fleets, fleet_id or swarm_id)
            if (fleet_id or swarm_id)
            else (fleets[0] if fleets else None)
        )
        return {
            "ok": True,
            "action": action,
            "generated_at": now_iso,
            "fleet_count": len(fleets),
            "fleets": fleets,
            "active_fleet": active_fleet,
        }

    # Resolve target fleet strictly against scanned fleets (never trust arbitrary manifest paths)
    target_fleet: Optional[Dict[str, Any]] = None
    if fleet_id:
        target_fleet = next((f for f in fleets if f.get("fleet_id") == fleet_id), None)
    if target_fleet is None and swarm_id:
        target_fleet = swarm_scanner.find_active_fleet(fleets, swarm_id)
    if target_fleet is None and not fleet_id and not swarm_id and fleets:
        target_fleet = fleets[0]

    if target_fleet is None:
        return {
            "ok": False,
            "action": action,
            "error_code": "fleet_not_found",
            "message": f"Fleet not found: {fleet_id or swarm_id or '(none)'}",
        }

    resolved_fid = str(target_fleet.get("fleet_id") or "")
    manifest_path = str(target_fleet.get("manifest_path") or "").strip()
    sessions = target_fleet.get("sessions") or []

    if raw_slice:
        if not swarm_scanner.RE_SLICE_SAFE.match(raw_slice):
            return {
                "ok": False,
                "action": action,
                "fleet_id": resolved_fid,
                "error_code": "invalid_slice",
                "message": f"Invalid slice identifier: {raw_slice}",
            }
        matched_session = next((s for s in sessions if s.get("slice") == raw_slice), None)
        if matched_session is None:
            return {
                "ok": False,
                "action": action,
                "fleet_id": resolved_fid,
                "error_code": "slice_not_found",
                "message": f"Slice '{raw_slice}' not found in fleet '{resolved_fid}'",
            }
    else:
        matched_session = None

    if action == "fleet_validate":
        validation = swarm_scanner.validate_fleet(target_fleet, target_slice=raw_slice or None)
        return {
            "ok": bool(validation.get("ok")),
            "action": action,
            "fleet_id": resolved_fid,
            "validation": validation,
            "fleet": target_fleet,
        }

    if action == "fleet_report":
        markdown = swarm_scanner.build_fleet_report_markdown(target_fleet)
        write_flag = args.get("write") is True
        report_path = str(target_fleet.get("report_path") or "")
        if not report_path and manifest_path:
            report_path = str(Path(manifest_path).parent / "FLEET_REPORT.md")
        written = False
        if write_flag:
            if not confirm:
                return {
                    "ok": False,
                    "requires_confirm": True,
                    "action": action,
                    "fleet_id": resolved_fid,
                    "report_path": report_path,
                    "message": "Pass confirm=true with write=true to write FLEET_REPORT.md to disk.",
                }
            if report_path:
                try:
                    rp = Path(report_path)
                    rp.parent.mkdir(parents=True, exist_ok=True)
                    rp.write_text(markdown, encoding="utf-8")
                    written = True
                except OSError as exc:
                    return {
                        "ok": False,
                        "action": action,
                        "fleet_id": resolved_fid,
                        "error_code": "write_failed",
                        "message": str(exc),
                    }
        return {
            "ok": True,
            "action": action,
            "fleet_id": resolved_fid,
            "report_path": report_path,
            "written": written,
            "markdown": markdown,
            "summary": {
                "status": target_fleet.get("status"),
                "progress_pct": target_fleet.get("progress_pct"),
                "counts": target_fleet.get("counts"),
                "total_workers": target_fleet.get("total_workers"),
            },
        }

    script_path = _resolve_fleet_script()
    script_display = str(script_path) if script_path else "~/.agents/skills/superswarm/scripts/swarm_fleet.py"

    if action in ("fleet_archive_done", "fleet_unarchive"):
        do_unarchive = action == "fleet_unarchive" or (args.get("unarchive") is True)
        subcmd = "unarchive" if do_unarchive else "archive"
        if matched_session is not None:
            target_slices = [str(matched_session.get("slice"))]
        elif do_unarchive:
            target_slices = [str(s.get("slice")) for s in sessions if s.get("state") == "archived"]
        else:
            target_slices = [str(s.get("slice")) for s in sessions if s.get("state") == "done" and not s.get("archived")]

        exec_argv = [sys.executable or "python3", script_display, subcmd, "--manifest", manifest_path]
        display_argv = ["python3", script_display, subcmd, "--manifest", manifest_path]
        if matched_session is not None:
            exec_argv.extend(["--slice", str(matched_session.get("slice"))])
            display_argv.extend(["--slice", str(matched_session.get("slice"))])
        cmd_str = _format_cmd(display_argv)

        if not confirm:
            return {
                "ok": False,
                "requires_confirm": True,
                "action": action,
                "fleet_id": resolved_fid,
                "subcommand": subcmd,
                "target_slices": target_slices,
                "command": cmd_str,
                "message": (
                    f"Confirmation required (confirm=true) to {subcmd} "
                    f"{len(target_slices)} slice(s): {', '.join(target_slices) or '(none)'}"
                ),
            }

        if not target_slices:
            return {
                "ok": True,
                "executed": False,
                "action": action,
                "fleet_id": resolved_fid,
                "subcommand": subcmd,
                "target_slices": [],
                "command": cmd_str,
                "message": f"No eligible slices to {subcmd}.",
                "fleet": target_fleet,
            }

        if not script_path or not manifest_path or not Path(manifest_path).is_file():
            return {
                "ok": False,
                "executed": False,
                "action": action,
                "fleet_id": resolved_fid,
                "error_code": "cli_unavailable",
                "command": cmd_str,
                "message": "swarm_fleet.py or manifest_path not available for execution.",
            }

        run_res = _run_fleet_cli(exec_argv, timeout=30)
        refreshed_fleets = _scan_fleets(
            brain_root=brain_root,
            fleets_registry=fleets_registry,
            query_rpc=query_rpc,
        )
        refreshed = next((f for f in refreshed_fleets if f.get("fleet_id") == resolved_fid), target_fleet)
        return {
            **run_res,
            "action": action,
            "fleet_id": resolved_fid,
            "subcommand": subcmd,
            "target_slices": target_slices,
            "command": cmd_str,
            "fleet": refreshed,
        }

    if action in ("fleet_rework_cmd", "fleet_accept"):
        mode = "accept" if action == "fleet_accept" else str(args.get("mode") or "rework").strip().lower()
        allowed_modes = ("rework", "reassign", "handoff-spawn", "accept", "archive", "unarchive")
        if mode not in allowed_modes:
            return {
                "ok": False,
                "action": action,
                "fleet_id": resolved_fid,
                "error_code": "invalid_mode",
                "message": f"Unsupported mode '{mode}'. Expected one of: {', '.join(allowed_modes)}",
            }
        if matched_session is None:
            return {
                "ok": False,
                "action": action,
                "fleet_id": resolved_fid,
                "error_code": "missing_slice",
                "message": "A valid 'slice' is required for fleet_rework_cmd.",
            }

        slice_name = str(matched_session.get("slice"))
        cur_round = int(matched_session.get("round") or 1)
        max_rounds = int(matched_session.get("max_rework_rounds") or 3)
        reason = _clean_single_line(args.get("reason"), 400)
        task_text = _clean_single_line(args.get("task"), 400)
        channel = str(args.get("channel") or "auto").strip().lower()
        if channel not in ("auto", "cli-resume", "handoff-spawn", "in-place-only"):
            channel = "auto"

        exec_argv = [sys.executable or "python3", script_display, mode, "--manifest", manifest_path]
        display_argv = ["python3", script_display, mode, "--manifest", manifest_path]
        if mode == "handoff-spawn":
            extra_args = ["--from-slice", slice_name, "--task", task_text or reason or f"R{cur_round + 1} 热交接换班续跑"]
        else:
            extra_args = ["--slice", slice_name]
            if mode == "rework":
                extra_args.extend(["--reason", reason or f"R{cur_round + 1} 返工修复与门禁复验"])
                if channel != "auto":
                    extra_args.extend(["--channel", channel])
            elif mode == "reassign":
                extra_args.extend(["--task", task_text or reason or f"R{cur_round + 1} 增量任务复派"])
                if channel != "auto":
                    extra_args.extend(["--channel", channel])
        exec_argv.extend(extra_args)
        display_argv.extend(extra_args)

        cmd_str = _format_cmd(display_argv)
        circuit_breaker_warning = ""
        if mode == "rework" and cur_round >= max_rounds:
            circuit_breaker_warning = (
                f"Slice '{slice_name}' is at R{cur_round}/{max_rounds}; next rework will trip "
                "max_rework_rounds breaker (⚠️ + starred) for human review."
            )

        if mode == "rework":
            prompt = (
                f"对舰队 `{resolved_fid}` 的切片 `{slice_name}` 发起 R{cur_round + 1} 返工（原因：{reason or '修复问题并重跑门禁'}）。"
                f"请运行：`{cmd_str}`"
            )
        elif mode == "reassign":
            prompt = (
                f"对舰队 `{resolved_fid}` 的切片 `{slice_name}` 复派新任务：{task_text or reason or '增量需求'}。"
                f"请运行：`{cmd_str}`"
            )
        elif mode == "handoff-spawn":
            prompt = (
                f"基于舰队 `{resolved_fid}` 切片 `{slice_name}` 执行通道 B 热交接换班（新任务：{task_text or reason or '新阶段任务'}）。"
                f"请运行：`{cmd_str}`"
            )
        elif mode == "accept":
            prompt = f"签收舰队 `{resolved_fid}` 切片 `{slice_name}` 为 ✅ 冷却交付态：`{cmd_str}`"
        else:
            prompt = f"对舰队 `{resolved_fid}` 切片 `{slice_name}` 执行 `{mode}`：`{cmd_str}`"

        base_resp: Dict[str, Any] = {
            "ok": True,
            "executed": False,
            "action": action,
            "mode": mode,
            "fleet_id": resolved_fid,
            "slice": slice_name,
            "round": cur_round,
            "next_round": cur_round + 1 if mode in ("rework", "reassign", "handoff-spawn") else cur_round,
            "channel": channel,
            "channel_hint": matched_session.get("channel_hint", "handoff-spawn"),
            "circuit_breaker_warning": circuit_breaker_warning,
            "command": cmd_str,
            "argv": display_argv,
            "prompt": prompt,
        }

        if execute:
            if not confirm:
                return {
                    **base_resp,
                    "ok": False,
                    "requires_confirm": True,
                    "message": "Pass confirm=true alongside execute=true to run fleet CLI command.",
                }
            if not script_path or not manifest_path or not Path(manifest_path).is_file():
                return {
                    **base_resp,
                    "ok": False,
                    "error_code": "cli_unavailable",
                    "message": "swarm_fleet.py or manifest_path not available for execution.",
                }
            run_res = _run_fleet_cli(exec_argv, timeout=30)
            refreshed_fleets = _scan_fleets(
                brain_root=brain_root,
                fleets_registry=fleets_registry,
                query_rpc=query_rpc,
            )
            refreshed = next((f for f in refreshed_fleets if f.get("fleet_id") == resolved_fid), target_fleet)
            return {
                **base_resp,
                **run_res,
                "fleet": refreshed,
            }

        return base_resp

    return {
        "ok": False,
        "action": action,
        "error_code": "unknown_action",
        "message": f"Unknown fleet action: {action}",
    }


def _handle_app_fleet_action(args: Dict[str, Any]) -> Dict[str, Any]:
    result = execute_fleet_action(args)
    is_err = not bool(result.get("ok")) and not bool(result.get("requires_confirm"))
    summary_text = str(
        result.get("message")
        or result.get("prompt")
        or result.get("command")
        or f"fleet action {result.get('action')} ok={result.get('ok')}"
    )
    resp: Dict[str, Any] = {
        "content": [{"type": "text", "text": summary_text}],
        "structuredContent": _compact_payload(result),
    }
    if is_err:
        resp["isError"] = True
    return resp


TOOL_HANDLERS = {
    "open_superswarm_observatory": lambda a: _handle_open_or_card(a, include_list=True),
    "superswarm_live_card": lambda a: _handle_open_or_card(a, include_list=False),
    "app_list_swarms": _handle_app_list_swarms,
    "app_get_swarm": _handle_app_get_swarm,
    "app_compose_command": _handle_app_compose_command,
    "app_first_aid_action": _handle_app_first_aid_action,
    "app_fleet_action": _handle_app_fleet_action,
}


def _build_resource_html(uri: str) -> str:
    spec = RESOURCES_META[uri]
    html_path = Path(spec["path"])
    if not html_path.exists():
        html_text = (
            '<!doctype html><html><head><meta charset="utf-8">'
            f"<title>{spec['name']}</title><!-- __EXT_APPS_BUNDLE__ --></head>"
            f"<body><main><h1>{spec['name']}</h1><p>UI asset not yet built.</p></main></body></html>"
        )
    else:
        html_text = html_path.read_text(encoding="utf-8")

    sdk_path = PLUGIN_ROOT / "assets" / "ext-apps-iife.js"
    sdk_text = sdk_path.read_text(encoding="utf-8") if sdk_path.exists() else ""
    sdk_text = sdk_text.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")
    sdk_script = f"<script>{sdk_text}</script>" if sdk_text else ""

    placeholder = "<!-- __EXT_APPS_BUNDLE__ -->"
    if placeholder in html_text:
        return html_text.replace(placeholder, sdk_script, 1)
    if sdk_script and "</head>" in html_text:
        return html_text.replace("</head>", f"{sdk_script}\n</head>", 1)
    return html_text


def handle_message(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    if req_id is None:
        return None
    if not isinstance(method, str):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request"},
        }

    try:
        if method == "initialize":
            proto = str(params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": proto,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
        if method == "resources/templates/list":
            # All views have fixed URIs. Codex probes templates during full discovery.
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resourceTemplates": []}}
        if method == "resources/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "resources": [
                        {
                            "uri": uri,
                            "name": spec["name"],
                            "description": spec["description"],
                            "mimeType": APP_MIME,
                            "_meta": spec["_meta"],
                        }
                        for uri, spec in RESOURCES_META.items()
                    ]
                },
            }
        if method == "resources/read":
            uri = str(params.get("uri") or "")
            if uri not in RESOURCES_META:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown URI: {uri}"},
                }
            spec = RESOURCES_META[uri]
            html_text = _build_resource_html(uri)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": APP_MIME,
                            "text": html_text,
                            "_meta": spec["_meta"],
                        }
                    ]
                },
            }
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}
        if method == "tools/call":
            tname = str(params.get("name") or "")
            raw_args = params.get("arguments")
            targs = raw_args if isinstance(raw_args, dict) else {}
            handler = TOOL_HANDLERS.get(tname)
            if handler is None:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown tool: {tname}"},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": handler(targs)}
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    except Exception as exc:
        _log(f"error on {method}: {exc}")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32603, "message": str(exc)},
        }


def main() -> int:
    for raw_line in sys.stdin:
        text = raw_line.strip()
        if not text:
            continue
        try:
            msg = json.loads(text)
        except ValueError as exc:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": str(exc)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()
            continue
        resp = (
            handle_message(msg)
            if isinstance(msg, dict)
            else {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid JSON object"},
            }
        )
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
