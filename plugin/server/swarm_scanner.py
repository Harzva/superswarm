"""Read-only zero-dependency scanner for Google Antigravity native Swarm sessions.

Reads local sessions from `~/.gemini/antigravity/brain/*/.system_generated/swarm/`
(overridable via `brain_root` argument or `SUPERSWARM_BRAIN_ROOT` env var) and
falls back to the bundled repository demo swarm (`examples/sample-swarm-turbo-11`)
when no local sessions exist or when explicitly requested.
"""

from __future__ import annotations

import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    import fleet_feedback as feedback
except ImportError:
    from . import fleet_feedback as feedback

try:
    import antigravity_adapter as _ag_adapter  # type: ignore[import-not-found]
except ImportError:
    try:
        from . import antigravity_adapter as _ag_adapter  # type: ignore[no-redef]
    except ImportError:
        _ag_adapter = None

MAX_SWIMLANE_MESSAGES = 80
MAX_EXCERPT_LEN = 260
MAX_MEMBER_EXCERPT_LEN = 160
MAX_DETAIL_BYTES = 900_000  # stay well under 1 MiB

# Secret & private path sanitizers
RE_SECRET = re.compile(
    r"\b(ghp_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9\-_]{10,}|AIza[A-Za-z0-9\-_]{10,})\b"
)
RE_ABS_PATH = re.compile(
    r"(/Users/[^\s\"'`,;)]+|/home/[^\s\"'`,;)]+|/Volumes/[^\s\"'`,;)]+|[A-Za-z]:\\[^\s\"'`,;)]+)"
)

# Board message signal regexes
RE_MENTION = re.compile(r"(?<![\w.])@([a-zA-Z0-9][a-zA-Z0-9_-]*)")
RE_MENTION_ALL = re.compile(r"(?<!\w)@all\b")
RE_MENTION_CHANNEL = re.compile(r"@#([a-zA-Z0-9_-]+)")
RE_SEQ_CITE = re.compile(r"(?<!\w)#(\d+)\b")
RE_DONE = re.compile(r"\[done\]", re.IGNORECASE)
RE_STALL = re.compile(r"\[stall\]", re.IGNORECASE)
RE_QUOTA = re.compile(r"\[quota\]", re.IGNORECASE)
RE_SCREENSHOT = re.compile(r"(?:Screenshot:|!\[[^\]]*\]\([^)]+\)|\.(?:png|jpg|jpeg|webp)\b)", re.IGNORECASE)
RE_REJECT = re.compile(
    r"\b(reject(?:ed|ion)?|bounce(?:d|s)?|fail(?:ed|ure)?|blocker|regression|must fix|needs? fix)\b",
    re.IGNORECASE,
)
RE_HOT_SWAP = re.compile(
    r"(?:action['\"]?\s*:\s*['\"]model['\"]|hot[- ]swap|switched\s+@?\S+\s+in-place)",
    re.IGNORECASE,
)
RE_SHARD_HINT = re.compile(r"\b(?:tasks\s*[:=]\s*\[|n\s*[:=]\s*[2-9])\b", re.IGNORECASE)
RE_SHARD_MEMBER = re.compile(r"-\d+$")
RE_FORK_HINT = re.compile(r"(?:\bfork\s*[:=]\s*['\"]?\w+|\bforked\s+from\b)", re.IGNORECASE)
RE_FILE_REF = re.compile(
    r"(?<![\w/.-])((?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]{1,8}"
    r"|[A-Za-z0-9_.-]+\.(?:py|js|ts|tsx|jsx|mjs|cjs|json|jsonl|md|html|css|svg|yaml|yml|toml|sh|rs|go|java|kt|swift|c|cpp|h|sql))\b"
)

MOVING_PHASES = {"working", "running", "active", "executing", "streaming", "in_progress"}
WAITING_PHASES = {"waiting", "parked", "idle", "sleeping", "paused"}
STUCK_PHASES = {"stuck", "error", "failed", "blocked", "stopped", "crashed", "timeout"}
NOT_STARTED_PHASES = {"", "unknown", "pending", "not_started", "queued", "init", "created"}

DEMO_DIR_CANDIDATES = (
    Path(__file__).resolve().parent.parent.parent / "examples" / "sample-swarm-turbo-11",
    Path(__file__).resolve().parent.parent / "examples" / "sample-swarm-turbo-11",
)


def _sanitize_text(text: str, max_len: Optional[int] = None) -> str:
    if not text:
        return ""
    cleaned = RE_SECRET.sub("<REDACTED_SECRET>", str(text))
    cleaned = RE_ABS_PATH.sub("<REDACTED_PATH>", cleaned)
    cleaned = " ".join(cleaned.split())
    if max_len is not None and len(cleaned) > max_len:
        return cleaned[: max(0, max_len - 1)].rstrip() + "…"
    return cleaned


def _extract_file_refs(text: str, limit: int = 8) -> List[str]:
    if not text:
        return []
    # Strip URLs and absolute private paths first so file refs stay relative/safe.
    stripped = re.sub(r"https?://\S+", " ", str(text))
    stripped = RE_ABS_PATH.sub(" ", stripped)
    refs: List[str] = []
    seen: Set[str] = set()
    for match in RE_FILE_REF.finditer(stripped):
        candidate = match.group(1).strip(".,;:()[]{}")
        if not candidate or candidate.startswith(".") or candidate in seen:
            continue
        if candidate.lower().endswith((".com", ".org", ".net", ".io", ".dev")):
            continue
        seen.add(candidate)
        refs.append(candidate)
        if len(refs) >= limit:
            break
    return refs


