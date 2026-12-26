# SuperSwarm SSS v2 Empirical Benchmark Log — `SuperSwarm-Bench v1` (Wave 6 + `L-12` Berserk 12w)

- **Fleet ID:** `superswarm-bench-v1-20261227` (`fleet-superswarm-bench-v1-20261227`)
- **Benchmark Suite:** [`benchmarks/superswarm-bench-v1/`](../../benchmarks/superswarm-bench-v1/) (100% open-source fixtures, prompts, sanitized logs, JSON results, and tests)
- **Full Benchmark Report:** [`benchmarks/superswarm-bench-v1/REPORT.md`](../../benchmarks/superswarm-bench-v1/REPORT.md)
- **Model Parity:** `100%` pinned to **`gemini-4-neon-xhigh`** across all 5 child sessions (`57` child workers) + `L-12` Full-Firepower Berserk `12w` bonus trial (`14` workers: `12` coders + `2` pipelined verifiers) — zero mixed models, zero fabricated numbers
- **Layer-3 Verdict:** **`PASS (5 / 5 slices)`** · **`5 / 5`** auto-archived to `📦` via Plan B (`+0` net sidebar clutter)
- **Production Corpus Scope (Dim 4):** `n = 108` real completed Antigravity runs (`46` Solo, `51` Native `/swarm`, `11` SuperSwarm Fleets [`~38.8` avg agents incl. `54` dedicated monitor/verifier seats])

---

## 1. Visual Summary Charts (All 4 Controlled Tracks & `n=108` SSOT Audit)

![SuperSwarm-Bench v1 4-Dimension Empirical Overview](../screens/bench-01-4dim-overview.png)

| 3-Scale Crossover (`S-2` / `M-6` / `L-12` + `12w` Berserk) & Coord Tax | Dim 3A Rework + Dim 3B `30/30` Guardrails + `n=108` SSOT Audit |
| :---: | :---: |
| ![3-Scale speedup crossover, Berserk 12w pipelining, and coordination tax split](../screens/bench-02-speedup-crossover.png) | ![Dim 3A rework convergence, Dim 3B 30/30 fault resilience, and Dim 4 SSOT audit](../screens/bench-03-rework-resilience-goodput.png) |

---

## 2. Campaign Execution Matrix (`5 / 5` Slices PASS + `L-12` Berserk `12w` Bonus Trial)

| Slice / Trial | Benchmark Scope | Workers | Layer-3 Validate | Archive State | Key Verified Output |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `s1-arm-single` | Arm A · Single Agent (`S-2` / `M-6` / `L-12`) | `4` | **PASS** | `📦 archived` | `107.63s` / `267.81s` / `393.83s` (`100%` Pass@1, `5,159–6,307` out tok/mod) |
| `s2-arm-native` | Arm B · Native `/swarm` shared tree (`S-2` / `M-6` / `L-12`) | `12` | **PASS** | `📦 archived` | `129.11s` / `261.03s` / `280.99s` (`100%` Pass@1, **`48.4%`** coord tax on `L-12`) |
| `s3-arm-superswarm` | Arm C · SuperSwarm `6w` parity worktrees + SHA + cold verifier | `15` | **PASS** | `📦 archived` | `178.07s` / `290.67s` / `364.18s` (`1.08×` vs Single on `L-12`, **`89.9%`** Data-Plane / **`10.1%`** coord, **`96.5%`** GP) |
| `l12-berserk-12w` | Arm C · SuperSwarm Berserk `12w` (`12` pre-built worktrees + `2` pipelined cold verifiers) | `14` (`12c+2v`) | **PASS** (`112/112`, `4/4` SHA) | Ephemeral helpers cleaned | **`291.57s`** (**`1.35×`** Solo / **`-19.9%`** vs `6w`), `12` coders done **`237.16s`**, **`41,828 eff tok/m`**, **`93.8%`** GP, `100%` sleep |
| `s4-dim3-rework-resilience` | Dim 3A (`context-pack` OFF vs ON, 5 cases) + Dim 3B (30 fault trials) | `12` | **PASS** | `📦 archived` | **`5/5` Inspect `[STALE]` Helper First (Drift Caught)**, **`-28.6%`** pre-edit tools, **`-20.4%`** tokens, **`-15.9%`** latency, **`30/30`** faults |
| `s5-dim2-conflict-stress` | Dim 2 6-worker stress (`mod_07..12`): Unguarded vs Guarded | `14` | **PASS** | `📦 archived` | Build+merge **`380.73s` (`1.87×`)** vs `710.08s`, `0` conflicts, `4/4` SHA intact, `+7.0 pp` Data-Plane tools |

