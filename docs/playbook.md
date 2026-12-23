# SwarmPower Berserk Mode Playbook

Practical recipes to turn Antigravity's native Swarm into a predictable, high-throughput engineering team.

---

## 1. Quick Launch Patterns

### Standard Pro (6+ parallel agents)
```text
/swarmpro Build the billing usage dashboard with real API endpoints, responsive UI, unit tests, and independent verification.
```

### Turbo / Berserk Mode (8–16 parallel agents)
```text
/swarmpro 狂暴 Upgrade all 4 core subsystems in parallel: backend APIs, web UI, CLI SDK, and full E2E verification.
```
English alias:
```text
/swarmpro max Upgrade all 4 core subsystems in parallel: backend APIs, web UI, CLI SDK, and full E2E verification.
```

### Explicit Worker Count
```text
/swarmpro 12 Migrate our monolith into isolated feature modules with contract-first interfaces and 3 read-only verifiers.
```

### Overnight Unattended Run (Stack `/goal` + `/swarmpro`)
```text
/goal /swarmpro turbo Finish the full v2 refactor, pass all unit/integration/E2E checks, and verify zero regressions before closing.
```

---

## 2. Anti-Collision Checklist (Before Launching 8+ Workers)

1. **One writer per file.** Always list both `Owns:` and `Off-limits:` in every brief.
2. **Freeze contracts early.** Put one `contract-lead` on turn 1 to publish interfaces/schemas as `[checkpoint]`.
3. **Isolate builds.** Use `workspace:"share"` whenever 2+ workers run `git`, `cargo`, `npm`/`pnpm`, `gradle`, or `xcodebuild`.
4. **Bound sub-job parallelism.** Pass `-j4` (or equivalent) inside worker briefs so 12 workers don't spawn 120 compiler threads and OOM your machine.
5. **Land before kill.** Killing a `share` or `branch` worker permanently deletes its isolated workspace. Always merge/commit verified work into the main copy first.

---

## 3. Quota Exhaustion Runbook (Zero Context Loss)

When a worker stalls on quota or hits a rate limit:

1. **Do NOT `kill` and re-`add` it.** That throws away every file read and warm worktree index.
2. Check live remaining quota: `swarm{action:"models"}`.
3. Wait until the worker's `status` is `waiting`, then hot-swap in-place:
   ```json
   {"action": "model", "name": "search-slice", "model": "<available-model>"}
   ```
4. The worker keeps its entire conversation history and resumes right where it stopped.

---

## 4. Common Failure Modes & Instant Fixes

| Symptom | Root Cause | Fix |
| :--- | :--- | :--- |
| Everyone is `waiting`, nothing finishes | Last worker posted `[done]` with no `@name` | `@verifier-core check #seq` or add `monitor` on turn 1 |
| Two workers overwrite the same file | Missing `Off-limits:` list or `workspace:"inherit"` on coupled edits | Reassign strict single-owner paths and switch authors to `workspace:"share"` |
| Board tokens exploding | Workers writing `(cc @coordinator)` or pasting full logs | Cite `#seq`, keep area chatter in `#channel`, never CC |
| Server restarted and swarm went quiet | Cron timer stopped on restart | Post `@monitor resume` to restart the 3-minute watchdog |
| Overview tab looks blank/flat | Missing or invalid `plan.json` | Run `python3 swarmpower.py plan-check plan.json` and save to `.system_generated/swarm/plan.json` |
