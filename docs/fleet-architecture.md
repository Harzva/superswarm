# SuperSwarm v2.0 — SSS Fleet OS 架构与交互逻辑详解

> 本文档完整拆解 SuperSwarm v2.0（双轴正交并发语法 `+` × `s`）从单一 `/swarm` 会话演进为多会话舰队操作系统（SSS Fleet OS）的核心架构、状态机、点击直跳交互与验收闭环。

---

## 1. 双轴正交并发语法（Two-Axis Grammar）

SuperSwarm v2.0 仅用两个正交符号控制两层并行度：

| 轴 | 符号 | 控制维度 | 推荐规模 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| **Axis 1** | `+` / `++` / `+++` / `<N>+` | 单会话内子代理工人数 | `6–8` / `8–16` / `16–32` / 不设硬上限 | 同一份 `board.jsonl` 与 `plan.json` 协同 |
| **Axis 2** | `s` / `ss` / `sss` / `<K>s` | 并行独立顶层子会话数 | `2–3` / `3–5` / `5–8+` / 精确 `<K>` | 每个子会话拥有独立上下文、独立 Swarm 看板 |

两个符号可自由组合：

- `/superswarm ++ <task>`：1 个会话 × 8–16 个工人（纯原生单会话 Swarm）
- `/superswarm ++ ss <task>`：3–5 个并行子会话 × 标准工人数
- `/superswarm +++ sss <task>`：5–8+ 个并行子会话 × 高密度工人（全功率舰队模式）
- `/superswarm 4s 6+ <task>`：精确 4 个子会话 × 6 个工人/会话
- `/goal /superswarm +++ sss <task>`：叠加 `/goal` 过夜持续执行

---

## 2. 主对话（Meta-Coordinator `🏁`）与副对话（Slice Sessions）协作模型

在一个 SSS v2 舰队任务中，对话拓扑分为两层：

1. **主对话（Meta-Coordinator，`🏁`）**：
   - 负责冻结 `CONTRACT.md`、划定互不重叠的文件归属（`Owns` vs `Off-limits`）、计算 `off_limits_sha256` 基线指纹。
   - 调用 `scripts/swarm_fleet.py launch` 通过 `ConversationService` (`http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/*`) 并行拉起 `K` 个顶层子会话。
   - 在聊天流内输出带真实状态 Icon 的 `conversation://<id>` 子对话卡片列表与 `Open the Swarm UI` 入口——**点击任意一条副对话即可无缝切入该子任务独立工作台**，查看它的原生 `Overview / Board / Members / Graph` 实时进度与截图卷轴。
   - 内部仅保留 `fleet-auditor`（定时跑 `status --sync-sidebar`）、`integrator`（等待 K/K PASS 后增量合流）、`monitor`（3 分钟哨兵）。

2. **副对话（Slice Sessions，`[S<k>/<K> · <Domain>]`）**：
   - 通过 **3-Lock Bootstrap** 启动：
     1. `/swarmpro /swarm <title>` 显式头部；
     2. Turn 1 必读 `SKILL.md`、`swarm_pane/SKILL.md`、`CONTRACT.md` 与领域规则；
     3. Turn 1–2 立即建 `swarm{action:"title"}`、`swarm{action:"add"}` 与 `<brain>/<own_id>/.system_generated/swarm/plan.json`。
   - 物理隔离上下文：写不同模块的副对话互不污染 Token 窗口，也不会互相覆盖 `off_limits` 共享入口。
   - 完成后交付 Layer 1 `HANDOFF.json`（符合 `schemas/handoff.v2.schema.json`）与 Layer 2 `DELIVERY.md`。

---

## 3. 左侧栏 7 态 HUD 状态机与 Plan B 零冗余自动归档

所有子会话与主控总账共享同一套幂等状态机（由 `swarm_fleet.py` 维护，自动剥离旧前缀防重复）：

| 状态 | 左侧徽章 | `pinned` | `starred` | `archived` | 触发条件与含义 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `boot` | `⚡` | `true` | `false` | `false` | `CreateConversation` 刚拉起，等待 3-Lock 初始化完成 |
| `running` | `🔄` | `true` | `false` | `false` | 原生 `members.json` 检测到 `wake_mode == "working"` 活跃工人 |
| `rework` | `🔁 R<n>` | `true` | `false` | `false` | 第 `n >= 2` 轮返修或续派迭代执行中 |
| `blocked` | `⚠️` | `true` | **`true`** | `false` | 卡死、门禁失败需人工裁决，或触发 3 轮返修熔断 |
| `review` | `🧪` | `true` | `false` | `false` | 已提交 `HANDOFF.json` / `[done]`，等待 Layer-3 门禁验收 |
| `done` | `✅` | `false` | `false` | `false` | 验收通过且显式 `--keep-visible` 保留冷却态 |
| `archived` | `📦` | `false` | `false` | **`true`** | **Plan B 默认**：通过验收即刻自动归档，零侧栏膨胀且 100% 可逆 |