def _load_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def _load_board(path: Path) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = []
    if not path.exists():
        return messages
    try:
        with path.open("r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    messages.append(obj)
    except OSError:
        return messages
    messages.sort(key=lambda m: int(m.get("seq", 0) or 0))
    return messages


def _iso_from_ts(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_brain_root(brain_root: Optional[Any]) -> Path:
    if brain_root is not None and str(brain_root).strip():
        return Path(str(brain_root)).expanduser()
    env_root = os.environ.get("SUPERSWARM_BRAIN_ROOT", "").strip()
    if env_root:
        return Path(env_root).expanduser()
    return Path.home() / ".gemini" / "antigravity" / "brain"


def _find_demo_dirs() -> List[Path]:
    found: List[Path] = []
    seen: Set[str] = set()
    for cand in DEMO_DIR_CANDIDATES:
        if cand.is_dir() and (cand / "swarm.json").exists():
            resolved = str(cand.resolve())
            if resolved not in seen:
                seen.add(resolved)
                found.append(cand)
    return found


def _dir_mtime(swarm_dir: Path) -> float:
    latest = 0.0
    for name in ("board.jsonl", "members.json", "plan.json", "swarm.json"):
        p = swarm_dir / name
        try:
            st = p.stat()
            if st.st_mtime > latest:
                latest = st.st_mtime
        except OSError:
            continue
    if latest == 0.0:
        try:
            latest = swarm_dir.stat().st_mtime
        except OSError:
            latest = 0.0
    return latest


def _discover_local_swarms(brain_root: Path) -> List[Tuple[str, Path, float]]:
    if not brain_root.is_dir():
        return []
    entries: List[Tuple[str, Path, float]] = []
    try:
        children = sorted(brain_root.iterdir())
    except OSError:
        return []
    for child in children:
        if not child.is_dir():
            continue
        swarm_dir = child / ".system_generated" / "swarm"
        if not swarm_dir.is_dir():
            continue
        if not any((swarm_dir / fn).exists() for fn in ("swarm.json", "members.json", "board.jsonl")):
            continue
        entries.append((child.name, swarm_dir, _dir_mtime(swarm_dir)))
    entries.sort(key=lambda item: item[2], reverse=True)
    return entries


def _is_valid_plan(plan: Any) -> bool:
    if not isinstance(plan, dict):
        return False
    goal = plan.get("goal")
    tasks = plan.get("tasks")
    threads = plan.get("threads")
    return isinstance(goal, dict) and isinstance(tasks, dict) and bool(tasks) and isinstance(threads, list) and bool(threads)


def _extract_mentions(text: str, known_members: Set[str]) -> List[str]:
    found: List[str] = []
    seen: Set[str] = set()
    for match in RE_MENTION.finditer(text or ""):
        token = match.group(1)
        if token in seen:
            continue
        if token == "all" or token in known_members:
            seen.add(token)
            found.append(token)
    return found


def _parse_swarm_dir(
    session_id: str,
    swarm_dir: Path,
    is_demo: bool,
) -> Dict[str, Any]:
    swarm_meta = _load_json(swarm_dir / "swarm.json")
    if not isinstance(swarm_meta, dict):
        swarm_meta = {}
    members_raw = _load_json(swarm_dir / "members.json")
    if not isinstance(members_raw, dict):
        members_raw = {}
    plan = _load_json(swarm_dir / "plan.json")
    has_plan = _is_valid_plan(plan)
    messages = _load_board(swarm_dir / "board.jsonl")

    members_map = members_raw.get("members", {})
    if not isinstance(members_map, dict):
        members_map = {}

    title = _sanitize_text(str(members_raw.get("title") or swarm_meta.get("title") or session_id))
    mtime = _dir_mtime(swarm_dir)
    created_at = str(swarm_meta.get("created_at") or (messages[0].get("time") if messages else _iso_from_ts(mtime)))
    updated_at = str(messages[-1].get("time") if messages else _iso_from_ts(mtime))

    known_members: Set[str] = {str(k) for k in members_map.keys()}
    for m in messages:
        ag = str(m.get("agent") or "").strip()
        if ag:
            known_members.add(ag)

    # Track per-member message activity
    member_last_msg: Dict[str, Dict[str, Any]] = {}
    member_msg_count: Counter[str] = Counter()
    member_channels: Dict[str, str] = {}
    member_done_seq: Dict[str, int] = {}
    member_quota_seq: Dict[str, int] = {}
    member_nudged_seq: Dict[str, int] = {}
    coordinator_done_seq = 0
    latest_brief_seq = 0

    non_main_channels: Set[str] = set()
    seq_cited_msgs = 0
    normal_msgs = 0
    at_all_msgs = 0
    at_channel_count = 0
    directed_mentions_total = 0
    screenshot_hits = 0
    hot_swap_hits = 0
    shard_hint = False
    fork_hint = False
    monitor_nudges = 0
    verifier_rejections = 0
    distinct_models: Set[str] = set()
    model_mismatch = False
    share_ws_count = 0
    waiting_evidence = 0

    for m in messages:
        seq = int(m.get("seq", 0) or 0)
        agent = str(m.get("agent") or "unknown")
        txt = str(m.get("text") or "")
        ch = str(m.get("channel") or "main").strip() or "main"
        kind = str(m.get("kind") or "normal")

        member_msg_count[agent] += 1
        member_last_msg[agent] = m
        if ch != "main":
            non_main_channels.add(ch)
            member_channels[agent] = ch
        else:
            member_channels.setdefault(agent, "main")

        if kind == "brief":
            latest_brief_seq = max(latest_brief_seq, seq)
        else:
            normal_msgs += 1
            if RE_SEQ_CITE.search(txt):
                seq_cited_msgs += 1
        if RE_MENTION_ALL.search(txt):
            at_all_msgs += 1
        if RE_MENTION_CHANNEL.search(txt):
            at_channel_count += 1
        mentions = _extract_mentions(txt, known_members)
        for target in mentions:
            if target != "all" and target != agent:
                directed_mentions_total += 1
        if RE_SCREENSHOT.search(txt):
            screenshot_hits += 1
        if RE_HOT_SWAP.search(txt):
            hot_swap_hits += 1
        if RE_SHARD_HINT.search(txt):
            shard_hint = True
        if RE_FORK_HINT.search(txt):
            fork_hint = True

        if RE_DONE.search(txt):
            member_done_seq[agent] = seq
            if agent == "coordinator":
                coordinator_done_seq = max(coordinator_done_seq, seq)
        if RE_QUOTA.search(txt):
            member_quota_seq[agent] = seq
        if RE_STALL.search(txt) or agent == "monitor":
            if RE_STALL.search(txt) or (agent == "monitor" and mentions):
                monitor_nudges += 1
                for target in mentions:
                    if target != "all":
                        member_nudged_seq[target] = max(member_nudged_seq.get(target, 0), seq)
        if agent.startswith("verifier") and RE_REJECT.search(txt) and not RE_DONE.search(txt):
            verifier_rejections += 1

    coordinator_done = coordinator_done_seq > 0 and coordinator_done_seq >= latest_brief_seq

    # Classify members into 4 states + done
    state_counts = {
        "moving": 0,
        "waiting": 0,
        "stuck": 0,
        "not_started": 0,
        "done": 0,
    }
    member_list: List[Dict[str, Any]] = []
    member_state_map: Dict[str, str] = {}
    stuck_reasons: Dict[str, Tuple[str, str]] = {}  # member -> (action, reason)

    for name, raw_info in members_map.items():
        if not isinstance(raw_info, dict):
            continue
        role = str(raw_info.get("role") or name)
        phase = str(raw_info.get("phase") or "unknown").lower()
        ws_mode = str(raw_info.get("workspace_mode") or "inherit")
        killed = bool(raw_info.get("killed", False))
        desired_model = str(raw_info.get("desired_model") or "")
        applied_model = str(raw_info.get("applied_model") or "")
        model = applied_model or str(raw_info.get("model") or desired_model or "")
        wait_since = int(raw_info.get("wait_since", 0) or 0)
        last_read_seq = int(raw_info.get("last_read_seq", 0) or 0)
        stall_nudged_seq = member_nudged_seq.get(name, 0)
        last_park_blocked_seq = int(raw_info.get("last_park_blocked_seq", 0) or 0)
        if raw_info.get("fork") or raw_info.get("forked_from"):
            fork_hint = True
        if RE_SHARD_MEMBER.search(name):
            shard_hint = True
        if model:
            distinct_models.add(model)
        if desired_model and applied_model and desired_model != applied_model:
            model_mismatch = True
        if ws_mode == "share":
            share_ws_count += 1
        if phase in WAITING_PHASES or wait_since > 0:
            waiting_evidence += 1

        last_msg = member_last_msg.get(name)
        last_seq = int(last_msg.get("seq", 0) or 0) if last_msg else 0
        last_excerpt = _sanitize_text(str(last_msg.get("text") or ""), MAX_MEMBER_EXCERPT_LEN) if last_msg else ""

        done_seq = member_done_seq.get(name, 0)
        quota_seq = member_quota_seq.get(name, 0)
        is_member_done = done_seq > 0 and done_seq >= quota_seq
        has_active_quota = quota_seq > 0 and quota_seq > done_seq and last_seq <= quota_seq
        has_park_block = last_park_blocked_seq > 0 and last_park_blocked_seq >= last_read_seq
        has_unanswered_nudge = stall_nudged_seq > 0 and last_seq < stall_nudged_seq
        has_model_drift = bool(desired_model and applied_model and desired_model != applied_model and phase not in MOVING_PHASES)

        if killed:
            bucket = "done"
        elif is_member_done:
            bucket = "done"
        elif has_active_quota:
            bucket = "stuck"
            stuck_reasons[name] = ("hot_swap_model", f"Posted [quota] at #{quota_seq} without resuming.")
        elif phase in STUCK_PHASES and not (coordinator_done and phase == "stopped"):
            bucket = "stuck"
            stuck_reasons[name] = ("nudge_worker", f"Reported phase '{phase}' without completion.")
        elif phase in MOVING_PHASES:
            bucket = "moving"
        elif has_park_block:
            bucket = "stuck"
            stuck_reasons[name] = ("nudge_worker", f"Park blocked at #{last_park_blocked_seq} (last read #{last_read_seq}).")
        elif has_model_drift:
            bucket = "stuck"
            stuck_reasons[name] = (
                "hot_swap_model",
                f"Model drift: desired '{desired_model}' != applied '{applied_model}'.",
            )
        elif has_unanswered_nudge:
            bucket = "stuck"
            stuck_reasons[name] = ("nudge_worker", f"Nudged at #{stall_nudged_seq} with no reply yet.")
        elif coordinator_done and phase in WAITING_PHASES:
            bucket = "done"
        elif phase in WAITING_PHASES or wait_since > 0 or last_seq > 0:
            bucket = "waiting"
        elif phase in NOT_STARTED_PHASES and last_seq == 0 and last_read_seq == 0:
            bucket = "not_started"
        else:
            bucket = "waiting"

        state_counts[bucket] += 1
        member_state_map[name] = bucket
        member_list.append({
            "name": name,
            "role": role,
            "phase": phase,
            "state_bucket": bucket,
            "model": model,
            "workspace_mode": ws_mode,
            "channel": member_channels.get(name, "main"),
            "killed": killed,
            "last_msg_excerpt": last_excerpt,
            "last_seq": last_seq,
        })

    # Threads merged from plan.json
    threads_out: List[Dict[str, Any]] = []
    if has_plan and isinstance(plan, dict):
        for raw_t in plan.get("threads", []):
            if not isinstance(raw_t, dict):
                continue
            t_tasks = [str(w) for w in raw_t.get("tasks", []) if isinstance(w, str)]
            t_counts = {"moving": 0, "waiting": 0, "stuck": 0, "not_started": 0, "done": 0, "total": len(t_tasks)}
            t_members: List[Dict[str, Any]] = []
            for w in t_tasks:
                b = member_state_map.get(w, "not_started")
                t_counts[b] += 1
                m_obj = next((x for x in member_list if x["name"] == w), None)
                t_members.append({
                    "name": w,
                    "role": m_obj["role"] if m_obj else w,
                    "state_bucket": b,
                    "phase": m_obj["phase"] if m_obj else "unknown",
                    "last_seq": m_obj["last_seq"] if m_obj else 0,
                })
            threads_out.append({
                "id": str(raw_t.get("id") or ""),
                "title": _sanitize_text(str(raw_t.get("title") or "")),
                "goal": _sanitize_text(str(raw_t.get("goal") or "")),
                "tasks": t_tasks,
                "counts": t_counts,
                "members": t_members,
            })

    # Exact 12-item capability live audit
    has_title = bool(str(members_raw.get("title") or swarm_meta.get("title") or "").strip())
    has_monitor = "monitor" in members_map or monitor_nudges > 0
    has_hot_swap = hot_swap_hits > 0 or len(distinct_models) > 1 or model_mismatch or any(member_quota_seq.values())
    has_channels = bool(non_main_channels) or at_channel_count > 0

    capabilities: List[Dict[str, Any]] = [
        {
            "id": 1,
            "key": "title",
            "title": "Swarm Title",
            "active": has_title,
            "evidence": f"Title set: {title}" if has_title else "No swarm title in members.json",
            "fix_prompt": "Set a concise swarm title with swarm{action:'title', title:'<Project Sprint>'}.",
        },
        {
            "id": 2,
            "key": "plan_json",
            "title": "Live plan.json",
            "active": has_plan,
            "evidence": f"{len(threads_out)} thread(s) mapped" if has_plan else "plan.json missing or incomplete",
            "fix_prompt": "Add a valid plan.json with goal (4-8 words), tasks map, and 1-6 thread groups.",
        },
        {
            "id": 3,
            "key": "screenshot_reel",
            "title": "Screenshot: UI Reel",
            "active": screenshot_hits > 0,
            "evidence": f"{screenshot_hits} screenshot/image ref(s)" if screenshot_hits else "No Screenshot: lines on board",
            "fix_prompt": "Have UI builders and verifiers post 'Screenshot: <path>' lines after visual checks.",
        },
        {
            "id": 4,
            "key": "swarm_wait",
            "title": "0-Token swarm_wait",
            "active": waiting_evidence > 0,
            "evidence": f"{waiting_evidence} member(s) parked/waiting" if waiting_evidence else "No waiting/parked members observed",
            "fix_prompt": "Instruct idle workers to park via swarm_wait(since=last_seq) instead of polling.",
        },
        {
            "id": 5,
            "key": "seq_citations",
            "title": "#seq Citations",
            "active": seq_cited_msgs > 0,
            "evidence": f"{seq_cited_msgs}/{normal_msgs} normal msgs cite #seq" if normal_msgs else "No normal board messages yet",
            "fix_prompt": "Reference prior board posts by #seq (e.g. #12) instead of re-quoting logs.",
        },
        {
            "id": 6,
            "key": "at_mention",
            "title": "@mention Doorbell",
            "active": directed_mentions_total > 0,
            "evidence": f"{directed_mentions_total} directed @mention(s)",
            "fix_prompt": "Use targeted @worker mentions for handoffs instead of unaddressed posts or @all.",
        },
        {
            "id": 7,
            "key": "channels",
            "title": "#channel Routing",
            "active": has_channels,
            "evidence": (
                f"Channels: {', '.join('#' + c for c in sorted(non_main_channels)) or 'cross-ref only'} ({at_channel_count} @# ref(s))"
                if has_channels
                else "Single main channel only"
            ),
            "fix_prompt": "Split large sprints into #core, #ui, #qa channels and cross-ping with @#channel.",
        },
        {
            "id": 8,
            "key": "workspace_share",
            "title": "workspace:share Isolation",
            "active": share_ws_count > 0,
            "evidence": f"{share_ws_count} worker(s) in workspace:share" if share_ws_count else "All workers share inherit workspace",
            "fix_prompt": "Spawn parallel code authors with workspace:'share' to avoid file conflicts.",
        },
        {
            "id": 9,
            "key": "tasks_sharding",
            "title": "tasks/n Sharding",
            "active": shard_hint,
            "evidence": "Sharded worker suffix or tasks/n detected" if shard_hint else "No tasks/n sharding detected",
            "fix_prompt": "Use swarm{action:'add', name:'slice', tasks:[...]} for repetitive parallel slices.",
        },
        {
            "id": 10,
            "key": "fork",
            "title": "fork() Context Branch",
            "active": fork_hint,
            "evidence": "Context fork metadata or mention detected" if fork_hint else "No fork() branching detected",
            "fix_prompt": "Pass fork:'<member>' when spawning a helper that needs prior conversation context.",
        },
        {
            "id": 11,
            "key": "model_hot_swap",
            "title": "Model Hot-Swap",
            "active": has_hot_swap,
            "evidence": (
                f"{len(distinct_models)} model(s), {hot_swap_hits} swap note(s)"
                if has_hot_swap
                else "Single uniform model (no hot-swap used)"
            ),
            "fix_prompt": "Use swarm{action:'model', name:'<worker>', model:'<fallback>'} instead of kill/add on quota hits.",
        },
        {
            "id": 12,
            "key": "monitor_recovery",
            "title": "Monitor + Stuck/Waiting",
            "active": has_monitor,
            "evidence": (
                f"Monitor active ({monitor_nudges} nudge(s))"
                if has_monitor
                else "No monitor member detected"
            ),
            "fix_prompt": "Add a stall monitor with swarm_monitor skill to detect and nudge stuck workers.",
        },
    ]
    cap_score = sum(1 for c in capabilities if c["active"])

    # Directed collaboration graph
    edge_counter: Counter[Tuple[str, str, str]] = Counter()
    total_directed_edges = 0
    peer_edges = 0
    for m in messages:
        src = str(m.get("agent") or "unknown")
        txt = str(m.get("text") or "")
        mentions = _extract_mentions(txt, known_members)
        is_stall_msg = bool(RE_STALL.search(txt)) or src == "monitor"
        is_reject_msg = src.startswith("verifier") and bool(RE_REJECT.search(txt)) and not bool(RE_DONE.search(txt))

        targets = [t for t in mentions if t != "all" and t != src]
        if not targets:
            continue
        for dst in targets:
            if is_stall_msg:
                kind = "monitor_nudge"
            elif is_reject_msg:
                kind = "verifier_reject"
            elif src == "coordinator":
                kind = "coord_to_worker"
            elif dst == "coordinator":
                kind = "worker_to_coord"
            else:
                kind = "peer_to_peer"
                peer_edges += 1
            edge_counter[(src, dst, kind)] += 1
            total_directed_edges += 1

    graph_nodes = [
        {
            "id": m["name"],
            "role": m["role"],
            "state_bucket": m["state_bucket"],
            "channel": m["channel"],
            "msg_count": member_msg_count.get(m["name"], 0),
            "workspace_mode": m["workspace_mode"],
        }
        for m in member_list
    ]
    graph_edges = [
        {"from": src, "to": dst, "count": cnt, "kind": kind}
        for (src, dst, kind), cnt in sorted(edge_counter.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    total_msgs = len(messages)
    graph_stats = {
        "peer_ratio": round(peer_edges / total_directed_edges, 3) if total_directed_edges else 0.0,
        "seq_cite_ratio": round(seq_cited_msgs / normal_msgs, 3) if normal_msgs else 0.0,
        "at_all_ratio": round(at_all_msgs / total_msgs, 3) if total_msgs else 0.0,
        "verifier_rejections": verifier_rejections,
        "monitor_nudges": monitor_nudges,
    }

    # Swimlane (last 80 messages, sanitized)
    swimlane: List[Dict[str, Any]] = []
    for m in messages[-MAX_SWIMLANE_MESSAGES:]:
        raw_txt = str(m.get("text") or "")
        swimlane.append({
            "seq": int(m.get("seq", 0) or 0),
            "time": str(m.get("time") or ""),
            "agent": str(m.get("agent") or "unknown"),
            "channel": str(m.get("channel") or "main").strip() or "main",
            "kind": str(m.get("kind") or "normal"),
            "mentions": _extract_mentions(raw_txt, known_members),
            "excerpt": _sanitize_text(raw_txt, MAX_EXCERPT_LEN),
            "file_refs": _extract_file_refs(raw_txt),
        })

    # Alerts with recommended first-aid action
    alerts: List[Dict[str, Any]] = []
    for name, (action, reason) in stuck_reasons.items():
        if action == "hot_swap_model":
            cmd = f"swarm{{action:'model', name:'{name}', model:'gemini-4-carbon-high'}}"
        else:
            cmd = f"post_message('@ {name} status check: please report blocker or resume from last #seq')"
        alerts.append({
            "member": name,
            "severity": "high",
            "state_bucket": "stuck",
            "action": action,
            "reason": reason,
            "command": cmd,
        })

    if not coordinator_done and "monitor" not in members_map:
        alerts.append({
            "member": "monitor",
            "severity": "medium",
            "state_bucket": "not_started",
            "action": "resume_monitor",
            "reason": "No stall monitor is active for this swarm.",
            "command": "swarm{action:'add', name:'monitor', brief:'Load swarm_monitor skill and break stalls.'}",
        })
    elif not coordinator_done and member_state_map.get("monitor") == "waiting" and state_counts["stuck"] > 0:
        alerts.append({
            "member": "monitor",
            "severity": "medium",
            "state_bucket": "waiting",
            "action": "resume_monitor",
            "reason": "Monitor is waiting while stuck worker(s) need attention.",
            "command": "post_message('@monitor Check stuck members and issue stall nudges.')",
        })

    if not has_plan:
        alerts.append({
            "member": "coordinator",
            "severity": "low",
            "state_bucket": member_state_map.get("coordinator", "waiting"),
            "action": "add_plan_json",
            "reason": "plan.json is missing; Overview threads cannot map live progress.",
            "command": "python3 superswarm.py compose --format json",
        })

    summary = {
        "id": session_id,
        "title": title,
        "updated_at": updated_at,
        "member_count": len(member_list),
        "active_count": state_counts["moving"],
        "waiting_count": state_counts["waiting"],
        "stuck_count": state_counts["stuck"],
        "done_count": state_counts["done"],
        "not_started_count": state_counts["not_started"],
        "msg_count": total_msgs,
        "cap_score": cap_score,
        "has_plan": has_plan,
        "is_demo": is_demo,
    }

    detail = {
        "meta": {
            "id": session_id,
            "title": title,
            "backend": str(swarm_meta.get("backend") or "local"),
            "created_at": created_at,
            "updated_at": updated_at,
            "is_demo": is_demo,
        },
        "states": {
            "moving": state_counts["moving"],
            "waiting": state_counts["waiting"],
            "stuck": state_counts["stuck"],
            "not_started": state_counts["not_started"],
            "done": state_counts["done"],
            "members": member_list,
        },
        "threads": threads_out,
        "capabilities": capabilities,
        "graph": {
            "nodes": graph_nodes,
            "edges": graph_edges,
            "stats": graph_stats,
        },
        "swimlane": swimlane,
        "alerts": alerts,
    }

    # Safety clamp so detail stays well under 1 MiB
    encoded = json.dumps(detail, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_DETAIL_BYTES:
        while detail["swimlane"] and len(json.dumps(detail, ensure_ascii=False).encode("utf-8")) > MAX_DETAIL_BYTES:
            detail["swimlane"].pop(0)

    return {"summary": summary, "detail": detail, "mtime": mtime}


def list_swarms(
    limit: int = 50,
    brain_root: Optional[Any] = None,
    include_demo: bool = True,
) -> List[Dict[str, Any]]:
    """Return swarm summary cards sorted by mtime descending."""
    resolved_root = _resolve_brain_root(brain_root)
    local_entries = _discover_local_swarms(resolved_root)

    records: List[Dict[str, Any]] = []
    for session_id, swarm_dir, mtime in local_entries:
        parsed = _parse_swarm_dir(session_id, swarm_dir, is_demo=False)
        parsed["mtime"] = mtime
        records.append(parsed)

    if not records and include_demo:
        for demo_dir in _find_demo_dirs():
            meta = _load_json(demo_dir / "swarm.json")
            demo_id = str(meta.get("swarm_id") if isinstance(meta, dict) and meta.get("swarm_id") else demo_dir.name)
            parsed = _parse_swarm_dir(demo_id, demo_dir, is_demo=True)
            records.append(parsed)

    records.sort(key=lambda r: float(r.get("mtime", 0.0)), reverse=True)
    capped_limit = max(1, int(limit)) if limit is not None else 50
    return [r["summary"] for r in records[:capped_limit]]


def get_swarm_detail(
    swarm_id: Optional[str] = None,
    brain_root: Optional[Any] = None,
) -> Dict[str, Any]:
    """Return normalized observability detail payload for a swarm session."""
    resolved_root = _resolve_brain_root(brain_root)
    local_entries = _discover_local_swarms(resolved_root)

    # Match requested swarm_id in local entries (by session dir name or swarm.json swarm_id)
    if swarm_id:
        for session_id, swarm_dir, _ in local_entries:
            if session_id == swarm_id:
                return _parse_swarm_dir(session_id, swarm_dir, is_demo=False)["detail"]
            meta = _load_json(swarm_dir / "swarm.json")
            if isinstance(meta, dict) and str(meta.get("swarm_id") or "") == swarm_id:
                return _parse_swarm_dir(session_id, swarm_dir, is_demo=False)["detail"]
        # Check demo dirs
        for demo_dir in _find_demo_dirs():
            meta = _load_json(demo_dir / "swarm.json")
            demo_id = str(meta.get("swarm_id") if isinstance(meta, dict) and meta.get("swarm_id") else demo_dir.name)
            if swarm_id in (demo_id, demo_dir.name):
                return _parse_swarm_dir(demo_id, demo_dir, is_demo=True)["detail"]
        raise FileNotFoundError(f"Swarm session not found: {swarm_id}")

    # Default: newest local swarm, or fallback demo
    if local_entries:
        session_id, swarm_dir, _ = local_entries[0]
        return _parse_swarm_dir(session_id, swarm_dir, is_demo=False)["detail"]

    demo_dirs = _find_demo_dirs()
    if demo_dirs:
        demo_dir = demo_dirs[0]
        meta = _load_json(demo_dir / "swarm.json")
        demo_id = str(meta.get("swarm_id") if isinstance(meta, dict) and meta.get("swarm_id") else demo_dir.name)
        return _parse_swarm_dir(demo_id, demo_dir, is_demo=True)["detail"]

    raise FileNotFoundError("No local swarm sessions found and no bundled demo available.")


# =============================================================================
# SuperSwarm SSS v2 Multi-Session Fleet Scanner
# =============================================================================

FLEET_SCHEMA = "superswarm.fleet.v2"
FLEET_SNAPSHOT_SCHEMA = "superswarm.fleet_snapshot.v2"
DEFAULT_FLEETS_REGISTRY = Path.home() / ".gemini" / "antigravity" / "superswarm" / "fleets.json"
DEFAULT_CLI_CONV_DIR = Path.home() / ".gemini" / "antigravity-cli" / "conversations"

FLEET_VALID_STATES = ("boot", "running", "rework", "blocked", "review", "done", "archived")
FLEET_STATE_ICONS: Dict[str, str] = {
    "boot": "⚡",
    "running": "🔄",
    "rework": "🔁",
    "blocked": "⚠️",
    "review": "🧪",
    "done": "✅",
    "archived": "📦",
}

RE_SLICE_SAFE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}$")
RE_REWORK_FILE = re.compile(r"^REWORK_R(\d+)\.md$", re.IGNORECASE)
RE_REASSIGN_FILE = re.compile(r"^REASSIGN_R(\d+)\.md$", re.IGNORECASE)
RE_HANDOFF_ROUND_FILE = re.compile(r"^HANDOFF\.R(\d+)\.json$", re.IGNORECASE)
RE_TITLE_PREFIX = re.compile(r"^(?:(?:📦|✅|🧪|⚠️|🔁(?:\s*R\d+)?|🔄|⚡|🐝|🏁|R\d+(?=\s|$))\s*)+")
RE_TITLE_REWORK_ROUND = re.compile(r"^(?:(?:📦|✅|🧪|⚠️|🔁|🔄|⚡|🐝|🏁)\s*)+R(\d+)(?=\s|$)", re.IGNORECASE)
RE_SLICE_BRACKET = re.compile(r"\[(S\d+/\d+[^\]]*)\]")
RE_CAMPAIGN_BRACKET = re.compile(r"^\[([^\]]+)\]")
RE_TESTS_RATIO = re.compile(
    r"(\d+\s*/\s*\d+)\s*(?:gates?\s*)?(?:tests?\s*)?pass(?:ed)?",
    re.IGNORECASE,
)
RE_UI_KB_EXIT = re.compile(r"ui-kb\s+audit[^.;\n]*?exit\s*[=:]?\s*(\d+)", re.IGNORECASE)


def _resolve_fleets_registry(fleets_registry: Optional[Any] = None) -> Path:
    if fleets_registry is not None and str(fleets_registry).strip():
        return Path(str(fleets_registry)).expanduser()
    env_reg = os.environ.get("SUPERSWARM_FLEETS_REGISTRY", "").strip()
    if env_reg:
        return Path(env_reg).expanduser()
    return DEFAULT_FLEETS_REGISTRY


def _resolve_cli_conv_dir(cli_conv_dir: Optional[Any] = None) -> Path:
    if cli_conv_dir is not None and str(cli_conv_dir).strip():
        return Path(str(cli_conv_dir)).expanduser()
    env_dir = os.environ.get("SUPERSWARM_CLI_CONV_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return DEFAULT_CLI_CONV_DIR


def _sanitize_secret_only(text: str, max_len: Optional[int] = None) -> str:
    if not text:
        return ""
    cleaned = RE_SECRET.sub("<REDACTED_SECRET>", str(text))
    cleaned = " ".join(cleaned.split())
    if max_len is not None and len(cleaned) > max_len:
        return cleaned[: max(0, max_len - 1)].rstrip() + "…"
    return cleaned


def _strip_state_prefixes(title: str) -> str:
    return RE_TITLE_PREFIX.sub("", str(title or "").strip()).strip()


def _detect_title_state(title: str) -> Tuple[Optional[str], Optional[int]]:
    text = str(title or "").strip()
    if not text:
        return (None, None)
    m_rw = RE_TITLE_REWORK_ROUND.match(text)
    rnd = int(m_rw.group(1)) if m_rw else None
    if text.startswith("📦"):
        return ("archived", rnd)
    if text.startswith("⚠️"):
        return ("blocked", rnd)
    if text.startswith("🔁"):
        return ("rework", rnd)
    if text.startswith("🧪"):
        return ("review", rnd)
    if text.startswith("✅"):
        return ("done", rnd)
    if text.startswith("🔄"):
        return ("running", rnd)
    if text.startswith("⚡"):
        return ("boot", rnd)
    return (None, rnd)


def _format_sidebar_title(title: str, state: str, round_num: int) -> str:
    base = _strip_state_prefixes(title)
    r = max(1, int(round_num or 1))
    if state == "rework":
        badge = f"🔁 R{r}"
    elif state == "done":
        badge = f"✅ 🐝 R{r}" if r >= 2 else "✅ 🐝"
    else:
        icon = FLEET_STATE_ICONS.get(state, "🔄")
        badge = f"{icon} R{r}" if r >= 2 else icon
    return f"{badge} {base}".strip() if base else badge


def _derive_slice_label(session_raw: Dict[str, Any], idx: int, total: int) -> str:
    explicit = str(session_raw.get("label") or "").strip()
    if explicit:
        return explicit
    title = str(session_raw.get("title") or "")
    m = RE_SLICE_BRACKET.search(title)
    if m:
        return m.group(1).strip()
    slice_id = str(session_raw.get("slice") or f"slice-{idx + 1}").strip()
    return f"S{idx + 1}/{max(1, total)} · {slice_id.title()}"


def _derive_fleet_title(manifest: Dict[str, Any]) -> str:
    for key in ("title", "name", "display_name"):
        val = str(manifest.get(key) or "").strip()
        if val:
            return _sanitize_secret_only(val, 120)
    sessions = manifest.get("sessions")
    if isinstance(sessions, list) and sessions:
        first_title = _strip_state_prefixes(str(sessions[0].get("title") or ""))
        m = RE_CAMPAIGN_BRACKET.match(first_title)
        if m:
            return _sanitize_secret_only(m.group(1).strip(), 80)
    return _sanitize_secret_only(str(manifest.get("fleet_tag") or manifest.get("fleet_id") or "SuperSwarm Fleet"), 80)


def _parse_members_entries(members_raw: Any) -> List[Tuple[str, Dict[str, Any]]]:
    """Parse members.json supporting both dict and list layouts cleanly."""
    if members_raw is None:
        return []
    container: Any = members_raw
    if isinstance(members_raw, dict) and "members" in members_raw:
        container = members_raw.get("members")

    entries: List[Tuple[str, Dict[str, Any]]] = []
    if isinstance(container, dict):
        for key, val in container.items():
            if not isinstance(val, dict):
                continue
            name = str(val.get("name") or key or "").strip()
            if name:
                entries.append((name, val))
    elif isinstance(container, list):
        for idx, val in enumerate(container):
            if not isinstance(val, dict):
                continue
            name = str(val.get("name") or val.get("id") or f"worker-{idx + 1}").strip()
            if name:
                entries.append((name, val))
    return entries


def _sha256_file(path: Path) -> Optional[str]:
    try:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _query_live_conversation(conv_id: str, timeout: float = 0.8) -> Optional[Dict[str, Any]]:
    """Best-effort live ConversationService GetConversation overlay (only when query_rpc=True)."""
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not ls_addr or not csrf or not conv_id:
        return None
    url = f"http://{ls_addr}/product.v1.ConversationService/GetConversation"
    req = urllib.request.Request(
        url,
        data=json.dumps({"conversationId": conv_id}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    conv = data.get("conversation") if isinstance(data.get("conversation"), dict) else data
    ann = conv.get("annotations") if isinstance(conv.get("annotations"), dict) else {}
    st = data.get("state") if isinstance(data.get("state"), dict) else {}
    return {
        "title": str(ann.get("title") or "").strip(),
        "pinned": ann.get("pinned") if isinstance(ann.get("pinned"), bool) else None,
        "starred": ann.get("starred") if isinstance(ann.get("starred"), bool) else None,
        "archived": ann.get("archived") if isinstance(ann.get("archived"), bool) else None,
        "tags": ann.get("tags") if isinstance(ann.get("tags"), list) else None,
        "conversation_group_id": str(
            ann.get("conversationGroupId") or conv.get("conversationGroupId") or ""
        ).strip(),
        "run_state": str(st.get("runState") or "").strip(),
    }


def _file_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _read_text_excerpt(path: Path, max_len: int = 360) -> str:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    lines = [ln.strip().lstrip("#").strip() for ln in raw.splitlines() if ln.strip()]
    joined = " · ".join(lines[:6])
    return _sanitize_text(joined, max_len)


def _extract_test_badge(tests_passed: bool, test_summary: str, handoff_exists: bool) -> str:
    if not handoff_exists:
        return "待运行"
    m = RE_TESTS_RATIO.search(test_summary or "")
    if m:
        ratio = m.group(1).replace(" ", "")
        return f"{ratio} {'PASS' if tests_passed else 'FAIL'}"
    return "PASS" if tests_passed else "FAIL"


def _evaluate_ui_kb(handoff: Dict[str, Any], handoff_exists: bool) -> Tuple[bool, Dict[str, Any]]:
    if not handoff_exists:
        return (False, {"status": "pending", "ok": False, "label": "待运行", "exit_code": None})

    raw_exit = handoff.get("ui_kb_exit_code")
    if isinstance(raw_exit, int) and not isinstance(raw_exit, bool):
        ok = raw_exit == 0
        return (
            ok,
            {
                "status": "pass" if ok else "fail",
                "ok": ok,
                "label": f"exit {raw_exit}",
                "exit_code": raw_exit,
            },
        )

    raw_passed = handoff.get("ui_kb_passed")
    if isinstance(raw_passed, bool):
        return (
            raw_passed,
            {
                "status": "pass" if raw_passed else "fail",
                "ok": raw_passed,
                "label": "exit 0" if raw_passed else "FAIL",
                "exit_code": 0 if raw_passed else 1,
            },
        )

    summary = str(handoff.get("test_summary") or "")
    matches = [int(x) for x in RE_UI_KB_EXIT.findall(summary)]
    if matches:
        ok = all(code == 0 for code in matches)
        code = 0 if ok else next(c for c in matches if c != 0)
        return (
            ok,
            {
                "status": "pass" if ok else "fail",
                "ok": ok,
                "label": f"exit {code}",
                "exit_code": code,
            },
        )

    has_ui = bool(str(handoff.get("ui_preview_html") or "").strip()) or bool(handoff.get("screenshots"))
    if not has_ui:
        return (True, {"status": "na", "ok": True, "label": "N/A", "exit_code": None})

    return (False, {"status": "pending", "ok": False, "label": "待复验", "exit_code": None})


def _check_boundary_clean(
    handoff: Dict[str, Any],
    handoff_exists: bool,
    manifest: Dict[str, Any],
    session_raw: Dict[str, Any],
) -> Tuple[bool, List[str], List[str]]:
    """Verify files_created exist and off-limits files/hashes are untouched."""
    files_created = [
        str(p).strip()
        for p in (handoff.get("files_created") or [])
        if isinstance(p, str) and p.strip()
    ]
    files_missing: List[str] = []
    for fpath in files_created:
        if not Path(fpath).expanduser().exists():
            files_missing.append(fpath)

    violated: List[str] = []
    if handoff_exists and handoff.get("off_limits_clean") is False:
        violated.append("off_limits_clean=false")

    off_limits_patterns: List[str] = []
    for src in (manifest.get("off_limits"), session_raw.get("off_limits")):
        if isinstance(src, list):
            for item in src:
                if isinstance(item, str) and item.strip():
                    off_limits_patterns.append(item.strip())

    for fpath in files_created:
        for pat in off_limits_patterns:
            if fnmatch.fnmatch(fpath, pat) or fpath == pat or fpath.startswith(pat.rstrip("*") + "/"):
                if fpath not in violated:
                    violated.append(fpath)

    sha_baselines: Dict[str, str] = {}
    for src in (manifest.get("off_limits_sha256"), session_raw.get("off_limits_sha256")):
        if isinstance(src, dict):
            for k, v in src.items():
                if isinstance(k, str) and isinstance(v, str) and v.strip():
                    sha_baselines[k] = v.strip().lower()

    for fpath, expected in sha_baselines.items():
        actual = _sha256_file(Path(fpath).expanduser())
        if actual is None or actual.lower() != expected:
            if fpath not in violated:
                violated.append(fpath)

    boundary_clean = len(violated) == 0
    return (boundary_clean, files_missing, violated)


def _scan_fleet_session(
    fleet_id: str,
    manifest: Dict[str, Any],
    session_raw: Dict[str, Any],
    idx: int,
    total_sessions: int,
    brain_root: Path,
    cli_conv_dir: Path,
    query_rpc: bool = False,
    *, on_swarm_data=None,
) -> Dict[str, Any]:
    slice_id = str(session_raw.get("slice") or f"slice-{idx + 1}").strip()
    conv_id = str(session_raw.get("conversation_id") or "").strip()
    short_id = conv_id[:8] if conv_id else slice_id[:8]
    raw_title = str(session_raw.get("title") or slice_id).strip()
    label = _derive_slice_label(session_raw, idx, total_sessions)
    model = str(session_raw.get("model") or "pro").strip()
    tags = [str(t) for t in (session_raw.get("tags") or []) if isinstance(t, str)]
    max_rework_rounds = int(
        session_raw.get("max_rework_rounds")
        or manifest.get("max_rework_rounds")
        or 3
    )

    live_conv = _query_live_conversation(conv_id) if (query_rpc and conv_id) else None
    if live_conv and live_conv.get("tags"):
        tags = [str(t) for t in live_conv["tags"] if isinstance(t, str)]
    effective_title = (live_conv.get("title") if live_conv and live_conv.get("title") else raw_title)

    # 1. Swarm directory artifacts (members.json, board.jsonl, plan.json, swarm.json)
    swarm_dir = feedback.session_root(brain_root, conv_id) / conv_id / ".system_generated" / "swarm" if conv_id else Path("__missing__")
    swarm_meta_path = swarm_dir / "swarm.json"
    members_path = swarm_dir / "members.json"
    plan_path = swarm_dir / "plan.json"
    board_path = swarm_dir / "board.jsonl"

    swarm_active = swarm_meta_path.exists() or plan_path.exists() or board_path.exists() or members_path.exists()
    members_raw = _load_json(members_path) if members_path.exists() else None
    plan_raw = _load_json(plan_path) if plan_path.exists() else None
    board_msgs = _load_board(board_path) if board_path.exists() else []
    board_mtime = _file_mtime(board_path)
    if on_swarm_data is not None:
        on_swarm_data(plan_raw, board_msgs)

    has_plan_json = _is_valid_plan(plan_raw) or (isinstance(plan_raw, dict) and bool(plan_raw.get("tasks")))
    goal_title = ""
    planned_tasks = 0
    if isinstance(plan_raw, dict):
        goal_obj = plan_raw.get("goal")
        if isinstance(goal_obj, dict):
            goal_title = _sanitize_text(str(goal_obj.get("title") or ""), 120)
        tasks_obj = plan_raw.get("tasks")
        if isinstance(tasks_obj, dict):
            planned_tasks = len(tasks_obj)

    # Parse board signals
    agent_last_seq: Dict[str, int] = {}
    agent_done_seq: Dict[str, int] = {}
    agent_quota_seq: Dict[str, int] = {}
    collab_counter: Counter[Tuple[str, str]] = Counter()
    latest_brief_seq = 0
    coord_done_seq = 0
    coord_done_has_mention = False

    known_names: Set[str] = {name for name, _ in _parse_members_entries(members_raw)}
    for m in board_msgs:
        ag = str(m.get("agent") or m.get("sender") or "").strip()
        if ag:
            known_names.add(ag)

    for m in board_msgs:
        seq = int(m.get("seq", 0) or 0)
        ag = str(m.get("agent") or m.get("sender") or "unknown").strip()
        txt = str(m.get("text") or "")
        kind = str(m.get("kind") or "normal")
        agent_last_seq[ag] = max(agent_last_seq.get(ag, 0), seq)
        mentions = _extract_mentions(txt, known_names)
        for dst in mentions:
            if dst != "all" and dst != ag:
                collab_counter[(ag, dst)] += 1
        if kind == "brief":
            latest_brief_seq = max(latest_brief_seq, seq)
        if RE_DONE.search(txt):
            agent_done_seq[ag] = max(agent_done_seq.get(ag, 0), seq)
            if ag == "coordinator":
                coord_done_seq = max(coord_done_seq, seq)
                coord_done_has_mention = bool(mentions)
        if RE_QUOTA.search(txt):
            agent_quota_seq[ag] = max(agent_quota_seq.get(ag, 0), seq)

    collaboration_edges = [
        {"from": src, "to": dst, "count": cnt}
        for (src, dst), cnt in sorted(collab_counter.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:24]
    ]

    last_msg = board_msgs[-1] if board_msgs else None
    last_seq = int(last_msg.get("seq", 0) or 0) if last_msg else 0
    last_agent = str(last_msg.get("agent") or last_msg.get("sender") or "") if last_msg else ""
    last_time = str(last_msg.get("time") or "") if last_msg else ""
    if last_msg:
        last_txt = _sanitize_text(str(last_msg.get("text") or ""), 150)
        last_excerpt = f"#{last_seq} @{last_agent}: {last_txt}"
    else:
        last_excerpt = ""

    board_done = bool(
        coord_done_seq > 0
        and coord_done_seq >= latest_brief_seq
        and (coord_done_seq == last_seq or not coord_done_has_mention)
    )

    # 2. HANDOFF.json (v1/v2), DELIVERY.md, REWORK_R*.md, REASSIGN_R*.md, HANDOFF.R*.json
    handoff_path_str = str(session_raw.get("handoff_path") or "").strip()
    handoff_path = Path(handoff_path_str).expanduser() if handoff_path_str else None
    handoff_dir = handoff_path.parent if handoff_path else None
    handoff_exists = bool(handoff_path and handoff_path.is_file())
    handoff_mtime = _file_mtime(handoff_path) if handoff_exists and handoff_path else 0.0
    handoff_raw = _load_json(handoff_path) if handoff_exists and handoff_path else None
    if not isinstance(handoff_raw, dict):
        handoff_raw = {}
        if handoff_exists:
            handoff_exists = False

    handoff_schema = ""
    if handoff_exists:
        handoff_schema = str(handoff_raw.get("schema") or "superswarm.handoff.v1").strip()
    handoff_status = str(handoff_raw.get("status") or "").strip().lower()
    handoff_round = int(handoff_raw.get("round") or 1) if handoff_exists else 0
    handoff_tests_passed = bool(handoff_raw.get("tests_passed", False)) if handoff_exists else False
    handoff_test_summary = _sanitize_secret_only(str(handoff_raw.get("test_summary") or ""), 600)
    handoff_tests_cmd = _sanitize_secret_only(str(handoff_raw.get("tests_command") or ""), 240)
    handoff_files_created = [
        str(p).strip()
        for p in (handoff_raw.get("files_created") or [])
        if isinstance(p, str) and p.strip()
    ]
    handoff_notes = [
        _sanitize_secret_only(str(n), 240)
        for n in (handoff_raw.get("notes") or [])
        if isinstance(n, str) and n.strip()
    ]

    # DELIVERY.md
    delivery_path_str = str(
        handoff_raw.get("delivery_md")
        or session_raw.get("delivery_path")
        or (str(handoff_dir / "DELIVERY.md") if handoff_dir else "")
    ).strip()
    delivery_path = Path(delivery_path_str).expanduser() if delivery_path_str else None
    delivery_exists = bool(delivery_path and delivery_path.is_file())
    delivery_excerpt = _read_text_excerpt(delivery_path) if delivery_exists and delivery_path else ""

    # Discover REWORK_R*.md, REASSIGN_R*.md, HANDOFF.R*.json in handoff_dir
    rework_entries: List[Tuple[int, str, float, Path]] = []
    reassign_entries: List[Tuple[int, str, float, Path]] = []
    backup_entries: List[Tuple[int, str, float, Path]] = []
    if handoff_dir and handoff_dir.is_dir():
        try:
            for child in sorted(handoff_dir.iterdir()):
                if not child.is_file():
                    continue
                fname = child.name
                m_rw = RE_REWORK_FILE.match(fname)
                if m_rw:
                    rework_entries.append((int(m_rw.group(1)), fname, _file_mtime(child), child))
                    continue
                m_ra = RE_REASSIGN_FILE.match(fname)
                if m_ra:
                    reassign_entries.append((int(m_ra.group(1)), fname, _file_mtime(child), child))
                    continue
                m_bk = RE_HANDOFF_ROUND_FILE.match(fname)
                if m_bk:
                    backup_entries.append((int(m_bk.group(1)), fname, _file_mtime(child), child))
        except OSError:
            pass

    rework_entries.sort(key=lambda x: x[0])
    reassign_entries.sort(key=lambda x: x[0])
    backup_entries.sort(key=lambda x: x[0])

    max_rework_round = rework_entries[-1][0] if rework_entries else 0
    latest_rework_mtime = rework_entries[-1][2] if rework_entries else 0.0
    max_reassign_round = reassign_entries[-1][0] if reassign_entries else 0
    latest_reassign_mtime = reassign_entries[-1][2] if reassign_entries else 0.0
    max_backup_round = backup_entries[-1][0] if backup_entries else 0

    title_state, title_round = _detect_title_state(effective_title)
    manifest_round = int(session_raw.get("round") or 1)
    round_num = max(
        1,
        handoff_round,
        manifest_round,
        max_rework_round,
        max_reassign_round,
        (max_backup_round + 1) if (max_backup_round > 0 and not handoff_exists) else 1,
        title_round or 1,
    )

    pending_rework = bool(
        rework_entries
        and (
            max_rework_round > handoff_round
            or (handoff_exists and latest_rework_mtime > handoff_mtime + 1.0)
        )
    )
    pending_reassign = bool(
        reassign_entries
        and (
            max_reassign_round > handoff_round
            or (handoff_exists and latest_reassign_mtime > handoff_mtime + 1.0)
        )
    )
    if pending_rework and board_mtime > 0 and latest_rework_mtime > board_mtime + 2.0:
        board_done = False

    # 3. Parse workers (dict and list members.json supported)
    parsed_members = _parse_members_entries(members_raw)
    workers: List[Dict[str, Any]] = []
    coordinator_info: Optional[Dict[str, Any]] = None
    running_workers = 0
    retired_details: List[Dict[str, Any]] = []
    has_stuck_worker = False
    color_slot = 0

    for name, info in parsed_members:
        role = str(info.get("role") or ("coordinator" if name == "coordinator" else "worker")).strip()
        if role == "coordinator" or name == "coordinator":
            ccid = str(info.get("conversation_id") or conv_id).strip()
            coordinator_info = {
                "name": name,
                "role": "coordinator",
                "conversation_id": ccid,
                "conversation_uri": f"conversation://{ccid}" if ccid else "",
                "last_seq": agent_last_seq.get(name, 0),
            }
            continue
        killed = bool(info.get("killed", False)) or bool(info.get("retired", False))
        phase = str(info.get("phase") or info.get("status") or "unknown").strip()
        phase_lower = phase.lower()
        raw_state = str(info.get("state") or "").strip().lower()
        wake_mode = str(info.get("wake_mode") or "").strip().lower()
        wait_since = int(info.get("wait_since", 0) or 0)
        last_read_seq = int(info.get("last_read_seq", 0) or 0)
        last_park_blocked_seq = int(info.get("last_park_blocked_seq", 0) or 0)
        w_last_seq = agent_last_seq.get(name, 0)
        w_done_seq = agent_done_seq.get(name, 0)
        w_quota_seq = agent_quota_seq.get(name, 0)

        w_is_done = w_done_seq > 0 and w_done_seq >= w_quota_seq and not pending_rework
        w_has_quota = w_quota_seq > 0 and w_quota_seq > w_done_seq and w_last_seq <= w_quota_seq
        w_park_blocked = last_park_blocked_seq > 0 and last_park_blocked_seq >= last_read_seq

        if killed:
            w_state = "killed"
        elif w_has_quota or w_park_blocked or (phase_lower in STUCK_PHASES and not board_done):
            w_state = "stuck"
        elif raw_state in ("stuck", "blocked", "error", "failed", "crashed"):
            w_state = "stuck"
        elif name == "monitor":
            if raw_state in ("working", "running", "active") or wake_mode == "working":
                w_state = "working"
            elif (
                wake_mode in ("mentions", "anything")
                or wait_since > 0
                or board_done
                or phase_lower in WAITING_PHASES
                or raw_state in ("waiting", "idle", "parked")
            ):
                w_state = "waiting"
            elif phase_lower in MOVING_PHASES:
                w_state = "working"
            else:
                w_state = "waiting"
        elif w_is_done:
            w_state = "done"
        elif raw_state in ("done", "completed", "finished"):
            w_state = "done"
        elif raw_state in ("working", "running", "active", "executing") or wake_mode == "working":
            w_state = "working"
        elif raw_state in ("waiting", "idle", "parked", "sleeping"):
            w_state = "waiting"
        elif wake_mode in ("mentions", "anything"):
            w_state = "done" if board_done else "waiting"
        elif wait_since > 0 and last_read_seq >= wait_since:
            w_state = "done" if board_done else "waiting"
        elif phase_lower in MOVING_PHASES:
            w_state = "done" if board_done else "working"
        elif phase_lower in WAITING_PHASES:
            w_state = "done" if board_done else "waiting"
        elif w_last_seq == 0 and last_read_seq == 0:
            w_state = "not_started"
        else:
            w_state = "waiting"

        if killed:
            retired_details.append({"name": name, "conversation_id": str(info.get("conversation_id") or ""),
                                    "state": "retired", "killed": True})
            continue
        if w_state == "working":
            running_workers += 1
        elif w_state == "stuck":
            has_stuck_worker = True
        wcid = str(info.get("conversation_id") or "").strip()
        workers.append(
            {
                "name": name,
                "role": role,
                "phase": phase,
                "state": w_state,
                "wake_mode": wake_mode,
                "posted_done": w_is_done and w_done_seq == w_last_seq,
                "killed": False,
                "last_seq": w_last_seq,
                "color_slot": color_slot % 8,
                "conversation_id": wcid,
                "conversation_uri": f"conversation://{wcid}" if wcid else "",
            }
        )
        color_slot += 1

    # 4. Evaluate 4 gates: tests_passed, ui_kb, boundary_clean, handoff_ok
    boundary_clean, files_missing, violated_files = _check_boundary_clean(
        handoff_raw, handoff_exists, manifest, session_raw
    )
    ui_kb_ok, ui_kb_detail = _evaluate_ui_kb(handoff_raw, handoff_exists)
    tests_gate_ok = bool(handoff_exists and handoff_tests_passed and not pending_rework)
    handoff_gate_ok = bool(
        handoff_exists
        and handoff_status == "done"
        and handoff_tests_passed
        and len(files_missing) == 0
        and not pending_rework
    )
    gates_all_passed = bool(tests_gate_ok and ui_kb_ok and boundary_clean and handoff_gate_ok)

    # 5. Compute exact 7-state
    explicit_state = str(session_raw.get("state") or "").strip().lower()
    if explicit_state not in FLEET_VALID_STATES:
        explicit_state = ""

    live_archived = live_conv.get("archived") if live_conv else None
    live_pinned = live_conv.get("pinned") if live_conv else None
    live_starred = live_conv.get("starred") if live_conv else None

    is_archived = bool(
        session_raw.get("archived") is True
        or live_archived is True
        or explicit_state == "archived"
        or title_state == "archived"
    )
    is_starred_hint = bool(session_raw.get("starred") is True or live_starred is True)
    pinned_explicit_true = bool(
        live_pinned is True or (live_pinned is None and session_raw.get("pinned") is True)
    )
    is_accepted = bool(
        session_raw.get("accepted") is True
        or explicit_state == "done"
        or title_state == "done"
    )

    if is_archived:
        state = "archived"
    elif (
        explicit_state == "blocked"
        or title_state == "blocked"
        or handoff_status == "blocked"
        or (is_starred_hint and not is_accepted)
        or (round_num > max_rework_rounds and not is_accepted)
        or (has_stuck_worker and not (handoff_gate_ok and board_done))
    ):
        state = "blocked"
    elif (
        pending_rework
        or (explicit_state == "rework" and not (handoff_gate_ok and handoff_round >= round_num))
        or (title_state == "rework" and not (handoff_gate_ok and handoff_round >= round_num))
    ):
        state = "rework"
    elif pending_reassign:
        state = "running"
    elif is_accepted and (handoff_gate_ok or explicit_state == "done" or title_state == "done"):
        state = "done"
    elif handoff_gate_ok:
        if explicit_state == "review" or title_state == "review" or pinned_explicit_true or not gates_all_passed:
            state = "review"
        elif board_done and gates_all_passed:
            state = "done"
        else:
            state = "review"
    elif explicit_state == "review" or title_state == "review":
        state = "review"
    elif (
        swarm_active
        or has_plan_json
        or len(workers) > 0
        or len(board_msgs) > 0
        or explicit_state == "running"
        or title_state == "running"
    ):
        state = "running"
    else:
        state = "boot"

    archived = state == "archived"
    starred = bool(is_starred_hint or state == "blocked")
    if live_pinned is not None:
        pinned = live_pinned
    elif isinstance(session_raw.get("pinned"), bool):
        pinned = bool(session_raw["pinned"])
    else:
        pinned = state in ("boot", "running", "rework", "blocked", "review")

    # Gate display labels
    if pending_rework:
        handoff_label = f"R{round_num} 返工中"
    elif not handoff_exists:
        handoff_label = "未落盘"
    elif files_missing:
        handoff_label = f"缺 {len(files_missing)} 文件"
    elif state in ("done", "archived") and handoff_gate_ok:
        handoff_label = f"R{round_num} 已签收"
    elif handoff_gate_ok:
        handoff_label = f"R{round_num} 待审阅"
    else:
        handoff_label = f"R{round_num} {handoff_status or '未通过'}"

    boundary_label = "0 越界" if boundary_clean else f"{len(violated_files)} 越界"
    tests_label = _extract_test_badge(handoff_tests_passed, handoff_test_summary, handoff_exists)
    if pending_rework:
        tests_label = f"待 R{round_num} 复验"

    gates = {
        "tests_passed": tests_gate_ok,
        "ui_kb": ui_kb_ok,
        "boundary_clean": boundary_clean,
        "handoff_ok": handoff_gate_ok,
        "all_passed": gates_all_passed,
        "details": {
            "tests_passed": {
                "status": "pass" if tests_gate_ok else ("pending" if (not handoff_exists or pending_rework) else "fail"),
                "ok": tests_gate_ok,
                "label": tests_label,
                "command": handoff_tests_cmd,
            },
            "ui_kb": ui_kb_detail,
            "boundary_clean": {
                "status": "pass" if boundary_clean else "fail",
                "ok": boundary_clean,
                "label": boundary_label,
                "missing_files": files_missing,
                "violated_files": violated_files,
            },
            "handoff_ok": {
                "status": "pass" if handoff_gate_ok else ("pending" if (not handoff_exists or pending_rework) else "fail"),
                "ok": handoff_gate_ok,
                "label": handoff_label,
                "schema": handoff_schema or "missing",
                "round": round_num,
            },
        },
    }

    # 6. Screenshots
    screenshots: List[Dict[str, Any]] = []
    raw_shots = handoff_raw.get("screenshots") if isinstance(handoff_raw.get("screenshots"), list) else []
    for shot_idx, raw_shot in enumerate(raw_shots):
        if isinstance(raw_shot, dict):
            shot_path_str = str(raw_shot.get("path") or "").strip()
            shot_name = str(raw_shot.get("name") or (Path(shot_path_str).name if shot_path_str else "")).strip()
        elif isinstance(raw_shot, str) and raw_shot.strip():
            shot_path_str = raw_shot.strip()
            shot_name = Path(shot_path_str).name
        else:
            continue
        if not shot_path_str:
            continue
        shot_p = Path(shot_path_str).expanduser()
        if not shot_p.is_absolute() and handoff_dir:
            shot_p = handoff_dir / shot_p
        screenshots.append(
            {
                "name": shot_name or shot_p.name,
                "path": str(shot_p),
                "exists": shot_p.is_file(),
                "asset_url": (
                    f"/api/asset?fleet_id={urllib.parse.quote(fleet_id, safe='')}"
                    f"&slice={urllib.parse.quote(slice_id, safe='')}&idx={shot_idx}"
                ),
            }
        )

    # 7. Rework trajectory (combine v2 handoff.rework_history + manifest history + disk REWORK/REASSIGN/HANDOFF.R* files)
    rework_history: List[Dict[str, Any]] = []
    seen_hist: Set[Tuple[int, str]] = set()

    for item in (handoff_raw.get("rework_history") or []):
        if not isinstance(item, dict):
            continue
        r_no = int(item.get("round") or 1)
        verdict = str(item.get("verdict") or "recorded").strip()
        summary = _sanitize_secret_only(str(item.get("summary") or item.get("reason") or ""), 220)
        reason = _sanitize_secret_only(str(item.get("reason") or ""), 220)
        key = (r_no, verdict)
        if key not in seen_hist:
            seen_hist.add(key)
            rec: Dict[str, Any] = {
                "round": r_no,
                "kind": "rework" if "rework" in verdict else "delivery",
                "verdict": verdict,
                "summary": summary or f"R{r_no} {verdict}",
                "reason": reason,
            }
            for cid_key in ("session_id", "conversation_id", "previous_conversation_id", "new_conversation_id", "timestamp"):
                if item.get(cid_key):
                    rec[cid_key] = str(item[cid_key]).strip()
            rework_history.append(rec)

    for item in (session_raw.get("history") or session_raw.get("rework_history") or []):
        if isinstance(item, dict):
            r_no = int(item.get("round") or 1)
            kind = str(item.get("kind") or item.get("action") or "event").strip()
            summary = _sanitize_secret_only(
                str(item.get("summary") or item.get("reason") or item.get("note") or ""), 220
            )
            key = (r_no, kind)
            if key not in seen_hist:
                seen_hist.add(key)
                rec = {
                    "round": r_no,
                    "kind": kind,
                    "verdict": str(item.get("verdict") or kind),
                    "summary": summary or f"R{r_no} {kind}",
                    "reason": _sanitize_secret_only(str(item.get("reason") or ""), 220),
                }
                for cid_key in ("session_id", "conversation_id", "previous_conversation_id", "new_conversation_id", "timestamp"):
                    if item.get(cid_key):
                        rec[cid_key] = str(item[cid_key]).strip()
                rework_history.append(rec)
        elif isinstance(item, str) and item.strip():
            key = (round_num, item[:40])
            if key not in seen_hist:
                seen_hist.add(key)
                rework_history.append(
                    {
                        "round": round_num,
                        "kind": "note",
                        "verdict": "recorded",
                        "summary": _sanitize_secret_only(item, 220),
                        "reason": "",
                    }
                )

    for r_no, fname, _, fpath in rework_entries:
        key = (r_no, "rework_file")
        if key not in seen_hist:
            seen_hist.add(key)
            excerpt = _read_text_excerpt(fpath, 180)
            rework_history.append(
                {
                    "round": r_no,
                    "kind": "rework",
                    "verdict": "rework_requested",
                    "summary": f"{fname}: {excerpt}" if excerpt else f"已下发 {fname}",
                    "reason": excerpt,
                }
            )

    for r_no, fname, _, fpath in reassign_entries:
        key = (r_no, "reassign_file")
        if key not in seen_hist:
            seen_hist.add(key)
            excerpt = _read_text_excerpt(fpath, 180)
            rework_history.append(
                {
                    "round": r_no,
                    "kind": "reassign",
                    "verdict": "reassigned",
                    "summary": f"{fname}: {excerpt}" if excerpt else f"已下发 {fname}",
                    "reason": excerpt,
                }
            )

    for r_no, fname, _, _ in backup_entries:
        key = (r_no, "backup")
        if key not in seen_hist and not any(h["round"] == r_no for h in rework_history):
            seen_hist.add(key)
            rework_history.append(
                {
                    "round": r_no,
                    "kind": "handoff",
                    "verdict": "archived_round",
                    "summary": f"已归档历史回执 {fname}",
                    "reason": "",
                }
            )

    if not rework_history and handoff_exists:
        rework_history.append(
            {
                "round": round_num,
                "kind": "delivery",
                "verdict": "accepted" if state in ("done", "archived") else "review",
                "summary": f"R{round_num} {handoff_label} ({tests_label})",
                "reason": "",
            }
        )

    rework_history.sort(key=lambda h: int(h.get("round") or 0))
    rework_files = [fn for _, fn, _, _ in rework_entries] + [fn for _, fn, _, _ in reassign_entries]

    # Channel availability check (real physical DB check per SSS v2)
    cli_db = cli_conv_dir / f"{conv_id}.db" if conv_id else None
    channel_hint = "cli-resume" if (cli_db and cli_db.is_file()) else "handoff-spawn"

    # Updated timestamp
    latest_ts = max(
        _dir_mtime(swarm_dir) if swarm_dir.is_dir() else 0.0,
        handoff_mtime,
        latest_rework_mtime,
        latest_reassign_mtime,
        _file_mtime(delivery_path) if delivery_exists and delivery_path else 0.0,
    )
    updated_at = _iso_from_ts(latest_ts) if latest_ts > 0 else str(session_raw.get("created_at") or "")

    state_icon = FLEET_STATE_ICONS.get(state, "🔄")
    state_badge = f"🔁 R{round_num}" if state == "rework" else state_icon

    prev_cids: List[str] = []
    def _add_prev_cid(val: Any) -> None:
        if isinstance(val, str):
            c = val.strip()
            if c and c != conv_id and c not in prev_cids:
                prev_cids.append(c)

    for x in (session_raw.get("previous_conversation_ids") or []):
        _add_prev_cid(x)
    _add_prev_cid(session_raw.get("previous_conversation_id"))
    for src_list in (
        session_raw.get("history") or [],
        session_raw.get("rework_history") or [],
        handoff_raw.get("rework_history") or [],
    ):
        for item in src_list:
            if isinstance(item, dict):
                for key_name in (
                    "previous_conversation_id",
                    "old_conversation_id",
                    "conversation_id",
                    "new_conversation_id",
                    "session_id",
                ):
                    _add_prev_cid(item.get(key_name))

    return {
        "slice": slice_id,
        "domain": str(session_raw.get("domain") or "").strip(),
        "label": label,
        "conversation_id": conv_id,
        "short_id": short_id,
        "conversation_uri": f"conversation://{conv_id}" if conv_id else "",
        "title": _strip_state_prefixes(effective_title),
        "sidebar_title": _format_sidebar_title(effective_title, state, round_num),
        "state": state,
        "state_icon": state_icon,
        "state_badge": state_badge,
        "round": round_num,
        "max_rework_rounds": max_rework_rounds,
        "rework_rounds": max(0, round_num - 1),
        "pinned": pinned,
        "starred": starred,
        "archived": archived,
        "tags": tags,
        "model": model,
        "channel_hint": channel_hint,
        "swarm_active": swarm_active,
        "has_plan_json": has_plan_json,
        "goal_title": goal_title,
        "planned_tasks": planned_tasks,
        "worker_count": len(workers),
        "retired_worker_details": retired_details,
        "retired_workers": len(retired_details),
        "total_created_workers": len(retired_details) + len(workers),
        "running_workers": running_workers,
        "workers": workers,
        "coordinator": coordinator_info,
        "collaboration_edges": collaboration_edges,
        "board": {
            "message_count": len(board_msgs),
            "last_seq": last_seq,
            "last_agent": last_agent,
            "last_time": last_time,
            "last_excerpt": last_excerpt,
            "board_done": board_done,
        },
        "gates": gates,
        "handoff": {
            "exists": handoff_exists,
            "path": str(handoff_path) if handoff_path else "",
            "schema": handoff_schema,
            "session_id": str(handoff_raw.get("session_id") or "").strip(),
            "status": handoff_status,
            "round": handoff_round,
            "tests_passed": handoff_tests_passed,
            "tests_command": handoff_tests_cmd,
            "test_summary": handoff_test_summary,
            "files_created": handoff_files_created,
            "files_missing": files_missing,
            "routes_prefix": str(handoff_raw.get("routes_prefix") or ""),
            "global_mount": str(handoff_raw.get("global_mount") or ""),
            "ui_preview_html": str(handoff_raw.get("ui_preview_html") or ""),
            "notes": handoff_notes,
        },
        "delivery": {
            "exists": delivery_exists,
            "path": str(delivery_path) if delivery_path else "",
            "excerpt": delivery_excerpt,
        },
        "screenshots": screenshots,
        "rework_files": rework_files,
        "rework_history": rework_history,
        "previous_conversation_ids": prev_cids,
        "updated_at": updated_at,
    }


def _collect_fleet_manifests(
    brain_root: Path,
    fleets_registry: Path,
) -> List[Tuple[Dict[str, Any], str]]:
    """Discover fleet manifests from fleets.json registry and brain/*/scratch/fleet_manifest.json."""
    discovered: Dict[str, Tuple[Dict[str, Any], str, float]] = {}

    def _register_candidate(manifest_obj: Dict[str, Any], mpath: str, mtime: float) -> None:
        if not isinstance(manifest_obj, dict):
            return
        sessions = manifest_obj.get("sessions")
        if not isinstance(sessions, list):
            return
        fid = str(manifest_obj.get("fleet_id") or "").strip()
        if not fid:
            fid = Path(mpath).parent.parent.name if mpath else f"fleet-{len(discovered) + 1}"
        existing = discovered.get(fid)
        if existing is None:
            merged = dict(manifest_obj)
            merged["fleet_id"] = fid
            discovered[fid] = (merged, mpath, mtime)
            return
        old_obj, old_path, old_mtime = existing
        # Keep the one with more sessions or newer mtime, preserving non-empty metadata fields
        if len(sessions) > len(old_obj.get("sessions") or []) or mtime >= old_mtime:
            merged = dict(old_obj)
            merged.update(manifest_obj)
            for meta_k in ("contract_path", "report_path", "report_md", "group_id", "title", "workspace_root"):
                if not merged.get(meta_k) and old_obj.get(meta_k):
                    merged[meta_k] = old_obj[meta_k]
            merged["fleet_id"] = fid
            discovered[fid] = (merged, mpath or old_path, max(mtime, old_mtime))
        else:
            merged = dict(manifest_obj)
            merged.update(old_obj)
            for meta_k in ("contract_path", "report_path", "report_md", "group_id", "title", "workspace_root"):
                if not merged.get(meta_k) and manifest_obj.get(meta_k):
                    merged[meta_k] = manifest_obj[meta_k]
            merged["fleet_id"] = fid
            discovered[fid] = (merged, old_path or mpath, max(mtime, old_mtime))

    # 1. Registry file (~/.gemini/antigravity/superswarm/fleets.json)
    reg_raw = _load_json(fleets_registry) if fleets_registry.is_file() else None
    reg_items: List[Dict[str, Any]] = []
    if isinstance(reg_raw, list):
        reg_items = [x for x in reg_raw if isinstance(x, dict)]
    elif isinstance(reg_raw, dict):
        fleets_val = reg_raw.get("fleets")
        if isinstance(fleets_val, list):
            reg_items = [x for x in fleets_val if isinstance(x, dict)]
        elif isinstance(fleets_val, dict):
            for k, v in fleets_val.items():
                if isinstance(v, dict):
                    item = dict(v)
                    item.setdefault("fleet_id", str(k))
                    reg_items.append(item)
        elif isinstance(reg_raw.get("sessions"), list):
            reg_items = [reg_raw]

    for entry in reg_items:
        mpath_str = str(entry.get("manifest_path") or entry.get("manifest") or "").strip()
        if mpath_str:
            mp = Path(mpath_str).expanduser()
            if mp.is_file():
                loaded = _load_json(mp)
                if isinstance(loaded, dict):
                    merged = dict(entry)
                    merged.update(loaded)
                    _register_candidate(merged, str(mp), _file_mtime(mp))
                    continue
        if isinstance(entry.get("sessions"), list):
            _register_candidate(entry, mpath_str or str(fleets_registry), _file_mtime(fleets_registry))

    # 2. Brain scratch discovery (<brain_root>/*/scratch/fleet_manifest.json and <brain_root>/*/fleet_manifest.json)
    if brain_root.is_dir():
        try:
            children = sorted(brain_root.iterdir())
        except OSError:
            children = []
        for child in children:
            if not child.is_dir():
                continue
            for rel in (child / "scratch" / "fleet_manifest.json", child / "fleet_manifest.json"):
                if rel.is_file():
                    loaded = _load_json(rel)
                    if isinstance(loaded, dict):
                        _register_candidate(loaded, str(rel), _file_mtime(rel))

    items = list(discovered.values())
    items.sort(key=lambda x: x[2], reverse=True)
    return [(obj, path) for obj, path, _ in items]


def _rollup_fleet_status(counts: Dict[str, int]) -> str:
    total = counts.get("total_sessions", 0)
    if total <= 0:
        return "boot"
    if counts.get("archived", 0) == total:
        return "archived"
    if counts.get("blocked", 0) > 0:
        return "blocked"
    if counts.get("rework", 0) > 0:
        return "rework"
    if counts.get("running", 0) > 0:
        return "running"
    if counts.get("boot", 0) > 0:
        return "boot"
    if counts.get("review", 0) > 0:
        return "review"
    if counts.get("done", 0) + counts.get("archived", 0) == total:
        return "done"
    return "running"


# =============================================================================
# Cross-Session Fleet Lineage Graph (superswarm.fleet_lineage.v1)
# =============================================================================

FLEET_LINEAGE_SCHEMA = "superswarm.fleet_lineage.v1"
LINEAGE_AUX_EXACT_NAMES = frozenset(
    {
        "monitor",
        "narrator",
        "quota-guard",
        "fleet-auditor",
        "fleet-summarizer",
        "trace-auditor",
    }
)
LINEAGE_AUX_PREFIXES = ("monitor-", "narrator-", "quota-guard-")
LINEAGE_VALID_ROUND_KINDS = frozenset({"initial", "rework", "reassign", "handoff-spawn"})
LINEAGE_TRANSITION_KINDS = frozenset({"rework", "reassign", "handoff-spawn"})


def _is_aux_worker_name(name: str) -> bool:
    low = str(name or "").strip().lower()
    if not low or low == "coordinator":
        return False
    return low in LINEAGE_AUX_EXACT_NAMES or low.startswith(LINEAGE_AUX_PREFIXES)


def _infer_lineage_role(name: str, raw_role: str) -> str:
    low = str(name or "").strip().lower()
    role_low = str(raw_role or "").strip().lower()
    if low == "coordinator" or role_low == "coordinator":
        return "coordinator"
    if low == "monitor" or low.startswith("monitor-") or role_low == "monitor":
        return "monitor"
    if low == "narrator" or low.startswith("narrator-") or role_low == "narrator":
        return "narrator"
    if low == "quota-guard" or low.startswith("quota-guard-") or role_low == "quota-guard":
        return "quota-guard"
    if (
        role_low in ("qa", "verifier")
        or low in ("fleet-auditor", "fleet-summarizer", "trace-auditor")
        or low.startswith(("qa-", "verifier"))
        or low == "qa"
        or low.endswith(("-qa", "-verifier", "-auditor"))
    ):
        return "qa"
    return "worker"


def _normalize_round_kind(raw_kind: Any, default_kind: str = "rework") -> str:
    val = str(raw_kind or "").strip().lower()
    if val in LINEAGE_VALID_ROUND_KINDS:
        return val
    if "reassign" in val:
        return "reassign"
    if "handoff" in val or "spawn" in val:
        return "handoff-spawn"
    if "rework" in val:
        return "rework"
    if "init" in val:
        return "initial"
    return default_kind


def _detect_model_switch(info: Dict[str, Any]) -> Tuple[str, str, bool, str, str]:
    """Return (applied_model, desired_model, model_switched, switch_from, switch_to)."""
    raw_applied = _sanitize_secret_only(str(info.get("applied_model") or "").strip(), 120)
    raw_desired = _sanitize_secret_only(str(info.get("desired_model") or "").strip(), 120)
    raw_model = _sanitize_secret_only(str(info.get("model") or "").strip(), 120)

    applied_model = raw_applied or raw_model
    desired_model = raw_desired

    explicit_prev = _sanitize_secret_only(
        str(
            info.get("previous_model")
            or info.get("switched_from")
            or info.get("from_model")
            or ""
        ).strip(),
        120,
    )
    switched = bool(info.get("model_switched") is True)
    switch_from = ""
    switch_to = ""

    # 1. Explicit model_history list
    model_history = info.get("model_history")
    if isinstance(model_history, list) and model_history:
        for entry in reversed(model_history):
            if isinstance(entry, dict):
                e_from = _sanitize_secret_only(
                    str(entry.get("from") or entry.get("previous_model") or entry.get("old_model") or "").strip(),
                    120,
                )
                e_to = _sanitize_secret_only(
                    str(entry.get("to") or entry.get("new_model") or entry.get("model") or "").strip(),
                    120,
                )
                if e_from and e_to and e_from != e_to:
                    switched = True
                    switch_from = e_from
                    switch_to = e_to
                    break
        if not switch_from and len(model_history) >= 2:
            str_entries = [
                _sanitize_secret_only(str(x).strip(), 120)
                for x in model_history
                if isinstance(x, str) and str(x).strip()
            ]
            if len(str_entries) >= 2 and str_entries[-2] != str_entries[-1]:
                switched = True
                switch_from = str_entries[-2]
                switch_to = str_entries[-1]

    # 2. applied_model vs desired_model mismatch (both non-empty and different)
    if raw_applied and raw_desired and raw_applied != raw_desired:
        switched = True
        if not switch_from:
            switch_from = raw_applied
            switch_to = raw_desired

    # 3. previous_model / switched_from metadata
    if explicit_prev and applied_model and explicit_prev != applied_model:
        switched = True
        if not switch_from:
            switch_from = explicit_prev
            switch_to = applied_model

    # 4. explicit model_switched boolean fallback
    if switched and not switch_from:
        switch_from = explicit_prev or raw_applied or raw_model
        switch_to = raw_desired or applied_model

    return (applied_model, desired_model, switched, switch_from, switch_to)


def _load_json_strict(path: Path) -> Tuple[Any, bool]:
    """Read JSON file distinguishing missing/unreadable from corrupt JSON syntax."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return (None, False)
    try:
        return (json.loads(text), False)
    except json.JSONDecodeError:
        return (None, True)


def _parse_members_with_adapter(
    members_raw: Any,
    *,
    has_manifest: bool = False,
) -> Tuple[List[Tuple[str, Dict[str, Any]]], str, List[str]]:
    """Parse members.json via antigravity_adapter with safe local fallback."""
    if _ag_adapter is not None:
        res = _ag_adapter.parse_members_tolerant(members_raw, has_manifest=has_manifest)
        entries = [
            (str(m.get("name") or "").strip(), m)
            for m in (res.get("members") or [])
            if isinstance(m, dict) and str(m.get("name") or "").strip()
        ]
        return (
            entries,
            str(res.get("telemetry_fidelity") or "degraded"),
            [str(w) for w in (res.get("adapter_warnings") or []) if w],
        )
    entries = _parse_members_entries(members_raw)
    if members_raw is None:
        return (
            [],
            "manifest_only" if has_manifest else "degraded",
            ["members_missing_manifest_only" if has_manifest else "members_missing_or_null", "antigravity_adapter_unavailable"],
        )
    if entries:
        return (entries, "full", ["antigravity_adapter_unavailable"])
    return ([], "degraded", ["members_empty_or_unknown", "antigravity_adapter_unavailable"])


def _load_lineage_swarm_scope(
    conv_id: str,
    brain_root: Path,
    scope: str,
    *,
    is_archived_round: bool = False,
    fallback_workers: Optional[List[Dict[str, Any]]] = None,
    has_manifest: bool = False,
) -> Dict[str, Any]:
    """Parse members.json and board.jsonl for a single meta or slice-round conversation."""
    cid = str(conv_id or "").strip()
    swarm_dir = feedback.session_root(brain_root, cid) / cid / ".system_generated" / "swarm" if cid else Path("__missing__")
    members_path = swarm_dir / "members.json"
    board_path = swarm_dir / "board.jsonl"

    if members_path.is_file():
        members_raw, members_corrupt = _load_json_strict(members_path)
    else:
        members_raw, members_corrupt = (None, False)
    board_msgs = _load_board(board_path) if board_path.is_file() else []

    if members_corrupt:
        parsed_members = []
        telemetry_fidelity = "degraded"
        adapter_warnings = ["members_json_corrupt"]
    else:
        parsed_members, telemetry_fidelity, adapter_warnings = _parse_members_with_adapter(
            members_raw,
            has_manifest=has_manifest,
        )
    known_names: Set[str] = {name for name, _ in parsed_members}
    agent_last_seq: Dict[str, int] = {}
    agent_done_seq: Dict[str, int] = {}
    agent_quota_seq: Dict[str, int] = {}
    collab_counter: Counter[Tuple[str, str]] = Counter()
    latest_brief_seq = 0
    coord_done_seq = 0
    coord_done_has_mention = False

    for m in board_msgs:
        ag = str(m.get("agent") or m.get("sender") or "").strip()
        if ag:
            known_names.add(ag)

    for m in board_msgs:
        seq = int(m.get("seq", 0) or 0)
        ag = str(m.get("agent") or m.get("sender") or "unknown").strip()
        txt = str(m.get("text") or "")
        kind = str(m.get("kind") or "normal")
        if ag:
            agent_last_seq[ag] = max(agent_last_seq.get(ag, 0), seq)
        mentions = _extract_mentions(txt, known_names)
        for dst in mentions:
            if dst != "all" and dst != ag:
                collab_counter[(ag, dst)] += 1
        if kind == "brief":
            latest_brief_seq = max(latest_brief_seq, seq)
        if RE_DONE.search(txt):
            agent_done_seq[ag] = max(agent_done_seq.get(ag, 0), seq)
            if ag == "coordinator":
                coord_done_seq = max(coord_done_seq, seq)
                coord_done_has_mention = bool(mentions)
        if RE_QUOTA.search(txt):
            agent_quota_seq[ag] = max(agent_quota_seq.get(ag, 0), seq)

    last_seq_all = int(board_msgs[-1].get("seq", 0) or 0) if board_msgs else 0
    board_done = bool(
        coord_done_seq > 0
        and coord_done_seq >= latest_brief_seq
        and (coord_done_seq == last_seq_all or not coord_done_has_mention)
    )

    collaboration_edges = [
        {"from": src, "to": dst, "count": cnt}
        for (src, dst), cnt in sorted(collab_counter.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:24]
    ]

    workers_source = parsed_members
    if not workers_source and fallback_workers:
        workers_source = [
            (str(w.get("name") or "").strip(), w)
            for w in fallback_workers
            if isinstance(w, dict) and str(w.get("name") or "").strip()
        ]

    workers_out: List[Dict[str, Any]] = []
    model_switches: List[Dict[str, str]] = []
    active_workers = 0
    retired_workers = 0
    exec_workers = 0
    aux_workers = 0
    color_slot = 0

    for name, info in workers_source:
        raw_role = str(info.get("role") or ("coordinator" if name.lower() == "coordinator" else "worker")).strip()
        if name.lower() == "coordinator" or raw_role.lower() == "coordinator":
            continue

        killed = bool(info.get("killed", False)) or bool(info.get("retired", False))
        is_aux = _is_aux_worker_name(name)
        role = _infer_lineage_role(name, raw_role)
        phase_lower = str(info.get("phase") or info.get("status") or "unknown").strip().lower()
        raw_state = str(info.get("state") or "").strip().lower()
        wake_mode = str(info.get("wake_mode") or "").strip().lower()
        wait_since = int(info.get("wait_since", 0) or 0)
        w_last_seq = int(agent_last_seq.get(name, info.get("last_seq", 0)) or 0)
        w_done_seq = agent_done_seq.get(name, 0)
        w_quota_seq = agent_quota_seq.get(name, 0)
        w_is_done = w_done_seq > 0 and w_done_seq >= w_quota_seq

        if killed:
            w_state = "retired"
            retired_workers += 1
        else:
            active_workers += 1
            if w_is_done or raw_state in ("done", "completed", "finished"):
                w_state = "done"
            elif raw_state in ("stopped", "stuck", "blocked", "error", "failed", "crashed") or phase_lower in STUCK_PHASES:
                w_state = "stopped"
            elif (not is_archived_round) and (
                raw_state in ("working", "running", "active", "executing")
                or wake_mode == "working"
                or phase_lower in MOVING_PHASES
            ):
                w_state = "done" if board_done else "working"
            elif (
                is_archived_round
                or raw_state in ("waiting", "idle", "parked", "sleeping")
                or wake_mode in ("mentions", "anything")
                or phase_lower in WAITING_PHASES
                or wait_since > 0
            ):
                w_state = "done" if (board_done and name.lower() != "monitor") else "waiting"
            else:
                w_state = "waiting"

        if is_aux:
            aux_workers += 1
        else:
            exec_workers += 1

        applied_model, desired_model, model_switched, sw_from, sw_to = _detect_model_switch(info)
        if model_switched:
            model_switches.append(
                {
                    "scope": scope,
                    "name": name,
                    "from": sw_from,
                    "to": sw_to,
                }
            )

        w_cid = str(info.get("conversation_id") or "").strip()
        workers_out.append(
            {
                "name": name,
                "role": role,
                "is_aux": is_aux,
                "state": w_state,
                "killed": killed,
                "color_slot": color_slot % 8,
                "applied_model": applied_model,
                "desired_model": desired_model,
                "model_switched": model_switched,
                "conversation_id": w_cid,
                "conversation_uri": f"conversation://{w_cid}" if w_cid else "",
                "last_seq": w_last_seq,
            }
        )
        color_slot += 1

    return {
        "active_workers": active_workers,
        "retired_workers": retired_workers,
        "total_created_workers": active_workers + retired_workers,
        "exec_workers": exec_workers,
        "aux_workers": aux_workers,
        "workers": workers_out,
        "collaboration_edges": collaboration_edges,
        "model_switches": model_switches,
        "telemetry_fidelity": telemetry_fidelity,
        "adapter_warnings": adapter_warnings,
    }


def build_fleet_lineage_graph(
    fleet_record: Dict[str, Any],
    manifest_data: Optional[Dict[str, Any]] = None,
    brain_root: Optional[Any] = None,
) -> Dict[str, Any]:
    """Build a `superswarm.fleet_lineage.v1` cross-session fleet lineage graph.

    Compatible with both:
    - `build_fleet_lineage_graph(fleet_dict, brain_root=...)`
    - `build_fleet_lineage_graph(fleet_record, manifest_data=..., brain_root=...)`
    """
    fleet = fleet_record if isinstance(fleet_record, dict) else {}
    resolved_brain = _resolve_brain_root(brain_root)

    manifest = manifest_data if isinstance(manifest_data, dict) else None
    if manifest is None:
        mpath_str = str(fleet.get("manifest_path") or "").strip()
        if mpath_str:
            mp = Path(mpath_str).expanduser()
            if mp.is_file():
                loaded = _load_json(mp)
                if isinstance(loaded, dict):
                    manifest = loaded

    fleet_id = str(fleet.get("fleet_id") or (manifest.get("fleet_id") if manifest else "") or "").strip()
    parent_cid = str(
        fleet.get("parent_conversation_id")
        or (manifest.get("parent_conversation_id") if manifest else "")
        or ""
    ).strip()
    fleet_title = _sanitize_secret_only(
        str(fleet.get("title") or (_derive_fleet_title(manifest) if manifest else "") or fleet_id),
        120,
    )

    # 1. Meta coordinator swarm scope
    meta_scope = _load_lineage_swarm_scope(
        parent_cid,
        resolved_brain,
        scope="meta",
        is_archived_round=(str(fleet.get("status") or "").strip().lower() == "archived"),
        has_manifest=True,
    )
    initiator = fleet.get("initiator") or (manifest or {}).get("initiator") or "unknown"
    meta_obj = {
        "initiator": initiator,
        "executor": "antigravity",
        "conversation_id": parent_cid,
        "conversation_uri": f"conversation://{parent_cid}" if parent_cid else "",
        "title": fleet_title,
        "active_workers": meta_scope["active_workers"],
        "retired_workers": meta_scope["retired_workers"],
        "total_created_workers": meta_scope["total_created_workers"],
        "workers": meta_scope["workers"],
        "telemetry_fidelity": meta_scope["telemetry_fidelity"],
        "adapter_warnings": meta_scope["adapter_warnings"],
    }

    fidelity_seen: Set[str] = {str(meta_scope["telemetry_fidelity"])}
    lineage_warnings: List[str] = [
        f"meta:{w}" for w in (meta_scope.get("adapter_warnings") or [])
    ]

    total_active = meta_scope["active_workers"]
    total_retired = meta_scope["retired_workers"]
    total_exec = meta_scope["exec_workers"]
    total_aux = meta_scope["aux_workers"]
    model_switches_all: List[Dict[str, str]] = list(meta_scope["model_switches"])
    kill_heavy_slices: List[Dict[str, Any]] = []
    if meta_scope["retired_workers"] > 0:
        kill_heavy_slices.append(
            {
                "scope": "meta",
                "retired": meta_scope["retired_workers"],
                "total": meta_scope["total_created_workers"],
            }
        )

    # 2. Merge manifest sessions with scanned fleet sessions (preserving order)
    manifest_sessions_by_slice: Dict[str, Dict[str, Any]] = {}
    manifest_sessions_list: List[Dict[str, Any]] = []
    if manifest and isinstance(manifest.get("sessions"), list):
        for ms in manifest["sessions"]:
            if isinstance(ms, dict):
                manifest_sessions_list.append(ms)
                ms_slice = str(ms.get("slice") or "").strip()
                if ms_slice:
                    manifest_sessions_by_slice[ms_slice] = ms

    scanned_sessions_list = [s for s in (fleet.get("sessions") or []) if isinstance(s, dict)]
    if scanned_sessions_list:
        ordered_pairs: List[Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]] = []
        seen_slices: Set[str] = set()
        for ss in scanned_sessions_list:
            sl_id = str(ss.get("slice") or "").strip()
            if sl_id:
                seen_slices.add(sl_id)
            ordered_pairs.append((ss, manifest_sessions_by_slice.get(sl_id)))
        for ms in manifest_sessions_list:
            sl_id = str(ms.get("slice") or "").strip()
            if sl_id and sl_id not in seen_slices:
                ordered_pairs.append((None, ms))
    else:
        ordered_pairs = [(None, ms) for ms in manifest_sessions_list]

    slices_out: List[Dict[str, Any]] = []
    edges_out: List[Dict[str, Any]] = []
    rework_slices: List[Dict[str, Any]] = []
    round_nodes_total = 0
    rework_transitions_total = 0

    for idx, (ss, ms) in enumerate(ordered_pairs):
        ss_dict = ss or {}
        ms_dict = ms or {}
        slice_id = str(ss_dict.get("slice") or ms_dict.get("slice") or f"slice-{idx + 1}").strip()
        domain = str(ms_dict.get("domain") or ss_dict.get("domain") or "").strip()
        current_cid = str(ss_dict.get("conversation_id") or ms_dict.get("conversation_id") or "").strip()
        raw_cur_state = str(ss_dict.get("state") or ms_dict.get("state") or "running").strip().lower()
        current_state = raw_cur_state if raw_cur_state in FLEET_VALID_STATES else "running"

        raw_history = ms_dict.get("history")
        if not isinstance(raw_history, list) or not raw_history:
            raw_history = ss_dict.get("rework_history") if isinstance(ss_dict.get("rework_history"), list) else []

        rounds_map: Dict[int, Dict[str, Any]] = {}
        transitions: Dict[Tuple[int, int], Dict[str, str]] = {}

        def _ensure_round(r_no: int) -> Dict[str, Any]:
            r = max(1, int(r_no or 1))
            if r not in rounds_map:
                rounds_map[r] = {
                    "round": r,
                    "conversation_id": "",
                    "state": "",
                    "kind": "initial" if r == 1 else "rework",
                    "reason": "",
                    "old_archived": None,
                }
            return rounds_map[r]

        max_seen_round = max(1, int(ss_dict.get("round") or ms_dict.get("round") or 1))

        for item in raw_history:
            if not isinstance(item, dict):
                continue
            item_kind_raw = str(item.get("kind") or item.get("action") or "").strip().lower()
            prev_cid = str(item.get("previous_conversation_id") or item.get("old_conversation_id") or "").strip()
            new_cid = str(item.get("new_conversation_id") or "").strip()
            item_cid = str(item.get("conversation_id") or item.get("session_id") or "").strip()
            item_reason = _sanitize_secret_only(str(item.get("reason") or item.get("summary") or ""), 220)
            old_arch = item.get("old_archived") if isinstance(item.get("old_archived"), bool) else None
            r_no = max(1, int(item.get("round") or 1))
            next_r_raw = item.get("next_round")
            is_transition = bool(
                prev_cid
                or new_cid
                or next_r_raw is not None
                or item_kind_raw in LINEAGE_TRANSITION_KINDS
            )

            if is_transition:
                to_r = max(r_no + 1, int(next_r_raw or (r_no + 1)))
                max_seen_round = max(max_seen_round, to_r)
                r_from = _ensure_round(r_no)
                if prev_cid:
                    r_from["conversation_id"] = prev_cid
                elif item_cid and not r_from["conversation_id"]:
                    r_from["conversation_id"] = item_cid
                if old_arch is not None:
                    r_from["old_archived"] = old_arch
                    if old_arch:
                        r_from["state"] = "archived"

                r_to = _ensure_round(to_r)
                if new_cid:
                    r_to["conversation_id"] = new_cid
                norm_kind = _normalize_round_kind(item_kind_raw, "rework")
                r_to["kind"] = norm_kind
                if item_reason:
                    r_to["reason"] = item_reason

                transitions[(r_no, to_r)] = {
                    "kind": norm_kind,
                    "reason": item_reason,
                }
            else:
                max_seen_round = max(max_seen_round, r_no)
                r_cur = _ensure_round(r_no)
                if item_cid and not r_cur["conversation_id"]:
                    r_cur["conversation_id"] = item_cid
                if item_kind_raw in ("archive", "accept_and_archive") or item.get("archived") is True:
                    r_cur["state"] = "archived"
                elif item_kind_raw == "accept" and not r_cur["state"]:
                    r_cur["state"] = "done"

        # Fallback: reconstruct earlier rounds from previous_conversation_ids if no transition entries existed
        if not transitions:
            prev_cids = [
                str(c).strip()
                for c in (ss_dict.get("previous_conversation_ids") or ms_dict.get("previous_conversation_ids") or [])
                if isinstance(c, str) and str(c).strip() and str(c).strip() != current_cid
            ]
            if prev_cids:
                dedup_prev: List[str] = []
                for c in prev_cids:
                    if c not in dedup_prev:
                        dedup_prev.append(c)
                for p_idx, p_cid in enumerate(dedup_prev, start=1):
                    r_prev = _ensure_round(p_idx)
                    if not r_prev["conversation_id"]:
                        r_prev["conversation_id"] = p_cid
                    r_prev["state"] = "archived"
                    r_prev["old_archived"] = True
                max_seen_round = max(max_seen_round, len(dedup_prev) + 1)

        current_round = max_seen_round
        r_latest = _ensure_round(current_round)
        if current_cid:
            r_latest["conversation_id"] = current_cid
        r_latest["state"] = current_state

        sorted_round_nums = sorted(rounds_map.keys())
        rounds_out: List[Dict[str, Any]] = []

        for pos, r_no in enumerate(sorted_round_nums):
            rmeta = rounds_map[r_no]
            r_cid = str(rmeta.get("conversation_id") or "").strip()
            superseded = r_no < current_round
            if superseded:
                r_state = str(rmeta.get("state") or "archived")
                if rmeta.get("old_archived") is True or r_state not in FLEET_VALID_STATES:
                    r_state = "archived"
            else:
                r_state = current_state

            r_kind = "initial" if pos == 0 and r_no == 1 else _normalize_round_kind(rmeta.get("kind"), "rework")
            r_reason = str(rmeta.get("reason") or "")
            scope_id = f"{slice_id}:r{r_no}"

            fallback_w = None if superseded else (ss_dict.get("workers") if isinstance(ss_dict.get("workers"), list) else None)
            r_scope = _load_lineage_swarm_scope(
                r_cid,
                resolved_brain,
                scope=scope_id,
                is_archived_round=(superseded or r_state == "archived"),
                fallback_workers=fallback_w,
                has_manifest=True,
            )

            fidelity_seen.add(str(r_scope["telemetry_fidelity"]))
            for w in (r_scope.get("adapter_warnings") or []):
                tag = f"{scope_id}:{w}"
                if tag not in lineage_warnings:
                    lineage_warnings.append(tag)

            total_active += r_scope["active_workers"]
            total_retired += r_scope["retired_workers"]
            total_exec += r_scope["exec_workers"]
            total_aux += r_scope["aux_workers"]
            model_switches_all.extend(r_scope["model_switches"])
            if r_scope["retired_workers"] > 0:
                kill_heavy_slices.append(
                    {
                        "scope": scope_id,
                        "retired": r_scope["retired_workers"],
                        "total": r_scope["total_created_workers"],
                    }
                )

            rounds_out.append(
                {
                    "round": r_no,
                    "conversation_id": r_cid,
                    "conversation_uri": f"conversation://{r_cid}" if r_cid else "",
                    "state": r_state,
                    "superseded": superseded,
                    "kind": r_kind,
                    "reason": r_reason,
                    "active_workers": r_scope["active_workers"],
                    "retired_workers": r_scope["retired_workers"],
                    "total_created_workers": r_scope["total_created_workers"],
                    "workers": r_scope["workers"],
                    "collaboration_edges": r_scope["collaboration_edges"],
                    "telemetry_fidelity": r_scope["telemetry_fidelity"],
                    "adapter_warnings": r_scope["adapter_warnings"],
                }
            )

            # Directed mention edges (capped at top 24 per round via _load_lineage_swarm_scope)
            for ce in r_scope["collaboration_edges"]:
                edges_out.append(
                    {
                        "kind": "mention",
                        "slice": slice_id,
                        "round": r_no,
                        "from": ce["from"],
                        "to": ce["to"],
                        "count": ce["count"],
                    }
                )

        round_nodes_total += len(rounds_out)
        if rounds_out:
            first_r = rounds_out[0]["round"]
            edges_out.append(
                {
                    "kind": "fleet_spawn",
                    "from": f"meta:{parent_cid}",
                    "to": f"slice:{slice_id}:r{first_r}",
                }
            )
            for pos in range(len(rounds_out) - 1):
                r_prev_no = rounds_out[pos]["round"]
                r_next_no = rounds_out[pos + 1]["round"]
                tr = transitions.get((r_prev_no, r_next_no)) or {}
                shift_kind = str(tr.get("kind") or rounds_out[pos + 1]["kind"] or "rework")
                shift_reason = str(tr.get("reason") or rounds_out[pos + 1]["reason"] or "")
                edges_out.append(
                    {
                        "kind": "round_shift",
                        "from": f"slice:{slice_id}:r{r_prev_no}",
                        "to": f"slice:{slice_id}:r{r_next_no}",
                        "label": f"{shift_kind} R{r_prev_no}->R{r_next_no}",
                        "reason": shift_reason,
                    }
                )
                rework_transitions_total += 1

        if len(rounds_out) > 1:
            rework_slices.append({"slice": slice_id, "rounds": len(rounds_out)})

        slices_out.append(
            {
                "slice": slice_id,
                "domain": domain,
                "current_round": current_round,
                "current_state": current_state,
                "rounds": rounds_out,
            }
        )

    rework_slices.sort(key=lambda item: (-item["rounds"], item["slice"]))
    kill_heavy_slices.sort(key=lambda item: (-item["retired"], -item["total"], item["scope"]))
    management_tax_pct = round(100.0 * total_aux / max(1, total_exec + total_aux), 1)
    if "degraded" in fidelity_seen:
        lineage_fidelity = "degraded"
    elif "manifest_only" in fidelity_seen:
        lineage_fidelity = "manifest_only"
    else:
        lineage_fidelity = "full"

    return {
        "schema": FLEET_LINEAGE_SCHEMA,
        "fleet_id": fleet_id,
        "meta": meta_obj,
        "totals": {
            "child_sessions": len(slices_out),
            "round_nodes": round_nodes_total,
            "active_workers": total_active,
            "retired_workers": total_retired,
            "total_created_workers": total_active + total_retired,
            "rework_transitions": rework_transitions_total,
            "exec_workers": total_exec,
            "aux_workers": total_aux,
            "management_tax_pct": management_tax_pct,
            "telemetry_fidelity": lineage_fidelity,
            "adapter_warnings": lineage_warnings,
        },
        "slices": slices_out,
        "edges": edges_out,
        "hotspots": {
            "rework_slices": rework_slices,
            "kill_heavy_slices": kill_heavy_slices,
            "model_switches": model_switches_all,
        },
    }


def _probe_conv_disk(brain_root: Path, cid: str) -> Tuple[bool, bool]:
    """Fast O(1) stat check for whether a conversation has a local swarm dir or transcript."""
    c = str(cid or "").strip()
    if not c:
        return (False, False)
    base = feedback.session_root(brain_root, c) / c / ".system_generated"
    has_swarm = (base / "swarm" / "members.json").is_file() or (base / "swarm" / "board.jsonl").is_file()
    has_transcript = (base / "logs" / "transcript.jsonl").is_file()
    return (has_swarm, has_transcript)


def _build_fleet_session_links(fleet_obj: Dict[str, Any], brain_root: Path) -> Dict[str, Any]:
    """Build lightweight disk-backed association map for meta, slices, rounds, and active/retired workers."""
    lg = fleet_obj.get("lineage_graph") if isinstance(fleet_obj.get("lineage_graph"), dict) else {}
    links: Dict[str, Dict[str, Any]] = {}

    def _register(
        cid: str,
        *,
        kind: str,
        label: str,
        scope: str,
        archived: bool = False,
        retired: bool = False,
        parent_cid: str = "",
        delivery_path: str = "",
        handoff_path: str = "",
    ) -> None:
        c = str(cid or "").strip()
        if not c:
            return
        has_sw, has_tr = _probe_conv_disk(brain_root, c)
        cur = links.get(c)
        if cur is None:
            links[c] = {
                "conversation_id": c,
                "kind": kind,
                "label": label,
                "scope": scope,
                "archived": bool(archived),
                "retired": bool(retired),
                "parent_conversation_id": parent_cid,
                "has_swarm": has_sw,
                "has_transcript": has_tr,
                "delivery_path": delivery_path,
                "handoff_path": handoff_path,
            }
        else:
            if delivery_path and not cur.get("delivery_path"):
                cur["delivery_path"] = delivery_path
            if handoff_path and not cur.get("handoff_path"):
                cur["handoff_path"] = handoff_path
            if parent_cid and not cur.get("parent_conversation_id"):
                cur["parent_conversation_id"] = parent_cid

    meta = lg.get("meta") if isinstance(lg.get("meta"), dict) else {}
    parent_cid = str(meta.get("conversation_id") or fleet_obj.get("parent_conversation_id") or "").strip()
    if parent_cid:
        _register(
            parent_cid,
            kind="meta",
            label=str(meta.get("title") or fleet_obj.get("title") or "Meta Queen"),
            scope="meta",
            archived=(str(fleet_obj.get("status") or "") == "archived"),
            retired=False,
            parent_cid="",
        )
    for w in meta.get("workers") or []:
        if isinstance(w, dict) and w.get("conversation_id"):
            _register(
                str(w.get("conversation_id")),
                kind="worker",
                label=str(w.get("name") or "worker"),
                scope="meta",
                archived=False,
                retired=bool(w.get("killed")),
                parent_cid=parent_cid,
            )

    sess_by_slice = {
        str(s.get("slice") or ""): s
        for s in (fleet_obj.get("sessions") or [])
        if isinstance(s, dict) and s.get("slice")
    }
    for sl in lg.get("slices") or []:
        if not isinstance(sl, dict):
            continue
        sl_id = str(sl.get("slice") or "")
        s_rec = sess_by_slice.get(sl_id) or {}
        d_path = str((s_rec.get("delivery") or {}).get("path") or "") if isinstance(s_rec.get("delivery"), dict) else ""
        h_path = str((s_rec.get("handoff") or {}).get("path") or "") if isinstance(s_rec.get("handoff"), dict) else ""
        for rd in sl.get("rounds") or []:
            if not isinstance(rd, dict):
                continue
            r_no = int(rd.get("round") or 1)
            r_cid = str(rd.get("conversation_id") or "").strip()
            r_arch = bool(rd.get("superseded") or str(rd.get("state") or "") == "archived")
            if r_cid:
                _register(
                    r_cid,
                    kind="round",
                    label=f"{sl_id} R{r_no}",
                    scope=f"{sl_id}:r{r_no}",
                    archived=r_arch,
                    retired=False,
                    parent_cid=parent_cid,
                    delivery_path=d_path if not rd.get("superseded") else "",
                    handoff_path=h_path if not rd.get("superseded") else "",
                )
            for w in rd.get("workers") or []:
                if isinstance(w, dict) and w.get("conversation_id"):
                    _register(
                        str(w.get("conversation_id")),
                        kind="worker",
                        label=str(w.get("name") or "worker"),
                        scope=f"{sl_id}:r{r_no}",
                        archived=r_arch,
                        retired=bool(w.get("killed")),
                        parent_cid=r_cid or parent_cid,
                    )

    return links


def scan_fleets(
    brain_root: Optional[Any] = None,
    fleets_registry: Optional[Any] = None,
    query_rpc: bool = False,
    cli_conv_dir: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Scan all registered & brain-discovered SuperSwarm multi-session fleets."""
    resolved_brain = _resolve_brain_root(brain_root)
    resolved_registry = _resolve_fleets_registry(fleets_registry)
    resolved_cli_dir = _resolve_cli_conv_dir(cli_conv_dir)

    manifests = _collect_fleet_manifests(resolved_brain, resolved_registry)
    fleets_out: List[Dict[str, Any]] = []

    for manifest, manifest_path in manifests:
        fleet_id = str(manifest.get("fleet_id") or "").strip()
        fleet_tag = str(manifest.get("fleet_tag") or fleet_id).strip()
        group_id = str(
            manifest.get("conversation_group_id")
            or manifest.get("group_id")
            or f"fleet-{fleet_id}"
        ).strip()
        parent_cid = str(manifest.get("parent_conversation_id") or "").strip()
        project_id = str(manifest.get("project_id") or "").strip()
        contract_path = str(manifest.get("contract_path") or "").strip()
        report_path = str(manifest.get("report_path") or manifest.get("report_md") or "").strip()
        if not report_path and manifest_path:
            cand_report = Path(manifest_path).parent / "FLEET_REPORT.md"
            if cand_report.is_file():
                report_path = str(cand_report)

        raw_sessions = [s for s in (manifest.get("sessions") or []) if isinstance(s, dict)]
        scanned_sessions: List[Dict[str, Any]] = []
        for idx, s_raw in enumerate(raw_sessions):
            scanned_sessions.append(
                _scan_fleet_session(
                    fleet_id=fleet_id,
                    manifest=manifest,
                    session_raw=s_raw,
                    idx=idx,
                    total_sessions=len(raw_sessions),
                    brain_root=resolved_brain,
                    cli_conv_dir=resolved_cli_dir,
                    query_rpc=query_rpc,
                )
            )

        counts: Dict[str, int] = {st: 0 for st in FLEET_VALID_STATES}
        counts["total_sessions"] = len(scanned_sessions)
        counts["pinned"] = 0
        counts["starred"] = 0
        total_workers = 0
        running_workers = 0
        rework_rounds = 0
        gates_summary = {
            "tests_passed": 0,
            "ui_kb": 0,
            "boundary_clean": 0,
            "handoff_ok": 0,
            "all_passed": 0,
            "total": len(scanned_sessions),
        }

        updated_candidates = [str(manifest.get("launched_at") or "")]
        for s in scanned_sessions:
            st = s["state"]
            if st in counts:
                counts[st] += 1
            if s.get("pinned"):
                counts["pinned"] += 1
            if s.get("starred"):
                counts["starred"] += 1
            total_workers += int(s.get("worker_count") or 0)
            running_workers += int(s.get("running_workers") or 0)
            rework_rounds += int(s.get("rework_rounds") or 0)
            g = s.get("gates") or {}
            if g.get("tests_passed"):
                gates_summary["tests_passed"] += 1
            if g.get("ui_kb"):
                gates_summary["ui_kb"] += 1
            if g.get("boundary_clean"):
                gates_summary["boundary_clean"] += 1
            if g.get("handoff_ok"):
                gates_summary["handoff_ok"] += 1
            if g.get("all_passed"):
                gates_summary["all_passed"] += 1
            if s.get("updated_at"):
                updated_candidates.append(str(s["updated_at"]))

        counts["active"] = counts["boot"] + counts["running"] + counts["rework"] + counts["blocked"]
        counts["delivered"] = counts["done"] + counts["archived"]
        total_s = counts["total_sessions"]
        progress_pct = round(counts["delivered"] / total_s * 100) if total_s > 0 else 0
        fleet_status = _rollup_fleet_status(counts)
        updated_at = max((u for u in updated_candidates if u), default=_iso_from_ts(dt.datetime.now(dt.timezone.utc).timestamp()))

        fleet_obj: Dict[str, Any] = {
            "schema": FLEET_SCHEMA,
            "initiator": manifest.get("initiator") or "unknown",
            "executor": "antigravity",
            "fleet_id": fleet_id,
            "fleet_tag": fleet_tag,
            "group_id": group_id,
            "title": _derive_fleet_title(manifest),
            "parent_conversation_id": parent_cid,
            "project_id": project_id,
            "manifest_path": manifest_path,
            "contract_path": contract_path,
            "report_path": report_path,
            "launched_at": str(manifest.get("launched_at") or ""),
            "updated_at": updated_at,
            "status": fleet_status,
            "progress_pct": progress_pct,
            "counts": counts,
            "total_workers": total_workers,
            "running_workers": running_workers,
            "rework_rounds": rework_rounds,
            "gates_summary": gates_summary,
            "sessions": scanned_sessions,
        }
        fleet_obj["heartbeat"] = feedback.heartbeat(fleet_obj, manifest)
        fleet_obj["total_created_workers"] = fleet_obj["heartbeat"]["total_created_workers"]
        fleet_obj["lineage_graph"] = build_fleet_lineage_graph(
            fleet_obj,
            manifest_data=manifest,
            brain_root=resolved_brain,
        )
        fleet_obj["session_links"] = _build_fleet_session_links(fleet_obj, resolved_brain)
        fleets_out.append(fleet_obj)

    # Live campaigns first, then awaiting sign-off, then closed history.
    fleets_out.sort(key=lambda f: (2 if f["status"] in ("running", "boot", "rework", "blocked")
                                   else 1 if f["status"] == "review" else 0,
                                   str(f.get("updated_at") or f.get("launched_at") or "")), reverse=True)

    # Cross-link fleets sharing the same parent_conversation_id (main conversation <-> reclaimed historical waves)
    by_parent: Dict[str, List[Dict[str, Any]]] = {}
    for fl in fleets_out:
        pcid = str(fl.get("parent_conversation_id") or "").strip()
        if pcid:
            by_parent.setdefault(pcid, []).append(fl)

    for fl in fleets_out:
        pcid = str(fl.get("parent_conversation_id") or "").strip()
        cur_fid = str(fl.get("fleet_id") or "")
        siblings = by_parent.get(pcid, []) if pcid else []
        related: List[Dict[str, Any]] = []
        reclaimed: List[Dict[str, Any]] = []
        seen_reclaimed: Set[str] = set()

        for sib in siblings:
            sfid = str(sib.get("fleet_id") or "")
            sc = sib.get("counts") or {}
            slg_tot = ((sib.get("lineage_graph") or {}).get("totals") or {})
            related.append(
                {
                    "fleet_id": sfid,
                    "title": str(sib.get("title") or sfid),
                    "status": str(sib.get("status") or ""),
                    "launched_at": str(sib.get("launched_at") or ""),
                    "updated_at": str(sib.get("updated_at") or ""),
                    "slice_count": int(sc.get("total_sessions") or len(sib.get("sessions") or [])),
                    "archived_count": int(sc.get("archived") or 0),
                    "active_workers": int(slg_tot.get("active_workers") or sib.get("total_workers") or 0),
                    "retired_workers": int(slg_tot.get("retired_workers") or 0),
                    "is_current": sfid == cur_fid,
                }
            )
            # Collect archived/reclaimed sessions from sibling campaigns under the same main conversation
            if sfid != cur_fid:
                sib_links = sib.get("session_links") or {}
                for s in sib.get("sessions") or []:
                    if not isinstance(s, dict):
                        continue
                    scid = str(s.get("conversation_id") or "").strip()
                    if not scid or scid in seen_reclaimed:
                        continue
                    s_state = str(s.get("state") or "")
                    if s.get("archived") or s_state in ("archived", "done"):
                        seen_reclaimed.add(scid)
                        lk = sib_links.get(scid) or {}
                        reclaimed.append(
                            {
                                "fleet_id": sfid,
                                "fleet_title": str(sib.get("title") or sfid),
                                "slice": str(s.get("slice") or ""),
                                "domain": str(s.get("domain") or ""),
                                "round": int(s.get("round") or 1),
                                "state": s_state or "archived",
                                "conversation_id": scid,
                                "conversation_uri": f"conversation://{scid}",
                                "worker_count": int(s.get("worker_count") or 0),
                                "has_swarm": bool(lk.get("has_swarm")),
                                "has_transcript": bool(lk.get("has_transcript")),
                                "delivery_path": str((s.get("delivery") or {}).get("path") or ""),
                                "handoff_path": str((s.get("handoff") or {}).get("path") or ""),
                                "source": "sibling_campaign",
                            }
                        )

        # Also include superseded historical rounds inside the current fleet
        cur_links = fl.get("session_links") or {}
        cur_lg = fl.get("lineage_graph") or {}
        for sl in cur_lg.get("slices") or []:
            if not isinstance(sl, dict):
                continue
            for rd in sl.get("rounds") or []:
                if not isinstance(rd, dict):
                    continue
                rcid = str(rd.get("conversation_id") or "").strip()
                if not rcid or rcid in seen_reclaimed:
                    continue
                if rd.get("superseded") or str(rd.get("state") or "") == "archived":
                    seen_reclaimed.add(rcid)
                    lk = cur_links.get(rcid) or {}
                    reclaimed.append(
                        {
                            "fleet_id": cur_fid,
                            "fleet_title": str(fl.get("title") or cur_fid),
                            "slice": str(sl.get("slice") or ""),
                            "domain": str(sl.get("domain") or ""),
                            "round": int(rd.get("round") or 1),
                            "state": str(rd.get("state") or "archived"),
                            "conversation_id": rcid,
                            "conversation_uri": f"conversation://{rcid}",
                            "worker_count": int(rd.get("total_created_workers") or 0),
                            "has_swarm": bool(lk.get("has_swarm")),
                            "has_transcript": bool(lk.get("has_transcript")),
                            "delivery_path": str(lk.get("delivery_path") or ""),
                            "handoff_path": str(lk.get("handoff_path") or ""),
                            "reason": str(rd.get("reason") or ""),
                            "source": "superseded_round" if rd.get("superseded") else "archived_slice",
                        }
                    )

        fl["related_fleets"] = related
        fl["reclaimed_sessions"] = reclaimed

    return fleets_out


def summarize_fleets_history(fleets: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute cross-campaign historical totals across active and archived fleets."""
    total_fleets = len(fleets or [])
    archived_fleets = 0
    total_sessions = 0
    delivered_sessions = 0
    archived_sessions = 0
    active_sessions = 0
    total_workers = 0
    total_active_workers = 0
    total_retired_workers = 0
    running_workers = 0
    total_rework_rounds = 0
    for f in fleets or []:
        if not isinstance(f, dict):
            continue
        if str(f.get("status") or "") == "archived":
            archived_fleets += 1
        c = f.get("counts") or {}
        ts = int(c.get("total_sessions") or len(f.get("sessions") or []))
        deliv = int(c.get("delivered") if c.get("delivered") is not None else (int(c.get("done") or 0) + int(c.get("archived") or 0)))
        arch = int(c.get("archived") or 0)
        act = int(c.get("active") if c.get("active") is not None else (int(c.get("boot") or 0) + int(c.get("running") or 0) + int(c.get("rework") or 0) + int(c.get("blocked") or 0)))
        total_sessions += ts
        delivered_sessions += deliv
        archived_sessions += arch
        active_sessions += act
        total_workers += int(f.get("total_workers") or 0)
        lg = f.get("lineage_graph")
        lg_totals = lg.get("totals") if isinstance(lg, dict) and isinstance(lg.get("totals"), dict) else None
        if lg_totals is not None:
            total_active_workers += int(lg_totals.get("active_workers") or 0)
            total_retired_workers += int(lg_totals.get("retired_workers") or 0)
        else:
            total_active_workers += int(f.get("total_workers") or 0)
        running_workers += int(f.get("running_workers") or 0)
        total_rework_rounds += int(f.get("rework_rounds") or 0)
    archive_rate_pct = round(archived_sessions / total_sessions * 100) if total_sessions > 0 else 0
    return {
        "total_fleets": total_fleets,
        "active_fleets": max(0, total_fleets - archived_fleets),
        "archived_fleets": archived_fleets,
        "total_sessions": total_sessions,
        "delivered_sessions": delivered_sessions,
        "archived_sessions": archived_sessions,
        "active_sessions": active_sessions,
        "total_workers": total_workers,
        "total_active_workers": total_active_workers,
        "total_retired_workers": total_retired_workers,
        "running_workers": running_workers,
        "total_rework_rounds": total_rework_rounds,
        "archive_rate_pct": archive_rate_pct,
    }


def find_active_fleet(
    fleets: List[Dict[str, Any]],
    swarm_id: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Locate the fleet matching a swarm_id (fleet, parent, active/archived child, worker, or retired session)."""
    target = str(swarm_id or "").strip()
    if not target or not fleets:
        return None

    def _matches_id(candidate: Any) -> bool:
        cid = str(candidate or "").strip()
        if not cid:
            return False
        return cid == target or (len(target) >= 8 and cid.startswith(target))

    def _fleet_matches(fleet: Dict[str, Any]) -> bool:
        if _matches_id(fleet.get("fleet_id")) or _matches_id(fleet.get("parent_conversation_id")):
            return True
        for sess in fleet.get("sessions") or []:
            if _matches_id(sess.get("conversation_id")):
                return True
            if _matches_id((sess.get("handoff") or {}).get("session_id")):
                return True
            for prev_cid in (sess.get("previous_conversation_ids") or []):
                if _matches_id(prev_cid):
                    return True
            for hist in (sess.get("rework_history") or []):
                if not isinstance(hist, dict):
                    continue
                for k in ("session_id", "previous_conversation_id", "conversation_id", "new_conversation_id"):
                    if _matches_id(hist.get(k)):
                        return True
            for w in sess.get("workers") or []:
                if isinstance(w, dict) and _matches_id(w.get("conversation_id")):
                    return True
        lg = fleet.get("lineage_graph")
        if isinstance(lg, dict):
            meta = lg.get("meta")
            if isinstance(meta, dict):
                if _matches_id(meta.get("conversation_id")):
                    return True
                for w in meta.get("workers") or []:
                    if isinstance(w, dict) and _matches_id(w.get("conversation_id")):
                        return True
            for sl in lg.get("slices") or []:
                if not isinstance(sl, dict):
                    continue
                for rd in sl.get("rounds") or []:
                    if not isinstance(rd, dict):
                        continue
                    if _matches_id(rd.get("conversation_id")):
                        return True
                    for w in rd.get("workers") or []:
                        if isinstance(w, dict) and _matches_id(w.get("conversation_id")):
                            return True
        return False

    matches = [fl for fl in fleets if isinstance(fl, dict) and _fleet_matches(fl)]
    if not matches:
        return None
    # Exact fleet_id match always wins
    for fl in matches:
        if str(fl.get("fleet_id") or "") == target:
            return fl
    # Prefer non-archived fleet when same parent_conversation_id spawned multiple waves
    active_match = next((fl for fl in matches if str(fl.get("status") or "") != "archived"), None)
    return active_match or matches[0]


def validate_fleet(
    fleet: Dict[str, Any],
    target_slice: Optional[str] = None,
) -> Dict[str, Any]:
    """Run read-only Layer-3 gate validation across fleet slices."""
    sessions = fleet.get("sessions") or []
    if target_slice:
        sessions = [s for s in sessions if s.get("slice") == target_slice]
    results: List[Dict[str, Any]] = []
    passed = 0
    for s in sessions:
        g = s.get("gates") or {}
        details = g.get("details") or {}
        issues: List[str] = []
        if not g.get("handoff_ok"):
            issues.append(f"handoff_ok failed ({(details.get('handoff_ok') or {}).get('label', 'missing')})")
        if not g.get("tests_passed"):
            issues.append(f"tests_passed failed ({(details.get('tests_passed') or {}).get('label', 'fail')})")
        if not g.get("ui_kb"):
            issues.append(f"ui_kb failed ({(details.get('ui_kb') or {}).get('label', 'fail')})")
        if not g.get("boundary_clean"):
            viol = (details.get("boundary_clean") or {}).get("violated_files") or []
            issues.append(f"boundary_clean failed ({', '.join(viol) or 'violation'})")
        missing = (details.get("boundary_clean") or {}).get("missing_files") or []
        if missing:
            issues.append(f"missing files_created: {len(missing)}")
        slice_ok = len(issues) == 0
        if slice_ok:
            passed += 1
        results.append(
            {
                "slice": s.get("slice"),
                "label": s.get("label"),
                "state": s.get("state"),
                "round": s.get("round"),
                "ok": slice_ok,
                "gates": {
                    "tests_passed": bool(g.get("tests_passed")),
                    "ui_kb": bool(g.get("ui_kb")),
                    "boundary_clean": bool(g.get("boundary_clean")),
                    "handoff_ok": bool(g.get("handoff_ok")),
                },
                "issues": issues,
            }
        )
    total = len(results)
    return {
        "ok": total > 0 and passed == total,
        "fleet_id": fleet.get("fleet_id"),
        "passed": passed,
        "failed": total - passed,
        "total": total,
        "slices": results,
    }


def build_fleet_report_markdown(fleet: Dict[str, Any]) -> str:
    """Render a Layer-4 FLEET_REPORT.md summary from a scanned fleet object."""
    counts = fleet.get("counts") or {}
    lines: List[str] = [
        f"# SuperSwarm Fleet Report — {fleet.get('title') or fleet.get('fleet_id')}",
        "",
        f"- **Fleet ID**: `{fleet.get('fleet_id')}`",
        f"- **Group ID**: `{fleet.get('group_id')}`",
        f"- **Parent Conversation**: `conversation://{fleet.get('parent_conversation_id')}`",
        f"- **Status**: `{fleet.get('status')}` ({fleet.get('progress_pct', 0)}% · {counts.get('delivered', 0)}/{counts.get('total_sessions', 0)} delivered)",
        f"- **Workers**: {fleet.get('total_workers', 0)} total ({fleet.get('running_workers', 0)} active) · Rework rounds: {fleet.get('rework_rounds', 0)}",
        f"- **Updated**: `{fleet.get('updated_at')}`",
        "",
        "## Slice Delivery Matrix",
        "",
        "| Slice | State | Round | Workers | Tests | UI-KB | Boundary | Handoff | Conversation |",
        "| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- | :--- |",
    ]
    for s in fleet.get("sessions") or []:
        gd = (s.get("gates") or {}).get("details") or {}
        t_lbl = (gd.get("tests_passed") or {}).get("label", "-")
        u_lbl = (gd.get("ui_kb") or {}).get("label", "-")
        b_lbl = (gd.get("boundary_clean") or {}).get("label", "-")
        h_lbl = (gd.get("handoff_ok") or {}).get("label", "-")
        cid = s.get("conversation_id") or ""
        lines.append(
            f"| {s.get('label')} (`{s.get('slice')}`) | {s.get('state_badge')} `{s.get('state')}` "
            f"| R{s.get('round', 1)} | {s.get('worker_count', 0)} | {t_lbl} | {u_lbl} | {b_lbl} | {h_lbl} "
            f"| [{s.get('short_id')}](conversation://{cid}) |"
        )
    lines.append("")
    lines.append("## Evidence & Rework Trajectory")
    lines.append("")
    for s in fleet.get("sessions") or []:
        lines.append(f"### {s.get('label')} (`{s.get('slice')}`)")
        ho = s.get("handoff") or {}
        if ho.get("path"):
            lines.append(f"- Handoff (`{ho.get('schema') or 'missing'}`): `{ho.get('path')}`")
        dlv = s.get("delivery") or {}
        if dlv.get("exists") and dlv.get("path"):
            lines.append(f"- Delivery Card: `{dlv.get('path')}`")
        shots = s.get("screenshots") or []
        if shots:
            lines.append(f"- Screenshots ({len(shots)}): " + ", ".join(f"`{sh.get('name')}`" for sh in shots[:8]))
        for h in s.get("rework_history") or []:
            lines.append(f"- [R{h.get('round', 1)} · {h.get('verdict')}] {h.get('summary')}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
