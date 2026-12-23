# SuperSwarm

**为你的 Google Antigravity 原生 Swarm 开启 `+ / ++ / +++` 狂暴模式。**

不造冗余轮子——直接把 Antigravity 原生 **12 项隐藏蜂群能力** 全部拉满。提供 **`plus (+)` / `pro (++)` / `ultra (+++)` / 不设限 (`<N>`)** 四档并发体系、零依赖 CLI（`superswarm.py`）、**原生 HTML/CSS/SVG 交互式 4 态驾驶舱与 12 项能力矩阵**，并保留 **5 张脱敏实机截图** 作为可放大核验的原始证据。

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](superswarm.py)
[![Live Workbench](https://img.shields.io/badge/Interactive-Workbench-2563eb.svg)](https://harzva.github.io/superswarm/)

**[打开原生交互式工作台](https://harzva.github.io/superswarm/)** · **[下载 ZIP](https://github.com/Harzva/superswarm/archive/refs/heads/main.zip)** · **[底层机制深度拆解](docs/internals.md)** · **[English README](README.en.md)**

![SuperSwarm 原生交互式 12 项能力矩阵与 +/++/+++ 档位体系](docs/screens/workbench-overview.png)

> 👆 **在线工作台采用纯原生 HTML/CSS/SVG 清晰渲染**（浅/深双主题、中英切换、放大任意倍不糊），真实实机截图集中保留在下方「实机证据留存库」供点击放大核验。

---

## 4 档并发体系（取消 16 人硬封顶）

Antigravity 原生 `/swarm` **没有硬性水平人数上限**（官方仅限制 subagent 递归嵌套深度 ≤ 10 层）。本机 32 场真实实测中，单场最高累计已跑到 **`99` 个成员**（另一场 `73` 成员 / `641` 条消息）：

| 档位 / 快捷命令 | 活跃并发 | 适用场景 | 自动拉满的原生机制 |
| :--- | :---: | :--- | :--- |
| **`/superswarm +`**（`plus`） | **6–8** | 日常中型功能、单仓前后端 + QA | `plan.json` + 单文件归属 + 只读 `verifier` + `monitor` |
| **`/superswarm ++`**（`pro` / `狂暴`） | **8–16** | 跨端全栈、多模块重构（主力甜点） | + `#channel` 自动分频 + `workspace:"share"` + `Screenshot:` 时间线 |
| **`/superswarm +++`**（`ultra` / `超载`） | **16–32**（波次 **50–100+**） | 大仓迁移、多维深研、大规模批处理 | + `tasks`/`n` 分片 + 分层小队长（≤10 层）+ `fork` + `-j2` + 热切模型 |
| **`/superswarm <N>`**（`uncapped` / `不设限`） | **不设硬上限** | 30–50+ 只读审稿 / 文献 / 资产全量扫描 | `>32` 仅提示资源风险；写代码建议波次池 ≤24 |

> 完全向后兼容旧命令 `/swarmpro` 与脚本 `swarmpower.py`。

---

## 12 项原生 Antigravity Swarm 能力全拉满清单

先说清事实边界：**右侧实时可视化面板（`Overview / Board / Members / Graph`、`GOAL`、`Running` 工具流、`Threads` 进度条、`Stuck` / `Waiting` 告警、`Zzz` 休眠头像）100% 是 Google Antigravity 原生内置的**；SuperSwarm 通过规范化工作流把这 12 项原生能力全部打开：

| # | 原生能力 | SuperSwarm 效果 |
| :--- | :--- | :--- |
| 1 | `swarm{action:"title"}` | Turn 1 立即命名，驾驶舱标题清晰 |
| 2 | `plan.json`（`swarm_pane`） | Turn 1 强写 + 实时刷新 → 点亮 `GOAL`、`Threads` 与进度条 |
| 3 | `Screenshot:` 视觉时间线 | UI 任务自动汇入原生 Overview 实图进度卷轴 |
| 4 | `swarm_wait` 0-Token 休眠 | 空闲成员挂 `Zzz` 不消耗任何 Token，随时唤醒复用 |
| 5 | `board.jsonl` `#seq` 账本 | 强制 `#seq` 引用（实测 **57.4%**），取代复制长日志 |
| 6 | 门铃 `@mention` 协议 | 禁写 `(cc @coordinator)`；`@all` 实测仅 **0.5%** |
| 7 | `#channel` 自动分频 | `>= 8` 人自动拆 `#core` / `#ui` / `#qa` + `@#channel` |
| 8 | `workspace:"share"` / `"branch"` | 写作者隔离工作树，严守 Land-Before-Kill |
| 9 | `tasks` / `n` 批量分片 | 一条调用拉起同构分片组（支撑 `+++` / `50+`） |
| 10 | `fork:"<member>"` 热上下文分叉 | 保留已读代码记忆，避免冷启动重扫 |
| 11 | 原地 `swarm{action:"model"}` | 遇到限流/额度不足原地切换，零上下文损失 |
| 12 | `monitor` (`*/3 * * * *`) + `Stuck`/`Waiting` 恢复 | 3 分钟哨兵（实测救场 **190 次**）+ 可叠 `/goal` 过夜 |

---

## 原生交互式协作图谱 & 33 分钟泳道

| 原生矢量协作图谱 + 可点击 33m 泳道 | `+/++/+++/50` 并发指令生成器 |
| :---: | :---: |
| ![原生交互式协作图谱与 33m 泳道](docs/screens/workbench-collab.png) | ![SuperSwarm 指令生成器](docs/screens/workbench-composer.png) |

---

## 实机证据留存（5 张脱敏原图）

1. **满载运行态 (`Running 4` · `1 of 8 done` · `Zzz` 0-Token 休眠)**：[`swarm-live-running-9workers.png`](docs/screens/swarm-live-running-9workers.png)
2. **进度推进态 (`GOAL` · `3 of 8 done` · `Moving 3/4`)**：[`swarm-live-progress-3of8.png`](docs/screens/swarm-live-progress-3of8.png)
3. **4 态完整展开 (`Waiting on @coordinator` 黄 / `Moving` 蓝 / `Not started` 灰)**：[`swarm-live-waiting-4states.png`](docs/screens/swarm-live-waiting-4states.png)
4. **故障熔断态 (`Stuck 1` 红 · `@discover-page hit an error`)**：[`swarm-live-stuck-alert.png`](docs/screens/swarm-live-stuck-alert.png)
5. **11 并发启动实录 (`MobileCore` · 33m34s 闭环)**：[`swarm-live-turbo-11workers.png`](docs/screens/swarm-live-turbo-11workers.png)

> 32 场本地真实蜂群脱敏汇总（`558` 成员 · `2,658` 消息 · `6,243` 有向协作边）：**`2,157` 条**（34.5%）点对点直连边 · **`283` 次**（48.3%）独立 Verifier 打回返修 · **`190` 次** `monitor` 哨兵自主救场 · **`74.4%`** 优雅退役。

---

## 原生 Antigravity MCP App 插件（SuperSwarm Observatory）

除 CLI 与 `SKILL.md` 外，SuperSwarm 还提供零依赖 **Native Antigravity MCP App 插件**（`plugin/`），支持直接安装到 `~/.gemini/config/plugins/superswarm/`（自动附带独立运行所需的 `SKILL.md` 与 `presets.json`，已有文件不同时自动生成带时间戳备份）：

- **Inline Card**（`superswarm_live_card` → `ui://superswarm/live-card.html`）：对话内紧凑状态卡，展示 4 态分段进度条（Moving / Waiting / Stuck / Not started）、12/12 能力徽章与快捷动作。
- **`aux_pane` 侧栏工作台**（`open_superswarm_observatory` → `ui://superswarm/observatory.html`）：停靠在右侧栏的完整 5 视图观测台（雷达与 4 态驾驶舱、12 项能力审计、矢量协作图谱与泳道、`+/++/+++/不设限` 启动器、Stuck/Waiting 急救）。
- **`global` 全局视图**（`open_superswarm_observatory`）：从 Antigravity 全局入口打开同一完整观测台，支持浅/深主题同步与中英切换。

---

## 30 秒安装开用

```bash
git clone https://github.com/Harzva/superswarm
cd superswarm
python3 superswarm.py install --target both --with-mcp-app   # 安装 SKILL.md + 原生 MCP App 插件
python3 superswarm.py doctor                                 # 环境体检（含 plugin:superswarm 校验）

# 生成任意档位指令与合法 plan.json
python3 superswarm.py compose --mode +   --preset fullstack-feature
python3 superswarm.py compose --mode ++  --preset cross-platform-mobile --stack-goal
python3 superswarm.py compose --mode +++ --workers 24 --stack-goal
python3 superswarm.py compose --mode uncapped --workers 50 --preset deep-code-audit
```

MIT 开源 · 100% 离线零遥测。觉得有用欢迎点个 **Star** ⭐
