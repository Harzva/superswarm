# SuperSwarm v2.0

**Two orthogonal symbols (`+` × `s`) turn Google Antigravity's native `/swarm` into a multi-session Fleet OS.**

No heavy wrapper — SuperSwarm unlocks all **12 native Antigravity Swarm capabilities**, adds **two-axis concurrency (`+` workers × `s` parallel child sessions)**, **clickable `conversation://` drill-downs**, a **7-state sidebar HUD**, and **Plan B instant auto-archival** (`+0` net sidebar clutter).

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](superswarm.py)
[![Live Workbench](https://img.shields.io/badge/Interactive-Workbench-2563eb.svg)](https://harzva.github.io/superswarm/)

**[Live Interactive Workbench](https://harzva.github.io/superswarm/)** · **[Experiment Logs (4 Waves)](docs/experiments/README.md)** · **[SSS Fleet Architecture (ZH)](docs/fleet-architecture.md)** · **[中文 README](README.md)**

---

## See v2.0 in Motion: 7-State Sidebar HUD & Plan B Auto-Archive

![SuperSwarm v2.0 7-state sidebar HUD and Plan B auto-archive](docs/screens/superswarm-sidebar-hud.gif)

| Clickable `conversation://` Drill-Down | Two-Axis `+` × `s` Scaling Grammar |
| :---: | :---: |
| ![Click-to-jump child session workflow](docs/screens/superswarm-click-jump.gif) | ![Two-axis scaling matrix](docs/screens/superswarm-two-axis-grammar.gif) |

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
