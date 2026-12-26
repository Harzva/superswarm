# SuperSwarm v2.0

**用两个符号 `+` × `s`，把你的 Google Antigravity 升级为多会话蜂群舰队操作系统（SSS Fleet OS）。**

不造冗余轮子——直接把 Antigravity 原生 **12 项蜂群能力** 全部拉满，并在 v2.0 引入 **双轴正交并发语法**、**`conversation://` 一点直跳副对话**、**左侧栏 7 态 HUD 徽章实时切换** 与 **Plan B 验收即自动归档**（主侧栏只留 1 条主控总账，净增 `+0` 杂乱）。

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](superswarm.py)
[![Live Workbench](https://img.shields.io/badge/Interactive-Workbench-2563eb.svg)](https://harzva.github.io/superswarm/)

**[打开原生交互式工作台](https://harzva.github.io/superswarm/)** · **[实验日志（5 波实测 · 含 81-Worker 舰队）](docs/experiments/README.md)** · **[81-Worker 脱敏日志包](examples/fleet-agentos-spider-kb-81w/README.md)** · **[下载 ZIP](https://github.com/Harzva/superswarm/archive/refs/heads/main.zip)** · **[SSS Fleet 架构详解](docs/fleet-architecture.md)** · **[底层机制拆解](docs/internals.md)** · **[English README](README.en.md)**

---

## 一眼看懂 v2.0：7 态侧栏 HUD 与自动归档

![SuperSwarm v2.0 左侧栏 7 态 HUD 与 Plan B 自动归档动图](docs/screens/superswarm-sidebar-hud.gif)

| `conversation://` 一点直跳副对话与原生 Swarm 面板 | `+` × `s` 双轴正交并发扩展 |
| :---: | :---: |
| ![SuperSwarm 点击直跳副对话交互动图](docs/screens/superswarm-click-jump.gif) | ![SuperSwarm 双轴正交并发矩阵动图](docs/screens/superswarm-two-axis-grammar.gif) |

---

## 给 Swarm 开「狂暴模式（Berserk Mode）」：什么时候用？

本质上，SuperSwarm 就是给官方原生 Swarm 装上一个可随时开关的 **「狂暴模式（Berserk / Turbo Mode）」**，专为两个最真实的日常场景设计：

1. **想把某个项目并行加速干完的时候**：单个会话串行推进太慢，用 `/superswarm +++ sss` 一键拉起多路独立子会话并行拆解执行，把大工程拆成互不踩踏的垂直切片同时推进。
2. **想把即将刷新的订阅额度高效用完、不浪费的时候**：订阅周期快刷新或快过期、额度还剩一大截时，与其让额度白白作废，不如直接开启狂暴模式，配合 `quota-guard` 把积压任务和待刷新的额度一起高效吃完。

### 现场拓扑与实时遥测快照（Wave 5 · `AgentOS-SpiderKB`）

下面是一次真实 `/superswarm +++ sss` 现场遥测抓拍（仅呈现已观测到的运行结构、界面交互与实时遥测数据，不提前下未验收的实验效果结论）：**`6` 个独立顶层子会话**同步在线（`6+13+14+13+14+14 = 74` 子会话 worker + `7` 主控专职 worker = **`81` 个实时 worker / `88` 节点**），快照时刻已记录 **`95` 条子板消息** 与 **`129` 条有向协作边（`310` 次 `@mention` 交互）**。

- **视觉层差异**：官方原生 Swarm 仅在右侧窄边栏静态展示单个会话；SuperSwarm 直接在聊天正文内嵌 **81 只像素蜜蜂实时总控卡**（支持一键切换 `蜜蜂` ↔ `协作` 流动边图）与 **可直跳每个 Worker 的角色胶囊**。
- **能力层差异**：多会话 `+++ sss` 编排、零 Token 确定性 **`context-pack`** 跨轮保鲜脊（`46–121ms`）、三层额度自愈（`quota-guard` + 原地热切 + `auto-heal`）、`off_limits` SHA-256 零篡改校验，且**零侵入官方内置文件**（客户端升级不碎）。

| 6 路并行 · 81 只像素蜜蜂实时总控卡 | `蜜蜂` ↔ `协作` 实时流动（`129+` 边） | 原生右栏 vs SuperSwarm 动态对比 |
| :---: | :---: | :---: |
| ![81 只像素蜜蜂 6 路并行实时动图](docs/screens/fleet-81w-bees-live.gif) | ![蜜蜂视图切协作边流动动图](docs/screens/fleet-81w-bees-to-flow.gif) | ![官方原生右栏与 SuperSwarm 聊天流对比动图](docs/screens/fleet-81w-native-vs-superswarm.gif) |

| 实机截图：右栏静态列表 vs 聊天框直达胶囊 | 实机截图：聊天正文 81 蜜蜂活卡 | 实机截图：81-Worker 台账与核心机制 |
| :---: | :---: | :---: |
| ![实机原生右栏对比内嵌胶囊](docs/screens/fleet-81w-real-native-vs-capsules.png) | ![实机 81 像素蜜蜂内嵌活卡](docs/screens/fleet-81w-real-inline-card.png) | ![实机 81-Worker 协作台账与核心机制](docs/screens/fleet-81w-real-directory-evidence.png) |

> **完整脱敏遥测与复现脚本**：查看 [`docs/experiments/2026-12-27-fleet-81-workers-live.md`](docs/experiments/2026-12-27-fleet-81-workers-live.md)（含 Antigravity × SuperSwarm **四层智能体角色拆解**，对应实机图 [`fleet-81w-real-4-layers.png`](docs/screens/fleet-81w-real-4-layers.png)）及零泄露脱敏数据集 [`examples/fleet-agentos-spider-kb-81w/`](examples/fleet-agentos-spider-kb-81w/)。

---

## 双轴正交并发语法（仅两个符号）

| 符号轴 | 语法 | 控制维度 | 推荐规模 | 说明 |
| :--- | :--- | :--- | :---: | :--- |
| **Axis 1** | `+` / `++` / `+++` / `<N>+` | 单会话内子代理工人数 | `6–8` / `8–16` / `16–32` / 不设硬上限 | 同一份 `board.jsonl` 与 `plan.json` 协同 |
| **Axis 2** | `s` / `ss` / `sss` / `<K>s` | 并行独立顶层子会话数 | `2–3` / `3–5` / `5–8+` / 精确 `<K>` | 每个副对话独立上下文、独立原生 Swarm 看板 |

常用组合：
- `/superswarm ++ <任务>` → 1 会话 × 8–16 工人（纯原生单会话主力档）
- `/superswarm ++ ss <任务>` → 3–5 并行子会话 × 标准工人数（SSS v2 舰队模式）
- `/superswarm +++ sss <任务>` → 5–8+ 并行子会话 × 16–32+ 工人（全功率并发）
- `/superswarm 4s 6+ <任务>` → 精确 4 个子会话 × 6 工人/会话
- `/goal /superswarm +++ sss <任务>` → 叠加 `/goal` 过夜持续执行

> 完整向后兼容旧命令 `/swarmpro` 与入口 `swarmpower.py`。

---

## 左侧栏 7 态 HUD 状态机 + Plan B 零冗余归档

主对话（Meta-Coordinator `🐝 🏁`）通过 `scripts/swarm_fleet.py` 调度并行副对话，自动同步 `conversationGroupId`、4 维结构化标签与左侧栏状态徽章；**第 2 轮（`R2+`）起会在全部状态与主控标题上持久保留轮次徽章**：

| 状态 | 徽章（`R1` / `R2+`） | `pinned` | `starred` | `archived` | 含义 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `boot` | `⚡` / `⚡ R2` | `true` | `false` | `false` | 刚拉起，等待 3-Lock 初始化与 `plan.json` |
| `running` | `🔄` / `🔄 R2` | `true` | `false` | `false` | `members.json` 检测到 `wake_mode == "working"` 活跃工人 |
| `rework` | `🔁 R1` / `🔁 R2` | `true` | `false` | `false` | 第 `n >= 2` 轮返修或续派迭代中（满 3 轮熔断） |
| `blocked` | `⚠️` / `⚠️ R2` | `true` | **`true`** | `false` | 卡死、门禁失败或触发 3 轮返修熔断，自动标星等待裁决 |
| `review` | `🧪` / `🧪 R2` | `true` | `false` | `false` | 已提交 `HANDOFF.json v2` 与 `DELIVERY.md`，待 Layer-3 验收 |
| `done` | `✅ 🐝` / `✅ 🐝 R2` | `false` | `false` | `false` | 验收通过（显式 `--keep-visible` 冷却态，常驻 SuperSwarm 徽章） |
| `archived` | `📦` / `📦 R2` | `false` | `false` | **`true`** | **Plan B 默认**：通过验收即自动归档，零删除且 100% 可逆 |

> **主控元会话标识**：运行中 `🔄 🐝 🏁`、完成后常驻 **`✅ 🐝 🏁`**；任一切片进入第 2 轮以上时自动升为 `🔄 🐝 🏁 R2` / `✅ 🐝 🏁 R2`。

### 实机对照证据（真实会话 `motionarena-v2.1-motion`）

| `⚡ boot` 置顶启动态 | `🔄 running` 实时并发态 | `🧪` 待验 + `🔄` 运行 + 悬停直跳提示 | `✅ 🐝 🏁` 自动回收后（仅留总账） |
| :---: | :---: | :---: | :---: |
| ![实机左侧栏 boot 态](docs/screens/fleet-live-sidebar-boot.png) | ![实机左侧栏 running 态](docs/screens/fleet-live-sidebar-running.png) | ![主对话悬停打开对话实机截图](docs/screens/fleet-live-review-hover.jpg) | ![自动回收后仅留一条总账](docs/screens/fleet-live-reclaimed.png) |

---

## 「会话的会话（Meta-Session）」三层自动统计与 MCP App 示意

`swarm_fleet.py report` 会自动扫描主控与全部副对话的 `members.json` 与 `board.jsonl`，生成三层谱系（Layer 0 元会话 → Layer 1 副对话 → Layer 2 子智能体明细与总消息数），并在 `FLEET_REPORT.md` 顶部输出完整统计树：

| 三层架构实测统计树（`1 → 11 → 65`） | 实机 `6→1` 自动回收与 MCP App 可视化示意 |
| :---: | :---: |
| ![三层架构与实测子智能体统计树](docs/screens/wx-05-meta-session-hierarchy.png) | ![自动回收前后与 MCP App 示意](docs/screens/wx-06-auto-reclaim-and-mcp-app.png) |

---

## 4 层交付门禁与真实战绩

1. **Layer 1 · `HANDOFF.json` (`superswarm.handoff.v2`)**：符合 [`schemas/handoff.v2.schema.json`](schemas/handoff.v2.schema.json) 的机器可读凭据
2. **Layer 2 · `DELIVERY.md`**：1 页人类可读摘要卡（30 秒审完产物与缺口）
3. **Layer 3 · `swarm_fleet.py validate`**：自动拒收门禁（核查文件存在、`off_limits` SHA-256 零篡改、单测与 `ui-kb`）
4. **Layer 4 · `FLEET_REPORT.md`**：主控统一总账与可点击 `conversation://` 直跳链接

**真实多会话实测 (`motionarena-v2-upgrade`)：**
- **`6 / 6`** 并行子会话门禁全 **PASS**
- **`27`** 累计协同智能体 · **`0`** 越界篡改 · **`0`** 返修轮次
- **`25`** 张实图证据自动汇入 · 验收后主侧栏净增 **`+0`** 子对话

**32 场本地真实单会话汇总：** `558` 累计成员 · `2,658` 消息 · `6,243` 有向协作边 · **`34.5%`** 点对点直连 · Verifier 真实打回 **`283 / 586`（`48.3%`）** · `monitor` 自主救场 **`190`** 次 · **`57.4%`** 消息引用 `#seq` · `@all` 仅 **`0.5%`**。

---

## 12 项原生 Antigravity Swarm 能力全拉满清单

右侧实时可视化驾驶舱（`Overview / Board / Members / Graph`、`GOAL`、`Running`、`Threads`、`Stuck` / `Waiting`、`Zzz`）**100% 是 Google Antigravity 原生内置的**；SuperSwarm 通过规范化协议把 12 项原生能力全部打开：

1. `swarm{action:"title"}` Turn 1 命名 · 2. `plan.json` 点亮 `GOAL`/`Threads` · 3. `Screenshot:` 视觉时间线 · 4. `swarm_wait` 0-Token 休眠（`Zzz`）· 5. `board.jsonl` `#seq` 引用 · 6. 门铃 `@mention` 协议 · 7. `#channel` 自动分频 · 8. `workspace:"share"`/`"branch"` 隔离工作树 · 9. `tasks`/`n` 批量分片 · 10. `fork:"<member>"` 热上下文分叉 · 11. 原地 `swarm{action:"model"}` 热切模型 · 12. `monitor`（`*/3 * * * *`）+ `Stuck`/`Waiting` 恢复

---

## 跨智能体技能分发：Codex / Claude Code / OpenBot 也能用吗？

**可以。** 本质上 SuperSwarm 是基于标准 `~/.agents/skills/superswarm/` 的技能分发包，能力分为清晰的两层：

| 层级 | 包含能力 | Google Antigravity | Codex / Claude Code / OpenBot |
| :--- | :--- | :---: | :---: |
| **Layer A · 通用协作协议层** | `+ × s` 拆解契约、`CONTRACT.md`、`off_limits` SHA-256 零篡改校验、`HANDOFF.json v2` Schema、4 层交付门禁、3 轮返修熔断 | ✅ 完整支持 | ✅ **直接复用**（配合 `git worktree` / 并行子代理 `codex exec` / `Task`） |
| **Layer B · 原生 UI 增强层** | 左侧栏 7 态实时图标、`conversation://` 悬停直跳、`conversationGroupId` 分组、Plan B 自动归档与右侧原生 Swarm 驾驶舱 | ✅ 原生内置 | ➖ 降级输出为 `FLEET_REPORT.md` 总账或本地静态看板 |

---

## 30 秒安装开用

默认纯原生模式只安装 `SKILL.md` + `scripts/swarm_fleet.py` + `schemas/handoff.v2.schema.json`（不强制启用 MCP App 插件或对话内嵌卡片）。**宿主前提**：Layer B 侧栏 7 态与直跳仅在 Google Antigravity 生效；首次使用建议从轻量 `++ ss` 热身，再按额度水位开启 `+++ sss`：

```bash
git clone https://github.com/Harzva/superswarm
cd superswarm
python3 superswarm.py install --target both
python3 superswarm.py doctor

# 单会话与双轴多会话指令生成（推荐先从 ++ ss 热身）
python3 superswarm.py compose --mode ++  --preset fullstack-feature
python3 superswarm.py compose --mode ++  --sessions ss
python3 superswarm.py compose --mode +++ --sessions sss --stack-goal
```

### 舰队总控 CLI（13 条子命令，Python 3.9+ 零依赖）

```bash
FLEET_CLI=~/.agents/skills/superswarm/scripts/swarm_fleet.py
python3 "$FLEET_CLI" launch   --spec fleet_spec.json --manifest fleet_manifest.json --sync-meta
python3 "$FLEET_CLI" status   --manifest fleet_manifest.json --sync-sidebar --include-meta
python3 "$FLEET_CLI" validate --manifest fleet_manifest.json --require-delivery-md
python3 "$FLEET_CLI" accept   --manifest fleet_manifest.json --sync-meta   # Plan B 默认验收即自动归档 📦
python3 "$FLEET_CLI" report   --manifest fleet_manifest.json
```

### 可选实验项：MCP App 插件与舰队总控台

仓库 `plugin/` 下保留了实验性 **MCP App 插件**（`superswarm_live_card` 对话内嵌卡 + `open_superswarm_observatory` 侧栏 **舰队总览** 页签 + `fleet_http_bridge.py` 本地总控台），默认关闭；如需尝鲜再显式追加 `--with-mcp-app` 安装。

MIT 开源 · 100% 离线零遥测。觉得有用欢迎点个 **Star** ⭐
