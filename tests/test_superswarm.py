import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "superswarm.py"
SHIM = ROOT / "swarmpower.py"


def run_cli(*args: str, script: Path = CLI) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestSuperSwarmCLI(unittest.TestCase):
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
            self.assertFalse(json.loads(res.stdout)["ok"])

    def test_install_both_and_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            r1 = run_cli("install", "--home", td, "--target", "antigravity", "--json")
            self.assertEqual(r1.returncode, 0, r1.stderr)
            p_ss = Path(td) / ".gemini" / "config" / "skills" / "superswarm" / "SKILL.md"
            p_sp = Path(td) / ".gemini" / "config" / "skills" / "swarmpro" / "SKILL.md"
            p_fl = Path(td) / ".gemini" / "config" / "skills" / "superswarm" / "scripts" / "swarm_fleet.py"
            p_sc = Path(td) / ".gemini" / "config" / "skills" / "superswarm" / "schemas" / "handoff.v2.schema.json"
            self.assertTrue(p_ss.exists())
            self.assertTrue(p_sp.exists())
            self.assertTrue(p_fl.exists())
            self.assertTrue(p_sc.exists())
            r2 = run_cli("install", "--home", td, "--target", "antigravity", "--json")
            self.assertEqual(json.loads(r2.stdout)["results"][0]["status"], "up-to-date")

    def test_compose_two_axis_sessions(self) -> None:
        r = run_cli(
            "compose", "--preset", "fullstack-feature", "--mode", "+++",
            "--sessions", "sss", "--format", "json"
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(r.stdout)
        self.assertTrue(d["fleet_mode"])
        self.assertEqual(d["session_symbol"], "sss")
        self.assertEqual(d["session_count"], 6)
        self.assertIn("/superswarm +++ sss", d["command"])
        self.assertIn("swarm_fleet.py", d["command"])

        r_exact = run_cli(
            "compose", "--preset", "fullstack-feature", "--mode", "+",
            "--sessions", "4s", "--workers", "6", "--format", "json"
        )
        self.assertEqual(r_exact.returncode, 0, r_exact.stderr)
        de = json.loads(r_exact.stdout)
        self.assertEqual(de["session_symbol"], "4s")
        self.assertEqual(de["session_count"], 4)
        self.assertEqual(de["worker_count"], 6)

        r_bad = run_cli("compose", "--sessions", "invalid_s")
        self.assertEqual(r_bad.returncode, 1)

    def test_compose_tiers_plus_pro_ultra_uncapped(self) -> None:
        for mode, expect_sym, min_w in (("+", "+", 6), ("++", "++", 8), ("+++", "+++", 16)):
            r = run_cli("compose", "--preset", "fullstack-feature", "--mode", mode, "--format", "json")
            self.assertEqual(r.returncode, 0, r.stderr)
            d = json.loads(r.stdout)
            self.assertEqual(d["symbol"], expect_sym)
            self.assertGreaterEqual(d["worker_count"], min_w)

        r50 = run_cli("compose", "--preset", "deep-code-audit", "--mode", "uncapped", "--workers", "50", "--stack-goal", "--format", "json")
        self.assertEqual(r50.returncode, 0, r50.stderr)
        d50 = json.loads(r50.stdout)
        self.assertEqual(d50["worker_count"], 50)
        self.assertTrue(d50["warning"])
        self.assertTrue(d50["command"].startswith("/goal /superswarm 50"))

    def test_backward_compat_shim(self) -> None:
        r = run_cli("doctor", "--json", script=SHIM)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout)["ok"])

    def test_inspect_and_sanitization(self) -> None:
        r = run_cli("inspect", "--dir", str(ROOT / "examples" / "sample-swarm-channels-14"), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["workers_excluding_coordinator"], 14)

        with tempfile.TemporaryDirectory() as td:
            sd = Path(td) / "s"
            sd.mkdir()
            (sd / "swarm.json").write_text(json.dumps({"swarm_id": "x"}), encoding="utf-8")
            (sd / "members.json").write_text(json.dumps({"title": "Demo", "members": {"a": {"role": "A"}}}), encoding="utf-8")
            tok = "sk-" + "1234567890abcdef"
            (sd / "board.jsonl").write_text(json.dumps({"seq": 1, "agent": "a", "text": f"/Users/bob/f {tok}", "kind": "normal"}) + "\n", encoding="utf-8")
            out = Path(td) / "out.json"
            self.assertEqual(run_cli("inspect", "--dir", str(sd), "--export-sanitized", str(out)).returncode, 0)
            txt = out.read_text(encoding="utf-8")
            self.assertNotIn("/Users/bob", txt)
            self.assertNotIn(tok, txt)


if __name__ == "__main__":
    unittest.main()
