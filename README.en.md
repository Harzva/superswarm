# SwarmPower

**Unleash Berserk Mode on Google Antigravity Native Swarm.**

A deep engineering teardown of Antigravity's native `/swarm` architecture (4 tools · 4 local files · zero-token `waiting` park · isolated `share` worktrees · `#channel` routing · in-place model hot-swap · 3-minute stall watchdog), paired with the zero-dependency **`/swarmpro`** high-concurrency skill (6–16 parallel workers), CLI toolkit (`swarmpower.py`), and offline **Interactive Workbench & Board Replay Studio** (`index.html`).

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](swarmpower.py)
[![Live Workbench](https://img.shields.io/badge/Workbench-GitHub%20Pages-2563eb.svg)](https://harzva.github.io/swarm-power/)

**[Live Workbench](https://harzva.github.io/swarm-power/)** · **[Download ZIP](https://github.com/Harzva/swarm-power/archive/refs/heads/main.zip)** · **[Deep Internals](docs/internals.md)** · **[Playbook](docs/playbook.md)** · **[中文主文档](README.md)**

![Live Antigravity SwarmPro Turbo screenshot with 10 parallel task workers + 1 monitor](docs/screens/swarm-live-turbo-11workers.png)

> Live capture: `/swarmpro turbo` running 10 parallel task workers + 1 `monitor` stall watchdog with strict single-owner slices (private tooltip & path prefix masked).

---

## Native Antigravity vs SwarmPower (All 12 Native Features Maxed Out)

To be crystal clear: **the entire right-panel cockpit (`Overview / Board / Members / Graph`, `GOAL`, live `Running` tool activity, `Threads` progress bars, red `Stuck` cards, and `Zzz` sleeping avatars) is built natively into Google Antigravity.**

Vanilla `/swarm` simply leaves most of it untapped. **SwarmPower (`/swarmpro`) doesn't reinvent the runtime — it maxes out all 12 native capabilities by default:**

1. `swarm{action:"title"}` · 2. Mandatory Turn-1 + live-refreshed `plan.json` · 3. Native UI `Screenshot:` timeline · 4. `swarm_wait` zero-token parking · 5. `#seq` citation ledger · 6. Strict doorbell `@mention` protocol · 7. `#channel` partitioning (`>= 8` workers) · 8. `workspace:"share"` / `"branch"` isolation · 9. Batch sharding (`tasks` / `n`) · 10. Warm `fork:"<member>"` · 11. In-place `swarm{action:"model"}` hot-swap · 12. Turn-1 `monitor` (`*/3 * * * *`) + `Stuck` card recovery (stackable with `/goal`).

![Live Running Cockpit: plan.json 1-to-1 mapping to native Swarm UI](docs/screens/viz-plan-json-live-mapping.png)

![Native Swarm UI: Moving 3/4 progress vs red Stuck 1 alert](docs/screens/viz-live-states-progress-and-stuck.png)

---

## Inside the Right-Panel Swarm UI: Real 11-Worker Collaboration Trace (33m 34s · 44 Posts)

### 1. Right-Panel Cockpit Anatomy (`Overview | Board | Members | Graph`)
![Annotated Right-Panel Anatomy of Antigravity Swarm UI](docs/screens/swarm-ui-right-panel-anatomy.png)

### 2. Real 12-Agent Directed Collaboration Graph
![Real 11-worker directed collaboration graph](docs/screens/viz-collaboration-graph.png)

Four real closed loops observed directly in the completed `08:03:21 → 08:36:55` MobileCore trace:
1. **24s Turn-1 Fan-Out**: `coordinator` dispatched `#1–#11` in 24 seconds; `android-native` broadcast early `[checkpoint] #12` at `+88s`.
2. **9–12s Decentralized Peer Mesh**: `android-ui` ↔ `android-api` negotiated schemas directly in **12s** (`#17→#18`) and **9s** (`#20→#21`) without bouncing through coordinator.
3. **2× Autonomous `monitor` Stall Rescues**: `#31 → wemika-adapter` (**37s**) and `#35 → qa-harness` (**81s**) with zero human intervention.
4. **50s Adversarial Verifier Reject → Fix → Full Re-Run**: `verifier-cross` bounced `wemika-adapter` at `#41`, verified the 50s fix (`#42`), and passed full re-run at `#43`.

### 3. 33-Minute Execution Swimlane & 32-Swarm Macro Telemetry
| 33-Minute 12-Agent Swimlane | 32 Local Swarms (558 Members · 6,243 Edges) |
| :---: | :---: |
| ![33-minute execution swimlane](docs/screens/viz-33min-swimlane.png) | ![Macro collaboration telemetry across 32 swarms](docs/screens/viz-macro-32-swarms.png) |

Explore the interactive filterable version inside the **[Live Workbench](https://harzva.github.io/swarm-power/)**:

![Interactive Collaboration Graph view in SwarmPower workbench](docs/screens/workbench-collab.png)

---

## Why Vanilla `/swarm` Leaves 80% of Its Potential Behind

| Dimension | Vanilla `/swarm` | **SwarmPower (`/swarmpro` Berserk Mode)** |
| :--- | :--- | :--- |
| **Concurrency Floor** | Conservative (often 1–4 agents) | **6+ Pro / 8–16 Turbo** (host-safety cap `16`) |
| **Collision Safety** | Ad-hoc ownership | **Strict single-owner slices** + `workspace:"share"` worktrees |
| **Board Signal-to-Noise** | Everything dumped in `main` | **Auto `#channel` partitioning** (`>= 8` workers) + `@#channel` |
| **Context Economics** | Copy-pasted long logs | **Mandatory `#seq` citations** (57.4% observed) + zero CC mentions |
| **Independent QA** | Often skipped or self-tested | **1:3–4 read-only `verifier` ratio** + full-suite re-run gate |
| **Quota Resilience** | Stalls or killed context loss | **In-place `model` hot-swap** + 3-min `monitor` watchdog |
| **Overnight Closure** | Stops on partial draft | **Built-in closure loop** + stackable `/goal` persistence |

---

## 30-Second Quickstart

```bash
git clone https://github.com/Harzva/swarm-power
cd swarm-power
python3 swarmpower.py install --target both   # zero deps, idempotent, backup-safe
python3 swarmpower.py doctor                  # read-only metadata readiness check
```

Then run inside Antigravity:

```text
/swarmpro Build the billing dashboard with APIs, responsive UI, tests, and independent verification
/swarmpro max Upgrade backend APIs, web UI, CLI SDK, and full E2E suite in parallel
/swarmpro 12 Migrate our monolith into isolated modules with 3 read-only verifiers
/goal /swarmpro turbo Finish the v2 refactor with full regression pass before closing
```

---

## Workbench & CLI

Open **[https://harzva.github.io/swarm-power/](https://harzva.github.io/swarm-power/)** (or open `index.html` directly offline — light/dark, EN/中文):

- **Interactive Internals Diagram**: click any of the 9 architecture nodes to inspect exact payloads and Vanilla vs Berserk differences.
- **Berserk Composer**: 6 battle-tested archetypes generating collision-free rosters and validated `plan.json`.
- **Board Replay Studio**: 2 real-schema anonymized fixtures plus zero-upload local JSON replay.

| Berserk Composer | Board Replay Inspector |
| :---: | :---: |
| ![SwarmPower Composer](docs/screens/workbench-composer.png) | ![SwarmPower Board Replay](docs/screens/workbench-inspector.png) |

CLI subcommands: `install`, `doctor`, `compose`, `inspect`, `plan-check`. Full reference in [`docs/cli.md`](docs/cli.md).

---

## Anonymized Benchmarks (32 Local Swarm Sessions)

- **32** sessions analyzed · **2,658** total board messages (`526` brief / `2,132` normal)
- **9** median task workers per session (up to `99` cumulative lifecycle members)
- **57.4%** of normal messages cite `#seq` directly instead of duplicating logs
- **0.5%** `@all` broadcasts (`13 / 2,658`)
- **68.8%** `plan.json` adoption (`22 / 32`)

---

## Privacy & License

100% offline, zero telemetry, zero external runtime dependencies. MIT Licensed. If this repo helps you unlock Antigravity Swarm, give it a **Star**!
