# SwarmPower

**为你的 Google Antigravity 原生 Swarm 开启狂暴模式。**

把 Antigravity `/swarm` 的底层机制（4 工具 · 4 本地文件 · 0 Token 休眠 · 隔离工作树 · `#channel` 路由 · 模型热切换 · 3 分钟防停滞哨兵）彻底挖透，并提供一套 **零依赖、开箱即用、6–16 并发** 的 `/swarmpro` 狂暴套件、交互式指令生成器与离线留言板回放器。

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](swarmpower.py)
[![Live Workbench](https://img.shields.io/badge/Workbench-GitHub%20Pages-2563eb.svg)](https://harzva.github.io/swarm-power/)

**[在线工作台 & 指令生成器](https://harzva.github.io/swarm-power/)** · **[下载 ZIP](https://github.com/Harzva/swarm-power/archive/refs/heads/main.zip)** · **[底层机制深度拆解](docs/internals.md)** · **[狂暴实战手册](docs/playbook.md)** · **[English README](README.en.md)**

![SwarmPro 狂暴模式实机截图：10 个并行任务智能体 + 1 个 monitor 同时运行 MobileCore P0-P3 & iOS Upgrade](docs/screens/swarm-live-turbo-11workers.png)

> 实机运行截图：输入 `/swarmpro 狂暴` 后一次性拉起 10 个并行任务智能体 + 1 个 `monitor` 防停滞哨兵，按严格单文件归属推进跨端升级（左上角目录时间戳与左侧隐私浮层已脱敏处理）。

---

## 原生自带 vs SwarmPower 补充（把 Antigravity 原生 12 项能力全部拉满）

先说清事实边界：**右侧那套实时可视化驾驶舱（`Overview / Board / Members / Graph`、`GOAL`、`Running` 工具流、`Stuck` 告警、`Zzz` 休眠头像）100% 是 Google Antigravity 原生内置的**——不是第三方插件。

但普通 `/swarm` 默认策略太保守，经常不写 `plan.json`、不开 `Screenshot:` 时间线、不拆 `#channel`、不配 `monitor`、限流直接 `kill` 丢上下文。**SwarmPower（`/swarmpro`）不做冗余轮子，而是把原生 12 项能力全部拉满：**

| 归属 | 能力 | 说明 |
| :--- | :--- | :--- |
| **Antigravity 原生底座** | 右侧 4 标签 UI、`GOAL`、`Running` 工具流、`Threads` 进度条、`Stuck` 告警、`0-Token` `Zzz` 休眠 | 只要提供合规的 `plan.json` 与消息流，原生客户端自动实时渲染 |
| **SwarmPower `/swarmpro` 拉满** | **12 项原生能力全开启** | ① `title` 命名 · ② Turn 1 强写 + 刷新 `plan.json` · ③ UI `Screenshot:` 时间线 · ④ `waiting` 0-Token 保活 · ⑤ `#seq` 引用 · ⑥ 门铃 `@mention` · ⑦ `#channel` 分频 · ⑧ `workspace:"share"` 隔离 · ⑨ `tasks`/`n` 批量分片 · ⑩ `fork` 上下文分叉 · ⑪ 原地 `model` 热切换 · ⑫ `monitor` 3 分钟哨兵 + `Stuck` 恢复（可叠加 `/goal`） |

### 满载运行态：`plan.json` 如何 1:1 点亮右侧原生看板
![满载运行态实录：plan.json 1:1 驱动 Swarm UI 实时看板](docs/screens/viz-plan-json-live-mapping.png)

### 原生驾驶舱的两面：正常并行推进 (`Moving 3/4`) vs 红色 `Stuck` 故障熔断
![原生驾驶舱两面：Moving 3/4 vs Stuck 1 故障熔断](docs/screens/viz-live-states-progress-and-stuck.png)

---

## 解剖右侧 Swarm UI：11 并发真实多智能体协作全景（33 分钟 · 44 条实测轨迹）

很多朋友盯着截图问：**“右边那一栏多智能体到底是怎么协作的？”** 我们把同一个真实完成的 MobileCore 跨端升级会话（`08:03:21 → 08:36:55`，耗时 **33 分 34 秒**、12 个角色、44 条留言板事件）连同 32 场本地蜂群（558 个成员、6,243 条有向边）一起画了出来：

### 1. 右侧 Swarm UI 驾驶舱 6 大引擎解剖
![右侧 Swarm UI 解剖：Overview / Board 11 / Members 11 / Graph / Subagents 11 / Background Tasks 4](docs/screens/swarm-ui-right-panel-anatomy.png)

### 2. 真实 11 并发有向协作拓扑（去中心化网状互答 + 哨兵救场 + 验收打回）
![真实 11 并发蜂群有向协作拓扑图](docs/screens/viz-collaboration-graph.png)

实录证明了 **4 条真实协作闭环**，而不是“开了几个并行聊天框各写各的”：
1. **24 秒 Turn-1 扇出**：`coordinator` 在 `#1–#11`（24 秒内）下发全部 11 条单文件归属 brief，`android-native` 在 `+88s`（`#12`）发出早期 `[checkpoint]` 解锁下游。
2. **9–12 秒去中心化 Peer 互答**：`android-ui` 与 `android-api` 绕开总控直接完成两轮秒级对齐（`#17→#18` **12s**、`#20→#21` **9s**）；`qa-harness` 与 `mobilecode-link` 直接同步分支。
3. **2 次 `monitor` 自主救场**：`monitor`（3 分钟 daemon cron）在零人工介入下精准捕获并唤醒两次真实卡滞（`#31 → wemika-adapter` **37s** 恢复、`#35 → qa-harness` **81s** 恢复）。
4. **50 秒对抗式 Verifier 打回闭环**：`verifier-cross` 在 `#41` 打回 `wemika-adapter`，50 秒修复（`#42`）后重跑全量门禁至 `#43` PASS，最终 `#44` 收尾。

### 3. 33 分钟 12 角色泳道实录 & 32 场蜂群宏观画像
| 33 分钟并行泳道（精确 `#seq` 时间戳） | 32 场本地蜂群宏观画像（558 成员 · 6,243 条协作边） |
| :---: | :---: |
| ![33 分钟 12 角色泳道实录](docs/screens/viz-33min-swimlane.png) | ![32 场真实蜂群宏观画像](docs/screens/viz-macro-32-swarms.png) |

- **34.5%** 的有向协作边（`2,157 / 6,243`）发生在 **Peer ↔ Peer 直接互答**，无需总控中转。
- 独立只读 Verifier 提审 `586` 次、真实打回返修 **`283` 次（48.3%）**——每送审两次几乎拦下一次真实缺陷。
- **`190` 次** `monitor` 哨兵停滞唤醒，`415 / 558`（**74.4%**）成员完成验收后优雅退役。
- 以上交互式图谱已同步上线 **[在线工作台 · 协作图谱与实录](https://harzva.github.io/swarm-power/)**：

![在线工作台：交互式协作图谱与实录](docs/screens/workbench-collab.png)

---

## 为什么原生 `/swarm` 的潜力还没放出来？

Antigravity 原生 `/swarm` 的底座其实非常强悍，但**默认行为太保守**：经常只开 1–4 个智能体、全挤在 `main` 频道互相打扰、遇到额度报错直接 `kill` 丢光上下文、忘记加 `monitor` 哨兵导致半夜卡死。

**SwarmPower (`/swarmpro`) 解锁全部 7 大隐藏潜力：**

| 机制维度 | 原生 `/swarm` 默认 | **SwarmPower `/swarmpro` 狂暴模式** |
| :--- | :--- | :--- |
| **1. 并发下限** | 保守（常缩到 1–4 人） | **Pro 6+ / 狂暴 Turbo 8–16**（默认安全上限 16） |
| **2. 防冲突隔离** | 口头约定，容易写撞 | **单文件唯一归属** + `workspace:"share"` 隔离工作树 |
| **3. 频道信噪比** | 全塞进 `main`，噪音大 | **8+ 人自动拆 `#core` / `#ui` / `#qa`**，跨区用 `@#channel` |
| **4. 上下文成本** | 反复粘贴长日志 | **强制 `#seq` 引用**（实测 57.4%）+ 禁写 `(cc @coordinator)` |
| **5. 独立验收** | 常被跳过或自测 | **1:3–4 只读 `verifier`** + 每次修复后全量重跑门禁 |
| **6. 额度容错** | 卡死或误杀丢记忆 | **原地 `swarm model` 热切换**（零上下文损失）+ 3 分钟 `monitor` |
| **7. 过夜闭环** | 半途汇报提前停 | **内置持续闭环** + 可叠加 `/goal` 宿主机防早停 |

---

## 30 秒开启狂暴模式

```bash
git clone https://github.com/Harzva/swarm-power
cd swarm-power
python3 swarmpower.py install --target both   # 零依赖、幂等、修改前自动备份
python3 swarmpower.py doctor                  # 环境体检（仅计元数据数量，不读私密内容）
```

装好后，直接在 Antigravity 对话框里敲：

```text
# 标准 Pro（至少 6 个并行任务智能体）
/swarmpro 实现计费看板的后端 API、响应式界面、单元测试和独立验收

# 狂暴 Turbo 模式（8–16 个并行任务智能体 + 自动拆频道 + 隔离工作树 + 独立验收）
/swarmpro 狂暴 并行升级后端 API、Web UI、CLI SDK 和全量 E2E 回归

# 指定精确人数
/swarmpro 12 隔离迁移 monolith 核心模块，配 3 个只读 verifier

# 过夜无人值守（叠加 /goal 宿主机防早停）
/goal /swarmpro turbo 完成 v2 全面重构，全量测试与回归零缺陷后再收尾
```

---

## 底层机制一图看懂

```mermaid
flowchart LR
  C["Coordinator\n(4-Tool Control)"] --> B["board.jsonl\n(#seq Append-Only)"]
  B --> P["plan.json\n(Swarm UI Overview)"]
  B --> R["#channel Router\n(@#area Doorbell)"]
  B --> M["members.json\n(0-Token Waiting Park)"]
  M --> W["monitor\n(*/3 * * * * Cron)"]
  M --> S["workspace:share\n(Isolated Worktrees)"]
  M --> H["model hot-swap\n(Zero Context Loss)"]
  M --> V["verifier 1:3-4\n(Read-Only Gate)"]
```

每个原生 Swarm 的全部状态只落在本地 **4 个文件** 里（`<appData>/brain/<conv-id>/.system_generated/swarm/`）：

| 文件 | 作用 |
| :--- | :--- |
| `swarm.json` | 蜂群元信息与后端标识（`version`, `backend`, `swarm_id`, `created_at`） |
| `members.json` | 全员花名册、当前模型、`workspace_mode`、`phase`（`waiting` = **0 Token 休眠**）与游标 |
| `board.jsonl` | 只增不改的 `#seq` 共享留言板账本，重启不丢，支持 `#seq` 精确引用 |
| `plan.json` | 驱动右侧 Swarm UI `Overview` 视图的目标与成果分组（可用 `plan-check` 校验） |

完整协议拆解见 **[`docs/internals.md`](docs/internals.md)**。

---

## 交互式工作台 & 离线回放器

无需部署任何后端，打开 **[在线工作台](https://harzva.github.io/swarm-power/)** 或直接双击本地 `index.html` 即可使用（浅色 / 深色双主题 + 中英双语切换）：

- **交互式架构图**：点击任意节点查看协议载荷与「原生默认 vs 狂暴模式」对比
- **狂暴指令生成器**：6 套实战架构模板，实时生成零冲突分工表与合法 `plan.json`（一键复制 / 下载）
- **留言板回放器**：内置 2 份脱敏实构样例，也支持**纯浏览器本地导入**你的脱敏 JSON 逐帧回放（零上传）

| 狂暴指令生成器 | 留言板回放与门铃效率检查器 |
| :---: | :---: |
| ![SwarmPower 狂暴指令生成器](docs/screens/workbench-composer.png) | ![SwarmPower 留言板回放器](docs/screens/workbench-inspector.png) |

---

## 零依赖 CLI 工具（`swarmpower.py`）

```bash
python3 swarmpower.py install --dry-run                                        # 预览安装路径
python3 swarmpower.py doctor                                                   # 体检 built-in 技能与会话数
python3 swarmpower.py compose --preset fullstack-feature --mode turbo --stack-goal
python3 swarmpower.py plan-check examples/sample-swarm-turbo-11/plan.json      # 校验 plan.json
python3 swarmpower.py inspect --dir examples/sample-swarm-channels-14          # 统计门铃与 #seq 引用率
python3 swarmpower.py inspect --dir <path> --export-sanitized replay.json      # 自动脱敏路径与密钥
```

详细文档见 **[`docs/cli.md`](docs/cli.md)**。

---

## 脱敏实测统计（32 个本地真实 Swarm 会话）

通过 `python3 swarmpower.py inspect --brain-root <dir> --summary` 仅聚合统计匿名数字（零标题、零 UUID、零路径、零正文）：

- **分析会话数**：`32` 个真实本地 Swarm 会话
- **共享留言板总量**：`2,658` 条（`526` 条 `brief` / `2,132` 条 `normal`）
- **中位任务人数**：`9` 人（单会话累计最多 `99` 个生命周期成员）
- **`#seq` 引用率**：`57.4%` 的常规消息直接引用 `#seq` 而不是复制粘贴日志
- **`@all` 广播率**：仅 **`0.5%`**（`13 / 2,658`）——严格遵守门铃经济学
- **`plan.json` 覆盖率**：`68.8%`（`22 / 32`）

---

## 安全与隐私承诺

- **100% 离线零遥测**：`swarmpower.py` 与 `index.html` 均零外部网络请求、零第三方依赖。
- **自动脱敏**：`--export-sanitized` 自动抹除绝对路径与常见密钥前缀；`--summary` 仅输出汇总数字。
- **MIT 开源协议**：欢迎 Fork、魔改与 PR 新场景模板。如果这个仓库让你的 Antigravity 效率翻倍，**顺手点个 Star 收藏不迷路** ⭐
