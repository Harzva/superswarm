import colorsys
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "superswarm.py"
PLUGIN_DIR = ROOT / "plugin"
SERVER_DIR = PLUGIN_DIR / "server"
MCP_SERVER = SERVER_DIR / "mcp_server.py"

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import swarm_scanner  # noqa: E402

TEN_MIB = 10 * 1024 * 1024
ONE_MIB = 1024 * 1024


def _make_dummy_secrets() -> Dict[str, str]:
    # Construct dynamically so static privacy scans stay at 0 hits.
    return {
        "sk": "sk-" + "test1234567890abcdef",
        "ghp": "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWx",
        "aiza": "AIza" + "SyDummyKey1234567890123",
        "path": "/" + "Users/alice/private/secret.txt",
    }


def _create_fixture_swarm(brain_root: Path, session_id: str = "fixture-sprint-01") -> Dict[str, str]:
    secrets = _make_dummy_secrets()
    swarm_dir = brain_root / session_id / ".system_generated" / "swarm"
    swarm_dir.mkdir(parents=True, exist_ok=True)

    swarm_meta = {
        "swarm_id": session_id,
        "title": "Fixture Observability Sprint",
        "backend": "local",
        "created_at": "2026-12-24T01:00:00Z",
    }
    members = {
        "title": "Fixture Observability Sprint",
        "members": {
            "coordinator": {
                "role": "coordinator",
                "phase": "working",
                "workspace_mode": "inherit",
                "model": "gemini-4-neon-high",
                "last_read_seq": 8,
            },
            "core-1": {
                "role": "author",
                "phase": "working",
                "workspace_mode": "share",
                "model": "gemini-4-neon-high",
                "last_read_seq": 6,
            },
            "ui-helper": {
                "role": "ui",
                "phase": "waiting",
                "workspace_mode": "share",
                "model": "gemini-4-carbon-high",
                "fork": "core-1",
                "wait_since": 4,
                "last_read_seq": 5,
            },
            "stuck-worker": {
                "role": "worker",
                "phase": "stuck",
                "workspace_mode": "inherit",
                "desired_model": "gemini-4-neon-high",
                "applied_model": "gemini-4-hydrogen-low",
                "last_read_seq": 3,
                "last_park_blocked_seq": 3,
            },
            "idle-slot": {
                "role": "pending",
                "phase": "not_started",
                "workspace_mode": "inherit",
                "last_read_seq": 0,
            },
            "verifier-1": {
                "role": "verifier",
                "phase": "waiting",
                "workspace_mode": "inherit",
                "model": "gemini-4-neon-high",
                "last_read_seq": 7,
            },
            "monitor": {
                "role": "monitor",
                "phase": "waiting",
                "workspace_mode": "inherit",
                "model": "gemini-4-hydrogen-low",
                "wait_since": 6,
                "last_read_seq": 6,
            },
            "done-worker": {
                "role": "docs",
                "phase": "waiting",
                "workspace_mode": "inherit",
                "model": "gemini-4-neon-high",
                "last_read_seq": 8,
            },
        },
    }
    plan = {
        "goal": {"title": "Ship Fixture Sprint", "line": "Verify scanner states, graph, caps, and redaction."},
        "tasks": {
            "core-1": "Core module",
            "ui-helper": "UI module",
            "stuck-worker": "Stuck module",
            "idle-slot": "Idle slot",
            "verifier-1": "Verify changes",
            "done-worker": "Docs update",
        },
        "threads": [
            {
                "id": "t-core",
                "title": "Core & UI",
                "goal": "Build core and UI in parallel",
                "tasks": ["core-1", "ui-helper", "stuck-worker", "idle-slot"],
            },
            {
                "id": "t-qa",
                "title": "QA & Docs",
                "goal": "Verify and finalize docs",
                "tasks": ["verifier-1", "done-worker"],
            },
        ],
    }
    board_msgs: List[Dict[str, Any]] = [
        {
            "seq": 1,
            "time": "2026-12-24 01:00:01",
            "agent": "coordinator",
            "channel": "core",
            "kind": "brief",
            "text": "@core-1 Start backend tasks=[a, b] and leak check " + secrets["sk"],
        },
        {
            "seq": 2,
            "time": "2026-12-24 01:01:00",
            "agent": "core-1",
            "channel": "core",
            "kind": "normal",
            "text": "@ui-helper Checkpoint ready per #1; see plugin/server/swarm_scanner.py and " + secrets["ghp"],
        },
        {
            "seq": 3,
            "time": "2026-12-24 01:02:00",
            "agent": "ui-helper",
            "channel": "ui",
            "kind": "normal",
            "text": "Screenshot: docs/screens/workbench-overview.png | Built UI per #2 @core-1 @#qa " + secrets["aiza"],
        },
        {
            "seq": 4,
            "time": "2026-12-24 01:03:00",
            "agent": "stuck-worker",
            "channel": "core",
            "kind": "normal",
            "text": "[quota] Hit limit reading " + secrets["path"],
        },
        {
            "seq": 5,
            "time": "2026-12-24 01:04:00",
            "agent": "monitor",
            "channel": "main",
            "kind": "normal",
            "text": "[stall] @stuck-worker No reply since #4, please switch model in-place.",
        },
        {
            "seq": 6,
            "time": "2026-12-24 01:05:00",
            "agent": "verifier-1",
            "channel": "qa",
            "kind": "normal",
            "text": "@core-1 Rejected regression in #2, must fix before merge.",
        },
        {
            "seq": 7,
            "time": "2026-12-24 01:06:00",
            "agent": "coordinator",
            "channel": "main",
            "kind": "normal",
            "text": "@all Reminder to cite #seq; hot-swap enabled via action: 'model' for @stuck-worker.",
        },
        {
            "seq": 8,
            "time": "2026-12-24 01:07:00",
            "agent": "done-worker",
            "channel": "main",
            "kind": "normal",
            "text": "@coordinator [done] Docs finished referencing #3.",
        },
    ]

    (swarm_dir / "swarm.json").write_text(json.dumps(swarm_meta), encoding="utf-8")
    (swarm_dir / "members.json").write_text(json.dumps(members), encoding="utf-8")
    (swarm_dir / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (swarm_dir / "board.jsonl").write_text(
        "\n".join(json.dumps(m) for m in board_msgs) + "\n",
        encoding="utf-8",
    )
    return secrets


def _run_mcp_stdio(requests: List[Dict[str, Any]], brain_root: Path) -> List[Dict[str, Any]]:
    env = os.environ.copy()
    env["SUPERSWARM_BRAIN_ROOT"] = str(brain_root)
    payload = "\n".join(json.dumps(r) for r in requests) + "\n"
    proc = subprocess.run(
        [sys.executable, str(MCP_SERVER)],
        input=payload,
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"mcp_server exited {proc.returncode}: stderr={proc.stderr}")
    responses: List[Dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        responses.append(json.loads(line))
    return responses


class TestSwarmScanner(unittest.TestCase):
    def test_fixture_states_caps_graph_and_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            brain_root = Path(td)
            secrets = _create_fixture_swarm(brain_root, "fixture-sprint-01")

            summaries = swarm_scanner.list_swarms(limit=20, brain_root=brain_root, include_demo=False)
            self.assertEqual(len(summaries), 1)
            s0 = summaries[0]
            self.assertEqual(s0["id"], "fixture-sprint-01")
            self.assertFalse(s0["is_demo"])
            self.assertEqual(s0["member_count"], 8)
            self.assertEqual(s0["active_count"], 2)       # coordinator, core-1
            self.assertEqual(s0["waiting_count"], 3)      # ui-helper, verifier-1, monitor
            self.assertEqual(s0["stuck_count"], 1)        # stuck-worker
            self.assertEqual(s0["not_started_count"], 1)  # idle-slot
            self.assertEqual(s0["done_count"], 1)         # done-worker
            self.assertEqual(s0["cap_score"], 12)
            self.assertTrue(s0["has_plan"])

            detail = swarm_scanner.get_swarm_detail("fixture-sprint-01", brain_root=brain_root)
            self.assertEqual(detail["states"]["moving"], 2)
            self.assertEqual(detail["states"]["waiting"], 3)
            self.assertEqual(detail["states"]["stuck"], 1)
            self.assertEqual(detail["states"]["not_started"], 1)
            self.assertEqual(detail["states"]["done"], 1)

            # Exact 12-cap live audit
            caps = detail["capabilities"]
            self.assertEqual(len(caps), 12)
            self.assertTrue(all(isinstance(c["active"], bool) and c["active"] for c in caps))
            self.assertTrue(all(c["evidence"] and c["fix_prompt"] for c in caps))

            # Directed graph edge kinds & stats
            edge_kinds = {e["kind"] for e in detail["graph"]["edges"]}
            self.assertTrue(
                {"coord_to_worker", "peer_to_peer", "worker_to_coord", "monitor_nudge", "verifier_reject"}.issubset(
                    edge_kinds
                )
            )
            stats = detail["graph"]["stats"]
            self.assertGreater(stats["peer_ratio"], 0.0)
            self.assertGreater(stats["seq_cite_ratio"], 0.0)
            self.assertGreater(stats["at_all_ratio"], 0.0)
            self.assertGreaterEqual(stats["verifier_rejections"], 1)
            self.assertGreaterEqual(stats["monitor_nudges"], 1)

            # Alerts include stuck-worker
            self.assertTrue(any(a["member"] == "stuck-worker" for a in detail["alerts"]))

            # Secret & private path redaction
            serialized = json.dumps(detail, ensure_ascii=False)
            for label, secret_val in secrets.items():
                self.assertNotIn(secret_val, serialized, f"Unredacted {label} leaked into scanner detail")

    def test_demo_fallback_when_empty(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            summaries = swarm_scanner.list_swarms(limit=10, brain_root=Path(td), include_demo=True)
            self.assertGreaterEqual(len(summaries), 1)
            self.assertTrue(summaries[0]["is_demo"])
            detail = swarm_scanner.get_swarm_detail(brain_root=Path(td))
            self.assertEqual(len(detail["capabilities"]), 12)
            self.assertLess(len(json.dumps(detail, ensure_ascii=False).encode("utf-8")), ONE_MIB)

    def test_working_phase_beats_startup_nudge_park_block_and_drift(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            brain_root = Path(td)
            swarm_dir = brain_root / "working-priority-01" / ".system_generated" / "swarm"
            swarm_dir.mkdir(parents=True, exist_ok=True)
            members = {
                "title": "Working Priority Test",
                "members": {
                    "coordinator": {"role": "coordinator", "phase": "working", "last_read_seq": 10},
                    "active-worker": {
                        "role": "author",
                        "phase": "working",
                        "last_nudged_seq": 10,
                        "last_park_blocked_seq": 5,
                        "last_read_seq": 5,
                        "desired_model": "gemini-4-neon-high",
                        "applied_model": "gemini-4-hydrogen-low",
                    },
                },
            }
            board = [
                {"seq": 1, "time": "2026-12-24 01:00:01", "agent": "coordinator", "kind": "brief", "text": "@active-worker Start"},
            ]
            (swarm_dir / "swarm.json").write_text(json.dumps({"swarm_id": "working-priority-01", "title": "Working Priority Test"}), encoding="utf-8")
            (swarm_dir / "members.json").write_text(json.dumps(members), encoding="utf-8")
            (swarm_dir / "board.jsonl").write_text("\n".join(json.dumps(m) for m in board) + "\n", encoding="utf-8")

            detail = swarm_scanner.get_swarm_detail("working-priority-01", brain_root=brain_root)
            by_name = {m["name"]: m for m in detail["states"]["members"]}
            self.assertEqual(by_name["active-worker"]["last_seq"], 0)
            self.assertEqual(by_name["active-worker"]["state_bucket"], "moving")
            self.assertEqual(detail["states"]["stuck"], 0)

    def test_waiting_with_monitor_stall_nudge_classifies_stuck(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            brain_root = Path(td)
            swarm_dir = brain_root / "stall-nudge-01" / ".system_generated" / "swarm"
            swarm_dir.mkdir(parents=True, exist_ok=True)
            members = {
                "title": "Monitor Stall Test",
                "members": {
                    "coordinator": {"role": "coordinator", "phase": "waiting", "last_read_seq": 15},
                    "monitor": {"role": "monitor", "phase": "waiting", "last_read_seq": 15},
                    "stalled-worker": {"role": "author", "phase": "waiting", "last_read_seq": 15},
                    "startup-only-worker": {"role": "author", "phase": "waiting", "last_nudged_seq": 15, "last_read_seq": 5},
                },
            }
            board = [
                {"seq": 5, "time": "2026-12-24 01:05:00", "agent": "stalled-worker", "kind": "normal", "text": "Working on parser"},
                {"seq": 15, "time": "2026-12-24 01:15:00", "agent": "monitor", "kind": "normal", "text": "[stall] @stalled-worker No reply since #5"},
            ]
            (swarm_dir / "swarm.json").write_text(json.dumps({"swarm_id": "stall-nudge-01", "title": "Monitor Stall Test"}), encoding="utf-8")
            (swarm_dir / "members.json").write_text(json.dumps(members), encoding="utf-8")
            (swarm_dir / "board.jsonl").write_text("\n".join(json.dumps(m) for m in board) + "\n", encoding="utf-8")

            detail = swarm_scanner.get_swarm_detail("stall-nudge-01", brain_root=brain_root)
            by_name = {m["name"]: m for m in detail["states"]["members"]}
            self.assertEqual(by_name["stalled-worker"]["last_seq"], 5)
            self.assertEqual(by_name["stalled-worker"]["state_bucket"], "stuck")
            self.assertEqual(by_name["startup-only-worker"]["state_bucket"], "waiting")

    def test_multi_round_brief_resets_coordinator_done(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            brain_root = Path(td)
            swarm_dir = brain_root / "multi-round-01" / ".system_generated" / "swarm"
            swarm_dir.mkdir(parents=True, exist_ok=True)
            members = {
                "title": "Multi-Round Test",
                "members": {
                    "coordinator": {"role": "coordinator", "phase": "working", "last_read_seq": 26},
                    "round2-working": {"role": "author", "phase": "working", "last_read_seq": 26},
                    "round2-waiting": {"role": "verifier", "phase": "waiting", "last_read_seq": 26},
                },
            }
            # Round 1: coordinator posts [done] at #25 -> waiting worker becomes done.
            board = [
                {"seq": 25, "time": "2026-12-24 01:25:00", "agent": "coordinator", "kind": "normal", "text": "[done] Round 1 complete."},
            ]
            (swarm_dir / "swarm.json").write_text(json.dumps({"swarm_id": "multi-round-01", "title": "Multi-Round Test"}), encoding="utf-8")
            (swarm_dir / "members.json").write_text(json.dumps(members), encoding="utf-8")
            (swarm_dir / "board.jsonl").write_text("\n".join(json.dumps(m) for m in board) + "\n", encoding="utf-8")

            detail_r1 = swarm_scanner.get_swarm_detail("multi-round-01", brain_root=brain_root)
            by_name_r1 = {m["name"]: m for m in detail_r1["states"]["members"]}
            self.assertEqual(by_name_r1["round2-waiting"]["state_bucket"], "done")

            # Round 2: new brief at #26 resets coordinator_done so new workers stay moving/waiting.
            board.append(
                {"seq": 26, "time": "2026-12-24 01:26:00", "agent": "coordinator", "kind": "brief", "text": "@round2-working @round2-waiting Start round 2."}
            )
            (swarm_dir / "board.jsonl").write_text("\n".join(json.dumps(m) for m in board) + "\n", encoding="utf-8")

            detail = swarm_scanner.get_swarm_detail("multi-round-01", brain_root=brain_root)
            by_name = {m["name"]: m for m in detail["states"]["members"]}
            self.assertEqual(by_name["round2-working"]["state_bucket"], "moving")
            self.assertEqual(by_name["round2-waiting"]["state_bucket"], "waiting")

            # Round 3: subsequent coordinator [done] at #30 after the new brief transitions waiting workers to done.
            board.append({"seq": 30, "time": "2026-12-24 01:30:00", "agent": "coordinator", "kind": "normal", "text": "[done] Round 2 complete."})
            (swarm_dir / "board.jsonl").write_text("\n".join(json.dumps(m) for m in board) + "\n", encoding="utf-8")
            detail2 = swarm_scanner.get_swarm_detail("multi-round-01", brain_root=brain_root)
            by_name2 = {m["name"]: m for m in detail2["states"]["members"]}
            self.assertEqual(by_name2["round2-waiting"]["state_bucket"], "done")


class TestMcpServerStdio(unittest.TestCase):
    def test_full_stdio_jsonrpc_contract(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            brain_root = Path(td)
            secrets = _create_fixture_swarm(brain_root, "rpc-fixture-01")

            reqs: List[Dict[str, Any]] = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {},
                        "clientInfo": {"name": "qa-harness", "version": "1.0.0"},
                    },
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "ping"},
                {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "resources/read",
                    "params": {"uri": "ui://superswarm/observatory.html"},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "resources/read",
                    "params": {"uri": "ui://superswarm/live-card.html"},
                },
                {"jsonrpc": "2.0", "id": 6, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {"name": "open_superswarm_observatory", "arguments": {"swarm_id": "rpc-fixture-01"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 8,
                    "method": "tools/call",
                    "params": {"name": "superswarm_live_card", "arguments": {"swarm_id": "rpc-fixture-01"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 9,
                    "method": "tools/call",
                    "params": {"name": "app_list_swarms", "arguments": {"limit": 10, "include_demo": False}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {"name": "app_get_swarm", "arguments": {"swarm_id": "rpc-fixture-01"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 11,
                    "method": "tools/call",
                    "params": {
                        "name": "app_compose_command",
                        "arguments": {
                            "preset": "fullstack-feature",
                            "mode": "uncapped",
                            "workers": 50,
                            "stack_goal": True,
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 12,
                    "method": "tools/call",
                    "params": {
                        "name": "app_first_aid_action",
                        "arguments": {
                            "swarm_id": "rpc-fixture-01",
                            "action": "hot_swap_model",
                            "member": "stuck-worker",
                            "model": "gemini-4-carbon-high",
                        },
                    },
                },
            ]

            resps = _run_mcp_stdio(reqs, brain_root)
            by_id = {r["id"]: r for r in resps if "id" in r}
            self.assertEqual(len(by_id), 12, f"Expected 12 responses (notification skipped), got {sorted(by_id.keys())}")

            # 1. initialize
            init = by_id[1]["result"]
            self.assertEqual(init["protocolVersion"], "2025-06-18")
            self.assertEqual(init["serverInfo"]["name"], "superswarm")

            # 2. ping
            self.assertIn("result", by_id[2])

            # 3. resources/list
            uris = {r["uri"] for r in by_id[3]["result"]["resources"]}
            self.assertEqual(uris, {"ui://superswarm/observatory.html", "ui://superswarm/live-card.html"})

            # 4 & 5. resources/read (MIME, __McpExtApps injection, <10 MiB)
            for rid, expected_uri in (
                (4, "ui://superswarm/observatory.html"),
                (5, "ui://superswarm/live-card.html"),
            ):
                contents = by_id[rid]["result"]["contents"]
                self.assertEqual(len(contents), 1)
                item = contents[0]
                self.assertEqual(item["uri"], expected_uri)
                self.assertEqual(item["mimeType"], "text/html;profile=mcp-app")
                html = item["text"]
                self.assertIn("__McpExtApps", html)
                self.assertNotIn("<!-- __EXT_APPS_BUNDLE__ -->", html)
                self.assertLess(len(html.encode("utf-8")), TEN_MIB)

            # 6. tools/list
            tools = {t["name"]: t for t in by_id[6]["result"]["tools"]}
            expected_tools = {
                "open_superswarm_observatory",
                "superswarm_live_card",
                "app_list_swarms",
                "app_get_swarm",
                "app_compose_command",
                "app_first_aid_action",
                "app_fleet_action",
            }
            self.assertEqual(set(tools.keys()), expected_tools)

            obs_eps = tools["open_superswarm_observatory"]["_meta"]["com.google.antigravity/ui"]["entrypoints"]
            ep_types = {ep["type"] for ep in obs_eps}
            self.assertTrue({"aux_pane", "global"}.issubset(ep_types))

            for app_only in ("app_list_swarms", "app_get_swarm", "app_compose_command", "app_first_aid_action", "app_fleet_action"):
                self.assertEqual(tools[app_only]["_meta"]["ui"]["visibility"], ["app"])

            # 7..12. tools/call for all 6 tools (<1 MiB & valid structuredContent)
            for rid in range(7, 13):
                res = by_id[rid]["result"]
                self.assertFalse(res.get("isError", False), f"Tool call id={rid} returned error: {res}")
                sc = res.get("structuredContent")
                self.assertIsInstance(sc, dict, f"Tool call id={rid} missing structuredContent dict")
                encoded = json.dumps(sc, ensure_ascii=False).encode("utf-8")
                self.assertLess(len(encoded), ONE_MIB, f"Tool call id={rid} structuredContent exceeded 1 MiB")

            # Verify SUPERSWARM_BRAIN_ROOT override & secret redaction in app_list_swarms / app_get_swarm
            swarms_sc = by_id[9]["result"]["structuredContent"]
            swarms_txt = json.dumps(swarms_sc, ensure_ascii=False)
            self.assertIn("rpc-fixture-01", swarms_txt)

            detail_sc = by_id[10]["result"]["structuredContent"]
            detail_txt = json.dumps(detail_sc, ensure_ascii=False)
            self.assertIn("rpc-fixture-01", detail_txt)
            for label, secret_val in secrets.items():
                self.assertNotIn(secret_val, detail_txt, f"Unredacted {label} leaked via MCP app_get_swarm")

            # Verify uncapped compose payload
            compose_sc = by_id[11]["result"]["structuredContent"]
            compose_txt = json.dumps(compose_sc, ensure_ascii=False)
            self.assertIn("50", compose_txt)

            # Verify first-aid action payload
            aid_sc = by_id[12]["result"]["structuredContent"]
            self.assertIn("hot_swap_model", json.dumps(aid_sc, ensure_ascii=False))

    def test_cross_conversation_isolation_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            brain_root = Path(td)
            _create_fixture_swarm(brain_root, "unrelated-50c1abe8")

            reqs: List[Dict[str, Any]] = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {},
                        "clientInfo": {"name": "qa-isolation", "version": "1.0.0"},
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "superswarm_live_card", "arguments": {}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "superswarm_live_card", "arguments": {"swarm_id": "<conversation_id>"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "superswarm_live_card", "arguments": {"swarm_id": "new-uncreated-id"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 5,
                    "method": "tools/call",
                    "params": {"name": "open_superswarm_observatory", "arguments": {"swarm_id": "new-uncreated-id"}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 6,
                    "method": "tools/call",
                    "params": {"name": "app_get_swarm", "arguments": {"swarm_id": "new-uncreated-id"}},
                },
            ]

            resps = _run_mcp_stdio(reqs, brain_root)
            by_id = {r["id"]: r for r in resps if "id" in r}

            # superswarm_live_card({}) -> missing_swarm_id, swarm=None, zero leak
            empty_sc = by_id[2]["result"]["structuredContent"]
            self.assertEqual(empty_sc["error_code"], "missing_swarm_id")
            self.assertIsNone(empty_sc["swarm"])
            self.assertNotIn("unrelated-50c1abe8", json.dumps(empty_sc))

            # Placeholder swarm_id -> missing_swarm_id, swarm=None
            ph_sc = by_id[3]["result"]["structuredContent"]
            self.assertEqual(ph_sc["error_code"], "missing_swarm_id")
            self.assertIsNone(ph_sc["swarm"])

            # Uncreated explicit swarm_id on live card -> pinned initializing skeleton, zero leak
            init_card = by_id[4]["result"]["structuredContent"]
            self.assertEqual(init_card["requested_swarm_id"], "new-uncreated-id")
            self.assertEqual(init_card["swarm"]["meta"]["id"], "new-uncreated-id")
            self.assertTrue(init_card["swarm"]["meta"]["initializing"])
            self.assertNotIn("unrelated-50c1abe8", json.dumps(init_card))

            # Uncreated explicit swarm_id on observatory -> pinned initializing skeleton + requested_swarm_id
            init_obs = by_id[5]["result"]["structuredContent"]
            self.assertEqual(init_obs["requested_swarm_id"], "new-uncreated-id")
            self.assertEqual(init_obs["swarm"]["meta"]["id"], "new-uncreated-id")
            self.assertTrue(init_obs["swarm"]["meta"]["initializing"])

            # app_get_swarm with uncreated explicit swarm_id -> pinned initializing skeleton
            init_get = by_id[6]["result"]["structuredContent"]
            self.assertEqual(init_get["requested_swarm_id"], "new-uncreated-id")
            self.assertEqual(init_get["swarm"]["meta"]["id"], "new-uncreated-id")
            self.assertTrue(init_get["swarm"]["meta"]["initializing"])
            self.assertNotIn("unrelated-50c1abe8", json.dumps(init_get))


def _find_green_hex_colors(text: str) -> List[str]:
    hits: List[str] = []
    for raw in re.findall(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", text):
        hx = raw[1:]
        if len(hx) == 3:
            hx = "".join(ch * 2 for ch in hx)
        r = int(hx[0:2], 16) / 255.0
        g = int(hx[2:4], 16) / 255.0
        b = int(hx[4:6], 16) / 255.0
        h, _l, s = colorsys.rgb_to_hls(r, g, b)
        deg = h * 360.0
        if s >= 0.15 and 65.0 <= deg <= 165.0:
            hits.append(f"{raw}(h={deg:.1f},s={s:.2f})")
    return hits


class TestMotionAndIsolationAssets(unittest.TestCase):
    def test_logo_and_ui_motion_bees_palette_and_pinning(self) -> None:
        logo_svg = (PLUGIN_DIR / "assets" / "logo.svg").read_text(encoding="utf-8")
        live_html = (PLUGIN_DIR / "ui" / "live-card.html").read_text(encoding="utf-8")
        obs_html = (PLUGIN_DIR / "ui" / "observatory.html").read_text(encoding="utf-8")

        # Multi-bee SVG elements
        self.assertGreaterEqual(logo_svg.count('href="#ss-bee"'), 3)
        self.assertEqual(_find_green_hex_colors(logo_svg), [])

        for name, html in (("live-card.html", live_html), ("observatory.html", obs_html)):
            # Multi-bee inline SVG emblem & favicon
            self.assertGreaterEqual(html.count("translate("), 3, f"{name} missing 3-bee transforms")
            self.assertIn("data:image/svg+xml,", html, f"{name} missing inline SVG favicon")

            # Strict zero green hex hues
            self.assertEqual(_find_green_hex_colors(html), [], f"{name} contains forbidden green hex hue")

            # Motion animations & reduced-motion
            for token in (
                "@keyframes ss-spin",
                "@keyframes ss-shimmer",
                "@keyframes ss-eq",
                "prefers-reduced-motion: reduce",
                "2000",
            ):
                self.assertIn(token, html, f"{name} missing {token}")

            # Conversation pinning isolation checks
            for pin_token in ("ontoolinput", "pinnedSwarmId", "sanitizeSwarmId"):
                self.assertIn(pin_token, html, f"{name} missing {pin_token}")

    def test_live_card_bar_order_state_meta_and_chip_backfill(self) -> None:
        live_html = (PLUGIN_DIR / "ui" / "live-card.html").read_text(encoding="utf-8")

        # 5-state progress bar includes done proportionally with .seg-done CSS
        self.assertIn(".seg-done { background: var(--c-done); }", live_html)
        self.assertIn("const barOrder = ['moving', 'done', 'waiting', 'stuck', 'not_started'];", live_html)
        self.assertIn("const legendKeys = ['moving', 'done', 'waiting', 'stuck', 'not_started'];", live_html)

        # STATE_META priority order: moving:0, stuck:1, waiting:2, not_started:3, done:4
        meta_match = re.search(r"const STATE_META\s*=\s*\{(.*?)\};", live_html, re.S)
        self.assertIsNotNone(meta_match, "live-card.html missing STATE_META definition")
        meta_body = meta_match.group(1)
        expected_orders = {
            "moving": 0,
            "stuck": 1,
            "waiting": 2,
            "not_started": 3,
            "done": 4,
        }
        for key, order in expected_orders.items():
            pattern = rf"\b{key}\s*:\s*\{{[^}}]*\border\s*:\s*{order}\b"
            self.assertRegex(meta_body, pattern, f"STATE_META.{key} expected order {order}")

        # Worker chips backfill up to 6 slots without discarding done workers
        self.assertIn("const shown = sorted.slice(0, 6);", live_html)
        self.assertNotIn("activeFirst", live_html)


class TestCliMcpAppInstallAndDoctor(unittest.TestCase):
    def test_install_both_with_mcp_app_and_doctor_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r_install = subprocess.run(
                [sys.executable, str(CLI), "install", "--target", "both", "--with-mcp-app", "--home", td, "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_install.returncode, 0, r_install.stdout + r_install.stderr)

            plugin_root = Path(td) / ".gemini" / "config" / "plugins" / "superswarm"
            for rel in (
                "plugin.json",
                "mcp_config.json",
                "server/mcp_server.py",
                "server/swarm_scanner.py",
                "ui/observatory.html",
                "ui/live-card.html",
                "assets/ext-apps-iife.js",
                "assets/logo.svg",
            ):
                self.assertTrue((plugin_root / rel).exists(), f"Missing installed plugin file: {rel}")

            r_doctor = subprocess.run(
                [sys.executable, str(CLI), "doctor", "--home", td],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_doctor.returncode, 0, r_doctor.stdout + r_doctor.stderr)
            self.assertIn("[PASS] plugin:superswarm", r_doctor.stdout)


if __name__ == "__main__":
    unittest.main()
