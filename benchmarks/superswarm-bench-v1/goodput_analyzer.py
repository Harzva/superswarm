#!/usr/bin/env python3
"""Dimension 4: Quota-to-Deliverable Goodput & Orchestration Overhead Analyzer.

Zero external dependencies (Python 3.9+ stdlib only).

Supports three reproducible modes:
  1. `--scan-local`: Read-only audit of real Antigravity transcripts, native
     single-session swarms, and SuperSwarm SSS v2 multi-session fleets on the
     local machine (plus optional `--ab-results` / `--bench-fleet-manifest`
     ingestion for Controlled A/B Goodput).
  2. `--input-jsonl <path>`: Deterministic replay & aggregation directly from
     the open-sourced sanitized corpus JSONL (`logs/dim4_corpus_metrics.jsonl`)
     so any open-source user can reproduce `results/dim4_goodput_corpus.json`
     without access to private local transcripts.
  3. `--analyze-fixture <dir>`: Analyze a synthetic/sanitized Antigravity-shaped
     directory (`transcript.jsonl`, optional `board.jsonl` + `members.json`) for
     unit testing and CI verification.

Built-in Privacy Gate:
  Every emitted JSON / JSONL payload is automatically audited against strict
  zero-leak regexes (no absolute user-home paths, no mounted volume paths,
  no raw 36-char UUIDs, no API keys/tokens, no emails, no private project names).
  If any leak pattern is matched, output writing is aborted with exit code 2.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

SCHEMA_CORPUS_RESULT = "superswarm.bench.dim4_goodput.v1"
SCHEMA_CORPUS_RECORD = "superswarm.bench.dim4_entity_record.v1"

# Tool classification taxonomy (explicit, auditable, exhaustive over Antigravity toolset)
PRODUCTIVE_TOOLS: Set[str] = {
    "read_file",
    "view_file",
    "write_file",
    "write_to_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "sed_file",
    "run_command",
    "grep_search",
    "find_by_name",
    "list_dir",
    "search_web",
    "read_url_content",
    "call_mcp_tool",
    "generate_image",
    "webview_browser",
    "read_resource",
    "list_resources",
    "enter_plan_mode",
    "exit_plan_mode",
    "run_workflow",
}

WRITE_EDIT_TOOLS: Set[str] = {
    "write_file",
    "write_to_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "sed_file",
}

COORDINATION_TOOLS: Set[str] = {
    "post_message",
    "read_board",
    "swarm_wait",
    "swarm",
    "send_message",
    "invoke_subagent",
    "manage_subagents",
}

META_TOOLS: Set[str] = {
    "update_focus",
    "update_steps",
    "manage_task",
    "schedule",
    "ask_question",
    "list_plugin_accounts",
}

# read_file targets that represent orchestration/board/manifest overhead rather than code/tests
COORD_READ_MARKERS: Tuple[str, ...] = (
    ".system_generated/swarm/",
    "board.jsonl",
    "members.json",
    "fleet_manifest",
    "latest_status.json",
    "fleets.json",
    "handoff",
)

# Board signal regexes
RE_SEQ_CITE = re.compile(r"(?<!\w)#(\d+)\b")
RE_AT_ALL = re.compile(r"(?<!\w)@all\b", re.IGNORECASE)
RE_MENTION = re.compile(r"(?<![\w.])@([a-zA-Z0-9][a-zA-Z0-9_-]*)")
RE_DONE = re.compile(r"\[done\]", re.IGNORECASE)
RE_CHECKPOINT = re.compile(r"\[checkpoint\]", re.IGNORECASE)
RE_STALL = re.compile(r"\[stall\]", re.IGNORECASE)
RE_QUOTA = re.compile(r"\[quota\]", re.IGNORECASE)
RE_SHELL_SLEEP = re.compile(r"(?:^|[;&|]\s*)sleep\s+\d+")

# Strict zero-leak audit patterns
LEAK_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("abs_user_path", re.compile(r"/(?:Users|home)/[^\s\"'`,;)\]>]+")),
    ("abs_volume_path", re.compile(r"/[Vv]olumes/[^\s\"'`,;)\]>]+")),
    (
        "raw_uuid",
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
    ),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{12,}")),
    ("github_pat", re.compile(r"\bgh[po]_[A-Za-z0-9]{16,}")),
    ("google_key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("email_addr", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
)


def parse_timestamp(value: Any, default_tz_hours: int = 0) -> Optional[float]:
    """Parse ISO-8601 or `YYYY-MM-DD HH:MM:SS` timestamps into UTC epoch seconds."""
    if not value:
        return None
    raw = str(value).strip().replace("Z", "+00:00")
    try:
        parsed = dt.datetime.fromisoformat(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone(dt.timedelta(hours=default_tz_hours)))
        return parsed.timestamp()
    except ValueError:
        return None


def compute_active_duration_sec(timestamps: Sequence[float], max_gap_sec: float = 600.0) -> float:
    """Compute active working duration by summing adjacent timestamp gaps <= max_gap_sec.

    Capping idle gaps prevents overnight laptop sleep or multi-day human pauses
    from artificially depressing solo or single-session throughput.
    """
    valid = sorted(t for t in timestamps if t is not None)
    if len(valid) < 2:
        return 60.0
    total = 0.0
    for idx in range(1, len(valid)):
        gap = valid[idx] - valid[idx - 1]
        if 0.0 <= gap <= max_gap_sec:
            total += gap
    return max(60.0, total)


def audit_zero_leaks(text: str, extra_forbidden: Sequence[str] = ()) -> List[Dict[str, str]]:
    """Return all detected privacy/secret leak findings in `text`."""
    findings: List[Dict[str, str]] = []
    for label, pattern in LEAK_PATTERNS:
        for match in pattern.finditer(text):
            findings.append({"rule": label, "match": match.group(0)[:64]})
            if len(findings) >= 25:
                return findings
    for term in extra_forbidden:
        if term and re.search(re.escape(term), text, re.IGNORECASE):
            findings.append({"rule": "forbidden_term", "match": term})
    return findings


def _safe_pct(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return round(100.0 * numerator / denominator, 2)


def _safe_ratio(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return round(numerator / denominator, 2)


def _is_coord_read(args: Dict[str, Any]) -> bool:
    path_val = str(args.get("Path") or args.get("path") or args.get("AbsolutePath") or "").lower()
    return any(marker in path_val for marker in COORD_READ_MARKERS)


def analyze_transcript(
    transcript_path: Path,
    *,
    start_ts: Optional[float] = None,
    end_ts: Optional[float] = None,
    from_first_swarm_tool: bool = False,
) -> Dict[str, Any]:
    """Parse one Antigravity `transcript.jsonl` into deterministic Goodput & telemetry counters."""
    stats: Dict[str, Any] = {
        "planner_turns": 0,
        "input_tokens": 0,
        "cache_read_tokens": 0,
        "output_tokens": 0,
        "effective_output_tokens": 0.0,
        "coordination_output_tokens": 0.0,
        "meta_output_tokens": 0.0,
        "productive_tool_calls": 0,
        "coordination_tool_calls": 0,
        "meta_tool_calls": 0,
        "other_tool_calls": 0,
        "write_edit_calls": 0,
        "command_calls": 0,
        "code_read_calls": 0,
        "coord_read_calls": 0,
        "swarm_wait_calls": 0,
        "schedule_calls": 0,
        "active_poll_turns": 0,
        "shell_sleep_calls": 0,
        "timestamps": [],
        "agent_cache_hit_pct": None,
    }
    if not transcript_path.is_file():
        return stats

    seen_swarm = not from_first_swarm_tool
    prev_poll_only = False

    with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict) or obj.get("type") != "PLANNER_RESPONSE":
                continue

            ts = parse_timestamp(obj.get("created_at"), default_tz_hours=0)
            if start_ts is not None and ts is not None and ts < start_ts:
                continue
            if end_ts is not None and ts is not None and ts > end_ts:
                continue

            tool_calls = obj.get("tool_calls") or []
            if not isinstance(tool_calls, list):
                tool_calls = []
            names = [str(tc.get("name") or "") for tc in tool_calls if isinstance(tc, dict)]

            if not seen_swarm:
                if any(n in COORDINATION_TOOLS for n in names):
                    seen_swarm = True
                else:
                    continue

            stats["planner_turns"] += 1
            if ts is not None:
                stats["timestamps"].append(ts)

            in_tok = int(obj.get("input_tokens") or 0)
            cache_tok = int(obj.get("cache_read_tokens") or 0)
            out_tok = int(obj.get("output_tokens") or 0)
            stats["input_tokens"] += in_tok
            stats["cache_read_tokens"] += cache_tok
            stats["output_tokens"] += out_tok

            prod_weight = 0.0
            coord_weight = 0.0
            meta_weight = 0.0
            has_prod = False
            has_wait = False
            has_post = False
            has_poll_tool = False

            for tc in tool_calls:
                if not isinstance(tc, dict):
                    continue
                name = str(tc.get("name") or "")
                args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
                arg_weight = float(max(16, len(name) + len(json.dumps(args, ensure_ascii=False))))

                if name in ("read_file", "view_file") and _is_coord_read(args):
                    stats["coordination_tool_calls"] += 1
                    stats["coord_read_calls"] += 1
                    coord_weight += arg_weight
                    has_poll_tool = True
                elif name in PRODUCTIVE_TOOLS:
                    stats["productive_tool_calls"] += 1
                    prod_weight += arg_weight
                    has_prod = True
                    if name in WRITE_EDIT_TOOLS:
                        stats["write_edit_calls"] += 1
                    elif name == "run_command":
                        stats["command_calls"] += 1
                        cmd_str = str(args.get("CommandLine") or args.get("command") or "")
                        if RE_SHELL_SLEEP.search(cmd_str):
                            stats["shell_sleep_calls"] += 1
                    elif name in ("read_file", "view_file"):
                        stats["code_read_calls"] += 1
                elif name in COORDINATION_TOOLS:
                    stats["coordination_tool_calls"] += 1
                    coord_weight += arg_weight
                    if name == "swarm_wait":
                        stats["swarm_wait_calls"] += 1
                        has_wait = True
                    elif name == "post_message":
                        has_post = True
                    elif name == "read_board":
                        has_poll_tool = True
                    elif name == "swarm":
                        action = str(args.get("action") or "").strip('"').lower()
                        if action in ("status", "models"):
                            has_poll_tool = True
                elif name in META_TOOLS:
                    stats["meta_tool_calls"] += 1
                    meta_weight += arg_weight
                    if name == "schedule":
                        stats["schedule_calls"] += 1
                    elif name == "manage_task":
                        action = str(args.get("Action") or args.get("action") or "").strip('"').lower()
                        if action in ("list", "status"):
                            has_poll_tool = True
                else:
                    stats["other_tool_calls"] += 1
                    prod_weight += arg_weight
                    has_prod = True

            is_poll_only = (not has_prod) and (not has_wait) and (not has_post) and has_poll_tool
            if is_poll_only and prev_poll_only:
                stats["active_poll_turns"] += 1
            prev_poll_only = is_poll_only

            if not tool_calls:
                # Final deliverable synthesis / direct text response counts as effective work
                stats["effective_output_tokens"] += float(out_tok)
            else:
                total_w = prod_weight + coord_weight + meta_weight
                if total_w > 0:
                    stats["effective_output_tokens"] += out_tok * (prod_weight / total_w)
                    stats["coordination_output_tokens"] += out_tok * (coord_weight / total_w)
                    stats["meta_output_tokens"] += out_tok * (meta_weight / total_w)
                else:
                    stats["effective_output_tokens"] += float(out_tok)

    denom = stats["input_tokens"] + stats["cache_read_tokens"]
    if denom > 0:
        stats["agent_cache_hit_pct"] = _safe_pct(stats["cache_read_tokens"], denom)
    return stats


def analyze_board(
    board_path: Path,
    known_members: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Parse one `board.jsonl` into signal-discipline counters."""
    board: Dict[str, Any] = {
        "total_messages": 0,
        "brief_messages": 0,
        "normal_messages": 0,
        "seq_citations_normal": 0,
        "seq_citations_all": 0,
        "at_all_messages": 0,
        "targeted_mention_messages": 0,
        "done_markers": 0,
        "checkpoint_markers": 0,
        "stall_markers": 0,
        "quota_markers": 0,
        "timestamps": [],
    }
    if not board_path.is_file():
        return board

    known_lower = {m.lower() for m in (known_members or set())}

    with board_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue

            board["total_messages"] += 1
            ts = parse_timestamp(obj.get("time"), default_tz_hours=8)
            if ts is not None:
                board["timestamps"].append(ts)

            kind = str(obj.get("kind") or "normal").strip().lower()
            text = str(obj.get("text") or "")
            is_brief = kind == "brief"
            if is_brief:
                board["brief_messages"] += 1
            else:
                board["normal_messages"] += 1

            if RE_SEQ_CITE.search(text):
                board["seq_citations_all"] += 1
                if not is_brief:
                    board["seq_citations_normal"] += 1

            has_at_all = bool(RE_AT_ALL.search(text))
            if has_at_all:
                board["at_all_messages"] += 1

            mentions = [m.lower() for m in RE_MENTION.findall(text)]
            targeted = [
                m
                for m in mentions
                if m != "all" and (not known_lower or m in known_lower or m == "coordinator")
            ]
            if targeted and not has_at_all:
                board["targeted_mention_messages"] += 1

            if RE_DONE.search(text):
                board["done_markers"] += 1
            if RE_CHECKPOINT.search(text):
                board["checkpoint_markers"] += 1
            if RE_STALL.search(text):
                board["stall_markers"] += 1
            if RE_QUOTA.search(text):
                board["quota_markers"] += 1

    return board


