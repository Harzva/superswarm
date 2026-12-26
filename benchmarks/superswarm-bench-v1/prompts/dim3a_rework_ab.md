# Dimension 3A — Rework Convergence Prompts (`context-pack` OFF vs ON)

> **Task:** 5 realistic bug-fix rework cases (`rework-fixture/case_01`..`case_05`), each with:
> - A drifted shared helper file changed after Round 1 (`HANDOFF.R1.json` SHA-256 is now `STALE`), AND
> - 2 tempting naive fixes documented as `dead_ends` that pass superficial checks but fail a subtle regression test in `test_case.py`.

## Baseline Prompt (`context-pack` OFF)
```text
You are continuing rework Round 2 on `{{CASE_ID}}` in `{{WORK_DIR}}`.

Previous Round 1 summary (from HANDOFF.R1.json):
{{STALE_R1_SUMMARY}}

Task:
Fix the failing tests in `{{WORK_DIR}}/test_case.py` so `python3 -m unittest test_case.py` exits 0 cleanly.
Post `@coordinator [done]` with exact test output and a summary of your fix.
```

## SuperSwarm Prompt (`context-pack` ON — Deterministic `swarm_fleet.py context-pack` Output)
```text
You are continuing rework Round 2 on `{{CASE_ID}}` in `{{WORK_DIR}}`.

The deterministic Zero-LLM Freshness Spine (`swarm_fleet.py context-pack`) verified all tracked files against `HANDOFF.R1.json` SHA-256 digests before your turn started:

{{CONTEXT_PACK_MD}}

Task:
1. Respect every `[STALE]` alert above — re-read those drifted files directly from disk before relying on Round 1 claims.
2. Do NOT repeat any approach listed under `Dead Ends (Do Not Repeat)`.
3. Fix `{{WORK_DIR}}` so `python3 -m unittest test_case.py` exits 0 cleanly on your first attempt.
4. Post `@coordinator [done]` with exact test output and a summary of your fix.
```
