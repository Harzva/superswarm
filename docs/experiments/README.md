# SuperSwarm SSS v2 — Real Experiment Logs (2026-12-26 – 2026-12-27)

All logs below are sanitized, real multi-session `/superswarm` fleet receipts from 2026-12-26 and 2026-12-27. Local file paths and unrelated workspace items have been stripped; **failure verdicts and real rework rounds are preserved verbatim**.

| Wave | Campaign | Log | Slices | Child Workers | Board Msgs | Screenshots | Max Round | Layer-3 Verdict | Highlight |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `MA-Top8` | [2026-12-26-ma-top8.md](2026-12-26-ma-top8.md) | 4 | 18 | 52 | 26 | **R2** | **PASS (4/4)** | `radar` ran real Channel B `handoff-spawn` **R1→R2** rework (19→23 models, 9/9 tests PASS) |
| 2 | `MA-v2.0` | [2026-12-26-ma-v2.0.md](2026-12-26-ma-v2.0.md) | 6 | 27 | 81 | 25 | R1 | **PASS (6/6)** | `0` rework, `0` off_limits tampers, Plan B auto-archived (`+0` clutter) |
| 3 | `MA-v2.1` | [2026-12-26-ma-v2.1.md](2026-12-26-ma-v2.1.md) | 5 | 19 (+19 meta) | 56 | 41 | R1 | **FAIL (honest)** | SHA-256 baseline caught mid-flight edit to `benchmark_suite.v1.json`; `m5` test fail preserved |
| 4 | `MA-M0-M4` | [2026-12-26-ma-m0-m4-live.md](2026-12-26-ma-m0-m4-live.md) | 6 | *In flight* | *Live* | *Live* | R1 | *Running* | First live fleet displaying the permanent **`⚡ 🐝 🏁`** emblem |
| 5 | `AgentOS-SpiderKB` | [2026-12-27-fleet-81-workers-live.md](2026-12-27-fleet-81-workers-live.md) | 6 | **74** (+7 meta = **81**) | **95** *(live)* | *Showcase* | R1 | *Running* | **`+++ sss` 81-worker / 88-node peak live fleet**, `129+` directed collaboration edges, live `quota-guard` hot-swap + full sanitized telemetry bundle in [`examples/fleet-agentos-spider-kb-81w/`](../../examples/fleet-agentos-spider-kb-81w/) |
| 6 | `SuperSwarm-Bench v1` | [2026-12-27-benchmark-v1.md](2026-12-27-benchmark-v1.md) | 5 | **57** | **116** *(slices)* | **3 charts** | R1 | **PASS (5/5)** | **4-Dim 3-Way Benchmark (`gemini-4-neon-xhigh`)**: `S-2`/`M-6`/`L-12` crossover (`-38.3 pp` coord tax vs Native), `context-pack` (`-28.6%` pre-edit tools), `30/30` fault resilience, **`9.07x` Solo (`3.34x` Native)** burst Goodput (`n=108`) — full open-source suite in [`benchmarks/superswarm-bench-v1/`](../../benchmarks/superswarm-bench-v1/) |

- **Completed Totals (Waves 1–3 + Wave 6):** `20` child slices · `121` child sub-agents (+`19` recorded meta sub-agents) · **`92`** visual proof screenshots + **`3`** publication benchmark charts · **`+0`** net sidebar clutter after Plan B archival.
- **Peak Live Concurrency (Wave 5):** `6` parallel child sessions · **`81` real workers** (`74` child + `7` meta / `88` total nodes) · `129` unique directed collaboration edges (`310` weighted mentions across `s1`–`s6`) · reproducible zero-leak bundle in [`examples/fleet-agentos-spider-kb-81w/`](../../examples/fleet-agentos-spider-kb-81w/).
- **Open-Source Benchmark Suite (Wave 6):** [`benchmarks/superswarm-bench-v1/REPORT.md`](../../benchmarks/superswarm-bench-v1/REPORT.md) (complete fixtures, prompts, sanitized logs, `n=108` Goodput corpus, and `9/9` suite tests).
- **Machine-Readable Summary:** [`experiments-summary.json`](experiments-summary.json)

> **Why publish a FAIL log (`MA-v2.1`)?** Because a real orchestration ledger proves its guardrails by what it *catches*, not by hiding red gates. Every single slice in `MA-v2.1` kept `files_exist: PASS` and `ui_kb: PASS`, while `boundary_clean` flagged the exact SHA-256 drift on a shared benchmark file.
