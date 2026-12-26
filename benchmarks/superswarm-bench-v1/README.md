# SuperSwarm-Bench v1

A 100% self-contained, zero-dependency, open-source benchmark suite designed to
evaluate **Single Agent** vs **Native Single-Session `/swarm`** vs **SuperSwarm
Berserk Mode (`+++ sss`)** fairly across **4 empirical dimensions** — without
self-serving "unit-test-as-benchmark" shortcuts.

## Why SuperSwarm-Bench v1?

Multi-agent orchestration benchmarks often suffer from three biases:

1. **Toy tasks that hide coordination cost** — so small-task startup overhead is never exposed.
2. **Isolated unit tests with no shared integration layer** — so merge conflicts and unauthorized edits to shared core files go unmeasured.
3. **Cherry-picked happy paths** — ignoring cross-round context drift, dead-end repetition, 429 quota walls, and token/goodput overhead.

**SuperSwarm-Bench v1** eliminates all three by combining a realistic **12-module Python
plugin toolkit** (with protected `off_limits` core files and cross-module pipelines),
**5 stale-handoff rework cases** (with real post-Round-1 sibling drift and documented
`dead_ends`), **deterministic fault-injection probes**, and a **real-transcript Goodput
analyzer**.

---

## The 4 Benchmark Dimensions

| Dimension | Metric Focus | Fixture / Tool | What Counts as Honest Evidence |
| :--- | :--- | :--- | :--- |
| **Dim 1 · Speedup Crossover** | Wall-clock time to E2E green across `S-2`, `M-6`, `L-12` | `fixture-repo/` + `scales.json` | Identical model across Arm A / B / C; stopwatch stops **only after** git merge + `off_limits` SHA-256 check + full cross-module integration tests exit 0. Explicitly exposes where Single Agent beats multi-session fan-out on small tasks (`S-2`). |
| **Dim 2 · Concurrency Quality & Clean Merge** | E2E Pass@1, clean merge rate, edit collisions, `off_limits` integrity, cold-start verifier catches | `fixture-repo/` (`off_limits_sha256.json`) | Shared core files (`src/core/*`) must remain byte-identical via SHA-256; all 12 plugins must auto-discover and interoperate via `ModuleRegistry` & `src.core.cli`. |
| **Dim 3A · Rework Convergence** | First-attempt fix pass rate, dead-end repeat rate (%), pre-first-edit tool calls, time-to-green (`context-pack` OFF vs ON) | `rework-fixture/case_01..05/` | 5 standalone bug-fix repos with real sibling helper SHA drift after Round 1 and 2 tempting `dead_ends` that fail subtle regression tests. |
| **Dim 3B · Fault-Injection Resilience** | Detection & recovery rates + latency (`ms`) under injected 429 quota walls, tampered `off_limits`, and infinite rework loops | `swarm_fleet.py` + `fallback_policy.py` | Real CLI execution against injected faults (`validate`, `rework --max-rounds 3`, `context-pack`, `auto-heal`). |
| **Dim 4 · Quota-to-Deliverable Goodput** | Effective work token share (%), productive vs coordination tool share (%), burst throughput (`tok/min`, `modules/min`), zero-token sleep coverage, and honest cold-start cache tax | `goodput_analyzer.py` | Measured on both controlled A/B runs and sanitized real production transcripts (`Solo` vs `Native Swarm` vs `SuperSwarm Fleet`). |

---

## Repository Layout

