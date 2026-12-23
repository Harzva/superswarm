# `swarmpower.py` CLI Reference

Zero-dependency Python 3.9+ CLI for installing `/swarmpro`, auditing Antigravity readiness, composing Berserk Mode launch prompts & `plan.json`, validating `plan.json`, and inspecting local board telemetry **offline with zero uploads**.

---

## Commands

### `install`
Install `.agents/skills/swarmpro/SKILL.md` cleanly with automatic timestamped backup if an existing file differs (idempotent if identical).

```bash
python3 swarmpower.py install --dry-run
python3 swarmpower.py install --target both   # antigravity | agents | both
```

### `doctor`
Verify local Antigravity built-in skills (`native_swarm`, `swarm_pane`, `swarm_monitor`), installed `swarmpro` skill, Python version, and count of local Swarm sessions (metadata count only — never reads private prompts).

```bash
python3 swarmpower.py doctor
```

### `compose`
Generate a ready-to-paste `/swarmpro` launch prompt, collision-free ownership roster, and valid `plan.json` from any preset.

```bash
python3 swarmpower.py compose --preset fullstack-feature --mode turbo --stack-goal
python3 swarmpower.py compose --preset cross-platform-mobile --workers 10 --format json
```

### `inspect`
Analyze any local Swarm folder (`board.jsonl`, `members.json`, optional `plan.json`, `swarm.json`) or run anonymized aggregate telemetry across a brain directory.

```bash
python3 swarmpower.py inspect
python3 swarmpower.py inspect --dir examples/sample-swarm-channels-14
python3 swarmpower.py inspect --dir examples/sample-swarm-turbo-11 --export-sanitized out.json
python3 swarmpower.py inspect --brain-root ~/.gemini/antigravity/brain --summary
```

### `plan-check`
Strictly validate `plan.json` against `swarm_pane` Overview constraints (`goal.title` 4–8 words, `goal.line` <=12 words, 1–6 threads, every worker in `tasks` assigned exactly once).

```bash
python3 swarmpower.py plan-check examples/sample-swarm-turbo-11/plan.json
```

---

## Privacy Guarantee

- **100% local & offline:** zero network calls, zero telemetry, zero external dependencies.
- `--summary` only emits aggregate counts and percentages — never session titles, conversation UUIDs, prompts, or file paths.
- `--export-sanitized` strips absolute user paths (`/Users/...`, `/home/...`, `C:\...`) and replaces long conversation IDs with anonymized short labels.
