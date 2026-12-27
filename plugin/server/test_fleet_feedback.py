"""Regression checks for the Codex CLI, scanner, and loopback panel, using private fixtures."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

SERVER = Path(__file__).resolve().parent
REPO = SERVER.parents[1]
sys.path.insert(0, str(SERVER))
import fleet_feedback as feedback
import fleet_http_bridge as bridge


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")


class FleetFeedbackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.brain = self.home / "brain"
        self.registry = self.home / "fleets.json"
        self.manifest = self.home / "manifest.json"
        self.slice = {"slice": "paint", "conversation_id": "test-session", "title": "Paint",
                      "handoff_path": str(self.home / "paint" / "HANDOFF.json"), "round": 1}
        self.fleet = {"schema": "superswarm.fleet_manifest.v2", "fleet_id": "paint-1",
                      "initiator": "codex", "fleet_tag": "paint", "title": "Paint",
                      "workspace_root": str(self.home), "parent_conversation_id": "test-parent",
                      "sessions": [self.slice]}
        self.dir = self.brain / "test-session" / ".system_generated" / "swarm"
        self.members = {"coordinator": {"role": "coordinator"},
                        "writer": {"role": "worker", "phase": "RUNNING", "wake_mode": "working",
                                   "conversation_id": "w1"},
                        "qa": {"role": "worker", "wake_mode": "mentions", "conversation_id": "w2"}}
        self.message = {"seq": 5, "agent": "coordinator", "text": "[done] stale worker writer retired"}
        write(self.dir / "members.json", {"members": self.members})
        write(self.dir / "board.jsonl", {"seq": 1, "agent": "coordinator", "kind": "brief", "text": "go"})
        write(self.dir / "plan.json", {"goal": {"title": "Paint"}, "tasks": {"writer": "draw"}})
        write(self.manifest, self.fleet)
        write(self.registry, {"fleets": [{"fleet_id": "paint-1", "manifest_path": str(self.manifest)}]})
        settings = mock.patch.dict(os.environ, {"HOME": str(self.home), "ANTIGRAVITY_BRAIN_ROOT": str(self.brain),
            "SUPERSWARM_FLEETS_REGISTRY": str(self.registry), "SUPERSWARM_BRIDGE_QUIET": "1",
            "SUPERSWARM_CONSOLE_DIR": str(REPO / "console")})
        settings.start()
        self.addCleanup(settings.stop)

    def test_origin_is_explicit_or_launch_environment_only(self):
        with mock.patch.dict(os.environ, {"CODEX_THREAD_ID": "test"}, clear=True):
            self.assertEqual(feedback.launch_host(), "codex")
            self.assertEqual(feedback.launch_host("antigravity"), "antigravity")
            self.fleet.pop("initiator")
            self.assertEqual(feedback.heartbeat(self.fleet, self.fleet)["initiator"], "unknown")
            self.assertRaises(ValueError, feedback.launch_host, "other")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(feedback.launch_host(), "cli")

    def test_exact_session_fallback_never_leaves_private_brain(self):
        desktop = self.home / ".gemini/antigravity/brain"
        cli = self.home / ".gemini/antigravity-cli/brain"
        suffix = "test-session/.system_generated/swarm/members.json"
        with mock.patch.dict(os.environ, {"SUPERSWARM_AGY_CLI_DIR": str(cli.parent)}):
            write(cli / suffix, self.members)
            self.assertEqual(feedback.session_root(desktop, "test-session"), cli)
            self.assertEqual(feedback.session_root(self.brain, "test-session"), self.brain)
            self.assertEqual(feedback.session_root(desktop, "another"), desktop)
            write(desktop / suffix, self.members)
            self.assertEqual(feedback.session_root(desktop, "test-session"), desktop)

    def test_retirement_needs_identity_and_coordinator_proof(self):
        target = self.dir / "board.jsonl"
        write(target, self.message)
        check = lambda: feedback.cleanup_receipt(self.slice, "writer", 5, self.brain)
        self.assertRaises(ValueError, check)
        self.members["writer"]["killed"] = True
        write(self.dir / "members.json", {"members": self.members})
        for change in ({"seq": 6}, {"agent": "qa"}, {"text": "[done] writer-other retired"},
                       {"text": "writer retired"}, {"text": "[done] writer finished"}):
            write(target, {**self.message, **change})
            self.assertRaises(ValueError, check)
        write(target, self.message)
        self.slice["cleanup_receipts"] = [check()]
        row = {**self.slice, "worker_details": [{"state": "waiting", "posted_done": True},
                {"state": "stuck"}, {"state": "waiting"}, {"wake_mode": "working"}],
                "retired_worker_details": [{"state": "retired", "conversation_id": x} for x in ("w1", "w3")]}
        b = feedback.heartbeat({**self.fleet, "sessions": [row]}, self.fleet)
        self.assertEqual(b["total_created_workers"], 6)
        for key in feedback.COUNTERS:
            self.assertEqual(b[key + "_workers"], 1, key)
        row["conversation_id"] = "new-round"
        b = feedback.heartbeat({**self.fleet, "sessions": [row]}, self.fleet)
        self.assertEqual((b["auto_cleaned_workers"], b["retired_workers"]), (0, 2))

    def test_stale_after_delivery_is_not_auto_cleanup(self):
        self.slice.update({"worker_details": [{"wake_mode": "working"}, {"wake_mode": "mentions"}],
                           "handoff_ok": True, "delivery_md_exists": True, "board_done": True,
                           "state": "review"})
        b = feedback.heartbeat(self.fleet, self.fleet)
        self.assertEqual((b["stuck_workers"], b["delivered_workers"], b["auto_cleaned_workers"]), (1, 1, 0))
        self.assertEqual((b["ready_groups"], b["delivered_groups"]), (1, 0))
        self.assertFalse(self.members["writer"].get("killed"))
        self.slice.update(state="done", accepted=False)
        self.assertEqual(feedback.heartbeat(self.fleet, self.fleet)["delivered_groups"], 0)
        self.slice.update(accepted=True)
        self.assertEqual(feedback.heartbeat(self.fleet, self.fleet)["delivered_groups"], 1)

    def test_compact_is_read_only_and_dry_run_does_not_relabel(self):
        old = self.manifest.read_bytes()
        command = [sys.executable, "-B", str(REPO / "scripts/swarm_fleet.py")]
        def invoke(*args):
            return subprocess.run(command + list(args) + ["--manifest", str(self.manifest)],
                                  check=True, text=True, capture_output=True).stdout
        output = invoke("widget", "--compact", "--offline")
        self.assertEqual(len(output.splitlines()), 4)
        for phrase in ("Codex → Antigravity", "累计 2", "活跃 1", "等待 1", "fleet_id=paint-1"):
            self.assertIn(phrase, output)
        self.assertFalse(list(self.home.rglob("*.html")))
        invoke("register", "--title", "Dry run", "--initiator", "cli", "--dry-run")
        self.assertEqual(self.manifest.read_bytes(), old)

    def test_browser_controls_allow_the_current_and_installed_console(self):
        server = bridge.create_bridge_server(port=0, brain_root=self.brain, fleets_registry=self.registry)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def post(origin):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
            try:
                conn.request("POST", "/api/action", "{}", {"Origin": origin, "Content-Type": "application/json"})
                response = conn.getresponse()
                response.read()
                return response.status
            finally:
                conn.close()

        with mock.patch.object(bridge.mcp_server, "execute_fleet_action",
                               return_value={"ok": False, "requires_confirm": True}) as action:
            self.assertEqual(post(f"http://127.0.0.1:{server.server_port}"), 200)
            self.assertEqual(post(f"http://127.0.0.1:{bridge.DEFAULT_PORT}"), 200)
            self.assertEqual(post("null"), 403)
            self.assertEqual(post("https://other.example"), 403)
            self.assertEqual(action.call_count, 2)

    def test_live_endpoint_revision_follows_receipts_and_keeps_local_seed(self):
        snapshot = self.home / "dashboard" / "fleet-snapshot.json"
        server = bridge.create_bridge_server(port=0, brain_root=self.brain, fleets_registry=self.registry,
                                             snapshot_out=snapshot)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def get(endpoint):
            con = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
            try:
                con.request("GET", endpoint)
                r = con.getresponse()
                return r.status, r.read()
            finally:
                con.close()
        self.assertEqual(get("/")[0], 200)
        self.assertEqual(get("/manifest.json")[0], 404)
        self.assertEqual(get("/api/heartbeat?fleet_id=missing")[0], 404)
        data = json.loads(get("/api/fleets")[1])
        self.assertEqual(data["active_fleet"]["initiator"], "codex")
        self.assertEqual(data["active_fleet"]["lineage_graph"]["meta"]["initiator"], "codex")
        self.assertEqual(data["active_fleet"]["heartbeat"]["working_workers"], 1)
        path = "/api/fleets?since=" + data["revision"]
        self.assertEqual(get(path), (204, b""))
        self.members["writer"].update(killed=True)
        write(self.dir / "members.json", {"members": self.members})
        write(self.dir / "board.jsonl", self.message)
        self.assertEqual(get(path)[0], 200)
        self.assertEqual(json.loads(get("/api/heartbeat")[1])["auto_cleaned_workers"], 0)
        self.slice["cleanup_receipts"] = [feedback.cleanup_receipt(self.slice, "writer", 5, self.brain)]
        write(self.manifest, self.fleet)
        b = json.loads(get("/api/heartbeat?fleet_id=paint-1")[1])
        self.assertEqual((b["working_workers"], b["auto_cleaned_workers"], b["total_created_workers"]), (0, 1, 2))
        self.assertIn(":%d/?" % server.server_port, b["panel_url"])
        self.assertEqual(json.loads(snapshot.read_text())["revision"], b["revision"])
        self.assertIn(b["revision"], snapshot.with_suffix(".js").read_text())


if __name__ == "__main__":
    unittest.main()
