#!/usr/bin/env python3
"""SuperSwarm CLI — unleash +/++/+++ Berserk Mode on Google Antigravity native Swarm.

Zero-dependency Python 3.9+ toolkit:
  - install    : Install /superswarm (and optional /swarmpro alias) SKILL.md safely
  - doctor     : Audit local Antigravity Swarm readiness (metadata count only)
  - compose    : Generate /superswarm (+/++/+++/uncapped) prompt, roster & valid plan.json
  - inspect    : Analyze a swarm folder or compute anonymized aggregate telemetry
  - plan-check : Strictly validate plan.json against swarm_pane Overview rules
"""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import re
import shutil
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent
SKILL_SUPERSWARM = REPO_ROOT / ".agents" / "skills" / "superswarm" / "SKILL.md"
SKILL_SWARMPRO = REPO_ROOT / ".agents" / "skills" / "swarmpro" / "SKILL.md"
FLEET_SCRIPT = REPO_ROOT / "scripts" / "swarm_fleet.py"
FEEDBACK_SCRIPT = REPO_ROOT / "plugin" / "server" / "fleet_feedback.py"
CONSOLE_HTML = REPO_ROOT / "console" / "index.html"
HANDOFF_SCHEMA_V2 = REPO_ROOT / "schemas" / "handoff.v2.schema.json"
PRESETS_PATH = REPO_ROOT / "presets" / "presets.json"
PLUGIN_SRC_DIR = REPO_ROOT / "plugin"
DEFAULT_DEMO_DIR = REPO_ROOT / "examples" / "sample-swarm-turbo-11"

RE_ABS_PATH = re.compile(r"(/Users/[^\s\"'`,;)]+|/home/[^\s\"'`,;)]+|/Volumes/[^\s\"'`,;)]+|[A-Za-z]:\\[^\s\"'`,;)]+)")
RE_SECRET = re.compile(r"\b(ghp_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9\-_]{10,}|AIza[A-Za-z0-9\-_]{10,})\b")
RE_MENTION_ALL = re.compile(r"(?<!\w)@all\b")
RE_MENTION_CHANNEL = re.compile(r"@#([a-z0-9_-]+)")
RE_SEQ_CITE = re.compile(r"(?<!\w)#(\d+)\b")
RE_DONE = re.compile(r"\[done\]", re.IGNORECASE)
RE_CHECKPOINT = re.compile(r"\[checkpoint\]", re.IGNORECASE)
RE_STALL = re.compile(r"\[stall\]", re.IGNORECASE)
RE_QUOTA = re.compile(r"\[quota\]", re.IGNORECASE)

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


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _sanitize_text(text: str) -> str:
    return RE_SECRET.sub("<REDACTED_SECRET>", RE_ABS_PATH.sub("<REDACTED_PATH>", text))


def _word_count(text: str) -> int:
    s = text.strip()
    return len(s.split()) if s else 0


def _install_single(src: Path, dst: Path, dry_run: bool) -> Dict[str, str]:
    src_bytes = src.read_bytes()
    if dst.exists():
        if dst.read_bytes() == src_bytes:
            return {"target": str(dst), "status": "up-to-date", "backup": ""}
        ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = dst.with_name(f"{dst.name}.bak.{ts}")
        if not dry_run:
            shutil.copy2(dst, backup)
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src_bytes)
        return {"target": str(dst), "status": "updated" if not dry_run else "would-update", "backup": str(backup)}
    if not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src_bytes)
    return {"target": str(dst), "status": "installed" if not dry_run else "would-install", "backup": ""}


def _should_skip_plugin_file(rel: Path) -> bool:
    parts = set(rel.parts)
    if "__pycache__" in parts:
        return True
    name = rel.name
    if name == ".DS_Store" or name.endswith((".pyc", ".pyo")) or ".bak." in name:
        return True
    return False


