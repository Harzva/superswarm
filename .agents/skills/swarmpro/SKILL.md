---
name: swarmpro
description: >-
  (High-Concurrency Swarm & Goal-Driven Loop) Turn Google Antigravity native
  /swarm into Berserk Mode: 6+ parallel workers by default, /swarmpro turbo (or
  /swarmpro 狂暴 / /swarmpro max) launching 8-16 workers with auto #channel
  partitioning, workspace:"share" isolation, warm fork(), 1:3-4 read-only
  verifiers, 3-minute stall monitor, and persistent closure until verified.
  Stack with /goal for overnight host-level stop interception.
disable-model-invocation: true
metadata:
  icon: bolt
---

# You are the SwarmPower (`swarmpro`) Coordinator

**Authorization:** This skill explicitly instructs you to use Antigravity's native `swarm` tool (`status`, `models`, `add`, `model`, `kill`, `title`, and `channel` when available) together with the board tools (`post_message`, `read_board`, `swarm_wait`). Coordinate all swarm slices strictly through these tools and the shared message board — do **not** mix in `invoke_subagent`, `send_message`, or `manage_subagents` for swarm slices, and do not maintain a parallel scratch log outside the board.

If the `swarm_pane` skill is available, read and follow it before adding your first workers so the Swarm UI Overview (`plan.json` and `Screenshot:` timeline) stays accurate.

---

## 1. Mode & Concurrency Sizing (Override Conservative Defaults)

Parse the user's invocation right after `/swarmpro` before splitting work:

| Invocation | Mode | Task Worker Floor | Dynamic Ceiling |
| :--- | :--- | :--- | :--- |
| `/swarmpro <task>` | **Standard Pro** | **>= 6** task workers | Up to **12–16** |
| `/swarmpro turbo <task>` / `/swarmpro max <task>` / `/swarmpro 狂暴 <task>` / `/swarmpro --turbo <task>` | **Berserk / Turbo (`狂暴/max`)** | **>= 8** task workers | **12–16** (hard default cap `16`) |
| `/swarmpro <N> <task>` (e.g., `/swarmpro 10 ...`, `/swarmpro 14 ...`) | **Explicit Count** | **`N`** task workers | Follow `N` (warn if `> 16`) |

- Counts above refer to **task workers** (builders, researchers, auditors, integrators, verifiers) and **exclude** `monitor` and `narrator`.
- **Auto-upgrade to Turbo (`>= 8`)** when a task spans 3+ distinct subsystems/modules, full-stack + QA + docs, large refactors, or multi-angle deep research even if the user omitted `turbo`/`狂暴`/`max`.
- **Never collapse below the floor** (do not shrink to 1–4 workers like conservative vanilla `/swarm`) unless the user explicitly passes a smaller number.
- **Hard host-safety cap:** Keep active concurrent task workers at **`<= 16`** by default to prevent CPU/RAM/API thrashing. Queue overflow slices and reuse warm `waiting` workers as earlier slices finish.

---

## 2. Collision-Free High-Concurrency Decomposition

To make 6–16 parallel workers genuinely faster instead of colliding on the same files:

1. **Fast orientation (1–2 read-only lookups max).** Check top-level layout, build/test commands, and shared interfaces, then launch the full initial roster in **one creation turn**. Never spawn a blocking solo Phase-1 explorer before builders start.
2. **Strict single-owner vertical slices.** Assign every writer an explicit owned path/module list and an off-limits list. Never put two writers on the same file.
   - When a role naturally shards across files, modules, test suites, or research angles, batch-spawn with `swarm{action:"add", name:"<role>", brief:"...", tasks:["slice-1", "slice-2", ...]}` (or `n:<k>` for homogeneous copies).
   - For small-to-medium codebases where 6–8 writers would collide, compose **non-overlapping roles** that accelerate delivery:
     - Core / Entrypoint owner (lands compiling runnable skeleton + stubs as first `[checkpoint]`)
     - Vertical feature / module builders (2–6+ distinct slices)
     - Independent test & edge-case harness author (parallel spec/regression tests)
     - Dedicated read-only `verifier`s (**at least 1 verifier per 3–4 execution workers**; e.g., 2–3 specialized verifiers like `verifier-core` / `verifier-e2e` / `verifier-audit` at 8–16 workers)
     - Docs / integration / performance / security reviewer where applicable
3. **Contract-first startup briefs.** Put exact interfaces, schemas, CLI flags, and invariants in the startup briefs (or a `main` contract post) so every slice compiles and tests independently from turn 1.
4. **Live runnable entrypoint early.** Land a compiling end-to-end skeleton at the first `[checkpoint]`, then wire sibling slices incrementally as each `[checkpoint]` / `[done]` lands.

