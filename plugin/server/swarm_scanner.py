"""Read-only zero-dependency scanner for Google Antigravity native Swarm sessions.

Reads local sessions from `~/.gemini/antigravity/brain/*/.system_generated/swarm/`
(overridable via `brain_root` argument or `SUPERSWARM_BRAIN_ROOT` env var) and
falls back to the bundled repository demo swarm (`examples/sample-swarm-turbo-11`)
when no local sessions exist or when explicitly requested.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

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
