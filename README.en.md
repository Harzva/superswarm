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

Instead of hand-waving multi-agent speedup claims, we open-sourced [`benchmarks/superswarm-bench-v1/`](benchmarks/superswarm-bench-v1/) (**12-module toolkit fixtures, 5 stale-handoff rework cases, exact public prompts, sanitized run logs, and canonical JSON scorecards**) comparing **Single Agent | Native `/swarm` | SuperSwarm (`6w` Guarded Parity & `12w` Full-Firepower Berserk)** under strict model parity (`gemini-4-neon-xhigh`) plus **`n = 108`** real completed production runs — publishing both crushing wins and honest trade-offs:

![SuperSwarm-Bench v1 4-Dimension Empirical Scorecard (incl. L-12 Berserk 12w)](docs/screens/bench-01-4dim-overview.png)

| 3-Scale Crossover + `L-12` Berserk `12w` Pipelining & Coord Tax | Dim 3A Rework (`context-pack`) × `30/30` Guardrails × `n=108` SSOT Audit |
| :---: | :---: |
| ![3-Scale crossover, Berserk 12w pipelining, and coordination tax comparison](docs/screens/bench-02-speedup-crossover.png) | ![Rework convergence, 30/30 fault resilience, and n=108 SSOT audit table](docs/screens/bench-03-rework-resilience-goodput.png) |

### Headline 4 Wins + `L-12` Full-Firepower Berserk `12w`

| Core Pillar | Single Agent | Native `/swarm` (Shared Tree) | SuperSwarm (`6w` Guarded / `12w` Berserk) | Honest Reading |
| :--- | :---: | :---: | :---: | :--- |
| **1. Net Effective Burst (`n=108`)** | `2,997 eff tok/min` (`1.00×`) · `3.48/m` | `8,128 eff tok/min` (`2.71×`) · `9.20/m` | **`27,186 eff tok/min` (`9.07×` Solo / `3.34×` Native)** · **`21.96/m` (`6.31×`)** | *Anti-fluff audit footnote:* net rate already strips chatter & retries via median **`GP = 84.3%`** (`L-12` **`96.5%`** 6w / **`93.8%`** 12w) — zero fake-burn padding (`2` vs `144` shell sleeps). |
| **2. Controlled `L-12` Scaling (4 Tracks)** | `393.83s` (`1.00×`, `1w`) | **`280.99s`** (`1.40×`, `6w` unguarded, **`48.4%`** coord tax) | **`6w` Guarded:** `364.18s` (`1.08×`, `332s` + `32s` ver, **`10.1%`** coord = **`-38.3 pp`**, **`96.5%`** GP)<br>**`12w` Berserk:** **`291.57s` (`1.35×` Solo / `-19.9%` vs `6w`)**, `12` coders **`237.16s`**, **`41,828 eff tok/m`** | `12` pre-built worktrees (`0.66s` inside clock) + `2` pipelined cold verifiers + `4/4` SHA-256 gate lands within `+10.6s` of unguarded Native while cutting `6w` time `-72.6s` at only `+2.9%` extra tokens (`18,056` vs `17,546` out/mod). |
| **3. Dim 2 Conflict Stress (`6w`)** | *Single-worker N/A* | `710.08s` (`76.2%` Data-Plane) | **`380.73s` (`1.87×` build+merge)** · **`0` conflicts** · `4/4` SHA intact · **`83.2%`** Data-Plane | Isolated `git merge --no-ff` runs `1.87×` faster with `+7.0 pp` Data-Plane share; optional 300-trial adversarial fuzzing verifier adds `+583.1s` (`963.86s` total). |
| **4. Dim 3 Rework & Fault Guardrails** | `0/5` drift first · `0/6` auto gates · `75.6%` sleep | `0/5` drift first · `5/5` pre-edit fails · `0/6` SHA · `78.4%` (`144` sleeps) | **`Inspect [STALE] Helper First (Drift Caught): 0/5 → 5/5 (100%)`** · **`-28.6%`** pre-edit tools · **`-20.4%`** tokens · **`-15.9%`** latency · **`30/30 (100%)`** guardrails (`164–784 ms`) · **`84.5%`** sleep (`2` sleeps) | Clears SuperSwarm's `25%` kill-switch; enforces 429 hot-swap, subject lock, 1B SHA tamper reject, `R4>3` breaker & `auto-heal`; `@all` spam `0.10%`. |

### Full SSOT Audit Appendix (`n = 108` Real Production Corpus & Honest Costs)

