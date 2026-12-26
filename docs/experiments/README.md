# SuperSwarm SSS v2 — Real Experiment Logs (2026-12-26)

All logs below are sanitized, real multi-session `/superswarm` fleet receipts from 2026-12-26. Local file paths and unrelated workspace items have been stripped; **failure verdicts and real rework rounds are preserved verbatim**.

| Wave | Campaign | Log | Slices | Child Workers | Board Msgs | Screenshots | Max Round | Layer-3 Verdict | Highlight |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `MA-Top8` | [2026-12-26-ma-top8.md](2026-12-26-ma-top8.md) | 4 | 18 | 52 | 26 | **R2** | **PASS (4/4)** | `radar` ran real Channel B `handoff-spawn` **R1→R2** rework (19→23 models, 9/9 tests PASS) |
| 2 | `MA-v2.0` | [2026-12-26-ma-v2.0.md](2026-12-26-ma-v2.0.md) | 6 | 27 | 81 | 25 | R1 | **PASS (6/6)** | `0` rework, `0` off_limits tampers, Plan B auto-archived (`+0` clutter) |
| 3 | `MA-v2.1` | [2026-12-26-ma-v2.1.md](2026-12-26-ma-v2.1.md) | 5 | 19 (+19 meta) | 56 | 41 | R1 | **FAIL (honest)** | SHA-256 baseline caught mid-flight edit to `benchmark_suite.v1.json`; `m5` test fail preserved |
| 4 | `MA-M0-M4` | [2026-12-26-ma-m0-m4-live.md](2026-12-26-ma-m0-m4-live.md) | 6 | *In flight* | *Live* | *Live* | R1 | *Running* | First live fleet displaying the permanent **`⚡ 🐝 🏁`** emblem |

- **Completed Totals (Waves 1–3):** `15` child slices · `64` child sub-agents (+`19` recorded meta sub-agents) · **`189`** child board messages · **`92`** visual proof screenshots · **`+0`** net sidebar clutter after Plan B archival.
- **Machine-Readable Summary:** [`experiments-summary.json`](experiments-summary.json)

> **Why publish a FAIL log (`MA-v2.1`)?** Because a real orchestration ledger proves its guardrails by what it *catches*, not by hiding red gates. Every single slice in `MA-v2.1` kept `files_exist: PASS` and `ui_kb: PASS`, while `boundary_clean` flagged the exact SHA-256 drift on a shared benchmark file.
