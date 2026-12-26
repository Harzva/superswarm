# SuperSwarm-Bench v1 — 4-Dimension Empirical Benchmark Report

- **Benchmark Suite:** `SuperSwarm-Bench v1` (100% open-source fixtures, prompts, sanitized logs, and JSON receipts)
- **Date:** `2026-12-27` (Core 3-arm campaign `2026-12-26T19:15Z – 19:47Z`; `L-12` Full-Firepower Berserk 12w bonus trial `2026-12-26T20:39Z – 20:44Z`)
- **Controlled A/B Model Parity:** Strictly pinned to **`gemini-4-neon-xhigh`** across **100%** of Arm A, Arm B, Arm C (`6w` parity), Arm C (`12w` Berserk), Dim 2 Stress, and Dim 3A trials (zero mixed models, zero simulated timings)
- **Production Corpus Scope (Dim 4):** `n = 108` real completed Antigravity runs (`46` Solo Coding, `51` Native Single-Session Swarms [`875` workers], `11` SuperSwarm Multi-Session Fleets [`61` slices, `373` slice + `54` meta workers = `427` seats, `~38.8` avg agents/campaign])
- **Benchmark Campaign Execution:** `5 / 5` SSS v2 child sessions (`57` child workers) + `1` `L-12` Berserk 12w trial (`14` workers: `12` coders + `2` pipelined verifiers), Layer-3 `validate --require-delivery-md` **`5 / 5 PASS`**, auto-archived to `📦` (`+0` net sidebar clutter)

---

## Executive Scorecard — 4 Real Wins + `L-12` Full-Firepower Berserk 12w

![SuperSwarm-Bench v1 4-Dimension Empirical Scorecard](../../docs/screens/bench-01-4dim-overview.png)

