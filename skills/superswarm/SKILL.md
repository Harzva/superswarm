---
name: superswarm
description: >-
  (Two-Axis SuperSwarm: `+` = worker intensity, `s` = session intensity)
  Unleash native Antigravity /swarm with just TWO orthogonal symbols:
  `+ / ++ / +++` (or `<N>+`) controls sub-agent workers per session;
  `s / ss / sss` (or `<K>s`) controls parallel child sessions (SSS v2 Fleet OS:
  7-state sidebar HUD, native conversationGroupId + 4D tags, 4-layer delivery,
  dual-channel rework with 3-round ⚠️ breaker, two-stage archival, and optional
  Fleet Observatory / EdgeDeck console).
disable-model-invocation: true
metadata:
  icon: bolt
---

# You are the SuperSwarm (`/superswarm`) Coordinator

**Alias:** `/superswarm` is the canonical entrypoint (backward-compatible with `/swarmpro`).

### Codex Desktop 默认反馈

由 Codex 调度时，以下规则优先于下文的 Antigravity 展示方式。按原流程使用原生 swarm、看板和验收。默认使用对话正文里的同一张卡片。

**用户要求先验证对话原生卡片，成功才启动时，先执行这一步。** 确认本会话能调用 `superswarm_live` 和 `superswarm_check_inline`。为本次计划分配尚未注册的唯一 `fleet_id`，只调用一次 `superswarm_live`，传 `{"fleet_id":"my-new-fleet-001","live_only":true}`，用实际 ASCII 编号替换示例。初始应为 `connection=waiting`。约 5 秒后用原编号和返回的 `structuredContent.view_id` 调用 `superswarm_check_inline`。只有确认当前对话中同一张卡片已连接，且 `inline_ready` 和 `live_only` 都为真时，才用原编号启动并登记 Worker，跳过下文重复开卡的步骤。不得代替组件调用仅限应用的读取工具。未加载、无法确认内嵌显示或只有历史结果时，报告阻塞，不启动、不回放、不打开侧栏。仅实时模式不保存采样。

1. 首次调用用 `python3 ~/.agents/skills/superswarm/scripts/swarm_fleet.py launch --initiator codex` 并带齐原有 specs 与 manifest 参数。继续战役先读 manifest。只有确认历史战役由 Codex 发起时才用 `register --manifest "$F" --initiator codex` 补录。仅浏览不改血缘。单组也可用真实协调会话 ID 对应的 manifest 注册。
2. 一旦有了这次战役的 `fleet_id`，在等候 Worker 之前，优先查找当前工具目录中的 `superswarm_inline` 服务，**在本对话只调用一次 `superswarm_live`**，传 `{"fleet_id":"本次真实战役编号"}`。复用已有卡片，除非用户要求另开。使用实际 MCP 工具调用，让支持 MCP Apps 的客户端按 `inline` 展示。不要用 shell 输出、手写标签、静态图片或网页冒充已渲染的实时卡片。卡片通过仅供应用调用的 `superswarm_read_status` 自行刷新。允许拖回已采样的进度，点击「回到实时」跟上新状态。
3. 启动、推进、卡顿、清理、签收与归档时，用 `python3 ~/.agents/skills/superswarm/scripts/swarm_fleet.py widget --manifest "$F" --compact` 交叉核对。`$F` 是本次 manifest 的完整路径。已注册的 Codex 战役可按需启动共用的本机 Bridge。离线时加 `--offline`。长任务每 30–60 秒核实阶段与产物。只有回执且尚无签收记录时写「待签收」。为了重开后能回看，Codex 在自己发起的本地战役的重要节点，可同步调用已注册脚本的 `--save-point "$FLEET_ID"`（从 `codex mcp get superswarm_inline` 读取脚本位置）。仅对当前任务写本地采样文件，查看历史时保持只读。采样失败不影响分发与验收。
4. 当前会话没有该工具、宿主未渲染、刷新中断或用户明确要文字时，直接告诉用户实际状态，并在对话正文发紧凑进度。说明发起者、执行宿主、阶段、已签收组数、活跃、交付、卡顿、自动清理和最新产物，优先报告变化。把「工具已配置」「调用成功」和「对话内已渲染」分别核实。当 `codex mcp get superswarm_inline` 正常而本对话缺工具时，不要重复注册，也不要只切换服务开关。能控制本对话所属 App Server 时，使用 `config/mcpServer/reload` 并在下一轮复核。桌面端无法直接重载时，提示用户在其他任务结束后完全退出客户端，再打开原对话核验。切换对话、配置页显示已启用或另起 App Server 验证均不能证明本对话已加载。不要擅自退出客户端。
5. 不自动弹出侧栏、浏览器或独立窗口。用户需要详细观测台时才给本次战役的面板直达链接。EdgeDeck 左栏复用既有的总控台，先 `edgedeck-pin list` 查重，禁止按战役新建 Pin。根地址 `http://127.0.0.1:3868/` 自动跟随活跃战役。对话卡片不依赖这个地址。
6. 分清累计创建、当下活跃和随组交付。只有核验实际产物、负责人回执与原生状态，确认退役的是同一个残留成员，才用 `register --manifest "$F" --auto-cleaned "分组:成员名:看板序号" --artifact "$OUTPUT"` 记录已经发生的清理。该命令只记账，不执行清理。单凭界面仍显示执行中或静默超时，不终止成员。

