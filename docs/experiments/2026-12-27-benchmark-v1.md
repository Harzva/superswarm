# SuperSwarm SSS v2 Empirical Benchmark Log — `SuperSwarm-Bench v1` (Wave 6)

- **Fleet ID:** `superswarm-bench-v1-20261227` (`fleet-superswarm-bench-v1-20261227`)
- **Benchmark Suite:** [`benchmarks/superswarm-bench-v1/`](../../benchmarks/superswarm-bench-v1/) (100% open-source fixtures, prompts, sanitized logs, JSON results, and tests)
- **Full Benchmark Report:** [`benchmarks/superswarm-bench-v1/REPORT.md`](../../benchmarks/superswarm-bench-v1/REPORT.md)
- **Model Parity:** `100%` pinned to **`gemini-4-neon-xhigh`** across all 5 child sessions (`57` child workers, zero mixed models, zero fabricated numbers)
- **Layer-3 Verdict:** **`PASS (5 / 5 slices)`** · **`5 / 5`** auto-archived to `📦` via Plan B (`+0` net sidebar clutter)
- **Production Corpus Scope (Dim 4):** `n = 108` real completed Antigravity runs (`46` Solo, `51` Native `/swarm`, `11` SuperSwarm Fleets)

---

## 1. Visual Summary Charts (All 3 Tracks Compared Side-by-Side)

![SuperSwarm-Bench v1 4-Dimension Empirical Overview](../screens/bench-01-4dim-overview.png)

| 3-Scale Crossover (`S-2` / `M-6` / `L-12`) & Tool Efficiency | Dim 3A Rework + Dim 3B Resilience + Dim 4 Burst Goodput |
| :---: | :---: |
| ![3-Scale speedup crossover and productive vs coordination tool split](../screens/bench-02-speedup-crossover.png) | ![Dim 3A rework convergence, Dim 3B 30/30 fault resilience, and Dim 4 goodput](../screens/bench-03-rework-resilience-goodput.png) |

---

## 2. Campaign Execution Matrix (`5 / 5` Slices PASS & Auto-Archived)

| Slice | Benchmark Scope | Workers | Layer-3 Validate | Archive State | Key Verified Output |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `s1-arm-single` | Arm A · Single Agent (`S-2` / `M-6` / `L-12`) | `4` | **PASS** | `📦 archived` | `107.63s` / `267.81s` / `393.83s` (`100%` Pass@1, `5,159–6,307` out tok/mod) |
| `s2-arm-native` | Arm B · Native `/swarm` shared tree (`S-2` / `M-6` / `L-12`) | `12` | **PASS** | `📦 archived` | `129.11s` / `261.03s` / `280.99s` (`100%` Pass@1, `48.4%` coord tax on `L-12`) |
| `s3-arm-superswarm` | Arm C · SuperSwarm worktrees + SHA + cold verifier (`S-2` / `M-6` / `L-12`) | `15` | **PASS** | `📦 archived` | `178.07s` / `290.67s` / `364.18s` (`1.08x` vs Single on `L-12`, **`89.9%` prod / `10.1%` coord**) |
| `s4-dim3-rework-resilience` | Dim 3A (`context-pack` OFF vs ON, 5 cases) + Dim 3B (30 fault trials) | `12` | **PASS** | `📦 archived` | **`5/5` stale-first**, **`-28.6%`** pre-edit tools, **`-20.4%`** tokens, **`-15.9%`** latency, **`30/30`** faults |
| `s5-dim2-conflict-stress` | Dim 2 6-worker stress (`mod_07..12`): Unguarded vs Guarded | `14` | **PASS** | `📦 archived` | Build+merge **`380.73s` (`1.87x`)** vs `710.08s`, `0` conflicts, `4/4` SHA intact, `+7.0 pp` prod tools |

---

## 3. Headline 3-Way Scorecard (`Single Agent` | `Native /swarm` | `SuperSwarm`)

