"""End-to-end checks for a disposable local install. No model turns or RPCs."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")


class CodexFleetInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.entry = ROOT / "superswarm.py"
        self.cli = self.home / ".agents/skills/superswarm/scripts/swarm_fleet.py"
        self.plugin = self.home / ".gemini/config/plugins/superswarm"
        self.server = self.plugin / "server"
        self.manifest = self.home / "manifest.json"
        self.registry = self.home / ".gemini/antigravity/superswarm/fleets.json"
        self.env = {k: os.environ[k] for k in ("PATH", "LANG", "SYSTEMROOT", "TMPDIR") if k in os.environ}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home), SUPERSWARM_LIVE="0")

    def call(self, *args, stdin=None):
        return subprocess.run(
            [sys.executable, "-I", "-B", *map(str, args)],
            input=stdin, capture_output=True, text=True, check=True, timeout=30,
            cwd=self.home, env=self.env,
        ).stdout

    def test_installed_cli_and_inline_card_share_current_fleet(self):
        args = (self.entry, "install", "--target", "both", "--with-mcp-app",
                "--home", self.home, "--json")
        self.assertTrue(json.loads(self.call(*args))["ok"])
        self.assertTrue(json.loads(self.call(*args))["ok"])
        for root in (".agents/skills", ".gemini/config/skills"):
            skill = self.home / root / "superswarm"
            self.assertTrue((skill / "scripts/fleet_feedback.py").is_file())
            self.assertIn("superswarm_check_inline", (skill / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((self.plugin / "console/index.html").is_file())
        self.assertTrue((self.plugin / "ui/codex-inline.html").is_file())
        sessions = []
        for idx in range(2):
            name = "group-" + str(idx)
            sessions.append({"slice": name, "title": name, "worker_plan": "two roles",
                             "task_body": "Local CLI test only",
                             "handoff_path": str(self.home / name / "HANDOFF.json")})
        spec = self.home / "spec.json"
        write(spec, {"fleet_id": "cli-install-test", "sessions": sessions, "workspace_root": str(self.home)})
        dry = json.loads(self.call(self.entry, "fleet", "launch", "--dry-run", "--initiator", "codex",
                                   "--manifest", self.manifest, "--spec", spec))
        self.assertFalse(self.manifest.exists())
        self.assertFalse(self.registry.exists())
        manifest = dry["manifest"]
        self.assertEqual(manifest["initiator"], "codex")
        for group in manifest["sessions"]:
            cid = group["conversation_id"]
            directory = self.home / ".gemini/antigravity/brain" / cid / ".system_generated/swarm"
            write(directory / "members.json", {"members": {
                "coordinator": {"role": "coordinator"},
                "author": {"role": "worker", "wake_mode": "working", "conversation_id": cid + "-a"},
                "reader": {"role": "worker", "wake_mode": "mentions", "conversation_id": cid + "-r"},
            }})
            write(directory / "board.jsonl", {"seq": 1, "agent": "reader", "text": "[done] test"})
        write(self.manifest, manifest)
        self.call(self.cli, "register", "--manifest", self.manifest)
        self.assertEqual(json.loads(self.registry.read_text())["fleets"][0]["initiator"], "codex")
        status = json.loads(self.call(self.cli, "status", "--manifest", self.manifest, "--offline"))
        self.assertEqual((status["initiator"], status["executor"]), ("codex", "antigravity"))
        summary = self.call(self.cli, "widget", "--manifest", self.manifest, "--compact", "--offline")
        for phrase in ("累计 4", "活跃 2", "已交付 2"):
            self.assertIn(phrase, summary)
        snapshot = self.home / "fleet-snapshot.json"
        self.call(self.server / "fleet_http_bridge.py", "export-snapshot", "--out", snapshot)
        fleet = json.loads(snapshot.read_text())["active_fleet"]
        meta = fleet["lineage_graph"]["meta"]
        self.assertEqual((meta["initiator"], meta["executor"]), ("codex", "antigravity"))
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                   "params": {"name": "superswarm_live", "arguments": {
                       "fleet_id": manifest["fleet_id"], "live_only": True}}}
        endpoint = self.server / "codex_inline.py"
        view = json.loads(self.call(endpoint, stdin=json.dumps(request) + "\n"))["result"]["structuredContent"]
        self.assertEqual(view["connection"], "ok")
        self.assertEqual((view["total"], view["working"], view["delivered"]), (4, 2, 2))
        for key in ("working", "delivered", "stuck", "auto_cleaned", "waiting", "retired"):
            self.assertEqual(view[key], fleet["heartbeat"][key + "_workers"])
            self.assertEqual(view[key], status["heartbeat"][key + "_workers"])
        self.assertFalse(list(self.home.glob("*.inline.json")))

    def test_default_install_only_needs_local_cli(self):
        self.call(self.entry, "install", "--target", "agents", "--home", self.home, "--json")
        self.assertFalse(self.plugin.exists())
        self.assertIn("--compact", self.call(self.cli, "widget", "--help"))


if __name__ == "__main__":
    unittest.main()