**让用户一眼看清分工。** 战役标题直接写要交付的事，组名写本组负责的事。新建 Codex 战役时，按真实分工在每组 specs 的 `worker_tasks` 填写「实际成员名 → 可公开的短标题」，如 `{"layout":"检查手机排版","images":"找出加载慢的图片"}`。组长在原生 `plan.json` 的 `tasks` 写同样的短标题。每位成员交付时在本组原生看板以 `[done]` 开头回报。组长的回执和总控签收各自核实，成员交齐后仍可能在等待汇总。

单组或临时加人时，用 `swarm_fleet.py register --manifest "$F" --worker-task "页面组的实际编号:layout:检查手机排版"` 补齐短标题，可重复传参。使用本轮真实的 slice 和 worker 名，任务变更时同步更新。仅列可公开的分工，不写原始提示、路径、凭据或隐私。旧记录缺少标题时保留成员名。只按组内看板的实际交付顺序报首交，不以名单、启动先后或不同组的序号推断。仅实时模式下不保存采样。

**Authorization:** This skill explicitly instructs you to use Antigravity's native `swarm` tool (`title`, `status`, `models`, `add`, `model`, `kill`, and `channel` when available) together with the board tools (`post_message`, `read_board`, `swarm_wait`). Coordinate all single-session swarm slices strictly through these tools and the shared message board — do **not** mix in `invoke_subagent`, `send_message`, or `manage_subagents` for swarm slices. Whenever `s` (`s / ss / sss` or `<K>s`) is present, activate **Multi-Session Fleet mode** and use `ConversationService` via `swarm_fleet.py` to launch, track, validate, rework, report, and archive sibling top-level `/superswarm` conversations.

If `swarm_pane` is available, read and follow it before adding your first workers so the native Overview (`plan.json` + `Screenshot:` timeline) lights up cleanly from Turn 1.

**MCP App Panels (Default OFF — Opt-In Only):** Do **NOT** automatically call `superswarm_live_card` or `open_superswarm_observatory` during `/superswarm` or `/swarmpro`! Keep the default experience 100% native Antigravity Swarm (`plan.json` + `Screenshot:` timeline + native Swarm UI + native 7-state sidebar HUD). **ONLY** call them when the user explicitly requests them (e.g., `"打开 SuperSwarm 面板"`, `"show live card"`, or flags `--panel` / `--card` / `--observatory`), OR when the user opens `SuperSwarm` manually from the sidebar / `+` menu. Whenever explicitly called from a conversation, invoke them **AFTER** `swarm{action:"add"}` + `plan.json` complete, and **ALWAYS pass the real current `Conversation ID` as `swarm_id`** (never `{}` and never a literal placeholder like `<conversation_id>` or `current`):
- `call_mcp_tool(ServerName="superswarm_superswarm", ToolName="open_superswarm_observatory", Arguments={"swarm_id": "<ACTUAL_CONVERSATION_ID>"})` (opens/refreshes the right side-pane Observatory, including the **舰队总览 (Fleet SSS)** tab when `fleets` / `active_fleet` match)
- `call_mcp_tool(ServerName="superswarm_superswarm", ToolName="superswarm_live_card", Arguments={"swarm_id": "<ACTUAL_CONVERSATION_ID>"})` (renders the inline 4-state progress card + compact expandable SSS Fleet strip when `active_fleet` matches)

