#!/usr/bin/env python3
"""Read-only Codex entry point for the existing SuperSwarm MCP Apps server.

No HTTP client, control tools, global 'most recent' fallback, or demo data.
A model invocation creates one view. UI-only reads update that same view.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import mcp_server as server
import inline_history
import inline_activity
import fleet_feedback as feedback
import swarm_scanner as scanner

URI = "ui://superswarm/codex-inline-v2.html"
SHOW = "superswarm_live"
POLL = "superswarm_read_status"
CHECK = "superswarm_check_inline"
# This stdio server serializes requests. Nothing here is persisted or sent over HTTP.
_VIEWS = {}
_VIEW_LIMIT = 128
_FRESH = 7.0
_VIEW_PATTERN = r"^[a-f0-9]{32}$"
ID = r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$"
INPUT = {
    "type": "object", "additionalProperties": False,
    "required": ["fleet_id"],
    "properties": {"fleet_id": {"type": "string", "pattern": ID,
                     "description": "Exact public fleet_id from the current SuperSwarm manifest. Never use a path."}},
}
_VIEW_ID = {"type": "string", "pattern": _VIEW_PATTERN,
            "description": "The view_id from this invocation of superswarm_live."}
SHOW_INPUT = dict(INPUT, properties={**INPUT["properties"], "live_only": {
    "type": "boolean", "description": "Do not load or retain a timeline. Use for a live preflight."}})
POLL_INPUT = dict(INPUT, properties={**INPUT["properties"], "view_id": _VIEW_ID,
    "display_mode": {"type": "string", "enum": ["inline", "other", "unknown"]}})
CHECK_INPUT = dict(INPUT, required=["fleet_id", "view_id"],
                   properties={**INPUT["properties"], "view_id": _VIEW_ID})
# MCP sets the resource URI on ui. Codex reads the placement from the
# distinct OpenAI extension on the descriptor, even before the call returns.
META = {"openai/ui": {"preferredModelDisplayMode": "inline"},
        "ui": {"resourceUri": URI,
               "visibility": ["model", "app"]},
        "openai/outputTemplate": URI, "openai/widgetAccessible": True}
READ = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
        "openWorldHint": False}
TOOLS = [
    {"name": SHOW, "title": "SuperSwarm · 实时进度",
     "description": "Show the inline, continuously updating SuperSwarm worker card. "
                    "Call once with the exact fleet_id at launch, including before the first worker joins. "
                    "Use live_only=true with a fresh fleet_id to check the card before starting workers. "
                    "Inspect superswarm_check_inline with the returned view_id. Never poll the app tool yourself.",
     "inputSchema": SHOW_INPUT, "annotations": READ, "_meta": META},
    {"name": POLL, "title": "SuperSwarm · 读取进度",
     "description": "Read the same fleet's counters for the open inline widget, without rendering a new widget.",
     "inputSchema": POLL_INPUT, "annotations": READ,
     "_meta": {"ui": {"visibility": ["app"]}, "openai/widgetAccessible": True}},
    {"name": CHECK, "title": "SuperSwarm · 检查卡片连接",
     "description": "Check for two fresh, visible, inline polls from a specific view. "
                    "No UI or workers are created. Check after about five seconds. "
                    "If a live demonstration is conditional on the card, do not launch unless inline_ready is true.",
     "inputSchema": CHECK_INPUT, "annotations": READ, "_meta": {"ui": {"visibility": ["model"]}}},
]
RESOURCE = {
    "name": "SuperSwarm · 实时蜂群",
    "description": "Current tasks, board-confirmed delivery order, sign-off and optional history for one fleet.",
    "path": HERE.parent / "ui" / "codex-inline.html",
    "_meta": {"ui": {"prefersBorder": True, "csp": {"connectDomains": [], "resourceDomains": []}},
              "openai/widgetDescription": "Worker progress in the current conversation; only observed samples are shown.",
              "openai/widgetCSP": {"connect_domains": [], "resource_domains": []}},
}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _label(value, fallback, limit=48):
    text = scanner._sanitize_text(str(value or ""), 140)
    text = re.sub(r"^(?:\[[^]]+\]\s*)+|\s*·\s*(SuperSwarm|SwarmPro)$", "", text)
    if not text or re.search(r"[\u202a-\u202e\u2066-\u2069]|[/\\<>{}@=]|(?:secret|token|passwor|cookie|private.key)", text, re.I):
        return fallback
    return " ".join(text.split())[:limit] or fallback


def _manifest(fleet_id):
    """Resolve only via the existing registry. Never accept an arbitrary file from the app."""
    registry = scanner._resolve_fleets_registry()
    if not registry.exists():
        return None
    records = json.loads(registry.read_text(encoding="utf-8"))["fleets"]
    matches = [r for r in records if r.get("fleet_id") == fleet_id]
    if not matches:
        return None
    if len(matches) != 1:
        raise ValueError("ambiguous fleet")
    record = matches[0]
    path = Path(record["manifest_path"]).expanduser()
    if not path.is_absolute() or not path.is_file() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("unavailable manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest["fleet_id"] != fleet_id:
        raise ValueError("fleet registration changed")
    if not manifest.get("initiator"):
        manifest["initiator"] = record.get("initiator") or "unknown"
    manifest["_source"] = path
    return manifest


def observe(fleet_id, *, include_history=False):
    if not isinstance(fleet_id, str) or not re.fullmatch(ID, fleet_id):
        raise ValueError("invalid id")
    base = {"schema": "superswarm.inline.v1", "fleet_id": fleet_id, "at": _now()}
    manifest = _manifest(fleet_id)
    if manifest is None:
        return dict(base, connection="waiting")
    sessions = manifest.get("sessions", [])
    if not isinstance(sessions, list) or len(sessions) > 128:
        raise ValueError("invalid registration")
    if not sessions:
        return dict(base, connection="waiting")
    rows, activity = [], []
    brain = scanner._resolve_brain_root(None)
    cli = scanner._resolve_cli_conv_dir()
    for idx, spec in enumerate(sessions):
        cid = str(spec.get("conversation_id") or "")
        if cid and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", cid):
            raise ValueError("invalid conversation")
        events = []
        row = scanner._scan_fleet_session(
            fleet_id, manifest, spec, idx, len(sessions), brain, cli, False,
            on_swarm_data=lambda plan, board: events.append(inline_activity.index(
                plan, board, public_plan=spec.get("public_plan_tasks") is True)))
        activity.append(events[0] if events else ({}, {}))
        if cid:
            roster = feedback.session_root(brain, cid) / cid / ".system_generated/swarm/members.json"
            if roster.exists() and not (row.get("workers") or row.get("retired_worker_details")):
                # A partial file must not briefly reset the counters during a native write.
                decoded = json.loads(roster.read_text(encoding="utf-8"))
                if not isinstance(decoded, (list, dict)):
                    raise ValueError("unavailable roster")
        rows.append(row)
    counts = Counter(row["state"] for row in rows)
    counts["total_sessions"] = len(rows)
    phase = scanner._rollup_fleet_status(counts)
    host = manifest.get("initiator") or "unknown"
    fleet = {"fleet_id": fleet_id, "initiator": host, "status": phase, "sessions": rows}
    beat = feedback.heartbeat(fleet, manifest)
    # The native scanner can infer "done" as soon as all handoff checks pass.
    # Acceptance belongs to the supervisor and needs its own manifest evidence.
    if phase == "done" and beat["delivered_groups"] < len(rows):
        phase = "review"
    if phase == "running" and not beat["total_created_workers"] and not any(g["board_seq"] for g in beat["groups"]):
        phase = "boot"
    groups = []
    planned_count = sum(len(set(titles) | set(feedback.public_tasks(spec.get("worker_tasks"))))
                        for spec, (titles, _) in zip(sessions, activity))
    compact = max(beat["total_created_workers"], planned_count) <= 12
    for idx, (g, spec, row) in enumerate(zip(beat["groups"], sessions, rows)):
        group = {k: g[k] for k in ("state", "round", "total", "ready", "accepted", "board_seq", *feedback.COUNTERS)}
        if group["state"] == "done" and not group["accepted"]:
            group["state"] = "review"
        group["name"] = _label(spec.get("base_title") or spec.get("title") or spec.get("slice"), f"小组 {idx+1}", 28)
        inline_activity.decorate(group, row, spec, activity[idx], compact, _label)
        groups.append(group)
    snap = dict(base, connection="ok", at=_now(), title=_label(beat["title"], "SuperSwarm"),
                initiator=host if host in feedback.HOSTS else "unknown", phase=phase,
                groups=groups, total=beat["total_created_workers"], signed=beat["delivered_groups"],
                ready=beat["ready_groups"], board=sum(int(g["board_seq"] or 0) for g in groups),
                **{k: beat[k+"_workers"] for k in feedback.COUNTERS})

    if include_history:
        return snap, inline_history.read_prior(manifest["_source"], manifest, snap)
    return snap


def _valid(args, *, view=False, check=False):
    schema = CHECK_INPUT if check else SHOW_INPUT if view else POLL_INPUT
    if not isinstance(args, dict) or not set(schema["required"]) <= set(args) <= set(schema["properties"]):
        return False
    if not isinstance(args["fleet_id"], str) or not re.fullmatch(ID, args["fleet_id"]):
        return False
    if "view_id" in args and (not isinstance(args["view_id"], str) or not re.fullmatch(_VIEW_PATTERN, args["view_id"])):
        return False
    if "display_mode" in args and ("view_id" not in args or args["display_mode"] not in ("inline", "other", "unknown")):
        return False
    return isinstance(args.get("live_only", False), bool)


def _new_view(fleet_id, live_only):
    if len(_VIEWS) >= _VIEW_LIMIT:
        _VIEWS.pop(next(iter(_VIEWS)))
    key = uuid.uuid4().hex
    _VIEWS[key] = {"fleet": fleet_id, "live_only": live_only, "polls": 0, "last": None}
    return key


def _acknowledge(args, data):
    # The card supplies its own view ID only after a visible render. A plain
    # status read, an old card or a non-inline view cannot satisfy a preflight.
    key = args.get("view_id")
    entry = _VIEWS.get(key)
    if not entry or entry["fleet"] != args["fleet_id"]:
        return
    if (args.get("display_mode") != "inline" or data.get("connection") not in ("ok", "waiting")
            or data.get("phase") == "archived"):
        entry.update(last=None, polls=0)
        return
    now = time.monotonic()
    age = now - entry["last"] if entry["last"] is not None else None
    if age is None or age > _FRESH:
        entry.update(last=now, polls=1)
    elif age >= 1.0:
        entry.update(last=now, polls=entry["polls"] + 1)
    # Keep the bounded cache ordered by most recent activity.
    _VIEWS[key] = _VIEWS.pop(key)


def check_inline(args):
    if not _valid(args, check=True):
        return {"isError": True, "content": [{"type": "text", "text": "请提供这张卡片的 fleet_id 和 view_id。"}]}
    entry = _VIEWS.get(args["view_id"])
    if not entry or entry["fleet"] != args["fleet_id"]:
        entry = {}
    last = entry.get("last")
    age = time.monotonic() - last if last is not None else None
    polls = entry.get("polls", 0) if age is not None and age <= _FRESH else 0
    data = {"fleet_id": args["fleet_id"], "inline_ready": polls >= 2,
            "recent_polls": polls, "live_only": entry.get("live_only", False)}
    text = "本张对话卡片正在请求实时数据。" if data["inline_ready"] else "尚未确认本张卡片在对话内持续刷新。"
    return {"content": [{"type": "text", "text": text}], "structuredContent": data}


def invoke(args, view):
    if not _valid(args, view=view):
        return {"isError": True, "content": [{"type": "text", "text": "请核对战役编号和卡片参数。"}]}
    fleet_id = args["fleet_id"]
    live_only = bool(args.get("live_only"))
    try:
        result = observe(fleet_id, include_history=view and not live_only)
        data, prior = result if isinstance(result, tuple) else (result, [])
    except (ValueError, OSError, TypeError, KeyError, AttributeError, IndexError, OverflowError, RecursionError):
        prior = []
        data = {"schema": "superswarm.inline.v1", "fleet_id": fleet_id, "connection": "unavailable", "at": _now()}
    if data["connection"] == "ok" and data.get("phase") == "boot" and not data.get("total"):
        text = f"{data['title']} · 等待成员加入"
    elif data["connection"] == "ok":
        text = (f"{data['title']} · {data['total']} Worker · 活跃 {data['working']} · 已交付 {data['delivered']}"
                f" · 待命 {data['waiting']} · 卡顿 {data['stuck']} · 自动清理 {data['auto_cleaned']}"
                f" · 签收 {data['signed']}/{len(data['groups'])}")
    elif data["connection"] == "waiting":
        text = "等待此战役注册，暂时没有成员读数。"
    else:
        text = "本次未能读取蜂群，保留最近一次有效数据。"
    result = {"content": [{"type": "text", "text": text}], "structuredContent": data}
    if not view:
        _acknowledge(args, data)
    else:
        data["view_id"] = _new_view(fleet_id, live_only)
        data["live_only"] = live_only
        result["_meta"] = dict(META)
        if prior:
            result["_meta"]["superswarm/observations"] = prior
    return result


def record_point(fleet_id):
    """Optional supervisor CLI. No MCP tool exposes this operation."""
    snap = observe(fleet_id)
    if snap["connection"] != "ok":
        raise ValueError("unavailable fleet")
    manifest = _manifest(fleet_id)
    return inline_history.save_points(manifest["_source"], manifest, [snap], append=True)


def main():
    if sys.argv[1:]:
        if len(sys.argv) == 3 and sys.argv[1] == "--save-point":
            try:
                print(record_point(sys.argv[2]))
                return 0
            except (ValueError, OSError, AttributeError, IndexError, KeyError, TypeError):
                print("No local observation saved.", file=sys.stderr)
                return 1
        print("Usage: codex_inline.py [--save-point FLEET_ID]", file=sys.stderr)
        return 2
    # Replace, never extend, the legacy app's catalogue in this dedicated stdio process.
    # This leaves the separate Antigravity registration entirely untouched.
    server.SERVER_NAME = "superswarm_inline"
    server.RESOURCES_META = {URI: RESOURCE}
    server.TOOLS_SPEC = TOOLS
    server.TOOL_HANDLERS = {SHOW: lambda args: invoke(args, True),
                            POLL: lambda args: invoke(args, False), CHECK: check_inline}
    return server.main()


if __name__ == "__main__":
    raise SystemExit(main())
