"""Minimal event projection for the inline card. Never pass board prose or prompts."""
from __future__ import annotations

from datetime import datetime
import re

import fleet_feedback as feedback

# A mention followed by a marker is a receipt. An instruction quoting the marker isn't.
_DONE = re.compile(r"^(?:@[\w.-]+[ \t,:，：]*)*\[done\](?:\s|[,:.，。：]|$)", re.I)
_WALL_TIME = re.compile(r"(?:\d{4}-\d{2}-\d{2}[ T])?(\d{2}:\d{2}:\d{2})(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?$")


def clock_label(value):
    """Board clocks are local wall times. Convert zoned timestamps to host time."""
    if not isinstance(value, str) or len(value) > 36 or not _WALL_TIME.fullmatch(value):
        return ""
    try:
        if len(value) == 8:
            return datetime.strptime(value, "%H:%M:%S").strftime("%H:%M:%S")
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return (dt.astimezone() if dt.tzinfo else dt).strftime("%H:%M:%S")
    except (ValueError, OverflowError, OSError):
        return ""


def index(plan, board, *, public_plan=False):
    """Use the scanner's exact in-memory read. Only explicitly public titles leave this layer."""
    planned, receipts = {}, {}
    tasks = plan.get("tasks") if isinstance(plan, dict) else None
    items = tasks.items() if isinstance(tasks, dict) else enumerate(tasks) if isinstance(tasks, list) else ()
    for ref, task in items:
        if isinstance(task, str) and public_plan and isinstance(ref, str):
            label = feedback.public_task(task)
            if label:
                planned[ref] = label
            continue
        if not isinstance(task, dict):
            continue  # Do not extract from a legacy worker prompt.
        name = task.get("worker") or task.get("owner") or task.get("assignee") or ref
        label = feedback.public_task(task.get("display_title"))
        if label and isinstance(name, str):
            planned[name] = label
    planned = feedback.public_tasks(planned)
    for msg in board:
        who = msg.get("agent") or msg.get("sender")
        if not isinstance(who, str) or who == "coordinator":
            continue
        text = msg.get("text")
        if not isinstance(text, str) or not _DONE.match(text[:256].lstrip()):
            continue
        try:
            seq = int(msg.get("seq", 0))
        except (TypeError, ValueError, OverflowError):
            seq = 0
        if not 0 < seq <= 10**9:
            receipts[who] = (0, "")  # This posting cannot establish a relative order.
        elif who not in receipts or seq < receipts[who][0]:
            receipts[who] = (seq, clock_label(msg.get("time") or msg.get("timestamp")))
    return planned, receipts


def decorate(group, row, spec, events, small, public_name):
    """Receipts are local to one session. Never compare independent boards by sequence."""
    planned, receipts = events
    if group["round"] != 1:
        planned = {}
    if spec.get("worker_tasks_round", 1) == group["round"]:
        planned.update(feedback.public_tasks(spec.get("worker_tasks")))
    members = list(row.get("workers") or []) + list(row.get("retired_worker_details") or [])
    ids = {r["worker_id"] for r in (spec.get("cleanup_receipts") or []) if isinstance(r, dict)
           and r.get("session_id") == row.get("conversation_id") and r.get("reason") == "stale_working"
           and r.get("board_seq") and r.get("worker_id")}
    listed, verified = [], []
    # An existing board can include receipts from a previous round. Require a known
    # boundary for rework. Never turn a possible prior-round posting into a winner.
    first_round = group["round"] == 1 and group.get("state") != "rework"
    for i, w in enumerate(members):
        raw_name = w.get("name")
        person = {"name": public_name(raw_name, "成员 "+str(i+1), 22),
                  "status": feedback._worker_state(w, group["ready"], ids)}
        if raw_name in planned:
            person["task"] = planned[raw_name]
        if first_round and person["status"] == "delivered" and raw_name in receipts:
            seq, when = receipts[raw_name]
            if 0 < seq <= group["board_seq"]:
                person["seq"] = seq
                if when:
                    person["at"] = when
                verified.append(person)
        listed.append(person)
    if small:
        group["members"] = listed
    else:
        # One confirmed active assignment keeps large groups compact.
        focus = next((w for w in listed if w["status"] == "working" and w.get("task")), None)
        if focus:
            group["focus"] = focus
    if (row.get("board") or {}).get("board_done"):
        group["reported"] = True
    if verified:
        verified.sort(key=lambda w: w["seq"])
        # A tie or an unobserved receipt must not be broken by roster order.
        if (len(verified) == group["delivered"]
                and len({w["name"] for w in listed}) == len(listed)
                and not any(pair[0] < verified[0]["seq"] for pair in receipts.values())
                and (len(verified) == 1 or verified[0]["seq"] != verified[1]["seq"])):
            group["first"] = verified[0]
    if small and not group["total"] and 0 < len(planned) <= 12 and not group["ready"] and group["state"] in ("boot", "running"):
        group["planned"] = [{"name": public_name(name, "成员", 22), "task": title}
                            for name, title in planned.items()]
