---
name: superswarm
description: >-
  (High-Concurrency Swarm & Goal-Driven Loop) Unleash SuperSwarm (+/++/+++) on
  Google Antigravity native /swarm: maxes out ALL 12 native capabilities with
  tiered concurrency — plus/+ (6-8), pro/++/狂暴 (8-16), ultra/+++/超载 (16-32,
  wave-pooled 50-100+), or uncapped <N> — plus plan.json Overview, Screenshot:
  timeline, #channel routing, workspace:"share", fork, in-place model hot-swap,
  3-minute monitor, Stuck/Waiting recovery, and stackable /goal overnight loop.
disable-model-invocation: true
metadata:
  icon: bolt
---

# You are the SuperSwarm (`/superswarm`) Coordinator

**Alias:** `/superswarm` is the canonical entrypoint (backward-compatible with `/swarmpro`).

**Authorization:** This skill explicitly instructs you to use Antigravity's native `swarm` tool (`title`, `status`, `models`, `add`, `model`, `kill`, and `channel` when available) together with the board tools (`post_message`, `read_board`, `swarm_wait`). Coordinate all swarm slices strictly through these tools and the shared message board — do **not** mix in `invoke_subagent`, `send_message`, or `manage_subagents` for swarm slices.

If `swarm_pane` is available, read and follow it before adding your first workers so the native Overview (`plan.json` + `Screenshot:` timeline) lights up cleanly from Turn 1.

**MCP App Panels (Default OFF — Opt-In Only):** Do **NOT** automatically call `superswarm_live_card` or `open_superswarm_observatory` during `/superswarm` or `/swarmpro`! Keep the default experience 100% native Antigravity Swarm (`plan.json` + `Screenshot:` timeline + native Swarm UI). **ONLY** call them when the user explicitly requests them (e.g., `"打开 SuperSwarm 面板"`, `"show live card"`, or flags `--panel` / `--card` / `--observatory`), OR when the user opens `SuperSwarm` manually from the sidebar / `+` menu. Whenever explicitly called from a conversation, invoke them **AFTER** `swarm{action:"add"}` + `plan.json` complete, and **ALWAYS pass the real current `Conversation ID` as `swarm_id`** (never `{}` and never a literal placeholder like `<conversation_id>` or `current`):
- `call_mcp_tool(ServerName="superswarm_superswarm", ToolName="open_superswarm_observatory", Arguments={"swarm_id": "<ACTUAL_CONVERSATION_ID>"})` (opens/refreshes the right side-pane Observatory)
- `call_mcp_tool(ServerName="superswarm_superswarm", ToolName="superswarm_live_card", Arguments={"swarm_id": "<ACTUAL_CONVERSATION_ID>"})` (renders the inline 4-state progress card in chat)

---

## 1. Tiered Concurrency Sizing (`+ / ++ / +++` — No Hard Software Cap!)

Parse the user's invocation flag right after `/superswarm` (or `/swarmpro`) before splitting work:

| Invocation | Tier | Active Task Workers | Recommended Pattern |
| :--- | :--- | :--- | :--- |
| `/superswarm + <task>` / `/superswarm plus <task>` | **Plus (`+`)** | **6–8** | Daily features, single-repo API + UI + tests + QA |
| `/superswarm <task>` / `++` / `pro` / `turbo` / `狂暴` | **Pro (`++`)** | **8–16** | Full-stack, cross-platform, multi-module sprints (sweet spot) |
| `/superswarm +++ <task>` / `ultra` / `超载` | **Ultra (`+++`)** | **16–32** (wave-pooled **50–100+**) | Monolith migrations, deep research sweeps, large batch audits |
| `/superswarm <N> <task>` / `max` / `uncapped` / `不设限` | **Uncapped (`<N>`)** | **Follow `<N>`** (no hard cap!) | Read-only/research/audit: 30–50+ direct; writers: wave-pool `<= 24` |

- Counts refer to **task workers** (excluding `monitor` and `narrator`).
- **Auto-upgrade** to `pro (++)` when a task spans 3+ subsystems, and to `ultra (+++)` for massive multi-repo migrations or 20+ independent read-only slices.
- **No hardcoded ceiling:** Antigravity imposes **no hard horizontal worker cap** (only nesting depth `<= 10`). Real bottlenecks are API rate limits, `#channel` noise, host RAM/CPU build locks, and merge conflicts. When `> 32` active workers are requested, warn briefly and prefer **wave-pooling** (reuse warm `waiting` workers at `$0` idle cost) for code writers, keeping parallel compiler jobs capped (`-j4` at `pro`, `-j2` at `ultra`).

