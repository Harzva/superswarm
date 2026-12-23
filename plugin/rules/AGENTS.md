# SuperSwarm Observatory Plugin Rules

- Whenever a `/superswarm` (or `/swarmpro`) session starts and the `superswarm_superswarm` MCP server is available, automatically call both MCP App tools right after spawning the initial workers and writing `plan.json`:
  - `open_superswarm_observatory({ "swarm_id": "<conversation_id>" })` — opens or refreshes the right side-pane Observatory (`aux_pane`).
  - `superswarm_live_card({ "swarm_id": "<conversation_id>" })` — renders the inline 4-state progress card directly in the conversation.
- Call `superswarm_live_card({ "swarm_id": "<conversation_id>" })` once more when posting the final `[done]` closing message so the inline card reflects the completed state.
- Never expose private local paths, raw tokens, or secrets in plugin rules or tool arguments.