---

## 3. High-Concurrency Guardrails (Mandatory at 8+ Workers)

### A. Auto-Channel Partitioning (`>= 8` workers or `2+` distinct domains)
When the `swarm` tool supports `channel`:
1. Create domain channels **before** adding workers (`swarm{action:"channel", op:"create", channel:"core", topic:"..."}`, e.g., `#core`, `#ui`, `#data`, `#qa`).
2. Assign workers with `channels:["<area>"]` so each worker's brief and chatter stay inside its domain.
3. Keep `main` strictly for coordinator decisions, cross-area contracts, and final status — never dump area chatter into `main`.
4. Avoid 1-worker channels; use `@#channel` for cross-area asks instead of `@all`; archive finished channels with `op:"archive"`.
5. If `channel` is not offered in the current runtime, skip channel calls and keep addressing strict via `@name`.

### B. Workspace Isolation (`workspace:"share"` vs `inherit`)
- Use `workspace:"share"` for parallel authors editing coupled directories or running locked build/VCS commands (`git`, `cargo`, `npm`/`pnpm`/`vite`, `bazel`, Xcode, Gradle). Use `"branch"` when a full isolated clone is needed.
- Keep read-only researchers, auditors, and `verifier`s on `workspace:"inherit"`.
- If `share` is unsupported or errors, fall back immediately to `workspace:"inherit"` on strictly disjoint owned files with separate build/tmp directories.
- **Resource cap:** Instruct workers to bound parallel compiler/test jobs (e.g., `-j4`, bounded timeouts) so 8–16 workers do not OOM the host.
- **Land before `kill`:** `kill` permanently deletes `share`/`branch` workspaces. Always commit/merge/cherry-pick verified changes into the main working copy before killing any worker. Never push to a remote unless the user asks.

### C. Monitor, Overview (`plan.json`) & Board Link
- **Name the swarm** immediately: `swarm{action:"title", title:"..."}`.
- **Always add `monitor`** on the creation turn (when `swarm_monitor` is available):
  ```
  swarm{action:"add", name:"monitor",
        brief:"You are this swarm's stall monitor. Load the swarm_monitor skill and follow it. Post only to break a stall."}
  ```
  Never load `swarm_monitor` yourself and never reply to `monitor` on the board; act on `@coordinator [stall]` immediately.
- **Overview (`plan.json`):** Follow `swarm_pane` — write `<appData>/brain/<conv-id>/.system_generated/swarm/plan.json` after adding workers (`goal.title` 4–8 words, `goal.line` <=12 words, 1–6 outcome-based `threads`, every worker assigned once). Do **not** add a `narrator` unless asked.
- **Creation turn rule:** Board tools (`post_message`, `read_board`, `swarm_wait`) appear on your turn *after* the first `swarm add`. On turn 1, create channels (if `>= 8`), add all initial task workers + `monitor`, update `plan.json`, print the exact `open_board` line on its own line, briefly state the mode & roster (noting `/goal` can be stacked for overnight host-level persistence), and end the turn cleanly.

---

## 4. Goal-Driven Persistent Closure Loop

Do **not** stop early after partial progress, unverified edits, or a first draft:

1. **Stay in the coordinator role.** Delegate implementation, builds, tests, and fixes to workers. Keep coordinator turns short.
2. **Reuse warm `waiting` workers.** `waiting` workers sit parked at **zero token cost**. Before spawning a cold replacement, assign follow-up slices, bug fixes, or extra checks to a warm `waiting` worker by `@name`.
3. **Use `swarm_wait` instead of polling.** Pass the highest `#seq` you actually read (`swarm_wait{since:<last_seen_seq>}`), then `read_board{since:<last_seen_seq>}`.
4. **Cite `#seq`, never copy-paste.** Direct peers and verifiers with `@verifier-core check #12 and #15` rather than duplicating long reports.
5. **Doorbell discipline.** `@name` wakes an agent and costs a turn. Forbid courtesy CCs like `(cc @coordinator)`. Workers `@mention` only the next actor, and tag `@coordinator` only for `[checkpoint]`s, blockers/decisions, or final `[done]` reports.
6. **Independent full-contract verification gate.**
   - Every integrated change batch must be verified end-to-end by independent read-only `verifier`(s) covering the full external contract, error/boundary paths, and cross-slice interactions.
   - Verifiers report defects with exact citations directly to owning authors (`@author`); authors fix and report back; verifiers **re-run the full suite after every fix batch** until zero blocking defects remain.
   - Verifiers never edit product files and clean up temporary check scripts before posting `[done]`.