def cmd_install(args: argparse.Namespace) -> int:
    if not SKILL_SUPERSWARM.exists():
        print(f"ERROR: Skill source missing: {SKILL_SUPERSWARM}", file=sys.stderr)
        return 1
    if args.with_mcp_app and not PLUGIN_SRC_DIR.exists():
        print(f"ERROR: Plugin source missing: {PLUGIN_SRC_DIR}", file=sys.stderr)
        return 1
    home = Path(args.home).expanduser() if args.home else Path.home()
    roots: List[Path] = []
    if args.target in ("antigravity", "both"):
        roots.append(home / ".gemini" / "config" / "skills")
    if args.target in ("agents", "both"):
        roots.append(home / ".agents" / "skills")

    results: List[Dict[str, str]] = []
    for r in roots:
        results.append(_install_single(SKILL_SUPERSWARM, r / "superswarm" / "SKILL.md", args.dry_run))
        if FLEET_SCRIPT.exists():
            results.append(_install_single(FLEET_SCRIPT, r / "superswarm" / "scripts" / "swarm_fleet.py", args.dry_run))
        if FEEDBACK_SCRIPT.exists():
            results.append(_install_single(FEEDBACK_SCRIPT, r / "superswarm" / "scripts" / "fleet_feedback.py", args.dry_run))
        if HANDOFF_SCHEMA_V2.exists():
            results.append(_install_single(HANDOFF_SCHEMA_V2, r / "superswarm" / "schemas" / "handoff.v2.schema.json", args.dry_run))
        if not args.no_alias and SKILL_SWARMPRO.exists():
            results.append(_install_single(SKILL_SWARMPRO, r / "swarmpro" / "SKILL.md", args.dry_run))

    if args.with_mcp_app:
        plugin_dst = home / ".gemini" / "config" / "plugins" / "superswarm"
        for src in sorted(PLUGIN_SRC_DIR.rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(PLUGIN_SRC_DIR)
            if _should_skip_plugin_file(rel):
                continue
            results.append(_install_single(src, plugin_dst / rel, args.dry_run))
        if CONSOLE_HTML.exists():
            results.append(_install_single(CONSOLE_HTML, plugin_dst / "console" / "index.html", args.dry_run))
        results.append(_install_single(SKILL_SUPERSWARM, plugin_dst / "skills" / "superswarm" / "SKILL.md", args.dry_run))
        if PRESETS_PATH.exists():
            results.append(_install_single(PRESETS_PATH, plugin_dst / "presets" / "presets.json", args.dry_run))

    if args.json:
        print(json.dumps({"ok": True, "dry_run": args.dry_run, "with_mcp_app": bool(args.with_mcp_app), "results": results}, indent=2))
    else:
        for r in results:
            bkp = f" (backup: {r['backup']})" if r["backup"] else ""
            print(f"[{r['status']}] {r['target']}{bkp}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    home = Path(args.home).expanduser() if args.home else Path.home()
    checks: List[Dict[str, str]] = []

    py_ok = sys.version_info >= (3, 9)
    checks.append({
        "name": "python_version",
        "status": "pass" if py_ok else "fail",
        "detail": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "fix": "" if py_ok else "Install Python 3.9+",
    })

    builtin_dir = home / ".gemini" / "antigravity" / "builtin" / "skills"
    for skill in ("native_swarm", "swarm_pane", "swarm_monitor"):
        p = builtin_dir / skill / "SKILL.md"
        checks.append({
            "name": f"builtin:{skill}",
            "status": "pass" if p.exists() else "warn",
            "detail": "present" if p.exists() else "not found in default path",
            "fix": "" if p.exists() else "Update Google Antigravity to a build with native /swarm",
        })

    for sname in ("superswarm", "swarmpro"):
        installed_paths = [
            home / ".gemini" / "config" / "skills" / sname / "SKILL.md",
            home / ".agents" / "skills" / sname / "SKILL.md",
        ]
        found = [str(p) for p in installed_paths if p.exists()]
        checks.append({
            "name": f"skill:{sname}",
            "status": "pass" if found else "warn",
            "detail": ", ".join(found) if found else "not installed yet",
            "fix": "" if found else "Run: python3 superswarm.py install --target both",
        })

    plugin_dir = home / ".gemini" / "config" / "plugins" / "superswarm"
    plugin_req = ("plugin.json", "mcp_config.json", "server/mcp_server.py")
    missing_plugin = [rel for rel in plugin_req if not (plugin_dir / rel).exists()]
    if not missing_plugin:
        plugin_status = "pass"
        plugin_detail = f"{plugin_dir} ({', '.join(plugin_req)})"
        plugin_fix = ""
    elif not plugin_dir.exists():
        plugin_status = "pass"
        plugin_detail = "optional / not installed (default uses 100% native Antigravity Swarm UI)"
        plugin_fix = ""
    else:
        plugin_status = "warn"
        plugin_detail = f"{plugin_dir} missing: {', '.join(missing_plugin)}"
        plugin_fix = "Run: python3 superswarm.py install --target both --with-mcp-app"
    checks.append({
        "name": "plugin:superswarm",
        "status": plugin_status,
        "detail": plugin_detail,
        "fix": plugin_fix,
    })

    brain_dir = home / ".gemini" / "antigravity" / "brain"
    swarm_count = len(glob.glob(str(brain_dir / "*" / ".system_generated" / "swarm" / "swarm.json"))) if brain_dir.exists() else 0
    checks.append({
        "name": "local_swarm_sessions",
        "status": "pass",
        "detail": f"{swarm_count} session(s) detected (metadata count only)",
        "fix": "",
    })

    has_fail = any(c["status"] == "fail" for c in checks)
    if args.json:
        print(json.dumps({"ok": not has_fail, "checks": checks}, indent=2))
    else:
        print("SuperSwarm Doctor")
        print("=" * 44)
        for c in checks:
            print(f"[{c['status'].upper().ljust(4)}] {c['name']}: {c['detail']}")
            if c["fix"]:
                print(f"       -> {c['fix']}")
    return 1 if has_fail else 0


def validate_plan(plan: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if not isinstance(plan, dict):
        return ["Root must be a JSON object."]

    goal = plan.get("goal")
    if not isinstance(goal, dict):
        errors.append("Missing required 'goal' object.")
    else:
        title = str(goal.get("title", "")).strip()
        line = str(goal.get("line", "")).strip()
        tw, lw = _word_count(title), _word_count(line)
        if tw < 4 or tw > 8:
            errors.append(f"goal.title must be 4-8 words (got {tw}: {title!r}).")
        if lw < 1 or lw > 12:
            errors.append(f"goal.line must be 1-12 words (got {lw}: {line!r}).")

    tasks = plan.get("tasks")
    if not isinstance(tasks, dict) or not tasks:
        errors.append("Missing or empty 'tasks' object.")
        tasks = {}

    threads = plan.get("threads")
    if not isinstance(threads, list) or not (1 <= len(threads) <= 6):
        errors.append(f"'threads' must contain 1-6 groups (got {len(threads) if isinstance(threads, list) else 'invalid'}).")
        threads = []

    seen_in_threads: Dict[str, List[str]] = {}
    for idx, t in enumerate(threads):
        if not isinstance(t, dict):
            errors.append(f"threads[{idx}] must be an object.")
            continue
        tid = str(t.get("id", f"idx-{idx}"))
        for req_key in ("id", "title", "goal", "tasks"):
            if req_key not in t or not t[req_key]:
                errors.append(f"threads[{tid}] missing '{req_key}'.")
        t_tasks = t.get("tasks", [])
        if not isinstance(t_tasks, list):
            errors.append(f"threads[{tid}].tasks must be a list.")
            continue
        for w in t_tasks:
            if w not in tasks:
                errors.append(f"threads[{tid}] references unknown worker '{w}'.")
            seen_in_threads.setdefault(w, []).append(tid)

    for w in tasks:
        assigned = seen_in_threads.get(w, [])
        if len(assigned) == 0:
            errors.append(f"Worker '{w}' in tasks is not assigned to any thread.")
        elif len(assigned) > 1:
            errors.append(f"Worker '{w}' is assigned to multiple threads: {assigned}.")
    return errors


def cmd_plan_check(args: argparse.Namespace) -> int:
    path = Path(args.plan_path)
    if not path.exists():
        print(f"ERROR: File not found: {path}", file=sys.stderr)
        return 1
    try:
        plan = _load_json(path)
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {path}: {exc}", file=sys.stderr)
        return 1
    errors = validate_plan(plan)
    if args.json:
        print(json.dumps({"ok": len(errors) == 0, "path": str(path), "errors": errors}, indent=2))
    else:
        if not errors:
            print(f"[PASS] {path} satisfies swarm_pane plan.json rules.")
        else:
            print(f"[FAIL] {path} has {len(errors)} issue(s):")
            for err in errors:
                print(f"  - {err}")
    return 0 if not errors else 1


def _load_presets() -> List[Dict[str, Any]]:
    return _load_json(PRESETS_PATH).get("presets", [])


def _fit_title_words(text: str, min_w: int = 4, max_w: int = 8) -> str:
    words = [w for w in text.strip().split() if w][:max_w]
    pad = ["parallel", "swarm", "delivery", "plan"]
    i = 0
    while len(words) < min_w:
        words.append(pad[i % len(pad)])
        i += 1
    return " ".join(words)


def _fit_line_words(text: str, max_w: int = 12) -> str:
    words = [w for w in text.strip().split() if w]
    return " ".join(words[:max_w]) if words else "Parallel isolated slices with independent verification."


def _parse_session_spec(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {"symbol": "", "mode": "single", "sessions": 1}
    tok = raw.strip().lower()
    m = re.fullmatch(r"(\d+)s", tok)
    if m:
        k = max(1, int(m.group(1)))
        return {"symbol": f"{k}s", "mode": "fleet", "sessions": k}
    mapping = {
        "s": ("s", 3),
        "ss": ("ss", 5),
        "sss": ("sss", 6),
    }
    if tok in mapping:
        sym, cnt = mapping[tok]
        return {"symbol": sym, "mode": "fleet", "sessions": cnt}
    if tok.isdigit() and int(tok) >= 1:
        k = int(tok)
        return {"symbol": f"{k}s", "mode": "fleet", "sessions": k}
    raise ValueError(f"Invalid --sessions value '{raw}'. Use s | ss | sss | <K>s.")


def _build_composition(
    preset: Dict[str, Any],
    raw_mode: str,
    requested_workers: Optional[int],
    goal: Optional[str],
    workspace_pref: str,
    stack_goal: bool,
    raw_sessions: Optional[str] = None,
) -> Dict[str, Any]:
    mode = MODE_ALIASES.get(raw_mode.lower(), "pro")
    spec = TIER_SPEC[mode]
    sess = _parse_session_spec(raw_sessions)
    base_roles = [dict(r) for r in preset["roles"]]
    target_n = requested_workers if requested_workers is not None else max(spec["floor"], spec["default"])
    if target_n < 1:
        target_n = 1
    warning = ""
    if target_n > 32:
        warning = (
            f"Requested {target_n} workers (>32). Antigravity has no hard horizontal cap, "
            "but prefer wave-pooling <=24 for coupled code writers; read-only/audit scales cleanly."
        )

    roles = list(base_roles)
    if target_n < len(roles):
        verifiers = [r for r in roles if r["name"].startswith("verifier")]
        builders = [r for r in roles if not r["name"].startswith("verifier")]
        keep_v = 1 if (target_n >= 3 and verifiers) else 0
        roles = builders[: target_n - keep_v] + verifiers[:keep_v]
    else:
        extra = 1
        while len(roles) < target_n:
            if (len(roles) + 1) % 4 == 0:
                roles.append({
                    "name": f"verifier-extra-{extra}",
                    "channel": "qa",
                    "owns": "(read-only)",
                    "task": "Independent read-only verification for added vertical slices",
                    "workspace": "inherit",
                })
            else:
                roles.append({
                    "name": f"slice-extra-{extra}",
                    "channel": preset["channels"][0] if preset.get("channels") else "core",
                    "owns": f"modules/extra-{extra}/",
                    "task": f"Parallel vertical slice {extra} against frozen contract",
                    "workspace": "share" if workspace_pref in ("auto", "share") else "inherit",
                })
            extra += 1

    for r in roles:
        if r["owns"] == "(read-only)":
            r["workspace"] = "inherit"
        elif workspace_pref in ("share", "inherit"):
            r["workspace"] = workspace_pref

    goal_text = goal or preset["goal_en"]
    plan_tasks = {r["name"]: r["task"] for r in roles}
    plan_tasks["monitor"] = "Stall monitor (3-min cron watchdog)"

    grouped: Dict[str, List[str]] = {}
    for r in roles:
        grouped.setdefault(r.get("channel") or "core", []).append(r["name"])
    qa_key = "qa" if "qa" in grouped else next(iter(grouped.keys()))
    grouped[qa_key].append("monitor")

    threads = [
        {
            "id": f"t-{ch}",
            "title": f"{ch.title()} Workstream",
            "goal": f"Complete and verify all #{ch} slices.",
            "tasks": members,
        }
        for ch, members in list(grouped.items())[:6]
    ]

    plan = {
        "goal": {
            "title": _fit_title_words(f"{preset['name_en']} swarm"),
            "line": _fit_line_words(goal_text),
        },
        "tasks": plan_tasks,
        "threads": threads,
    }

    prefix = "/goal /superswarm" if stack_goal else "/superswarm"
    flag = spec["symbol"] if spec["symbol"] else str(len(roles))
    if mode == "uncapped":
        flag = str(len(roles))
    cmd_head = f"{prefix} {flag} {sess['symbol']} {goal_text}" if sess["symbol"] else f"{prefix} {flag} {goal_text}"
    channels_list = list(grouped.keys())
    fleet_note = (
        f" | fleet={sess['sessions']} child sessions ({sess['symbol']}, SSS v2 Plan B auto-archive)"
        if sess["mode"] == "fleet"
        else ""
    )
    prompt_lines = [
        cmd_head,
        "",
        f"Configuration: tier={mode} ({flag}) | {len(roles)} task workers + 1 monitor{fleet_note} | channels: {', '.join('#' + c for c in channels_list)} | workspace: {workspace_pref} | build cap: {spec['build_jobs']}",
        "",
        "Strict Single-Owner Roster:",
    ]
    for r in roles:
        prompt_lines.append(
            f"- {r['name']} (#{r.get('channel','core')}, workspace:{r['workspace']}): owns {r['owns']} — {r['task']}"
        )
    prompt_lines.extend([
        "- monitor: 3-minute cron stall watchdog (swarm_monitor skill)",
        "",
        "12 Native Capabilities Active: title, live plan.json, Screenshot: UI reel, waiting 0-token park, #seq citations, doorbell @mention, #channel routing, workspace:share isolation, tasks/n sharding, fork(), in-place model hot-swap, monitor + Stuck/Waiting recovery.",
    ])
    if sess["mode"] == "fleet":
        prompt_lines.extend([
            "",
            "SSS v2 Fleet Lifecycle: Meta-Coordinator (🏁) launches parallel child /superswarm sessions via swarm_fleet.py, syncs 7-state sidebar HUD (⚡/🔄/🔁 R<n>/⚠️/🧪/✅/📦) + conversationGroupId + 4D tags, enforces 4-layer delivery (HANDOFF.json v2, DELIVERY.md, validate, FLEET_REPORT.md), and Plan B auto-archives accepted slices.",
        ])
    if warning:
        prompt_lines.append(f"\nNote: {warning}")

    return {
        "command": "\n".join(prompt_lines),
        "mode": mode,
        "symbol": flag,
        "session_symbol": sess["symbol"],
        "session_count": sess["sessions"],
        "fleet_mode": sess["mode"] == "fleet",
        "worker_count": len(roles),
        "monitor_count": 1,
        "channels": channels_list,
        "warning": warning,
        "roles": roles,
        "plan": plan,
    }


def cmd_compose(args: argparse.Namespace) -> int:
    presets = _load_presets()
    preset = next((p for p in presets if p["id"] == args.preset), None)
    if not preset:
        ids = ", ".join(p["id"] for p in presets)
        print(f"ERROR: Unknown preset '{args.preset}'. Available: {ids}", file=sys.stderr)
        return 1
    try:
        comp = _build_composition(
            preset=preset,
            raw_mode=args.mode,
            requested_workers=args.workers,
            goal=args.goal,
            workspace_pref=args.workspace,
            stack_goal=args.stack_goal,
            raw_sessions=args.sessions,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if comp["warning"] and args.format != "json":
        print(f"WARNING: {comp['warning']}", file=sys.stderr)
    if args.format == "json":
        print(json.dumps(comp, indent=2, ensure_ascii=False))
    else:
        print(comp["command"])
        print("\n--- plan.json ---")
        print(json.dumps(comp["plan"], indent=2, ensure_ascii=False))
    return 0


def _inspect_directory(swarm_dir: Path, sanitize: bool = False) -> Dict[str, Any]:
    meta = _load_json(swarm_dir / "swarm.json") if (swarm_dir / "swarm.json").exists() else {}
    members_raw = _load_json(swarm_dir / "members.json") if (swarm_dir / "members.json").exists() else {}
    plan = _load_json(swarm_dir / "plan.json") if (swarm_dir / "plan.json").exists() else None
    board_path = swarm_dir / "board.jsonl"

    messages: List[Dict[str, Any]] = []
    if board_path.exists():
        with board_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    messages.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    members_map = members_raw.get("members", {}) if isinstance(members_raw, dict) else {}
    title = members_raw.get("title", "") if isinstance(members_raw, dict) else ""

    brief_count = normal_count = seq_cited = at_all_count = at_channel_count = 0
    done_count = checkpoint_count = stall_count = quota_count = 0
    channel_counter: Counter[str] = Counter()
    sanitized_messages: List[Dict[str, Any]] = []

    for m in messages:
        kind = m.get("kind", "normal")
        txt = str(m.get("text", ""))
        ch = str(m.get("channel") or "main")
        channel_counter[ch] += 1
        if kind == "brief":
            brief_count += 1
        else:
            normal_count += 1
            if RE_SEQ_CITE.search(txt):
                seq_cited += 1
        if RE_MENTION_ALL.search(txt):
            at_all_count += 1
        if RE_MENTION_CHANNEL.search(txt):
            at_channel_count += 1
        if RE_DONE.search(txt):
            done_count += 1
        if RE_CHECKPOINT.search(txt):
            checkpoint_count += 1
        if RE_STALL.search(txt):
            stall_count += 1
        if RE_QUOTA.search(txt):
            quota_count += 1
        if sanitize:
            sanitized_messages.append({
                "seq": m.get("seq"),
                "agent": m.get("agent"),
                "channel": ch,
                "kind": kind,
                "time": m.get("time", ""),
                "text": _sanitize_text(txt),
            })

    sanitized_members: Dict[str, Any] = {}
    phase_counter: Counter[str] = Counter()
    ws_counter: Counter[str] = Counter()
    for name, info in members_map.items():
        if not isinstance(info, dict):
            continue
        phase = info.get("phase", "unknown")
        ws = info.get("workspace_mode", "inherit")
        phase_counter[phase] += 1
        ws_counter[ws] += 1
        sanitized_members[name] = {
            "role": info.get("role", name),
            "workspace_mode": ws,
            "phase": phase,
            "wake_mode": info.get("wake_mode", "mentions"),
            "killed": bool(info.get("killed", False)),
            "model": info.get("applied_model") or info.get("model") or "",
            "last_read_seq": info.get("last_read_seq", 0),
        }

    plan_errors = validate_plan(plan) if plan is not None else ["plan.json missing"]
    report: Dict[str, Any] = {
        "schema": "superswarm.inspect.v1",
        "title": _sanitize_text(title) if sanitize else title,
        "swarm_id": "sanitized" if sanitize else meta.get("swarm_id", ""),
        "members_total": len(sanitized_members),
        "workers_excluding_coordinator": len([k for k in sanitized_members if k != "coordinator"]),
        "phase_breakdown": dict(phase_counter),
        "workspace_breakdown": dict(ws_counter),
        "messages_total": len(messages),
        "brief_count": brief_count,
        "normal_count": normal_count,
        "channels": dict(channel_counter),
        "seq_citation_count": seq_cited,
        "seq_citation_pct_of_normal": round(100.0 * seq_cited / normal_count, 1) if normal_count else 0.0,
        "at_all_count": at_all_count,
        "at_channel_count": at_channel_count,
        "done_count": done_count,
        "checkpoint_count": checkpoint_count,
        "stall_count": stall_count,
        "quota_count": quota_count,
        "plan_valid": len(plan_errors) == 0,
        "plan_errors": plan_errors,
    }
    if sanitize:
        report["members"] = sanitized_members
        report["messages"] = sanitized_messages
        if plan is not None:
            report["plan"] = plan
    return report


def _inspect_brain_summary(brain_root: Path) -> Dict[str, Any]:
    swarm_files = sorted(glob.glob(str(brain_root / "*" / ".system_generated" / "swarm" / "swarm.json")))
    member_counts: List[int] = []
    msg_counts: List[int] = []
    plan_count = total_msgs = brief_msgs = normal_msgs = seq_cited = at_all = done_tags = 0

    for sf in swarm_files:
        d = Path(sf).parent
        r = _inspect_directory(d, sanitize=False)
        if (d / "plan.json").exists():
            plan_count += 1
        member_counts.append(r["workers_excluding_coordinator"])
        msg_counts.append(r["messages_total"])
        total_msgs += r["messages_total"]
        brief_msgs += r["brief_count"]
        normal_msgs += r["normal_count"]
        seq_cited += r["seq_citation_count"]
        at_all += r["at_all_count"]
        done_tags += r["done_count"]

    n = len(swarm_files)
    return {
        "schema": "superswarm.telemetry_summary.v2",
        "sessions_analyzed": n,
        "plan_json_adopted": plan_count,
        "plan_json_adoption_pct": round(100.0 * plan_count / n, 1) if n else 0.0,
        "workers_min": min(member_counts) if member_counts else 0,
        "workers_median": int(statistics.median(member_counts)) if member_counts else 0,
        "workers_max_cumulative": max(member_counts) if member_counts else 0,
        "total_board_messages": total_msgs,
        "board_brief_messages": brief_msgs,
        "board_normal_messages": normal_msgs,
        "brief_ratio_pct": round(100.0 * brief_msgs / total_msgs, 1) if total_msgs else 0.0,
        "messages_with_seq_citation": seq_cited,
        "seq_citation_pct_of_normal": round(100.0 * seq_cited / normal_msgs, 1) if normal_msgs else 0.0,
        "messages_with_at_all": at_all,
        "done_closures": done_tags,
        "msgs_per_session_median": int(statistics.median(msg_counts)) if msg_counts else 0,
        "msgs_per_session_max": max(msg_counts) if msg_counts else 0,
    }


def cmd_inspect(args: argparse.Namespace) -> int:
    if args.brain_root and args.summary:
        root = Path(args.brain_root).expanduser()
        if not root.exists():
            print(f"ERROR: Brain root not found: {root}", file=sys.stderr)
            return 1
        print(json.dumps(_inspect_brain_summary(root), indent=2))
        return 0

    target = Path(args.dir).expanduser() if args.dir else DEFAULT_DEMO_DIR
    if not target.exists():
        print(f"ERROR: Swarm directory not found: {target}", file=sys.stderr)
        return 1

    report = _inspect_directory(target, sanitize=bool(args.export_sanitized))
    if args.export_sanitized:
        out_path = Path(args.export_sanitized).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[exported] {out_path} (sanitized, paths redacted)")
        return 0

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"SuperSwarm Inspection: {report['title'] or target.name}")
        print("=" * 52)
        print(f"Members      : {report['members_total']} ({report['workers_excluding_coordinator']} excl. coordinator)")
        print(f"Workspaces   : {report['workspace_breakdown']}")
        print(f"Messages     : {report['messages_total']} ({report['brief_count']} brief / {report['normal_count']} normal)")
        print(f"Channels     : {report['channels']}")
        print(f"#seq citing  : {report['seq_citation_count']} ({report['seq_citation_pct_of_normal']}% of normal)")
        print(f"@all / @#ch  : {report['at_all_count']} / {report['at_channel_count']}")
        print(f"Signals      : [checkpoint]={report['checkpoint_count']} [stall]={report['stall_count']} [quota]={report['quota_count']} [done]={report['done_count']}")
        print(f"plan.json    : {'VALID' if report['plan_valid'] else 'INVALID (' + str(len(report['plan_errors'])) + ' issues)'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="superswarm", description="Unleash +/++/+++ Berserk Mode on Antigravity native Swarm.")
    sub = p.add_subparsers(dest="command", required=True)

    pi = sub.add_parser("install", help="Install /superswarm (and /swarmpro alias) SKILL.md safely")
    pi.add_argument("--target", choices=("antigravity", "agents", "both"), default="both")
    pi.add_argument("--home", help="Override home directory")
    pi.add_argument("--no-alias", action="store_true", help="Skip installing /swarmpro compatibility alias")
    pi.add_argument("--with-mcp-app", action="store_true", help="(Optional/Experimental) Also install MCP App plugin & inline chat card into ~/.gemini/config/plugins/superswarm/")
    pi.add_argument("--dry-run", action="store_true")
    pi.add_argument("--json", action="store_true")
    pi.set_defaults(func=cmd_install)

    pd = sub.add_parser("doctor", help="Audit local Antigravity Swarm readiness")
    pd.add_argument("--home", help="Override home directory")
    pd.add_argument("--json", action="store_true")
    pd.set_defaults(func=cmd_doctor)

    pc = sub.add_parser("compose", help="Generate /superswarm (+/++/+++/uncapped) prompt & plan.json")
    pc.add_argument("--preset", default="fullstack-feature")
    pc.add_argument("--mode", default="pro", help="plus/+ | pro/++/turbo/狂暴 | ultra/+++/超载 | uncapped/max/不设限 | custom")
    pc.add_argument("--workers", type=int, help="Explicit worker count (no hard cap; >32 warns)")
    pc.add_argument("--sessions", help="Axis 2 fleet session intensity: s (2-3) | ss (3-5) | sss (5-8+) | <K>s")
    pc.add_argument("--goal", help="Custom task goal")
    pc.add_argument("--workspace", choices=("auto", "share", "inherit"), default="auto")
    pc.add_argument("--stack-goal", action="store_true", help="Prefix with /goal for overnight persistence")
    pc.add_argument("--format", choices=("markdown", "json"), default="markdown")
    pc.set_defaults(func=cmd_compose)

    pin = sub.add_parser("inspect", help="Inspect a Swarm folder or compute aggregate summary")
    pin.add_argument("--dir", help="Swarm directory containing board.jsonl & members.json")
    pin.add_argument("--brain-root", help="Antigravity brain root for --summary")
    pin.add_argument("--summary", action="store_true", help="Emit anonymized aggregate stats only")
    pin.add_argument("--export-sanitized", help="Write sanitized JSON replay file")
    pin.add_argument("--json", action="store_true")
    pin.set_defaults(func=cmd_inspect)

    pp = sub.add_parser("plan-check", help="Validate plan.json against swarm_pane rules")
    pp.add_argument("plan_path", help="Path to plan.json")
    pp.add_argument("--json", action="store_true")
    pp.set_defaults(func=cmd_plan_check)

    sub.add_parser("fleet", add_help=False, help="Run a fleet command, including widget --compact")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "fleet":
        import subprocess
        return subprocess.call([sys.executable, str(FLEET_SCRIPT), *argv[1:]])
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
