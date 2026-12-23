import json
import os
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
            }
            self.assertEqual(set(tools.keys()), expected_tools)

            obs_eps = tools["open_superswarm_observatory"]["_meta"]["com.google.antigravity/ui"]["entrypoints"]
            ep_types = {ep["type"] for ep in obs_eps}
            self.assertTrue({"aux_pane", "global"}.issubset(ep_types))

            for app_only in ("app_list_swarms", "app_get_swarm", "app_compose_command", "app_first_aid_action"):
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