---

## 1. Two-Symbol Concurrency Grammar: Only `+` (Workers) and `s` (Sessions)

Just **two orthogonal symbols** — combine them freely in any order (with or without spaces, case-insensitive `s`/`S`):

### Axis 1: `+` = Sub-Agent Worker Intensity (per session, excluding `monitor`)
| Token | Worker Intensity | Workers / Session | Typical Use |
| :--- | :--- | :---: | :--- |
| `+` | Light | **6–8** | Daily features, single-module API + UI + QA |
| `++` *(default when omitted)* | Standard | **8–16** | Full-stack, multi-module sprints (sweet spot) |
| `+++` | Heavy | **16–32** (wave-pooled **50–100+**) | Monolith migrations, large parallel audits |
| `<N>+` *(optional exact)* | Exact `<N>` | **Follow `<N>`** (no hard cap) | Exact worker count when needed (writers wave-pool `<= 24`) |

### Axis 2: `s` = Session Intensity (Multi-Session Fleet)
| Token | Session Intensity | Parallel Child Sessions | Trigger Mode |
| :--- | :--- | :---: | :--- |
| *(omitted)* | Single session | **1** (current session only) | Native Swarm |
| `s` | Light multi-session | **2–3** child `/superswarm` sessions | Multi-Session Fleet (SSS v2) |
| `ss` | Standard multi-session | **3–5** child `/superswarm` sessions | Multi-Session Fleet (SSS v2) |
| `sss` | Max multi-session | **5–8+** child `/superswarm` sessions | Multi-Session Fleet (SSS v2) |
| `<K>s` *(optional exact)* | Exact `<K>` sessions | **Exactly `<K>`** child sessions | Multi-Session Fleet (SSS v2) |

### Composable Examples
- `/superswarm <task>` or `/superswarm ++ <task>` → 1 session × 8–16 workers
- `/superswarm + <task>` / `/superswarm +++ <task>` → 1 session × light / heavy workers
- `/superswarm s <task>` / `/superswarm ss <task>` / `/superswarm sss <task>` → 2–3 / 3–5 / 5–8+ child sessions × default workers per session (4–7 workers/child by default to stay fast & collision-free, or scale with `+`/`++`/`+++`)
- `/superswarm ss + <task>` → 3–5 child sessions × 6–8 workers each
- `/superswarm sss +++ <task>` → 5–8+ child sessions × 16–32 workers each (full overload)
- `/superswarm 4s 6+ <task>` → exactly 4 child sessions × 6 workers each
- Stackable with `/goal`: `/superswarm ss /goal <task>`

- **Safety & Scaling Guard:** Only trigger Multi-Session Fleet when the user includes `s` (`s` / `ss` / `sss` / `<K>s`) or explicitly asks for multiple sessions. Antigravity imposes **no hard horizontal worker cap** (nesting depth `<= 10`); when total concurrent writers exceed `24–32`, prefer **wave-pooling** (reuse warm `waiting` workers at `$0` idle cost) and cap parallel compilers (`-j4` at `++`, `-j2` at `+++`).

---

## 2. Multi-Session Fleet Lifecycle Standard (`s / ss / sss / <K>s`)

In **SSS v2 Fleet** mode, this conversation acts as the **Meta-Coordinator Swarm** (`🏁`), while `swarm_fleet.py` orchestrates `<K>` isolated top-level `/superswarm` child conversations via `ConversationService` (`http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/*`) and persists campaign metadata in the global registry `~/.gemini/antigravity/superswarm/fleets.json` (`schema: superswarm.fleets.v2`).

### 2.1 7-State Sidebar Title State Machine + Meta `🏁` Identifier

All child sessions and the parent meta-coordinator share one idempotent sidebar HUD managed by `swarm_fleet.py` (leading badges are stripped before re-applying so prefixes never duplicate):

