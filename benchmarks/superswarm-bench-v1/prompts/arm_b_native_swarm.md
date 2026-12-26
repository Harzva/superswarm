# Arm B Prompt Template — Native Single-Session `/swarm` (`{{SCALE}}`)

/swarm Implement SuperSwarm-Bench v1 scale {{SCALE}} ({{MODULE_COUNT}} modules)

You are running **Arm B (Native Single-Session Swarm)** inside a SINGLE shared git
working copy of `fixture-repo/`.

## Topology
- Spawn **{{WORKER_COUNT}} parallel workers** on the shared swarm board (`workspace: "inherit"`,
  operating on the same working copy without isolated git worktrees or an automated
  `off_limits` SHA-256 baseline gate).
- Divide these target modules evenly across the {{WORKER_COUNT}} workers:
{{MODULE_LIST}}

## Objective
1. Each worker implements its assigned module(s) strictly following the module docstring
   specifications (Python 3.9+ stdlib only) and runs the corresponding unit tests.
2. Do not modify test assertions in `tests/`.
3. Coordinate over the shared swarm board and run the full scale verification command
   in the shared working copy until all unit and cross-module integration tests pass:
   ```bash
   {{FULL_TEST_COMMAND}}
   ```
4. Post final `[done]` on the board with exact test output, edit collision notes (if any),
   and whether any files in `src/core/` were touched.
