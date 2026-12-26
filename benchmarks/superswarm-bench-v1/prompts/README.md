# SuperSwarm-Bench v1 — Exact Reproducible Prompt Templates

All A/B benchmark arms receive identical module specifications (from the stub
docstrings in `fixture-repo/src/modules/`) and run on the exact same model. The
ONLY controlled variable between arms is the orchestration topology and guardrails:

| Template | Benchmark Track | Orchestration Topology |
| :--- | :--- | :--- |
| [`arm_a_single.md`](arm_a_single.md) | Dim 1 & 2 (`S-2`, `M-6`, `L-12`) | Single sequential agent in 1 fresh git clone |
| [`arm_b_native_swarm.md`](arm_b_native_swarm.md) | Dim 1 & 2 (`S-2`, `M-6`, `L-12`) | Native single-session `/swarm` (shared working copy, no `CONTRACT.md` / `off_limits` SHA gate) |
| [`arm_c_superswarm_slice.md`](arm_c_superswarm_slice.md) | Dim 1 & 2 (`S-2`, `M-6`, `L-12`) | SuperSwarm Berserk Mode (disjoint vertical worktree slice + frozen `CONTRACT.md` + `off_limits` SHA gate + cold-start verifier) |
| [`dim3a_baseline_template.md`](dim3a_baseline_template.md) | Dim 3A (`case_01..05`) | Rework round WITHOUT `context-pack` (stale R1 summary only) |
| [`dim3a_context_pack_template.md`](dim3a_context_pack_template.md) | Dim 3A (`case_01..05`) | Rework round WITH deterministic `CONTEXT_PACK_R1.md` (`[STALE]` SHA drift + `dead_ends`) |

Per-case instantiated Dim 3A prompts are also committed directly inside each
`../rework-fixture/case_0X_*/prompt_baseline.md` and `prompt_context_pack.md`.