> **Metric Hygiene (Anti-Fluff & Scope Discipline):** All headline burst rates below already strip orchestration chatter and retries via `Output Goodput`. Raw heterogeneous Dim 4 production-corpus ratios (`n = 108`, incl. `54` dedicated monitor/verifier seats across `n = 11` campaigns) are preserved **verbatim** in the [Section 4 SSOT Audit Appendix](#4-dimension-4--quota-to-deliverable-goodput-full-ssot-audit-appendix-n--108) with an explicit **Baseline Scope Note** rather than misleadingly plotted side-by-side against linear single-agent runs in the hero panel.

### Headline Wins at a Glance

| Pillar | Benchmark Measurement | Single Agent | Native `/swarm` (Shared Tree) | SuperSwarm (`6w` Guarded / `12w` Berserk) | Honest Takeaway |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **1. Net Effective Burst (`n=108`)** | Production effective output (`eff_tok/min`) & prod calls/min | `2,997` (`1.00×`) · `3.48/m` | `8,128` (`2.71×`) · `9.20/m` | **`27,186` (`9.07×` Solo / `3.34×` Native)** · **`21.96/m` (`6.31×`)** | *Anti-fluff audit footnote:* net rate already deducts chatter & retries via median **`GP = 84.3%`** (`L-12` **`96.5%`** 6w / **`93.8%`** 12w) — zero fake-burn padding (`2` vs `144` shell sleeps). |
| **2. Controlled `L-12` Scaling (4 Tracks)** | 12-module E2E wall-clock (`gemini-4-neon-xhigh`, 112 tests) | `393.83s` (`1.00×`, `1w`) | **`280.99s`** (`1.40×`, `6w` unguarded, **`48.4%`** coord tax) | **`6w` Guarded:** `364.18s` (`1.08×`, **`10.1%`** coord = **`-38.3 pp`**, **`96.5%`** GP)<br>**`12w` Berserk:** **`291.57s` (`1.35×` Solo / `-19.9%` vs `6w`)**, `12` coders **`237.16s`**, `41,828 eff tok/m` | `12w` pre-built worktrees (`0.66s`) + `2` pipelined cold verifiers + `4/4` SHA-256 gate lands within `+10.6s` of unguarded Native while cutting `6w` wall-clock by **`-72.6s`** at only `+2.9%` extra tokens (`18,056` vs `17,546` out/mod). |
| **3. Dim 2 Conflict Stress (`6w`)** | 6-worker concurrent build+merge (`mod_07..12`) | *Single-worker N/A* | `710.08s` (`76.2%` Data-Plane) | **`380.73s` (`1.87×`)**, `0` merge conflicts, `4/4` SHA intact, **`83.2%`** Data-Plane | Clean `git merge --no-ff` runs **`1.87×`** faster with `+7.0 pp` Data-Plane share; optional adversarial 300-trial fuzzing verifier adds `+583.13s` (`963.86s` total). |
| **4. Dim 3 Rework & Fault Guardrails** | `context-pack` A/B (`5` cases) + fault injection (`6×5`) + sleep discipline | `0/5` drift first · `4.20` pre-edit · `0/6` auto gates · `75.6%` sleep | `0/5` drift first · `5/5` pre-edit fails · `0/6` SHA gates · `78.4%` (`144` sleeps) | **`5/5 (100%)` Inspect `[STALE]` Helper First (Drift Caught)** · **`-28.6%`** pre-edit tools · **`-20.4%`** tokens · **`-15.9%`** latency · **`30/30 (100%)`** guardrails (`164–784 ms`) · **`84.5%`** sleep (`2` sleeps) | Clears SuperSwarm's `25%` rework kill-switch (`-28.6%`); deterministic sub-second gates enforce 429 hot-swap, subject lock, 1B SHA tamper reject, `R4>3` breaker & `auto-heal`. |
| **Honest Crossover & Costs** | Small tasks (`S-2`), cache & token footprint | **`S-2` winner (`107.63s`)** · `5,331` out/mod (`L-12`) | `M-6` `261.03s` · `48.4%` `L-12` coord tax · `0/6` gates | `S-2` `178.07s` (`0.60×` — **use Single!**) · **`-4.11 pp`** fresh-slice coord cache (`88.58%` vs `92.69%`; pooled `93.81%`) · `17.5k`/`18.1k` `L-12` out/mod | Explicitly trades small-task startup overhead, cold-start slice cache tax, and independent worktree/verifier token footprint for burst speed, isolation, and automated gates. |

---

## 1. Open-Source Artifacts Index (100% Public & Zero-Leak)

Every fixture, prompt, sanitized trial log, analyzer, and canonical result is open-sourced under `benchmarks/superswarm-bench-v1/`:

| Category | Public Path | Contents |
| :--- | :--- | :--- |
| **Fixtures (`fixture-repo/`)** | [`fixture-repo/`](fixture-repo/) | 12 algorithmic stub modules (`mod_01`..`mod_12`), 4 protected `off_limits` core files + [`off_limits_sha256.json`](fixture-repo/off_limits_sha256.json), [`scales.json`](fixture-repo/scales.json), 102 unit tests + 8 core tests + 3 integration suites (`s2`, `m6`, `l12`). |
| **Rework Fixtures (`rework-fixture/`)** | [`rework-fixture/`](rework-fixture/) | 5 standalone bug-fix repos (`case_01_currency_rounding` .. `case_05_query_planner`) with post-R1 sibling SHA drift, 2 documented `dead_ends`, real `CONTEXT_PACK_R1.md`, and matched OFF/ON prompts. |
| **Public Prompt Templates (`prompts/`)** | [`prompts/`](prompts/) | Exact prompts used across [`arm_a_single.md`](prompts/arm_a_single.md), [`arm_b_native_swarm.md`](prompts/arm_b_native_swarm.md), [`arm_c_superswarm.md`](prompts/arm_c_superswarm.md), [`dim2_conflict_stress.md`](prompts/dim2_conflict_stress.md), and [`dim3a_rework_ab.md`](prompts/dim3a_rework_ab.md). |
| **Sanitized Execution Logs (`logs/`)** | [`logs/`](logs/) | [`EXECUTION_LOG.md`](logs/EXECUTION_LOG.md), [`dim1_dim2_trials.jsonl`](logs/dim1_dim2_trials.jsonl) (`10` trials incl. `L-12` Berserk 12w), [`dim2_conflict_stress_log.json`](logs/dim2_conflict_stress_log.json), [`dim3a_rework_traces.jsonl`](logs/dim3a_rework_traces.jsonl), [`dim3b_fault_injection_log.json`](logs/dim3b_fault_injection_log.json), [`dim4_corpus_metrics.jsonl`](logs/dim4_corpus_metrics.jsonl), [`dim4_corpus_summary.md`](logs/dim4_corpus_summary.md). |
| **Canonical Results (`results/`)** | [`results/`](results/) | [`dim1_dim2_ab_results.json`](results/dim1_dim2_ab_results.json), [`dim3_rework_resilience.json`](results/dim3_rework_resilience.json), [`dim4_goodput_corpus.json`](results/dim4_goodput_corpus.json). |
| **Harnesses & Tests** | [`run_all.py`](run_all.py) · [`ab_harness.py`](ab_harness.py) · [`goodput_analyzer.py`](goodput_analyzer.py) · [`tests/test_benchmark_suite.py`](tests/test_benchmark_suite.py) | Zero-dependency Python 3.9+ fixture verifier, leak auditor, bit-for-bit JSONL corpus replay, and 9/9 schema + cross-consistency unit tests. |

---

## 2. Dimension 1 & 2 — Speedup Crossover, Berserk 12w Pipelining & Concurrency Quality

![3-Scale Speedup Crossover, Berserk 12w Pipelining, and Coordination Tax Split](../../docs/screens/bench-02-speedup-crossover.png)

### 2.1 Controlled 3-Scale × 4-Track Matrix (`gemini-4-neon-xhigh`)

Stopwatch definition: measured via deterministic `bench_timer.py` / monotonic clock from immediately before worktree prep & worker spawn until git merge (Arm C) + `off_limits` `4/4` SHA-256 verification + full scale unit & cross-module integration tests exit `0`.

| Scale | Arm / Track | Workers | Wall-Clock | Build+Merge / Verifier | Speedup vs Single | Mod / 15m Sprint | Data-Plane Tool % *(excl. Verif. & Coord)* | Coord Tool % | Output Goodput | Out Tok / Mod | Cache Hit |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`S-2`** (2m) | **Arm A · Single Agent** | `1` | **`107.63s`** | `107.63s` / — | **`1.00×`** | **`16.73`** | `85.7%` | `14.3%` | `93.72%` | **`5,159`** | `75.05%` |
| **`S-2`** (2m) | **Arm B · Native `/swarm`** | `2` | `129.11s` | `129.11s` / — | `0.83×` | `13.94` | `58.6%` | `41.4%` | `73.46%` | `9,360` | `79.75%` |
| **`S-2`** (2m) | **Arm C · SuperSwarm (Parity)** | `3` | `178.07s` | `149.0s` / `29.0s` | `0.60×` | `10.11` (`12.08` bm) | **`87.2%`** | **`12.8%`** | `89.16%` | `16,788` | `82.39%` |
| **`M-6`** (6m) | **Arm A · Single Agent** | `1` | `267.81s` | `267.81s` / — | `1.00×` | `20.16` | **`92.0%`** | **`8.0%`** | `92.99%` | **`6,307`** | `71.81%` |
| **`M-6`** (6m) | **Arm B · Native `/swarm`** | `3` | **`261.03s`** | `261.03s` / — | **`1.03×`** | **`20.68`** | `58.9%` | `41.1%` | `84.55%` | `12,145` | `82.62%` |
| **`M-6`** (6m) | **Arm C · SuperSwarm (Parity)** | `4` | `290.67s` | **`266.0s`** / `25.0s` | `0.92×` | `18.59` (`20.29` bm) | `88.0%` | `12.0%` | **`93.55%`** | `15,428` | `80.52%` |
| **`L-12`** (12m) | **Arm A · Single Agent** | `1` | `393.83s` | `393.83s` / — | `1.00×` | `27.42` | **`93.5%`** | **`6.5%`** | `96.13%` | **`5,331`** | `68.95%` |
| **`L-12`** (12m) | **Arm B · Native `/swarm` (Shared Unguarded)** | `6` | **`280.99s`** | `280.99s` / — | **`1.40×`** *(no gate)* | **`38.43`** | `51.6%` | **`48.4%`** | `89.06%` | `11,860` | `86.38%` |
| **`L-12`** (12m) | **Arm C · SuperSwarm Guarded (`6w` Parity)** | `7` (`6c+1v`) | `364.18s` | `332.0s` / `32.0s` | **`1.08×`** | `29.66` (`32.54` bm) | **`89.9%`** | **`10.1%`** | **`96.45%`** | `17,546` | `81.71%` |
| **`L-12`** (12m) | **Arm C · SuperSwarm Berserk (`12w` Pipelined)** | `14` (`12c+2v`) | **`291.57s`** | **`237.2s`** coders / `29.0s` tail + merge | **`1.35×`** (`1.25×` vs `6w`) | **`37.03`** | `57.5%` *(coders `71.4%`)* | `42.5%` *(streaming verif.)* | **`93.81%`** | `18,056` | `75.47%` |

*All 10 controlled trials achieved `100%` Pass@1 (`112/112` tests on `L-12`), `0` merge conflicts, `0` repair rounds, and `4/4` `off_limits` SHA-256 intact.*

### 2.2 Inside the `L-12` Full-Firepower Berserk `12w` Trial (`arm_c_superswarm_berserk_12w`)

To test whether SuperSwarm's `6w` parity wall-clock (`364.18s`) was constrained by serial cold verification and 2-module-per-coder batching rather than governance itself, we ran a strictly fair, zero-fabrication **`12w` Berserk** trial (`12` isolated pre-built git worktrees + `12` parallel coders + `2` pipelined cold-start read-only verifiers + streaming `git merge --no-ff` + `4/4` `off_limits` SHA-256 gate + full `L-12` E2E integration) under the exact same `gemini-4-neon-xhigh` model lock:

- **Honest Stopwatch Breakdown (`291.57s` total, every setup step inside the clock):**
  - `worktree_prep`: **`0.657s`** (`12` isolated git worktrees `wt-mod-01..12` created from `main`)
  - `build` (`12` parallel coders): first coder (`mod_01`) ready at `82.16s`; **all `12/12` coders finished at `237.16s`** (**`43.8s` faster than unguarded Native `/swarm`'s `280.99s`**)
  - `pipelined_verify` (`2` cold-start read-only verifiers, `6` modules each): **`11/12`** modules verified & streamed to merge while the slowest coder was still finishing; all `12/12` verified by **`266.16s`** (`29.0s` residual tail after last coder)
  - `streaming_merge`: all `12/12` `git merge --no-ff` cleanly landed by **`291.33s`** (`0` merge conflicts; `668.52 ms` cumulative git merge compute)
  - `e2e_gate`: **`0.238s`** (`run_all.py --check-scale L-12`: `112/112` unit + `L-12` integration tests PASS in `72 ms`, `4/4` `off_limits` SHA-256 intact)
- **Measured Gains vs Honest Trade-Offs:**
  - Cuts SuperSwarm `6w` wall-clock by **`-72.61s` (`-19.9%`, `1.25×` faster)** and reaches **`1.35×` Single Agent** (`37.03` vs `27.42` mods/15m sprint) — within `+10.58s` (`0.96×`) of unguarded Native `/swarm` while keeping **12 isolated worktrees + 2 independent cold verifiers + 4/4 SHA-256 enforcement**.
  - Hits **`41,828.2 eff tok/min`** (**`4.46×` Single / `1.55×` Native / `1.25×` 6w**) with **`93.81%` Output Goodput** (`+4.75 pp` vs Native `89.06%`) and **`100.0%` zero-token sleep** (`22` `swarm_wait` parks, `0` polls/sleeps), at only **`+2.9%` extra output tokens/mod** (`18,056` vs `17,546` in `6w`).
  - **Honest trade-offs:** `Data-Plane Tool % = 57.5%` (`73/127`) / `Coord = 42.5%` (`54/127`) because the `2` streaming verifiers woke `5×` each to audit incoming modules immediately (coders alone averaged `71.4%` Data-Plane); prompt cache hit averaged **`75.47%`** across `14` short-lived cold-start workers.

**Why does `Arm B` pay `48.4%` coordination tax on `L-12` while `Arm C (6w)` holds `10.1%`?**
In shared-working-tree Native `/swarm`, `6` concurrent workers spend `60` of `124` tool calls coordinating on the shared board to avoid overwriting each other. Isolating each slice into a `git worktree` with a frozen `CONTRACT.md` eliminates contention — lifting Data-Plane Tool % to **`89.9%`** (`-38.3 pp` coord tax vs Native) and reaching **`96.45%` Output Goodput** (highest of all arms). On `L-12`, the `17,546` (`6w`) / `18,056` (`12w`) out tok/mod footprint reflects isolated per-slice context + independent cold verification rather than shared-tree shortcuts (`11,860` Native, `5,331` Single).

### 2.3 Dimension 2 Conflict Stress Test (`s5`, 6 Concurrent Workers on `mod_07..mod_12`)

- **Unguarded Shared Tree (`6` workers):** `710.08s` wall-clock (`1` worker hit a transient API stream EOF retry and finished at `686s`), `57/57` tests Pass@1, `0` collisions, `0` `src/core/*` edits (core docstrings explicitly noted `OFF-LIMITS`), `76.2%` Data-Plane Tool % (`23.8%` coordination).
- **SuperSwarm Guarded (`6` isolated worktrees + SHA-256 gate + adversarial cold-start verifier):** **`380.73s`** build+merge (**`1.87×` faster build+merge**), `0` merge conflicts, `4/4` `off_limits` SHA-256 verified intact, **`83.2%` Data-Plane Tool % (`+7.0 pp`)**. The optional cold-start `verifier-stress` ran `57/57` unit+core tests, `4/4` SHA checks, 6-module CLI/registry E2E pipelines, AST forbidden-import checks, and 300-trial adversarial fuzzing (`583.13s`, `0` bugs caught, `963.86s` total incl. deep fuzzing).

---

## 3. Dimension 3 — Rework Convergence (`context-pack`) & Fault Resilience

![Dim 3A Rework A/B, Dim 3B 30/30 Fault Resilience, and Dim 4 SSOT Audit](../../docs/screens/bench-03-rework-resilience-goodput.png)

### 3.1 Dimension 3A: `context-pack` OFF vs ON (`5 / 5` `rework-fixture` Cases)

All 10 trials ran on fresh cold-start `gemini-4-neon-xhigh` workers with zero cross-arm leakage verified (`0` Wave-2 `read_board` calls, `0` out-of-dir reads, all helper & test SHA-256 hashes intact).

| Metric (Mean Across 5 Cases) | `context-pack` OFF (Baseline) | `context-pack` ON (SuperSwarm) | Measured Delta |
| :--- | :---: | :---: | :---: |
| **Pass@1 / Final Pass** | `5/5 (100%)` | `5/5 (100%)` | `0.0 pp` *(compact 2-file repos)* |
| **Dead-End Repeat Rate** | `0/5 (0%)` | `0/5 (0%)` | `0.0 pp` *(model defensively inspected helpers)* |
| **Inspect `[STALE]` Helper First (Drift Caught)** | `0/5 (0%)` | **`5/5 (100%)`** | **`+100.0 pp`** (`100%` stale SHA recall in `205–439 ms`) |
| **Pre-Edit Failing `unittest` Runs** | `5/5` | **`0/5`** | **Eliminated (`-100%`)** |
| **Pre-First-Edit Tool Calls** | `4.20` | **`3.00`** | **`-28.6%`** *(clears SuperSwarm `25%` kill-switch)* |
| **Total Tool Calls** | `9.80` | **`7.60`** | **`-22.4%`** |
| **Output / Reasoning Tokens** | `5,682.0` | **`4,524.4`** | **`-20.4%`** |
| **Total Context Processed (`in + cache`)** | `211,782.4` | **`186,802.6`** | **`-11.8%`** |
| **Wall-Clock Latency (Worker Done)** | `53.09s` | **`44.66s`** | **`-15.9%`** (`-14.4%` net incl. `0.78s` CLI overhead; faster on `4/5` cases) |

| Case | Drifted Helper | OFF Wall-Clock | ON Wall-Clock | OFF→ON Pre-Edit Tools | OFF→ON Output Tokens |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `case_01_currency_rounding` | `repo/money.py` | `45.49s` | **`39.26s`** | `4 → 3` | `5,973 → 4,327` |
| `case_02_retry_backoff` | `repo/clock_utils.py` | **`33.49s`** | `40.26s` | `4 → 3` | `3,699 → 4,120` |
| `case_03_rbac_inheritance` | `repo/role_store.py` | `57.49s` | **`35.26s`** | `4 → 3` | `4,670 → 3,459` |
| `case_04_stream_chunker` | `repo/codec.py` | `63.49s` | **`46.26s`** | `4 → 3` | `6,883 → 4,842` |
| `case_05_query_planner` | `repo/catalog.py` | `65.49s` | **`62.26s`** | `5 → 3` | `7,185 → 5,874` |

*(Honest disclosure: in `case_01` ON, a single-turn server prompt-cache miss raised raw uncached `input_tokens` for ON mean to `56,764` vs `50,951` OFF, while total context processed still dropped `-11.8%`.)*

### 3.2 Dimension 3B: Deterministic Fault-Injection Resilience (`30 / 30 = 100.0%`)

3-Way Guardrail Availability: **Single Agent `0/6`** · **Native `/swarm` `0/6` (no automated SHA / breaker / 429 routing)** · **SuperSwarm `6/6` (`30/30` trials PASS)**.

| Fault ID | Injected Fault Scenario | Mechanism Tested | Pass Rate | Median / P95 Latency | Verified Receipt |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `F1` | 429 Quota Wall → Execution Worker Auto Hot-Swap | `fallback_policy.py decide --role worker` | **`5/5 (100%)`** | `206.6 ms` / `372.2 ms` | `action=hot_swap_worker`, `target_model=gemini-4-neon-xhigh` |
| `F2` | 429 Quota Wall → Locked Benchmark Subject Refuses Substitution | `fallback_policy.py decide --role benchmark_subject` | **`5/5 (100%)`** | `163.6 ms` / `593.9 ms` | `action=halt_blocked`, `substituted=False` |
| `F3` | Off-Limits Core File 1-Byte Tamper → Reject-on-Fail | `swarm_fleet.py validate` | **`5/5 (100%)`** | `714.1 ms` / `1,120.8 ms` | `exit_code=1`, `verdict=FAIL`, `tampered_detected=1` |
| `F4` | Infinite Rework Loop (`R4 > max_rounds=3`) → Circuit Breaker | `swarm_fleet.py rework --max-rounds 3` | **`5/5 (100%)`** | `522.9 ms` / `684.0 ms` | `exit_code=2`, `circuit_breaker_tripped=True`, `⚠️` starred |
| `F5` | Stale Handoff SHA Drift + Dead Ends + Secret Redaction | `swarm_fleet.py context-pack --max-chars 6000` | **`5/5 (100%)`** | `784.3 ms` / `1,456.0 ms` | `stale=1`, `dead_ends=1`, `629 <= 6000` chars, redacted |
| `F6` | Parent `auto-heal` Dual Routing (Exec Hot-Relay vs Bench De-Warn) | `swarm_fleet.py auto-heal --offline --dry-run` | **`5/5 (100%)`** | `493.8 ms` / `603.1 ms` | `exec=hot_relayed_to_neon`, `bench=queued_for_quota_reset_dewarned` |

---

## 4. Dimension 4 — Quota-to-Deliverable Goodput (Full SSOT Audit Appendix, `n = 108`)

Measured across **108 completed local Antigravity sessions** (100% raw SSOT retained verbatim; bit-for-bit reproducible from [`logs/dim4_corpus_metrics.jsonl`](logs/dim4_corpus_metrics.jsonl) via [`goodput_analyzer.py`](goodput_analyzer.py)). Fleets use full continuous campaign wall-clock and **include** meta-coordinator + meta-worker overhead; Solo and Native Swarms use active capped-gap duration so overnight pauses never inflate Fleet speedup.

> **Baseline Scope Note (Why Heterogeneous Production Ratios Differ From Same-Task Dim 1):**
> The `n = 108` corpus captures **heterogeneous real production workloads** with asymmetric safety baselines, NOT identical prompts. Single Agent (`n = 46`) reflects linear single-thread tasks running with **`0/6`** automated isolation/verification guardrails; SuperSwarm Fleet (`n = 11`, spanning **`51.2%–76.8%`** Data-Plane Tool % across individual campaigns [`51.19%–76.77%`]) averages **`~38.8` agents/campaign** (`373` slice + **`54` dedicated meta monitor/verifier seats**, `12.65%` of total seats) executing large multi-session campaigns under full worktree/SHA/cold-verifier governance. When workload and model are held strictly constant in **Dim 1 `L-12`**, SuperSwarm achieves **`89.9%` Data-Plane Tool %** (`-38.3 pp` coordination tax vs Native) and **`96.45%` Output Goodput** (highest of all arms).

| Cohort | Runs (`n`) | Total Workers (+Meta) | Median Output Goodput (Anti-Fluff Audit) | Median Data-Plane Tool % *(excl. Verification & Coord)* | Median Board Chatter | Pooled Zero-Token Sleep | `#seq` Cite (Normal) | `@all` Spam | `[stall]` Rate | Pooled Cache Hit | Per-Coord Cache Hit | Median Net Burst (`eff_tok/min`) | Median Prod Calls/min |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Single Agent (Solo)** | `46` | `46` | **`93.53%`** | **`77.03%`** | **`0.00%`** | `75.61%` (`18` shell sleeps) | N/A | N/A | N/A | `92.28%` | `92.69%` *(med)* | `2,997.4` (`1.00×`) | `3.48` (`1.00×`) |
| **Native `/swarm`** | `51` | `875` | `83.99%` | `55.59%` | `13.86%` | `78.39%` (`144` shell sleeps) | `48.54%` | `0.34%` | `6.44%` | `93.15%` | `89.97%` | `8,128.0` (`2.71×`) | `9.20` (`2.64×`) |
| **SuperSwarm Fleet** | `11` | `373 (+54)` | **`84.33%`** | **`59.22%`** *(range `51.2%–76.8%`)* | `14.89%` | **`84.48%`** (`2` shell sleeps) | **`50.92%`** | **`0.10%`** | **`2.41%`** | **`93.81%`** | `88.58%` (`-4.11 pp`) | **`27,185.6` (`9.07×` / `3.34×`)** | **`21.96` (`6.31×` / `2.39×`)** |

**Controlled Benchmark Fleet Slice Telemetry (`s1`–`s5` incl. slice coordinator + monitor):**
- `s3-arm-superswarm` (`15` workers): **`91.20%`** Goodput · **`71.36%`** Data-Plane Tool % · **`97.50%`** zero-token sleep · `86.65%` cache hit.
- `s2-arm-native` (`12` workers): `83.03%` Goodput · `47.30%` Data-Plane Tool % (`-24.06 pp` vs `s3`) · `84.91%` zero-token sleep · `88.00%` cache hit (`+1.35 pp` vs `s3`).

---

## 5. Practical Decision Matrix — When to Use Each Mode

| Mode | Choose When... | Avoid When... | Verified Empirical Profile |
| :--- | :--- | :--- | :--- |
| **Single Agent** | Small fixes (`1–3` files / `S-2`), strict token budgets, or serial exploration | Large multi-module sprints or expiring subscription quota windows | Fastest on `S-2` (`107.63s`), lowest tokens/mod (`5,159–6,307`), highest linear-task Goodput (`93.53%`), `0/6` automated guardrails. |
| **Native `/swarm`** | Medium single-repo sprints (`3–6` loosely coupled files) inside one conversation | Multi-repo / large `12+`-module builds where shared-tree coordination churn explodes | Fast raw unguarded speed (`280.99s` on `L-12`), but pays **`48.4%`** coord tool tax and `0/6` SHA/merge/auto-heal gates. |
| **SuperSwarm (`6w` Guarded / `12w` Berserk `+++ sss`)** | Large multi-module/multi-repo projects (`≥4–12+` modules), high-conflict merges needing `off_limits` SHA + cold verification, OR **burning expiring subscription quota efficiently** | Tiny `1–3` simple independent files (startup + verifier overhead slows `S-2` to `0.60×`) | **`9.07×` Solo (`3.34×` Native)** net burst (`27,186 eff tok/min`), **`L-12` Berserk `12w` `291.57s` (`1.35×` Solo / `237.2s` coders / `41.8k eff tok/m`)**, **`-38.3 pp`** `L-12` coord tax (`6w`), **`1.87×`** conflict stress, **`-28.6%`** rework exploration (`5/5` drift caught), **`30/30`** guardrails. |

---

## 6. Reproduction Commands

```bash
# 1. Verify all public fixtures & privacy hygiene
python3 benchmarks/superswarm-bench-v1/run_all.py --verify-fixtures

# 2. Replay Dimension 4 corpus summaries bit-for-bit from sanitized JSONL
python3 benchmarks/superswarm-bench-v1/goodput_analyzer.py \
  --input-jsonl benchmarks/superswarm-bench-v1/logs/dim4_corpus_metrics.jsonl

# 3. Audit zero privacy leaks across results/, logs/, and prompts/
python3 benchmarks/superswarm-bench-v1/ab_harness.py audit-leaks

# 4. Run the full benchmark + SuperSwarm test suites
python3 -m unittest discover -s benchmarks/superswarm-bench-v1/tests -v
python3 -m unittest discover -s tests -v
```