### 原生分组与 4 维结构化标签
- **原生 `conversationGroupId`**：主/副对话统一写入 `fleet-<fleet_id>`（经 `UpdateConversation` 持久化，可随时清空）。
- **4D 结构化标签**：`["fleet:<id>", "role:meta|slice", "domain:<domain>", "state:<state>"]`，支持 `ListConversations(tags=[...])` 精确检索。
- **Plan B 自动归档（绝不 `DeleteConversation`）**：运行中全员置顶可见（方便随时点击接管），一旦 `validate` 全绿并执行 `accept`，全部子会话立刻收进 `📦` 归档抽屉，**主侧栏仅留 1 条 `✅ 🏁` 主控总账（净增 `+0` 杂乱）**；所有记录、留言板与截图永久保留，可随时通过 `conversation://` 链接或 `swarm_fleet.py unarchive` 恢复。

---

## 4. 3-Signal + `wake_mode` 完成真值判定

子会话 Coordinator 在等待工人时调用 `swarm_wait` 挂起，宿主会报告 `RUN_STATE_IDLE`，但底层 4–7 个工人可能仍在全速写代码。因此 `swarm_fleet.py status` **绝不单信 `RUN_STATE_IDLE`**，而是联合 3 个信号判定真实状态：

1. `members.json`：`worker_count` 与 `running_workers`（基于 `wake_mode == "working"` 区分真正在干活与 `swarm_wait` 零成本休眠）；
2. `board.jsonl`：Coordinator 是否已发出无 `@` 的最终 `[done]` 结案行；
3. `HANDOFF.json` (v2) + `DELIVERY.md`：交付凭据是否落盘且通过校验。

---

## 5. 4 层交付门禁与双通道返修 3 轮熔断

### 4 层标准交付（Layer 1–4）
- **Layer 1 · `HANDOFF.json` (`superswarm.handoff.v2`)**：机器可读交付凭据，声明产出文件、测试命令、结果、`off_limits_clean` 与 `ui_kb_exit_code`。
- **Layer 2 · `DELIVERY.md`**：1 页人类可读摘要卡（30 秒审完，无需翻原始长日志）。
- **Layer 3 · `swarm_fleet.py validate`**：自动拒收门禁（`PASS` 退出 `0`，`FAIL` 退出 `1`），逐项核查：文件存在、`off_limits` SHA-256 零篡改、`tests_passed == true`、`ui_kb_exit_code == 0`（非 UI 切片可显式 `null`）。
- **Layer 4 · `FLEET_REPORT.md` + `fleet_report.json`**：舰队总账报告，含可点击 `conversation://` 与 `file://` 链接、门禁矩阵与返修谱系。

### 双通道返修（诚实适应存储隔离）
- **Channel A (`cli-resume`)**：仅当 `<cid>.db` 真实存在于 `~/.gemini/antigravity-cli/conversations/` 时原地 `agy --resume`。
- **Channel B (`handoff-spawn`)**：桌面端 Antigravity 与 CLI 存储物理隔离，因此默认备份 `HANDOFF.json → HANDOFF.R<n>.json`、生成 `REWORK_R<n+1>.md`，拉起携带完整上下文的新副对话 `🔁 R<n+1>` 并自动归档旧轮次为 `📦`。
- **3 轮熔断 (`max_rework_rounds = 3`)**：允许 `R1 → R2 → R3`，若第 4 轮仍失败立即翻转 `⚠️` + `pinned: true` + `starred: true` 并以退出码 `2` 暂停交由人类裁决。

---

## 7. 跨智能体技能分发（Codex / Claude Code / OpenBot 通用性）

SuperSwarm 本质是一套遵循 `~/.agents/skills/superswarm/` 规范的技能分发包，分层解耦确保其他智能体也能零改造复用核心工程纪律：

- **Layer A · 跨智能体通用协议层（全部客户端可用）**：`+ × s` 双轴任务切分契约、`CONTRACT.md` 文件归属与 `off_limits` SHA-256 基线指纹、`schemas/handoff.v2.schema.json`、`DELIVERY.md`、4 层拒收验证与 3 轮返修熔断。Codex（`codex exec` + `git worktree`）、Claude Code（`Task` / Agent Teams）、OpenBot 均可直接安装并执行。
- **Layer B · Google Antigravity 原生 UI 增强层**：左侧栏 7 态徽章（`⚡/🔄/🔁/⚠️/🧪/✅/📦`）、`conversation://` 悬停直跳、`conversationGroupId` 分组、Plan B 自动归档与右侧原生 Swarm 驾驶舱依赖 Antigravity 的 `swarm` 工具与 `ConversationService` RPC。在非 Antigravity 宿主上运行时，总账结果自动落盘为 `FLEET_REPORT.md` 供人类或 CI 验收。

---

## 6. 实证战绩参考：`motionarena-v2-upgrade`

在一次真实的跨模块全面升级中，主控会话通过 `/superswarm` 拉起 **6 个并行子会话 × 27 个总工人**：
- Layer-3 门禁：**6 / 6 PASS**
- `off_limits` SHA-256 篡改：**0**
- 返修轮次：**0**（首轮一次性全过）
- 实图证据：**25 张**自动汇入交付包
- 侧栏净增：**`+0` 个残留子对话**（6/6 验收后自动收进 `📦`）

紧随其后，同一主控会话立即启动第二批 5 子会话特效舰队 `motionarena-v2.1-motion`（M1~M5），从 `⚡ boot` 批量进入 `🔄 running`。
