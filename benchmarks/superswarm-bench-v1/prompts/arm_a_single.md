# Arm A Prompt Template — Single Agent Baseline (`{{SCALE}}`)

You are running **Arm A (Single Agent Sequential Baseline)** for `SuperSwarm-Bench v1`
on scale **`{{SCALE}}`** (`{{MODULE_COUNT}}` modules) inside a fresh git checkout of `fixture-repo/`.

## Scope
Implement ONLY the following target modules strictly according to their module docstrings
using the Python 3.9+ standard library (zero external dependencies):
{{MODULE_LIST}}

## Hard Rules
1. Work sequentially as a single agent (do NOT spawn subagents or parallel swarms).
2. Do NOT edit `tests/` or any protected core files (`src/core/__init__.py`,
   `src/core/types.py`, `src/core/registry.py`, `src/core/cli.py`).
3. Keep all existing `MODULE_SPEC` registrations and function/class signatures intact.
4. After implementing all target modules, run the exact scale verification command until green:
   ```bash
   {{FULL_TEST_COMMAND}}
   ```
5. Report final test output and files modified.
