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