---

## 3. Headline Scorecard — 4 Real Wins + `L-12` Berserk `12w`

| Pillar / Dimension | Metric | Single Agent | Native `/swarm` (Shared Tree) | SuperSwarm (`6w` Guarded / `12w` Berserk) |
| :--- | :--- | :---: | :---: | :---: |
| **Dim 4 · Net Burst (`n=108`)** | Median effective output (`eff_tok/min`) & prod calls/min | `2,997` (`1.00×`) · `3.48/m` | `8,128` (`2.71×`) · `9.20/m` | **`27,186` (`9.07×` Solo / `3.34×` Native)** · **`21.96/m` (`6.31×`)**<br>*Anti-fluff audit: already strips chatter/retries via `GP = 84.3%` (`L-12` `96.5%`/`93.8%`)* |
| **Dim 1 · `L-12` (4 Tracks)** | 12-module E2E wall-clock (`112/112` tests) | `393.83s` (`1.00×`, `1w`) | **`280.99s`** (`1.40×`, `6w` unguarded) | **`6w` Guarded:** `364.18s` (`1.08×`, `332s` + `32s` ver)<br>**`12w` Berserk:** **`291.57s` (`1.35×` Solo / `1.25×` vs `6w`)** (`0.66s` prep + `237.2s` coders + `29s` ver tail + merge + `0.24s` E2E) |
| **Dim 1 · Crossover (`S-2`/`M-6`)** | Small & medium scale E2E wall-clock | **`107.63s`** / `267.81s` | `129.11s` / **`261.03s`** | `178.07s` (`0.60×`, use Single!) / `290.67s` (`266s` build + `25s` ver) |
| **Dim 2 · `L-12` Coord Tax** | Controlled `L-12` Data-Plane Tool % / Coord Tax / Goodput | `93.5%` / `6.5%` / `96.1%` | `51.6%` / **`48.4%`** / `89.1%` | **`6w`:** **`89.9%` / `10.1%` (`-38.3 pp`)** / **`96.5%`**<br>**`12w`:** `57.5%` (`71.4%` coders) / `42.5%` (streaming verif.) / **`93.8%`** (`41.8k eff tok/m`) |
| **Dim 2 · Conflict Stress (`6w`)** | Concurrent 6-worker build+merge (`mod_07..12`) | N/A | `710.08s` (`76.2%` Data-Plane) | **`380.73s` (`1.87×`)**, `0` conflicts, `4/4` SHA, **`83.2%`** Data-Plane *(+`583.1s` optional fuzz)* |
| **Dim 3A · Rework (`5` cases)** | `context-pack` Drift Catch · Pre-Edit · Tokens · Latency | `0/5` · `4.20` · `5,682` · `53.09s` *(OFF)* | `0/5` · `5/5` pre-edit fails *(OFF)* | **`5/5 (100%)` Inspect `[STALE]` Helper First (Drift Caught)** · **`3.00 (-28.6%)`** · **`4,524 (-20.4%)`** · **`44.66s (-15.9%)`** |
| **Dim 3B · Fault Guardrails** | Injected fault survival/detection (`6 × 5` trials) | `0/6` automated gates | `0/6` SHA / breaker / 429 routing | **`30 / 30 (100.0%)`** (`163.6–784.3 ms` median) |
| **Dim 4 · Sleep & Hygiene** | Zero-Token Sleep / Shell Sleeps / `@all` / `[stall]` | `75.6%` (`18`) / N/A / N/A | `78.4%` (`144`) / `0.34%` / `6.44%` | **`84.5%` (`2` sleeps)** / **`0.10%`** / **`2.41%`** · Pooled Cache **`93.81%`** |