> **Baseline Scope Note:** This appendix preserves 100% of raw `n = 108` production-corpus telemetry under **heterogeneous workloads** (not identical tasks). SuperSwarm (`n = 11`, per-campaign Data-Plane Tool % spanning **`51.2%–76.8%`**) averages **`~38.8` agents/campaign** (incl. **`54` dedicated meta monitor/verifier seats**, `12.65%` of `427` total seats) under full worktree/SHA/cold-verifier governance, whereas Single Agent (`n = 46`) reflects linear single-thread runs with `0/6` automated guardrails. For strictly same-task parity, see Dim 1 `L-12` above (`89.9%` Data-Plane Tool % and `96.5%` Goodput).

| Production Cohort (`n=108`) | Runs (`n`) | Workers (+Meta) | Median Output Goodput | Data-Plane Tool % *(excl. Verification & Coord)* | Zero-Token Sleep (`shell sleeps`) | `@all` / Pooled Cache | Per-Coord Cache Hit | Honest Costs & Crossover Limits |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Single Agent (Solo)** | `46` | `46` | `93.53%` | `77.03%` | `75.6%` (`18`) | N/A / `92.28%` | `92.69%` | **Wins `S-2` (`107.63s`)** & token thrift (`5,331` `L-12` out/mod); `1.00×` burst |
| **Native `/swarm`** | `51` | `875` | `83.99%` | `55.59%` | `78.4%` (`144`) | `0.34%` / `93.15%` | `89.97%` | `M-6` `261.03s`; `L-12` shared-tree coord tax hits **`48.4%`**, `0/6` gates |
| **SuperSwarm Fleet** | `11` | `373 (+54)` | `84.33%` *(L-12 `96.5%`/`93.8%`)* | `59.22%` *(range `51.2%–76.8%`; L-12 `89.9%`)* | **`84.5%`** (`2`) | **`0.10%`** / **`93.81%`** | `88.58%` (**`-4.11 pp`**) | `S-2` `178.07s` (`0.60×` — use Single!); **`-4.11 pp`** cold-start coord cache tax; `L-12` isolated context + verifier footprint `17.5k` (`6w`) / `18.1k` (`12w`) out/mod (`75.5%` cache & `42.5%` streaming-verifier coord share in `12w`) |

### When to Choose Each Mode

| Mode | Best Fit | Skip When |
| :--- | :--- | :--- |
| **Single Agent** | Small `1–3` independent file edits (`S-2`), strict token thrift, serial exploration | Large multi-module sprints or expiring subscription quota windows |
| **Native `/swarm`** | Medium `3–6` loosely coupled files inside one repo without branch/SHA gates | Large `12+` module builds (shared-tree coordination tax hits `48.4%`) or unattended overnight runs |
| **SuperSwarm (`6w` Guarded / `12w` Berserk `+++ sss`)** | `≥4–12+` module parallel builds (`12w` Berserk `291.6s`), governed merges (`off_limits` SHA + cold verifier), **or burning expiring quota efficiently** | Tiny `1–3` simple module tasks (`S-2` startup + verification slows wall-clock to `0.60×`) |

> **100% Open-Source & Reproducible:** [`Full Report (REPORT.md)`](benchmarks/superswarm-bench-v1/REPORT.md) · [`Fixtures & Scales`](benchmarks/superswarm-bench-v1/README.md) · [`Public Prompts`](benchmarks/superswarm-bench-v1/prompts/README.md) · [`Sanitized Logs`](benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md) · [`Canonical JSON Results`](benchmarks/superswarm-bench-v1/results/dim1_dim2_ab_results.json) · [`Wave 6 + 12w Log`](docs/experiments/2026-12-27-benchmark-v1.md)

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

## Follow a fleet inside Codex

In a Codex host with MCP Apps enabled, `superswarm_live` shows one fleet in the conversation. The card reads worker status through the host every two seconds while active. For a live demonstration, use a fresh fleet ID with `live_only=true` and verify the same view with `superswarm_check_inline` before starting any workers. This mode skips stored observations and hides the timeline. [Setup and troubleshooting](docs/codex-inline.md).

The card puts ongoing work and the first verified delivery up front. Worker completion, the group report, receipt checks and final sign-off are separate stages. New Codex launches request short public task labels. Use `register --worker-task "page:layout:Check mobile layout"` together with `--manifest` to supply one for an existing group. For private tasks, set `public_plan_tasks` to `false` on that group. The card never ranks independent boards against each other.

```bash
python3 superswarm.py fleet widget --manifest fleet_manifest.json --compact --offline
```

The CLI, card and [local fleet console](console/index.html) share the same counters. Use `launch --initiator codex` to keep the initiating host and the Antigravity executor distinct in the manifest, snapshot and lineage graph.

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
