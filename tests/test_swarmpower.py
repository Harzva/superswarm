import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "swarmpower.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestSwarmPowerCLI(unittest.TestCase):
    def test_plan_check_valid_fixtures(self) -> None:
        for fixture in ("sample-swarm-turbo-11", "sample-swarm-channels-14"):
            p = ROOT / "examples" / fixture / "plan.json"
            res = run_cli("plan-check", str(p))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("[PASS]", res.stdout)

    def test_plan_check_rejects_invalid(self) -> None:
        bad = {
            "goal": {"title": "Too short", "line": "word " * 15},
            "tasks": {"a": "desc", "b": "desc"},
            "threads": [{"id": "t1", "title": "T1", "goal": "G1", "tasks": ["a", "ghost"]}],
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.json"
            p.write_text(json.dumps(bad), encoding="utf-8")
            res = run_cli("plan-check", str(p), "--json")
            self.assertEqual(res.returncode, 1)
            data = json.loads(res.stdout)
            self.assertFalse(data["ok"])
            self.assertGreaterEqual(len(data["errors"]), 4)

    def test_install_dry_run_and_idempotent_backup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # dry-run writes nothing
            res_dry = run_cli("install", "--home", td, "--target", "both", "--dry-run", "--json")
            self.assertEqual(res_dry.returncode, 0, res_dry.stderr)
            ag_path = Path(td) / ".gemini" / "config" / "skills" / "swarmpro" / "SKILL.md"
            self.assertFalse(ag_path.exists())

            # real install
            res1 = run_cli("install", "--home", td, "--target", "antigravity", "--json")
            self.assertEqual(res1.returncode, 0, res1.stderr)
            self.assertTrue(ag_path.exists())
            self.assertEqual(json.loads(res1.stdout)["results"][0]["status"], "installed")

            # idempotent repeat
            res2 = run_cli("install", "--home", td, "--target", "antigravity", "--json")
            self.assertEqual(json.loads(res2.stdout)["results"][0]["status"], "up-to-date")

            # update with backup
            ag_path.write_text("old content", encoding="utf-8")
            res3 = run_cli("install", "--home", td, "--target", "antigravity", "--json")
            r3 = json.loads(res3.stdout)["results"][0]
            self.assertEqual(r3["status"], "updated")
            self.assertTrue(Path(r3["backup"]).exists())

    def test_doctor_runs_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = run_cli("doctor", "--home", td, "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)
            self.assertTrue(data["ok"])

    def test_compose_modes_and_plan_validity(self) -> None:
        res = run_cli(
            "compose",
            "--preset", "fullstack-feature",
            "--mode", "turbo",
            "--workers", "12",
            "--stack-goal",
            "--format", "json",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["worker_count"], 12)
        self.assertTrue(data["command"].startswith("/goal /swarmpro turbo"))
        with tempfile.TemporaryDirectory() as td:
            pp = Path(td) / "plan.json"
            pp.write_text(json.dumps(data["plan"]), encoding="utf-8")
            chk = run_cli("plan-check", str(pp))
            self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)

    def test_inspect_fixtures_and_sanitization(self) -> None:
        res = run_cli("inspect", "--dir", str(ROOT / "examples" / "sample-swarm-channels-14"), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["workers_excluding_coordinator"], 14)
        self.assertGreaterEqual(data["quota_count"], 1)
        self.assertGreaterEqual(data["at_channel_count"], 1)
        self.assertTrue(data["plan_valid"])

        with tempfile.TemporaryDirectory() as td:
            sdir = Path(td) / "s"
            sdir.mkdir()
            (sdir / "swarm.json").write_text(json.dumps({"swarm_id": "secret-id"}), encoding="utf-8")
            (sdir / "members.json").write_text(json.dumps({"title": "Demo", "members": {"a": {"role": "A"}}}), encoding="utf-8")
            dummy_tok = "sk-" + "1234567890abcdef"
            (sdir / "board.jsonl").write_text(
                json.dumps({"seq": 1, "agent": "a", "text": f"Read /Users/alice/secret.txt and {dummy_tok}", "kind": "normal"}) + "\n",
                encoding="utf-8",
            )
            out = Path(td) / "out.json"
            res_exp = run_cli("inspect", "--dir", str(sdir), "--export-sanitized", str(out))
            self.assertEqual(res_exp.returncode, 0, res_exp.stderr)
            exported = out.read_text(encoding="utf-8")
            self.assertNotIn("/Users/alice", exported)
            self.assertNotIn(dummy_tok, exported)
            self.assertIn("<REDACTED_PATH>", exported)
            self.assertIn("<REDACTED_SECRET>", exported)

    def test_inspect_brain_summary_anonymized(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            s1 = Path(td) / "conv-abc-secret" / ".system_generated" / "swarm"
            s1.mkdir(parents=True)
            (s1 / "swarm.json").write_text(json.dumps({"swarm_id": "uuid-1"}), encoding="utf-8")
            (s1 / "members.json").write_text(json.dumps({"title": "PRIVATE_TITLE", "members": {"coordinator": {}, "w1": {}, "w2": {}}}), encoding="utf-8")
            (s1 / "board.jsonl").write_text(
                json.dumps({"seq": 1, "agent": "coordinator", "kind": "brief", "text": "@w1 go"}) + "\n"
                + json.dumps({"seq": 2, "agent": "w1", "kind": "normal", "text": "[done] ref #1"}) + "\n",
                encoding="utf-8",
            )
            res = run_cli("inspect", "--brain-root", td, "--summary")
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertNotIn("PRIVATE_TITLE", res.stdout)
            self.assertNotIn("conv-abc-secret", res.stdout)
            data = json.loads(res.stdout)
            self.assertEqual(data["sessions_analyzed"], 1)
            self.assertEqual(data["total_board_messages"], 2)


if __name__ == "__main__":
    unittest.main()