| Dimension | Metric | Single Agent | Native `/swarm` | SuperSwarm (`+++ sss`) |
| :--- | :--- | :---: | :---: | :---: |
| **Dim 1 · Crossover** | `S-2` / `M-6` / `L-12` E2E wall-clock | **`107.63s`** / `267.81s` / `393.83s` | `129.11s` / **`261.03s`** / **`280.99s`** | `178.07s` / `290.67s` / **`364.18s`** (`1.08x` vs Single) |
| **Dim 2 · Efficiency** | `L-12` Productive vs Coord Tool Share | `93.5%` / `6.5%` | `51.6%` / `48.4%` | **`89.9%` / `10.1%`** (**`-38.3 pp`** coord tax vs Native) |
| **Dim 2 · Integrity** | `L-12` Pass@1 · Clean Merge · `off_limits` SHA | `100%` · `0` · `4/4` | `100%` · `0` · `4/4` (unguarded) | **`100%` · `0` · `4/4` + cold verifier** |
| **Dim 3A · Rework** | `context-pack` Pre-Edit Tools · Tokens · Latency | `4.20` · `5,682` · `53.09s` *(OFF)* | `0/5` stale-first *(OFF)* | **`3.00 (-28.6%)`** · **`4,524 (-20.4%)`** · **`44.66s (-15.9%)`** · **`5/5` stale-first** |
| **Dim 3B · Resilience** | Injected Fault Survival / Detection (`6 × 5`) | No built-in gate / breaker | `monitor` only | **`30 / 30 (100.0%)`** (`163.6–784.3 ms` median) |
| **Dim 4 · Corpus (`n=108`)** | Median Output Goodput / Prod Tool Share | **`93.53%`** / **`77.03%`** | `83.99%` / `55.59%` | **`84.33%`** / **`59.22%`** (`96.45%` / `89.9%` in `L-12`) |
| **Dim 4 · Burst (`n=108`)** | Median Effective Output (`eff_tok/min`) | `2,997` (`1.00x`) | `8,128` (`2.71x`) | **`27,186`** (**`9.07x` Solo / `3.34x` Native**) |
| **Dim 4 · Sleep & Noise** | Zero-Token Sleep Cov. / `@all` Spam / `[stall]` | `75.6%` (`18` sleeps) / N/A / N/A | `78.4%` (`144` sleeps) / `0.34%` / `6.44%` | **`84.5%`** (`2` sleeps) / **`0.10%`** / **`2.41%`** |
| **Honest Costs** | Cold-Start Coord Cache Tax / `L-12` Tok/Mod | Baseline (`92.69%` / `5,331`) | `89.97%` / `11,860` (`2.22x`) | `88.58%` (**`-4.11 pp`**) / `17,546` (**`3.29x`** incl. verifier) |

---

## 4. Open-Sourced Evidence & Reproducibility Links

- **Full Report:** [`benchmarks/superswarm-bench-v1/REPORT.md`](../../benchmarks/superswarm-bench-v1/REPORT.md)
- **Public Fixtures & Scales:** [`benchmarks/superswarm-bench-v1/fixture-repo/`](../../benchmarks/superswarm-bench-v1/fixture-repo/) · [`rework-fixture/`](../../benchmarks/superswarm-bench-v1/rework-fixture/)
- **Exact Prompts:** [`benchmarks/superswarm-bench-v1/prompts/`](../../benchmarks/superswarm-bench-v1/prompts/)
- **Sanitized Run Logs:** [`benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md`](../../benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md) · [`dim4_corpus_summary.md`](../../benchmarks/superswarm-bench-v1/logs/dim4_corpus_summary.md)
- **Canonical JSON Receipts:** [`dim1_dim2_ab_results.json`](../../benchmarks/superswarm-bench-v1/results/dim1_dim2_ab_results.json) · [`dim3_rework_resilience.json`](../../benchmarks/superswarm-bench-v1/results/dim3_rework_resilience.json) · [`dim4_goodput_corpus.json`](../../benchmarks/superswarm-bench-v1/results/dim4_goodput_corpus.json)
- **Verification Suites:** `run_all.py --verify-fixtures` PASS · `benchmarks/superswarm-bench-v1/tests` **`9/9 PASS`** · repo `tests/` **`17/17 PASS`** · zero-leak audit **`0` leaks**.
