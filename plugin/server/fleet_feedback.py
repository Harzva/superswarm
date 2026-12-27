"""Shared, read-only accounting for the fleet CLI and the EdgeDeck scanner."""
from __future__ import annotations

import json
import os
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from typing import Any, Dict, Optional

DEFAULT_PORT = 3868
HOSTS = ("codex", "antigravity", "cli", "unknown")
COUNTERS = ("working", "delivered", "stuck", "auto_cleaned", "retired", "waiting")


def public_task(value):
    """Accept a short display label, never an instruction, path, URL, ID or credential."""
    if not isinstance(value, str) or len(value) > 48:
        return ""
    value = value.strip()
    if (not re.fullmatch(r"[\w \u3000·，、。！？()（）\-]{1,40}", value)
            or re.search(r"secret|token|password|passwd|credential|cookie|bearer|api[_ -]?key|private[_ -]?key|密钥|密码|令牌|凭据|验证码|(?:sk|ghp|gho|ghs|ghu)[_-]|[A-Za-z0-9_-]{20}|\d{7,}", value, re.I)):
        return ""
    return " ".join(value.split())


def public_tasks(mapping):
    if not isinstance(mapping, dict):
        return {}
    return {name: label for name, value in list(mapping.items())[:320]
            if isinstance(name, str) and name != "coordinator" and re.fullmatch(r"[\w.-]{1,64}", name)
            and (label := public_task(value))}


def launch_host(explicit: Optional[str] = None) -> str:
    """Only detect at launch. Looking at an old fleet never changes its origin."""
    value = (explicit or os.getenv("SUPERSWARM_INITIATOR") or "").strip().lower()
    if value:
        if value not in HOSTS:
            raise ValueError("initiator must be one of " + ", ".join(HOSTS))
        return value
    if os.getenv("CODEX_THREAD_ID") or os.getenv("CODEX_SESSION_ID"):
        return "codex"
    if os.getenv("ANTIGRAVITY_CONVERSATION_ID") or os.getenv("AGY_CONVERSATION_ID"):
        return "antigravity"
    return "cli"


def session_root(root: Path, cid: str) -> Path:
    """Read a CLI-native swarm only if its exact id is absent on Desktop.

    Explicit sandbox roots remain isolated. Never redirect RPCs or edit either store.
    """
    if not cid or not re.fullmatch(r"[A-Za-z0-9_-]+", cid):
        return root
    desktop = Path.home() / ".gemini" / "antigravity" / "brain"
    if root != desktop:
        return root
    suffix = Path(cid) / ".system_generated" / "swarm"
    if (root / suffix / "members.json").is_file():
        return root
    cli = Path(os.getenv("SUPERSWARM_AGY_CLI_DIR") or desktop.parent.with_name("antigravity-cli")) / "brain"
    return cli if (cli / suffix).is_dir() else root


def panel_url(fleet_id: str, port: int = DEFAULT_PORT) -> str:
    return "http://127.0.0.1:%d/?" % port + urlencode({"fleet_id": fleet_id})