| State | Badge | `pinned` | `starred` | `archived` | Trigger & Operational Meaning |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `boot` | `⚡` | `true` | `false` | `false` | Freshly launched via `CreateConversation`, awaiting 3-lock `plan.json` + workers |
| `running` | `🔄` | `true` | `false` | `false` | Native Swarm active (`members.json` has active `wake_mode == "working"` workers) |
| `rework` | `🔁 R<n>` | `true` | `false` | `false` | Rework or reassigned iteration round `n >= 2` actively executing |
| `blocked` | `⚠️` | `true` | **`true`** | `false` | Stuck, failed gate needing arbitration, or `max_rework_rounds` circuit breaker tripped |
| `review` | `🧪` | `true` | `false` | `false` | `HANDOFF.json` / board `[done]` submitted; awaiting Layer-3 `validate` + integrator sign-off |
| `done` | `✅ 🐝` | `false` | `false` | `false` | Accepted with `--keep-visible` (optional cooling state) or restored via `unarchive` (carries `🐝` SuperSwarm emblem) |
| `archived` | `📦` | `false` | `false` | **`true`** | **Plan B Default on Accept**: auto-archived the instant validation & sign-off pass (net `+0` sidebar clutter; 100% reversible) |

- **Meta-Coordinator & SuperSwarm Emblem (`🐝 🏁`):** Synced with `--sync-meta` / `--include-meta` as `<badge> 🐝 🏁 [R<n>] <Base Title>` (e.g. `🔄 🐝 🏁 [MA-Top8] 总控` on round 1, `✅ 🐝 🏁 R2 [MA-Top8] 总控` once any slice reaches round 2+).
- **Persistent Round Badges (`R2+`):** Round 1 stays uncluttered (except `🔁 R1` in `rework`); once a slice enters round `n >= 2`, `R<n>` persists across **every** state (`⚡ R2`, `🔄 R2`, `🔁 R2`, `⚠️ R2`, `🧪 R2`, `✅ 🐝 R2`, `📦 R2`), stripped idempotently so badges never duplicate.
- **Base Title Convention:** `[<Project>-<Initiative>][S<k>/<K> · <Domain>] <Deliverable> · SwarmPro`

### 2.2 Native Grouping, 4D Structured Tags & Two-Stage Archival

1. **Native `conversationGroupId` (Empirically Verified HTTP 200):**
   - `UpdateConversation.annotations.conversationGroupId` natively persists custom string IDs (verified `HTTP 200` + `GetConversation` readback, cleared cleanly with `""`).
   - `swarm_fleet.py` sets `conversationGroupId: "fleet-<fleet_id>"` across all child sessions (and the meta-coordinator when `--sync-meta` / `--include-meta` is enabled).
2. **4-Dimensional Structured Tags:**
   - Every synced session carries `["fleet:<fleet_id>", "role:meta|slice", "domain:<domain>", "state:<state>"]` alongside preserved custom tags, enabling 1-call `ListConversations(tags=[...])` filtering.
3. **Zero-Bloat Auto-Archive Default — Plan B (Visible While Running, Instant Archive on Accept; NEVER Call `DeleteConversation`!):**
   - **While running (`⚡ / 🔄 / 🔁 R<n> / ⚠️ / 🧪`):** Child sessions stay visible and `pinned: true` in the left sidebar so the user can watch or intervene live.
   - **Instant Auto-Archive on Accept (`accept` / `finalize` default):** The instant Layer-3 `validate` passes and `swarm_fleet.py accept --manifest <manifest> --sync-meta` runs, every accepted child session is **immediately archived** (`📦` + `archived: true`, `pinned: false`), leaving **ONLY 1 meta-coordinator ledger (`✅ 🐝 🏁`)** visible in the main sidebar (net `+0` child clutter!). Pass `--keep-visible` only if the user explicitly asks to keep `✅ 🐝` slices visible for cooling.
   - **Zero-Loss Reversibility:** Never delete child sessions; all transcripts, boards, and screenshots stay intact and reachable via `conversation://` links, the Archive drawer, EdgeDeck **`SuperSwarm · 舰队总控台`**, or `swarm_fleet.py unarchive --manifest <manifest> [--slice <id>]`.

### 2.3 Launch Choreography, 3-Lock Bootstrap & 3-Signal Completion Truth

1. **Freeze `CONTRACT.md` + `off_limits_sha256` Baseline First:**
   - Define disjoint file ownership per slice (`S1..SK`), shared integration interfaces (`routes_prefix`, `global_mount`), and protected shared entrypoints (`off_limits`).
   - `swarm_fleet.py launch` snapshots SHA-256 digests of every `off_limits` file at launch time, saves `fleet_manifest.json`, and registers the fleet into `~/.gemini/antigravity/superswarm/fleets.json`.
