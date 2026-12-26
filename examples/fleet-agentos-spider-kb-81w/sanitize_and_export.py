#!/usr/bin/env python3
"""Reproducible zero-dependency sanitizer & exporter for SuperSwarm SSS v2 fleet telemetry.

Reads a live or snapshot SuperSwarm campaign directory (`latest_status.json`,
`fleet_manifest.json`, `fleet_spec.json`, optional `FLEET_REPORT.md` / `fleet_report.json`)
plus read-only Antigravity swarm artifacts (`swarm.json`, `members.json`, `plan.json`,
`board.jsonl`) and emits a GitHub-safe anonymized showcase bundle:

  - fleet-status-sanitized.json
  - collaboration-edges-sanitized.json
  - timeline-milestones.jsonl

Privacy guarantees:
  - Strictly READ-ONLY on source campaign & swarm directories.
  - Deterministically maps all 36-char conversation/project UUIDs to human-readable
    symbolic IDs (`fleet-81w-meta`, `fleet-81w-s1`..`s6`, `w-meta-01`..`07`, `w-s1-01`..).
  - Scrubs absolute OS paths, mounted volume prefixes, usernames, emails, and credentials.
  - Runs an automatic self-audit on generated outputs and exits non-zero if any leak pattern
    is detected.

Usage:
  python3 sanitize_and_export.py \\
    --campaign-dir <path-to-campaign> \\
    --brain-root <path-to-antigravity-brain> \\
    --out-dir . \\
    --mode snapshot

  # Re-run with `--mode live` once the campaign completes to refresh final status & boards:
  python3 sanitize_and_export.py \\
    --campaign-dir <path-to-campaign> \\
    --brain-root <path-to-antigravity-brain> \\
    --out-dir . \\
    --mode live
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
HOME_PATH_RE = re.compile(r"/(?:Users|home)/[^/\s\"'`,;)\]>]+")
VOL_PATH_RE = re.compile(r"/[Vv]olumes/[^/\s\"'`,;)\]>]+")
SECRET_PATTERNS = [
    re.compile(r"\b[s]k-[A-Za-z0-9_-]{12,}"),
    re.compile(r"\b[g]hp_[A-Za-z0-9]{16,}"),
    re.compile(r"\b[g]ho_[A-Za-z0-9]{16,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"(?i)\b(?:access_)?[t]oken\s*[:=]\s*[^\s,;\"']+"),
    re.compile(r"(?i)\b[c]ookie\s*[:=]\s*[^\n;]+"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}"),
]
AT_MENTION_RE = re.compile(r"(?<![A-Za-z0-9_-])@([A-Za-z0-9][A-Za-z0-9_-]{0,31})\b")


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except json.JSONDecodeError:
            continue
    return rows


def _locate_swarm_dir(brain_root: Optional[Path], cid: str) -> Optional[Path]:
    if not brain_root or not cid:
        return None
    for candidate in (
        brain_root / cid / ".system_generated" / "swarm",
        brain_root / cid / "swarm",
    ):
        if candidate.is_dir():
            return candidate
    return None


class DeterministicSanitizer:
    """Maps real UUIDs and host paths to stable, human-readable public tokens."""

    def __init__(
        self,
        campaign_dir: Optional[Path] = None,
        extra_redact_terms: Optional[List[str]] = None,
    ) -> None:
        self.uuid_map: Dict[str, str] = {}
        self.short_hex_map: Dict[str, str] = {}
        self.campaign_dir_str = str(campaign_dir.resolve()) if campaign_dir else ""
        self.extra_terms = [t for t in (extra_redact_terms or []) if t]
        self.redaction_counts: Dict[str, int] = {
            "uuids_mapped": 0,
            "short_ids_mapped": 0,
            "paths_scrubbed": 0,
            "emails_scrubbed": 0,
            "secrets_scrubbed": 0,
            "accounts_scrubbed": 0,
        }

    def register_uuid(self, raw_uuid: str, alias: str) -> None:
        if not raw_uuid:
            return
        low = raw_uuid.lower()
        self.uuid_map[low] = alias
        if len(low) >= 8 and re.fullmatch(r"[0-9a-f]{8}", low[:8]):
            self.short_hex_map[low[:8]] = alias

    def alias_uuid(self, raw_uuid: str) -> str:
        low = raw_uuid.lower()
        if low in self.uuid_map:
            self.redaction_counts["uuids_mapped"] += 1
            return self.uuid_map[low]
        digest = hashlib.sha256(low.encode("utf-8")).hexdigest()[:8]
        alias = f"anon-{digest}"
        self.uuid_map[low] = alias
        self.redaction_counts["uuids_mapped"] += 1
        return alias

    def scrub_text(self, text: str) -> str:
        if not text:
            return text
        out = text

        if self.campaign_dir_str and self.campaign_dir_str in out:
            out = out.replace(self.campaign_dir_str, "<CAMPAIGN_ROOT>")
            self.redaction_counts["paths_scrubbed"] += 1

        def _repl_vol(match: re.Match[str]) -> str:
            self.redaction_counts["paths_scrubbed"] += 1
            return "<VOLUME>"

        def _repl_home(match: re.Match[str]) -> str:
            self.redaction_counts["paths_scrubbed"] += 1
            return "<HOME>"

        out = VOL_PATH_RE.sub(_repl_vol, out)
        out = HOME_PATH_RE.sub(_repl_home, out)

        def _repl_uuid(match: re.Match[str]) -> str:
            return self.alias_uuid(match.group(0))

        out = UUID_RE.sub(_repl_uuid, out)

        for short_hex, alias in self.short_hex_map.items():
            tag_pat = f"parent:{short_hex}"
            if tag_pat in out:
                out = out.replace(tag_pat, f"parent:{alias}")
                self.redaction_counts["short_ids_mapped"] += 1

        def _repl_email(match: re.Match[str]) -> str:
            self.redaction_counts["emails_scrubbed"] += 1
            return "<REDACTED_EMAIL>"

        out = EMAIL_RE.sub(_repl_email, out)

        for pat in SECRET_PATTERNS:
            out, n = pat.subn("<REDACTED_SECRET>", out)
            if n:
                self.redaction_counts["secrets_scrubbed"] += n

        for idx, term in enumerate(self.extra_terms, start=1):
            pat = re.compile(re.escape(term), re.IGNORECASE)
            out, n = pat.subn(f"<ACCOUNT_{idx}>", out)
            if n:
                self.redaction_counts["accounts_scrubbed"] += n

        return out

    def scrub_path(self, raw_path: str) -> str:
        if not raw_path:
            return ""
        return self.scrub_text(raw_path)


def _extract_edges_from_board(
    messages: List[Dict[str, Any]],
    known_agents: List[str],
    max_seq: Optional[int] = None,
) -> List[Dict[str, Any]]:
    valid = set(known_agents) | {"coordinator"}
    counts: Dict[Tuple[str, str], int] = {}
    for msg in messages:
        seq = int(msg.get("seq", 0) or 0)
        if max_seq is not None and seq > max_seq:
            continue
        sender = str(msg.get("agent") or "").strip()
        if not sender:
            continue
        text = str(msg.get("text") or "")
        for target in AT_MENTION_RE.findall(text):
            if target in valid and target != sender:
                counts[(sender, target)] = counts.get((sender, target), 0) + 1
    edges = [
        {"from": src, "to": dst, "count": cnt}
        for (src, dst), cnt in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))
    ]
    return edges


def _classify_edge(src: str, dst: str) -> str:
    if src == "coordinator":
        return "coord_to_worker"
    if dst == "coordinator":
        return "worker_to_coord"
    return "peer_to_peer"


def _to_utc_iso(ts_str: str) -> str:
    """Normalize local `YYYY-MM-DD HH:MM:SS` (+08:00) or ISO timestamps into UTC ISO-8601."""
    raw = (ts_str or "").strip()
    if not raw:
        return ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", raw):
        dt = datetime.fromisoformat(raw.replace(" ", "T") + "+08:00")
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return raw


def _utc_to_cst_label(utc_iso: str) -> str:
    if not utc_iso:
        return ""
    try:
        dt = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
        cst = timezone(datetime.fromisoformat("2026-01-01T08:00:00+08:00").utcoffset())
        return dt.astimezone(cst).strftime("%Y-%m-%d %H:%M:%S CST")
    except ValueError:
        return ""


def build_bundle(
    campaign_dir: Path,
    brain_root: Optional[Path],
    mode: str = "snapshot",
    extra_redact_terms: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]], Dict[str, int]]:
    status_path = campaign_dir / "latest_status.json"
    manifest_path = campaign_dir / "fleet_manifest.json"
    spec_path = campaign_dir / "fleet_spec.json"

    if not status_path.exists():
        raise FileNotFoundError(f"Missing required telemetry snapshot: {status_path}")

    raw_status = _load_json(status_path)
    raw_manifest = _load_json(manifest_path) if manifest_path.exists() else {}
    raw_spec = _load_json(spec_path) if spec_path.exists() else {}

    sanitizer = DeterministicSanitizer(
        campaign_dir=campaign_dir,
        extra_redact_terms=extra_redact_terms,
    )

    # Register deterministic aliases before scrubbing any fields
    parent_cid = str(raw_status.get("parent_conversation_id") or raw_manifest.get("parent_conversation_id") or "")
    sanitizer.register_uuid(parent_cid, "fleet-81w-meta")

    project_id = str(raw_manifest.get("project_id") or raw_spec.get("project_id") or "")
    if project_id:
        sanitizer.register_uuid(project_id, "proj-agentos-spider-kb")

    raw_sessions: List[Dict[str, Any]] = list(raw_status.get("sessions") or [])
    manifest_by_slice = {
        s.get("slice"): s for s in (raw_manifest.get("sessions") or []) if isinstance(s, dict)
    }

    # First pass: register all slice & worker UUIDs deterministically
    meta_workers: List[Dict[str, Any]] = []
    meta_swarm_dir = _locate_swarm_dir(brain_root, parent_cid)
    if meta_swarm_dir and (meta_swarm_dir / "members.json").exists():
        mm = _load_json(meta_swarm_dir / "members.json")
        members_dict = mm.get("members", mm) if isinstance(mm, dict) else {}
        worker_names = sorted(
            name for name, info in members_dict.items()
            if isinstance(info, dict) and info.get("role") != "coordinator"
        )
        for idx, name in enumerate(worker_names, start=1):
            info = members_dict[name]
            w_cid = str(info.get("conversation_id") or "")
            w_alias = f"w-meta-{idx:02d}"
            if w_cid:
                sanitizer.register_uuid(w_cid, w_alias)
            meta_workers.append(
                {
                    "id": w_alias,
                    "name": name,
                    "role": info.get("role", "worker"),
                    "phase": info.get("phase", "RUNNING"),
                    "wake_mode": info.get("wake_mode", "mentions"),
                    "state": "working" if info.get("wake_mode") == "working" else "waiting",
                }
            )

    for s_idx, sess in enumerate(raw_sessions, start=1):
        s_alias = f"fleet-81w-s{s_idx}"
        sanitizer.register_uuid(str(sess.get("conversation_id") or ""), s_alias)
        worker_details = list(sess.get("worker_details") or [])
        for w_idx, wd in enumerate(sorted(worker_details, key=lambda x: str(x.get("name") or "")), start=1):
            w_cid = str(wd.get("conversation_id") or "")
            if w_cid:
                sanitizer.register_uuid(w_cid, f"w-s{s_idx}-{w_idx:02d}")
        if mode == "live":
            cdir = _locate_swarm_dir(brain_root, str(sess.get("conversation_id") or ""))
            if cdir and (cdir / "members.json").exists():
                cm = _load_json(cdir / "members.json")
                c_members = cm.get("members", cm) if isinstance(cm, dict) else {}
                extra_names = sorted(
                    n for n, info in c_members.items()
                    if isinstance(info, dict) and info.get("role") != "coordinator"
                )
                for w_idx, name in enumerate(extra_names, start=1):
                    w_cid = str(c_members[name].get("conversation_id") or "")
                    if w_cid and w_cid.lower() not in sanitizer.uuid_map:
                        sanitizer.register_uuid(w_cid, f"w-s{s_idx}-{w_idx:02d}")

    # Capture timestamp from latest_status.json mtime (UTC ISO-8601)
    snap_mtime = datetime.fromtimestamp(status_path.stat().st_mtime, tz=timezone.utc).isoformat()

    # Build sanitized per-slice telemetry and collaboration graph
    sanitized_sessions: List[Dict[str, Any]] = []
    collab_slices: List[Dict[str, Any]] = []
    total_unique_edges = 0
    total_weighted_mentions = 0
    total_coord_to_worker = 0
    total_worker_to_coord = 0
    total_peer_to_peer = 0
    total_board_messages = 0
    child_workers_sum = 0
    running_workers_sum = 0
    state_counts = {k: 0 for k in ("boot", "running", "rework", "blocked", "review", "done", "archived")}

    for s_idx, sess in enumerate(raw_sessions, start=1):
        slice_name = str(sess.get("slice") or f"s{s_idx}")
        s_alias = f"fleet-81w-s{s_idx}"
        raw_cid = str(sess.get("conversation_id") or "")
        cdir = _locate_swarm_dir(brain_root, raw_cid)
        m_sess = manifest_by_slice.get(slice_name, {})

        # Workers & edges: snapshot mode preserves exact latest_status.json 81-worker snapshot;
        # live mode reads live members.json + board.jsonl + HANDOFF.json for post-completion refresh.
        if mode == "live" and cdir and (cdir / "members.json").exists():
            cm = _load_json(cdir / "members.json")
            c_members = cm.get("members", cm) if isinstance(cm, dict) else {}
            w_names = sorted(
                n for n, info in c_members.items()
                if isinstance(info, dict) and info.get("role") != "coordinator"
            )
            w_details_out = []
            running_w = 0
            for name in w_names:
                info = c_members[name]
                wake = str(info.get("wake_mode") or "mentions")
                w_state = "working" if wake == "working" else "waiting"
                if w_state == "working":
                    running_w += 1
                w_cid = str(info.get("conversation_id") or "")
                w_alias = sanitizer.alias_uuid(w_cid) if w_cid else f"w-s{s_idx}-{len(w_details_out)+1:02d}"
                w_details_out.append(
                    {
                        "id": w_alias,
                        "name": name,
                        "role": info.get("role", "worker"),
                        "phase": info.get("phase", "RUNNING"),
                        "wake_mode": wake,
                        "state": w_state,
                        "conversation_uri": f"conversation://{w_alias}",
                    }
                )
            board_rows = _read_jsonl(cdir / "board.jsonl")
            board_msgs = len(board_rows)
            edges_raw = _extract_edges_from_board(board_rows, w_names)
            slice_state = str(m_sess.get("state") or sess.get("state") or "running")
            handoff_path = campaign_dir / "slices" / slice_name / "HANDOFF.json"
            delivery_path = campaign_dir / "slices" / slice_name / "DELIVERY.md"
            handoff_ok = handoff_path.exists()
            delivery_ok = delivery_path.exists()
            last_line = ""
            if board_rows:
                lr = board_rows[-1]
                last_line = sanitizer.scrub_text(
                    f"#{lr.get('seq')} @{lr.get('agent')}: {str(lr.get('text') or '').replace(chr(10), ' ')[:160]}"
                )
        else:
            w_details_out = []
            for wd in sorted(list(sess.get("worker_details") or []), key=lambda x: str(x.get("name") or "")):
                w_cid = str(wd.get("conversation_id") or "")
                w_alias = sanitizer.alias_uuid(w_cid) if w_cid else f"w-s{s_idx}-{len(w_details_out)+1:02d}"
                w_details_out.append(
                    {
                        "id": w_alias,
                        "name": wd.get("name"),
                        "role": wd.get("role", "worker"),
                        "phase": wd.get("phase", "RUNNING"),
                        "wake_mode": wd.get("wake_mode", "mentions"),
                        "state": wd.get("state", "waiting"),
                        "icon": wd.get("icon", "🐝"),
                        "last_seq": wd.get("last_seq", 0),
                        "conversation_uri": f"conversation://{w_alias}",
                    }
                )
            w_names = [w["name"] for w in w_details_out]
            running_w = int(sess.get("running_workers", 0))
            board_msgs = int(sess.get("board_messages", 0))
            edges_raw = list(sess.get("collaboration_edges") or [])
            slice_state = str(sess.get("state") or "running")
            handoff_ok = bool(sess.get("handoff_ok", False))
            delivery_ok = bool(sess.get("delivery_md_exists", False))
            last_line = sanitizer.scrub_text(str(sess.get("last_board_line") or ""))

        name_to_id = {"coordinator": s_alias}
        for wd in w_details_out:
            name_to_id[str(wd["name"])] = str(wd["id"])

        edges_out = []
        s_weighted = 0
        s_c2w = 0
        s_w2c = 0
        s_p2p = 0
        for edge in edges_raw:
            src = str(edge.get("from") or "")
            dst = str(edge.get("to") or "")
            cnt = int(edge.get("count", 0))
            kind = _classify_edge(src, dst)
            s_weighted += cnt
            if kind == "coord_to_worker":
                s_c2w += cnt
            elif kind == "worker_to_coord":
                s_w2c += cnt
            else:
                s_p2p += cnt
            edges_out.append(
                {
                    "from": src,
                    "from_id": name_to_id.get(src, f"{s_alias}-{src}"),
                    "to": dst,
                    "to_id": name_to_id.get(dst, f"{s_alias}-{dst}"),
                    "count": cnt,
                    "kind": kind,
                }
            )

        total_unique_edges += len(edges_out)
        total_weighted_mentions += s_weighted
        total_coord_to_worker += s_c2w
        total_worker_to_coord += s_w2c
        total_peer_to_peer += s_p2p
        total_board_messages += board_msgs
        child_workers_sum += len(w_details_out)
        running_workers_sum += running_w
        if slice_state in state_counts:
            state_counts[slice_state] += 1

        raw_tags = []
        for sync_item in raw_status.get("sidebar_sync") or []:
            if sync_item.get("slice") == slice_name:
                raw_tags = list((sync_item.get("annotations") or {}).get("tags") or [])
                break
        sanitized_tags = [sanitizer.scrub_text(t) for t in raw_tags]

        sanitized_sessions.append(
            {
                "slice": slice_name,
                "slice_index": s_idx,
                "domain": sess.get("domain"),
                "session_id": s_alias,
                "conversation_uri": f"conversation://{s_alias}",
                "title": sanitizer.scrub_text(str(sess.get("title") or "")),
                "sidebar_title": sanitizer.scrub_text(str(sess.get("sidebar_title") or "")),
                "state": slice_state,
                "badge": sess.get("badge", "🔄"),
                "round": int(sess.get("round", 1)),
                "pinned": bool(sess.get("pinned", True)),
                "starred": bool(sess.get("starred", False)),
                "archived": bool(sess.get("archived", False)),
                "goal_title": sanitizer.scrub_text(str(sess.get("goal_title") or "")),
                "planned_tasks": int(sess.get("planned_tasks", len(w_details_out))),
                "worker_count": len(w_details_out),
                "running_workers": running_w,
                "stuck_workers": int(sess.get("stuck_workers", 0)),
                "board_messages": board_msgs,
                "collaboration_unique_edges": len(edges_out),
                "collaboration_weighted_mentions": s_weighted,
                "handoff_ok": handoff_ok,
                "delivery_md_exists": delivery_ok,
                "delivery_md_path": f"<CAMPAIGN_ROOT>/slices/{slice_name}/DELIVERY.md",
                "tags": sanitized_tags,
                "coordinator": {
                    "id": s_alias,
                    "name": "coordinator",
                    "role": "coordinator",
                    "icon": "👑",
                    "conversation_uri": f"conversation://{s_alias}",
                },
                "workers": w_names,
                "worker_details": w_details_out,
                "last_board_line": last_line,
            }
        )

        top_edge = edges_out[0] if edges_out else None
        collab_slices.append(
            {
                "slice": slice_name,
                "slice_id": s_alias,
                "domain": sess.get("domain"),
                "worker_count": len(w_details_out),
                "board_messages": board_msgs,
                "unique_edges": len(edges_out),
                "weighted_mentions": s_weighted,
                "breakdown": {
                    "coord_to_worker": s_c2w,
                    "worker_to_coord": s_w2c,
                    "peer_to_peer": s_p2p,
                },
                "top_edge": (
                    f"{top_edge['from']} -> {top_edge['to']} (x{top_edge['count']})"
                    if top_edge
                    else ""
                ),
                "edges": edges_out,
            }
        )

    # Meta-coordinator collaboration edges (from meta board.jsonl, read-only)
    meta_board_rows = _read_jsonl(meta_swarm_dir / "board.jsonl") if meta_swarm_dir else []
    meta_worker_names = [w["name"] for w in meta_workers]
    meta_max_seq = 13 if mode == "snapshot" else None
    meta_edges_raw = _extract_edges_from_board(meta_board_rows, meta_worker_names, max_seq=meta_max_seq)
    meta_name_to_id = {"coordinator": "fleet-81w-meta"}
    for mw in meta_workers:
        meta_name_to_id[mw["name"]] = mw["id"]
    meta_edges_out = [
        {
            "from": e["from"],
            "from_id": meta_name_to_id.get(e["from"], e["from"]),
            "to": e["to"],
            "to_id": meta_name_to_id.get(e["to"], e["to"]),
            "count": e["count"],
            "kind": _classify_edge(e["from"], e["to"]),
        }
        for e in meta_edges_raw
    ]

    parent_workers_count = int(raw_status.get("parent_workers_count", len(meta_workers) or 7))
    if mode == "live" and meta_workers:
        parent_workers_count = len(meta_workers)
    grand_total_workers = child_workers_sum + parent_workers_count
    known_exec_nodes = grand_total_workers + len(sanitized_sessions)
    known_total_nodes = known_exec_nodes + 1
    per_slice_formula = "+".join(str(s["worker_count"]) for s in sanitized_sessions)

    fleet_status_out: Dict[str, Any] = {
        "schema": "superswarm.sanitized_fleet_status.v1",
        "source_schema": raw_status.get("schema", "superswarm.status.v2"),
        "export_mode": mode,
        "captured_at_utc": snap_mtime,
        "launched_at_utc": raw_manifest.get("launched_at", ""),
        "fleet_id": raw_status.get("fleet_id", "agentos-spider-kb-20261227"),
        "fleet_tag": raw_status.get("fleet_tag", "agentos-spider-kb"),
        "group_id": raw_status.get("group_id", "fleet-agentos-spider-kb-20261227"),
        "title": sanitizer.scrub_text(str(raw_manifest.get("title") or raw_spec.get("title") or "")),
        "meta_session_id": "fleet-81w-meta",
        "meta_conversation_uri": "conversation://fleet-81w-meta",
        "meta_state": raw_status.get("meta_state", "running"),
        "meta_badge": raw_status.get("meta_badge", "🔄 🐝 🏁"),
        "all_done": bool(raw_status.get("all_done", False)) if mode == "snapshot" else all(
            s["state"] in ("done", "archived") for s in sanitized_sessions
        ),
        "max_round": int(raw_status.get("max_round", 1)),
        "census": {
            "total_child_sessions": len(sanitized_sessions),
            "per_slice_worker_breakdown": per_slice_formula,
            "child_workers_sum": child_workers_sum,
            "parent_meta_workers": parent_workers_count,
            "grand_total_workers": grand_total_workers,
            "slice_coordinators": len(sanitized_sessions),
            "meta_coordinator": 1,
            "known_execution_nodes": known_exec_nodes,
            "known_total_nodes": known_total_nodes,
            "running_child_workers": running_workers_sum,
            "running_meta_workers": int(raw_status.get("parent_running_workers", 1)),
            "total_child_board_messages": total_board_messages,
            "total_child_unique_collaboration_edges": total_unique_edges,
            "total_child_weighted_mentions": total_weighted_mentions,
            "rework_rounds_total": int(raw_status.get("rework_rounds_total", 0)),
            "state_counts": state_counts,
        },
        "meta_coordinator": {
            "session_id": "fleet-81w-meta",
            "conversation_uri": "conversation://fleet-81w-meta",
            "worker_count": parent_workers_count,
            "workers": meta_workers,
        },
        "sessions": sanitized_sessions,
        "anonymization": {
            "method": "deterministic_role_slot_mapping",
            "meta_id": "fleet-81w-meta",
            "slice_id_pattern": "fleet-81w-s<1..6>",
            "worker_id_pattern": "w-s<slice>-<01..NN> / w-meta-<01..07>",
            "zero_raw_uuids": True,
            "zero_local_paths": True,
        },
    }

    collab_out: Dict[str, Any] = {
        "schema": "superswarm.sanitized_collaboration_graph.v1",
        "export_mode": mode,
        "captured_at_utc": snap_mtime,
        "fleet_id": fleet_status_out["fleet_id"],
        "meta_session_id": "fleet-81w-meta",
        "totals": {
            "child_slices": len(collab_slices),
            "child_workers": child_workers_sum,
            "meta_workers": parent_workers_count,
            "grand_total_workers": grand_total_workers,
            "child_board_messages": total_board_messages,
            "child_unique_directed_edges": total_unique_edges,
            "child_weighted_mentions": total_weighted_mentions,
            "child_edge_kind_breakdown": {
                "coord_to_worker": total_coord_to_worker,
                "worker_to_coord": total_worker_to_coord,
                "peer_to_peer": total_peer_to_peer,
            },
            "meta_unique_directed_edges": len(meta_edges_out),
            "meta_weighted_mentions": sum(e["count"] for e in meta_edges_out),
            "combined_unique_directed_edges": total_unique_edges + len(meta_edges_out),
            "combined_weighted_mentions": total_weighted_mentions + sum(e["count"] for e in meta_edges_out),
        },
        "meta_session": {
            "session_id": "fleet-81w-meta",
            "worker_count": parent_workers_count,
            "unique_edges": len(meta_edges_out),
            "weighted_mentions": sum(e["count"] for e in meta_edges_out),
            "edges": meta_edges_out,
        },
        "slices": collab_slices,
    }

    # Build sanitized timeline-milestones.jsonl from real manifest + swarm.json + board.jsonl timestamps
    timeline: List[Dict[str, Any]] = []

    def add_event(
        ts: str,
        phase: str,
        actor: str,
        scope: str,
        summary: str,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> None:
        utc_ts = _to_utc_iso(ts)
        ev: Dict[str, Any] = {
            "ts": utc_ts,
            "ts_cst": _utc_to_cst_label(utc_ts),
            "phase": phase,
            "actor": actor,
            "scope": scope,
            "summary": sanitizer.scrub_text(summary),
        }
        if metrics:
            ev["metrics"] = metrics
        timeline.append(ev)

    # 1. Meta-swarm initialized
    if meta_swarm_dir and (meta_swarm_dir / "swarm.json").exists():
        msj = _load_json(meta_swarm_dir / "swarm.json")
        if msj.get("created_at"):
            add_event(
                str(msj["created_at"]),
                "meta_init",
                "fleet-81w-meta",
                "meta",
                "Meta-coordinator swarm initialized for 6-slice SpiderMap x Agent OS x KB-Standard campaign.",
                {"meta_workers_planned": parent_workers_count, "target_slices": len(sanitized_sessions)},
            )

    # 2. Fleet launch (6 parallel child sessions created with 3-lock bootstrap)
    launched_at = str(raw_manifest.get("launched_at") or "")
    if launched_at:
        add_event(
            launched_at,
            "fleet_launch",
            "fleet-81w-meta",
            "fleet",
            "Launched 6 parallel top-level child /superswarm sessions with CONTRACT.md, off_limits SHA-256 baseline, and 3-lock bootstrap.",
            {
                "child_sessions_launched": len(sanitized_sessions),
                "off_limits_files_hashed": len(raw_manifest.get("off_limits_sha256") or {}),
                "sidebar_state": "boot",
            },
        )

    # 3. 3-lock child bootstrap & meta-worker roster spawn
    if meta_board_rows:
        t_briefs = _to_utc_iso(str(meta_board_rows[0].get("time") or ""))
        brief_count = sum(1 for r in meta_board_rows if r.get("kind") == "brief")
        add_event(
            t_briefs,
            "meta_roster_spawn",
            "fleet-81w-meta",
            "meta",
            f"Spawned {brief_count} meta-coordinator specialist workers (fleet-auditor, trace-auditor, quota-guard, weknowledge-architect, integrator, e2e-verifier, monitor).",
            {"meta_workers": brief_count},
        )

    # Child swarm.json bootstrap window
    child_boot_times = []
    for s_idx, sess in enumerate(raw_sessions, start=1):
        cdir = _locate_swarm_dir(brain_root, str(sess.get("conversation_id") or ""))
        if cdir and (cdir / "swarm.json").exists():
            sj = _load_json(cdir / "swarm.json")
            if sj.get("created_at"):
                child_boot_times.append((str(sj["created_at"]), f"fleet-81w-s{s_idx}", sess["slice"]))
    if child_boot_times:
        child_boot_times.sort()
        add_event(
            child_boot_times[-1][0],
            "three_lock_bootstrap",
            "fleet-81w-s1..s6",
            "fleet",
            "All 6 child sessions completed 3-lock swarm initialization (title + plan.json + native worker rosters).",
            {
                "first_child_init_utc": child_boot_times[0][0],
                "last_child_init_utc": child_boot_times[-1][0],
                "slices_bootstrapped": len(child_boot_times),
            },
        )

    # 4. Key real milestones from meta board.jsonl
    for row in meta_board_rows:
        seq = int(row.get("seq", 0) or 0)
        if mode == "snapshot" and seq > 13:
            break
        if row.get("kind") == "brief":
            continue
        agent = str(row.get("agent") or "")
        text = str(row.get("text") or "").replace("\n", " ")
        ts = _to_utc_iso(str(row.get("time") or ""))
        if "[quota-critical]" in text:
            add_event(
                ts,
                "quota_alert",
                agent,
                "meta",
                "quota-guard detected third-party Claude pool exhaustion and alerted coordinator before worker stalls.",
                {"meta_seq": seq, "signal": "quota-critical"},
            )
        elif "[coord] Hot-swapped" in text:
            add_event(
                ts,
                "quota_hotswap",
                "coordinator",
                "meta",
                "Coordinator hot-swapped Claude-pinned meta-swarm workers in-place to Gemini 4 Neon with zero lost memory.",
                {"meta_seq": seq, "action": "in_place_model_swap"},
            )
        elif "Initial check (sidebar synced)" in text:
            add_event(
                ts,
                "slice_running",
                agent,
                "fleet-81w-s1",
                "First sidebar status sync: S1 s1-spider-crawl transitioned boot -> running while S2..S6 finalized worker rosters.",
                {"meta_seq": seq, "running_slices": 1},
            )
        elif "All 6/6 slices now" in text:
            add_event(
                ts,
                "all_slices_running",
                agent,
                "fleet",
                "All 6/6 parallel child sessions transitioned boot -> running with 3-signal sidebar HUD synced.",
                {"meta_seq": seq, "running_slices": 6, "total_slices": 6},
            )
        elif "[checkpoint] Convergence script ready" in text:
            add_event(
                ts,
                "convergence_checkpoint",
                agent,
                "meta",
                "Convergence integrator delivered deterministic idempotent converge.py (--preflight read-only default; 8-step guarded merge order).",
                {"meta_seq": seq, "checkpoint": "converge.py"},
            )
        elif mode == "live" and "[audit-pass]" in text:
            add_event(
                ts,
                "slice_audit_pass",
                agent,
                "meta",
                text[:180],
                {"meta_seq": seq},
            )
        elif mode == "live" and "State delta (sidebar synced)" in text and "review" in text:
            add_event(
                ts,
                "slice_review",
                agent,
                "fleet",
                text[:180],
                {"meta_seq": seq},
            )

    # 5. Live 81-worker snapshot audit milestone
    add_event(
        snap_mtime,
        "live_81w_audit_snapshot" if mode == "snapshot" else "live_refresh_audit",
        "fleet-81w-meta",
        "fleet",
        (
            f"Verified live fleet census: {len(sanitized_sessions)} child sessions ({per_slice_formula} = "
            f"{child_workers_sum} child workers) + {parent_workers_count} meta workers = {grand_total_workers} workers "
            f"({known_total_nodes} total nodes), {total_board_messages} child board messages, "
            f"{total_unique_edges} unique directed collaboration edges ({total_weighted_mentions} weighted mentions)."
        ),
        {
            "child_sessions": len(sanitized_sessions),
            "child_workers": child_workers_sum,
            "meta_workers": parent_workers_count,
            "grand_total_workers": grand_total_workers,
            "total_nodes": known_total_nodes,
            "running_child_workers": running_workers_sum,
            "child_board_messages": total_board_messages,
            "unique_collaboration_edges": total_unique_edges,
            "weighted_collaboration_mentions": total_weighted_mentions,
        },
    )

    timeline.sort(key=lambda item: (item.get("ts") or "", item.get("phase") or ""))
    return fleet_status_out, collab_out, timeline, sanitizer.redaction_counts


def self_audit_files(paths: List[Path], extra_forbidden: Optional[List[str]] = None) -> List[str]:
    """Scan generated files for any residual host path, secret, email, or raw 36-char UUID."""
    findings: List[str] = []
    checks: List[Tuple[str, re.Pattern[str]]] = [
        ("raw_uuid", UUID_RE),
        ("home_path", HOME_PATH_RE),
        ("volume_path", VOL_PATH_RE),
        ("email", EMAIL_RE),
    ] + [(f"secret_{i}", p) for i, p in enumerate(SECRET_PATTERNS)]
    for idx, term in enumerate(extra_forbidden or []):
        if term:
            checks.append((f"forbidden_term_{idx}", re.compile(re.escape(term), re.IGNORECASE)))

    for fp in paths:
        content = fp.read_text(encoding="utf-8")
        for label, pat in checks:
            hits = pat.findall(content)
            if hits:
                findings.append(f"{fp.name}: {label} ({len(hits)} hits, sample={hits[0]!r})")
    return findings


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sanitize and export SuperSwarm SSS v2 fleet telemetry for public GitHub publication."
    )
    parser.add_argument(
        "--campaign-dir",
        type=Path,
        required=True,
        help="Read-only path to campaign directory containing latest_status.json and fleet_manifest.json.",
    )
    parser.add_argument(
        "--brain-root",
        type=Path,
        default=Path.home() / ".gemini" / "antigravity" / "brain",
        help="Read-only Antigravity brain root containing per-conversation swarm boards.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Output directory for sanitized JSON/JSONL files.",
    )
    parser.add_argument(
        "--mode",
        choices=("snapshot", "live"),
        default="snapshot",
        help="'snapshot' reproduces the locked latest_status.json capture; 'live' re-scans live child boards.",
    )
    parser.add_argument(
        "--redact-term",
        action="append",
        default=[],
        help="Optional extra case-insensitive private term/username to scrub (repeatable).",
    )
    args = parser.parse_args(argv)

    fleet_status, collab_graph, timeline, redactions = build_bundle(
        campaign_dir=args.campaign_dir,
        brain_root=args.brain_root if args.brain_root.exists() else None,
        mode=args.mode,
        extra_redact_terms=args.redact_term,
    )

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    status_out = out_dir / "fleet-status-sanitized.json"
    collab_out = out_dir / "collaboration-edges-sanitized.json"
    timeline_out = out_dir / "timeline-milestones.jsonl"

    status_out.write_text(
        json.dumps(fleet_status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    collab_out.write_text(
        json.dumps(collab_graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    timeline_out.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in timeline),
        encoding="utf-8",
    )

    leaks = self_audit_files([status_out, collab_out, timeline_out], extra_forbidden=args.redact_term)
    summary = {
        "ok": len(leaks) == 0,
        "mode": args.mode,
        "outputs": [status_out.name, collab_out.name, timeline_out.name],
        "workers": fleet_status["census"]["grand_total_workers"],
        "nodes": fleet_status["census"]["known_total_nodes"],
        "unique_edges": collab_graph["totals"]["child_unique_directed_edges"],
        "weighted_mentions": collab_graph["totals"]["child_weighted_mentions"],
        "timeline_events": len(timeline),
        "redaction_counts": redactions,
        "leaks": leaks,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not leaks else 2


if __name__ == "__main__":
    sys.exit(main())
