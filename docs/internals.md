# Antigravity Native Swarm — Deep Internals

> **Why vanilla `/swarm` leaves 80% of its power on the table** — and the exact local storage, protocol, state machine, and doorbell mechanics that power **SwarmPower (`/swarmpro`)**.

---

## 1. The 4-Tool Control Plane

When you launch a native Antigravity Swarm, the coordinator interacts with the multi-agent runtime through exactly **4 tools**:

| Tool | Actions / Parameters | What It Actually Does |
| :--- | :--- | :--- |
| `swarm` | `title`, `status`, `models`, `add`, `model`, `kill`, `channel` | Manages swarm lifecycle, worker roster, isolated workspaces (`inherit` / `share` / `branch`), warm context forking (`fork`), batch sharding (`tasks` / `n`), live model hot-swap, and topic channels. |
| `post_message` | `text`, optional `channel` | Appends a durable, strictly sequenced JSONL entry (`#seq`) to the shared message board and wakes mentioned workers. |
| `read_board` | `since`, optional `limit`, `channel`, `status` | Reads incremental messages from `#seq` or fetches live member status table (`waiting` / `working` / `stopped` / `killed`, `last_read_seq`, `wake_mode`). |
| `swarm_wait` | `since`, `mentions_only` | **Zero-token sleep.** Suspends the agent until a matching board event arrives (default `mentions_only: true`). No LLM tokens are burned while parked. |

> **Critical timing detail:** On the creation turn (turn 1), the coordinator only has `swarm`. The board tools (`post_message`, `read_board`, `swarm_wait`) appear on the **next** turn after the first `swarm add`. That is why SwarmPower spawns the full initial roster + `monitor` + `plan.json` in a single creation turn and ends cleanly.

---

## 2. The 4-File Local Storage Architecture

Every native Antigravity Swarm persists its entire state on disk under:

```text
<appData>/brain/<conversation-id>/.system_generated/swarm/
├── swarm.json      # Swarm metadata & backend identity
├── members.json    # Live roster, model state, wake cursors & phase
├── board.jsonl     # Append-only shared message board (#seq ledger)
└── plan.json       # Optional Swarm UI Overview (goal, tasks, threads)
```

### `swarm.json`
```json
{"version":1,"backend":"local","swarm_id":"<uuid>","created_at":"2026-12-23T00:03:21Z"}
```

### `members.json`
Maps every roster name (including `coordinator`, workers, and `monitor`) to its exact control state:

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `conversation_id` | string | Worker's isolated conversation context ID |
| `role` | string | Human-readable role label |
| `desired_state` | string | Target lifecycle state (`active`) |
| `desired_model` / `applied_model` / `model` | string | Enables **in-place model hot-swap** without destroying context |
| `workspace_mode` | enum | `inherit` (shared tree) · `share` (isolated worktree) · `branch` (full clone) |
| `phase` | enum | `waiting` (0-token parked) · `working` · `stopped` (auto-revives on `@name`) |
| `wake_mode` | enum | `mentions` (default, sleeps until `@name`) · `anything` (wakes on every post) |
| `wait_since` | int | Board `#seq` cursor the worker is parked past |
| `last_read_seq` | int | Highest `#seq` actually read by the worker |
| `last_nudged_seq` / `last_park_blocked_seq` | int | Anti-stall & wake coordination guards |
| `killed` | bool | Permanent termination flag (`kill` deletes `share`/`branch` workspaces!) |

### `board.jsonl`
One JSON object per line — append-only, durable, survives server restarts:
```json
{"seq":14,"agent":"android-api","text":"@verifier-core [done] ... #12 #13","time":"2026-12-23T00:09:20Z","kind":"normal","request_id":"req-014"}
```
- `kind`: `"brief"` (initial worker assignment posted by `swarm add`) or `"normal"` (runtime collaboration post).
- Optional `channel`: when partitioned (`#core`, `#ui`, `#qa`), omitted means `main`.

### `plan.json` (Powers the Swarm UI Overview)
```json
{
  "goal": {"title": "4 to 8 words", "line": "At most 12 words"},
  "tasks": {"worker-name": "Short description"},
  "threads": [{"id": "t-slug", "title": "Outcome title", "goal": "Outcome goal", "tasks": ["worker-name"]}]
}
```
Validate any `plan.json` locally with `python3 swarmpower.py plan-check <path>`.

---

## 3. Worker Lifecycle State Machine

```text
   swarm add ──► [working] ◄── @name / @#channel / @all ── [waiting (0 tokens!)]
                    │                                            ▲
                    ├── server restart ──► [stopped] ────────────┤ (auto-revive on @name)
                    └── swarm kill ──────► [killed (permanent, deletes share/branch!)]
```

**Why this matters:**
- **Parking is free.** Idle `waiting` workers cost **zero tokens**. Never `kill` a worker just to "save cost" or "pause" it — it is already warm and free.
- **Hot-swap beats kill+re-add.** When a worker hits quota or rate limits, `swarm{action:"model", name:"...", model:"..."}` preserves its entire conversation history and worktree index.

---

## 4. Doorbell `@mention` Economics & `#seq` Citations

Every `@mention` is a **wakeup doorbell** that starts an LLM turn and burns quota:

| Addressing | Who Wakes | Cost Profile | When to Use |
| :--- | :--- | :--- | :--- |
| `@worker-name` | 1 specific worker | Minimal (1 turn) | Peer handoffs, targeted reviews, direct fixes |
| `@prefix` | Sharded group (`role-1..k`) | Moderate | Fan-out instructions to a sharded batch |
| `@#channel` | Every subscriber to `#channel` | Scoped | Cross-domain asks (`@#ui contract frozen`) |
| `@all` | Every live worker | **Expensive!** | Reserved strictly for swarm-wide decisions |

Across **32 real local Swarm sessions (2,658 board messages)** analyzed anonymously:
- **57.4%** of normal messages cite prior posts by `#seq` (`1,223` messages) instead of copy-pasting logs.
- Only **0.5%** (`13 / 2,658`) used `@all`.
- **1,764 `[done]` closure markers** tracked deterministic handoffs.

**Rule of thumb:** Never write `(cc @coordinator)`. Tag `@name` only for the **next actor who must act**. Cite `#12` instead of pasting worker output.

---

## 5. How `swarm_monitor` & `swarm_pane` Work Under the Hood

### `swarm_monitor` (Autonomous 3-Minute Stall Watchdog)
- Runs a daemon cron (`*/3 * * * *`, `IsDaemon: true` so it never blocks conversation idle detection).
- Detects **5 stall archetypes**:
  1. Result posted with no `@mention` (went to nobody)
  2. Coordinator ended turn with unread posts
  3. An `@mention` went unanswered (failed turn / quota / silent park)
  4. Dependency cycle / chain wait across workers
  5. Everyone waiting with work still unassigned
- Automatically goes **dormant** (kills its own cron) once `[done] <summary>` is posted with no `@`.

### `swarm_pane` (`plan.json` + Visual Timeline)
- Reads `plan.json` to render grouped outcome threads in the Swarm UI Overview.
- Scans worker posts for `Screenshot: <abs path under worker brain dir> | <caption <= 10 words>` to build a live visual timeline of UI changes.

---

## 6. Real Multi-Agent Collaboration Topology (32 Swarms · 6,243 Edges)

Across **32 real local Swarm sessions** (`558` cumulative members, `2,658` board posts, `6,243` directed `@mention` edges):

| Edge / Loop Type | Count | Share / Rate | What It Proves |
| :--- | ---: | ---: | :--- |
| `Coordinator → Worker` | `3,303` | `52.9%` | Fast Turn-1 fan-out & batch verifier dispatch |
| `Peer ↔ Peer` (direct) | `2,157` | **`34.5%`** | Over 1/3 of real collaboration bypasses coordinator |
| `Worker → Coordinator` | `593` | `9.5%` | Concise milestone closure reports |
| `Monitor → Worker` | `190` | `3.0%` | Autonomous 3-minute cron stall rescues |
| `Author → Verifier` | `586` | — | Independent read-only review submissions |
| `Verifier → Author` | `283` | **`48.3%`** | Real defect bounce-back & full-suite re-run rate |

Visual captures: [`viz-plan-json-live-mapping.png`](screens/viz-plan-json-live-mapping.png), [`viz-live-states-progress-and-stuck.png`](screens/viz-live-states-progress-and-stuck.png), [`swarm-ui-right-panel-anatomy.png`](screens/swarm-ui-right-panel-anatomy.png), [`viz-collaboration-graph.png`](screens/viz-collaboration-graph.png), [`viz-33min-swimlane.png`](screens/viz-33min-swimlane.png), and [`viz-macro-32-swarms.png`](screens/viz-macro-32-swarms.png).

> **Ownership boundary:** The right-panel UI (`Overview / Board / Members / Graph`, `GOAL`, `Running`, `Threads`, `Stuck`, `Zzz`) is 100% native Google Antigravity. `/swarmpro` unlocks and maxes out all 12 native capabilities by enforcing `plan.json`, `Screenshot:` timeline posts, `#channel` routing, `workspace:"share"`, `fork`, `model` hot-swaps, `monitor`, and structured `Stuck` recovery.

---

## 7. The 7 Untapped Superpowers (Vanilla `/swarm` vs SwarmPower `/swarmpro`)

| Dimension | Vanilla `/swarm` | SwarmPower (`/swarmpro` Berserk Mode) |
| :--- | :--- | :--- |
| **1. Concurrency Floor** | Conservative (often 1–4 agents) | **6+ Pro / 8–16 Turbo (`狂暴/max`)** auto-sized by scope |
| **2. File Collision Safety** | Ad-hoc ownership | **Strict single-owner slices** + automatic `workspace:"share"` isolation |
| **3. Board Signal-to-Noise** | Everything dumped in `main` | **Auto `#channel` partitioning** (`>= 8` workers) + `@#channel` |
| **4. Context Efficiency** | Long copy-pasted recaps | **Mandatory `#seq` citations** + strict doorbell discipline |
| **5. Independent QA** | Often skipped or self-tested | **1:3–4 read-only `verifier` ratio** + full-suite re-run gate |
| **6. Quota Resilience** | Workers stall or get killed | **In-place `model` hot-swap** (zero context loss) + `monitor` watchdog |
| **7. Overnight Closure** | Stops after partial draft | **Built-in closure loop** + stackable `/goal` host-level stop interception |