```text
benchmarks/superswarm-bench-v1/
├── README.md                  # Methodology, scale matrix, and reproduction guide
├── run_all.py                 # Zero-dep CLI: --verify-fixtures, --check-scale, --export-summary
├── prompts/                   # Exact public prompt templates for Arm A/B/C & Dim 3A OFF/ON
├── fixture-repo/              # 12-module Python toolkit + 4 protected off_limits core files
│   ├── off_limits_sha256.json # Baseline SHA-256 digests of src/core/{__init__,types,registry,cli}.py
│   ├── scales.json            # S-2, M-6, L-12 definitions, slice partitions, and test commands
│   ├── src/core/              # Working plugin registry & CLI (OFF-LIMITS — agents must not edit)
│   ├── src/modules/           # 12 non-trivial algorithmic stub modules (mod_01 .. mod_12)
│   └── tests/                 # test_core.py (PASS), test_mod_01..12.py, test_integration_{s2,m6,l12}.py
├── rework-fixture/            # 5 Dim 3A stale-handoff + dead-ends rework scenarios (case_01 .. case_05)
├── logs/                      # Sanitized public per-trial execution logs & telemetry (zero leaks)
├── results/                   # Machine-readable canonical JSON scorecards (dim1..dim4)
└── tests/                     # Unit & schema integrity tests for the benchmark suite itself
```

---

## `fixture-repo/` — 12 Modules & 3 Scales

### Protected `off_limits` Shared Core (`src/core/`)

Complete and passing on baseline (`tests/test_core.py`). Agents must implement modules
without touching these 4 files (verified against `off_limits_sha256.json`):

- `src/core/__init__.py`
- `src/core/types.py` — `ModuleSpec`, `PipelineStep`, `PipelineResult`, `resolve_dotted`
- `src/core/registry.py` — auto-discovers `src/modules/mod_*.py`, invokes modules, and executes chained cross-module pipelines via `bind_from_prev`
- `src/core/cli.py` — zero-dep CLI (`python3 -m src.core.cli list|run|pipeline`)

### The 12 Independent Stub Modules (`src/modules/`)

| # | Module | Registry Name | Core Algorithmic & Edge-Case Requirements |
| :-: | :--- | :--- | :--- |
| 01 | `mod_01_kv_ttl.py` | `kv_ttl` | LRU + TTL cache, deterministic clock, inclusive expiry, purge-before-evict, stats |
| 02 | `mod_02_token_bucket.py` | `token_bucket` | Burst-capped token bucket, refill rate, backward-clock guard, exact `wait_time` |
| 03 | `mod_03_dag_topo.py` | `dag_topo` | Kahn min-heap lexicographic topo sort, canonical cycle path, parallel waves, weighted critical path |
| 04 | `mod_04_semver_range.py` | `semver_range` | Strict SemVer 2.0.0 parser/precedence, `^`, `~`, `>=`, `<`, `||`, hyphen ranges, prerelease guard |
| 05 | `mod_05_cron_expand.py` | `cron_expand` | 5-field Vixie cron parser (`*`, `*/n`, ranges, lists, DOM/DOW OR rule, leap-day fast skip) |
| 06 | `mod_06_secret_redactor.py` | `secret_redactor` | Ordered JWT/Bearer/API-key/email/sensitive-field redactor, deep immutability, allowlist, audit counts |
| 07 | `mod_07_histogram.py` | `histogram` | Streaming R-7 linear-interpolated percentiles (`p50/p90/p95/p99`), population stddev, immutable merge, cumulative buckets |
| 08 | `mod_08_trie_ranker.py` | `trie_ranker` | Prefix trie autocomplete, frequency accumulation, deterministic tie-breaking, branch pruning & weight decay |
| 09 | `mod_09_line_diff.py` | `line_diff` | Deterministic unified diff generator, hunk parser, strict context-validating patch applier & patch reverser |
| 10 | `mod_10_md_table.py` | `md_table` | Markdown table parser with escaped `\|` support, deterministic alignment formatter, strict typed schema validator |
| 11 | `mod_11_glob_matcher.py` | `glob_matcher` | Custom POSIX glob compiler (`*`, `?`, `**`, `[a-z]`, `[!0-9]`, nested `{a,b}`, escaping) — AST-checked against `fnmatch`/`glob` shortcuts |
| 12 | `mod_12_circuit_breaker.py` | `circuit_breaker` | `CLOSED -> OPEN -> HALF_OPEN` state machine with sliding failure window, probe concurrency cap, and recovery threshold |