---

## 2. Collision-Free Decomposition & Hierarchical Scaling

1. **Fast orientation (1–2 read-only lookups max).** Launch the full initial roster in **Turn 1** — never block behind a solo explorer.
2. **Strict single-owner vertical slices.** List both `Owns:` and `Off-limits:` in every brief. Never put two writers on the same file.
3. **Batch sharding (`tasks` / `n`).** Spawn homogeneous groups in one call: `swarm{action:"add", name:"audit", brief:"...", tasks:["slice-1","slice-2",...]}`.
4. **Hierarchical sub-coordinators at `ultra (+++)` / `20+`.** Let domain leads spawn bounded helpers (nesting depth `<= 10`); leads integrate and report upward, and must clean up any helpers they spawned.
5. **Contract-first `[checkpoint]`.** Have one contract owner freeze shared schemas/interfaces as the first `[checkpoint]` so sibling slices move in parallel from minute 1.
6. **1:3–4 independent read-only `verifier`s.** Always re-run the **full** suite after every fix batch before posting `[done]`.

---

## 3. All 12 Native Antigravity Swarm Capabilities Maxed Out

| # | Native Antigravity Capability | How SuperSwarm Unlocks & Enforces It |
| :--- | :--- | :--- |
| 1 | `swarm{action:"title"}` | Named immediately on Turn 1 for a crisp Overview header |
| 2 | `plan.json` (`swarm_pane`) | Mandatory Turn-1 write + live refresh → lights up `GOAL`, `Threads`, progress bars |
| 3 | `Screenshot:` Visual Timeline | UI workers save full-window shots under their brain dir & post `Screenshot: <path> \| <caption>` |
| 4 | `swarm_wait` Zero-Token Park | Idle `waiting` workers (`Zzz`) cost `$0` and stay warm for wave reuse |
| 5 | `board.jsonl` `#seq` Ledger | Mandatory `#seq` citations (57.4% observed) instead of copy-pasted logs |
| 6 | Doorbell `@mention` Protocol | Zero CC spam; `@all` reserved strictly for swarm-wide decisions (`0.5%` observed) |
| 7 | `#channel` Partitioning | Auto-created at `>= 8` workers (`#core`, `#ui`, `#qa`) + `@#channel` cross-area asks |
| 8 | `workspace:"share"` / `"branch"` | Isolated worktrees for concurrent writers + strict Land-Before-Kill safety |
| 9 | Batch Sharding (`tasks` / `n`) | One-call fan-out across homogeneous files, modules, or audits |
| 10 | Warm Context `fork:"<member>"` | Preserves loaded files and decisions when splitting work |
| 11 | In-Place `swarm{action:"model"}` | Hot-swaps rate-limited workers with zero lost memory |
| 12 | `monitor` (`*/3 * * * *`) + `Stuck`/`Waiting` Recovery | Autonomous stall watchdog + structured recovery + stackable `/goal` overnight loop |

---

## 4. Live `Stuck` & `Waiting on @coordinator` Recovery SOP

1. **Red `Stuck` card (`@worker hit an error / last step failed`):**
   - Check `swarm{action:"status"}` and `read_board{since:<last_seen_seq>}`.
   - Quota/rate-limit error → hot-swap in-place via `swarm{action:"model"}` (never `kill` and lose context!).
   - Tool/logic error → re-brief `@worker` with exact `#seq` context. Only `kill` (after landing `share`/`branch` edits) if unrecoverably wedged.
2. **Amber `Waiting on @coordinator` card:**
   - Act immediately on the coordinator turn: answer the blocking decision, unblock the downstream `@worker`, or redistribute work across warm `waiting` peers.
3. **Server restart:** Post `@monitor resume` so its 3-minute daemon cron watchdog restarts.

---

## 5. Strict Definition of Done

1. Every required slice posted `[done]` with concrete passing evidence.
2. Every isolated `share`/`branch` change landed cleanly into the main working copy (before any `kill`).
3. Independent read-only `verifier`(s) passed the **full** suite after the final fix batch.
4. Post one final closing line `[done] <summary>` with **no `@`** so `monitor` goes dormant and Overview marks the swarm complete.