### Full Dim 4 SSOT Audit Appendix (`n = 108` Real Production Runs)

> **Baseline Scope Note:** Dim 4 records heterogeneous production workloads, not identical prompts. SuperSwarm (`n = 11`, averaging `~38.8` agents/campaign incl. `54` dedicated meta monitor/verifier seats = `12.65%` of `427` total seats; per-campaign Data-Plane Tool % spanning `51.2%–76.8%`) carries full worktree/SHA/cold-verifier governance, whereas Single Agent (`n = 46`) reflects linear single-thread tasks with `0/6` automated guardrails.

| Cohort | Runs (`n`) | Workers (+Meta) | Median Output Goodput | Data-Plane Tool % *(excl. Verification & Coord)* | Board Chatter | Per-Coord Cache Hit | Honest Cost Disclosures |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Single Agent (Solo)** | `46` | `46` | `93.53%` | `77.03%` | `0.00%` | `92.69%` | Baseline (`5,331` `L-12` out tok/mod; `1.00×` burst) |
| **Native `/swarm`** | `51` | `875` | `83.99%` | `55.59%` | `13.86%` | `89.97%` | `48.4%` `L-12` coord tax; `144` shell sleeps; `11,860` out/mod |
| **SuperSwarm Fleet** | `11` | `373 (+54)` | `84.33%` *(L-12 `96.45%` / `93.81%`)* | `59.22%` *(range `51.2%–76.8%`; L-12 `89.9%`)* | `14.89%` | `88.58%` (**`-4.11 pp`**) | Cold-start coord cache `-4.11 pp` (pooled `93.81%`); `L-12` `17,546` (`6w`) / `18,056` (`12w`) out/mod (`75.5%` cache across `14w` Berserk) |

---

## 4. Open-Sourced Evidence & Reproducibility Links

- **Full Report:** [`benchmarks/superswarm-bench-v1/REPORT.md`](../../benchmarks/superswarm-bench-v1/REPORT.md)
- **Public Fixtures & Scales:** [`benchmarks/superswarm-bench-v1/fixture-repo/`](../../benchmarks/superswarm-bench-v1/fixture-repo/) · [`rework-fixture/`](../../benchmarks/superswarm-bench-v1/rework-fixture/)
- **Exact Prompts:** [`benchmarks/superswarm-bench-v1/prompts/`](../../benchmarks/superswarm-bench-v1/prompts/)
- **Sanitized Run Logs:** [`benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md`](../../benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md) · [`dim1_dim2_trials.jsonl`](../../benchmarks/superswarm-bench-v1/logs/dim1_dim2_trials.jsonl) · [`dim4_corpus_summary.md`](../../benchmarks/superswarm-bench-v1/logs/dim4_corpus_summary.md)
- **Canonical JSON Receipts:** [`dim1_dim2_ab_results.json`](../../benchmarks/superswarm-bench-v1/results/dim1_dim2_ab_results.json) · [`dim3_rework_resilience.json`](../../benchmarks/superswarm-bench-v1/results/dim3_rework_resilience.json) · [`dim4_goodput_corpus.json`](../../benchmarks/superswarm-bench-v1/results/dim4_goodput_corpus.json)
- **Verification Suites:** `run_all.py --verify-fixtures` PASS · `benchmarks/superswarm-bench-v1/tests` **`9/9 PASS`** · zero-leak audit **`0` leaks**.
