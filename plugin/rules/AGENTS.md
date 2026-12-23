# SuperSwarm Observatory Plugin Rules

- **Default OFF (Opt-In Only):** Do **NOT** automatically call `superswarm_live_card` or `open_superswarm_observatory` during `/superswarm` or `/swarmpro` sessions! Keep the default experience 100% native Antigravity Swarm (`plan.json` + `Screenshot:` timeline + native Swarm UI).
- **When to call:** **ONLY** call `open_superswarm_observatory` or `superswarm_live_card` when the user explicitly asks (e.g., `"打开 SuperSwarm 面板"`, `"show live card"`, or flags `--panel` / `--card` / `--observatory`), OR when the user opens `SuperSwarm` manually from the sidebar / `+` menu.
- Whenever explicitly called from a conversation, call it **AFTER** `swarm{action:"add"}` and writing `plan.json`, and **ALWAYS pass the real current `Conversation ID` as `swarm_id`** (never `{}` / omitted on `superswarm_live_card`, and never a literal placeholder like `<conversation_id>` or `current`) so each card stays strictly isolated to its own conversation:
  - `open_superswarm_observatory({ "swarm_id": "<ACTUAL_CONVERSATION_ID>" })` — opens or refreshes the right side-pane Observatory (`aux_pane`).
  - `superswarm_live_card({ "swarm_id": "<ACTUAL_CONVERSATION_ID>" })` — renders the inline 4-state progress card directly in the conversation.
- Never expose private local paths, raw tokens, or secrets in plugin rules or tool arguments.
