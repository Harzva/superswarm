#!/usr/bin/env python3
"""
SuperSwarm SSS v2 Multi-Session Fleet Controller (`sss` / `Nx` / `fleet`).

Zero-dependency Python 3.9+ engine for managing parallel Antigravity /superswarm
child conversations across their full lifecycle:
  - 7-state sidebar badge & annotation state machine (⚡ 🔄 🔁 R<n> ⚠️ 🧪 ✅ 📦 + 🏁 meta)
  - 4-dimensional structured tags (`fleet:<id>`, `role:meta|slice`, `domain:<d>`, `state:<st>`)
    and native `conversationGroupId` grouping (`fleet-<id>`)
  - Launch baseline `off_limits_sha256` snapshots & global fleet registry (`fleets.json`)
  - 3-signal completion truth (`members.json` + `board.jsonl` + `HANDOFF.json` v1/v2 + `DELIVERY.md`)
  - Layer-3 automated reject-on-fail validation gate (`validate`)
  - Honest dual-channel rework / reassign / handoff-spawn:
      * Channel A (`cli-resume`): `agy --resume` ONLY for verified CLI-store sessions
        (`~/.gemini/antigravity-cli/conversations/<cid>.db`)
      * Channel B (`handoff-spawn`): native `CreateConversation` hot-handoff with
        `CONTRACT.md` + `HANDOFF.R<n>.json` + `DELIVERY.md` + auto-archiving superseded round (`📦`)
      * Circuit breaker at `max_rework_rounds` (default 3) -> `⚠️` + `pinned: true` + `starred: true`
  - Two-stage archival (`✅` cooling -> `📦` archived; reversible via `unarchive`; never deletes)
  - Layer-4 campaign reporting (`FLEET_REPORT.md` + `fleet_report.json`)
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import time
import urllib.parse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# The installed CLI receives the same module as the plugin. In a source checkout
# read it from the server directory so the two views cannot drift.
_feedback_dir = Path(__file__).resolve().parent
if not (_feedback_dir / "fleet_feedback.py").is_file():
    _feedback_dir = _feedback_dir.parent / "plugin" / "server"
sys.path.insert(0, str(_feedback_dir))
try:
    import fleet_feedback as feedback
finally:
    sys.path.pop(0)

# Constants & Schema Identifiers
# ---------------------------------------------------------------------------

SCHEMA_HANDOFF_V2 = "superswarm.handoff.v2"
SCHEMA_MANIFEST_V2 = "superswarm.fleet_manifest.v2"
SCHEMA_FLEETS_V2 = "superswarm.fleets.v2"
SCHEMA_REPORT_V2 = "superswarm.fleet_report.v2"
SCHEMA_STATUS_V2 = "superswarm.status.v2"

DEFAULT_MAX_REWORK_ROUNDS = 3
DEFAULT_BRAIN_ROOT = str(Path.home() / ".gemini" / "antigravity" / "brain")
DEFAULT_AGY_CLI_DIR = str(Path.home() / ".gemini" / "antigravity-cli")
DEFAULT_FLEETS_REGISTRY = str(Path.home() / ".gemini" / "antigravity" / "superswarm" / "fleets.json")

STATE_ORDER = ("boot", "running", "rework", "blocked", "review", "done", "archived")
SUPERSWARM_ICON = "🐝"

STATE_SPECS: Dict[str, Dict[str, Any]] = {
    "boot": {"icon": "⚡", "pinned": True, "starred": False, "archived": False, "label": "自举中"},
    "running": {"icon": "🔄", "pinned": True, "starred": False, "archived": False, "label": "并行中"},
    "rework": {"icon": "🔁", "pinned": True, "starred": False, "archived": False, "label": "返工中"},
    "blocked": {"icon": "⚠️", "pinned": True, "starred": True, "archived": False, "label": "阻塞待决"},
    "review": {"icon": "🧪", "pinned": True, "starred": False, "archived": False, "label": "待验收"},
    "done": {"icon": "✅", "pinned": False, "starred": False, "archived": False, "label": "已交付"},
    "archived": {"icon": "📦", "pinned": False, "starred": False, "archived": True, "label": "已归档"},
}

# Repeatedly strips any leading state badges (including 🔁 R<n>, standalone R<n>, 🐝, and 🏁)
_BADGE_PREFIX_RE = re.compile(
    r"^(?:\s*(?:🔁\s*R\d+|⚡|🔄|🔁|⚠️|⚠|🧪|✅|📦|🐝|🏁|R\d+(?=\s|$))\ufe0f?\s*)+"
)
_UI_KB_EXIT_RE = re.compile(
    r"ui-kb\s+audit[^\n.;]*?\bexit(?:\s*code)?[\s:=]+(\d+)",
    re.IGNORECASE,
)
_STRUCTURED_TAG_PREFIXES = ("fleet:", "role:", "domain:", "state:")


# ---------------------------------------------------------------------------
# Environment & Path Helpers (read dynamically so tests can monkeypatch env)
# ---------------------------------------------------------------------------

def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_ls_addr() -> str:
    return os.environ.get("ANTIGRAVITY_LS_ADDRESS", "")


def get_csrf_token() -> str:
    return os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "")


def get_parent_conv_id() -> str:
    return os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")


def get_project_id() -> str:
    return os.environ.get("ANTIGRAVITY_PROJECT_ID", "")


def get_brain_root() -> Path:
    return Path(os.environ.get("ANTIGRAVITY_BRAIN_ROOT", DEFAULT_BRAIN_ROOT))


def get_agy_cli_dir() -> Path:
    return Path(os.environ.get("SUPERSWARM_AGY_CLI_DIR", DEFAULT_AGY_CLI_DIR))


def get_registry_path(override: Optional[str] = None) -> Path:
    if override:
        return Path(override)
    return Path(os.environ.get("SUPERSWARM_FLEETS_REGISTRY", DEFAULT_FLEETS_REGISTRY))


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, str(path))
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# ConversationService RPC Client
# ---------------------------------------------------------------------------

def rpc(method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    ls_addr = get_ls_addr()
    csrf = get_csrf_token()
    if not ls_addr or not csrf:
        raise RuntimeError("ANTIGRAVITY_LS_ADDRESS / ANTIGRAVITY_CSRF_TOKEN not set in environment")
    url = f"http://{ls_addr}/product.v1.ConversationService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"RPC {method} failed HTTP {e.code}: {body}")


# ---------------------------------------------------------------------------
# 7-State Title, Badge, Group & 4D Tag State Machine
# ---------------------------------------------------------------------------

def strip_state_badges(title: str) -> str:
    """Idempotently strip any leading 7-state badges (including 🔁 R<n>, 🐝, and 🏁)."""
    cleaned = (title or "").strip()
    while True:
        nxt = _BADGE_PREFIX_RE.sub("", cleaned).strip()
        if nxt == cleaned:
            break
        cleaned = nxt
    return cleaned


def format_badge(state: str, round_num: int = 1) -> str:
    if state not in STATE_SPECS:
        raise ValueError(f"Unknown SSS state: {state!r} (expected one of {STATE_ORDER})")
    if state == "rework":
        r = max(1, int(round_num))
        return f"🔁 R{r}"
    return str(STATE_SPECS[state]["icon"])


def format_state_title(
    title: str,
    state: str,
    round_num: int = 1,
    is_meta: bool = False,
) -> str:
    """Apply canonical 7-state prefix (+ 🐝 emblem on meta & done, + 🏁 on meta, + persistent R<n> for round >= 2)."""
    base = strip_state_badges(title)
    r = max(1, int(round_num))
    badge = format_badge(state, round_num=r)
    if is_meta:
        prefix = f"{badge} {SUPERSWARM_ICON} 🏁"
        if r >= 2 and state != "rework":
            prefix = f"{prefix} R{r}"
    elif state == "done":
        prefix = f"{badge} {SUPERSWARM_ICON}" + (f" R{r}" if r >= 2 else "")
    elif state == "rework":
        prefix = badge  # already "🔁 R<r>"
    else:
        prefix = f"{badge} R{r}" if r >= 2 else badge
    return f"{prefix} {base}".strip()


def build_group_id(fleet_id: str) -> str:
    fid = (fleet_id or "superswarm-sss").strip()
    return fid if fid.startswith("fleet-") else f"fleet-{fid}"


def build_fleet_tags(
    fleet_id: str,
    role: str,
    domain: str,
    state: str,
    extra_tags: Optional[List[str]] = None,
) -> List[str]:
    """Build 4-dimensional structured tags while preserving custom non-conflicting tags."""
    if state not in STATE_SPECS:
        raise ValueError(f"Unknown SSS state: {state!r}")
    if role not in ("meta", "slice"):
        raise ValueError(f"Unknown SSS role: {role!r} (expected 'meta' or 'slice')")
    preserved: List[str] = []
    for t in extra_tags or []:
        ts = str(t).strip()
        if not ts:
            continue
        if ts.startswith(_STRUCTURED_TAG_PREFIXES):
            continue
        if ts not in preserved:
            preserved.append(ts)
    structured = [
        f"fleet:{fleet_id}",
        f"role:{role}",
        f"domain:{domain}",
        f"state:{state}",
    ]
    for st in structured:
        if st not in preserved:
            preserved.append(st)
    return preserved


def build_annotations(
    title: str,
    state: str,
    fleet_id: str,
    role: str,
    domain: str,
    round_num: int = 1,
    extra_tags: Optional[List[str]] = None,
    is_meta: bool = False,
    include_group: bool = True,
) -> Dict[str, Any]:
    spec = STATE_SPECS[state]
    ann: Dict[str, Any] = {
        "title": format_state_title(title, state, round_num=round_num, is_meta=is_meta),
        "pinned": bool(spec["pinned"]),
        "starred": bool(spec["starred"]),
        "archived": bool(spec["archived"]),
        "tags": build_fleet_tags(fleet_id, role, domain, state, extra_tags),
    }
    if include_group and fleet_id:
        ann["conversationGroupId"] = build_group_id(fleet_id)
    return ann


def sync_conversation_annotations(
    conversation_id: str,
    title: str,
    state: str,
    fleet_id: str,
    role: str,
    domain: str,
    round_num: int = 1,
    extra_tags: Optional[List[str]] = None,
    is_meta: bool = False,
    dry_run: bool = False,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    annotations = build_annotations(
        title=title,
        state=state,
        fleet_id=fleet_id,
        role=role,
        domain=domain,
        round_num=round_num,
        extra_tags=extra_tags,
        is_meta=is_meta,
    )
    payload = {"conversationId": conversation_id, "annotations": annotations}
    if not dry_run:
        rpc_fn("UpdateConversation", payload)
    return {"conversation_id": conversation_id, "annotations": annotations, "applied": not dry_run}


# ---------------------------------------------------------------------------
# Off-Limits SHA-256 Baseline & Boundary Verification
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    if path.is_dir():
        return "DIR"
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def resolve_workspace_path(raw: str, workspace_root: Optional[str] = None) -> Path:
    p = Path(raw)
    if p.is_absolute() or not workspace_root:
        return p.resolve(strict=False)
    return (Path(workspace_root) / p).resolve(strict=False)


def snapshot_off_limits(
    paths: List[str],
    workspace_root: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    snap: Dict[str, Optional[str]] = {}
    for raw in paths:
        if not raw or not str(raw).strip():
            continue
        rp = resolve_workspace_path(str(raw).strip(), workspace_root=workspace_root)
        snap[str(rp)] = sha256_file(rp)
    return snap


def check_off_limits_integrity(
    baseline: Dict[str, Optional[str]],
    files_touched: Optional[List[str]] = None,
    workspace_root: Optional[str] = None,
) -> Dict[str, Any]:
    tampered: List[Dict[str, Any]] = []
    normalized_keys = {}
    for raw_path, expected_hash in (baseline or {}).items():
        rp = resolve_workspace_path(raw_path, workspace_root=workspace_root)
        normalized_keys[str(rp)] = expected_hash
        actual_hash = sha256_file(rp)
        if actual_hash != expected_hash:
            tampered.append({
                "path": str(rp),
                "expected_sha256": expected_hash,
                "actual_sha256": actual_hash,
            })

    touched_off_limits: List[str] = []
    for raw_f in files_touched or []:
        rp_str = str(resolve_workspace_path(str(raw_f), workspace_root=workspace_root))
        if rp_str in normalized_keys and rp_str not in touched_off_limits:
            touched_off_limits.append(rp_str)

    return {
        "clean": len(tampered) == 0 and len(touched_off_limits) == 0,
        "checked_count": len(normalized_keys),
        "tampered_files": tampered,
        "touched_off_limits": touched_off_limits,
    }


# ---------------------------------------------------------------------------
# Dual-Channel Detection (CLI Store vs Desktop Store)
# ---------------------------------------------------------------------------

def is_cli_conversation(conv_id: str, cli_dir: Optional[Path] = None) -> bool:
    """True iff `conv_id` exists in `agy` CLI's isolated store (~/.gemini/antigravity-cli/conversations)."""
    root = cli_dir if cli_dir is not None else get_agy_cli_dir()
    return (root / "conversations" / f"{conv_id}.db").exists()


def is_desktop_conversation(conv_id: str, brain_root: Optional[Path] = None) -> bool:
    broot = brain_root if brain_root is not None else get_brain_root()
    return (broot.parent / "conversations" / f"{conv_id}.db").exists() or (broot / conv_id).exists()


