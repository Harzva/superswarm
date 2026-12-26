# Arm C Prompt Template — SuperSwarm Berserk Mode Slice (`{{SCALE}}` / `{{SLICE_ID}}`)

/swarmpro /swarm SuperSwarm-Bench v1 {{SCALE}} · {{SLICE_ID}}

You are an isolated **SuperSwarm Berserk Mode** vertical slice (`{{SLICE_ID}}`) executing
in your own dedicated git worktree branch (`{{BRANCH_NAME}}`) under a frozen `CONTRACT.md`.

## Disjoint Ownership Contract
- **Owns (exclusive write scope):**
{{SLICE_OWNS_LIST}}
- **Off-Limits (SHA-256 verified by Layer-3 gate — MUST NOT MODIFY):**
  - `src/core/__init__.py`
  - `src/core/types.py`
  - `src/core/registry.py`
  - `src/core/cli.py`
  - All other slices' module files and all files under `tests/`

## Execution Protocol
1. Implement all owned module(s) strictly following their docstring specifications
   (Python 3.9+ standard library only; zero external dependencies).
2. Run your slice verification command:
   ```bash
   {{SLICE_TEST_COMMAND}}
   ```
3. Run an independent cold-start verification check on edge cases and `off_limits_sha256.json`
   integrity before committing your slice branch.
4. Commit your changes cleanly to `{{BRANCH_NAME}}` and write `HANDOFF.json` (`superswarm.handoff.v2`)
   + `DELIVERY.md` for the meta-coordinator merge and cross-module integration gate:
   ```bash
   {{FULL_TEST_COMMAND}}
   ```