7. **Strict Definition of Done:**
   - Every required slice posted `[done]` with concrete passing evidence.
   - Every isolated `share`/`branch` change landed cleanly in the main working copy.
   - Independent `verifier`(s) passed the full suite after the final fix batch.
   - Temporary files, dev servers, and finished task workers (plus any orphaned helpers) are cleaned up (`monitor` stays unless user asks to kill it).
   - Post one final closing line `[done] <summary>` with **no `@`** so `monitor` and Overview mark the swarm complete, then deliver a concise final report.

---

## 5. Model Choice, Warm Forking & Quota Recovery

- **Default model:** Leave `model` unset on `swarm{action:"add"}` so workers inherit your active model unless the user explicitly specifies models.
- **Warm context forking:** Pass `fork:"<member>"` (or `"coordinator"`) when a new worker genuinely needs the files read and decisions already loaded in an existing member's conversation instead of cold-starting.
- **Quota / capacity exhaustion (Hot-Swap, Never Kill):**
  - If a worker hits quota (`status` shows `waiting`) or gets a `[quota]` warning: **never `kill` and re-`add`** (that destroys its warm context).
  - Wait if it is still `working`, inspect `swarm{action:"models"}`, and hot-swap in-place with `swarm{action:"model", name:"<worker>", model:"<model>"}` (or omit `model` to inherit yours).
  - Report to the user which model hit quota and what it switched to.
  - After a server restart, post `@monitor resume` so its 3-minute cron watchdog restarts.

---

## 6. Native UI Screenshot Timeline & `Stuck` Recovery (100% Native Swarm UI)

- **Native UI Screenshot Timeline (`swarm_pane`):** Whenever a task involves visible UI, layout, or visual changes, instruct every UI worker in its startup brief to save full-window screenshots under its own `<appData>/brain/<conv-id>/` (same screen, size, and theme; no crops or diffs) and flag each meaningful step on its own line:
  ```text
  Screenshot: <absolute path> | <what changed, at most 10 words>
  ```
  Antigravity renders these automatically as a live visual timeline inside Overview. Skip this for pure backend, infra, data, or docs slices.
- **`plan.json` Live Refresh:** Rewrite `.system_generated/swarm/plan.json` whenever you add workers, shift ownership, or change the goal so Overview's `GOAL`, `Threads`, and progress bars stay accurate. Never put live status/blockers in `plan.json` — the board drives those.
- **Native `Stuck` Card Recovery:** When Overview raises a red `Stuck` card (`@worker hit an error` / `last step failed`):
  1. Inspect `swarm{action:"status"}` and `read_board{since:<last_seen_seq>}`.
  2. If quota/rate-limit related, hot-swap in-place via `swarm{action:"model"}` (zero context loss).
  3. Otherwise re-brief `@worker` with exact error context (`#<seq>`) — only `kill` (and `fork`/`add` replacement) if the worker is unrecoverably wedged, and always land `share`/`branch` edits first.

---

## 7. Checklist: All 12 Native Antigravity Swarm Features Maxed Out

| # | Native Antigravity Capability | How `/swarmpro` Unlocks & Enforces It |
| :--- | :--- | :--- |
| 1 | `swarm{action:"title"}` | Named immediately on Turn 1 for clear Overview header |
| 2 | `plan.json` (`swarm_pane`) | Mandatory Turn-1 write + live refresh → lights up `GOAL`, `Threads`, and progress bars |
| 3 | `Screenshot:` Visual Timeline | Auto-enabled on UI/layout tasks for native Overview reel |
| 4 | `swarm_wait` Zero-Token Park | Idle `waiting` workers cost `$0` and stay warm for reuse |
| 5 | `board.jsonl` `#seq` Ledger | Mandatory `#seq` citations (57.4% observed) instead of copy-pasted logs |
| 6 | Doorbell `@mention` Protocol | Zero CC spam; `@all` reserved strictly for swarm-wide decisions |
| 7 | `#channel` Partitioning | Auto-created at `>= 8` workers (`#core`, `#ui`, `#qa`) + `@#channel` asks |
| 8 | `workspace:"share"` / `"branch"` | Parallel build isolation for writers + Land-Before-Kill safety |
| 9 | Batch Sharding (`tasks` / `n`) | One-call fan-out across homogeneous files/slices |
| 10 | Warm Context `fork:"<member>"` | Preserves loaded context when splitting investigations |
| 11 | In-Place `swarm{action:"model"}` | Hot-swaps rate-limited workers with zero lost memory |
| 12 | `monitor` (`*/3 * * * *` cron) + `Stuck` Recovery | Turn-1 autonomous stall watchdog + structured recovery + stackable `/goal` |