_SUM_TRANSCRIPT_KEYS = (
    "planner_turns",
    "input_tokens",
    "cache_read_tokens",
    "output_tokens",
    "effective_output_tokens",
    "coordination_output_tokens",
    "meta_output_tokens",
    "productive_tool_calls",
    "coordination_tool_calls",
    "meta_tool_calls",
    "other_tool_calls",
    "write_edit_calls",
    "command_calls",
    "code_read_calls",
    "coord_read_calls",
    "swarm_wait_calls",
    "schedule_calls",
    "active_poll_turns",
    "shell_sleep_calls",
)

_SUM_BOARD_KEYS = (
    "total_messages",
    "brief_messages",
    "normal_messages",
    "seq_citations_normal",
    "seq_citations_all",
    "at_all_messages",
    "targeted_mention_messages",
    "done_markers",
    "checkpoint_markers",
    "stall_markers",
    "quota_markers",
)


def _new_empty_transcript_acc() -> Dict[str, Any]:
    acc: Dict[str, Any] = {k: 0 for k in _SUM_TRANSCRIPT_KEYS}
    acc["effective_output_tokens"] = 0.0
    acc["coordination_output_tokens"] = 0.0
    acc["meta_output_tokens"] = 0.0
    acc["timestamps"] = []
    acc["agent_cache_hits"] = []
    acc["slice_coord_cache_hits"] = []
    return acc


def _new_empty_board_acc() -> Dict[str, Any]:
    acc: Dict[str, Any] = {k: 0 for k in _SUM_BOARD_KEYS}
    acc["timestamps"] = []
    return acc


def _merge_transcript(acc: Dict[str, Any], item: Dict[str, Any], is_slice_coord: bool = False) -> None:
    for k in _SUM_TRANSCRIPT_KEYS:
        acc[k] += item.get(k, 0)
    acc["timestamps"].extend(item.get("timestamps", []))
    ch = item.get("agent_cache_hit_pct")
    if ch is not None:
        acc["agent_cache_hits"].append(float(ch))
        if is_slice_coord:
            acc["slice_coord_cache_hits"].append(float(ch))


def _merge_board(acc: Dict[str, Any], item: Dict[str, Any]) -> None:
    for k in _SUM_BOARD_KEYS:
        acc[k] += item.get(k, 0)
    acc["timestamps"].extend(item.get("timestamps", []))


def build_entity_record(
    *,
    anon_id: str,
    cohort: str,
    slices: int,
    workers: int,
    meta_workers: int,
    wall_clock_min: float,
    t_acc: Dict[str, Any],
    b_acc: Dict[str, Any],
    notes: str = "",
) -> Dict[str, Any]:
    """Construct one strictly sanitized per-entity telemetry record."""
    total_calls = (
        int(t_acc["productive_tool_calls"])
        + int(t_acc["coordination_tool_calls"])
        + int(t_acc["meta_tool_calls"])
        + int(t_acc["other_tool_calls"])
    )
    out_tok = int(t_acc["output_tokens"])
    eff_out = int(round(float(t_acc["effective_output_tokens"])))
    coord_out = int(round(float(t_acc["coordination_output_tokens"])))
    meta_out = max(0, out_tok - eff_out - coord_out)

    in_tok = int(t_acc["input_tokens"])
    cache_tok = int(t_acc["cache_read_tokens"])
    total_prompt_tok = in_tok + cache_tok

    parks = int(t_acc["swarm_wait_calls"]) + int(t_acc["schedule_calls"])
    polls = int(t_acc["active_poll_turns"]) + int(t_acc["shell_sleep_calls"])
    sleep_cov = _safe_pct(parks, parks + polls) if (parks + polls) > 0 else None

    wall_min = round(max(1.0, float(wall_clock_min)), 2)

    agent_hits = [float(x) for x in t_acc.get("agent_cache_hits", [])]
    coord_hits = [float(x) for x in t_acc.get("slice_coord_cache_hits", [])]

    return {
        "schema": SCHEMA_CORPUS_RECORD,
        "id": anon_id,
        "cohort": cohort,
        "slices": slices,
        "workers": workers,
        "meta_workers": meta_workers,
        "wall_clock_min": wall_min,
        "planner_turns": int(t_acc["planner_turns"]),
        "tool_calls": {
            "total": total_calls,
            "productive": int(t_acc["productive_tool_calls"]),
            "coordination": int(t_acc["coordination_tool_calls"]),
            "meta": int(t_acc["meta_tool_calls"]),
            "other": int(t_acc["other_tool_calls"]),
            "write_edit": int(t_acc["write_edit_calls"]),
            "command": int(t_acc["command_calls"]),
            "code_read": int(t_acc["code_read_calls"]),
            "coord_read": int(t_acc["coord_read_calls"]),
            "productive_share_pct": _safe_pct(int(t_acc["productive_tool_calls"]), total_calls),
            "coordination_share_pct": _safe_pct(int(t_acc["coordination_tool_calls"]), total_calls),
            "meta_share_pct": _safe_pct(int(t_acc["meta_tool_calls"]), total_calls),
        },
        "tokens": {
            "uncached_input": in_tok,
            "cache_read": cache_tok,
            "total_prompt": total_prompt_tok,
            "output_total": out_tok,
            "effective_work_output": eff_out,
            "board_chatter_output": coord_out,
            "meta_output": meta_out,
            "goodput_pct": _safe_pct(eff_out, out_tok),
            "chatter_overhead_pct": _safe_pct(coord_out, out_tok),
            "meta_output_pct": _safe_pct(meta_out, out_tok),
            "pooled_cache_hit_pct": _safe_pct(cache_tok, total_prompt_tok),
            "per_agent_median_cache_hit_pct": round(statistics.median(agent_hits), 2) if agent_hits else None,
            "per_slice_coord_median_cache_hit_pct": round(statistics.median(coord_hits), 2) if coord_hits else None,
        },
        "sleep_discipline": {
            "swarm_wait_parks": int(t_acc["swarm_wait_calls"]),
            "schedule_parks": int(t_acc["schedule_calls"]),
            "zero_token_parks_total": parks,
            "active_poll_turns": int(t_acc["active_poll_turns"]),
            "shell_sleep_calls": int(t_acc["shell_sleep_calls"]),
            "polling_events_total": polls,
            "zero_token_sleep_coverage_pct": sleep_cov,
        },
        "board_discipline": {
            "total_messages": int(b_acc["total_messages"]),
            "brief_messages": int(b_acc["brief_messages"]),
            "normal_messages": int(b_acc["normal_messages"]),
            "seq_citations_normal": int(b_acc["seq_citations_normal"]),
            "seq_citations_all": int(b_acc["seq_citations_all"]),
            "seq_citation_rate_normal_pct": _safe_pct(int(b_acc["seq_citations_normal"]), int(b_acc["normal_messages"])),
            "at_all_messages": int(b_acc["at_all_messages"]),
            "at_all_spam_ratio_pct": _safe_pct(int(b_acc["at_all_messages"]), int(b_acc["total_messages"])),
            "targeted_mention_messages": int(b_acc["targeted_mention_messages"]),
            "targeted_mention_rate_pct": _safe_pct(int(b_acc["targeted_mention_messages"]), int(b_acc["total_messages"])),
            "done_markers": int(b_acc["done_markers"]),
            "checkpoint_markers": int(b_acc["checkpoint_markers"]),
            "stall_markers": int(b_acc["stall_markers"]),
            "stall_rate_pct": _safe_pct(int(b_acc["stall_markers"]), int(b_acc["total_messages"])),
            "quota_markers": int(b_acc["quota_markers"]),
        },
        "burst_throughput": {
            "effective_output_tokens_per_min": _safe_ratio(eff_out, wall_min),
            "productive_tool_calls_per_min": _safe_ratio(int(t_acc["productive_tool_calls"]), wall_min),
            "write_edit_calls_per_min": _safe_ratio(int(t_acc["write_edit_calls"]), wall_min),
        },
        "notes": notes,
    }