def cleanup_receipt(session: dict, name: str, seq: int, root: Path) -> dict:
    """Record a coordinator-confirmed stale worker retirement, never kill anything."""
    cid = session.get("conversation_id", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", cid) or not name or name.lower() == "coordinator" or seq < 1:
        raise ValueError("Invalid cleanup reference")
    folder = session_root(root, cid) / cid / ".system_generated" / "swarm"
    raw = json.loads((folder / "members.json").read_text(encoding="utf-8"))
    members = raw.get("members", raw) if isinstance(raw, dict) else raw
    if isinstance(members, list):
        members = {m.get("name"): m for m in members if isinstance(m, dict)}
    worker = members.get(name) or {}
    if not worker.get("killed") or not worker.get("conversation_id") or worker.get("role") == "coordinator":
        raise ValueError("Cleanup requires a retired worker with a stable id")
    with (folder / "board.jsonl").open(encoding="utf-8") as board:
        for line in board:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            text = str(msg.get("text") or "")
            if (str(msg.get("seq")) == str(seq) and (msg.get("agent") or msg.get("sender")) == "coordinator"
                    and "[done]" in text.lower() and re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", text)
                    and re.search(r"清理|退役|回收|kill|retire", text, re.I)):
                return {"reason": "stale_working", "session_id": cid, "worker": name,
                        "worker_id": worker["conversation_id"], "board_seq": seq}
    raise ValueError("Missing coordinator [done] retirement receipt for this worker and board sequence")


def _artifact(candidate: Any, base: Path) -> Optional[Path]:
    if not isinstance(candidate, str) or not candidate or any(ord(c) < 32 for c in candidate):
        return None
    p = Path(candidate).expanduser()
    if not p.is_absolute():
        p = base / p
    if (p.name in {"HANDOFF.json", "DELIVERY.md", "FLEET_REPORT.md", "fleet_report.json"}
            or any(x.startswith(".") or x.lower() in {"credentials", "secrets"} for x in p.parts)
            or re.search(r"credential|secret|token|password|cookie|\.(pem|key|p12)$", p.name, re.I)):
        return None
    try:
        return p if p.is_file() else None
    except (OSError, ValueError):
        return None


def _worker_state(w: dict, complete: bool, cleanup_ids: set) -> str:
    if w.get("killed") or w.get("state") in ("killed", "retired"):
        return "auto_cleaned" if w.get("conversation_id") in cleanup_ids else "retired"
    if w.get("state") in ("stuck", "error", "blocked", "failed", "crashed"):
        return "stuck"
    if w.get("wake_mode") == "working" or w.get("state") in ("working", "active", "running", "executing"):
        # A final receipt while still 'working' is a discrepancy for verification, never a kill trigger.
        return "stuck" if complete else "working"
    if complete or w.get("posted_done") or w.get("state") in ("done", "completed", "finished") and "posted_done" not in w:
        return "delivered"
    return "waiting"


def heartbeat(fleet: Dict[str, Any], manifest: dict) -> dict:
    """Disjoint worker states for the current slice rounds. Keep legacy on-roster totals intact."""
    sessions = {s.get("slice"): s for s in manifest.get("sessions") or [] if isinstance(s, dict)}
    counters = Counter()
    groups = []
    artifacts = []
    signed = ready = 0
    base = Path(manifest.get("workspace_root") or ".")
    featured = _artifact(manifest.get("latest_artifact"), base)
    for row in fleet.get("sessions") or []:
        sid = row.get("slice")
        spec = sessions.get(sid, {})
        cid = row.get("conversation_id")
        ids = {r["worker_id"] for r in spec.get("cleanup_receipts") or [] if isinstance(r, dict)
               and r.get("session_id") == cid and r.get("reason") == "stale_working" and r.get("board_seq")
               and r.get("worker_id")}
        board = row.get("board") or {}
        handoff = row.get("handoff") or {}
        delivery = row.get("delivery") or {}
        board_done = bool(row.get("board_done", board.get("board_done")))
        valid = row.get("handoff_ok", (row.get("gates") or {}).get("handoff_ok"))
        complete = bool(valid and row.get("delivery_md_exists", delivery.get("exists")) and board_done)
        # A passing handoff can be pending human/coordinator review. Never count it twice.
        accepted = bool(row.get("state") in ("done", "archived") and
                        (spec.get("accepted") is True or ("accepted" not in spec and
                         spec.get("state") in ("done", "archived") and valid)))
        signed += int(accepted)
        ready += int(complete)
        members = list(row.get("worker_details", row.get("workers") or [])) + list(row.get("retired_worker_details") or [])
        counts = Counter(_worker_state(w, complete, ids) for w in members if isinstance(w, dict))
        counters.update(counts)
        groups.append({"slice": sid, "state": row.get("state"), "round": row.get("round", 1),
                       "total": sum(counts.values()), "ready": complete, "accepted": accepted,
                       "board_seq": row.get("last_seq", board.get("last_seq", 0)),
                       **{key: counts[key] for key in COUNTERS}})
        if valid:
            for name in row.get("files_created", handoff.get("files_created", [])) or []:
                artifact = _artifact(name, base)
                if artifact:
                    try:
                        artifacts.append((artifact.stat().st_mtime_ns, str(artifact)))
                    except OSError:
                        pass
    latest = str(featured) if featured else max(artifacts, default=(0, ""))[1]
    if latest:
        try:
            latest = str(Path(latest).relative_to(Path.home()))
            latest = "~/" + latest
        except ValueError:
            pass
    return {"schema": "superswarm.heartbeat.v1", "initiator": fleet.get("initiator") or "unknown",
            "title": manifest.get("title") or fleet["fleet_id"],
            "fleet_id": fleet["fleet_id"], "phase": fleet.get("meta_state") or fleet.get("status") or "boot",
            "groups": groups, "group_count": len(groups), "ready_groups": ready,
            "delivered_groups": signed, "total_created_workers": sum(counters.values()),
            **{key + "_workers": counters[key] for key in COUNTERS},
            "latest_artifact": latest, "panel_url": panel_url(fleet["fleet_id"])}


def compact(beat: dict, connected: Optional[bool] = None) -> str:
    host = {"codex": "Codex", "antigravity": "Antigravity", "cli": "CLI"}.get(beat["initiator"], "来源未标记")
    phase = {"boot": "启动", "running": "执行", "review": "待验收", "rework": "返工",
             "blocked": "阻塞", "archived": "已归档", "done": "已交付"}.get(beat["phase"], beat["phase"])
    title = " ".join(str(beat.get("title") or beat["fleet_id"]).split())[:96]
    first = f"{host} → Antigravity · {title} · {phase} · 回执 {beat['ready_groups']}/{beat['group_count']} · 签收 {beat['delivered_groups']}/{beat['group_count']} 组"
    counts = " · ".join(f"{label} {beat[key + '_workers']}" for key, label in
                       (("working", "活跃"), ("delivered", "已交付"), ("stuck", "卡顿"), ("auto_cleaned", "已自动清理"),
                        ("waiting", "等待"), ("retired", "其他退役")) if key not in ("waiting", "retired") or beat[key + "_workers"])
    panel = "实时观测台" if connected else "观测台未连接" if connected is False else "观测台地址"
    return (f"{first}\nWorker 累计 {beat['total_created_workers']} · {counts}\n"
            f"最新产物 {beat['latest_artifact'] or '待交付'}\n{panel} {beat['panel_url']}")