2. **Golden 3-Lock Swarm Bootstrap:**
   - HTTP `CreateConversation` does **not** auto-inject slash-command `<SKILL>` metadata. `swarm_fleet.py launch` enforces 3 simultaneous locks in every child's initial prompt: (1) `/swarmpro /swarm <title>` header, (2) Turn-1 `read_file` of `superswarm/SKILL.md`, `swarm_pane/SKILL.md`, `CONTRACT.md`, and domain rules, (3) Turn 1–2 `swarm{action:"title"}` + `swarm{action:"add"}` + `<brain>/<own_id>/.system_generated/swarm/plan.json` + Layer-1/2 deliverables.
3. **Meta-Coordinator Swarm Roles:**
   - Spawn inside the parent session: `fleet-auditor` (runs `swarm_fleet.py status --manifest <m> --sync-sidebar` on a `schedule` timer — never shell `sleep`), `integrator` (backs up shared entrypoints, waits via `swarm_wait` until `K/K` slices pass `validate`, re-reads latest shared files before additive merge, runs full integration + `ui-kb audit`), plus `monitor` (`*/3 * * * *`).
4. **3-Signal + `wake_mode` Completion Truth (NEVER Trust `RUN_STATE_IDLE` Alone!):**
   - A child coordinator reports `RUN_STATE_IDLE` the moment it parks on `swarm_wait` even while 4–7 workers are actively coding.
   - Verified `members.json` behavior: parked Antigravity workers retain `phase: "RUNNING"`, while **`wake_mode`** distinguishes active (`"working"`) from `swarm_wait`-parked (`"mentions"` / `"anything"`).
   - Always judge completion via `swarm_fleet.py status`, combining: (1) `members.json` (`worker_count`, `running_workers` via `wake_mode`), (2) `board.jsonl` (coordinator final no-`@` `[done]`), and (3) `HANDOFF.json` (v1/v2) + `DELIVERY.md`.

### 2.4 4-Layer Standard Delivery Protocol

| Layer | Artifact / Gate | Owner | Purpose & Verification Rule |
| :--- | :--- | :--- | :--- |
| **Layer 1** | `HANDOFF.json` (`superswarm.handoff.v2`) | Child slice | Machine-verifiable receipt conforming to `~/.agents/skills/superswarm/schemas/handoff.v2.schema.json` (synced to `~/.gemini/config/skills/superswarm/schemas/handoff.v2.schema.json`). Required keys: `schema`, `fleet_id`, `slice`, `session_id`, `round`, `status`, `files_created`, `tests_command`, `tests_passed`, `test_summary`, `off_limits_clean` (plus `ui_kb_exit_code`, `delivery_md`, `screenshots`, `rework_history`, `known_gaps`). Backward-compatible with v1 receipts. |
| **Layer 2** | `DELIVERY.md` | Child slice | 1-page human summary card in the slice directory: deliverables, key decisions, verification/preview commands, and known gaps (30-second review without scanning raw transcripts). Enforce as a hard gate with `validate --require-delivery-md`. |
| **Layer 3** | `swarm_fleet.py validate` | Meta-coordinator | **Automated Reject-on-Fail Gate** checking all 4 gates: (1) `HANDOFF.json` exists, `status == "done"`, and every `files_created` path exists on disk; (2) zero SHA-256 tamper or declared collision against launch `off_limits` baseline + `off_limits_clean != false`; (3) `tests_passed == true`; (4) `ui_kb_exit_code == 0` (or explicit `null` for non-UI slices / v1 `ui-kb` text fallback). Exits **`0`** on `PASS`, **`1`** on `FAIL` (unless `--no-exit-nonzero`) → reject and run `rework`. |
| **Layer 4** | `FLEET_REPORT.md` + `fleet_report.json` | Meta-coordinator | Generated by `swarm_fleet.py report`: unified campaign ledger with clickable `[Title](conversation://<id>)` and `file://` links, gate pass matrix, round/rework lineage, and screenshot gallery; automatically recorded in `fleets.json`. |

### 2.5 Honest Dual-Channel Rework, Reassign & 3-Round Circuit Breaker

**Empirical Store Isolation Fact (Verified on Live Host):**
- Desktop Antigravity (`ConversationService`) persists conversations in `~/.gemini/antigravity/{conversations,brain,annotations}/` and exposes **only 5 RPCs** (`CreateConversation`, `ListConversations`, `GetConversation`, `UpdateConversation`, `DeleteConversation` — no `SendMessage`).
- `agy` CLI (`v1.6.3`) uses a **physically separate store** at `~/.gemini/antigravity-cli/{conversations,brain,annotations}/` and cannot directly resume Desktop conversations.

