"""Optional, compact observation trail supplied by the local fleet supervisor.

MCP reads never write a trail. Only a local supervisor can save a point.
The sidecar is bound to the manifest, launch and named groups. Free-form
strings, chats, tool results, worker IDs and file paths never come from it.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile

from fleet_feedback import COUNTERS

SCHEMA = "superswarm.inline.history.v1"
LIMIT = 180
MAX_BYTES = 512 * 1024
PHASES = ("boot", "running", "blocked", "rework", "review", "done", "archived")
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z")


def _path(manifest):
    return Path(manifest).with_suffix(".inline.json")


def _header(manifest, snapshot):
    return {"schema": SCHEMA, "fleet_id": snapshot["fleet_id"], "launched_at": manifest["launched_at"],
            "groups": [g["name"] for g in snapshot["groups"]]}


def _point(snap):
    rows = []
    for g in snap["groups"]:
        rows.append({"state": g["state"], "round": g["round"], "board": g["board_seq"],
                     "ready": g["ready"], "signed": g["accepted"],
                     "counts": {key: g[key] for key in COUNTERS},
                     "members": [[w["name"], w["status"]] for w in g.get("members", [])]})
    return {"at": snap["at"], "phase": snap["phase"], "rows": rows}


def _load(path, header):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        return []
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or any(doc.get(k) != v for k, v in header.items()):
        return []
    points = doc.get("points")
    return points if isinstance(points, list) and len(points) <= LIMIT else []


def save_points(path, manifest, snapshots, *, append=False):
    """Local supervisor only. Never part of either tool's MCP handler."""
    path = _path(path)
    header = _header(manifest, snapshots[-1])
    if path.is_symlink():
        raise ValueError("symlink")
    points = _load(path, header) if append else []
    if append and path.exists() and not points:
        raise ValueError("existing file has a different format or origin")
    updated = False
    for sample in snapshots:
        if _header(manifest, sample) != header or sample["connection"] != "ok":
            raise ValueError("wrong observation")
        point = _point(sample)
        if points and point["at"] <= points[-1]["at"]:
            continue
        if points and all(points[-1][k] == point[k] for k in ("phase", "rows")):
            continue
        points.append(point)
        updated = True
    if not updated:
        return len(points)
    points = points[-LIMIT:]
    while points:
        raw = json.dumps(dict(header, points=points), separators=(",",":"), ensure_ascii=False).encode()
        if len(raw) <= MAX_BYTES:
            break
        points.pop(0)
    if not points:
        raise ValueError("trail too large")
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".inline-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return len(points)


def _number(value):
    if type(value) is not int or value < 0 or value > 10**9:
        raise ValueError("invalid observation count")
    return value


def _state(value):
    if value not in PHASES:
        raise ValueError("invalid stored phase")
    return value


def _expand(point, current):
    if not TIMESTAMP.fullmatch(point["at"]) or len(point["rows"]) != len(current["groups"]):
        raise ValueError("invalid observation")
    datetime.strptime(point["at"], "%Y-%m-%dT%H:%M:%S.%fZ")
    groups = []
    for item, live in zip(point["rows"], current["groups"]):
        counts = {k:_number(item["counts"][k]) for k in COUNTERS}
        g = dict(name=live["name"], state=_state(item["state"]), round=_number(item["round"]),
                 board_seq=_number(item["board"]), ready=item["ready"] is True,
                 accepted=item["signed"] is True, total=sum(counts.values()), **counts)
        if g["state"] == "done" and not g["accepted"]:
            g["state"] = "review"
        # Only project validated, current public labels. Unknown or retired names are omitted.
        known = {w["name"] for w in live.get("members", [])}
        members = item["members"]
        if len(members) == g["total"] <= 12 and all(name in known and state in COUNTERS for name,state in members):
            hist = Counter(state for _,state in members)
            if all(hist[k] == counts[k] for k in COUNTERS):
                g["members"] = [{"name":name,"status":state} for name,state in members]
        groups.append(g)
    state = _state(point["phase"])
    signed = sum(g["accepted"] for g in groups)
    if state == "done" and signed < len(groups):
        state = "review"
    return dict(current, at=point["at"], phase=state, groups=groups,
                ready=sum(g["ready"] for g in groups), signed=signed,
                total=sum(g["total"] for g in groups), board=sum(g["board_seq"] for g in groups),
                **{k:sum(g[k] for g in groups) for k in COUNTERS})


def read_prior(path, manifest, current):
    """Bad, stale or unrelated trails must never override the current live reading."""
    try:
        points = _load(_path(path), _header(manifest, current))
        if not points:
            return []
        start = datetime.fromisoformat(manifest["launched_at"].replace("Z", "+00:00")).astimezone(timezone.utc)
        prev = start.strftime("%Y-%m-%dT%H:%M:%S.%f")[:23]+"Z"
        prior = []
        for point in points:
            if not prev <= point["at"] <= current["at"] or (prior and prev == point["at"]):
                return []
            snap = _expand(point, current)
            if prior and prior[-1]["phase"] == "archived":
                return []
            prior.append(snap)
            prev = point["at"]
        if prior[-1]["phase"] == "archived" and _point(prior[-1])["rows"] != _point(current)["rows"]:
            return []
        if prior[-1]["phase"] == "archived" and current["phase"] != "archived":
            return []
        return prior
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
        return []
