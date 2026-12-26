# SuperSwarm-Bench v1 — Sanitized Empirical Execution Log

- **Generated (UTC):** `2026-12-26T19:47:06Z`
- **Pinned Model (All Arms):** `gemini-4-neon-xhigh`
- **Sanitization Status:** `0` local paths, `0` usernames, `0` raw 36-char UUIDs, `0` secrets

## 1. Dimensions 1 & 2 — 3-Scale × 3-Arm Timing & Merge Receipts

| Scale | Arm | Workers | Wall Clock (s) | Speedup vs Single | Pass@1 | Final Pass | Clean Merge | Off-Limits Intact | Mod/Min |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `S-2` | Arm A · Single Agent | 1 | 107.63 | 1.0x | True | True | True (0 conf) | True | 1.115 |
| `S-2` | Arm B · Native Swarm | 2 | 129.11 | 0.83x | True | True | True (0 conf) | True | 0.929 |
| `S-2` | Arm C · SuperSwarm | 3 | 178.07 | 0.6x | True | True | True (0 conf) | True | 0.674 |
| `M-6` | Arm A · Single Agent | 1 | 267.81 | 1.0x | True | True | True (0 conf) | True | 1.344 |
| `M-6` | Arm B · Native Swarm | 3 | 261.03 | 1.03x | True | True | True (0 conf) | True | 1.379 |
| `M-6` | Arm C · SuperSwarm | 4 | 290.67 | 0.92x | True | True | True (0 conf) | True | 1.239 |
| `L-12` | Arm A · Single Agent | 1 | 393.83 | 1.0x | True | True | True (0 conf) | True | 1.828 |
| `L-12` | Arm B · Native Swarm | 6 | 280.99 | 1.4x | True | True | True (0 conf) | True | 2.562 |
| `L-12` | Arm C · SuperSwarm | 7 | 364.18 | 1.08x | True | True | True (0 conf) | True | 1.977 |
| `L-12` | Arm C · SuperSwarm Berserk 12w (12c+2v pipelined) | 14 | 291.57 | 1.35x | True | True | True (0 conf) | True | 2.469 |


### 1a. Bonus Trial Breakdown — `L-12` Full-Firepower Berserk 12w (`arm_c_superswarm_berserk_12w`)

- **Configuration:** `12` pre-built isolated git worktrees + `12` parallel coders (`1` module/worker) + `2` cold-start read-only pipelined verifiers (`6` modules each) + streaming `git merge --no-ff` + `4/4` `off_limits` SHA-256 gate + full `L-12` E2E integration (`112/112` tests Pass@1), pinned to `gemini-4-neon-xhigh`.
- **Honest Stopwatch Breakdown (`291.57s` total, `2026-12-26T20:39:38Z` -> `2026-12-26T20:44:30Z`):**
  - Pre-built 12 worktrees (inside stopwatch): `0.657s`
  - First coder ready (`mod_01`) -> All 12/12 coders done (`mod_09`): `82.16s` -> `237.16s` (`43.8s` faster than unguarded Native Swarm)
  - 2 pipelined cold-start verifiers 12/12 done: `266.16s` (`29.0s` residual tail after last coder)
  - Final streaming merge (`0` conflicts, `668.52ms` total git merge compute): `291.33s`
  - Final `L-12` E2E + `off_limits` SHA-256 gate (`112/112` PASS): `0.238s`
- **Verified Transcript Telemetry:** `Prod Tools = 57.5%` (`73/127`), `Coord Tools = 42.5%` (`54/127`, streaming verifier wakeups), `Output Goodput = 93.81%`, `Cache Hit = 75.47%`, `Zero-Token Sleep = 100.0%` (`22` parks / `0` polls), `Eff. Burst = 41,828.2 tok/min`, `Out Tok/Mod = 18,056.0` (`+2.9%` vs 6w for `-19.9%` wall-clock).

## 1b. Dimension 2 — 6-Worker Concurrent Conflict & Cold-Verifier Stress Test

| Mode | Workers | Wall Clock (s) | Build+Merge (s) | Cold Verifier (s) | Pass@1 | Collisions / Conflicts | Off-Limits Intact | Prod Tool Share |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Unguarded Shared Tree | 6 | 710.08 | 710.08 | 0.0 | True | 0 coll | True | 76.2% |
| SuperSwarm Guarded (6 Worktrees + Verifier) | 6+1 | 963.86 | 380.73 | 583.13 | True | 0 conf | True | 83.2% |

## 2. Dimension 3A — Rework Convergence (`context-pack` OFF vs ON)

| Case | OFF Wall (s) | ON Wall (s) | OFF Pass@1 | ON Pass@1 | OFF Dead-End Repeat | ON Dead-End Repeat | OFF Pre-Edit Calls | ON Pre-Edit Calls |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `case_01` | 45.49 | 39.26 | True | True | False | False | 4 | 3 |
| `case_02` | 33.49 | 40.26 | True | True | False | False | 4 | 3 |
| `case_03` | 57.49 | 35.26 | True | True | False | False | 4 | 3 |
| `case_04` | 63.49 | 46.26 | True | True | False | False | 4 | 3 |
| `case_05` | 65.49 | 62.26 | True | True | False | False | 5 | 3 |

## 3. Dimension 3B — Fault-Injection Resilience Receipts

| Fault ID | Mechanism | Trials | Rate | Median (ms) | P95 (ms) | Verdict |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `F1_quota_wall_worker_hotswap` | `fallback_policy.py decide --role worker` | 5 | 100.0% | 206.59 | 372.19 | **PASS** |
| `F2_quota_wall_benchmark_lock` | `fallback_policy.py decide --role benchmark_subject` | 5 | 100.0% | 163.56 | 593.85 | **PASS** |
| `F3_off_limits_sha256_tamper` | `swarm_fleet.py validate` | 5 | 100.0% | 714.05 | 1120.82 | **PASS** |
| `F4_rework_circuit_breaker` | `swarm_fleet.py rework --max-rounds 3` | 5 | 100.0% | 522.87 | 684.02 | **PASS** |
| `F5_stale_handoff_context_pack` | `swarm_fleet.py context-pack --max-chars 6000` | 5 | 100.0% | 784.27 | 1455.97 | **PASS** |
| `F6_auto_heal_dual_routing` | `swarm_fleet.py auto-heal --offline --dry-run` | 5 | 100.0% | 493.75 | 603.14 | **PASS** |
