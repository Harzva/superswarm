# Codex 对话中的 SuperSwarm 实时卡片

在支持 MCP Apps 的 Codex 对话中，发起者调用一次 `superswarm_live`。卡片每两秒通过宿主调用只读工具 `superswarm_read_status`。用户不需要切到浏览器、EdgeDeck 或 Antigravity。原生 Antigravity 继续负责 Worker 和看板。

## 本机启用

从 SuperSwarm 仓库根目录运行，确保 CLI 使用桌面端当前账号的 Codex 配置目录。先查看是否已有同名服务，以免覆盖不同安装。

```sh
codex mcp get superswarm_inline
codex features list | grep enable_mcp_apps
```

如果缺少服务，在 macOS 上使用下面的注册命令。其他系统请把 Python 换成实际的 Python 3.9 或更高版本。

```sh
codex mcp add superswarm_inline -- /usr/bin/python3 -I -B "$PWD/plugin/server/codex_inline.py"
```

若当前 Codex 版本提供 `enable_mcp_apps` 且未开启，使用 `codex features enable enable_mcp_apps`。这是本次实测版本的实验选项。无需启动额外的网页服务。无需覆盖反重力现有的插件目录。

## 设置里已启用，原对话仍然缺工具

先查当前会话的工具目录。`codex mcp get superswarm_inline` 只检查配置，`mcpServerStatus/list` 也可能列出当前对话尚未加载的服务。

| 观察结果 | 处理办法 |
| --- | --- |
| 设置里找不到服务 | 确认 CLI 和桌面端指向同一账号的配置目录，再按上文注册一次 |
| 服务器能列出两个模型工具，旧对话里缺少其中之一 | 让持有该对话的宿主重载 MCP，下一轮检查工具目录 |
| 卡片出现，但 `inline_ready` 仍为假 | 保持原卡可见，确认宿主报告 `inline`，用本次 `view_id` 核查。不要替卡片调用读取工具 |
| 旧日志有 `resources/templates/list` 的 `-32601` 错误 | 更新插件。卡片使用固定资源 URI，服务应返回空的 `resourceTemplates` 列表 |

桌面端若没有可用的 MCP 重载动作，等其他任务结束后完全退出客户端，再打开原对话发送一条新消息。macOS 可用 `⌘Q`。只关闭窗口、切换服务开关或回到仍然加载着的旧对话，都可能保留原来的工具列表。无需删除会话或重新注册同名服务。