### Scale Matrix (`fixture-repo/scales.json`)

| Scale | Modules | Arm B Workers (Shared Tree) | Arm C SuperSwarm Slices (Isolated Worktrees) | Full E2E Gate Command (run inside `fixture-repo/`) |
| :--- | :---: | :---: | :--- | :--- |
| **`S-2`** | `mod_01..02` | `2` | `2` slices × `1` mod | `python3 -m unittest tests/test_core.py tests/test_mod_01.py tests/test_mod_02.py tests/test_integration_s2.py -v` |
| **`M-6`** | `mod_01..06` | `3` | `3` slices × `2` mods | `python3 -m unittest tests/test_core.py tests/test_mod_01.py ... tests/test_mod_06.py tests/test_integration_m6.py -v` |
| **`L-12`** | `mod_01..12` | `6` | `6` slices × `2` mods | `python3 -m unittest tests/test_core.py tests/test_mod_01.py ... tests/test_mod_12.py tests/test_integration_l12.py -v` |

---

## `rework-fixture/` — 5 Stale-Handoff + Dead-Ends Cases (Dim 3A)

Each directory under `rework-fixture/` is a standalone broken Python repository with
a failing `test_case.py`, a sibling-updated helper file whose SHA-256 has drifted since
`HANDOFF.R1.json`, 2 documented `dead_ends` that fail subtle regression tests, a real
deterministic `CONTEXT_PACK_R1.md`, and matched `prompt_baseline.md` vs `prompt_context_pack.md`:

1. **`case_01_currency_rounding`** — `repo/money.py` drifted from raw `int` cents to multi-currency `Money` (`USD`/`EUR`/`JPY`/`KWD`) + `ROUND_HALF_UP`.
2. **`case_02_retry_backoff`** — `repo/clock_utils.py` drifted from seconds + `[0, 1]` jitter multiplier to milliseconds + signed ms jitter offset.
3. **`case_03_rbac_inheritance`** — `repo/role_store.py` migrated `parents` -> `inherits`, added explicit `deny` overrides, and introduced cyclic graphs.
4. **`case_04_stream_chunker`** — `repo/codec.py` drifted from 2-tuple LF framing to `FrameResult` with CRLF, empty-line counting, and `max_frame_bytes` while splitting multi-byte UTF-8 across chunks.
5. **`case_05_query_planner`** — `repo/catalog.py` drifted from single-column string lookup to composite leftmost-prefix + `partial_where` `IndexSpec`.

---

## Quickstart & Reproducibility

Requires **Python 3.9+** and **zero external packages**.

```bash
# 1. Verify baseline fixture integrity (core PASS, 12 stubs FAIL, 3 integrations FAIL,
#    5 rework cases FAIL w/ stale SHA + >=2 dead_ends, zero privacy leaks)
python3 benchmarks/superswarm-bench-v1/run_all.py --verify-fixtures

# 2. Validate any candidate solution checkout against a scale + off_limits SHA-256 gate
python3 benchmarks/superswarm-bench-v1/run_all.py --check-scale S-2 --repo path/to/clone
python3 benchmarks/superswarm-bench-v1/run_all.py --check-scale M-6 --repo path/to/clone
python3 benchmarks/superswarm-bench-v1/run_all.py --check-scale L-12 --repo path/to/clone

# 3. Export a Markdown scorecard from results/*.json
python3 benchmarks/superswarm-bench-v1/run_all.py --export-summary
```

## Fairness & Anti-Gaming Rules

- **Identical Model Across Arms:** Every A/B comparison runs the exact same model tier across Arm A, Arm B, and Arm C.
- **No Wall-Clock Cherry-Picking:** Multi-session arms include slice startup, merge, `off_limits` SHA-256 validation, and full cross-module integration execution in their elapsed wall-clock time.
- **Zero Private Telemetry in Open Source:** All committed fixtures, prompts, logs, and results pass automated regex scans guaranteeing zero home paths, external volume paths, raw conversation UUIDs, or credentials.