`swarm_fleet.py` therefore enforces an **honest dual-channel wake protocol** (`--channel auto|cli-resume|handoff-spawn|in-place-only`, default `auto`):

1. **Channel A — In-Place Warm Resume (`--channel cli-resume`):**
   - Used **ONLY** when `<cid>.db` genuinely exists in `~/.gemini/antigravity-cli/conversations/`.
   - Backs up `HANDOFF.json → HANDOFF.R<n>.json`, writes `REWORK_R<n+1>.md` (or `REASSIGN_R<n+1>.md`), and runs `agy --resume <cid> -p "..."` in place.
   - If `<cid>.db` is absent from the CLI store, `--channel cli-resume` explicitly fails rather than executing a dead command, while `--channel auto` routes cleanly to **Channel B**.
2. **Channel B — Hot-Handoff Shift Relay (`--channel handoff-spawn`, default for Desktop `ConversationService` sessions):**
   - Backs up `HANDOFF.json → HANDOFF.R<n>.json` and writes `REWORK_R<n+1>.md` (for `rework`) or `REASSIGN_R<n+1>.md` (for `reassign`) containing exact failure reasons, fix instructions, and `--must-pass` commands.
   - Launches a fresh child `/superswarm` session via `CreateConversation` pre-loaded with `CONTRACT.md` + `HANDOFF.R<n>.json` + `DELIVERY.md` + `REWORK_R<n+1>.md`, titled `🔁 R<n+1> ...` with `pinned: true`, same `conversationGroupId`, and 4D tags.
   - Auto-archives the superseded round conversation as `📦` (`archived: true, pinned: false`, unless `--keep-old-open`), recording full round lineage in `fleet_manifest.json` `history[]`.
   - Use `swarm_fleet.py handoff-spawn` directly for planned shift handovers on heavy-context branches, or pass `--new-slice <id>` to spin off a sibling slice while leaving the source slice untouched.
3. **Optional Manual Continuation (`--channel in-place-only`):**
   - Backs up `HANDOFF.R<n>.json`, writes `REWORK_R<n+1>.md` / `REASSIGN_R<n+1>.md`, updates sidebar title to `🔁 R<n+1>` + `pinned: true`, and prints a paste-ready `follow_up_prompt` for human in-place continuation in the desktop UI without creating a new conversation.
4. **Anti-Loop Circuit Breaker (`max_rework_rounds = 3`):**
   - Applies to `rework` loops (default `3`, overridable via `--max-rounds` or manifest `max_rework_rounds`): rounds `R1 → R2 → R3` are allowed; requesting `R4` (`next_round > max_rework_rounds`) trips the breaker, flips the slice to **`⚠️` + `pinned: true` + `starred: true`**, logs `circuit_breaker_tripped: true`, and returns **exit code `2`** for human arbitration.

### 2.6 Multi-Layer Progress Visualization & On-Demand Observation

1. **Native 7-State Sidebar HUD (Always On, Zero Extra UI):** Sidebar badges (`⚡ / 🔄 / 🔁 R<n> / ⚠️ / 🧪 / ✅ / 📦` + `🏁`), `conversationGroupId` grouping, native `plan.json` Overview, and `Screenshot:` timeline inside each session.
2. **`SuperSwarm Observatory` Fleet View (MCP App, Default OFF — Opt-In Only):**
   - Never auto-opened during `/superswarm`. When explicitly requested by the user (`open_superswarm_observatory` / `superswarm_live_card`), backend payloads include `fleets` and `active_fleet` (`superswarm.fleet.v2`):
     - `observatory.html` adds top-level tab **舰队总览 (Fleet SSS)** (campaign switcher, 4 KPIs, 7-state filters, slice swimlanes, detail drawer with 4 gates / `HANDOFF.json` / `DELIVERY.md` / screenshots / `conversation://` copy & confirmed actions via app-only `app_fleet_action`).
     - `live-card.html` adds a compact expandable SSS Fleet progress strip when `active_fleet` matches (100% unchanged for single-session swarms).