自建客户端可以在**持有该会话的现有连接**上调用 [App Server 的 MCP 重载接口](https://learn.chatgpt.com/docs/app-server#api-overview)，等待成功响应，再进入下一轮。另启服务进程只影响那个进程里的会话。

```json
{"jsonrpc":"2.0","id":1,"method":"config/mcpServer/reload","params":null}
```

在同版本的本地协议测试中，服务注册后新建的对话能看到工具。旧对话只写开关后仍看不到，显式重载或完全重启宿主并恢复原对话后才可见。即使服务返回了内嵌资源，也要另行核验卡片的刷新回执。

## 先看到卡片，再启动任务

当用户要求「只看本次实时运行，卡片可用才启动」时，先选一个全新、尚未注册的战役编号。下面是给当前 Codex 会话的工具参数。不要用命令行另起一个宿主代替当前消息。

1. 先看本对话的工具目录。需要同时有 `superswarm_live` 和 `superswarm_check_inline`。若缺少工具，报告未加载并停在启动之前。
2. 在本对话调用一次 `superswarm_live`，传入 `{"fleet_id":"my-new-fleet-001","live_only":true}`，将示例中的编号换成当次唯一的 ASCII 编号。初次返回应是 `connection=waiting`。读取 `structuredContent.view_id`。此时未启动 Worker。
3. 约 5 秒后，调用 `superswarm_check_inline`，传入相同的 `fleet_id` 和刚返回的 `view_id`。只在 `live_only=true` 且 `inline_ready=true` 时继续。检查工具不渲染第二张卡。禁止代替卡片主动调用 `superswarm_read_status` 来获得回执。
4. 使用原编号登记并启动任务，核对当前消息中同一张卡从等待进入工作状态。每次读取只保留当前状态，不加载或保存历史，不弹出窗口。最近一次请求超过 7 秒、宿主未报告内嵌模式、返回了另一个视图或用户看不到卡片时，不凭配置或孤立测试结果放行新演示。

连接回执来自当前 MCP 服务进程，按视图分别记录，最多保留 128 项。卡片在布局完成、文档可见且宿主报告 `inline` 时才发送内嵌状态。连续两次有效读取至少间隔 1 秒。回执能证明组件在请求数据，最终显示效果仍以当前对话画面为准。重启服务后旧回执失效。

## 在对话中使用

1. 调度时沿用 `swarm_fleet.py launch --initiator codex`。单组 CLI 任务先将真实协调会话对应的 manifest 注册到已有的 fleets.json。
2. 目标战役编号确定后，直接在 Codex 当前对话中调用一次 `superswarm_inline` 的 `superswarm_live`。只传 `{"fleet_id":"实际战役编号"}`。在等待 Worker 前调用。只传已登记的编号，禁止传文件名或选择最近一场。
3. 卡片显示真实计数和小组成员。拖动后仍接收新状态，点击「回到实时」恢复跟踪。只有状态变化才形成新采样，横轴按采样顺序排列，不代表等长时间。归档后停止轮询。断线保留最近读数并退避重连。
4. 卡片外的发起者可在重要节点运行 `python3 -I -B plugin/server/codex_inline.py --save-point "$FLEET_ID"`。这一步只保留该次实际读数，最多 180 个状态变化。它在 manifest 旁写同名的 `.inline.json`，不改 manifest。三个 MCP 工具均不写文件，也不下发控制指令。没有保存的历史时，新卡片从打开时的读数开始。
5. 可用 `swarm_fleet.py widget --manifest "$F" --compact --offline` 交叉核对。看板回执和正式签收分别计数。单凭待命、静默或某条完成消息不会触发清理。

## 先看分工和交付顺序

对话里的标题写这次要做的事。尚未加入的成员只显示分工。开始执行后，需核查和还在做的任务排在前面。第一份可验证的交付会带出成员名和任务。组员交齐、组长回报、材料齐备、总控签收分开显示。断线时保留最后一次成功读取的内容。

从 Codex 发起新任务时，给每个分组的 `worker_tasks` 提供短标题。键对应真实 Worker 名，值是用户能看到的任务名。比如以下片段可放入分组规格。

```json
{"worker_tasks":{"layout":"检查手机排版","images":"查找加载慢的图","links":"核对按钮跳转"}}
```

`launch --initiator codex` 会让组长在原生计划里填写可公开的短标题。成员加入后优先使用本轮已登记的分工，未指定时读取新分组的 `plan.json` 中 `tasks` 的短标题。若分组的任务涉及隐私，在该组设置 `"public_plan_tasks": false`，仅登记可对外展示的短标题。旧分组不会自动展示过去的任务字符串。不要将提示、聊天原文、私人信息、文件路径、链接或凭据写入公开标题。

已有分组或临时调整分工时，由总控在本机补充本轮标题。`F` 是本次 manifest 路径，`page` 替换为实际分组编号。该命令不启动新成员。

```sh
python3 scripts/swarm_fleet.py register --manifest "$F" \
  --worker-task "page:layout:检查手机排版" \
  --worker-task "page:images:查找加载慢的图" \
  --worker-task "page:links:核对按钮跳转"
```

- 每名成员用自己的名字在原生看板以 `[done]` 开头回报。卡片按本组的看板序号判断先后。交付时间来自看板，顶部时间是本次读取时间。
- 缺少回执、同序号并列、无法区分返工轮次时，不猜谁先交。各组看板独立计数。大于 12 人的编组收起成员列表，保留各组任务、进度和可核实的组内首交。
- 只看当前进度时用 `live_only=true`。完整模式的本地历史只保存计数和状态，历史点不会套用后来收到的交付顺序。

## 验证与排障

- 先核对 `codex mcp get superswarm_inline`，再核对当前对话的可调用工具。运行中的会话可能仍使用原来的目录。需要时，在当前工作结束后重新打开 Codex。切勿不经用户同意中断正在运行的会话。
- 工具描述中 `_meta.ui.resourceUri` 指向 `ui://superswarm/codex-inline-v2.html`，`_meta["openai/ui"].preferredModelDisplayMode` 为 `inline`。显示偏好必须在描述中声明。读取工具仅对应用可见，避免每两秒追加一张卡片。
- 宿主收到 `item/started` 和 `item/completed` 时检查 `mcpAppUi`。按调用标识读取资源，应得到 `text/html;profile=mcp-app`。宿主只开放工具调用，无需对网页开放本机端口、文件访问或跨域网络。
- 实际桌面验收应看到当前消息内同一张卡片持续改变，拖回后仍能跟上最新状态。工具调用事件、隔离测试宿主、截图和回放分别标注。工具未加载时，已经运行的任务可以在对话中给出紧凑读数。需要先通过卡片验证的演示应保持未启动。
- 运行 `cd plugin/server && python3 -B -m unittest test_codex_inline test_fleet_feedback` 验证读数、回放、隐私和旧功能。测试使用隔离数据。

## 可选的本地控制台

需要多战役矩阵与血缘图时，从仓库根目录运行 `python3 -B plugin/server/fleet_http_bridge.py serve --auto-snapshot`。本机控制台位于 `http://127.0.0.1:3868/`，使用 `?fleet_id=编号` 固定一支舰队。设置 `SUPERSWARM_CONSOLE_DIR` 可指定已有控制台目录。已有工作台入口时直接复用它。对话卡片本身不需要 HTTP 服务。

`python3 superswarm.py install --target both --with-mcp-app` 同时安装控制台和脚本，但不会替你更改 Codex 的服务注册。已登记的 Codex 战役推进时，CLI 可以唤醒本机控制台。只需要对话时可在启动前设置 `SUPERSWARM_LIVE=0`，卡片仍由 MCP 工具刷新。`widget --compact --offline` 只读本地文件。不要提交战役快照、看板数据或采样文件。

## 停用

`codex mcp remove superswarm_inline` 只移除本服务。若这是唯一依赖上述实验选项的组件，且此前未开启，可以单独运行 `codex features disable enable_mcp_apps`。其他 MCP 服务与反重力插件无须调整。

[Codex App Server 事件协议](https://github.com/openai/codex/blob/main/codex-rs/app-server/README.md#mcp-app-ui) · [Codex 的工具描述读取逻辑](https://github.com/openai/codex/blob/main/codex-rs/core/src/mcp_tool_call.rs#L2451-L2469)