def is_agy_server_active() -> bool:
    agy_bin = shutil.which("agy")
    if not agy_bin:
        return False
    try:
        proc = subprocess.run(
            [agy_bin, "server", "status"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        out = (proc.stdout + "\n" + proc.stderr).lower()
        return proc.returncode == 0 and "active" in out and "inactive" not in out
    except Exception:
        return False


def resolve_channel(
    conv_id: str,
    requested: str = "auto",
    cli_dir: Optional[Path] = None,
) -> Tuple[str, str]:
    """
    Honest dual-channel resolver based on verified store isolation:
      - Desktop Antigravity conversations live in ~/.gemini/antigravity/conversations/
      - `agy` CLI conversations live in ~/.gemini/antigravity-cli/conversations/
    Never silently runs `agy --resume` against a desktop-only conversation ID.
    """
    in_cli = is_cli_conversation(conv_id, cli_dir=cli_dir)
    if requested == "auto":
        if in_cli:
            return "cli-resume", "found_in_antigravity_cli_store"
        return "handoff-spawn", "desktop_store_isolated_from_agy_cli"
    if requested == "cli-resume":
        if not in_cli:
            root = cli_dir if cli_dir is not None else get_agy_cli_dir()
            raise RuntimeError(
                f"Conversation {conv_id} is not in agy CLI store ({root / 'conversations'}). "
                "Desktop Antigravity (~/.gemini/antigravity/conversations) and agy CLI "
                "(~/.gemini/antigravity-cli/conversations) are physically isolated; "
                "use --channel handoff-spawn (or --channel auto) for desktop sessions."
            )
        return "cli-resume", "explicit_cli_resume"
    if requested == "handoff-spawn":
        return "handoff-spawn", "explicit_handoff_spawn"
    if requested == "in-place-only":
        return "in-place-only", "explicit_in_place_only"
    raise ValueError(f"Unsupported channel: {requested!r}")


# ---------------------------------------------------------------------------
# Bootstrap Prompt Builders (Golden 3-Lock Protocol — SSS v2)
# ---------------------------------------------------------------------------

def build_swarm_bootstrap_prompt(
    slice_id: str,
    title: str,
    worker_plan: str,
    task_body: str,
    handoff_path: str,
    contract_path: str = "",
    extra_reads: Optional[List[str]] = None,
    fleet_id: str = "superswarm-sss",
    round_num: int = 1,
    delivery_md_path: Optional[str] = None,
) -> str:
    """
    Golden 3-Lock Swarm Bootstrap Protocol for child conversations launched via CreateConversation:
      1) Explicit `/swarmpro /swarm` command header (user-invocation gate)
      2) Mandatory Turn-1 `read_file` of superswarm/SKILL.md + swarm_pane/SKILL.md + CONTRACT.md
      3) Mandatory Turn 1-2 `swarm{action:"title"}` + `swarm{action:"add"}` + `plan.json`
         + Layer-1 `HANDOFF.json` (v2) + Layer-2 `DELIVERY.md` receipt
    """
    reads = [
        str(Path.home() / ".gemini" / "config" / "skills" / "superswarm" / "SKILL.md"),
        str(Path.home() / ".gemini" / "antigravity" / "builtin" / "skills" / "swarm_pane" / "SKILL.md"),
    ]
    if contract_path:
        reads.append(contract_path)
    if extra_reads:
        for r in extra_reads:
            if r and r not in reads:
                reads.append(r)
    reads_md = "\n".join(f"   - `{r}`" for r in reads)
    delivery_path = delivery_md_path or str(Path(handoff_path).parent / "DELIVERY.md")
    clean_title = strip_state_badges(title)
    return (
        f"/swarmpro /swarm {clean_title}\n\n"
        "【SuperSwarm SSS v2 跨会话三锁自举协议 — 必须严格执行】\n"
        f"你是由总控会话拉起的独立 `/superswarm` 子会话协调者（Fleet: `{fleet_id}`, Slice: `{slice_id}`, Round: `R{round_num}`）。\n"
        "为确保 100% 进入原生 Antigravity Swarm 并行模式并满足 SSS v2 四层标准交付：\n"
        "1. **Turn 1 第一步**：立刻用 `read_file` 并行读取以下文件（绝不可跳过）：\n"
        f"{reads_md}\n"
        "2. **Turn 1–2 立刻拉起原生 Swarm 编组**：\n"
        f"   - 调用 `swarm{{action:\"title\", title:\"{clean_title}\"}}`\n"
        "   - 调用 `swarm{action:\"add\", ...}` 一次性并发拉起下方专用 workers + `monitor`（严禁单兵包干）\n"
        "   - 立即写入 `<appDataDir>/brain/<你的会话ID>/.system_generated/swarm/plan.json` 点亮原生 Swarm Overview\n"
        "   - 默认不调用 `superswarm_live_card` / `open_superswarm_observatory`\n"
        "   - UI 改动须将全窗截图存到 worker 自己的 brain 目录并用 `Screenshot: <abs_path> | <caption>` 上报\n"
        "3. **严守契约与文件所有权**：仅写 `Owns` 路径，绝不越界修改共享集成文件或其他切片目录（主控将校验 launch 基线 SHA-256）。\n"
        "4. **SSS v2 完工硬门禁与双层回执**：\n"
        f"   - 写入 Layer-1 机器回执 `{handoff_path}`：`schema: \"{SCHEMA_HANDOFF_V2}\"`, `fleet_id: \"{fleet_id}\"`, `slice: \"{slice_id}\"`, "
        f"`round: {round_num}`, `status: \"done\"`, `tests_passed: true`, `ui_kb_exit_code: 0`（无 UI 填 `null`）, "
        "`off_limits_clean: true`, `files_created: [...]`, `delivery_md`, `screenshots: [...]`, `rework_history: [...]`\n"
        f"   - 写入 Layer-2 人类单页交付卡 `{delivery_path}`（交付清单、核心改动、启动与验证命令、已知风险）\n"
        "   - 所有门禁全绿后，在 Swarm board 发布无 `@` 的最终 `[done]` 结项行。\n\n"
        f"## 建议原生 Swarm 编组（Slice: `{slice_id}`）\n{worker_plan}\n\n"
        f"## 本会话完整交付任务\n{task_body}\n"
    )


# ---------------------------------------------------------------------------
# Local Swarm Inspection & 3-Signal / 7-State Derivation
# ---------------------------------------------------------------------------

def inspect_swarm_state(conv_id: str, brain_root: Optional[Path] = None) -> Dict[str, Any]:
    broot = brain_root if brain_root is not None else get_brain_root()
    broot = feedback.session_root(broot, conv_id)
    swarm_dir = broot / conv_id / ".system_generated" / "swarm"
    plan_file = swarm_dir / "plan.json"
    board_file = swarm_dir / "board.jsonl"
    members_file = swarm_dir / "members.json"
    swarm_meta = swarm_dir / "swarm.json"
    out: Dict[str, Any] = {
        "swarm_active": swarm_meta.exists() or plan_file.exists() or board_file.exists(),
        "has_plan_json": plan_file.exists(),
        "has_board_jsonl": board_file.exists(),
        "worker_count": 0,
        "running_workers": 0,
        "stuck_workers": 0,
        "workers": [],
        "worker_details": [],
        "retired_worker_details": [],
        "planned_tasks": 0,
        "goal_title": "",
        "board_messages": 0,
        "last_seq": 0,
        "board_done": False,
        "last_board_line": "",
    }
    if members_file.exists():
        try:
            mdata = json.loads(members_file.read_text(encoding="utf-8"))
            raw = mdata.get("members", mdata) if isinstance(mdata, dict) else mdata
            if isinstance(raw, dict):
                items = list(raw.items())
            elif isinstance(raw, list):
                items = [(m.get("name", "?"), m) for m in raw if isinstance(m, dict)]
            else:
                items = []
            workers: List[str] = []
            details: List[Dict[str, Any]] = []
            running = 0
            stuck = 0
            for name, m in items:
                if not isinstance(m, dict):
                    continue
                if m.get("role") == "coordinator" or name == "coordinator":
                    continue
                if m.get("killed") or m.get("retired"):
                    out["retired_worker_details"].append({
                        "name": str(name), "state": "retired", "killed": True,
                        "conversation_id": str(m.get("conversation_id") or ""),
                    })
                    continue
                phase = str(m.get("phase") or "").upper()
                st = str(m.get("state") or "").lower()
                wake_mode = str(m.get("wake_mode") or "").lower()
                workers.append(str(name))

                if phase in ("ERROR", "FAILED", "STUCK") or st in ("stuck", "error", "failed", "blocked"):
                    stuck += 1
                    derived_worker_state = "stuck"
                elif wake_mode:
                    if wake_mode == "working" and phase not in ("STOPPED", "IDLE"):
                        running += 1
                        derived_worker_state = "working"
                    else:
                        derived_worker_state = "waiting"
                elif st in ("working", "running", "active") or (not st and phase == "RUNNING"):
                    running += 1
                    derived_worker_state = "working"
                else:
                    derived_worker_state = st or "waiting"

                details.append({
                    "name": str(name),
                    "phase": phase,
                    "wake_mode": wake_mode,
                    "state": derived_worker_state,
                })
            out["worker_count"] = len(workers)
            out["running_workers"] = running
            out["stuck_workers"] = stuck
            out["workers"] = workers
            out["worker_details"] = details
        except Exception:
            pass
    if plan_file.exists():
        try:
            plan = json.loads(plan_file.read_text(encoding="utf-8"))
            tasks = plan.get("tasks", {})
            out["planned_tasks"] = len(tasks) if isinstance(tasks, (dict, list)) else 0
            goal = plan.get("goal", {})
            if isinstance(goal, dict):
                out["goal_title"] = str(goal.get("title", ""))
        except Exception:
            pass
    if board_file.exists():
        try:
            lines = [ln for ln in board_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
            out["board_messages"] = len(lines)
            latest = {}
            last = None
            for line in lines:
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(msg, dict):
                    last = msg
                    latest[str(msg.get("agent") or msg.get("sender") or "")] = msg
            for worker in out["worker_details"]:
                receipt = latest.get(worker["name"], {})
                worker["posted_done"] = "[done]" in str(receipt.get("text") or "").lower()
                worker["last_seq"] = receipt.get("seq", 0)
            if last is not None:
                raw_txt = str(last.get("text") or "")
                sender = str(last.get("agent") or last.get("sender") or "?")
                seq_val = last.get("seq", len(lines))
                try:
                    out["last_seq"] = int(seq_val)
                except (TypeError, ValueError):
                    out["last_seq"] = len(lines)
                txt = raw_txt.replace("\n", " ")[:140]
                out["last_board_line"] = f"#{seq_val} @{sender}: {txt}"
                if sender == "coordinator" and "[done]" in raw_txt.lower() and "@" not in raw_txt:
                    out["board_done"] = True
        except Exception:
            pass
    return out


def read_handoff_file(handoff_path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not handoff_path.exists():
        return None, "missing"
    try:
        data = json.loads(handoff_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None, "not_json_object"
        return data, None
    except Exception as exc:
        return None, f"invalid_json: {exc}"


def evaluate_ui_kb_gate(handoff: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluate Layer-3 ui-kb exit-code gate across v2 and legacy v1 receipts:
      - Explicit `ui_kb_exit_code == 0` -> PASS
      - Explicit `ui_kb_exit_code is None` -> PASS (non-UI slice)
      - Explicit non-zero `ui_kb_exit_code` -> FAIL
      - v2 UI slice (`ui_preview_html` present) omitting `ui_kb_exit_code` -> FAIL
      - v1 legacy fallback: inspect `test_summary` for `ui-kb audit ... exit 0` (no non-zero exits)
    """
    schema = str(handoff.get("schema") or "v1")
    has_preview = bool(handoff.get("ui_preview_html"))

    if "ui_kb_exit_code" in handoff:
        code = handoff.get("ui_kb_exit_code")
        if code is None:
            return {"ok": True, "exit_code": None, "status": "not_applicable", "source": "explicit_null"}
        try:
            code_int = int(code)
        except (TypeError, ValueError):
            return {"ok": False, "exit_code": None, "status": "invalid_exit_code", "source": "explicit"}
        return {
            "ok": code_int == 0,
            "exit_code": code_int,
            "status": "pass" if code_int == 0 else "fail",
            "source": "explicit",
        }

    if schema == SCHEMA_HANDOFF_V2 and has_preview:
        return {
            "ok": False,
            "exit_code": None,
            "status": "missing_ui_kb_exit_code",
            "source": "v2_strict",
        }

    summary = str(handoff.get("test_summary") or "")
    matches = [int(m.group(1)) for m in _UI_KB_EXIT_RE.finditer(summary)]
    if matches:
        nonzero = [c for c in matches if c != 0]
        if nonzero:
            return {"ok": False, "exit_code": nonzero[0], "status": "fail", "source": "v1_test_summary"}
        return {"ok": True, "exit_code": 0, "status": "pass", "source": "v1_test_summary"}

    if not has_preview:
        return {"ok": True, "exit_code": None, "status": "not_applicable", "source": "no_ui_preview"}

    return {"ok": False, "exit_code": None, "status": "missing_ui_kb_evidence", "source": "v1_fallback"}


def _list_slice_artifacts(slice_dir: Path) -> Dict[str, Any]:
    delivery_md = slice_dir / "DELIVERY.md"
    rework_files: List[str] = []
    handoff_backups: List[str] = []
    if slice_dir.exists():
        for p in sorted(slice_dir.iterdir()):
            if re.match(r"^(?:REWORK|REASSIGN|HANDOFF_SPAWN)_R\d+\.md$", p.name):
                rework_files.append(str(p))
            elif re.match(r"^HANDOFF\.R\d+\.json$", p.name):
                handoff_backups.append(str(p))
    return {
        "delivery_md_path": str(delivery_md),
        "delivery_md_exists": delivery_md.exists(),
        "rework_files": rework_files,
        "handoff_backups": handoff_backups,
    }


def _handoff_matches_round(
    handoff: Optional[Dict[str, Any]],
    handoff_path: Path,
    expected_round: int,
    rework_files: List[str],
) -> bool:
    if not handoff:
        return False
    if "round" in handoff:
        try:
            return int(handoff["round"]) >= int(expected_round)
        except (TypeError, ValueError):
            return False
    if expected_round <= 1:
        return True
    # Legacy v1 handoff without `round` field during R2+: require mtime newer than latest directive doc
    try:
        h_mtime = handoff_path.stat().st_mtime
        for rf in rework_files:
            rp = Path(rf)
            if rp.exists() and h_mtime < rp.stat().st_mtime:
                return False
        return True
    except OSError:
        return False


def derive_slice_state(
    session: Dict[str, Any],
    conv_info: Optional[Dict[str, Any]],
    sw: Dict[str, Any],
    handoff: Optional[Dict[str, Any]],
    handoff_ok: bool,
    round_num: int,
) -> str:
    """
    Deterministic 7-state derivation combining ConversationService annotations,
    manifest metadata, Swarm board/members signals, and HANDOFF.json.
    NEVER trusts `RUN_STATE_IDLE` alone (parked coordinators show IDLE while workers run!).
    """
    ann = (conv_info or {}).get("annotations", {}) if isinstance(conv_info, dict) else {}
    run_state = ((conv_info or {}).get("state", {}) or {}).get("runState", "UNKNOWN") if isinstance(conv_info, dict) else "UNKNOWN"
    ann_title = str(ann.get("title") or "")
    sess_state = str(session.get("state") or "")

    if ann.get("archived") is True or sess_state == "archived":
        return "archived"

    if (
        sess_state == "blocked"
        or bool(session.get("circuit_breaker_tripped"))
        or (handoff and handoff.get("status") == "blocked")
        or (ann.get("starred") is True and not handoff_ok)
        or (sw.get("stuck_workers", 0) > 0 and sw.get("running_workers", 0) == 0 and not handoff_ok)
    ):
        return "blocked"

    # Completion signals: coordinator final no-@ [done] + handoff_ok is definitive;
    # otherwise require 0 actively working workers AND idle/offline conversation state.
    workers_still_running = int(sw.get("running_workers", 0)) > 0
    completion_ready = handoff_ok and (
        bool(sw.get("board_done"))
        or (not workers_still_running and run_state in ("RUN_STATE_IDLE", "UNKNOWN", "OFFLINE"))
    )
    if completion_ready:
        if (
            bool(session.get("accepted"))
            or sess_state == "done"
            or ann_title.lstrip().startswith("✅")
        ):
            return "done"
        return "review"

    if round_num > 1 or sess_state == "rework":
        return "rework"

    if sw.get("swarm_active") and (
        sw.get("has_plan_json") or sw.get("worker_count", 0) > 0 or sw.get("board_messages", 0) > 0
    ):
        return "running"

    return "boot"


def derive_meta_state(slice_states: List[str]) -> str:
    if not slice_states:
        return "boot"
    if all(s == "archived" for s in slice_states):
        return "archived"
    if all(s in ("done", "archived") for s in slice_states):
        return "done"
    if any(s == "blocked" for s in slice_states):
        return "blocked"
    if any(s == "review" for s in slice_states) and not any(s in ("boot", "running", "rework") for s in slice_states):
        return "review"
    if any(s == "rework" for s in slice_states):
        return "rework"
    if any(s == "running" for s in slice_states):
        return "running"
    return "boot"


# ---------------------------------------------------------------------------
# Global Fleet Registry (~/.gemini/antigravity/superswarm/fleets.json)
# ---------------------------------------------------------------------------

def load_fleets_registry(registry_path: Optional[Path] = None) -> Dict[str, Any]:
    rpath = registry_path if registry_path is not None else get_registry_path()
    if rpath.exists():
        try:
            data = _load_json(rpath)
            if isinstance(data, dict) and isinstance(data.get("fleets"), list):
                return data
        except Exception:
            pass
    return {
        "schema": SCHEMA_FLEETS_V2,
        "updated_at": _utc_now(),
        "fleets": [],
    }


def register_fleet_manifest(
    manifest_path: Path,
    manifest: Optional[Dict[str, Any]] = None,
    registry_path: Optional[Path] = None,
    title_override: Optional[str] = None,
    contract_override: Optional[str] = None,
    workspace_root_override: Optional[str] = None,
    status_override: Optional[str] = None,
    report_md: Optional[str] = None,
    report_json: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    mpath = manifest_path.resolve()
    mdata = manifest if manifest is not None else _load_json(mpath)
    rpath = registry_path if registry_path is not None else get_registry_path()
    reg = load_fleets_registry(rpath)

    fleet_id = str(mdata.get("fleet_id") or mpath.stem)
    fleet_tag = str(mdata.get("fleet_tag") or fleet_id)
    group_id = str(mdata.get("group_id") or build_group_id(fleet_id))
    sessions = mdata.get("sessions", []) if isinstance(mdata.get("sessions"), list) else []

    existing: Optional[Dict[str, Any]] = None
    for item in reg["fleets"]:
        if isinstance(item, dict) and item.get("fleet_id") == fleet_id:
            existing = item
            break

    # Infer workspace_root & contract_path gracefully if not explicitly present
    contract_path = contract_override or mdata.get("contract_path") or (existing or {}).get("contract_path") or ""
    workspace_root = workspace_root_override or mdata.get("workspace_root") or (existing or {}).get("workspace_root") or ""
    if not workspace_root and contract_path:
        cp = Path(contract_path)
        workspace_root = str(cp.parent.parent if cp.parent.name in ("top8", "docs", "specs") else cp.parent)
    if not workspace_root and sessions:
        hp = sessions[0].get("handoff_path")
        if hp:
            workspace_root = str(Path(hp).parent.parent)

    # Infer fleet status from manifest/handoffs if not explicitly provided
    computed_status = status_override or mdata.get("status")
    if not computed_status:
        slice_states: List[str] = []
        for s in sessions:
            hp = Path(s["handoff_path"])
            hd, _ = read_handoff_file(hp)
            st = str(s.get("state") or "")
            if not st:
                if hd and hd.get("status") == "done" and bool(hd.get("tests_passed")):
                    st = "done"
                else:
                    st = "running"
            slice_states.append(st)
        computed_status = derive_meta_state(slice_states)

    now = _utc_now()
    entry: Dict[str, Any] = {
        "fleet_id": fleet_id,
        "fleet_tag": fleet_tag,
        "group_id": group_id,
        "initiator": mdata.get("initiator") or (existing or {}).get("initiator") or "unknown",
        "title": title_override or mdata.get("title") or (existing or {}).get("title") or fleet_tag,
        "manifest_path": str(mpath),
        "parent_conversation_id": str(mdata.get("parent_conversation_id") or ""),
        "project_id": str(mdata.get("project_id") or ""),
        "contract_path": str(contract_path),
        "workspace_root": str(workspace_root),
        "report_path": str(report_md or mdata.get("report_md") or (existing or {}).get("report_path") or ""),
        "report_md": str(report_md or mdata.get("report_md") or (existing or {}).get("report_md") or ""),
        "report_json": str(report_json or mdata.get("report_json") or (existing or {}).get("report_json") or ""),
        "status": computed_status,
        "max_rework_rounds": int(mdata.get("max_rework_rounds", DEFAULT_MAX_REWORK_ROUNDS)),
        "slice_count": len(sessions),
        "slices": [str(s.get("slice", "")) for s in sessions],
        "session_ids": [str(s.get("conversation_id", "")) for s in sessions],
        "launched_at": str(mdata.get("launched_at") or (existing or {}).get("launched_at") or now),
        "registered_at": str((existing or {}).get("registered_at") or now),
        "updated_at": now,
    }

    if existing is not None:
        idx = reg["fleets"].index(existing)
        reg["fleets"][idx] = entry
    else:
        reg["fleets"].append(entry)

    reg["schema"] = SCHEMA_FLEETS_V2
    reg["updated_at"] = now
    if not dry_run:
        _atomic_write_json(rpath, reg)
    return {"registry_path": str(rpath), "fleet": entry, "total_fleets": len(reg["fleets"])}


# ---------------------------------------------------------------------------
# Manifest Normalization Helpers
# ---------------------------------------------------------------------------

def _find_slice(manifest: Dict[str, Any], slice_id: str) -> Dict[str, Any]:
    for s in manifest.get("sessions", []):
        if s.get("slice") == slice_id:
            return s
    available = [s.get("slice") for s in manifest.get("sessions", [])]
    raise KeyError(f"Slice {slice_id!r} not found in manifest (available: {available})")


def _session_base_title(session: Dict[str, Any]) -> str:
    return strip_state_badges(str(session.get("base_title") or session.get("title") or session.get("slice") or ""))


def _session_domain(session: Dict[str, Any]) -> str:
    return str(session.get("domain") or session.get("slice") or "default")


def _session_round(session: Dict[str, Any], handoff: Optional[Dict[str, Any]] = None) -> int:
    r = int(session.get("round", 1) or 1)
    if handoff and "round" in handoff:
        try:
            r = max(r, int(handoff["round"]))
        except (TypeError, ValueError):
            pass
    return max(1, r)


# ---------------------------------------------------------------------------
# Core Engine Operations (callable both via CLI and Python unit tests)
# ---------------------------------------------------------------------------

def launch_fleet(
    spec_path: Path,
    manifest_path: Path,
    registry_path: Optional[Path] = None,
    sync_meta: bool = False,
    dry_run: bool = False,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
    initiator: Optional[str] = None,
) -> Dict[str, Any]:
    specs = _load_json(spec_path)
    host = feedback.launch_host(initiator or specs.get("initiator"))
    fleet_id = str(specs.get("fleet_id") or "superswarm-sss")
    fleet_tag = str(specs.get("fleet_tag") or fleet_id)
    group_id = build_group_id(fleet_id)
    contract_path = str(specs.get("contract_path") or "")
    workspace_root = str(specs.get("workspace_root") or "")
    extra_reads = list(specs.get("extra_reads") or [])
    max_rework_rounds = int(specs.get("max_rework_rounds", DEFAULT_MAX_REWORK_ROUNDS))
    parent_cid = str(specs.get("parent_conversation_id") or get_parent_conv_id())
    project_id = str(specs.get("project_id") or get_project_id())

    top_off_limits = list(specs.get("off_limits") or [])
    manifest_off_limits_sha = snapshot_off_limits(top_off_limits, workspace_root=workspace_root or None)

    results: List[Dict[str, Any]] = []
    for idx, item in enumerate(specs["sessions"], start=1):
        slice_id = str(item["slice"])
        domain = str(item.get("domain") or slice_id)
        base_title = strip_state_badges(str(item["title"]))
        boot_title = format_state_title(base_title, "boot", round_num=1)
        handoff_path = str(item["handoff_path"])
        delivery_path = str(item.get("delivery_path") or (Path(handoff_path).parent / "DELIVERY.md"))

        prompt_text = build_swarm_bootstrap_prompt(
            slice_id=slice_id,
            title=base_title,
            worker_plan=str(item["worker_plan"]),
            task_body=str(item["task_body"]),
            handoff_path=handoff_path,
            contract_path=str(item.get("contract_path") or contract_path),
            extra_reads=list(item.get("extra_reads") or extra_reads),
            fleet_id=fleet_id,
            round_num=1,
            delivery_md_path=delivery_path,
        )

        labels = feedback.public_tasks(item.get("worker_tasks"))
        share_plan = host == "codex" and item.get("public_plan_tasks", True) is True
        if share_plan:
            prompt_text += (
                "\nCodex 会在对话卡片显示原生 plan.json 的 tasks。每位成员用真实名字作键，"
                "任务值只写可公开的简短动作，建议 6 到 14 字。不要写指令原文、路径、链接、人员隐私或凭据。"
                "每个成员交付时，以 [done] 开头在原生看板回报。\n"
            )
            if labels:
                prompt_text += "已约定的分工名称与短标题：" + json.dumps(labels, ensure_ascii=False) + "\n"

        custom_tags = list(item.get("tags") or []) + [
            fleet_tag,
            "swarmpro",
            "sss",
            f"slice:{slice_id}",
        ]
        if parent_cid:
            custom_tags.append(f"parent:{parent_cid[:8]}")
        tags = build_fleet_tags(fleet_id, "slice", domain, "boot", extra_tags=custom_tags)

        payload: Dict[str, Any] = {
            "title": boot_title,
            "model": item.get("model", "pro"),
            "tags": tags,
            "prompt": [{"text": prompt_text}],
        }
        if project_id:
            payload["projectId"] = project_id

        if dry_run:
            cid = f"dry-run-{slice_id}-{idx}"
        else:
            resp = rpc_fn("CreateConversation", payload)
            conv = resp.get("conversation", resp)
            cid = str(conv["id"])
            try:
                sync_conversation_annotations(
                    conversation_id=cid,
                    title=base_title,
                    state="boot",
                    fleet_id=fleet_id,
                    role="slice",
                    domain=domain,
                    round_num=1,
                    extra_tags=tags,
                    dry_run=False,
                    rpc_fn=rpc_fn,
                )
            except Exception as e:
                print(f"WARN pin/group {cid}: {e}", file=sys.stderr)

        slice_off_limits = list(item.get("off_limits") or [])
        slice_off_limits_sha = snapshot_off_limits(slice_off_limits, workspace_root=workspace_root or None)

        entry = {
            "slice": slice_id,
            "domain": domain,
            "conversation_id": cid,
            "base_title": base_title,
            "title": base_title,
            "sidebar_title": boot_title,
            "state": "boot",
            "round": 1,
            "accepted": False,
            "tags": tags,
            "model": payload["model"],
            "handoff_path": handoff_path,
            "delivery_path": delivery_path,
            "off_limits_sha256": slice_off_limits_sha,
            "created_at": _utc_now(),
            "history": [],
        }
        if share_plan:
            entry["public_plan_tasks"] = True
        if labels:
            entry["worker_tasks"] = labels
        results.append(entry)

    meta_sync_result = None
    if sync_meta and parent_cid:
        meta_title = str(specs.get("meta_title") or specs.get("title") or f"[{fleet_tag}] 跨会话舰队总控")
        meta_sync_result = sync_conversation_annotations(
            conversation_id=parent_cid,
            title=meta_title,
            state="running",
            fleet_id=fleet_id,
            role="meta",
            domain="meta",
            round_num=1,
            extra_tags=[fleet_tag, "swarmpro", "sss"],
            is_meta=True,
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )

    manifest: Dict[str, Any] = {
        "schema": SCHEMA_MANIFEST_V2,
        "fleet_id": fleet_id,
        "fleet_tag": fleet_tag,
        "group_id": group_id,
        "title": str(specs.get("title") or fleet_tag),
        "initiator": host,
        "parent_conversation_id": parent_cid,
        "project_id": project_id,
        "contract_path": contract_path,
        "workspace_root": workspace_root,
        "max_rework_rounds": max_rework_rounds,
        "off_limits_sha256": manifest_off_limits_sha,
        "launched_at": _utc_now(),
        "sessions": results,
    }

    reg_receipt = None
    if not dry_run:
        _atomic_write_json(manifest_path, manifest)
        reg_receipt = register_fleet_manifest(manifest_path, manifest=manifest, registry_path=registry_path)

    return {
        "dry_run": dry_run,
        "manifest_path": str(manifest_path),
        "initiator": host,
        "panel_url": feedback.panel_url(fleet_id),
        "manifest": manifest,
        "registry": reg_receipt,
        "meta_sync": meta_sync_result,
    }


def get_fleet_status(
    manifest_path: Path,
    sync_sidebar: bool = False,
    include_meta: bool = False,
    offline: bool = False,
    dry_run: bool = False,
    save_manifest: bool = False,
    brain_root: Optional[Path] = None,
    cli_dir: Optional[Path] = None,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    fleet_tag = str(manifest.get("fleet_tag") or fleet_id)
    group_id = str(manifest.get("group_id") or build_group_id(fleet_id))

    summary: List[Dict[str, Any]] = []
    state_counts: Dict[str, int] = {k: 0 for k in STATE_ORDER}
    total_workers = 0
    total_running_workers = 0
    total_rework_rounds = 0
    pinned_count = 0
    archived_count = 0
    sync_results: List[Dict[str, Any]] = []

    for s in manifest.get("sessions", []):
        cid = str(s["conversation_id"])
        slice_id = str(s["slice"])
        domain = _session_domain(s)
        base_title = _session_base_title(s)

        conv_info: Optional[Dict[str, Any]] = None
        run_state = "OFFLINE"
        if not offline:
            try:
                conv_info = rpc_fn("GetConversation", {"conversationId": cid})
                run_state = str(((conv_info or {}).get("state") or {}).get("runState") or "UNKNOWN")
            except Exception as e:
                run_state = f"RPC_ERROR: {e}"

        sw = inspect_swarm_state(cid, brain_root=brain_root)
        total_workers += int(sw["worker_count"])
        total_running_workers += int(sw["running_workers"])

        hp = Path(s["handoff_path"])
        slice_dir = hp.parent
        artifacts = _list_slice_artifacts(slice_dir)
        handoff, handoff_err = read_handoff_file(hp)

        round_num = _session_round(s, handoff=handoff)
        round_matches = _handoff_matches_round(handoff, hp, round_num, artifacts["rework_files"])
        handoff_ok = bool(
            handoff
            and handoff.get("status") == "done"
            and bool(handoff.get("tests_passed"))
            and round_matches
        )
        handoff_schema = str((handoff or {}).get("schema") or ("v1" if handoff else "missing"))
        handoff_summary = str((handoff or {}).get("test_summary") or "")
        screenshots = list((handoff or {}).get("screenshots") or [])

        state = derive_slice_state(s, conv_info, sw, handoff, handoff_ok, round_num)
        state_counts[state] = state_counts.get(state, 0) + 1
        badge = format_badge(state, round_num=round_num)
        sidebar_title = format_state_title(base_title, state, round_num=round_num)
        spec = STATE_SPECS[state]
        if spec["pinned"]:
            pinned_count += 1
        if spec["archived"]:
            archived_count += 1
        total_rework_rounds += max(0, round_num - 1)

        sidebar_synced = False
        if sync_sidebar:
            sync_res = sync_conversation_annotations(
                conversation_id=cid,
                title=base_title,
                state=state,
                fleet_id=fleet_id,
                role="slice",
                domain=domain,
                round_num=round_num,
                extra_tags=list(s.get("tags") or []),
                dry_run=dry_run,
                rpc_fn=rpc_fn,
            )
            sync_results.append({"slice": slice_id, **sync_res})
            sidebar_synced = bool(sync_res["applied"])

        if save_manifest and not dry_run:
            s["state"] = state
            s["round"] = round_num
            s["base_title"] = base_title
            s["sidebar_title"] = sidebar_title

        channel_type = "cli" if is_cli_conversation(cid, cli_dir=cli_dir) else "desktop"
        summary.append({
            "slice": slice_id,
            "domain": domain,
            "conversation_id": cid,
            "conversation_uri": f"conversation://{cid}",
            "base_title": base_title,
            "title": str(s.get("title") or base_title),
            "sidebar_title": sidebar_title,
            "state": state,
            "badge": badge,
            "round": round_num,
            "pinned": bool(spec["pinned"]),
            "starred": bool(spec["starred"]),
            "archived": bool(spec["archived"]),
            "run_state": run_state,
            "channel_type": channel_type,
            "channel_hint": "cli-resume" if channel_type == "cli" else "handoff-spawn",
            "swarm_active": sw["swarm_active"],
            "has_plan_json": sw["has_plan_json"],
            "goal_title": sw["goal_title"],
            "planned_tasks": sw["planned_tasks"],
            "worker_count": sw["worker_count"],
            "running_workers": sw["running_workers"],
            "stuck_workers": sw["stuck_workers"],
            "workers": sw["workers"],
            "worker_details": sw["worker_details"],
            "retired_worker_details": sw["retired_worker_details"],
            "board_messages": sw["board_messages"],
            "last_seq": sw["last_seq"],
            "board_done": sw["board_done"],
            "last_board_line": sw["last_board_line"],
            "handoff_ok": handoff_ok,
            "handoff_error": handoff_err,
            "handoff_schema": handoff_schema,
            "handoff_summary": handoff_summary,
            "files_created": (handoff or {}).get("files_created") or [],
            "delivery_md_exists": artifacts["delivery_md_exists"],
            "delivery_md_path": artifacts["delivery_md_path"],
            "rework_files": artifacts["rework_files"],
            "handoff_backups": artifacts["handoff_backups"],
            "screenshots": screenshots,
            "sidebar_synced": sidebar_synced,
        })

    slice_states = [x["state"] for x in summary]
    max_round = max((int(x.get("round") or 1) for x in summary), default=1)
    meta_state = derive_meta_state(slice_states)
    all_done = bool(summary) and all(st in ("done", "archived") for st in slice_states)

    meta_sync_res = None
    parent_cid = str(manifest.get("parent_conversation_id") or "")
    if sync_sidebar and include_meta and parent_cid:
        meta_title = str(manifest.get("meta_title") or manifest.get("title") or f"[{fleet_tag}] 舰队总控")
        meta_sync_res = sync_conversation_annotations(
            conversation_id=parent_cid,
            title=meta_title,
            state=meta_state,
            fleet_id=fleet_id,
            role="meta",
            domain="meta",
            round_num=max_round,
            extra_tags=[fleet_tag, "swarmpro", "sss"],
            is_meta=True,
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )

    if save_manifest and not dry_run:
        manifest["status"] = meta_state
        _atomic_write_json(manifest_path, manifest)

    meta_badge = f"{format_badge(meta_state, round_num=max_round)} {SUPERSWARM_ICON} 🏁"
    if max_round >= 2 and meta_state != "rework":
        meta_badge = f"{meta_badge} R{max_round}"

    result = {
        "schema": SCHEMA_STATUS_V2,
        "initiator": manifest.get("initiator") or "unknown",
        "executor": "antigravity",
        "fleet_id": fleet_id,
        "fleet_tag": fleet_tag,
        "group_id": group_id,
        "parent_conversation_id": parent_cid,
        "all_done": all_done,
        "max_round": max_round,
        "meta_state": meta_state,
        "meta_badge": meta_badge,
        "total_sessions": len(summary),
        "total_workers": total_workers,
        "running_workers": total_running_workers,
        "pinned_count": pinned_count,
        "archived_count": archived_count,
        "rework_rounds_total": total_rework_rounds,
        "state_counts": state_counts,
        "sessions": summary,
        "sidebar_sync": sync_results if sync_sidebar else None,
        "meta_sync": meta_sync_res,
    }
    result["heartbeat"] = feedback.heartbeat(result, manifest)
    return result


def sync_sidebar_states(
    manifest_path: Path,
    slice_id: Optional[str] = None,
    forced_state: Optional[str] = None,
    round_override: Optional[int] = None,
    include_meta: bool = False,
    offline: bool = False,
    dry_run: bool = False,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    if forced_state is None and slice_id is None:
        return get_fleet_status(
            manifest_path=manifest_path,
            sync_sidebar=True,
            include_meta=include_meta,
            offline=offline,
            dry_run=dry_run,
            save_manifest=not dry_run,
            rpc_fn=rpc_fn,
        )

    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    fleet_tag = str(manifest.get("fleet_tag") or fleet_id)
    targets = [_find_slice(manifest, slice_id)] if slice_id else list(manifest.get("sessions", []))
    updates: List[Dict[str, Any]] = []

    for s in targets:
        cid = str(s["conversation_id"])
        base_title = _session_base_title(s)
        domain = _session_domain(s)
        hp = Path(s["handoff_path"])
        hd, _ = read_handoff_file(hp)
        rnd = int(round_override) if round_override is not None else _session_round(s, handoff=hd)
        st = forced_state or str(s.get("state") or "running")
        res = sync_conversation_annotations(
            conversation_id=cid,
            title=base_title,
            state=st,
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=rnd,
            extra_tags=list(s.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )
        updates.append({"slice": s["slice"], "state": st, "round": rnd, **res})
        if not dry_run:
            s["state"] = st
            s["round"] = rnd
            s["base_title"] = base_title
            s["sidebar_title"] = res["annotations"]["title"]

    meta_res = None
    parent_cid = str(manifest.get("parent_conversation_id") or "")
    if include_meta and parent_cid:
        all_states = [str(s.get("state") or "running") for s in manifest.get("sessions", [])]
        meta_st = derive_meta_state(all_states)
        meta_title = str(manifest.get("meta_title") or manifest.get("title") or f"[{fleet_tag}] 舰队总控")
        meta_res = sync_conversation_annotations(
            conversation_id=parent_cid,
            title=meta_title,
            state=meta_st,
            fleet_id=fleet_id,
            role="meta",
            domain="meta",
            round_num=1,
            extra_tags=[fleet_tag, "swarmpro", "sss"],
            is_meta=True,
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )

    if not dry_run:
        _atomic_write_json(manifest_path, manifest)

    return {"dry_run": dry_run, "fleet_id": fleet_id, "updates": updates, "meta_sync": meta_res}


# ---------------------------------------------------------------------------
# Layer-3 Automated Reject-on-Fail Validation Gate
# ---------------------------------------------------------------------------

def validate_fleet(
    manifest_path: Path,
    slice_id: Optional[str] = None,
    extra_off_limits: Optional[List[str]] = None,
    require_delivery_md: bool = False,
) -> Dict[str, Any]:
    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    workspace_root = str(manifest.get("workspace_root") or "") or None
    manifest_baseline: Dict[str, Optional[str]] = dict(manifest.get("off_limits_sha256") or {})

    # Optional ad-hoc extra off-limits paths (only check untouched collision if no hash provided)
    extra_off_set = {
        str(resolve_workspace_path(p, workspace_root=workspace_root))
        for p in (extra_off_limits or [])
        if str(p).strip()
    }

    targets = [_find_slice(manifest, slice_id)] if slice_id else list(manifest.get("sessions", []))
    slice_reports: List[Dict[str, Any]] = []
    passed_count = 0
    failed_count = 0

    for s in targets:
        sid = str(s["slice"])
        hp = Path(s["handoff_path"])
        artifacts = _list_slice_artifacts(hp.parent)
        handoff, handoff_err = read_handoff_file(hp)
        failures: List[str] = []
        warnings: List[str] = []

        # Gate 1: HANDOFF.json exists + status == done + files_created all exist
        missing_files: List[str] = []
        files_created: List[str] = []
        files_modified: List[str] = []
        files_exist_ok = False
        if handoff is None:
            failures.append(f"HANDOFF.json unavailable ({handoff_err}): {hp}")
        else:
            if handoff.get("status") != "done":
                failures.append(f"HANDOFF status is {handoff.get('status')!r}, expected 'done'")
            raw_created = handoff.get("files_created")
            raw_modified = handoff.get("files_modified") or []
            if not isinstance(raw_created, list) or len(raw_created) == 0:
                failures.append("HANDOFF.files_created is empty or missing")
            else:
                for rf in raw_created:
                    rp = resolve_workspace_path(str(rf), workspace_root=workspace_root)
                    files_created.append(str(rp))
                    if not rp.exists():
                        missing_files.append(str(rp))
                if missing_files:
                    failures.append(f"Missing files_created ({len(missing_files)}): {missing_files}")
                elif handoff.get("status") == "done":
                    files_exist_ok = True
            if isinstance(raw_modified, list):
                for rf in raw_modified:
                    files_modified.append(str(resolve_workspace_path(str(rf), workspace_root=workspace_root)))

        # Gate 2: off_limits SHA-256 baseline zero tamper + no off-limits collision + off_limits_clean != False
        combined_baseline: Dict[str, Optional[str]] = dict(manifest_baseline)
        combined_baseline.update(dict(s.get("off_limits_sha256") or {}))
        touched = files_created + files_modified
        boundary_res = check_off_limits_integrity(
            combined_baseline,
            files_touched=touched,
            workspace_root=workspace_root,
        )
        extra_collisions = sorted(f for f in touched if f in extra_off_set)
        if extra_collisions:
            boundary_res["touched_off_limits"] = sorted(
                set(boundary_res["touched_off_limits"]) | set(extra_collisions)
            )
            boundary_res["clean"] = False

        handoff_off_limits_flag = True if handoff is None else (handoff.get("off_limits_clean") is not False)
        boundary_clean_ok = bool(boundary_res["clean"] and handoff_off_limits_flag)
        if not boundary_res["clean"]:
            if boundary_res["tampered_files"]:
                failures.append(
                    f"Off-limits baseline SHA-256 tampered ({len(boundary_res['tampered_files'])}): "
                    f"{[t['path'] for t in boundary_res['tampered_files']]}"
                )
            if boundary_res["touched_off_limits"]:
                failures.append(f"Slice declared off-limits files in files_created/modified: {boundary_res['touched_off_limits']}")
        if not handoff_off_limits_flag:
            failures.append("HANDOFF.off_limits_clean is explicitly false")

        # Gate 3: tests_passed == True
        tests_passed_ok = bool(handoff is not None and handoff.get("tests_passed") is True)
        if not tests_passed_ok:
            failures.append("HANDOFF.tests_passed is not true")

        # Gate 4: ui_kb_exit_code == 0 (or explicit null / non-UI / verified v1 fallback)
        ui_kb_res = evaluate_ui_kb_gate(handoff) if handoff is not None else {
            "ok": False, "exit_code": None, "status": "missing_handoff", "source": "none"
        }
        ui_kb_ok = bool(ui_kb_res["ok"])
        if not ui_kb_ok:
            failures.append(f"UI-KB gate failed ({ui_kb_res['status']}, exit_code={ui_kb_res['exit_code']})")

        # Advisory / optional strict checks
        delivery_md_ok = bool(artifacts["delivery_md_exists"])
        if not delivery_md_ok:
            msg = f"Layer-2 DELIVERY.md missing: {artifacts['delivery_md_path']}"
            if require_delivery_md:
                failures.append(msg)
            else:
                warnings.append(msg)

        missing_shots: List[str] = []
        screenshots = list((handoff or {}).get("screenshots") or [])
        for sh in screenshots:
            sp = resolve_workspace_path(str(sh), workspace_root=workspace_root)
            if not sp.exists():
                missing_shots.append(str(sp))
        if missing_shots:
            warnings.append(f"Missing screenshot files ({len(missing_shots)}): {missing_shots}")

        verdict = "PASS" if len(failures) == 0 else "FAIL"
        if verdict == "PASS":
            passed_count += 1
        else:
            failed_count += 1

        slice_reports.append({
            "slice": sid,
            "conversation_id": str(s["conversation_id"]),
            "verdict": verdict,
            "round": _session_round(s, handoff=handoff),
            "handoff_schema": str((handoff or {}).get("schema") or ("v1" if handoff else "missing")),
            "gates": {
                "files_exist": {
                    "ok": files_exist_ok,
                    "checked_count": len(files_created),
                    "missing_files": missing_files,
                },
                "boundary_clean": {
                    "ok": boundary_clean_ok,
                    "baseline_count": boundary_res["checked_count"],
                    "tampered_files": boundary_res["tampered_files"],
                    "touched_off_limits": boundary_res["touched_off_limits"],
                },
                "tests_passed": {
                    "ok": tests_passed_ok,
                    "command": str((handoff or {}).get("tests_command") or ""),
                },
                "ui_kb_ok": ui_kb_res,
            },
            "delivery_md_exists": delivery_md_ok,
            "delivery_md_path": artifacts["delivery_md_path"],
            "screenshots_count": len(screenshots),
            "missing_screenshots": missing_shots,
            "failures": failures,
            "warnings": warnings,
        })

    overall = "PASS" if failed_count == 0 and passed_count > 0 else "FAIL"
    return {
        "schema": "superswarm.validate.v2",
        "fleet_id": fleet_id,
        "manifest_path": str(manifest_path),
        "overall_verdict": overall,
        "passed_count": passed_count,
        "failed_count": failed_count,
        "slices": slice_reports,
    }


# ---------------------------------------------------------------------------
# Rework, Reassign & Handoff-Spawn (Dual-Channel + 3-Round Circuit Breaker)
# ---------------------------------------------------------------------------

def _backup_handoff(handoff_path: Path, round_num: int, dry_run: bool = False) -> Optional[str]:
    if not handoff_path.exists():
        return None
    backup = handoff_path.parent / f"HANDOFF.R{round_num}.json"
    if not dry_run:
        shutil.copy2(str(handoff_path), str(backup))
    return str(backup)


def _write_directive_md(
    kind: str,
    directive_path: Path,
    fleet_id: str,
    slice_id: str,
    round_num: int,
    reason_or_task: str,
    instruction: str,
    must_pass: List[str],
    handoff_path: str,
    handoff_backup: Optional[str],
    contract_path: str,
    delivery_path: str,
    dry_run: bool = False,
) -> str:
    heading_map = {
        "rework": f"# SuperSwarm SSS v2 · Rework Directive (`R{round_num}`)",
        "reassign": f"# SuperSwarm SSS v2 · Reassign Task Directive (`R{round_num}`)",
        "handoff-spawn": f"# SuperSwarm SSS v2 · Shift Handoff Directive (`R{round_num}`)",
    }
    must_pass_md = "\n".join(f"- `{cmd}`" for cmd in must_pass) if must_pass else "- Re-run the slice's full test suite + `ui-kb audit --style-advisory` (if UI slice)"
    content = (
        f"{heading_map.get(kind, '# SuperSwarm Directive')}\n\n"
        f"- **Fleet:** `{fleet_id}`\n"
        f"- **Slice:** `{slice_id}`\n"
        f"- **Target Round:** `R{round_num}`\n"
        f"- **Generated At:** `{_utc_now()}`\n"
        f"- **Contract:** `{contract_path or '(see slice directory)'}`\n"
        f"- **Previous Handoff Backup:** `{handoff_backup or '(none)'}`\n\n"
        f"## 1. Objective / Trigger\n{reason_or_task}\n\n"
        f"## 2. Detailed Instructions\n{instruction or 'Address the objective above cleanly without regressing previous passing gates.'}\n\n"
        f"## 3. Mandatory Verification Gates\n{must_pass_md}\n\n"
        "## 4. Required SSS v2 Receipts\n"
        f"1. Update `{handoff_path}` to `schema: \"{SCHEMA_HANDOFF_V2}\"`, `fleet_id: \"{fleet_id}\"`, `slice: \"{slice_id}\"`, "
        f"`round: {round_num}`, `status: \"done\"`, `tests_passed: true`, `ui_kb_exit_code: 0` (or `null` if non-UI), "
        f"`off_limits_clean: true`, `delivery_md: \"{delivery_path}\"`, and append a `rework_history` entry for round `{round_num}`.\n"
        f"2. Create/update `{delivery_path}` with a concise 30-second human summary (files changed, verification output, usage).\n"
        "3. Do NOT touch any off-limits/shared files (Layer-3 SHA-256 baseline will reject tampering).\n"
    )
    if not dry_run:
        directive_path.parent.mkdir(parents=True, exist_ok=True)
        directive_path.write_text(content, encoding="utf-8")
    return content


def _run_slice_transition(
    kind: str,  # "rework" | "reassign" | "handoff-spawn"
    manifest_path: Path,
    slice_id: str,
    reason_or_task: str,
    instruction: str = "",
    must_pass: Optional[List[str]] = None,
    channel: str = "auto",
    max_rounds_override: Optional[int] = None,
    new_title: Optional[str] = None,
    new_slice: Optional[str] = None,
    model_override: Optional[str] = None,
    keep_old_open: bool = False,
    dry_run: bool = False,
    registry_path: Optional[Path] = None,
    cli_dir: Optional[Path] = None,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
    cli_runner: Optional[Callable[[List[str]], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    fleet_tag = str(manifest.get("fleet_tag") or fleet_id)
    contract_path = str(manifest.get("contract_path") or "")
    project_id = str(manifest.get("project_id") or get_project_id())

    session = _find_slice(manifest, slice_id)
    old_cid = str(session["conversation_id"])
    hp = Path(session["handoff_path"])
    slice_dir = hp.parent
    if not contract_path and (slice_dir.parent / "CONTRACT.md").exists():
        contract_path = str(slice_dir.parent / "CONTRACT.md")
    delivery_path = str(session.get("delivery_path") or (slice_dir / "DELIVERY.md"))
    handoff, _ = read_handoff_file(hp)

    current_round = _session_round(session, handoff=handoff)
    next_round = current_round + 1
    max_rounds = int(
        max_rounds_override
        if max_rounds_override is not None
        else manifest.get("max_rework_rounds", DEFAULT_MAX_REWORK_ROUNDS)
    )
    base_title = strip_state_badges(new_title) if new_title else _session_base_title(session)
    domain = _session_domain(session)

    # Circuit breaker ONLY for rework loops (default max 3 rounds: R1->R2->R3 allowed; R4 trips!)
    if kind == "rework" and next_round > max_rounds:
        blocked_sync = sync_conversation_annotations(
            conversation_id=old_cid,
            title=base_title,
            state="blocked",
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=current_round,
            extra_tags=list(session.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )
        if not dry_run:
            session["state"] = "blocked"
            session["starred"] = True
            session["pinned"] = True
            session["circuit_breaker_tripped"] = True
            session["sidebar_title"] = blocked_sync["annotations"]["title"]
            session.setdefault("history", []).append({
                "round": current_round,
                "attempted_round": next_round,
                "kind": "circuit_breaker",
                "verdict": "blocked",
                "reason": reason_or_task,
                "conversation_id": old_cid,
                "timestamp": _utc_now(),
            })
            manifest["status"] = "blocked"
            _atomic_write_json(manifest_path, manifest)
            register_fleet_manifest(manifest_path, manifest=manifest, registry_path=registry_path)
        return {
            "status": "circuit_breaker_tripped",
            "circuit_breaker_tripped": True,
            "dry_run": dry_run,
            "fleet_id": fleet_id,
            "slice": slice_id,
            "conversation_id": old_cid,
            "state": "blocked",
            "badge": "⚠️",
            "pinned": True,
            "starred": True,
            "round": current_round,
            "attempted_round": next_round,
            "max_rework_rounds": max_rounds,
            "reason": reason_or_task,
            "annotations": blocked_sync["annotations"],
        }

    # Resolve channel honestly (handoff-spawn subcommand always uses handoff-spawn)
    if kind == "handoff-spawn":
        effective_channel, channel_reason = "handoff-spawn", "handoff_spawn_subcommand"
    else:
        effective_channel, channel_reason = resolve_channel(old_cid, requested=channel, cli_dir=cli_dir)

    # Step 1: Backup current HANDOFF.json -> HANDOFF.R<current_round>.json
    handoff_backup = _backup_handoff(hp, current_round, dry_run=dry_run)

    # Step 2: Write structured directive markdown
    directive_prefix = {"rework": "REWORK", "reassign": "REASSIGN", "handoff-spawn": "HANDOFF_SPAWN"}[kind]
    directive_path = slice_dir / f"{directive_prefix}_R{next_round}.md"
    _write_directive_md(
        kind=kind,
        directive_path=directive_path,
        fleet_id=fleet_id,
        slice_id=new_slice or slice_id,
        round_num=next_round,
        reason_or_task=reason_or_task,
        instruction=instruction,
        must_pass=list(must_pass or []),
        handoff_path=str(hp),
        handoff_backup=handoff_backup,
        contract_path=contract_path,
        delivery_path=delivery_path,
        dry_run=dry_run,
    )

    # Determine target state for the active round
    target_state = "rework" if kind == "rework" else ("running" if kind == "reassign" else ("boot" if new_slice else "rework"))
    target_title = format_state_title(base_title, target_state, round_num=next_round)
    target_slice_key = new_slice or slice_id
    target_domain = new_slice or domain
    target_model = str(model_override or session.get("model") or "pro")

    extra_reads: List[str] = [str(directive_path)]
    if handoff_backup:
        extra_reads.append(handoff_backup)
    if Path(delivery_path).exists():
        extra_reads.append(delivery_path)

    worker_plan = (
        f"- `{target_slice_key}-dev`: 按 `{directive_path.name}` 实施增量修复/交付\n"
        f"- `{target_slice_key}-verifier`: 独立运行全部单测与门禁，核验 `HANDOFF.json` (`schema: {SCHEMA_HANDOFF_V2}, round: {next_round}`) 与 `DELIVERY.md`\n"
        "- `monitor`: 3 分钟定时巡检直至 `[done]`"
    )
    task_body = (
        f"请严格按 `{directive_path}` 执行 **Round R{next_round}**（类型：`{kind}`）：\n"
        f"- 核心目标：{reason_or_task}\n"
        + (f"- 补充要求：{instruction}\n" if instruction else "")
        + (f"- 前序回执备份：`{handoff_backup}`\n" if handoff_backup else "")
        + f"- 完成后必须将 `{hp}` 更新为 `schema: \"{SCHEMA_HANDOFF_V2}\", round: {next_round}, status: \"done\", tests_passed: true` 并写入 `{delivery_path}`。"
    )

    follow_up_prompt = build_swarm_bootstrap_prompt(
        slice_id=target_slice_key,
        title=base_title,
        worker_plan=worker_plan,
        task_body=task_body,
        handoff_path=str(hp),
        contract_path=contract_path,
        extra_reads=extra_reads,
        fleet_id=fleet_id,
        round_num=next_round,
        delivery_md_path=delivery_path,
    )

    cli_command: Optional[List[str]] = None
    cli_exec_result: Optional[Dict[str, Any]] = None
    new_cid = old_cid
    old_archived = False

    if effective_channel == "cli-resume":
        # Channel A: verified CLI-store conversation -> agy --resume
        use_server = is_agy_server_active()
        cli_prompt = (
            f"读取并执行 `{directive_path}`（Round R{next_round}, kind={kind}）：{reason_or_task}。"
            + (f" 补充要求：{instruction}。" if instruction else "")
            + f" 完成后更新 `{hp}` 至 `{SCHEMA_HANDOFF_V2}` (`round: {next_round}, status: \"done\", tests_passed: true`) 与 `{delivery_path}`。"
        )
        cli_command = ["agy", "--resume", old_cid]
        if use_server:
            cli_command.append("--server")
        cli_command.extend(["-p", cli_prompt])

        sync_conversation_annotations(
            conversation_id=old_cid,
            title=base_title,
            state=target_state,
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=next_round,
            extra_tags=list(session.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )
        if not dry_run:
            if cli_runner is not None:
                cli_exec_result = cli_runner(cli_command)
            else:
                proc = subprocess.Popen(
                    cli_command,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                cli_exec_result = {"pid": proc.pid, "launched": True}

    elif effective_channel == "handoff-spawn":
        # Channel B: Native Desktop Antigravity hot-handoff via CreateConversation + auto-archive old round
        new_tags = build_fleet_tags(
            fleet_id=fleet_id,
            role="slice",
            domain=target_domain,
            state=target_state,
            extra_tags=list(session.get("tags") or []) + [f"round:r{next_round}"],
        )
        create_payload: Dict[str, Any] = {
            "title": target_title,
            "model": target_model,
            "tags": new_tags,
            "prompt": [{"text": follow_up_prompt}],
        }
        if project_id:
            create_payload["projectId"] = project_id

        if dry_run:
            new_cid = f"dry-run-{target_slice_key}-r{next_round}"
        else:
            resp = rpc_fn("CreateConversation", create_payload)
            conv = resp.get("conversation", resp)
            new_cid = str(conv["id"])
            sync_conversation_annotations(
                conversation_id=new_cid,
                title=base_title,
                state=target_state,
                fleet_id=fleet_id,
                role="slice",
                domain=target_domain,
                round_num=next_round,
                extra_tags=new_tags,
                dry_run=False,
                rpc_fn=rpc_fn,
            )

        # Auto-archive superseded round unless keeping open or spawning a separate sibling slice
        if not keep_old_open and not new_slice:
            old_archive_title = f"{_session_base_title(session)} (R{current_round})"
            sync_conversation_annotations(
                conversation_id=old_cid,
                title=old_archive_title,
                state="archived",
                fleet_id=fleet_id,
                role="slice",
                domain=domain,
                round_num=current_round,
                extra_tags=list(session.get("tags") or []),
                dry_run=dry_run,
                rpc_fn=rpc_fn,
            )
            old_archived = True

    elif effective_channel == "in-place-only":
        sync_conversation_annotations(
            conversation_id=old_cid,
            title=base_title,
            state=target_state,
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=next_round,
            extra_tags=list(session.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )

    # Persist manifest & registry update (unless dry_run)
    history_entry = {
        "round": current_round,
        "next_round": next_round,
        "kind": kind,
        "channel": effective_channel,
        "previous_conversation_id": old_cid,
        "new_conversation_id": new_cid,
        "old_archived": old_archived,
        "handoff_backup": handoff_backup,
        "directive_md": str(directive_path),
        "reason": reason_or_task,
        "timestamp": _utc_now(),
    }

    if not dry_run:
        if new_slice:
            manifest["sessions"].append({
                "slice": new_slice,
                "domain": new_slice,
                "conversation_id": new_cid,
                "base_title": base_title,
                "title": base_title,
                "sidebar_title": target_title,
                "state": target_state,
                "round": 1,
                "accepted": False,
                "tags": build_fleet_tags(fleet_id, "slice", new_slice, target_state, [fleet_tag, "swarmpro", "sss"]),
                "model": target_model,
                "handoff_path": str(hp),
                "delivery_path": delivery_path,
                "spawned_from_slice": slice_id,
                "spawned_from_conversation_id": old_cid,
                "created_at": _utc_now(),
                "history": [history_entry],
            })
        else:
            session["conversation_id"] = new_cid
            session["base_title"] = base_title
            session["title"] = base_title
            session["sidebar_title"] = target_title
            session["state"] = target_state
            session["round"] = next_round
            session["accepted"] = False
            session["starred"] = False
            session["pinned"] = True
            session["archived"] = False
            session["circuit_breaker_tripped"] = False
            session["delivery_path"] = delivery_path
            session["tags"] = build_fleet_tags(fleet_id, "slice", domain, target_state, list(session.get("tags") or []))
            session.setdefault("history", []).append(history_entry)
        manifest["status"] = target_state
        _atomic_write_json(manifest_path, manifest)
        register_fleet_manifest(manifest_path, manifest=manifest, registry_path=registry_path)

    return {
        "status": "ok",
        "circuit_breaker_tripped": False,
        "dry_run": dry_run,
        "kind": kind,
        "fleet_id": fleet_id,
        "slice": target_slice_key,
        "channel": effective_channel,
        "channel_reason": channel_reason,
        "previous_conversation_id": old_cid,
        "conversation_id": new_cid,
        "conversation_uri": f"conversation://{new_cid}",
        "old_archived": old_archived,
        "previous_round": current_round,
        "round": next_round,
        "state": target_state,
        "sidebar_title": target_title,
        "handoff_backup": handoff_backup,
        "directive_md": str(directive_path),
        "cli_command": cli_command,
        "cli_exec": cli_exec_result,
        "follow_up_prompt": follow_up_prompt if (dry_run or effective_channel == "in-place-only") else None,
    }


# ---------------------------------------------------------------------------
# Accept, Two-Stage Archive & Unarchive
# ---------------------------------------------------------------------------

def accept_slices(
    manifest_path: Path,
    slice_id: Optional[str] = None,
    skip_validate: bool = False,
    sync_meta: bool = False,
    auto_archive: bool = True,
    dry_run: bool = False,
    registry_path: Optional[Path] = None,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    """
    Plan B default (`auto_archive=True`): visible while running, instant auto-archive (`📦`,
    `archived: true`, `pinned: false`) the moment validation & acceptance pass so the left sidebar
    stays clean with ONLY the meta-coordinator (`✅ 🏁`). Pass `auto_archive=False` (`--keep-visible`)
    to retain accepted slices in `✅` cooling state.
    """
    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    fleet_tag = str(manifest.get("fleet_tag") or fleet_id)
    targets = [_find_slice(manifest, slice_id)] if slice_id else list(manifest.get("sessions", []))

    validation = None
    if not skip_validate:
        validation = validate_fleet(manifest_path, slice_id=slice_id)
        if validation["overall_verdict"] != "PASS":
            return {
                "status": "rejected",
                "dry_run": dry_run,
                "fleet_id": fleet_id,
                "validation": validation,
                "accepted": [],
            }

    target_state = "archived" if auto_archive else "done"
    accepted: List[Dict[str, Any]] = []
    now = _utc_now()
    for s in targets:
        cid = str(s["conversation_id"])
        base_title = _session_base_title(s)
        domain = _session_domain(s)
        hd, _ = read_handoff_file(Path(s["handoff_path"]))
        rnd = _session_round(s, handoff=hd)

        sync_res = sync_conversation_annotations(
            conversation_id=cid,
            title=base_title,
            state=target_state,
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=rnd,
            extra_tags=list(s.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )
        accepted.append({
            "slice": s["slice"],
            "conversation_id": cid,
            "round": rnd,
            "state": target_state,
            "sidebar_title": sync_res["annotations"]["title"],
            "pinned": False,
            "archived": bool(auto_archive),
        })
        if not dry_run:
            s["state"] = target_state
            s["round"] = rnd
            s["accepted"] = True
            s["accepted_at"] = now
            s["pinned"] = False
            s["starred"] = False
            s["archived"] = bool(auto_archive)
            if auto_archive:
                s["archived_at"] = now
            s["base_title"] = base_title
            s["sidebar_title"] = sync_res["annotations"]["title"]
            s["tags"] = sync_res["annotations"]["tags"]
            s.setdefault("history", []).append({
                "round": rnd,
                "kind": "accept_and_archive" if auto_archive else "accept",
                "verdict": "accepted",
                "archived": bool(auto_archive),
                "conversation_id": cid,
                "timestamp": now,
            })

    meta_sync_res = None
    all_states = [str(s.get("state") or "running") for s in manifest.get("sessions", [])]
    meta_state = derive_meta_state(all_states)
    parent_cid = str(manifest.get("parent_conversation_id") or "")
    if sync_meta and parent_cid and meta_state in ("done", "archived"):
        meta_title = str(manifest.get("meta_title") or manifest.get("title") or f"[{fleet_tag}] 舰队总控")
        meta_sync_res = sync_conversation_annotations(
            conversation_id=parent_cid,
            title=meta_title,
            state="done",
            fleet_id=fleet_id,
            role="meta",
            domain="meta",
            round_num=1,
            extra_tags=[fleet_tag, "swarmpro", "sss"],
            is_meta=True,
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )

    if not dry_run:
        manifest["status"] = meta_state
        _atomic_write_json(manifest_path, manifest)
        register_fleet_manifest(manifest_path, manifest=manifest, registry_path=registry_path)

    return {
        "status": "accepted",
        "auto_archived": bool(auto_archive),
        "dry_run": dry_run,
        "fleet_id": fleet_id,
        "accepted": accepted,
        "meta_state": meta_state,
        "meta_sync": meta_sync_res,
        "validation": validation,
    }


def archive_slices(
    manifest_path: Path,
    slice_id: Optional[str] = None,
    force: bool = False,
    include_meta: bool = False,
    sync_meta: bool = False,
    dry_run: bool = False,
    registry_path: Optional[Path] = None,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    """
    Two-stage archival (NEVER calls DeleteConversation):
      - Stage 1: accepted slices sit in ✅ cooling state (`pinned: false, archived: false`)
      - Stage 2: `archive` moves ✅ child slices to 📦 (`archived: true, pinned: false`),
        leaving only the meta-coordinator (✅ 🏁) visible in the sidebar.
    """
    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    fleet_tag = str(manifest.get("fleet_tag") or fleet_id)
    targets = [_find_slice(manifest, slice_id)] if slice_id else list(manifest.get("sessions", []))

    archived_list: List[Dict[str, Any]] = []
    skipped_list: List[Dict[str, Any]] = []
    now = _utc_now()

    for s in targets:
        cid = str(s["conversation_id"])
        hp = Path(s["handoff_path"])
        hd, _ = read_handoff_file(hp)
        cur_state = str(s.get("state") or "")
        if not cur_state and hd and hd.get("status") == "done" and bool(hd.get("tests_passed")):
            cur_state = "done"

        if not force and slice_id is None and cur_state not in ("done", "archived"):
            skipped_list.append({"slice": s["slice"], "state": cur_state or "unknown", "reason": "not_in_done_state"})
            continue

        base_title = _session_base_title(s)
        domain = _session_domain(s)
        rnd = _session_round(s, handoff=hd)
        sync_res = sync_conversation_annotations(
            conversation_id=cid,
            title=base_title,
            state="archived",
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=rnd,
            extra_tags=list(s.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )
        archived_list.append({
            "slice": s["slice"],
            "conversation_id": cid,
            "sidebar_title": sync_res["annotations"]["title"],
            "archived": True,
            "pinned": False,
        })
        if not dry_run:
            s["state"] = "archived"
            s["archived"] = True
            s["archived_at"] = now
            s["pinned"] = False
            s["starred"] = False
            s["base_title"] = base_title
            s["sidebar_title"] = sync_res["annotations"]["title"]
            s["tags"] = sync_res["annotations"]["tags"]
            s.setdefault("history", []).append({
                "round": rnd,
                "kind": "archive",
                "verdict": "archived",
                "conversation_id": cid,
                "timestamp": now,
            })

    meta_sync_res = None
    parent_cid = str(manifest.get("parent_conversation_id") or "")
    if parent_cid and (include_meta or sync_meta):
        meta_title = str(manifest.get("meta_title") or manifest.get("title") or f"[{fleet_tag}] 舰队总控")
        meta_target_state = "archived" if include_meta else "done"
        meta_sync_res = sync_conversation_annotations(
            conversation_id=parent_cid,
            title=meta_title,
            state=meta_target_state,
            fleet_id=fleet_id,
            role="meta",
            domain="meta",
            round_num=1,
            extra_tags=[fleet_tag, "swarmpro", "sss"],
            is_meta=True,
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )

    if not dry_run:
        all_states = [str(s.get("state") or "done") for s in manifest.get("sessions", [])]
        manifest["status"] = derive_meta_state(all_states)
        _atomic_write_json(manifest_path, manifest)
        register_fleet_manifest(manifest_path, manifest=manifest, registry_path=registry_path)

    return {
        "status": "ok",
        "dry_run": dry_run,
        "fleet_id": fleet_id,
        "archived_count": len(archived_list),
        "archived": archived_list,
        "skipped": skipped_list,
        "meta_sync": meta_sync_res,
    }


def unarchive_slices(
    manifest_path: Path,
    slice_id: Optional[str] = None,
    restore_state: str = "done",
    dry_run: bool = False,
    registry_path: Optional[Path] = None,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    if restore_state not in STATE_SPECS or restore_state == "archived":
        raise ValueError(f"Invalid restore_state: {restore_state!r}")
    manifest = _load_json(manifest_path)
    fleet_id = str(manifest.get("fleet_id") or manifest_path.stem)
    targets = [_find_slice(manifest, slice_id)] if slice_id else list(manifest.get("sessions", []))

    restored: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    now = _utc_now()

    for s in targets:
        cur_state = str(s.get("state") or "")
        if slice_id is None and cur_state != "archived" and not s.get("archived"):
            skipped.append({"slice": s["slice"], "state": cur_state or "unknown", "reason": "not_archived"})
            continue

        cid = str(s["conversation_id"])
        base_title = _session_base_title(s)
        domain = _session_domain(s)
        hd, _ = read_handoff_file(Path(s["handoff_path"]))
        rnd = _session_round(s, handoff=hd)
        sync_res = sync_conversation_annotations(
            conversation_id=cid,
            title=base_title,
            state=restore_state,
            fleet_id=fleet_id,
            role="slice",
            domain=domain,
            round_num=rnd,
            extra_tags=list(s.get("tags") or []),
            dry_run=dry_run,
            rpc_fn=rpc_fn,
        )
        restored.append({
            "slice": s["slice"],
            "conversation_id": cid,
            "state": restore_state,
            "sidebar_title": sync_res["annotations"]["title"],
            "archived": False,
            "pinned": bool(STATE_SPECS[restore_state]["pinned"]),
        })
        if not dry_run:
            s["state"] = restore_state
            s["archived"] = False
            s["pinned"] = bool(STATE_SPECS[restore_state]["pinned"])
            s["starred"] = bool(STATE_SPECS[restore_state]["starred"])
            s["base_title"] = base_title
            s["sidebar_title"] = sync_res["annotations"]["title"]
            s["tags"] = sync_res["annotations"]["tags"]
            s.setdefault("history", []).append({
                "round": rnd,
                "kind": "unarchive",
                "verdict": restore_state,
                "conversation_id": cid,
                "timestamp": now,
            })

    if not dry_run:
        all_states = [str(s.get("state") or "done") for s in manifest.get("sessions", [])]
        manifest["status"] = derive_meta_state(all_states)
        _atomic_write_json(manifest_path, manifest)
        register_fleet_manifest(manifest_path, manifest=manifest, registry_path=registry_path)

    return {
        "status": "ok",
        "dry_run": dry_run,
        "fleet_id": fleet_id,
        "restored_count": len(restored),
        "restored": restored,
        "skipped": skipped,
    }


# ---------------------------------------------------------------------------
# Layer-4 Campaign Report Generator (`FLEET_REPORT.md` + `fleet_report.json`)
# ---------------------------------------------------------------------------

def generate_fleet_report(
    manifest_path: Path,
    out_md: Optional[Path] = None,
    out_json: Optional[Path] = None,
    offline: bool = False,
    registry_path: Optional[Path] = None,
    brain_root: Optional[Path] = None,
    cli_dir: Optional[Path] = None,
    rpc_fn: Callable[[str, Dict[str, Any]], Dict[str, Any]] = rpc,
) -> Dict[str, Any]:
    mpath = manifest_path.resolve()
    manifest = _load_json(mpath)
    effective_offline = offline or not (get_ls_addr() and get_csrf_token())

    status_data = get_fleet_status(
        manifest_path=mpath,
        sync_sidebar=False,
        offline=effective_offline,
        brain_root=brain_root,
        cli_dir=cli_dir,
        rpc_fn=rpc_fn,
    )
    validation_data = validate_fleet(mpath)
    val_by_slice = {s["slice"]: s for s in validation_data["slices"]}
    sess_by_slice = {s["slice"]: s for s in manifest.get("sessions", [])}

    md_path = out_md.resolve() if out_md else (mpath.parent / "FLEET_REPORT.md")
    json_path = out_json.resolve() if out_json else (mpath.parent / "fleet_report.json")
    now = _utc_now()

    all_screenshots: List[Dict[str, Any]] = []
    slice_details: List[Dict[str, Any]] = []
    total_board_messages = 0

    parent_cid_for_tree = status_data["parent_conversation_id"]
    parent_workers: List[str] = []
    if parent_cid_for_tree:
        b_root = Path(brain_root) if brain_root else Path(DEFAULT_BRAIN_ROOT)
        pm_path = b_root / parent_cid_for_tree / ".system_generated" / "swarm" / "members.json"
        if pm_path.exists():
            try:
                pm_data = _load_json(pm_path)
                members_map = pm_data.get("members", {}) if isinstance(pm_data, dict) else {}
                parent_workers = sorted([k for k in members_map.keys() if k != "coordinator"])
            except Exception:
                parent_workers = []

    for st_item in status_data["sessions"]:
        sid = st_item["slice"]
        raw_s = sess_by_slice.get(sid, {})
        val = val_by_slice.get(sid, {})
        hp = Path(raw_s["handoff_path"])
        hd, _ = read_handoff_file(hp)
        delivery_path = Path(st_item["delivery_md_path"])
        delivery_excerpt = ""
        if delivery_path.exists():
            try:
                lines = [ln.strip() for ln in delivery_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                delivery_excerpt = " ".join(lines[:6])[:320]
            except OSError:
                pass

        shots_for_slice: List[Dict[str, Any]] = []
        for sh in st_item["screenshots"]:
            sp = Path(sh)
            rec = {
                "slice": sid,
                "name": sp.name,
                "path": str(sp),
                "file_uri": f"file://{sp}",
                "exists": sp.exists(),
            }
            shots_for_slice.append(rec)
            all_screenshots.append(rec)

        bm_count = int(st_item.get("board_messages") or 0)
        total_board_messages += bm_count
        slice_details.append({
            "slice": sid,
            "domain": st_item["domain"],
            "conversation_id": st_item["conversation_id"],
            "conversation_uri": st_item["conversation_uri"],
            "sidebar_title": st_item["sidebar_title"],
            "state": st_item["state"],
            "badge": st_item["badge"],
            "round": st_item["round"],
            "worker_count": st_item["worker_count"],
            "workers": st_item["workers"],
            "board_messages": st_item["board_messages"],
            "last_board_line": st_item["last_board_line"],
            "handoff_path": str(hp),
            "handoff_file_uri": f"file://{hp}",
            "handoff_schema": st_item["handoff_schema"],
            "delivery_md_path": str(delivery_path),
            "delivery_md_exists": st_item["delivery_md_exists"],
            "delivery_excerpt": delivery_excerpt,
            "files_created": list((hd or {}).get("files_created") or []),
            "tests_command": str((hd or {}).get("tests_command") or ""),
            "test_summary": st_item["handoff_summary"],
            "validation": val,
            "screenshots": shots_for_slice,
            "rework_files": st_item["rework_files"],
            "handoff_backups": st_item["handoff_backups"],
            "history": list(raw_s.get("history") or []) + list((hd or {}).get("rework_history") or []),
        })

    report_obj: Dict[str, Any] = {
        "schema": SCHEMA_REPORT_V2,
        "initiator": status_data["initiator"],
        "executor": status_data["executor"],
        "heartbeat": status_data["heartbeat"],
        "generated_at": now,
        "fleet_id": status_data["fleet_id"],
        "fleet_tag": status_data["fleet_tag"],
        "group_id": status_data["group_id"],
        "title": str(manifest.get("title") or status_data["fleet_tag"]),
        "parent_conversation_id": status_data["parent_conversation_id"],
        "parent_conversation_uri": (
            f"conversation://{status_data['parent_conversation_id']}"
            if status_data["parent_conversation_id"]
            else ""
        ),
        "manifest_path": str(mpath),
        "contract_path": str(manifest.get("contract_path") or ""),
        "launched_at": str(manifest.get("launched_at") or ""),
        "meta_state": status_data["meta_state"],
        "overall_verdict": validation_data["overall_verdict"],
        "summary": {
            "total_sessions": status_data["total_sessions"],
            "total_workers": status_data["total_workers"],
            "parent_own_workers": len(parent_workers),
            "cumulative_subagents": status_data["total_workers"] + len(parent_workers),
            "total_board_messages": total_board_messages,
            "passed_slices": validation_data["passed_count"],
            "failed_slices": validation_data["failed_count"],
            "rework_rounds_total": status_data["rework_rounds_total"],
            "archived_count": status_data["archived_count"],
            "screenshots_total": len(all_screenshots),
            "state_counts": status_data["state_counts"],
        },
        "hierarchy": {
            "meta_session": parent_cid_for_tree,
            "parent_own_workers_count": len(parent_workers),
            "parent_own_workers": parent_workers,
            "child_session_count": status_data["total_sessions"],
            "archived_session_count": status_data["archived_count"],
            "total_child_workers": status_data["total_workers"],
            "cumulative_subagents": status_data["total_workers"] + len(parent_workers),
            "total_board_messages": total_board_messages,
            "slices": [
                {
                    "slice": sd["slice"],
                    "conversation_id": sd["conversation_id"],
                    "state": sd["state"],
                    "worker_count": sd["worker_count"],
                    "workers": sd["workers"],
                    "board_messages": sd["board_messages"],
                }
                for sd in slice_details
            ],
        },
        "report_md": str(md_path),
        "report_json": str(json_path),
        "slices": slice_details,
        "screenshots": all_screenshots,
    }

    # Build Markdown Layer-4 Report
    parent_cid = status_data["parent_conversation_id"]
    parent_link = f"[{parent_cid[:8]}](conversation://{parent_cid})" if parent_cid else "N/A"
    contract_p = str(manifest.get("contract_path") or "")
    contract_link = f"[{Path(contract_p).name}](file://{contract_p})" if contract_p else "N/A"

    md_lines: List[str] = [
        f"# SuperSwarm SSS v2 Campaign Report — `{report_obj['title']}`",
        "",
        f"- **Fleet ID:** `{report_obj['fleet_id']}` (`{report_obj['group_id']}`)",
        f"- **Meta-Coordinator:** {parent_link} ({status_data['meta_badge']})",
        f"- **Contract:** {contract_link}",
        f"- **Manifest:** [{mpath.name}](file://{mpath})",
        f"- **Overall Layer-3 Verdict:** **{report_obj['overall_verdict']}** ({validation_data['passed_count']}/{status_data['total_sessions']} slices PASS)",
        f"- **Total Workers:** `{status_data['total_workers']}` | **Rework Rounds:** `{status_data['rework_rounds_total']}` | **Archived:** `{status_data['archived_count']}` | **Screenshots:** `{len(all_screenshots)}`",
        f"- **Generated At:** `{now}`",
        "",
        "## 0. Meta-Session Hierarchy & Sub-Agent Census",
        "",
        f"- **Layer 0 (Meta-Session):** {parent_link} — `{len(parent_workers)}` coordinator-level sub-agent(s)",
        f"- **Layer 1 (Child Sessions):** `{status_data['total_sessions']}` session(s) (`{status_data['archived_count']}` archived into 📦, sidebar net clutter `+{status_data['total_sessions'] - status_data['archived_count']}`)",
        f"- **Layer 2 (Sub-Agents):** `{status_data['total_workers']}` child sub-agent(s) + `{len(parent_workers)}` meta sub-agent(s) = **`{status_data['total_workers'] + len(parent_workers)}` cumulative sub-agents** | `{total_board_messages}` child board message(s)",
        "",
        "```text",
        f"Meta-Session {parent_cid[:8] if parent_cid else 'N/A'} ({len(parent_workers)} own sub-agents)",
    ]
    for idx_sd, sd in enumerate(slice_details):
        branch = "└──" if idx_sd == len(slice_details) - 1 else "├──"
        worker_names = ", ".join(str(w) for w in (sd.get("workers") or [])) or "(none)"
        md_lines.append(
            f"{branch} {sd['badge']} {sd['slice']} [{sd['conversation_id'][:8]}] "
            f"({sd['worker_count']} sub-agents, {sd['board_messages']} msgs): {worker_names}"
        )
    md_lines.extend([
        "```",
        "",
        "## 1. Slice Status & Layer-3 Gate Matrix",
        "",
        "| Slice | State | Round | Conversation | Files | Boundary | Tests | UI-KB | DELIVERY.md | Workers |",
        "| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    for sd in slice_details:
        gates = (sd.get("validation") or {}).get("gates") or {}
        g_files = "PASS" if (gates.get("files_exist") or {}).get("ok") else "FAIL"
        g_bound = "PASS" if (gates.get("boundary_clean") or {}).get("ok") else "FAIL"
        g_tests = "PASS" if (gates.get("tests_passed") or {}).get("ok") else "FAIL"
        g_uikb = "PASS" if (gates.get("ui_kb_ok") or {}).get("ok") else "FAIL"
        g_deliv = "YES" if sd["delivery_md_exists"] else "MISSING"
        conv_md = f"[{sd['conversation_id'][:8]}]({sd['conversation_uri']})"
        md_lines.append(
            f"| `{sd['slice']}` | {sd['badge']} `{sd['state']}` | R{sd['round']} | {conv_md} | "
            f"{g_files} | {g_bound} | {g_tests} | {g_uikb} | {g_deliv} | {sd['worker_count']} |"
        )

    md_lines.extend(["", "## 2. Per-Slice Deliverables & Iteration Lineage", ""])
    for sd in slice_details:
        md_lines.append(f"### `{sd['slice']}` — {sd['sidebar_title']}")
        md_lines.append(f"- **Conversation:** [{sd['conversation_id']}]({sd['conversation_uri']})")
        md_lines.append(f"- **Handoff Receipt ({sd['handoff_schema']}):** [{Path(sd['handoff_path']).name}]({sd['handoff_file_uri']})")
        if sd["delivery_md_exists"]:
            md_lines.append(f"- **Delivery Card:** [DELIVERY.md](file://{sd['delivery_md_path']}) — {sd['delivery_excerpt']}")
        else:
            md_lines.append(f"- **Delivery Card:** _(missing: `{sd['delivery_md_path']}`)_")
        if sd["tests_command"]:
            md_lines.append(f"- **Test Command:** `{sd['tests_command']}`")
        if sd["test_summary"]:
            md_lines.append(f"- **Test Summary:** {sd['test_summary'][:360]}")
        if sd["last_board_line"]:
            md_lines.append(f"- **Last Board Post:** `{sd['last_board_line']}`")

        val_failures = (sd.get("validation") or {}).get("failures") or []
        if val_failures:
            md_lines.append("- **Gate Failures:**")
            for fl in val_failures:
                md_lines.append(f"  - ❌ {fl}")

        if sd["files_created"]:
            md_lines.append(f"- **Files Created ({len(sd['files_created'])}):** " + ", ".join(
                f"[{Path(f).name}](file://{f})" for f in sd["files_created"]
            ))

        if sd["history"] or sd["handoff_backups"] or sd["rework_files"]:
            md_lines.append("- **Round / Rework Lineage:**")
            for b in sd["handoff_backups"]:
                md_lines.append(f"  - Backup: [{Path(b).name}](file://{b})")
            for rf in sd["rework_files"]:
                md_lines.append(f"  - Directive: [{Path(rf).name}](file://{rf})")
            for h in sd["history"]:
                if isinstance(h, dict):
                    kind_s = h.get("kind") or h.get("verdict") or "event"
                    rnd_s = h.get("round", "?")
                    rsn = h.get("reason") or h.get("summary") or ""
                    cid_ref = h.get("previous_conversation_id") or h.get("session_id") or h.get("conversation_id") or ""
                    cid_md = f" ([{str(cid_ref)[:8]}](conversation://{cid_ref}))" if cid_ref else ""
                    md_lines.append(f"  - `R{rnd_s}` `{kind_s}`{cid_md}: {rsn}")
        md_lines.append("")

    md_lines.extend(["## 3. Verification Screenshots", ""])
    if all_screenshots:
        for sc in all_screenshots:
            mark = "✅" if sc["exists"] else "⚠️ missing"
            md_lines.append(f"- `{sc['slice']}` · [{sc['name']}]({sc['file_uri']}) ({mark})")
    else:
        md_lines.append("- _(No screenshots registered in HANDOFF receipts)_")
    md_lines.append("")

    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    _atomic_write_json(json_path, report_obj)

    # Update registry if fleet is registered (or register it cleanly)
    rpath = registry_path if registry_path is not None else get_registry_path()
    reg = load_fleets_registry(rpath)
    if any(isinstance(f, dict) and f.get("fleet_id") == report_obj["fleet_id"] for f in reg.get("fleets", [])):
        register_fleet_manifest(
            mpath,
            manifest=manifest,
            registry_path=rpath,
            report_md=str(md_path),
            report_json=str(json_path),
        )

    return report_obj


# ---------------------------------------------------------------------------
# CLI Command Handlers
# ---------------------------------------------------------------------------

def cmd_launch(args: argparse.Namespace) -> int:
    res = launch_fleet(
        spec_path=Path(args.spec),
        initiator=getattr(args, "initiator", None),
        manifest_path=Path(args.manifest),
        registry_path=Path(args.registry) if args.registry else None,
        sync_meta=bool(args.sync_meta),
        dry_run=bool(args.dry_run),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_widget(args: argparse.Namespace) -> int:
    """Read a compact heartbeat without making native control calls."""
    path = Path(args.manifest)
    beat = get_fleet_status(path, offline=True)["heartbeat"]
    connected = None if args.offline else _link_panel(path, beat)
    print(feedback.compact(beat, connected))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    res = get_fleet_status(
        manifest_path=Path(args.manifest),
        sync_sidebar=bool(args.sync_sidebar),
        include_meta=bool(args.include_meta),
        offline=bool(args.offline),
        dry_run=bool(args.dry_run),
        save_manifest=bool(args.save_manifest or args.sync_sidebar),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_sync_sidebar(args: argparse.Namespace) -> int:
    res = sync_sidebar_states(
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        forced_state=args.state,
        round_override=args.round,
        include_meta=bool(args.include_meta),
        offline=bool(args.offline),
        dry_run=bool(args.dry_run),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    res = validate_fleet(
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        extra_off_limits=list(args.off_limits or []),
        require_delivery_md=bool(args.require_delivery_md),
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res["overall_verdict"] != "PASS" and not args.no_exit_nonzero:
        return 1
    return 0


def cmd_rework(args: argparse.Namespace) -> int:
    res = _run_slice_transition(
        kind="rework",
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        reason_or_task=args.reason,
        instruction=args.instruction or "",
        must_pass=list(args.must_pass or []),
        channel=args.channel,
        max_rounds_override=args.max_rounds,
        model_override=args.model,
        keep_old_open=bool(args.keep_old_open),
        dry_run=bool(args.dry_run),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if res.get("circuit_breaker_tripped"):
        return 2
    return 0


def cmd_reassign(args: argparse.Namespace) -> int:
    res = _run_slice_transition(
        kind="reassign",
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        reason_or_task=args.task,
        instruction=args.instruction or "",
        must_pass=list(args.must_pass or []),
        channel=args.channel,
        new_title=args.new_title,
        model_override=args.model,
        keep_old_open=bool(args.keep_old_open),
        dry_run=bool(args.dry_run),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_handoff_spawn(args: argparse.Namespace) -> int:
    target_slice = args.slice or args.from_slice
    if not target_slice:
        raise SystemExit("handoff-spawn requires --slice <id> (or --from-slice <id>)")
    res = _run_slice_transition(
        kind="handoff-spawn",
        manifest_path=Path(args.manifest),
        slice_id=target_slice,
        reason_or_task=args.task,
        instruction=args.instruction or args.reason or "",
        must_pass=list(args.must_pass or []),
        channel="handoff-spawn",
        new_title=args.new_title,
        new_slice=args.new_slice,
        model_override=args.model,
        keep_old_open=bool(args.keep_old_open),
        dry_run=bool(args.dry_run),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_accept(args: argparse.Namespace) -> int:
    res = accept_slices(
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        skip_validate=bool(args.skip_validate),
        sync_meta=bool(args.sync_meta),
        auto_archive=not bool(args.keep_visible),
        dry_run=bool(args.dry_run),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["status"] == "accepted" else 1


def cmd_archive(args: argparse.Namespace) -> int:
    res = archive_slices(
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        force=bool(args.force),
        include_meta=bool(args.include_meta),
        sync_meta=bool(args.sync_meta),
        dry_run=bool(args.dry_run),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_unarchive(args: argparse.Namespace) -> int:
    res = unarchive_slices(
        manifest_path=Path(args.manifest),
        slice_id=args.slice,
        restore_state=args.restore_state,
        dry_run=bool(args.dry_run),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    res = generate_fleet_report(
        manifest_path=Path(args.manifest),
        out_md=Path(args.out_md) if args.out_md else None,
        out_json=Path(args.out_json) if args.out_json else None,
        offline=bool(args.offline),
        registry_path=Path(args.registry) if args.registry else None,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_register(args: argparse.Namespace) -> int:
    mpath = Path(args.manifest).resolve()
    manifest = _load_json(mpath)
    before = json.dumps(manifest, sort_keys=True)
    if args.title:
        manifest["title"] = args.title
    if args.initiator:
        manifest["initiator"] = args.initiator
    if args.artifact:
        artifact = feedback._artifact(args.artifact, Path.cwd())
        if artifact is None:
            raise ValueError("Expected a local, non-sensitive artifact file")
        manifest["latest_artifact"] = str(artifact.resolve())
    for task in getattr(args, "worker_task", None) or []:
        parts = task.split(":", 2)
        if len(parts) != 3 or not feedback.public_tasks({parts[1]: parts[2]}):
            raise ValueError("Expected SLICE:WORKER:TITLE, a short public task label without paths or secrets")
        sid, name, title = parts
        session = _find_slice(manifest, sid)
        current_round = session.get("round", 1)
        if session.get("worker_tasks_round", 1) != current_round:
            session["worker_tasks"] = {}
        session["worker_tasks_round"] = current_round
        session.setdefault("worker_tasks", {})[name] = feedback.public_task(title)
    for record in args.auto_cleaned:
        sid, name, seq = record.split(":")
        session = _find_slice(manifest, sid)
        receipt = feedback.cleanup_receipt(session, name, int(seq), get_brain_root())
        existing = session.setdefault("cleanup_receipts", [])
        if not any(r.get("worker_id") == receipt["worker_id"] for r in existing):
            existing.append(receipt)
    if not args.dry_run and before != json.dumps(manifest, sort_keys=True):
        if before != json.dumps(_load_json(mpath), sort_keys=True):
            raise ValueError("Manifest changed during registration. Reload before retrying.")
        _atomic_write_json(mpath, manifest)
    res = register_fleet_manifest(
        manifest_path=mpath, manifest=manifest, dry_run=args.dry_run,
        registry_path=Path(args.registry) if args.registry else None,
        title_override=args.title,
        contract_override=args.contract,
        workspace_root_override=args.workspace_root,
        status_override=args.status,
    )
    if args.sync_group:
        res["sidebar_sync"] = get_fleet_status(
            manifest_path=mpath,
            sync_sidebar=True,
            include_meta=bool(args.include_meta),
            offline=False,
            dry_run=bool(args.dry_run),
            save_manifest=False,
        ).get("sidebar_sync")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_finalize(args: argparse.Namespace) -> int:
    """Plan B default: accepts validated slices and auto-archives child sessions (📦) unless --keep-visible."""
    do_archive = not bool(args.keep_visible)
    acc = accept_slices(
        manifest_path=Path(args.manifest),
        skip_validate=bool(args.force),
        sync_meta=bool(args.sync_meta),
        auto_archive=do_archive,
        dry_run=bool(args.dry_run),
    )
    print(json.dumps({"accept": acc}, ensure_ascii=False, indent=2))
    return 0 if acc["status"] == "accepted" else 1


# ---------------------------------------------------------------------------
# CLI Argument Parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="swarm_fleet.py",
        description=(
            "SuperSwarm SSS v2 Multi-Session Fleet Controller — "
            "7-state sidebar lifecycle, Layer-3 validation gate, dual-channel rework/handoff-spawn, "
            "two-stage archival, Layer-4 reporting & global fleet registry."
        ),
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # launch
    p_l = sub.add_parser("launch", help="Launch parallel /superswarm child sessions with 3-lock bootstrap + off-limits SHA-256 baseline")
    p_l.add_argument("--initiator", choices=feedback.HOSTS, help="Launching host (default: launch spec or environment)")
    p_l.add_argument("--spec", required=True, help="Fleet launch spec JSON")
    p_l.add_argument("--manifest", required=True, help="Output fleet_manifest.json path")
    p_l.add_argument("--registry", help="Override global fleets.json registry path")
    p_l.add_argument("--sync-meta", action="store_true", help="Also annotate parent meta-coordinator with 🔄 🏁 + group")
    p_l.add_argument("--dry-run", action="store_true", help="Preview launch payloads without RPC or file writes")
    p_l.set_defaults(func=cmd_launch)

    p_widget = sub.add_parser("widget", help="Print a compact fleet heartbeat")
    p_widget.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_widget.add_argument("--compact", action="store_true", required=True, help="Emit a concise text receipt")
    p_widget.add_argument("--offline", action="store_true", help="Do not contact the optional console")
    p_widget.set_defaults(func=cmd_widget)

    # status
    p_s = sub.add_parser("status", help="3-signal + 7-state fleet status across all child Swarms")
    p_s.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_s.add_argument("--sync-sidebar", action="store_true", help="Sync derived 7-state badges, pins, tags & conversationGroupId via UpdateConversation")
    p_s.add_argument("--include-meta", action="store_true", help="Also sync parent meta-coordinator with 🏁 badge when --sync-sidebar is set")
    p_s.add_argument("--offline", action="store_true", help="Skip ConversationService GetConversation RPC and derive from local brain + handoffs")
    p_s.add_argument("--save-manifest", action="store_true", help="Persist derived slice states back to fleet_manifest.json")
    p_s.add_argument("--dry-run", action="store_true", help="With --sync-sidebar, preview annotations without calling UpdateConversation")
    p_s.set_defaults(func=cmd_status)

    # sync-sidebar
    p_sb = sub.add_parser("sync-sidebar", help="Synchronize 7-state sidebar title badges, pinned/starred/archived, 4D tags & conversationGroupId")
    p_sb.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_sb.add_argument("--slice", help="Optional single slice ID to sync")
    p_sb.add_argument("--state", choices=list(STATE_ORDER), help="Optional explicit state to enforce")
    p_sb.add_argument("--round", type=int, help="Optional round number for 🔁 R<n> badge")
    p_sb.add_argument("--include-meta", action="store_true", help="Also sync parent meta-coordinator with 🏁 badge")
    p_sb.add_argument("--offline", action="store_true", help="Skip GetConversation when auto-deriving states")
    p_sb.add_argument("--dry-run", action="store_true", help="Preview UpdateConversation payloads without mutating")
    p_sb.set_defaults(func=cmd_sync_sidebar)

    # validate
    p_v = sub.add_parser("validate", help="Layer-3 automated reject-on-fail gate (files_created + off_limits SHA-256 + tests_passed + ui_kb_exit_code)")
    p_v.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_v.add_argument("--slice", help="Validate a single slice (default: all slices)")
    p_v.add_argument("--off-limits", action="append", default=[], help="Additional off-limits paths to guard (repeatable)")
    p_v.add_argument("--require-delivery-md", action="store_true", help="Fail validation if Layer-2 DELIVERY.md is missing")
    p_v.add_argument("--no-exit-nonzero", action="store_true", help="Always exit 0 even when overall_verdict is FAIL")
    p_v.set_defaults(func=cmd_validate)

    # rework
    p_rw = sub.add_parser("rework", help="Trigger structured rework round (backup HANDOFF.R<n>, write REWORK_R<n+1>.md, 3-round ⚠️ circuit breaker, dual-channel wake)")
    p_rw.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_rw.add_argument("--slice", required=True, help="Slice ID to rework")
    p_rw.add_argument("--reason", required=True, help="Concise rework reason")
    p_rw.add_argument("--instruction", default="", help="Detailed fix instructions / new assertions")
    p_rw.add_argument("--must-pass", action="append", default=[], help="Required verification command (repeatable)")
    p_rw.add_argument("--channel", choices=["auto", "cli-resume", "handoff-spawn", "in-place-only"], default="auto")
    p_rw.add_argument("--max-rounds", type=int, help="Override max_rework_rounds circuit breaker (default 3)")
    p_rw.add_argument("--model", help="Override model for handoff-spawn")
    p_rw.add_argument("--keep-old-open", action="store_true", help="Do not auto-archive superseded round conversation")
    p_rw.add_argument("--registry", help="Override global fleets.json registry path")
    p_rw.add_argument("--dry-run", action="store_true", help="Preview rework plan without mutating files or calling RPC/CLI")
    p_rw.set_defaults(func=cmd_rework)

    # reassign
    p_ra = sub.add_parser("reassign", help="Reuse an existing slice branch for a new incremental task (writes REASSIGN_R<n+1>.md)")
    p_ra.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_ra.add_argument("--slice", required=True, help="Slice ID to reassign")
    p_ra.add_argument("--task", required=True, help="New task objective")
    p_ra.add_argument("--new-title", help="Optional updated base title")
    p_ra.add_argument("--instruction", default="", help="Detailed implementation instructions")
    p_ra.add_argument("--must-pass", action="append", default=[], help="Required verification command (repeatable)")
    p_ra.add_argument("--channel", choices=["auto", "cli-resume", "handoff-spawn", "in-place-only"], default="auto")
    p_ra.add_argument("--model", help="Override model for handoff-spawn")
    p_ra.add_argument("--keep-old-open", action="store_true", help="Do not auto-archive previous round conversation")
    p_ra.add_argument("--registry", help="Override global fleets.json registry path")
    p_ra.add_argument("--dry-run", action="store_true", help="Preview reassign plan without mutating")
    p_ra.set_defaults(func=cmd_reassign)

    # handoff-spawn
    p_hs = sub.add_parser("handoff-spawn", help="Channel B shift handover: pack CONTRACT + HANDOFF.R<n> + DELIVERY.md into a fresh CreateConversation and archive old round (📦)")
    p_hs.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_hs.add_argument("--slice", help="Source slice ID")
    p_hs.add_argument("--from-slice", dest="from_slice", help="Alias for --slice")
    p_hs.add_argument("--task", required=True, help="Continuation or new task description")
    p_hs.add_argument("--reason", default="", help="Optional handover reason")
    p_hs.add_argument("--instruction", default="", help="Detailed continuation instructions")
    p_hs.add_argument("--must-pass", action="append", default=[], help="Required verification command (repeatable)")
    p_hs.add_argument("--new-slice", help="Optional new sibling slice ID (keeps source slice untouched)")
    p_hs.add_argument("--new-title", help="Optional new base title")
    p_hs.add_argument("--model", help="Override model for spawned conversation")
    p_hs.add_argument("--keep-old-open", action="store_true", help="Do not auto-archive previous round conversation")
    p_hs.add_argument("--registry", help="Override global fleets.json registry path")
    p_hs.add_argument("--dry-run", action="store_true", help="Preview handoff-spawn plan without mutating")
    p_hs.set_defaults(func=cmd_handoff_spawn)

    # accept
    p_ac = sub.add_parser("accept", help="Plan B default sign-off: validates and immediately auto-archives child slice(s) to 📦 (keeps only meta ✅ 🏁 visible; pass --keep-visible for ✅ cooling)")
    p_ac.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_ac.add_argument("--slice", help="Accept a single slice (default: all slices)")
    p_ac.add_argument("--skip-validate", action="store_true", help="Skip Layer-3 validate gate before accepting")
    p_ac.add_argument("--sync-meta", action="store_true", help="Also flip meta-coordinator to ✅ 🏁 (kept visible) when all slices are done")
    p_ac.add_argument("--keep-visible", action="store_true", help="Opt out of instant auto-archive and keep slice(s) visible as ✅ in sidebar")
    p_ac.add_argument("--registry", help="Override global fleets.json registry path")
    p_ac.add_argument("--dry-run", action="store_true", help="Preview accept annotations without mutating")
    p_ac.set_defaults(func=cmd_accept)

    # archive
    p_ar = sub.add_parser("archive", help="Stage-2 cold archival: flip ✅ child sessions to 📦 + archived=true (never deletes; keeps meta-coordinator visible)")
    p_ar.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_ar.add_argument("--slice", help="Archive a single slice (default: batch-archive all ✅ done slices)")
    p_ar.add_argument("--force", action="store_true", help="Allow archiving slices even if not yet in done state")
    p_ar.add_argument("--include-meta", action="store_true", help="Also archive parent meta-coordinator (off by default)")
    p_ar.add_argument("--sync-meta", action="store_true", help="Keep parent meta-coordinator synced as ✅ 🏁")
    p_ar.add_argument("--registry", help="Override global fleets.json registry path")
    p_ar.add_argument("--dry-run", action="store_true", help="Preview archive annotations without mutating")
    p_ar.set_defaults(func=cmd_archive)

    # unarchive
    p_un = sub.add_parser("unarchive", help="Restore archived 📦 slice(s) back to visible sidebar state (default: ✅ done)")
    p_un.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_un.add_argument("--slice", help="Unarchive a single slice (default: all archived slices)")
    p_un.add_argument("--restore-state", choices=["done", "review", "running", "rework"], default="done")
    p_un.add_argument("--registry", help="Override global fleets.json registry path")
    p_un.add_argument("--dry-run", action="store_true", help="Preview unarchive annotations without mutating")
    p_un.set_defaults(func=cmd_unarchive)

    # report
    p_rp = sub.add_parser("report", help="Generate Layer-4 FLEET_REPORT.md + fleet_report.json campaign ledger")
    p_rp.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_rp.add_argument("--out-md", help="Output Markdown path (default: <manifest_dir>/FLEET_REPORT.md)")
    p_rp.add_argument("--out-json", help="Output JSON path (default: <manifest_dir>/fleet_report.json)")
    p_rp.add_argument("--offline", action="store_true", help="Skip ConversationService GetConversation RPC")
    p_rp.add_argument("--registry", help="Override global fleets.json registry path")
    p_rp.set_defaults(func=cmd_report)

    # register
    p_rg = sub.add_parser("register", help="Register an existing fleet_manifest.json into ~/.gemini/antigravity/superswarm/fleets.json")
    p_rg.add_argument("--manifest", required=True, help="Path to existing fleet_manifest.json")
    p_rg.add_argument("--registry", help="Override global fleets.json registry path")
    p_rg.add_argument("--initiator", choices=feedback.HOSTS, help="Explicitly attribute an existing fleet; never inferred on read")
    p_rg.add_argument("--artifact", help="Existing integrated deliverable to link from the heartbeat")
    p_rg.add_argument("--worker-task", action="append", default=[], metavar="SLICE:WORKER:TITLE",
                      help="Bind a short public task title to a worker name for the Codex card (repeatable)")
    p_rg.add_argument("--auto-cleaned", action="append", default=[], metavar="SLICE:WORKER:BOARD_SEQ",
                      help="Record an automatic cleanup after verifying native retirement and the coordinator receipt")
    p_rg.add_argument("--title", help="Human-friendly campaign title")
    p_rg.add_argument("--contract", help="Path to master CONTRACT.md")
    p_rg.add_argument("--workspace-root", help="Workspace root directory")
    p_rg.add_argument("--status", choices=list(STATE_ORDER), help="Optional explicit fleet status")
    p_rg.add_argument("--sync-group", action="store_true", help="Also backfill conversationGroupId + 4D tags onto live conversations")
    p_rg.add_argument("--include-meta", action="store_true", help="Include parent meta-coordinator when --sync-group is set")
    p_rg.add_argument("--dry-run", action="store_true", help="Preview --sync-group annotations without mutating")
    p_rg.set_defaults(func=cmd_register)

    # finalize (Plan B default: accept + instant auto-archive)
    p_f = sub.add_parser("finalize", help="Accept completed child sessions and immediately auto-archive them to 📦 (pass --keep-visible to leave ✅ in sidebar)")
    p_f.add_argument("--manifest", required=True, help="Path to fleet_manifest.json")
    p_f.add_argument("--archive", action="store_true", help="[default ON] Auto-archive completed child sessions to 📦")
    p_f.add_argument("--keep-visible", action="store_true", help="Keep accepted child sessions visible as ✅ instead of auto-archiving")
    p_f.add_argument("--force", action="store_true", help="Skip Layer-3 validation gate")
    p_f.add_argument("--sync-meta", action="store_true", help="Also sync parent meta-coordinator as ✅ 🏁 (kept visible)")
    p_f.add_argument("--dry-run", action="store_true", help="Preview without mutating")
    p_f.set_defaults(func=cmd_finalize)

    return p


def _panel_request(path: str, timeout: float) -> Optional[dict]:
    # Bypass proxy settings for this local-only channel, and never follow redirects.
    conn = http.client.HTTPConnection("127.0.0.1", feedback.DEFAULT_PORT, timeout=timeout)
    try:
        conn.request("GET", path)
        reply = conn.getresponse()
        if reply.status == 200:
            data = json.loads(reply.read(65536))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError, http.client.HTTPException):
        pass
    finally:
        conn.close()
    return None


def _link_panel(mpath: Path, beat: dict) -> Optional[bool]:
    """Wake the installed bridge only for a real, registered Codex fleet."""
    if (beat.get("initiator") != "codex" or os.getenv("SUPERSWARM_LIVE") == "0"
            or get_registry_path().resolve() != Path(DEFAULT_FLEETS_REGISTRY).resolve()):
        return None
    try:
        if not any(r.get("fleet_id") == beat["fleet_id"] and Path(r.get("manifest_path") or "").resolve() == mpath.resolve()
                   for r in load_fleets_registry().get("fleets", [])):
            return None
        health = _panel_request("/api/health", 0.6)
        if health is None:
            bridge = Path.home() / ".gemini" / "config" / "plugins" / "superswarm" / "server" / "fleet_http_bridge.py"
            if not bridge.is_file():
                bridge = Path(__file__).resolve().parent.parent / "plugin" / "server" / "fleet_http_bridge.py"
            if not bridge.is_file():
                return False
            env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "LC_ALL", "SUPERSWARM_CONSOLE_DIR",
                                              "SUPERSWARM_AGY_CLI_DIR") if k in os.environ}
            env["SUPERSWARM_BRIDGE_QUIET"] = "1"
            subprocess.Popen([sys.executable, "-B", str(bridge), "serve", "--auto-snapshot"],
                             cwd=bridge.parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True, env=env)
            for _ in range(20):
                time.sleep(0.1)
                health = _panel_request("/api/health", 0.35)
                if health:
                    break
        if not health or health.get("service") != "superswarm-fleet-bridge" or not health.get("console"):
            return False
        result = _panel_request("/api/heartbeat?" + urllib.parse.urlencode({"fleet_id": beat["fleet_id"]}), 5)
        return bool(result and result.get("ok") and result.get("fleet_id") == beat["fleet_id"])
    except (OSError, ValueError, TypeError):
        return False


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    code = int(args.func(args))
    # Keep stdout machine-readable and never let unavailable feedback retry a successful action.
    advance = args.cmd in {"launch", "register", "accept", "rework", "reassign", "handoff-spawn",
                           "archive", "unarchive", "finalize", "report", "auto-heal", "sync-sidebar"}
    if args.cmd == "status":
        advance = args.save_manifest or args.sync_sidebar
    if (advance and code in (0, 2) and not getattr(args, "dry_run", False)
            and not getattr(args, "offline", False) and not getattr(args, "registry", None)
            and os.getenv("SUPERSWARM_LIVE") != "0"):
        try:
            mpath = Path(args.manifest)
            if _load_json(mpath).get("initiator") == "codex":
                beat = get_fleet_status(mpath, offline=True)["heartbeat"]
                print(feedback.compact(beat, _link_panel(mpath, beat)), file=sys.stderr)
        except Exception as exc:
            print("SuperSwarm feedback unavailable: " + type(exc).__name__, file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