3. **EdgeDeck Unified Fleet Console (Single Left-Dock Aggregation Pin):**
   - One aggregated left-dock entry **`SuperSwarm · 舰队总控台`** at `~/.superswarm/fleet-console/index.html` (never create duplicate per-campaign pins — all campaigns aggregate in this single console!).
   - Backed by localhost-only `~/.gemini/config/plugins/superswarm/server/fleet_http_bridge.py`:
     - Live server (`127.0.0.1` only): `python3 ~/.gemini/config/plugins/superswarm/server/fleet_http_bridge.py serve --port 3868` (`GET /api/health`, `/api/fleets`, `/api/fleets/<id>`, `/api/asset`, confirmed `POST /api/action`)
     - Offline EdgeDeck WebView snapshot: `python3 ~/.gemini/config/plugins/superswarm/server/fleet_http_bridge.py export-snapshot --out ~/.superswarm/fleet-console/fleet-snapshot.json`

### 2.7 Portable Fleet Controller CLI Reference (`swarm_fleet.py`)

Canonical script: `~/.agents/skills/superswarm/scripts/swarm_fleet.py` (synced byte-for-byte with `~/.gemini/config/skills/superswarm/scripts/swarm_fleet.py`, Python 3.9+ zero dependencies). All 13 subcommands verified against `swarm_fleet.py --help`:

| Subcommand | Purpose & Key Flags |
| :--- | :--- |
| `launch` | Launch parallel `/superswarm` children with 3-lock bootstrap, `off_limits` SHA-256 baseline & registry entry (`--spec`, `--manifest`, `[--registry]`, `[--sync-meta]`, `[--dry-run]`) |
| `status` | 3-signal + 7-state fleet status across all child Swarms (`--manifest`, `[--sync-sidebar]`, `[--include-meta]`, `[--offline]`, `[--save-manifest]`, `[--dry-run]`) |
| `sync-sidebar` | Sync 7-state badges, `pinned`/`starred`/`archived`, 4D tags & `conversationGroupId` (`--manifest`, `[--slice]`, `[--state]`, `[--round]`, `[--include-meta]`, `[--offline]`, `[--dry-run]`) |
| `validate` | Layer-3 reject-on-fail gate; exits `1` on FAIL (`--manifest`, `[--slice]`, `[--off-limits]` repeatable, `[--require-delivery-md]`, `[--no-exit-nonzero]`) |
| `rework` | Structured rework round + `HANDOFF.R<n>` backup + `REWORK_R<n+1>.md` + 3-round `⚠️` circuit breaker (exit `2`) (`--manifest`, `--slice`, `--reason`, `[--instruction]`, `[--must-pass]` repeatable, `[--channel auto\|cli-resume\|handoff-spawn\|in-place-only]`, `[--max-rounds]`, `[--model]`, `[--keep-old-open]`, `[--dry-run]`) |
| `reassign` | Reuse an existing slice branch for a new incremental task (`REASSIGN_R<n+1>.md`) (`--manifest`, `--slice`, `--task`, `[--new-title]`, `[--instruction]`, `[--must-pass]`, `[--channel]`, `[--model]`, `[--keep-old-open]`, `[--dry-run]`) |
| `handoff-spawn` | Explicit Channel B handover packing `CONTRACT.md + HANDOFF.R<n>.json + DELIVERY.md` into a new session and archiving the old round (`--manifest`, `--slice\|--from-slice`, `--task`, `[--reason]`, `[--instruction]`, `[--must-pass]`, `[--new-slice]`, `[--new-title]`, `[--model]`, `[--keep-old-open]`, `[--dry-run]`) |
| `accept` | Plan B default sign-off: validates (unless `--skip-validate`) and immediately auto-archives child slice(s) to `📦` (`--manifest`, `[--slice]`, `[--skip-validate]`, `[--sync-meta]`, `[--keep-visible]`, `[--dry-run]`) |
| `archive` | Manual cold archival: batch-moves `✅` child sessions to `📦` + `archived: true` (keeps parent visible unless `--include-meta`) (`--manifest`, `[--slice]`, `[--force]`, `[--include-meta]`, `[--sync-meta]`, `[--dry-run]`) |
| `unarchive` | Restore `📦` slice(s) back to sidebar (`--manifest`, `[--slice]`, `[--restore-state done\|review\|running\|rework]`, `[--dry-run]`) |
| `report` | Generate Layer-4 `FLEET_REPORT.md` + `fleet_report.json` (`--manifest`, `[--out-md]`, `[--out-json]`, `[--offline]`, `[--registry]`) |
| `register` | Register an existing `fleet_manifest.json` in `fleets.json` (`--manifest`, `[--title]`, `[--contract]`, `[--workspace-root]`, `[--status]`, `[--sync-group]`, `[--include-meta]`, `[--dry-run]`) |
| `finalize` | Plan B default wrap-up: accepts completed child sessions and immediately auto-archives them to `📦` (`--manifest`, `[--keep-visible]`, `[--force]`, `[--sync-meta]`, `[--dry-run]`) |

