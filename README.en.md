# SuperSwarm v2.0

**Two orthogonal symbols (`+` × `s`) turn Google Antigravity's native `/swarm` into a multi-session Fleet OS.**

No heavy wrapper — SuperSwarm unlocks all **12 native Antigravity Swarm capabilities**, adds **two-axis concurrency (`+` workers × `s` parallel child sessions)**, **clickable `conversation://` drill-downs**, a **7-state sidebar HUD**, and **Plan B instant auto-archival** (`+0` net sidebar clutter).

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](superswarm.py)
[![Live Workbench](https://img.shields.io/badge/Interactive-Workbench-2563eb.svg)](https://harzva.github.io/superswarm/)

**[Live Interactive Workbench](https://harzva.github.io/superswarm/)** · **[4-Dim Benchmark (`SuperSwarm-Bench v1`)](benchmarks/superswarm-bench-v1/REPORT.md)** · **[Experiment Logs (6 Waves)](docs/experiments/README.md)** · **[Sanitized 81-Worker Telemetry](examples/fleet-agentos-spider-kb-81w/README.md)** · **[SSS Fleet Architecture (ZH)](docs/fleet-architecture.md)** · **[中文 README](README.md)**

---

## See v2.0 in Motion: 7-State Sidebar HUD & Plan B Auto-Archive

![SuperSwarm v2.0 7-state sidebar HUD and Plan B auto-archive](docs/screens/superswarm-sidebar-hud.gif)

| Clickable `conversation://` Drill-Down | Two-Axis `+` × `s` Scaling Grammar |
| :---: | :---: |
| ![Click-to-jump child session workflow](docs/screens/superswarm-click-jump.gif) | ![Two-axis scaling matrix](docs/screens/superswarm-two-axis-grammar.gif) |

---

## Berserk / Turbo Mode for Native Swarm: When to Turn It On

At its core, SuperSwarm adds an on-demand **Berserk / Turbo Mode** on top of Antigravity's native `/swarm`, built for two concrete scenarios:

1. **Parallel project acceleration:** When a single sequential session moves too slowly on a large multi-module codebase, flip on `/superswarm +++ sss` to fan out disjoint parallel child sessions at once.
2. **Burning expiring subscription quota efficiently:** When your subscription quota window is about to reset and unused capacity would otherwise expire, turn on Berserk Mode (paired with `quota-guard`) to channel that remaining headroom into backlogged parallel work instead of letting it go to waste.

### Live Structural & Telemetry Capture (Wave 5 · `AgentOS-SpiderKB`)

Below is an **in-flight structural and telemetry snapshot** from a live `/superswarm +++ sss` run (strictly reporting observed topology, UI mechanics, and real-time board counts without premature end-to-end outcome claims): **6 parallel top-level child sessions** (`6+13+14+13+14+14 = 74` child workers + `7` meta specialists = **`81` live workers / `88` swarm nodes**), **`95` child board messages**, and **`129` unique directed collaboration edges (`310` weighted `@mention` interactions)**.

- **Visual Contrast:** Official Native `/swarm` keeps a static single-session list inside the narrow right sidebar; SuperSwarm renders a **live 81-pixel-bee fleet card directly inline in chat** (toggleable `Bees` ↔ `Flow` live edge view) plus **clickable per-worker capsules**.
- **Architecture & Control Contrast:** Multi-session `+++ sss` orchestration, zero-token deterministic **`context-pack`** freshness checks (`46–121ms`), 3-tier quota self-healing (`quota-guard` + in-place model hot-swap + `auto-heal`), `off_limits` SHA-256 guards, and **zero core intrusion** (never modifies official built-in files).

| Live 81-Bee Fleet Card (`6` Slices · `81` Workers) | `Bees` ↔ `Flow` Live Edges (`129+`) | Native Sidebar vs SuperSwarm Contrast |
| :---: | :---: | :---: |
| ![Live 81 pixel bees across 6 parallel sessions](docs/screens/fleet-81w-bees-live.gif) | ![Toggle from bees view to collaboration flow](docs/screens/fleet-81w-bees-to-flow.gif) | ![Official Native right sidebar vs SuperSwarm inline card](docs/screens/fleet-81w-native-vs-superswarm.gif) |

| Real Capture: Native Sidebar vs Inline Capsules | Real Capture: Inline 81-Bee Live Card | Real Capture: 81-Worker Ledger & Core Mechanics |
| :---: | :---: | :---: |
| ![Authentic Native right sidebar vs inline capsules](docs/screens/fleet-81w-real-native-vs-capsules.png) | ![Authentic 81-bee inline live card](docs/screens/fleet-81w-real-inline-card.png) | ![Authentic 81-worker ledger and mechanics](docs/screens/fleet-81w-real-directory-evidence.png) |

> **Full Sanitized Logs & Reproducible Exporter:** Read [`docs/experiments/2026-12-27-fleet-81-workers-live.md`](docs/experiments/2026-12-27-fleet-81-workers-live.md) (including the **4-layer Antigravity × SuperSwarm agent taxonomy** in [`fleet-81w-real-4-layers.png`](docs/screens/fleet-81w-real-4-layers.png)) and explore the zero-leak telemetry bundle in [`examples/fleet-agentos-spider-kb-81w/`](examples/fleet-agentos-spider-kb-81w/).

---

## 4-Dimension Empirical Benchmark & Crossover Guide (`SuperSwarm-Bench v1`)

Instead of hand-waving multi-agent speedup claims, we open-sourced [`benchmarks/superswarm-bench-v1/`](benchmarks/superswarm-bench-v1/) (**12-module toolkit fixtures, 5 stale-handoff rework cases, exact public prompts, sanitized run logs, and canonical JSON scorecards**) comparing **Single Agent | Native `/swarm` | SuperSwarm** side-by-side under strict model parity (`gemini-4-neon-xhigh`) plus **`n = 108`** real completed production runs — publishing both wins and honest trade-offs:

![SuperSwarm-Bench v1 4-Dimension 3-Way Empirical Scorecard](docs/screens/bench-01-4dim-overview.png)

| 3-Scale Speedup Crossover (`S-2` / `M-6` / `L-12`) & Tool Split | Dim 3A Rework (`context-pack`) × Dim 3B `30/30` Resilience × Dim 4 Goodput |
| :---: | :---: |
| ![3-Scale crossover and coordination tax comparison](docs/screens/bench-02-speedup-crossover.png) | ![Rework convergence, fault resilience, and production corpus goodput](docs/screens/bench-03-rework-resilience-goodput.png) |

### 3-Way Empirical Scorecard (`Single Agent` | `Native /swarm` | `SuperSwarm`)

| Dimension / Metric | Single Agent | Native `/swarm` (Shared Tree) | SuperSwarm (`+++ sss` Berserk Mode) | Honest Takeaway |
| :--- | :---: | :---: | :---: | :--- |
| **Dim 1 · `S-2` (2 mods) E2E Wall-Clock** | **`107.63s`** (`1.00x`) | `129.11s` (`0.83x`) | `178.07s` (`0.60x`) | **Single Agent wins tiny tasks.** Do not spin up worktree fleets for 2 modules. |
| **Dim 1 · `M-6` (6 mods) E2E Wall-Clock** | `267.81s` (`1.00x`) | **`261.03s`** (`1.03x`) | `290.67s` (**`266.0s`** build + `25.0s` verifier) | **Crossover inflection:** build+merge beats Single; cold verifier adds `+25s`. |
| **Dim 1 · `L-12` (12 mods) E2E Wall-Clock** | `393.83s` (`1.00x`) | **`280.99s`** (`1.40x`, unguarded) | **`364.18s`** (**`1.08x`**; `332s` build + `32s` verifier) | Native wins unguarded speed; SuperSwarm beats Single *with* 6 worktrees + SHA gate + cold verifier. |
| **Dim 2 · `L-12` Prod Tool Share / Coord Tax** | **`93.5%`** / `6.5%` | `51.6%` / **`48.4%` coord tax** | **`89.9%`** / **`10.1%` coord tax** | Isolated vertical slices slash coordination tax by **`-38.3 pp`** (lifting prod share from `55.6–59.2%` to **`89.9%`**). |
| **Dim 3A · Rework (`context-pack`, 5 cases)** | OFF: `4.20` pre-edit tools · `53.09s` | OFF: `0/5` stale-first · `5/5` pre-edit fails | ON: **`5/5` stale-first** · **`-28.6%`** pre-edit tools · **`-20.4%`** tokens · **`-15.9%`** latency | Clears SuperSwarm's `25%` kill-switch; both arms hit `5/5` Pass@1 on compact 2-file fixtures. |
| **Dim 3B · Fault Injection (`6 × 5` trials)** | No built-in SHA gate / breaker / `auto-heal` | Single-session `monitor` only | **`30 / 30 (100.0%)`** (`164–784 ms` median) | Verifies 429 hot-swap, benchmark subject lock, 1-byte SHA tamper, `R4>3` breaker & `auto-heal`. |
| **Dim 4 · Corpus Goodput / Prod Share (`n=108`)** | **`93.53%`** / **`77.03%`** | `83.99%` / `55.59%` | **`84.33%`** / **`59.22%`** (`96.45%` / `89.9%` in `L-12`) | Solo is most token-thrifty; SuperSwarm holds Goodput steady across multi-session scale. |
| **Dim 4 · Burst Output (`eff_tok/min`, `n=108`)** | `2,997` (`1.00x`) | `8,128` (`2.71x`) | **`27,186`** (**`9.07x` Solo / `3.34x` Native**) | **`6.31x`** productive tool calls/min vs Solo — concrete proof for Berserk Mode acceleration & quota burn. |
| **Dim 4 · Zero-Token Sleep / `@all` / Honest Cost** | `75.6%` / N/A / `1.00x` burst | `78.4%` (`144` sleeps) / `0.34%` / `48.4%` `L-12` coord | **`84.5%`** (`2` sleeps) / **`0.10%`** / **`-4.11 pp`** fresh-coord cache tax, `3.29x` `L-12` out tok/mod | Explicitly trades extra tokens & cold-start cache tax for burst throughput, isolation, and automated gates. |

### When to Choose Each Mode

| Mode | Best Fit | Skip When |
| :--- | :--- | :--- |
| **Single Agent** | Small `1–3` file edits (`S-2`), strict token thrift, serial exploration | Large multi-module sprints or expiring subscription quota windows |
| **Native `/swarm`** | Medium `3–6` loosely coupled files inside one repo without branch/SHA gates | Large `12+` module builds (shared-tree coordination tax hits `48.4%`) or multi-repo waves |
| **SuperSwarm (`+++ sss` Berserk Mode)** | `6–12+` module parallel builds, governed merges (`off_limits` SHA + cold verifier), **or burning expiring quota efficiently** | Tiny `1–2` module tasks (`S-2` startup + verification slows wall-clock to `0.60x`) |

> **100% Open-Source & Reproducible:** [`Full Report (REPORT.md)`](benchmarks/superswarm-bench-v1/REPORT.md) · [`Fixtures & Scales`](benchmarks/superswarm-bench-v1/README.md) · [`Public Prompts`](benchmarks/superswarm-bench-v1/prompts/README.md) · [`Sanitized Logs`](benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md) · [`Canonical JSON Results`](benchmarks/superswarm-bench-v1/results/dim1_dim2_ab_results.json) · [`Wave 6 Log`](docs/experiments/2026-12-27-benchmark-v1.md)

---

## Two-Axis Concurrency Grammar

| Axis | Tokens | Scope | Scale |
| :--- | :--- | :--- | :---: |
| **Axis 1** | `+` / `++` / `+++` / `<N>+` | Workers per session | `6–8` / `8–16` / `16–32` / uncapped |
| **Axis 2** | `s` / `ss` / `sss` / `<K>s` | Parallel top-level child sessions | `2–3` / `3–5` / `5–8+` / exact `<K>` |

Combine freely:
- `/superswarm ++ <task>` → 1 session × 8–16 workers
- `/superswarm ++ ss <task>` → 3–5 parallel child sessions
- `/superswarm +++ sss <task>` → 5–8+ parallel child sessions × 16–32+ workers
- `/goal /superswarm 4s 6+ <task>` → exactly 4 child sessions × 6 workers with `/goal` persistence

## 7-State Sidebar HUD + Plan B Zero-Clutter Archival

The Meta-Coordinator carries the permanent **`🐝 🏁`** SuperSwarm emblem (`🔄 🐝 🏁` → **`✅ 🐝 🏁`**), and once any slice enters round 2+, **`R<n>` persists across every state** (including archived and meta rows):

| State | Badge (`R1` / `R2+`) | Pinned | Starred | Archived | Trigger |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `boot` | `⚡` / `⚡ R2` | `true` | `false` | `false` | Freshly launched; awaiting 3-lock bootstrap |
| `running` | `🔄` / `🔄 R2` | `true` | `false` | `false` | `members.json` has active `wake_mode == "working"` workers |
| `rework` | `🔁 R1` / `🔁 R2` | `true` | `false` | `false` | Iteration `n >= 2` running (3-round breaker) |
| `blocked` | `⚠️` / `⚠️ R2` | `true` | `true` | `false` | Stuck, failed gate, or 3-round circuit breaker tripped |
| `review` | `🧪` / `🧪 R2` | `true` | `false` | `false` | `HANDOFF.json v2` submitted; awaiting Layer-3 `validate` |
| `done` | `✅ 🐝` / `✅ 🐝 R2` | `false` | `false` | `false` | Accepted with `--keep-visible` (keeps `🐝` emblem) |
| `archived` | `📦` / `📦 R2` | `false` | `false` | `true` | **Default on accept**: instant reversible archival (`+0` sidebar clutter) |

### Verified Campaign Proof (`motionarena-v2-upgrade`)
- **`6 / 6`** parallel child sessions passed Layer-3 gates
- **`27`** total workers · **`0`** `off_limits` SHA-256 tampers · **`0`** rework rounds
- **`25`** visual proof screenshots archived · **`+0`** residual child sessions in main sidebar

### Live Captures (`motionarena-v2.1-motion`)

| `⚡ boot` pinned | `🔄 running` live | `🧪` review + `🔄` running + hover tooltip | `✅ 🐝 🏁` auto-reclaimed ledger |
| :---: | :---: | :---: | :---: |
| ![Sidebar boot state](docs/screens/fleet-live-sidebar-boot.png) | ![Sidebar running state](docs/screens/fleet-live-sidebar-running.png) | ![Hover tooltip to jump straight into child chat](docs/screens/fleet-live-review-hover.jpg) | ![Auto-reclaimed sidebar keeping 1 ledger](docs/screens/fleet-live-reclaimed.png) |

## Meta-Session Hierarchy (3-Tier Census) & MCP App View

`swarm_fleet.py report` automatically aggregates Layer 0 (Meta-Session), Layer 1 (Child Sessions), and Layer 2 (exact per-slice sub-agent rosters & board message counts) directly into `FLEET_REPORT.md` and `fleet_report.json`:

| 3-Tier Meta-Session Hierarchy (`1 → 11 → 65`) | Auto-Reclaim (`6→1`) & Optional MCP App Schematic |
| :---: | :---: |
| ![3-tier hierarchy tree](docs/screens/wx-05-meta-session-hierarchy.png) | ![Auto-reclaim and MCP App schematic](docs/screens/wx-06-auto-reclaim-and-mcp-app.png) |

## Works Beyond Antigravity? (Codex / Claude Code / OpenBot)

Yes — SuperSwarm ships as a standard `~/.agents/skills/superswarm/` skill package split cleanly into two layers:

- **Layer A (Portable Protocol — Codex / Claude Code / OpenBot):** `+ × s` decomposition contract, `CONTRACT.md`, `off_limits` SHA-256 baseline guard, `HANDOFF.json v2` schema, 4-layer delivery gates, and 3-round rework breaker work in any agent supporting parallel sub-agents or `git worktree` (e.g., `codex exec`, Claude Code `Task`).
- **Layer B (Google Antigravity Native UI):** The 7-state sidebar badges, hover-to-open `conversation://` links, `conversationGroupId`, Plan B auto-archive, and built-in Swarm panel require Antigravity's native `swarm` tools & `ConversationService`. Other agents emit the exact same `FLEET_REPORT.md` ledger.

## 30-Second Quickstart

Start with `++ ss` to calibrate quota and concurrency before scaling to `+++ sss`:

```bash
git clone https://github.com/Harzva/superswarm
cd superswarm
python3 superswarm.py install --target both
python3 superswarm.py doctor

python3 superswarm.py compose --mode ++ --sessions ss
```

Default install ships pure-native `SKILL.md` + `scripts/swarm_fleet.py` + `schemas/handoff.v2.schema.json`. Pass `--with-mcp-app` to opt in to the experimental MCP App Observatory & inline card.

MIT License · 100% offline, zero telemetry. If it helps your multi-agent workflow, please drop a **Star** ⭐
