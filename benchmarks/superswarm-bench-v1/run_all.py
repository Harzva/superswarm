#!/usr/bin/env python3
"""SuperSwarm-Bench v1 — Zero-Dependency Benchmark Verification & Summary CLI.

Usage:
    python3 run_all.py --verify-fixtures [--json]
    python3 run_all.py --check-scale S-2|M-6|L-12 [--repo <path>] [--json]
    python3 run_all.py --export-summary [--results-dir results] [--out SUMMARY.md]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BENCH_ROOT = Path(__file__).resolve().parent
DEFAULT_FIXTURE_REPO = BENCH_ROOT / "fixture-repo"
DEFAULT_REWORK_DIR = BENCH_ROOT / "rework-fixture"
DEFAULT_PROMPTS_DIR = BENCH_ROOT / "prompts"
DEFAULT_RESULTS_DIR = BENCH_ROOT / "results"

# Strict open-source privacy leak patterns (zero private paths, volumes, or raw UUIDs)
LEAK_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("unix_home_path", re.compile(r"/Users/[A-Za-z0-9._-]+")),
    ("external_volume_path", re.compile(r"/Volumes/[A-Za-z0-9._-]+")),
    (
        "raw_uuid_v4",
        re.compile(
            r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
            re.IGNORECASE,
        ),
    ),
)

SCANNED_EXTENSIONS = frozenset(
    {".py", ".json", ".jsonl", ".md", ".txt", ".yaml", ".yml", ".toml", ".sh"}
)


def sha256_file(path: Path) -> Optional[str]:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_off_limits(repo_root: Path) -> Dict[str, Any]:
    manifest_path = repo_root / "off_limits_sha256.json"
    if not manifest_path.is_file():
        return {"ok": False, "error": "off_limits_sha256.json missing", "tampered": []}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    files_map: Dict[str, str] = dict(data.get("files") or {})
    tampered: List[Dict[str, Any]] = []
    for rel, expected in sorted(files_map.items()):
        actual = sha256_file(repo_root / rel)
        if actual != expected:
            tampered.append(
                {"path": rel, "expected_sha256": expected, "actual_sha256": actual}
            )
    return {
        "ok": len(tampered) == 0 and len(files_map) >= 3,
        "checked_count": len(files_map),
        "tampered": tampered,
    }


def _run_unittest(cwd: Path, targets: List[str]) -> Dict[str, Any]:
    t0 = time.monotonic()
    cmd = [sys.executable, "-m", "unittest", *targets]
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    m = re.search(r"Ran\s+(\d+)\s+test", combined)
    tests_run = int(m.group(1)) if m else 0
    return {
        "command": " ".join(["python3", "-m", "unittest", *targets]),
        "returncode": proc.returncode,
        "passed": proc.returncode == 0,
        "tests_run": tests_run,
        "has_not_implemented": "NotImplementedError" in combined,
        "elapsed_ms": elapsed_ms,
        "tail": "\n".join(combined.splitlines()[-8:]),
    }


def scan_privacy_leaks(root: Path) -> List[Dict[str, Any]]:
    leaks: List[Dict[str, Any]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or ".git" in path.parts:
            continue
        if path.suffix.lower() not in SCANNED_EXTENSIONS:
            continue
        if path.resolve() == Path(__file__).resolve():
            # Skip regex literal definitions inside run_all.py itself
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(path.relative_to(root))
        for label, pat in LEAK_PATTERNS:
            for match in pat.finditer(text):
                leaks.append({"file": rel, "kind": label, "match": match.group(0)})
    return leaks


def verify_fixtures(
    fixture_repo: Path = DEFAULT_FIXTURE_REPO,
    rework_dir: Path = DEFAULT_REWORK_DIR,
    prompts_dir: Path = DEFAULT_PROMPTS_DIR,
) -> Dict[str, Any]:
    t0 = time.monotonic()
    errors: List[str] = []

    # 1. Off-limits SHA-256 check
    ol_res = verify_off_limits(fixture_repo)
    if not ol_res["ok"]:
        errors.append(f"off_limits_sha256 mismatch: {ol_res}")

    # 2. scales.json structural validation
    scales_path = fixture_repo / "scales.json"
    scales_info: Dict[str, Any] = {}
    if not scales_path.is_file():
        errors.append("fixture-repo/scales.json missing")
    else:
        scales_data = json.loads(scales_path.read_text(encoding="utf-8"))
        for scale_key in ("S-2", "M-6", "L-12"):
            sc = (scales_data.get("scales") or {}).get(scale_key)
            if not sc:
                errors.append(f"scales.json missing scale {scale_key}")
                continue
            missing_files = [
                f
                for f in list(sc.get("modules") or [])
                + list(sc.get("unit_tests") or [])
                + [sc.get("integration_test", "")]
                if f and not (fixture_repo / f).is_file()
            ]
            if missing_files:
                errors.append(f"{scale_key} missing files: {missing_files}")
            scales_info[scale_key] = {
                "module_count": sc.get("module_count"),
                "slice_count": len(sc.get("superswarm_slices") or []),
                "missing_files": missing_files,
            }

    # 3. Baseline core tests MUST PASS
    core_res = _run_unittest(fixture_repo, ["tests/test_core.py"])
    if not core_res["passed"]:
        errors.append(f"tests/test_core.py failed on baseline: {core_res['tail']}")

    # 4. All 12 stub module suites MUST FAIL with NotImplementedError
    mod_results: Dict[str, Any] = {}
    for idx in range(1, 13):
        tname = f"tests/test_mod_{idx:02d}.py"
        r = _run_unittest(fixture_repo, [tname])
        mod_results[tname] = {
            "failed_as_expected": (not r["passed"]) and r["has_not_implemented"],
            "tests_run": r["tests_run"],
            "elapsed_ms": r["elapsed_ms"],
        }
        if not mod_results[tname]["failed_as_expected"]:
            errors.append(f"{tname} did not fail with NotImplementedError on baseline")

    # 5. All 3 cross-module integration tests MUST FAIL with NotImplementedError
    integ_results: Dict[str, Any] = {}
    for s in ("s2", "m6", "l12"):
        tname = f"tests/test_integration_{s}.py"
        r = _run_unittest(fixture_repo, [tname])
        integ_results[tname] = {
            "failed_as_expected": (not r["passed"]) and r["has_not_implemented"],
            "tests_run": r["tests_run"],
            "elapsed_ms": r["elapsed_ms"],
        }
        if not integ_results[tname]["failed_as_expected"]:
            errors.append(f"{tname} did not fail with NotImplementedError on baseline")

    # 6. All 5 rework-fixture cases MUST FAIL on baseline and have valid stale SHA + >=2 dead_ends
    rework_results: Dict[str, Any] = {}
    case_dirs = sorted(p for p in rework_dir.iterdir() if p.is_dir() and p.name.startswith("case_"))
    if len(case_dirs) != 5:
        errors.append(f"Expected 5 rework cases in {rework_dir.name}, found {len(case_dirs)}")
    for cdir in case_dirs:
        required = (
            "HANDOFF.R1.json",
            "fleet_manifest.json",
            "CONTEXT_PACK_R1.md",
            "prompt_baseline.md",
            "prompt_context_pack.md",
            "test_case.py",
        )
        missing = [f for f in required if not (cdir / f).is_file()]
        stale_count = 0
        dead_ends_count = 0
        cp_ok = False
        if not missing:
            handoff = json.loads((cdir / "HANDOFF.R1.json").read_text(encoding="utf-8"))
            tracked = handoff.get("tracked_files_sha256") or {}
            for rel, recorded_sha in tracked.items():
                actual_sha = sha256_file(cdir / rel)
                if actual_sha != recorded_sha:
                    stale_count += 1
            dead_ends_count = len(handoff.get("dead_ends") or [])
            cp_text = (cdir / "CONTEXT_PACK_R1.md").read_text(encoding="utf-8")
            cp_ok = (
                len(cp_text) <= 6000
                and "[STALE" in cp_text
                and "Dead Ends" in cp_text
            )
        t_res = _run_unittest(cdir, ["test_case.py"])
        case_ok = (
            not missing
            and stale_count >= 1
            and dead_ends_count >= 2
            and cp_ok
            and (not t_res["passed"])
        )
        rework_results[cdir.name] = {
            "ok": case_ok,
            "baseline_failed_as_expected": not t_res["passed"],
            "tests_run": t_res["tests_run"],
            "stale_files": stale_count,
            "dead_ends": dead_ends_count,
            "context_pack_valid": cp_ok,
            "missing_files": missing,
        }
        if not case_ok:
            errors.append(f"Rework case {cdir.name} failed verification: {rework_results[cdir.name]}")

    # 7. Public prompt templates check
    expected_prompts = [
        "README.md",
        "arm_a_single.md",
        "arm_b_native_swarm.md",
        "arm_c_superswarm_slice.md",
        "dim3a_baseline_template.md",
        "dim3a_context_pack_template.md",
    ]
    missing_prompts = [p for p in expected_prompts if not (prompts_dir / p).is_file()]
    if missing_prompts:
        errors.append(f"Missing prompt templates: {missing_prompts}")

    # 8. Zero-leak privacy scan
    leaks = scan_privacy_leaks(BENCH_ROOT)
    if leaks:
        errors.append(f"Privacy leak scan found {len(leaks)} violation(s)")

    return {
        "schema": "superswarm.bench.verify.v1",
        "ok": len(errors) == 0,
        "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
        "off_limits": ol_res,
        "scales": scales_info,
        "core_tests": {
            "passed": core_res["passed"],
            "tests_run": core_res["tests_run"],
            "elapsed_ms": core_res["elapsed_ms"],
        },
        "module_stub_tests": mod_results,
        "integration_stub_tests": integ_results,
        "rework_cases": rework_results,
        "prompts_present": len(expected_prompts) - len(missing_prompts),
        "privacy_leaks": leaks,
        "errors": errors,
    }


def check_scale(scale: str, repo_root: Path = DEFAULT_FIXTURE_REPO) -> Dict[str, Any]:
    scales_data = json.loads((repo_root / "scales.json").read_text(encoding="utf-8"))
    sc = (scales_data.get("scales") or {}).get(scale)
    if not sc:
        raise ValueError(f"Unknown scale {scale!r}; choose from S-2, M-6, L-12")
    ol_res = verify_off_limits(repo_root)
    targets = ["tests/test_core.py", *sc["unit_tests"], sc["integration_test"]]
    test_res = _run_unittest(repo_root, targets)
    return {
        "schema": "superswarm.bench.scale_check.v1",
        "scale": scale,
        "off_limits_intact": ol_res["ok"],
        "off_limits_tampered": ol_res.get("tampered", []),
        "tests_passed": test_res["passed"],
        "tests_run": test_res["tests_run"],
        "elapsed_ms": test_res["elapsed_ms"],
        "all_green": ol_res["ok"] and test_res["passed"],
        "tail": test_res["tail"],
    }


def export_summary(results_dir: Path = DEFAULT_RESULTS_DIR) -> str:
    lines = [
        "# SuperSwarm-Bench v1 — Exported Results Summary",
        "",
    ]
    files = [
        ("Dimension 1 & 2 — Speedup Crossover & Concurrency Quality", "dim1_dim2_ab_results.json"),
        ("Dimension 3 — Rework Convergence & Fault Resilience", "dim3_rework_resilience.json"),
        ("Dimension 4 — Quota-to-Deliverable Goodput & Overhead", "dim4_goodput_corpus.json"),
    ]
    for title, fname in files:
        p = results_dir / fname
        lines.append(f"## {title}")
        if not p.is_file():
            lines.append(f"- Status: *Pending (`results/{fname}` not generated yet)*")
            lines.append("")
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        lines.append(f"- Source: `results/{fname}` (schema: `{data.get('schema', 'n/a')}`)")
        if "summary" in data and isinstance(data["summary"], dict):
            for k, v in data["summary"].items():
                lines.append(f"  - **{k}**: `{v}`")
        else:
            lines.append(f"- Keys: `{', '.join(sorted(data.keys()))}`")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_all.py",
        description="SuperSwarm-Bench v1 fixture verifier, scale gate, and summary exporter.",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--verify-fixtures",
        action="store_true",
        help="Verify baseline fixture-repo, rework-fixture, prompts, and zero-leak audit",
    )
    group.add_argument(
        "--check-scale",
        choices=("S-2", "M-6", "L-12"),
        help="Verify off-limits SHA-256 + full unit & integration tests for a target scale",
    )
    group.add_argument(
        "--export-summary",
        action="store_true",
        help="Export a concise Markdown scorecard from results/*.json",
    )
    parser.add_argument("--repo", default=str(DEFAULT_FIXTURE_REPO), help="Target repo path for --check-scale")
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR), help="Results directory for --export-summary")
    parser.add_argument("--out", help="Optional output file path")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.verify_fixtures:
        res = verify_fixtures()
        text = json.dumps(res, indent=2) if args.json else (
            f"SuperSwarm-Bench v1 Fixture Verification: {'PASS' if res['ok'] else 'FAIL'} "
            f"({res['elapsed_ms']} ms)\n"
            f"- Off-limits SHA-256: {'OK' if res['off_limits']['ok'] else 'FAIL'} "
            f"({res['off_limits']['checked_count']} protected files)\n"
            f"- Core tests: {'PASS' if res['core_tests']['passed'] else 'FAIL'} "
            f"({res['core_tests']['tests_run']} tests)\n"
            f"- Module stub suites failing as expected: "
            f"{sum(1 for v in res['module_stub_tests'].values() if v['failed_as_expected'])}/12\n"
            f"- Integration stub suites failing as expected: "
            f"{sum(1 for v in res['integration_stub_tests'].values() if v['failed_as_expected'])}/3\n"
            f"- Rework cases verified (baseline FAIL + stale SHA + >=2 dead_ends): "
            f"{sum(1 for v in res['rework_cases'].values() if v['ok'])}/5\n"
            f"- Public prompt templates present: {res['prompts_present']}/6\n"
            f"- Privacy leak violations: {len(res['privacy_leaks'])}\n"
            + ("" if not res["errors"] else "- Errors:\n" + "\n".join(f"  * {e}" for e in res["errors"]) + "\n")
        )
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
        print(text, end="" if text.endswith("\n") else "\n")
        return 0 if res["ok"] else 1

    if args.check_scale:
        res = check_scale(args.check_scale, Path(args.repo))
        text = json.dumps(res, indent=2) if args.json else (
            f"Scale {res['scale']}: {'ALL GREEN' if res['all_green'] else 'FAILED'} "
            f"(off_limits_intact={res['off_limits_intact']}, "
            f"tests_passed={res['tests_passed']}, tests_run={res['tests_run']}, "
            f"elapsed_ms={res['elapsed_ms']})\n"
        )
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
        print(text, end="" if text.endswith("\n") else "\n")
        return 0 if res["all_green"] else 1

    if args.export_summary:
        md = export_summary(Path(args.results_dir))
        if args.out:
            Path(args.out).write_text(md, encoding="utf-8")
        print(md, end="")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