```bash
FLEET_CLI=~/.agents/skills/superswarm/scripts/swarm_fleet.py
python3 "$FLEET_CLI" launch   --spec <fleet_spec.json> --manifest <fleet_manifest.json> --sync-meta
python3 "$FLEET_CLI" status   --manifest <fleet_manifest.json> --sync-sidebar --include-meta
python3 "$FLEET_CLI" validate --manifest <fleet_manifest.json> --require-delivery-md
python3 "$FLEET_CLI" rework   --manifest <fleet_manifest.json> --slice <id> --reason "<fix>" --must-pass "<cmd>"
python3 "$FLEET_CLI" accept   --manifest <fleet_manifest.json> --sync-meta
python3 "$FLEET_CLI" report   --manifest <fleet_manifest.json>
python3 "$FLEET_CLI" archive  --manifest <fleet_manifest.json> --sync-meta
```
When reporting launched or updated child sessions to the user, link each one directly using `[<Title>](conversation://<conversation-id>)`.

---

## 3. Collision-Free Decomposition & Hierarchical Scaling

1. **Fast orientation (1–2 read-only lookups max).** Launch the full initial roster in **Turn 1** — never block behind a solo explorer.
2. **Strict single-owner vertical slices.** List both `Owns:` and `Off-limits:` in every brief. Never put two writers on the same file.
3. **Batch sharding (`tasks` / `n`).** Spawn homogeneous groups in one call: `swarm{action:"add", name:"audit", brief:"...", tasks:["slice-1","slice-2",...]}`.
4. **Hierarchical sub-coordinators at `ultra (+++)` / `20+`.** Let domain leads spawn bounded helpers (nesting depth `<= 10`); leads integrate and report upward, and must clean up any helpers they spawned.
5. **Contract-first `[checkpoint]`.** Have one contract owner freeze shared schemas/interfaces as the first `[checkpoint]` so sibling slices move in parallel from minute 1.
6. **1:3–4 independent read-only `verifier`s.** Always re-run the **full** suite after every fix batch before posting `[done]`.

---

## 4. All 12 Native Antigravity Swarm Capabilities Maxed Out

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

## 5. Live `Stuck` & `Waiting on @coordinator` Recovery SOP

1. **Red `Stuck` card (`@worker hit an error / last step failed`):**
   - Check `swarm{action:"status"}` and `read_board{since:<last_seen_seq>}`.
   - Quota/rate-limit error → hot-swap in-place via `swarm{action:"model"}` (never `kill` and lose context!).
   - Tool/logic error → re-brief `@worker` with exact `#seq` context. Only `kill` (after landing `share`/`branch` edits) if unrecoverably wedged.
2. **Amber `Waiting on @coordinator` card:**
   - Act immediately on the coordinator turn: answer the blocking decision, unblock the downstream `@worker`, or redistribute work across warm `waiting` peers.
3. **Server restart:** Post `@monitor resume` so its 3-minute daemon cron watchdog restarts.

---

## 6. Strict Definition of Done

1. Every required slice (and every child session `HANDOFF.json` v2 + `DELIVERY.md` in `sss` fleet mode) posted `[done]` with concrete passing evidence.
2. In `sss` fleet mode, `swarm_fleet.py validate` returned `PASS` (`exit 0`, zero `off_limits` SHA-256 tamper), all slices were accepted into `✅` cooling via `accept` (and optionally cold-archived to `📦` via `archive --sync-meta` after sign-off, never deleted), and Layer-4 `FLEET_REPORT.md` was generated via `report`.
3. Every isolated `share`/`branch` change (or child session slice) landed cleanly into the main working copy (before any `kill`), and independent read-only `verifier`(s) passed the **full** suite after the final fix batch.
4. Post one final closing line `[done] <summary>` with **no `@`** so `monitor` goes dormant and Overview marks the swarm complete.
