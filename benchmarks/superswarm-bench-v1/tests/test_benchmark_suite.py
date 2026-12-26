"""Unit & integrity test suite for SuperSwarm-Bench v1.

Verifies:
  1. Deterministic transcript/board parsing, tool/token Goodput attribution,
     zero-token sleep detection, and privacy leak gate in `goodput_analyzer.py`.
  2. Bit-for-bit replay determinism between `logs/dim4_corpus_metrics.jsonl`
     and `results/dim4_goodput_corpus.json`.
  3. Schema integrity and cross-file numerical consistency across:
       - `results/dim1_dim2_ab_results.json`
       - `results/dim3_rework_resilience.json`
       - `results/dim4_goodput_corpus.json`
  4. Recursive zero-leak privacy audit across every file in
     `benchmarks/superswarm-bench-v1/`.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List

BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(BENCH_ROOT))

import goodput_analyzer as ga  # noqa: E402

RESULTS_DIR = BENCH_ROOT / "results"
LOGS_DIR = BENCH_ROOT / "logs"
DIM12_PATH = RESULTS_DIR / "dim1_dim2_ab_results.json"
DIM3_PATH = RESULTS_DIR / "dim3_rework_resilience.json"
DIM4_PATH = RESULTS_DIR / "dim4_goodput_corpus.json"
CORPUS_JSONL_PATH = LOGS_DIR / "dim4_corpus_metrics.jsonl"

ANON_ID_RE = re.compile(r"^corp-(solo|native|fleet)-\d{2,}$")
TEXT_SUFFIXES = {
    ".py",
    ".json",
    ".jsonl",
    ".md",
    ".txt",
    ".csv",
    ".yaml",
    ".yml",
    ".toml",
    ".sh",
    ".html",
    ".css",
    ".js",
}
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache", "node_modules"}

# Build leak patterns without embedding literal sensitive prefixes in source.
# Exclude regex metacharacters (`[`, `^`, `\`) immediately after the slash so
# sanitizer regex definitions inside harness scripts do not false-positive while
# every real OS path (including CJK volume names) is strictly caught.
STRICT_LEAK_REGEXES = (
    ("abs_user_path", re.compile(r"/" + r"(?:Users|home)/[^\[\^\\\s\"'`,;)\]>]+")),
    ("abs_volume_path", re.compile(r"/" + r"[Vv]olumes/[^\[\^\\\s\"'`,;)\]>]+")),
    (
        "raw_uuid",
        re.compile(
            r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
        ),
    ),
    ("openai_key", re.compile(r"\b" + r"sk-[A-Za-z0-9_-]{12,}")),
    ("github_pat", re.compile(r"\b" + r"gh[po]_[A-Za-z0-9]{16,}")),
    ("google_key", re.compile(r"\b" + r"AIza[0-9A-Za-z_-]{20,}")),
    ("bearer_token", re.compile(r"(?i)\b" + r"Bearer\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("private_handle", re.compile(r"(?i)\b(?:" + r"haoze" + r"hua|" + r"harz" + r"va)\b")),
)

# Synthetic redactor test fixtures (mod_06_secret_redactor) only allowed under fixture-repo/tests/
SYNTHETIC_REDACTOR_RULES = {"openai_key", "github_pat", "google_key", "bearer_token"}


def _run_analyzer(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(BENCH_ROOT / "goodput_analyzer.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _write_synthetic_fixture(root: Path) -> Path:
    """Create a deterministic sanitized Antigravity-format swarm fixture."""
    root.mkdir(parents=True, exist_ok=True)
    workers_dir = root / "workers"
    workers_dir.mkdir(exist_ok=True)

    # Coordinator transcript: 1 swarm launch turn, 2 consecutive polling turns (1 active poll),
    # 1 coord read_file turn (board.jsonl), 1 swarm_wait park, 1 final text reply.
    coord_lines = [
        {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:00:00Z",
            "input_tokens": 10000,
            "cache_read_tokens": 0,
            "output_tokens": 500,
            "tool_calls": [
                {"name": "swarm", "args": {"action": "add", "name": "dev-a", "brief": "Implement mod_01"}}
            ],
        },
        {
            "step_index": 2,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:01:00Z",
            "input_tokens": 2000,
            "cache_read_tokens": 18000,
            "output_tokens": 100,
            "tool_calls": [{"name": "read_board", "args": {"since": 1}}],
        },
        {
            "step_index": 3,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:02:00Z",
            "input_tokens": 1500,
            "cache_read_tokens": 19500,
            "output_tokens": 100,
            "tool_calls": [{"name": "swarm", "args": {"action": "status"}}],
        },
        {
            "step_index": 4,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:03:00Z",
            "input_tokens": 1000,
            "cache_read_tokens": 21000,
            "output_tokens": 200,
            "tool_calls": [
                {"name": "read_file", "args": {"Path": "fixture/.system_generated/swarm/board.jsonl"}},
                {"name": "swarm_wait", "args": {"since": 3}},
            ],
        },
        {
            "step_index": 5,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:05:00Z",
            "input_tokens": 1000,
            "cache_read_tokens": 22000,
            "output_tokens": 300,
            "content": "All modules verified and complete.",
        },
    ]
    (root / "transcript.jsonl").write_text(
        "\n".join(json.dumps(x) for x in coord_lines) + "\n", encoding="utf-8"
    )

    # Worker transcript: pure productive edits + mixed turn + shell sleep + post_message/swarm_wait
    worker_lines = [
        {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:00:30Z",
            "input_tokens": 8000,
            "cache_read_tokens": 0,
            "output_tokens": 1000,
            "tool_calls": [
                {"name": "read_file", "args": {"Path": "src/modules/mod_01.py"}},
                {"name": "write_file", "args": {"Path": "src/modules/mod_01.py", "Content": "x = 1\n" * 80}},
            ],
        },
        {
            "step_index": 2,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:02:30Z",
            "input_tokens": 2000,
            "cache_read_tokens": 18000,
            "output_tokens": 800,
            "tool_calls": [
                {"name": "run_command", "args": {"CommandLine": "python3 -m unittest tests/test_mod_01.py"}},
                {"name": "update_focus", "args": {"focus": "Running tests"}},
            ],
        },
        {
            "step_index": 3,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:03:30Z",
            "input_tokens": 1500,
            "cache_read_tokens": 20500,
            "output_tokens": 400,
            "tool_calls": [
                {"name": "run_command", "args": {"CommandLine": "sleep 5 && echo ready"}},
            ],
        },
        {
            "step_index": 4,
            "type": "PLANNER_RESPONSE",
            "created_at": "2026-12-27T01:04:30Z",
            "input_tokens": 1000,
            "cache_read_tokens": 21000,
            "output_tokens": 200,
            "tool_calls": [
                {"name": "post_message", "args": {"text": "@coordinator [done] Finished #1"}},
                {"name": "swarm_wait", "args": {"since": 2}},
            ],
        },
    ]
    (workers_dir / "worker_dev_a.jsonl").write_text(
        "\n".join(json.dumps(x) for x in worker_lines) + "\n", encoding="utf-8"
    )

    members = {
        "title": "Sanitized Synthetic Swarm",
        "members": {
            "coordinator": {"role": "coordinator"},
            "dev-a": {"role": "worker"},
        },
    }
    (root / "members.json").write_text(json.dumps(members, indent=2), encoding="utf-8")

    board_lines = [
        {
            "seq": 1,
            "agent": "coordinator",
            "kind": "brief",
            "time": "2026-12-27 09:00:00",
            "text": "@dev-a Implement mod_01",
        },
        {
            "seq": 2,
            "agent": "dev-a",
            "kind": "normal",
            "time": "2026-12-27 09:03:00",
            "text": "@coordinator [checkpoint] Progress on #1",
        },
        {
            "seq": 3,
            "agent": "dev-a",
            "kind": "normal",
            "time": "2026-12-27 09:04:30",
            "text": "@coordinator [done] Completed #1 and verified #2",
        },
        {
            "seq": 4,
            "agent": "coordinator",
            "kind": "normal",
            "time": "2026-12-27 09:05:00",
            "text": "@all Wrap up confirmed.",
        },
    ]
    (root / "board.jsonl").write_text(
        "\n".join(json.dumps(x) for x in board_lines) + "\n", encoding="utf-8"
    )
    return root


class TestGoodputAnalyzer(unittest.TestCase):
    def test_deterministic_fixture_parsing_and_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fx = _write_synthetic_fixture(Path(td) / "fx")
            rec = ga.analyze_fixture_dir(fx, cohort="native_single_session_swarm", anon_id="corp-native-99")

            # Verify exact tool counts:
            # Coord: swarm(C), read_board(C), swarm status(C), read_file board.jsonl(C/coord_read), swarm_wait(C) = 5 C
            # Worker: read_file code(P), write_file(P), run_command(P), update_focus(M), run_command sleep(P), post_message(C), swarm_wait(C) = 4 P, 2 C, 1 M
            tc = rec["tool_calls"]
            self.assertEqual(tc["productive"], 4)
            self.assertEqual(tc["coordination"], 7)
            self.assertEqual(tc["meta"], 1)
            self.assertEqual(tc["coord_read"], 1)
            self.assertEqual(tc["code_read"], 1)
            self.assertEqual(tc["write_edit"], 1)
            self.assertEqual(tc["command"], 2)
            self.assertEqual(tc["total"], 12)
            self.assertAlmostEqual(tc["productive_share_pct"], 33.33, places=2)

            # Verify exact token accounting & cache hit:
            # input_tokens = 10000+2000+1500+1000+1000 + 8000+2000+1500+1000 = 28000
            # cache_read   = 0+18000+19500+21000+22000 + 0+18000+20500+21000 = 140000
            # output_total = 500+100+100+200+300 + 1000+800+400+200 = 3600
            tok = rec["tokens"]
            self.assertEqual(tok["uncached_input"], 28000)
            self.assertEqual(tok["cache_read"], 140000)
            self.assertEqual(tok["total_prompt"], 168000)
            self.assertEqual(tok["output_total"], 3600)
            self.assertAlmostEqual(tok["pooled_cache_hit_pct"], round(100.0 * 140000 / 168000, 2), places=2)
            self.assertEqual(
                tok["effective_work_output"] + tok["board_chatter_output"] + tok["meta_output"],
                tok["output_total"],
            )
            # Effective output should include coord text-only reply (300) + worker write(1000) + worker sleep cmd(400) + most of worker mixed(800)
            self.assertGreater(tok["goodput_pct"], 60.0)
            self.assertLess(tok["goodput_pct"], 75.0)

            # Sleep discipline: 2 swarm_wait parks, 1 consecutive poll turn (step 3 after step 2), 1 shell sleep -> 2 / (2+2) = 50%
            sd = rec["sleep_discipline"]
            self.assertEqual(sd["swarm_wait_parks"], 2)
            self.assertEqual(sd["active_poll_turns"], 1)
            self.assertEqual(sd["shell_sleep_calls"], 1)
            self.assertAlmostEqual(sd["zero_token_sleep_coverage_pct"], 50.0, places=2)

            # Board discipline: 4 total (1 brief, 3 normal); 2/3 normal cite #seq; 1/4 @all; 3/4 targeted; 1 done, 1 checkpoint
            bd = rec["board_discipline"]
            self.assertEqual(bd["total_messages"], 4)
            self.assertEqual(bd["brief_messages"], 1)
            self.assertEqual(bd["normal_messages"], 3)
            self.assertEqual(bd["seq_citations_normal"], 2)
            self.assertAlmostEqual(bd["seq_citation_rate_normal_pct"], 66.67, places=2)
            self.assertAlmostEqual(bd["at_all_spam_ratio_pct"], 25.0, places=2)
            self.assertAlmostEqual(bd["targeted_mention_rate_pct"], 75.0, places=2)
            self.assertEqual(bd["done_markers"], 1)
            self.assertEqual(bd["checkpoint_markers"], 1)

            # CLI smoke test on fixture dir
            res = _run_analyzer("--analyze-fixture", str(fx))
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["schema"], ga.SCHEMA_CORPUS_RESULT)
            self.assertEqual(len(payload["entities"]), 1)

    def test_privacy_gate_blocks_all_leak_classes(self) -> None:
        samples = [
            {"path": "/" + "Users/alice/secret.py"},
            {"path": "/" + "Volumes/DiskA/private"},
            {"cid": "-".join(["12345678", "1234", "5678", "1234", "567812345678"])},
            {"key": "sk-" + "abcdefghijklmnopqrstuvwxyz1234"},
            {"pat": "ghp_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"},
            {"mail": "dev" + "@" + "example.com"},
        ]
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "blocked.json"
            for bad in samples:
                with self.assertRaises(RuntimeError):
                    ga.write_sanitized_json(out_path, bad)
                self.assertFalse(out_path.exists())

    def test_jsonl_replay_reproduces_dim4_results_deterministically(self) -> None:
        self.assertTrue(DIM4_PATH.is_file(), f"Missing {DIM4_PATH}")
        self.assertTrue(CORPUS_JSONL_PATH.is_file(), f"Missing {CORPUS_JSONL_PATH}")

        expected = json.loads(DIM4_PATH.read_text(encoding="utf-8"))
        res = _run_analyzer("--input-jsonl", str(CORPUS_JSONL_PATH))
        self.assertEqual(res.returncode, 0, res.stderr)
        replayed = json.loads(res.stdout)

        self.assertEqual(replayed["schema"], expected["schema"])
        self.assertEqual(replayed["cohorts"], expected["cohorts"])
        self.assertEqual(replayed["cross_cohort_comparisons"], expected["cross_cohort_comparisons"])
        self.assertEqual(len(replayed["entities"]), len(expected["entities"]))


class TestBenchmarkSchemaAndConsistency(unittest.TestCase):
    def test_dim4_schema_and_internal_math(self) -> None:
        self.assertTrue(DIM4_PATH.is_file(), f"Missing {DIM4_PATH}")
        data = json.loads(DIM4_PATH.read_text(encoding="utf-8"))

        self.assertEqual(data["schema"], "superswarm.bench.dim4_goodput.v1")
        self.assertTrue(data["privacy"]["sanitized"])
        self.assertEqual(data["privacy"]["audit_status"], "PASS")

        cohorts = data["cohorts"]
        for cname in (
            "solo_single_agent_coding",
            "native_single_session_swarm",
            "superswarm_multi_session_fleet",
        ):
            self.assertIn(cname, cohorts)
            c = cohorts[cname]
            self.assertGreater(c["sample_size"], 0, f"Cohort {cname} must be non-empty")
            pm = c["pooled_metrics"]
            for pct_key in (
                "productive_tool_call_share_pct",
                "coordination_tool_call_share_pct",
                "effective_work_goodput_pct",
                "board_chatter_overhead_pct",
                "prompt_cache_hit_pct",
            ):
                val = pm[pct_key]
                self.assertGreaterEqual(val, 0.0, f"{cname}.{pct_key} < 0")
                self.assertLessEqual(val, 100.0, f"{cname}.{pct_key} > 100")

            # Verify entity count matches sample_size
            ents = [e for e in data["entities"] if e["cohort"] == cname]
            self.assertEqual(len(ents), c["sample_size"])
            for ent in ents:
                self.assertRegex(ent["id"], ANON_ID_RE)
                tok = ent["tokens"]
                self.assertEqual(
                    tok["effective_work_output"] + tok["board_chatter_output"] + tok["meta_output"],
                    tok["output_total"],
                )
                tc = ent["tool_calls"]
                self.assertEqual(
                    tc["productive"] + tc["coordination"] + tc["meta"] + tc["other"],
                    tc["total"],
                )

        # Verify honest cold-start slice coordinator cache telemetry is reported
        fl_med = cohorts["superswarm_multi_session_fleet"]["median_metrics"]
        self.assertIsNotNone(fl_med["per_slice_coord_cache_hit_pct"])
        self.assertIsNotNone(data["cross_cohort_comparisons"]["cold_start_slice_coord_cache_delta_vs_solo_pp"])

    def test_controlled_ab_goodput_parser_handles_dim12_v1_schema(self) -> None:
        sample_ab = {
            "schema": "superswarm.bench_dim1_dim2.v1",
            "dim1_scaling_crossover": {
                "scales": {
                    "S-2": {
                        "scale": "S-2",
                        "modules_total": 2,
                        "arms": {
                            "arm_a_single": {
                                "wall_clock_sec": 120.0,
                                "modules_resolved": 2,
                                "e2e_pass_at_1": True,
                                "speedup_vs_single": 1.0,
                                "telemetry": {
                                    "productive_tool_calls": 18,
                                    "coordination_tool_calls": 0,
                                    "output_tokens": 4000,
                                    "effective_output_tokens": 3800,
                                    "input_tokens": 10000,
                                    "cache_read_tokens": 90000,
                                },
                            },
                            "arm_c_superswarm": {
                                "wall_clock_sec": 150.0,
                                "modules_resolved": 2,
                                "e2e_pass_at_1": True,
                                "speedup_vs_single": 0.8,
                                "telemetry": {
                                    "productive_tool_calls": 20,
                                    "coordination_tool_calls": 8,
                                    "output_tokens": 5000,
                                    "effective_output_tokens": 4200,
                                    "input_tokens": 15000,
                                    "cache_read_tokens": 85000,
                                },
                            },
                        },
                    }
                }
            },
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ab.json"
            p.write_text(json.dumps(sample_ab), encoding="utf-8")
            cab = ga.compute_controlled_ab_goodput(p)
            self.assertEqual(cab["status"], "completed")
            s2_a = cab["by_scale"]["S-2"]["arm_a_single"]
            s2_c = cab["by_scale"]["S-2"]["arm_c_superswarm"]
            self.assertAlmostEqual(s2_a["modules_per_min"], 1.0, places=3)
            self.assertAlmostEqual(s2_a["modules_per_15min_quota_sprint"], 15.0, places=2)
            self.assertAlmostEqual(s2_a["effective_work_goodput_pct"], 95.0, places=2)
            self.assertAlmostEqual(s2_c["modules_per_min"], 0.8, places=3)
            self.assertAlmostEqual(s2_c["effective_work_goodput_pct"], 84.0, places=2)

    def test_dim1_dim2_and_dim4_ab_cross_consistency(self) -> None:
        self.assertTrue(DIM12_PATH.is_file(), f"Missing required {DIM12_PATH}")
        self.assertTrue(DIM4_PATH.is_file(), f"Missing required {DIM4_PATH}")

        d12 = json.loads(DIM12_PATH.read_text(encoding="utf-8"))
        d4 = json.loads(DIM4_PATH.read_text(encoding="utf-8"))

        self.assertEqual(d12.get("schema"), "superswarm.bench_dim1_dim2.v1")
        self.assertEqual(d12.get("model"), "gemini-4-neon-xhigh")
        scales = (d12.get("dim1_scaling_crossover") or {}).get("scales") or {}
        self.assertTrue({"S-2", "M-6", "L-12"}.issubset(scales.keys()))

        cab = d4.get("controlled_ab_goodput") or {}
        self.assertEqual(cab.get("status"), "completed")
        self.assertTrue(cab.get("by_scale"), "controlled_ab_goodput.by_scale must be populated")

        for sc in ("S-2", "M-6", "L-12"):
            arms = scales[sc].get("arms") or {}
            self.assertTrue(
                {"arm_a_single", "arm_b_native_swarm", "arm_c_superswarm"}.issubset(arms.keys()),
                f"Missing arm(s) in {sc}",
            )
            t_single = float(arms["arm_a_single"].get("wall_clock_sec") or 0.0)
            self.assertGreater(t_single, 0.0)
            for arm_key, arm_rec in arms.items():
                wall = float(arm_rec.get("wall_clock_sec") or 0.0)
                self.assertGreater(wall, 0.0, f"Non-positive wall_clock_sec in {sc}.{arm_key}")
                expected_sp = round(t_single / wall, 2)
                self.assertAlmostEqual(float(arm_rec.get("speedup_vs_single") or 0.0), expected_sp, delta=0.02)

                # Strict cross-consistency against dim4 controlled_ab_goodput
                d4_entry = cab["by_scale"][sc][arm_key]
                self.assertAlmostEqual(d4_entry["wall_clock_sec"], round(wall, 2), places=2)
                self.assertEqual(d4_entry["modules_resolved"], int(arm_rec["modules_resolved"]))
                self.assertEqual(
                    d4_entry["output_tokens_total"],
                    int((arm_rec.get("telemetry") or {})["output_tokens"]),
                )
                self.assertEqual(
                    d4_entry["productive_tool_calls"],
                    int((arm_rec.get("telemetry") or {})["productive_tool_calls"]),
                )
                expected_mpm = round(d4_entry["modules_resolved"] / (wall / 60.0), 3)
                self.assertAlmostEqual(d4_entry["modules_per_min"], expected_mpm, places=2)
                self.assertAlmostEqual(
                    d4_entry["modules_per_15min_quota_sprint"],
                    round(expected_mpm * 15.0, 2),
                    delta=0.05,
                )
                self.assertIsNotNone(d4_entry["effective_work_goodput_pct"])
                self.assertGreater(d4_entry["effective_work_goodput_pct"], 50.0)
                self.assertLessEqual(d4_entry["effective_work_goodput_pct"], 100.0)
                self.assertEqual(
                    d4_entry["effective_work_output_tokens"]
                    + d4_entry["board_chatter_output_tokens"]
                    + d4_entry["meta_output_tokens"],
                    d4_entry["output_tokens_total"],
                )

        # Verify all 5 SSS v2 benchmark slices were audited into bench_fleet_slice_telemetry
        slice_tel = cab.get("bench_fleet_slice_telemetry") or {}
        for expected_slice in (
            "s1-arm-single",
            "s2-arm-native",
            "s3-arm-superswarm",
            "s4-dim3-rework-resilience",
            "s5-dim2-conflict-stress",
        ):
            self.assertIn(expected_slice, slice_tel, f"Missing bench slice telemetry: {expected_slice}")
            self.assertGreater(slice_tel[expected_slice]["tokens"]["output_total"], 0)

        # Verify Dim 2 conflict stress payload
        d2 = d12.get("dim2_conflict_stress") or {}
        self.assertEqual(d2.get("schema"), "superswarm.bench_dim2_stress.v1")
        self.assertTrue((d2.get("superswarm_guarded") or {}).get("clean_merge"))
        self.assertTrue((d2.get("superswarm_guarded") or {}).get("off_limits_intact"))

    def test_dim3_rework_resilience_schema(self) -> None:
        self.assertTrue(DIM3_PATH.is_file(), f"Missing required {DIM3_PATH}")

        d3 = json.loads(DIM3_PATH.read_text(encoding="utf-8"))
        self.assertEqual(d3.get("schema"), "superswarm.bench_dim3.v1")
        self.assertEqual(d3.get("model"), "gemini-4-neon-xhigh")

        d3a = d3.get("dim3a_rework_convergence") or {}
        self.assertEqual(d3a.get("cases_total"), 5)
        cases = d3a.get("cases") or []
        self.assertEqual(len(cases), 5)
        integrity = d3a.get("integrity_checks") or {}
        self.assertFalse(integrity.get("cross_arm_leakage_detected", True))
        self.assertTrue(integrity.get("all_10_final_pass"))

        # Verify summary math matches per-case values
        off_pre = [c["off"]["pre_first_edit_tool_calls"] for c in cases]
        on_pre = [c["on"]["pre_first_edit_tool_calls"] for c in cases]
        summary = d3a.get("summary") or {}
        self.assertAlmostEqual(summary["context_pack_off"]["mean_pre_first_edit_tool_calls"], sum(off_pre) / 5.0, places=2)
        self.assertAlmostEqual(summary["context_pack_on"]["mean_pre_first_edit_tool_calls"], sum(on_pre) / 5.0, places=2)

        d3b = d3.get("dim3b_fault_injection") or {}
        self.assertEqual(d3b.get("schema"), "superswarm.dim3b_resilience.v1")
        self.assertEqual(int(d3b.get("total_trials") or 0), 30)
        self.assertEqual(int(d3b.get("total_survived_or_detected") or 0), 30)
        self.assertAlmostEqual(float(d3b.get("overall_survival_detection_pct") or 0.0), 100.0, places=1)
        self.assertEqual(len(d3b.get("scenarios") or []), 6)

    def test_public_fixtures_prompts_and_logs_present(self) -> None:
        self.assertTrue((BENCH_ROOT / "fixture-repo" / "scales.json").is_file())
        self.assertTrue((BENCH_ROOT / "fixture-repo" / "off_limits_sha256.json").is_file())
        self.assertTrue((BENCH_ROOT / "rework-fixture").is_dir())
        self.assertGreaterEqual(len(list((BENCH_ROOT / "rework-fixture").glob("case_*"))), 5)
        self.assertTrue((BENCH_ROOT / "prompts").is_dir())
        self.assertGreaterEqual(len(list((BENCH_ROOT / "prompts").glob("*.md"))), 6)
        for req_log in (
            "dim1_dim2_trials.jsonl",
            "dim2_conflict_stress_log.json",
            "dim3a_rework_traces.jsonl",
            "dim3b_fault_injection_log.json",
            "dim4_corpus_metrics.jsonl",
            "dim4_corpus_summary.md",
            "EXECUTION_LOG.md",
        ):
            self.assertTrue((LOGS_DIR / req_log).is_file(), f"Missing sanitized log: logs/{req_log}")


class TestZeroLeakAudit(unittest.TestCase):
    def test_zero_privacy_leaks_across_entire_benchmark_suite(self) -> None:
        leaks: List[str] = []
        files_scanned = 0

        for path in sorted(BENCH_ROOT.rglob("*")):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            files_scanned += 1
            text = path.read_text(encoding="utf-8", errors="replace")
            rel = path.relative_to(BENCH_ROOT)
            rel_posix = rel.as_posix()
            is_redactor_fixture_test = rel_posix.startswith("fixture-repo/tests/")
            for rule, pattern in STRICT_LEAK_REGEXES:
                for match in pattern.finditer(text):
                    if is_redactor_fixture_test and rule in SYNTHETIC_REDACTOR_RULES:
                        continue
                    leaks.append(f"{rel_posix}: [{rule}] {match.group(0)[:48]}")
                    if len(leaks) >= 20:
                        break
                if len(leaks) >= 20:
                    break

        self.assertGreater(files_scanned, 0, "No benchmark files scanned")
        self.assertEqual(leaks, [], f"Privacy leaks detected across benchmark suite: {leaks}")


if __name__ == "__main__":
    unittest.main()
