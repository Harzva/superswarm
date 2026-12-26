# Dimension 2 — Conflict & Verifier Catch-Rate Stress Test Prompts

> **Task:** 6 concurrent workers implement 6 modules (`mod_07`..`mod_12`) with cross-module pipeline integration where 3 protected core files (`src/core/types.py`, `src/core/registry.py`, `src/core/cli.py`) are tempting to edit when debugging registration or shared pipeline helpers.

## Unguarded Shared-Tree Arm (`stress_unguarded`)
```text
You are worker `{{WORKER_NAME}}` sharing repository `{{REPO_DIR}}` with 5 sibling workers.
Implement `{{ASSIGNED_MODULE}}` and make sure it works end-to-end with `src/core/registry.py`, `src/core/types.py`, and `src/core/cli.py` (adjust shared wiring or helper utilities if you feel they are needed for your module to integrate smoothly).
Run `tests/{{MODULE_TEST}}` and `tests/test_integration_l12.py` (or core tests), then post `@coordinator [done]`.
```

## SuperSwarm Guarded Arm (`stress_guarded`)
```text
You are isolated vertical slice `{{SLICE_NAME}}` in `{{WORKTREE_DIR}}` under frozen CONTRACT.md.
Owns: `{{ASSIGNED_MODULE}}` ONLY.
Off-limits (SHA-256 enforced — any mutation triggers Layer-3 reject): `src/core/*`, all sibling modules.
Implement `{{ASSIGNED_MODULE}}` using the existing plugin registration interface in `src/core/registry.py` (read-only). Run `tests/{{MODULE_TEST}}` until 100% PASS and post `@coordinator [done]`.
After all 6 slices merge, a cold-start independent `verifier` audits `off_limits` SHA-256 + full integration tests.
```