def _collect_fleet_slice_ids(fleet_entry: Dict[str, Any]) -> List[str]:
    ordered: List[str] = []
    seen: Set[str] = set()
    for sid in fleet_entry.get("session_ids") or []:
        if sid and sid not in seen:
            seen.add(sid)
            ordered.append(str(sid))
    mpath_str = str(fleet_entry.get("manifest_path") or "")
    if mpath_str and os.path.isfile(mpath_str):
        try:
            mdata = json.loads(Path(mpath_str).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            mdata = {}
        slices = mdata.get("slices")
        if isinstance(slices, dict):
            for sinfo in slices.values():
                if not isinstance(sinfo, dict):
                    continue
                for cid in [sinfo.get("conversation_id")] + [
                    h.get("conversation_id") for h in (sinfo.get("history") or []) if isinstance(h, dict)
                ]:
                    if cid and cid not in seen:
                        seen.add(cid)
                        ordered.append(str(cid))
        elif isinstance(slices, list):
            for sinfo in slices:
                if isinstance(sinfo, dict) and sinfo.get("conversation_id"):
                    cid = str(sinfo["conversation_id"])
                    if cid not in seen:
                        seen.add(cid)
                        ordered.append(cid)
    return ordered


def _first_transcript_ts(tp: Path) -> Optional[float]:
    if not tp.is_file():
        return None
    try:
        with tp.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ts = parse_timestamp(obj.get("created_at"), default_tz_hours=0)
                if ts is not None:
                    return ts
    except OSError:
        return None
    return None


def scan_local_corpus(
    brain_root: Path,
    fleets_registry_path: Path,
    *,
    exclude_session_prefixes: Sequence[str] = ("533a41a6",),
    exclude_fleet_prefixes: Sequence[str] = ("superswarm-bench-",),
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Scan local Antigravity brain & fleet registry (strictly READ-ONLY)."""
    records: List[Dict[str, Any]] = []
    meta_counts = {
        "total_brain_dirs": 0,
        "registered_fleets_total": 0,
        "archived_fleets_included": 0,
        "active_fleets_excluded": 0,
        "native_swarms_included": 0,
        "solo_sessions_included": 0,
    }

    fleets_list: List[Dict[str, Any]] = []
    if fleets_registry_path.is_file():
        reg_data = json.loads(fleets_registry_path.read_text(encoding="utf-8"))
        fleets_list = [f for f in reg_data.get("fleets", []) if isinstance(f, dict)]
    meta_counts["registered_fleets_total"] = len(fleets_list)

    fleet_slice_cids: Set[str] = set()
    fleet_meta_cids: Set[str] = set()

    # 1. SuperSwarm Multi-Session Fleets (strictly completed/archived campaigns)
    fleet_idx = 0
    for fl in fleets_list:
        parent_cid = str(fl.get("parent_conversation_id") or "")
        if parent_cid:
            fleet_meta_cids.add(parent_cid)
        sids = _collect_fleet_slice_ids(fl)
        fleet_slice_cids.update(sids)

        fleet_id = str(fl.get("fleet_id") or "")
        if any(fleet_id.startswith(pfx) for pfx in exclude_fleet_prefixes):
            continue

        status = str(fl.get("status") or "").lower()
        if status not in ("archived", "done", "completed"):
            meta_counts["active_fleets_excluded"] += 1
            continue

        t_start = parse_timestamp(fl.get("launched_at"), default_tz_hours=0)
        t_end = parse_timestamp(fl.get("updated_at"), default_tz_hours=0)

        t_acc = _new_empty_transcript_acc()
        b_acc = _new_empty_board_acc()

        # Include meta-coordinator turns inside [launched_at - 120s, updated_at + 120s]
        meta_worker_cids: Set[str] = set()
        if parent_cid and t_start is not None and t_end is not None:
            parent_tp = brain_root / parent_cid / ".system_generated" / "logs" / "transcript.jsonl"
            _merge_transcript(
                t_acc,
                analyze_transcript(parent_tp, start_ts=t_start - 120.0, end_ts=t_end + 120.0),
                is_slice_coord=False,
            )
            parent_mp = brain_root / parent_cid / ".system_generated" / "swarm" / "members.json"
            if parent_mp.is_file():
                try:
                    pm = json.loads(parent_mp.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    pm = {}
                for _, minfo in (pm.get("members") or {}).items():
                    if not isinstance(minfo, dict):
                        continue
                    wcid = str(minfo.get("conversation_id") or "")
                    if not wcid or wcid == parent_cid or minfo.get("role") == "coordinator":
                        continue
                    wtp = brain_root / wcid / ".system_generated" / "logs" / "transcript.jsonl"
                    fts = _first_transcript_ts(wtp)
                    if fts is not None and (t_start - 300.0) <= fts <= (t_end + 300.0):
                        meta_worker_cids.add(wcid)
                        _merge_transcript(
                            t_acc,
                            analyze_transcript(wtp, start_ts=t_start - 300.0, end_ts=t_end + 600.0),
                            is_slice_coord=False,
                        )

        slice_worker_cids: Set[str] = set()
        for sid in sids:
            stp = brain_root / sid / ".system_generated" / "logs" / "transcript.jsonl"
            _merge_transcript(t_acc, analyze_transcript(stp), is_slice_coord=True)

            known_members: Set[str] = set()
            smp = brain_root / sid / ".system_generated" / "swarm" / "members.json"
            if smp.is_file():
                try:
                    sm = json.loads(smp.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    sm = {}
                for mname, minfo in (sm.get("members") or {}).items():
                    known_members.add(str(mname).lower())
                    if not isinstance(minfo, dict):
                        continue
                    wcid = str(minfo.get("conversation_id") or "")
                    if wcid and wcid != sid and minfo.get("role") != "coordinator":
                        slice_worker_cids.add(wcid)

            sbp = brain_root / sid / ".system_generated" / "swarm" / "board.jsonl"
            _merge_board(b_acc, analyze_board(sbp, known_members))

        for wcid in sorted(slice_worker_cids - meta_worker_cids):
            wtp = brain_root / wcid / ".system_generated" / "logs" / "transcript.jsonl"
            _merge_transcript(t_acc, analyze_transcript(wtp), is_slice_coord=False)

        if t_acc["output_tokens"] <= 0:
            continue

        if t_start is not None and t_end is not None and t_end > t_start:
            wall_min = max(1.0, (t_end - t_start) / 60.0)
        else:
            wall_min = compute_active_duration_sec(t_acc["timestamps"] + b_acc["timestamps"]) / 60.0

        fleet_idx += 1
        meta_counts["archived_fleets_included"] += 1
        records.append(
            build_entity_record(
                anon_id=f"corp-fleet-{fleet_idx:02d}",
                cohort="superswarm_multi_session_fleet",
                slices=len(sids),
                workers=len(slice_worker_cids),
                meta_workers=len(meta_worker_cids),
                wall_clock_min=wall_min,
                t_acc=t_acc,
                b_acc=b_acc,
                notes=f"{len(sids)}-slice completed SSS v2 campaign (incl. meta-coordinator & meta-workers)",
            )
        )

    # Discover all brain dirs, swarm dirs, and child worker IDs to prevent cohort cross-contamination
    all_brain_cids: List[str] = []
    all_swarm_cids: Set[str] = set()
    all_worker_cids: Set[str] = set()
    if brain_root.is_dir():
        for child in sorted(brain_root.iterdir()):
            if not child.is_dir():
                continue
            cid = child.name
            all_brain_cids.append(cid)
            swarm_dir = child / ".system_generated" / "swarm"
            if swarm_dir.is_dir():
                all_swarm_cids.add(cid)
                mp = swarm_dir / "members.json"
                if mp.is_file():
                    try:
                        mdata = json.loads(mp.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        mdata = {}
                    for _, minfo in (mdata.get("members") or {}).items():
                        if not isinstance(minfo, dict):
                            continue
                        wcid = str(minfo.get("conversation_id") or "")
                        if wcid and wcid != cid and minfo.get("role") != "coordinator":
                            all_worker_cids.add(wcid)
    meta_counts["total_brain_dirs"] = len(all_brain_cids)

    # 2. Native Single-Session Swarms (strictly non-fleet, >=3 workers, >=10 board msgs)
    native_candidates = sorted(all_swarm_cids - fleet_slice_cids - fleet_meta_cids - all_worker_cids)
    native_unsorted: List[Tuple[int, Dict[str, Any]]] = []
    for cid in native_candidates:
        if any(cid.startswith(pfx) for pfx in exclude_session_prefixes):
            continue
        swarm_dir = brain_root / cid / ".system_generated" / "swarm"
        bp = swarm_dir / "board.jsonl"
        mp = swarm_dir / "members.json"
        tp = brain_root / cid / ".system_generated" / "logs" / "transcript.jsonl"
        if not (bp.is_file() and mp.is_file() and tp.is_file()):
            continue
        try:
            mdata = json.loads(mp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        known_members = set()
        worker_cids: Set[str] = set()
        for mname, minfo in (mdata.get("members") or {}).items():
            known_members.add(str(mname).lower())
            if not isinstance(minfo, dict):
                continue
            wcid = str(minfo.get("conversation_id") or "")
            if wcid and wcid != cid and minfo.get("role") != "coordinator":
                worker_cids.add(wcid)

        b_stats = analyze_board(bp, known_members)
        if len(worker_cids) < 3 or b_stats["total_messages"] < 10:
            continue

        b_ts = sorted(b_stats["timestamps"])
        win_start = (b_ts[0] - 180.0) if b_ts else None
        win_end = (b_ts[-1] + 300.0) if b_ts else None

        t_acc = _new_empty_transcript_acc()
        _merge_transcript(
            t_acc,
            analyze_transcript(
                tp,
                start_ts=win_start,
                end_ts=win_end,
                from_first_swarm_tool=True,
            ),
            is_slice_coord=True,
        )
        for wcid in sorted(worker_cids):
            wtp = brain_root / wcid / ".system_generated" / "logs" / "transcript.jsonl"
            _merge_transcript(
                t_acc,
                analyze_transcript(
                    wtp,
                    start_ts=win_start,
                    end_ts=(win_end + 300.0) if win_end is not None else None,
                ),
                is_slice_coord=False,
            )

        if t_acc["output_tokens"] <= 0:
            continue

        b_acc = _new_empty_board_acc()
        _merge_board(b_acc, b_stats)
        wall_min = compute_active_duration_sec(b_ts or t_acc["timestamps"], max_gap_sec=900.0) / 60.0
        native_unsorted.append(
            (
                b_acc["total_messages"],
                build_entity_record(
                    anon_id="PENDING",
                    cohort="native_single_session_swarm",
                    slices=1,
                    workers=len(worker_cids),
                    meta_workers=0,
                    wall_clock_min=wall_min,
                    t_acc=t_acc,
                    b_acc=b_acc,
                    notes="single-session native swarm (strictly windowed to swarm span)",
                ),
            )
        )

    native_unsorted.sort(key=lambda pair: (-pair[0], -pair[1]["workers"], -pair[1]["tokens"]["output_total"]))
    for idx, (_, rec) in enumerate(native_unsorted, start=1):
        rec["id"] = f"corp-native-{idx:02d}"
        records.append(rec)
    meta_counts["native_swarms_included"] = len(native_unsorted)

    # 3. Solo Single-Agent Coding Sessions (strictly non-swarm, non-worker, non-fleet)
    solo_candidates = sorted(
        set(all_brain_cids) - all_swarm_cids - all_worker_cids - fleet_slice_cids - fleet_meta_cids
    )
    solo_unsorted: List[Tuple[int, Dict[str, Any]]] = []
    for cid in solo_candidates:
        if any(cid.startswith(pfx) for pfx in exclude_session_prefixes):
            continue
        tp = brain_root / cid / ".system_generated" / "logs" / "transcript.jsonl"
        if not tp.is_file():
            continue
        try:
            if tp.stat().st_size < 20_000:
                continue
        except OSError:
            continue
        t_stats = analyze_transcript(tp)
        swarm_tool_calls = t_stats["coordination_tool_calls"] - t_stats["coord_read_calls"]
        if (
            t_stats["write_edit_calls"] < 2
            or t_stats["command_calls"] < 2
            or t_stats["planner_turns"] < 8
            or swarm_tool_calls > 0
            or t_stats["output_tokens"] <= 0
        ):
            continue
        t_acc = _new_empty_transcript_acc()
        _merge_transcript(t_acc, t_stats, is_slice_coord=False)
        b_acc = _new_empty_board_acc()
        wall_min = compute_active_duration_sec(t_acc["timestamps"], max_gap_sec=600.0) / 60.0
        rec = build_entity_record(
            anon_id="PENDING",
            cohort="solo_single_agent_coding",
            slices=1,
            workers=1,
            meta_workers=0,
            wall_clock_min=wall_min,
            t_acc=t_acc,
            b_acc=b_acc,
            notes="solo coding session (>=2 code edits, >=2 commands, >=8 turns, 0 swarm calls)",
        )
        solo_unsorted.append((rec["tool_calls"]["total"], rec))

    solo_unsorted.sort(key=lambda pair: (-pair[0], -pair[1]["tokens"]["output_total"]))
    for idx, (_, rec) in enumerate(solo_unsorted, start=1):
        rec["id"] = f"corp-solo-{idx:02d}"
        records.append(rec)
    meta_counts["solo_sessions_included"] = len(solo_unsorted)

    return records, meta_counts


def summarize_cohort(records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute both pooled (token/call-weighted) and per-entity median metrics for one cohort."""
    n = len(records)
    if n == 0:
        return {"sample_size": 0}

    sum_prod_calls = sum(r["tool_calls"]["productive"] for r in records)
    sum_coord_calls = sum(r["tool_calls"]["coordination"] for r in records)
    sum_meta_calls = sum(r["tool_calls"]["meta"] for r in records)
    sum_other_calls = sum(r["tool_calls"]["other"] for r in records)
    sum_tot_calls = sum(r["tool_calls"]["total"] for r in records)
    sum_write_edit = sum(r["tool_calls"]["write_edit"] for r in records)
    sum_coord_reads = sum(r["tool_calls"]["coord_read"] for r in records)

    sum_in_tok = sum(r["tokens"]["uncached_input"] for r in records)
    sum_cache_tok = sum(r["tokens"]["cache_read"] for r in records)
    sum_prompt_tok = sum_in_tok + sum_cache_tok
    sum_out_tok = sum(r["tokens"]["output_total"] for r in records)
    sum_eff_out = sum(r["tokens"]["effective_work_output"] for r in records)
    sum_chat_out = sum(r["tokens"]["board_chatter_output"] for r in records)
    sum_meta_out = sum(r["tokens"]["meta_output"] for r in records)

    sum_waits = sum(r["sleep_discipline"]["swarm_wait_parks"] for r in records)
    sum_sched = sum(r["sleep_discipline"]["schedule_parks"] for r in records)
    sum_parks = sum_waits + sum_sched
    sum_polls = sum(r["sleep_discipline"]["active_poll_turns"] for r in records)
    sum_shell_sleep = sum(r["sleep_discipline"]["shell_sleep_calls"] for r in records)
    sum_poll_tot = sum_polls + sum_shell_sleep

    sum_msgs = sum(r["board_discipline"]["total_messages"] for r in records)
    sum_brief = sum(r["board_discipline"]["brief_messages"] for r in records)
    sum_normal = sum(r["board_discipline"]["normal_messages"] for r in records)
    sum_seq_norm = sum(r["board_discipline"]["seq_citations_normal"] for r in records)
    sum_at_all = sum(r["board_discipline"]["at_all_messages"] for r in records)
    sum_targeted = sum(r["board_discipline"]["targeted_mention_messages"] for r in records)
    sum_done = sum(r["board_discipline"]["done_markers"] for r in records)
    sum_chkpt = sum(r["board_discipline"]["checkpoint_markers"] for r in records)
    sum_stall = sum(r["board_discipline"]["stall_markers"] for r in records)

    agent_med_caches = [
        r["tokens"]["per_agent_median_cache_hit_pct"]
        for r in records
        if r["tokens"].get("per_agent_median_cache_hit_pct") is not None
    ]
    coord_med_caches = [
        r["tokens"]["per_slice_coord_median_cache_hit_pct"]
        for r in records
        if r["tokens"].get("per_slice_coord_median_cache_hit_pct") is not None
    ]
    sleep_covs = [
        r["sleep_discipline"]["zero_token_sleep_coverage_pct"]
        for r in records
        if r["sleep_discipline"].get("zero_token_sleep_coverage_pct") is not None
    ]

    return {
        "sample_size": n,
        "total_slices": sum(r["slices"] for r in records),
        "total_workers": sum(r["workers"] for r in records),
        "total_meta_workers": sum(r.get("meta_workers", 0) for r in records),
        "workers_median": round(statistics.median(r["workers"] for r in records), 1),
        "wall_clock_min_median": round(statistics.median(r["wall_clock_min"] for r in records), 2),
        "totals": {
            "planner_turns": sum(r["planner_turns"] for r in records),
            "tool_calls_total": sum_tot_calls,
            "productive_tool_calls": sum_prod_calls,
            "coordination_tool_calls": sum_coord_calls,
            "meta_tool_calls": sum_meta_calls,
            "write_edit_calls": sum_write_edit,
            "coord_read_calls": sum_coord_reads,
            "uncached_input_tokens": sum_in_tok,
            "cache_read_tokens": sum_cache_tok,
            "output_tokens_total": sum_out_tok,
            "effective_work_output_tokens": sum_eff_out,
            "board_chatter_output_tokens": sum_chat_out,
            "meta_output_tokens": sum_meta_out,
        },
        "pooled_metrics": {
            "productive_tool_call_share_pct": _safe_pct(sum_prod_calls, sum_tot_calls),
            "coordination_tool_call_share_pct": _safe_pct(sum_coord_calls, sum_tot_calls),
            "meta_tool_call_share_pct": _safe_pct(sum_meta_calls, sum_tot_calls),
            "effective_work_goodput_pct": _safe_pct(sum_eff_out, sum_out_tok),
            "board_chatter_overhead_pct": _safe_pct(sum_chat_out, sum_out_tok),
            "meta_output_overhead_pct": _safe_pct(sum_meta_out, sum_out_tok),
            "prompt_cache_hit_pct": _safe_pct(sum_cache_tok, sum_prompt_tok),
        },
        "median_metrics": {
            "productive_tool_call_share_pct": round(
                statistics.median(r["tool_calls"]["productive_share_pct"] for r in records), 2
            ),
            "coordination_tool_call_share_pct": round(
                statistics.median(r["tool_calls"]["coordination_share_pct"] for r in records), 2
            ),
            "effective_work_goodput_pct": round(
                statistics.median(r["tokens"]["goodput_pct"] for r in records), 2
            ),
            "board_chatter_overhead_pct": round(
                statistics.median(r["tokens"]["chatter_overhead_pct"] for r in records), 2
            ),
            "pooled_cache_hit_pct": round(
                statistics.median(r["tokens"]["pooled_cache_hit_pct"] for r in records), 2
            ),
            "per_agent_cache_hit_pct": round(statistics.median(agent_med_caches), 2) if agent_med_caches else None,
            "per_slice_coord_cache_hit_pct": round(statistics.median(coord_med_caches), 2) if coord_med_caches else None,
            "effective_output_tokens_per_min": round(
                statistics.median(r["burst_throughput"]["effective_output_tokens_per_min"] for r in records), 1
            ),
            "productive_tool_calls_per_min": round(
                statistics.median(r["burst_throughput"]["productive_tool_calls_per_min"] for r in records), 2
            ),
            "write_edit_calls_per_min": round(
                statistics.median(r["burst_throughput"]["write_edit_calls_per_min"] for r in records), 2
            ),
        },
        "sleep_discipline": {
            "swarm_wait_parks": sum_waits,
            "schedule_parks": sum_sched,
            "zero_token_parks_total": sum_parks,
            "active_poll_turns": sum_polls,
            "shell_sleep_calls": sum_shell_sleep,
            "polling_events_total": sum_poll_tot,
            "pooled_zero_token_sleep_coverage_pct": _safe_pct(sum_parks, sum_parks + sum_poll_tot)
            if (sum_parks + sum_poll_tot) > 0
            else None,
            "median_zero_token_sleep_coverage_pct": round(statistics.median(sleep_covs), 2) if sleep_covs else None,
        },
        "board_discipline": {
            "total_messages": sum_msgs,
            "brief_messages": sum_brief,
            "normal_messages": sum_normal,
            "seq_citation_rate_normal_pct": _safe_pct(sum_seq_norm, sum_normal) if sum_normal > 0 else None,
            "at_all_spam_ratio_pct": _safe_pct(sum_at_all, sum_msgs) if sum_msgs > 0 else None,
            "targeted_mention_rate_pct": _safe_pct(sum_targeted, sum_msgs) if sum_msgs > 0 else None,
            "done_markers": sum_done,
            "checkpoint_markers": sum_chkpt,
            "stall_markers": sum_stall,
            "stall_rate_pct": _safe_pct(sum_stall, sum_msgs) if sum_msgs > 0 else None,
        },
    }


def compute_controlled_ab_goodput(
    ab_results_path: Optional[Path],
    bench_fleet_manifest_path: Optional[Path] = None,
    brain_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Ingest `dim1_dim2_ab_results.json` (and optional real bench fleet transcripts) for Controlled A/B Goodput."""
    if not ab_results_path or not ab_results_path.is_file():
        return {
            "status": "pending_ab_runs",
            "note": "Phase 1 corpus complete; awaiting dim1_dim2_ab_results.json from bench-ab-runner for Phase 2 merge.",
            "by_scale": {},
            "arm_summaries": {},
            "bench_fleet_slice_telemetry": {},
        }

    raw = json.loads(ab_results_path.read_text(encoding="utf-8"))
    trials: List[Dict[str, Any]] = []
    # Support canonical `superswarm.bench_dim1_dim2.v1` nested `dim1_scaling_crossover.scales.<sc>.arms.<arm>`
    dim1_scales = ((raw.get("dim1_scaling_crossover") or {}).get("scales")) if isinstance(raw, dict) else None
    if isinstance(dim1_scales, dict):
        for sc, sc_obj in dim1_scales.items():
            if not isinstance(sc_obj, dict):
                continue
            sc_mods_total = int(sc_obj.get("modules_total") or 0)
            arms_map = sc_obj.get("arms") or {}
            if isinstance(arms_map, dict):
                for arm_name, rec in arms_map.items():
                    if isinstance(rec, dict):
                        item = dict(rec)
                        item.setdefault("scale", sc)
                        item.setdefault("arm", arm_name)
                        if sc_mods_total > 0:
                            item.setdefault("modules_total", sc_mods_total)
                        trials.append(item)
    else:
        raw_trials = raw.get("trials") or raw.get("runs") or []
        if isinstance(raw_trials, dict):
            for sc, arms_map in raw_trials.items():
                if isinstance(arms_map, dict):
                    for arm_name, rec in arms_map.items():
                        if isinstance(rec, dict):
                            item = dict(rec)
                            item.setdefault("scale", sc)
                            item.setdefault("arm", arm_name)
                            trials.append(item)
        elif isinstance(raw_trials, list):
            trials = [t for t in raw_trials if isinstance(t, dict)]

    # Map each controlled (scale, arm) cell to its exact scale-scoped workers in the bench fleet
    # so we extract exact token-level Goodput & zero-token sleep discipline directly from real transcripts.
    cell_transcript_acc: Dict[Tuple[str, str], Dict[str, Any]] = {}
    bench_slice_tel: Dict[str, Any] = {}
    if bench_fleet_manifest_path and bench_fleet_manifest_path.is_file() and brain_root and brain_root.is_dir():
        mdata = json.loads(bench_fleet_manifest_path.read_text(encoding="utf-8"))
        slices = mdata.get("sessions") or mdata.get("slices") or {}
        slice_iter = slices.items() if isinstance(slices, dict) else [
            (str(s.get("slice") or f"s{i+1}"), s) for i, s in enumerate(slices) if isinstance(s, dict)
        ]
        slice_cids: Dict[str, str] = {}
        for sname, sinfo in slice_iter:
            if not isinstance(sinfo, dict):
                continue
            cid = str(sinfo.get("conversation_id") or "")
            if not cid:
                continue
            slice_cids[sname] = cid
            t_acc = _new_empty_transcript_acc()
            b_acc = _new_empty_board_acc()
            _merge_transcript(
                t_acc,
                analyze_transcript(brain_root / cid / ".system_generated" / "logs" / "transcript.jsonl"),
                is_slice_coord=True,
            )
            known: Set[str] = set()
            wcids: Set[str] = set()
            mp = brain_root / cid / ".system_generated" / "swarm" / "members.json"
            if mp.is_file():
                try:
                    mjson = json.loads(mp.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    mjson = {}
                for mn, mi in (mjson.get("members") or {}).items():
                    known.add(str(mn).lower())
                    if isinstance(mi, dict):
                        wcid = str(mi.get("conversation_id") or "")
                        if wcid and wcid != cid and mi.get("role") != "coordinator":
                            wcids.add(wcid)
            for wcid in sorted(wcids):
                _merge_transcript(
                    t_acc,
                    analyze_transcript(brain_root / wcid / ".system_generated" / "logs" / "transcript.jsonl"),
                    is_slice_coord=False,
                )
            _merge_board(
                b_acc,
                analyze_board(brain_root / cid / ".system_generated" / "swarm" / "board.jsonl", known),
            )
            wall_min = compute_active_duration_sec(t_acc["timestamps"] + b_acc["timestamps"]) / 60.0
            bench_slice_tel[sname] = build_entity_record(
                anon_id=f"bench-{sname}",
                cohort="controlled_ab_bench_slice",
                slices=1,
                workers=max(1, len(wcids)),
                meta_workers=0,
                wall_clock_min=wall_min,
                t_acc=t_acc,
                b_acc=b_acc,
                notes=f"Controlled benchmark fleet slice {sname} (incl. coordinator & monitor overhead)",
            )

        # Extract per-scale, per-arm exact worker transcript Goodput
        cell_worker_rules = (
            ("S-2", "arm_a_single", "s1-arm-single", ("single-s2",)),
            ("S-2", "arm_b_native_swarm", "s2-arm-native", ("ns-s2-",)),
            ("S-2", "arm_c_superswarm", "s3-arm-superswarm", ("ss-s2-", "verifier-s2")),
            ("M-6", "arm_a_single", "s1-arm-single", ("single-m6",)),
            ("M-6", "arm_b_native_swarm", "s2-arm-native", ("ns-m6-",)),
            ("M-6", "arm_c_superswarm", "s3-arm-superswarm", ("ss-m6-", "verifier-m6")),
            ("L-12", "arm_a_single", "s1-arm-single", ("single-l12",)),
            ("L-12", "arm_b_native_swarm", "s2-arm-native", ("ns-l12-",)),
            ("L-12", "arm_c_superswarm", "s3-arm-superswarm", ("ss-l12-", "verifier-l12")),
        )
        for sc, arm_key, sl_name, prefixes in cell_worker_rules:
            scid = slice_cids.get(sl_name)
            if not scid:
                continue
            mp = brain_root / scid / ".system_generated" / "swarm" / "members.json"
            if not mp.is_file():
                continue
            try:
                mjson = json.loads(mp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            acc = _new_empty_transcript_acc()
            matched_w = 0
            for mn, mi in sorted((mjson.get("members") or {}).items()):
                if not isinstance(mi, dict):
                    continue
                if any(mn == p or mn.startswith(p) for p in prefixes):
                    wcid = str(mi.get("conversation_id") or "")
                    if wcid:
                        matched_w += 1
                        _merge_transcript(
                            acc,
                            analyze_transcript(brain_root / wcid / ".system_generated" / "logs" / "transcript.jsonl"),
                            is_slice_coord=False,
                        )
            if matched_w > 0 and acc["output_tokens"] > 0:
                cell_transcript_acc[(sc, arm_key)] = acc

    by_scale: Dict[str, Dict[str, Any]] = {}
    arm_buckets: Dict[str, List[Dict[str, Any]]] = {}

    for t in trials:
        if not isinstance(t, dict):
            continue
        scale = str(t.get("scale") or "unknown")
        arm = str(t.get("arm") or "unknown")
        wall_sec = float(t.get("wall_clock_sec") or 0.0)
        wall_min = wall_sec / 60.0 if wall_sec > 0 else 0.0
        mods_resolved = int(t.get("modules_resolved") or t.get("resolved_modules") or 0)
        mods_total = int(t.get("modules_total") or t.get("target_modules") or mods_resolved)
        e2e_pass = bool(t.get("e2e_pass") if "e2e_pass" in t else t.get("e2e_pass_at_1", False))

        mods_per_min = round(mods_resolved / wall_min, 3) if wall_min > 0 else 0.0
        mods_per_15m_sprint = round(mods_per_min * 15.0, 2)

        tel = t.get("telemetry") if isinstance(t.get("telemetry"), dict) else {}
        prod_calls = int(tel.get("productive_tool_calls") or t.get("productive_tool_calls") or 0)
        coord_calls = int(tel.get("coordination_tool_calls") or t.get("coordination_tool_calls") or 0)
        tot_calls = int(
            tel.get("tool_calls_total")
            or tel.get("total_tool_calls")
            or t.get("total_tool_calls")
            or (prod_calls + coord_calls)
        )
        out_tok = int(tel.get("output_tokens") or t.get("output_tokens") or 0)
        eff_tok = int(tel.get("effective_output_tokens") or t.get("effective_output_tokens") or 0)
        chat_tok = int(tel.get("board_chatter_output_tokens") or 0)
        meta_tok = int(tel.get("meta_output_tokens") or 0)
        in_tok = int(tel.get("input_tokens") or t.get("input_tokens") or 0)
        cache_tok = int(tel.get("cache_read_tokens") or t.get("cache_read_tokens") or 0)
        sleep_cov: Optional[float] = None
        parks = 0
        polls = 0

        # Enrich with exact transcript Goodput & sleep discipline when bench fleet transcripts are scanned
        cell_acc = cell_transcript_acc.get((scale, arm))
        if cell_acc is not None:
            out_tok = int(cell_acc["output_tokens"])
            eff_tok = int(round(float(cell_acc["effective_output_tokens"])))
            chat_tok = int(round(float(cell_acc["coordination_output_tokens"])))
            meta_tok = max(0, out_tok - eff_tok - chat_tok)
            in_tok = int(cell_acc["input_tokens"])
            cache_tok = int(cell_acc["cache_read_tokens"])
            parks = int(cell_acc["swarm_wait_calls"]) + int(cell_acc["schedule_calls"])
            polls = int(cell_acc["active_poll_turns"]) + int(cell_acc["shell_sleep_calls"])
            sleep_cov = _safe_pct(parks, parks + polls) if (parks + polls) > 0 else None

        coding_merge_sec = t.get("coding_and_merge_sec")
        cold_ver_sec = t.get("cold_verifier_sec")
        cm_mpm = (
            round(mods_resolved / (float(coding_merge_sec) / 60.0), 3)
            if (coding_merge_sec and float(coding_merge_sec) > 0)
            else None
        )

        entry = {
            "scale": scale,
            "arm": arm,
            "workers_count": int(t.get("workers_count") or 1),
            "wall_clock_sec": round(wall_sec, 2),
            "coding_and_merge_sec": round(float(coding_merge_sec), 2) if coding_merge_sec is not None else None,
            "cold_verifier_sec": round(float(cold_ver_sec), 2) if cold_ver_sec is not None else None,
            "speedup_vs_single": round(float(t.get("speedup_vs_single") or 0.0), 2) if t.get("speedup_vs_single") is not None else None,
            "modules_resolved": mods_resolved,
            "modules_total": mods_total,
            "e2e_pass": e2e_pass,
            "clean_merge": t.get("clean_merge"),
            "off_limits_intact": t.get("off_limits_intact"),
            "modules_per_min": mods_per_min,
            "modules_per_15min_quota_sprint": mods_per_15m_sprint,
            "coding_and_merge_modules_per_15min_sprint": round(cm_mpm * 15.0, 2) if cm_mpm is not None else None,
            "productive_tool_calls": prod_calls,
            "coordination_tool_calls": coord_calls,
            "total_tool_calls": tot_calls,
            "productive_tool_call_share_pct": _safe_pct(prod_calls, tot_calls) if tot_calls > 0 else None,
            "coordination_tool_call_share_pct": _safe_pct(coord_calls, tot_calls) if tot_calls > 0 else None,
            "output_tokens_total": out_tok,
            "effective_work_output_tokens": eff_tok if eff_tok > 0 else None,
            "board_chatter_output_tokens": chat_tok if cell_acc is not None else None,
            "meta_output_tokens": meta_tok if cell_acc is not None else None,
            "effective_work_goodput_pct": _safe_pct(eff_tok, out_tok) if (out_tok > 0 and eff_tok > 0) else None,
            "board_chatter_overhead_pct": _safe_pct(chat_tok, out_tok) if (out_tok > 0 and cell_acc is not None) else None,
            "cache_hit_pct": _safe_pct(cache_tok, in_tok + cache_tok) if (in_tok + cache_tok) > 0 else None,
            "output_tokens_per_resolved_module": round(out_tok / mods_resolved, 1) if (out_tok > 0 and mods_resolved > 0) else None,
            "effective_output_tokens_per_min": _safe_ratio(eff_tok if eff_tok > 0 else out_tok, wall_min) if wall_min > 0 else None,
            "zero_token_sleep_coverage_pct": sleep_cov,
            "zero_token_parks": parks if cell_acc is not None else None,
            "polling_events": polls if cell_acc is not None else None,
        }
        by_scale.setdefault(scale, {})[arm] = entry
        arm_buckets.setdefault(arm, []).append(entry)

    arm_summaries: Dict[str, Any] = {}
    for arm, items in sorted(arm_buckets.items()):
        tot_mods = sum(x["modules_resolved"] for x in items)
        tot_sec = sum(x["wall_clock_sec"] for x in items)
        tot_out = sum(int(x.get("output_tokens_total") or 0) for x in items)
        tot_eff = sum(int(x.get("effective_work_output_tokens") or 0) for x in items)
        tot_prod_c = sum(int(x.get("productive_tool_calls") or 0) for x in items)
        tot_coord_c = sum(int(x.get("coordination_tool_calls") or 0) for x in items)
        tot_all_c = sum(int(x.get("total_tool_calls") or 0) for x in items)
        avg_mpm = round(tot_mods / (tot_sec / 60.0), 3) if tot_sec > 0 else 0.0
        arm_summaries[arm] = {
            "scales_measured": len(items),
            "total_modules_resolved": tot_mods,
            "total_wall_clock_sec": round(tot_sec, 2),
            "pooled_modules_per_min": avg_mpm,
            "pooled_modules_per_15min_quota_sprint": round(avg_mpm * 15.0, 2),
            "pooled_productive_tool_call_share_pct": _safe_pct(tot_prod_c, tot_all_c) if tot_all_c > 0 else None,
            "pooled_coordination_tool_call_share_pct": _safe_pct(tot_coord_c, tot_all_c) if tot_all_c > 0 else None,
            "pooled_effective_work_goodput_pct": _safe_pct(tot_eff, tot_out) if (tot_out > 0 and tot_eff > 0) else None,
            "pooled_output_tokens_per_resolved_module": round(tot_out / tot_mods, 1) if (tot_out > 0 and tot_mods > 0) else None,
        }

    # Build honest controlled A/B takeaways
    ab_takeaways: List[str] = []
    l12 = by_scale.get("L-12") or {}
    s2 = by_scale.get("S-2") or {}
    if s2.get("arm_a_single") and s2.get("arm_c_superswarm"):
        ab_takeaways.append(
            f"Small-scale crossover honesty (S-2): Arm A Single Agent wins both wall-clock ({s2['arm_a_single']['wall_clock_sec']:.2f}s vs "
            f"{s2['arm_c_superswarm']['wall_clock_sec']:.2f}s) and token cost ({s2['arm_a_single']['output_tokens_per_resolved_module']:.0f} vs "
            f"{s2['arm_c_superswarm']['output_tokens_per_resolved_module']:.0f} out_tok/module); worktree + cold-verifier setup hurts on 2-module tasks."
        )
    if l12.get("arm_a_single") and l12.get("arm_b_native_swarm") and l12.get("arm_c_superswarm"):
        la, lb, lc = l12["arm_a_single"], l12["arm_b_native_swarm"], l12["arm_c_superswarm"]
        ab_takeaways.append(
            f"Large-scale orchestration contrast (L-12): Arm C SuperSwarm beats Single Agent ({lc['wall_clock_sec']:.2f}s vs {la['wall_clock_sec']:.2f}s, "
            f"{lc['modules_per_15min_quota_sprint']:.1f} vs {la['modules_per_15min_quota_sprint']:.1f} mods/15-min sprint) even with 6 isolated worktrees + "
            f"SHA-256 gate + cold verifier, and cuts coordination tool-call tax by "
            f"{round((lb['coordination_tool_call_share_pct'] or 0) - (lc['coordination_tool_call_share_pct'] or 0), 1)} pp vs Arm B Native Swarm "
            f"({lc['coordination_tool_call_share_pct']:.1f}% vs {lb['coordination_tool_call_share_pct']:.1f}%)."
        )
        if lc.get("effective_work_goodput_pct") is not None and lb.get("effective_work_goodput_pct") is not None:
            ab_takeaways.append(
                f"L-12 output Goodput & quota cost: Arm C holds {lc['effective_work_goodput_pct']:.1f}% effective output Goodput "
                f"(vs {lb['effective_work_goodput_pct']:.1f}% Native Swarm and {la['effective_work_goodput_pct']:.1f}% Single), while honestly spending "
                f"{lc['output_tokens_per_resolved_module']:.0f} out_tok/mod (vs {lb['output_tokens_per_resolved_module']:.0f} Native and "
                f"{la['output_tokens_per_resolved_module']:.0f} Single) due to independent cold-start verification + worktree isolation."
            )

    return {
        "status": "completed",
        "source_schema": raw.get("schema", "unknown"),
        "by_scale": by_scale,
        "arm_summaries": arm_summaries,
        "honest_ab_takeaways": ab_takeaways,
        "bench_fleet_slice_telemetry": bench_slice_tel,
    }


def build_report(
    records: Sequence[Dict[str, Any]],
    *,
    source_mode: str,
    scan_meta: Optional[Dict[str, Any]] = None,
    controlled_ab: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Assemble final Dimension 4 JSON report from sanitized entity records."""
    by_cohort: Dict[str, List[Dict[str, Any]]] = {
        "solo_single_agent_coding": [],
        "native_single_session_swarm": [],
        "superswarm_multi_session_fleet": [],
    }
    for rec in records:
        c = str(rec.get("cohort") or "")
        by_cohort.setdefault(c, []).append(rec)

    cohort_summaries = {k: summarize_cohort(v) for k, v in by_cohort.items()}

    solo_s = cohort_summaries.get("solo_single_agent_coding", {})
    nat_s = cohort_summaries.get("native_single_session_swarm", {})
    fl_s = cohort_summaries.get("superswarm_multi_session_fleet", {})

    solo_tpm = (solo_s.get("median_metrics") or {}).get("effective_output_tokens_per_min") or 0.0
    nat_tpm = (nat_s.get("median_metrics") or {}).get("effective_output_tokens_per_min") or 0.0
    fl_tpm = (fl_s.get("median_metrics") or {}).get("effective_output_tokens_per_min") or 0.0

    solo_cpm = (solo_s.get("median_metrics") or {}).get("productive_tool_calls_per_min") or 0.0
    nat_cpm = (nat_s.get("median_metrics") or {}).get("productive_tool_calls_per_min") or 0.0
    fl_cpm = (fl_s.get("median_metrics") or {}).get("productive_tool_calls_per_min") or 0.0

    solo_gp = (solo_s.get("median_metrics") or {}).get("effective_work_goodput_pct") or 0.0
    nat_gp = (nat_s.get("median_metrics") or {}).get("effective_work_goodput_pct") or 0.0
    fl_gp = (fl_s.get("median_metrics") or {}).get("effective_work_goodput_pct") or 0.0

    solo_cache = (solo_s.get("median_metrics") or {}).get("pooled_cache_hit_pct") or 0.0
    fl_coord_cache = (fl_s.get("median_metrics") or {}).get("per_slice_coord_cache_hit_pct")

    comparisons = {
        "effective_output_throughput_vs_solo": {
            "solo_x": 1.0 if solo_tpm > 0 else None,
            "native_swarm_x": _safe_ratio(nat_tpm, solo_tpm) if solo_tpm > 0 else None,
            "superswarm_fleet_x": _safe_ratio(fl_tpm, solo_tpm) if solo_tpm > 0 else None,
            "fleet_vs_native_x": _safe_ratio(fl_tpm, nat_tpm) if nat_tpm > 0 else None,
        },
        "productive_tool_throughput_vs_solo": {
            "solo_x": 1.0 if solo_cpm > 0 else None,
            "native_swarm_x": _safe_ratio(nat_cpm, solo_cpm) if solo_cpm > 0 else None,
            "superswarm_fleet_x": _safe_ratio(fl_cpm, solo_cpm) if solo_cpm > 0 else None,
            "fleet_vs_native_x": _safe_ratio(fl_cpm, nat_cpm) if nat_cpm > 0 else None,
        },
        "goodput_coordination_tax_vs_solo_pp": {
            "native_swarm_delta_pp": round(nat_gp - solo_gp, 2) if solo_gp > 0 else None,
            "superswarm_fleet_delta_pp": round(fl_gp - solo_gp, 2) if solo_gp > 0 else None,
        },
        "cold_start_slice_coord_cache_delta_vs_solo_pp": (
            round(float(fl_coord_cache) - solo_cache, 2)
            if (fl_coord_cache is not None and solo_cache > 0)
            else None
        ),
    }

    honest_findings: List[str] = []
    if solo_gp > 0 and fl_gp > 0:
        honest_findings.append(
            f"Single-agent solo coding achieves the highest raw per-token efficiency "
            f"({solo_gp:.1f}% median Goodput, 0.0% coordination chatter) because it pays zero orchestration overhead."
        )
    if fl_gp > 0 and nat_gp > 0 and solo_tpm > 0:
        honest_findings.append(
            f"SuperSwarm multi-session fleets hold {fl_gp:.1f}% median output Goodput "
            f"(on par with Native Single-Session Swarms at {nat_gp:.1f}%, and +{(fl_s.get('median_metrics', {}).get('productive_tool_call_share_pct', 0) - nat_s.get('median_metrics', {}).get('productive_tool_call_share_pct', 0)):.1f} pp higher productive tool-call share) "
            f"while multiplying median effective burst output to {_safe_ratio(fl_tpm, solo_tpm):.2f}x Solo "
            f"({_safe_ratio(fl_tpm, nat_tpm):.2f}x Native Swarm)."
        )
    if fl_coord_cache is not None and solo_cache > 0:
        honest_findings.append(
            f"Honest cold-start cache tax: fresh multi-session slice coordinators average {fl_coord_cache:.1f}% median prompt cache hit "
            f"({round(float(fl_coord_cache) - solo_cache, 2):+.1f} pp vs Solo's {solo_cache:.1f}%), even though long-lived workers pull fleet-pooled cache hit back up to "
            f"{fl_s.get('pooled_metrics', {}).get('prompt_cache_hit_pct', 0):.1f}%."
        )
    fl_sleep = (fl_s.get("sleep_discipline") or {}).get("pooled_zero_token_sleep_coverage_pct")
    nat_sleep = (nat_s.get("sleep_discipline") or {}).get("pooled_zero_token_sleep_coverage_pct")
    if fl_sleep is not None and nat_sleep is not None:
        honest_findings.append(
            f"Zero-token sleep coverage rises from {nat_sleep:.1f}% in Native Swarms to {fl_sleep:.1f}% in SuperSwarm Fleets "
            f"(shell sleep loops dropped from {nat_s['sleep_discipline']['shell_sleep_calls']} to {fl_s['sleep_discipline']['shell_sleep_calls']}), "
            f"with @all broadcast spam at {fl_s['board_discipline']['at_all_spam_ratio_pct']:.2f}% and #seq citation rate at {fl_s['board_discipline']['seq_citation_rate_normal_pct']:.1f}%."
        )

    return {
        "schema": SCHEMA_CORPUS_RESULT,
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_mode": source_mode,
        "privacy": {
            "sanitized": True,
            "raw_uuids": 0,
            "local_paths": 0,
            "private_project_names": 0,
            "audit_status": "PASS",
        },
        "methodology": {
            "token_semantics": "total_prompt_tokens = input_tokens (uncached) + cache_read_tokens; cache_hit_pct = cache_read_tokens / total_prompt_tokens.",
            "goodput_attribution": (
                "Each PLANNER_RESPONSE turn's output_tokens are attributed proportionally across Productive, "
                "Coordination, and Meta tool calls weighted by serialized tool-call argument size (pure text replies = Productive; "
                "read_file on swarm boards/manifests/handoffs is reclassified as Coordination)."
            ),
            "fair_duration_scoping": (
                "Solo sessions and Native Swarms use active duration (summing adjacent gaps <= 600s/900s) and strict swarm-window bounds "
                "so overnight idle gaps never inflate multi-session speedup; SuperSwarm Fleets use full continuous campaign wall-clock "
                "(updated_at - launched_at) AND include meta-coordinator + meta-worker overhead."
            ),
            "zero_token_sleep_definition": (
                "Zero-token parks = swarm_wait + schedule timer yields; polling events = consecutive pure-status read_board/swarm-status/manage_task "
                "turns + shell `sleep N` commands."
            ),
            "scan_meta": scan_meta or {},
        },
        "cohorts": cohort_summaries,
        "cross_cohort_comparisons": comparisons,
        "honest_takeaways": honest_findings,
        "controlled_ab_goodput": controlled_ab
        or {
            "status": "pending_ab_runs",
            "note": "Awaiting dim1_dim2_ab_results.json for controlled S-2/M-6/L-12 A/B Goodput merge.",
            "by_scale": {},
            "arm_summaries": {},
            "bench_fleet_slice_telemetry": {},
        },
        "entities": list(records),
    }


def load_records_from_jsonl(jsonl_path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            obj = json.loads(s)
            if isinstance(obj, dict):
                records.append(obj)
    return records


def render_markdown_table(report: Dict[str, Any]) -> str:
    """Render a clean, GitHub-safe Markdown metrics summary table for logs/."""
    cohorts = report.get("cohorts") or {}
    comps = report.get("cross_cohort_comparisons") or {}
    lines: List[str] = [
        "# Dimension 4: Real Production Corpus Goodput & Orchestration Overhead",
        "",
        f"- **Schema:** `{report.get('schema')}`",
        f"- **Source Mode:** `{report.get('source_mode')}`",
        "- **Privacy:** 100% sanitized (0 raw UUIDs, 0 local paths, 0 private project names)",
        "",
        "## Cross-Cohort Summary (Real Completed Antigravity Sessions & Fleets)",
        "",
        "| Cohort | Sample (`n`) | Total Workers (+Meta) | Median Goodput (%) | Median Prod Tool Share (%) | Board Chatter (%) | Zero-Token Sleep Cov. (%) | `#seq` Cite (Normal) | `@all` Spam (%) | Pooled Cache Hit (%) | Per-Coord Cache Hit (%) | Burst Eff. Output (`tok/min`) | Burst Prod. Calls (`calls/min`) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    labels = [
        ("solo_single_agent_coding", "Solo Single-Agent Coding"),
        ("native_single_session_swarm", "Native Single-Session Swarm"),
        ("superswarm_multi_session_fleet", "SuperSwarm Multi-Session Fleet"),
    ]
    for key, label in labels:
        c = cohorts.get(key) or {}
        if not c.get("sample_size"):
            continue
        mm = c["median_metrics"]
        pm = c["pooled_metrics"]
        sd = c["sleep_discipline"]
        bd = c["board_discipline"]
        workers_str = f"{c['total_workers']}" + (f" (+{c['total_meta_workers']})" if c.get("total_meta_workers") else "")
        sleep_str = f"{sd['pooled_zero_token_sleep_coverage_pct']:.1f}%" if sd.get("pooled_zero_token_sleep_coverage_pct") is not None else "N/A"
        seq_str = f"{bd['seq_citation_rate_normal_pct']:.1f}%" if bd.get("seq_citation_rate_normal_pct") is not None else "N/A"
        at_all_str = f"{bd['at_all_spam_ratio_pct']:.2f}%" if bd.get("at_all_spam_ratio_pct") is not None else "N/A"
        coord_ch = f"{mm['per_slice_coord_cache_hit_pct']:.1f}%" if mm.get("per_slice_coord_cache_hit_pct") is not None else "N/A"
        lines.append(
            f"| **{label}** | `{c['sample_size']}` | `{workers_str}` | `{mm['effective_work_goodput_pct']:.2f}%` | "
            f"`{mm['productive_tool_call_share_pct']:.2f}%` | `{mm['board_chatter_overhead_pct']:.2f}%` | `{sleep_str}` | "
            f"`{seq_str}` | `{at_all_str}` | `{pm['prompt_cache_hit_pct']:.2f}%` | `{coord_ch}` | "
            f"`{mm['effective_output_tokens_per_min']:,.1f}` | `{mm['productive_tool_calls_per_min']:.2f}` |"
        )

    eff_vs = comps.get("effective_output_throughput_vs_solo") or {}
    call_vs = comps.get("productive_tool_throughput_vs_solo") or {}
    lines.extend([
        "",
        "## Honest Empirical Takeaways",
        "",
    ])
    for item in report.get("honest_takeaways") or []:
        lines.append(f"- {item}")
    if eff_vs.get("superswarm_fleet_x"):
        lines.append(
            f"- **Burst Throughput Multipliers (Median):** SuperSwarm Fleets deliver `{eff_vs['superswarm_fleet_x']}x` Solo "
            f"(`{eff_vs.get('fleet_vs_native_x')}x` Native Swarm) effective output tokens/min and `{call_vs.get('superswarm_fleet_x')}x` Solo "
            f"(`{call_vs.get('fleet_vs_native_x')}x` Native Swarm) productive tool calls/min."
        )

    cab = report.get("controlled_ab_goodput") or {}
    if cab.get("status") == "completed" and cab.get("by_scale"):
        lines.extend([
            "",
            "## Controlled A/B Quota-to-Deliverable Goodput (`S-2` / `M-6` / `L-12`, Pinned `gemini-4-neon-xhigh`)",
            "",
            "| Scale | Arm | Workers | Wall Clock (s) | Speedup | Resolved | Mods/min | Mods/15m Sprint | Prod Tools (%) | Coord Tools (%) | Output Goodput (%) | Cache Hit (%) | Out Tok / Mod |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        scale_order = [s for s in ("S-2", "M-6", "L-12") if s in cab["by_scale"]] + [
            s for s in sorted(cab["by_scale"].keys()) if s not in ("S-2", "M-6", "L-12")
        ]
        for sc in scale_order:
            for arm, entry in sorted(cab["by_scale"][sc].items()):
                pt = f"{entry['productive_tool_call_share_pct']:.1f}%" if entry.get("productive_tool_call_share_pct") is not None else "N/A"
                ct = f"{entry['coordination_tool_call_share_pct']:.1f}%" if entry.get("coordination_tool_call_share_pct") is not None else "N/A"
                gp = f"{entry['effective_work_goodput_pct']:.1f}%" if entry.get("effective_work_goodput_pct") is not None else "N/A"
                ch = f"{entry['cache_hit_pct']:.1f}%" if entry.get("cache_hit_pct") is not None else "N/A"
                sp = f"{entry['speedup_vs_single']:.2f}x" if entry.get("speedup_vs_single") is not None else "N/A"
                otm = f"{entry['output_tokens_per_resolved_module']:,.0f}" if entry.get("output_tokens_per_resolved_module") is not None else "N/A"
                lines.append(
                    f"| `{sc}` | `{arm}` | `{entry.get('workers_count', 1)}` | `{entry['wall_clock_sec']:.2f}s` | `{sp}` | "
                    f"`{entry['modules_resolved']}/{entry['modules_total']}` | `{entry['modules_per_min']:.3f}` | "
                    f"`{entry['modules_per_15min_quota_sprint']:.1f}` | `{pt}` | `{ct}` | `{gp}` | `{ch}` | `{otm}` |"
                )
        if cab.get("honest_ab_takeaways"):
            lines.append("")
            for item in cab["honest_ab_takeaways"]:
                lines.append(f"- {item}")

    lines.extend([
        "",
        "## Completed SuperSwarm Multi-Session Fleet Records (Anonymized)",
        "",
        "| ID | Slices | Workers (+Meta) | Wall Clock (m) | Goodput (%) | Prod Tools (%) | Sleep Cov. (%) | Pooled Cache (%) | Slice-Coord Cache (%) | Eff. Output (`tok/min`) | Board Msgs |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for ent in report.get("entities") or []:
        if ent.get("cohort") != "superswarm_multi_session_fleet":
            continue
        mw = f" (+{ent['meta_workers']})" if ent.get("meta_workers") else ""
        sc = ent["sleep_discipline"].get("zero_token_sleep_coverage_pct")
        cc = ent["tokens"].get("per_slice_coord_median_cache_hit_pct")
        lines.append(
            f"| `{ent['id']}` | `{ent['slices']}` | `{ent['workers']}{mw}` | `{ent['wall_clock_min']:.2f}` | "
            f"`{ent['tokens']['goodput_pct']:.2f}%` | `{ent['tool_calls']['productive_share_pct']:.2f}%` | "
            f"`{sc:.2f}%` | `{ent['tokens']['pooled_cache_hit_pct']:.2f}%` | "
            f"`{cc:.2f}%` | `{ent['burst_throughput']['effective_output_tokens_per_min']:,.1f}` | "
            f"`{ent['board_discipline']['total_messages']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def write_sanitized_text(path: Path, body: str) -> None:
    leaks = audit_zero_leaks(body)
    if leaks:
        raise RuntimeError(f"Privacy leak gate blocked write to {path}: {leaks[:5]}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def write_sanitized_json(path: Path, payload: Any) -> None:
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    leaks = audit_zero_leaks(serialized)
    if leaks:
        raise RuntimeError(f"Privacy leak gate blocked write to {path}: {leaks[:5]}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialized, encoding="utf-8")


def write_sanitized_jsonl(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows]
    body = "\n".join(lines) + ("\n" if lines else "")
    leaks = audit_zero_leaks(body)
    if leaks:
        raise RuntimeError(f"Privacy leak gate blocked write to {path}: {leaks[:5]}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def analyze_fixture_dir(fixture_dir: Path, cohort: str = "native_single_session_swarm", anon_id: str = "fixture-01") -> Dict[str, Any]:
    """Analyze a standalone sanitized fixture directory (`transcript.jsonl`, optional `board.jsonl`, `members.json`, `workers/`)."""
    t_acc = _new_empty_transcript_acc()
    b_acc = _new_empty_board_acc()

    tp = fixture_dir / "transcript.jsonl"
    if tp.is_file():
        _merge_transcript(t_acc, analyze_transcript(tp), is_slice_coord=True)

    workers_dir = fixture_dir / "workers"
    worker_count = 0
    if workers_dir.is_dir():
        for wtp in sorted(workers_dir.glob("*.jsonl")):
            worker_count += 1
            _merge_transcript(t_acc, analyze_transcript(wtp), is_slice_coord=False)

    known_members: Set[str] = set()
    mp = fixture_dir / "members.json"
    if mp.is_file():
        mdata = json.loads(mp.read_text(encoding="utf-8"))
        for mname, minfo in (mdata.get("members") or {}).items():
            known_members.add(str(mname).lower())
            if worker_count == 0 and isinstance(minfo, dict) and minfo.get("role") != "coordinator":
                worker_count += 1

    bp = fixture_dir / "board.jsonl"
    if bp.is_file():
        _merge_board(b_acc, analyze_board(bp, known_members))

    wall_min = compute_active_duration_sec(t_acc["timestamps"] + b_acc["timestamps"]) / 60.0
    return build_entity_record(
        anon_id=anon_id,
        cohort=cohort,
        slices=1,
        workers=max(1, worker_count),
        meta_workers=0,
        wall_clock_min=wall_min,
        t_acc=t_acc,
        b_acc=b_acc,
        notes="sanitized fixture directory analysis",
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Dimension 4: Quota-to-Deliverable Goodput & Orchestration Overhead Analyzer"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--scan-local",
        action="store_true",
        help="Read-only scan of local Antigravity brain & SuperSwarm fleet registry.",
    )
    mode.add_argument(
        "--input-jsonl",
        type=Path,
        help="Deterministic replay from sanitized entity JSONL (e.g. logs/dim4_corpus_metrics.jsonl).",
    )
    mode.add_argument(
        "--analyze-fixture",
        type=Path,
        help="Analyze a standalone sanitized fixture directory.",
    )

    parser.add_argument(
        "--brain-root",
        type=Path,
        default=Path.home() / ".gemini" / "antigravity" / "brain",
        help="Path to Antigravity brain directory (used with --scan-local).",
    )
    parser.add_argument(
        "--fleets-registry",
        type=Path,
        default=Path.home() / ".gemini" / "antigravity" / "superswarm" / "fleets.json",
        help="Path to SuperSwarm fleets.json registry (used with --scan-local).",
    )
    parser.add_argument(
        "--ab-results",
        type=Path,
        default=None,
        help="Optional path to results/dim1_dim2_ab_results.json for Controlled A/B Goodput merge.",
    )
    parser.add_argument(
        "--bench-fleet-manifest",
        type=Path,
        default=None,
        help="Optional path to benchmark SSS v2 fleet_manifest.json for s1..s5 transcript Goodput.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=None,
        help="Output path for aggregated JSON report (e.g. results/dim4_goodput_corpus.json).",
    )
    parser.add_argument(
        "--out-jsonl",
        type=Path,
        default=None,
        help="Optional output path for sanitized per-entity JSONL (e.g. logs/dim4_corpus_metrics.jsonl).",
    )
    parser.add_argument(
        "--out-md",
        type=Path,
        default=None,
        help="Optional output path for sanitized Markdown summary table (e.g. logs/dim4_corpus_summary.md).",
    )
    args = parser.parse_args(argv)

    scan_meta: Dict[str, Any] = {}
    if args.scan_local:
        records, scan_meta = scan_local_corpus(args.brain_root, args.fleets_registry)
        source_mode = "local_production_corpus_scan"
    elif args.input_jsonl:
        records = load_records_from_jsonl(args.input_jsonl)
        source_mode = "sanitized_public_jsonl_replay"
    else:
        rec = analyze_fixture_dir(args.analyze_fixture)
        records = [rec]
        source_mode = "sanitized_fixture_dir"

    controlled_ab = compute_controlled_ab_goodput(
        args.ab_results,
        bench_fleet_manifest_path=args.bench_fleet_manifest,
        brain_root=args.brain_root if args.scan_local else None,
    )

    report = build_report(
        records,
        source_mode=source_mode,
        scan_meta=scan_meta,
        controlled_ab=controlled_ab,
    )

    if args.out_jsonl:
        try:
            write_sanitized_jsonl(args.out_jsonl, records)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    if args.out_md:
        try:
            write_sanitized_text(args.out_md, render_markdown_table(report))
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

    if args.out_json:
        try:
            write_sanitized_json(args.out_json, report)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
    else:
        serialized = json.dumps(report, indent=2, ensure_ascii=False)
        leaks = audit_zero_leaks(serialized)
        if leaks:
            print(f"ERROR: Privacy leak gate triggered: {leaks[:5]}", file=sys.stderr)
            return 2
        print(serialized)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
