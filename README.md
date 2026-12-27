# SuperSwarm v2.0

**用两个符号 `+` × `s`，把你的 Google Antigravity 升级为多会话蜂群舰队操作系统（SSS Fleet OS）。**

不造冗余轮子——直接把 Antigravity 原生 **12 项蜂群能力** 全部拉满，并在 v2.0 引入 **双轴正交并发语法**、**`conversation://` 一点直跳副对话**、**左侧栏 7 态 HUD 徽章实时切换** 与 **Plan B 验收即自动归档**（主侧栏只留 1 条主控总账，净增 `+0` 杂乱）。

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](superswarm.py)
[![Live Workbench](https://img.shields.io/badge/Interactive-Workbench-2563eb.svg)](https://harzva.github.io/superswarm/)

**[打开原生交互式工作台](https://harzva.github.io/superswarm/)** · **[4 维公开基准（SuperSwarm-Bench v1）](benchmarks/superswarm-bench-v1/REPORT.md)** · **[实验日志（6 波实测）](docs/experiments/README.md)** · **[81-Worker 脱敏日志包](examples/fleet-agentos-spider-kb-81w/README.md)** · **[下载 ZIP](https://github.com/Harzva/superswarm/archive/refs/heads/main.zip)** · **[SSS Fleet 架构详解](docs/fleet-architecture.md)** · **[English README](README.en.md)**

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

## 4 维公开实测基准与选型指南（`SuperSwarm-Bench v1`）

为了避免“空谈多智能体提速”，我们开源了完整的零依赖 4 维基准套件 [`benchmarks/superswarm-bench-v1/`](benchmarks/superswarm-bench-v1/)（含 **12 模块测试题库、5 组陈旧交接返修题、全套原始 Prompt、脱敏运行日志与 JSON 成绩单**），在完全锁定同一模型（`gemini-4-neon-xhigh`）与 `n = 108` 场真实生产语料上，将 **Single Agent｜Native `/swarm`｜SuperSwarm（`6w` 同人数门禁版 & `12w` 狂暴满火力版）** 实测并排公开，**同时披露 4 项压倒性优势与真实代价**：

![SuperSwarm-Bench v1 四维实测总览（含 L-12 12w 狂暴满火力实测）](docs/screens/bench-01-4dim-overview.png)

| 三规模拐点 + `L-12` 12w 狂暴流水线 + 协调税拆解 | 返修收敛（`context-pack`）× `30/30` 故障护栏 × `n=108` 全量审计 |
| :---: | :---: |
| ![三规模加速拐点、12w 狂暴流水线与协调税对比](docs/screens/bench-02-speedup-crossover.png) | ![返修收敛、故障注入与真实语料全量审计表](docs/screens/bench-03-rework-resilience-goodput.png) |

### 核心 4 大硬核战绩 + `L-12` 12w 狂暴满火力实测

| 核心战绩维度 | Single Agent（单代理） | Native `/swarm`（原生共享树） | SuperSwarm（`6w` 门禁 / `12w` 狂暴满火力） | 诚实解读 |
| :--- | :---: | :---: | :---: | :--- |
| **1. 净有效爆发吞吐（`n=108` 生产大盘）** | `2,997 eff tok/min` (`1.00×`) · `3.48` 产研/分 | `8,128 eff tok/min` (`2.71×`) · `9.20` 产研/分 | **`27,186 eff tok/min`（`9.07×` 单代理 / `3.34×` 原生）** · **`21.96` 产研/分（`6.31×`）** | *防注水审计注脚*：`eff_tok/min` 已按中位 **`GP = 84.3%`**（`L-12` 同题 **`96.5%`** / `12w` **`93.8%`**）扣净群聊与重试水分，实打实产出（`2` 次 vs 原生 `144` 次 `sleep`） |
| **2. 同题 `L-12` 墙钟与并发扩展（4 路实测）** | `393.83s` (`1.00×`, `1w`) | **`280.99s`** (`1.40×`, `6w` 无门禁，**`48.4%`** 协调税) | **`6w` 同人数门禁**：`364.18s` (`1.08×`，`332s` 构建+`32s` 冷验，协调税 **`10.1%` = `-38.3 pp`**，**`GP 96.5%`** 全场最高)<br>**`12w` 狂暴满火力**：**`291.57s`（`1.35×` 单代理 / 比 `6w` 快 `-19.9%`）**，`12` 编码工人 **`237.16s`** 完工，**`41,828 eff tok/min`** | 预建 12 隔离工作树（`0.66s` 计入总表）+ 2 路流水线冷验收 + `4/4` SHA 门禁，仅比无门禁原生多 `+10.6s`，且每模块输出 Token 仅增 `+2.9%`（`18,056` vs `17,546`） |
| **3. Dim 2 冲突压测（6 路并发 `mod_07..12`）** | *单工人 N/A* | `710.08s`（共享树，`76.2%` 产研工具） | **`380.73s`（`1.87×` 构建合并提速）** · **`0` 合并冲突** · `4/4` SHA 完好 · **`83.2%`** 产研工具 | 隔离工作树 + `git merge --no-ff` 快 `1.87×` 且零踩踏；可选 300 轮对抗模糊测试冷验收另耗 `+583.1s`（总 `963.86s`） |
| **4. Dim 3 返修避坑 × 故障自愈 × 休眠纪律** | 变更依赖首步锁定 `0/5` · `0/6` 自动护栏 · `75.6%` 休眠 | 首步锁定 `0/5` · `5/5` 改前跑挂 · `0/6` SHA 护栏 · `78.4%` (`144` sleep) | **`首步锁定变更依赖（及时避坑）：0/5 → 5/5 (100%)`** · **`-28.6%`** 改前工具 · **`-20.4%`** Token · **`-15.9%`** 耗时 · **`30/30 (100%)`** 亚秒护栏（`164–784ms`）· **`84.5%`** 零 Token 休眠（`2` sleep） | 越过 `25%` 淘汰红线；覆盖 429 热切、基准锁防替跑、1 字节 SHA 篡改拒收、`R4>3` 熔断与 `auto-heal`，`@all` 仅 `0.10%` |

### 完整 SSOT 审计附表（`n = 108` 真实生产语料 + 诚实代价全保留）

> **基线口径说明（Baseline Scope Note）**：下表保留 `n = 108` 真实生产大盘全部原始观测值，属于**异构真实负载**（非同题对照）。SuperSwarm（`n = 11`，单场直接产研工具占比跨度 **`51.2%–76.8%`**）场均调度 **`~38.8` 个智能体**（含 **`54` 名专职监控/冷验收席位**，占全队 `427` 席位的 `12.65%`）并背负全套工作树/SHA/冷验收门禁；Single Agent（`n = 46`）为线性单线程常规任务且无自动化容灾（`0/6` 护栏）。同题同模型受控对比见上文 Dim 1 `L-12`（SuperSwarm `6w` 直接产研工具占比 **`89.9%`**、`GP` **`96.5%`**）。

| 生产语料队列（`n=108`） | 场次 (`n`) | 总工人 (+元控/验收) | 中位 Output Goodput | 直接产研工具占比 / Data-Plane Tool % *(不含门禁与冷验收)* | 零 Token 休眠 (`shell sleep`) | `@all` 噪声 / 池化 Cache | 新切片协调者 Cache | 诚实代价与边界披露 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Single Agent（单代理）** | `46` | `46` | `93.53%` | `77.03%` | `75.6%` (`18`) | N/A / `92.28%` | `92.69%` | 小任务 **`S-2` 最快（`107.63s`）**、最省 Token（`L-12` `5,331`/模块）；无并行爆发 |
| **Native `/swarm`** | `51` | `875` | `83.99%` | `55.59%` | `78.4%` (`144`) | `0.34%` / `93.15%` | `89.97%` | `M-6` `261.03s`；`L-12` 共享树协调税高达 **`48.4%`**，无 SHA/自愈门禁 |
| **SuperSwarm 舰队** | `11` | `373 (+54)` | `84.33%` *(同题 `L-12` `96.5%`/`93.8%`)* | `59.22%` *(跨度 `51.2%–76.8%`；同题 `L-12` `89.9%`)* | **`84.5%`** (`2`) | **`0.10%`** / **`93.81%`** | `88.58%` (**`-4.11 pp`**) | `S-2` `178.07s`（`0.60×` 慢于单代理）；新切片冷启动缓存税 **`-4.11 pp`**；`L-12` 独立上下文与冷验收消耗 `17.5k`（`6w`）/ `18.1k`（`12w`）out tok/mod（`12w` 14 工人冷缓存 `75.5%`、流式验收工具占比 `42.5%`） |

### 一眼选型：什么时候用 Single Agent / Native `/swarm` / SuperSwarm？

| 模式 | 最适合的场景 | 不建议使用的场景 |
| :--- | :--- | :--- |
| **Single Agent** | `1–3` 个简单无冲突文件小改（`S-2`）、严格省 Token、探索性单点调试 | 多模块大工程并行赶工、或临近刷新的额度冲刺 |
| **Native `/swarm`** | 单仓库内 `3–6` 个松耦合文件快速并行（不需要独立分支与 SHA 验收） | `12+` 模块复杂交付（共享树协调税升至 `48.4%`）或高冲突/无人值守长跑 |
| **SuperSwarm 狂暴模式 (`+++ sss`)** | `≥4–12+` 模块大工程并行交付（`12w` 狂暴 `291.6s`）、高冲突写隔离与 `off_limits` SHA + 冷验收、**或要把快过期的订阅额度高效吃完** | `1–3` 文件微修（`S-2` 下工作树与冷验收开销会拉慢至 `0.60×`） |

> **100% 开源可复现**：[`完整评测报告 (REPORT.md)`](benchmarks/superswarm-bench-v1/REPORT.md) · [`测试题库 (fixture-repo & rework-fixture)`](benchmarks/superswarm-bench-v1/README.md) · [`公开 Prompt`](benchmarks/superswarm-bench-v1/prompts/README.md) · [`脱敏运行日志`](benchmarks/superswarm-bench-v1/logs/EXECUTION_LOG.md) · [`原始 JSON 成绩单`](benchmarks/superswarm-bench-v1/results/dim1_dim2_ab_results.json) · [`Wave 6 + 12w 实验记录`](docs/experiments/2026-12-27-benchmark-v1.md)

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

### 舰队总控 CLI（Python 3.9+ 零依赖）

```bash
FLEET_CLI=~/.agents/skills/superswarm/scripts/swarm_fleet.py
python3 "$FLEET_CLI" launch   --spec fleet_spec.json --manifest fleet_manifest.json --sync-meta
python3 "$FLEET_CLI" status   --manifest fleet_manifest.json --sync-sidebar --include-meta
python3 "$FLEET_CLI" validate --manifest fleet_manifest.json --require-delivery-md
python3 "$FLEET_CLI" accept   --manifest fleet_manifest.json --sync-meta   # Plan B 默认验收即自动归档 📦
python3 "$FLEET_CLI" report   --manifest fleet_manifest.json
```

### 在 Codex 对话里看进度

在支持 MCP Apps 的 Codex 里，`superswarm_live` 可以把一支蜂群的状态放在当前消息内。卡片通过宿主读取同一战役的看板与交付回执，默认每两秒刷新一次。`live_only=true` 只显示当前读数。运行前可用 `superswarm_check_inline` 核对这张卡片有没有持续请求数据，避免在看不到进度时启动演示。

先看每位成员手上的事，再看谁最先交付。三个人都交齐了，卡片仍会告诉你现在是在等组长汇总、补交材料，还是等总控签收。大组按分组显示进度。新任务使用公开短标题，旧任务可用 `register --worker-task` 补充。首交只认同组可核实的看板回执。

[安装原生卡片、验证连接和排查加载问题](docs/codex-inline.md)　·　[本地舰队控制台](console/index.html)

```bash
python3 superswarm.py fleet widget --manifest fleet_manifest.json --compact --offline
```

`launch --initiator codex` 将发起者写入清单。控制台和血缘图分别标明 Codex 总控与 Antigravity 执行。CLI、卡片、舰队快照共用成员计数，自动清理需要对应的退役记录和看板证据。

### 可选实验项：MCP App 插件与舰队总控台

仓库 `plugin/` 下保留了实验性 **MCP App 插件**（`superswarm_live_card` 对话内嵌卡 + `open_superswarm_observatory` 侧栏 **舰队总览** 页签 + `fleet_http_bridge.py` 本地总控台），默认关闭；如需尝鲜再显式追加 `--with-mcp-app` 安装。

MIT 开源 · 100% 离线零遥测。觉得有用欢迎点个 **Star** ⭐
