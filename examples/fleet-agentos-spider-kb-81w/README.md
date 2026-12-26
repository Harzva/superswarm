# Sanitized 81-Worker Fleet Telemetry (`agentos-spider-kb-20261227`)

Real, anonymized multi-session **SuperSwarm SSS v2 (`+++ sss`)** telemetry captured from a live **6-slice / 81-worker (`88`-node)** parallel engineering campaign coordinating SpiderMap directory graph crawling, KB-Standard CLI & benchmark upgrades, two new Agent OS knowledge bases, Rust `atlas-engine` v0.8.0 binary shrinking, ContextHub Atlas UI integration, and SpiderMap v0.6.0 constellation visualization.

## Snapshot Census (`2026-12-26T18:19:52Z` / `2026-12-27 02:19:52 CST`)

| Metric | Value | Breakdown |
| :--- | :---: | :--- |
| **Parallel Child Sessions** | **`6`** | `fleet-81w-s1` .. `fleet-81w-s6` (all `running` in Round `R1`) |
| **Child Sub-Agent Workers** | **`74`** | `6 + 13 + 14 + 13 + 14 + 14` |
| **Meta-Coordinator Workers** | **`7`** | `e2e-verifier`, `fleet-auditor`, `integrator`, `monitor`, `quota-guard`, `trace-auditor`, `weknowledge-architect` |
| **Grand Total Workers** | **`81`** | `74` child workers + `7` meta workers |
| **Total Swarm Nodes** | **`88`** | `81` workers + `6` slice coordinators + `1` meta coordinator (`87` execution nodes + `1` root) |
| **Child Board Messages** | **`95`** | `8 + 14 + 20 + 18 + 19 + 16` |
| **Unique Directed Collaboration Edges** | **`129`** (`140` incl. meta) | Child slices: `10 + 24 + 24 + 24 + 24 + 23` |
| **Weighted `@mention` Interactions** | **`310`** (`330` incl. meta) | `255` coord→worker · `17` worker→coord · **`38` peer-to-peer** |
| **Rework Rounds / Stuck Workers** | **`0` / `0`** | `off_limits` SHA-256 baseline active across `5` protected files |

## Per-Slice Summary

| Anonymized ID | Slice | Domain | Workers | Active | Board Msgs | Unique Edges | Weighted Mentions | Top Collaboration Edge |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `fleet-81w-s1` | `s1-spider-crawl` | `spider-core` | `6` | `1` | `8` | `10` | `10` | `backup-guard -> coordinator (x1)` |
| `fleet-81w-s2` | `s2-kb-core-cli` | `kb-engine` | `13` | `4` | `14` | `24` | `62` | `coordinator -> cli-integrator (x8)` |
| `fleet-81w-s3` | `s3-kb-expansion` | `kb-catalog` | `14` | `3` | `20` | `24` | `42` | `coordinator -> sync-engineer (x8)` |
| `fleet-81w-s4` | `s4-atlas-rust-engine` | `agent-os-rust` | `13` | `4` | `18` | `24` | `53` | `coordinator -> release-builder (x7)` |
| `fleet-81w-s5` | `s5-atlas-builder-ui` | `agent-os-hub` | `14` | `4` | `19` | `24` | `78` | `coordinator -> atlas-builder-writer (x11)` |
| `fleet-81w-s6` | `s6-spidermap-v06` | `spidermap-ui` | `14` | `2` | `16` | `23` | `65` | `coordinator -> cli-dev (x7)` |

## Bundle Contents

| File | Description |
| :--- | :--- |
| [`fleet-status-sanitized.json`](fleet-status-sanitized.json) | Full anonymized 6-slice / 81-worker (`88`-node) telemetry snapshot (`superswarm.sanitized_fleet_status.v1`), including per-worker roles, `wake_mode` states, sidebar HUD state, and 4D tags. |
| [`collaboration-edges-sanitized.json`](collaboration-edges-sanitized.json) | Directed inter-agent collaboration graph (`129` child unique edges / `310` weighted mentions + `11` meta unique edges / `20` mentions) with `coord_to_worker`, `worker_to_coord`, and `peer_to_peer` edge classification. |
| [`timeline-milestones.jsonl`](timeline-milestones.jsonl) | Chronological UTC (`+ CST`) event log covering meta init, 6-slice launch, 3-lock bootstrap, `quota-guard` Claude exhaustion alert & in-place Gemini 4 Neon hot-swap, 02:15 CST all-6-slices-running sync, `converge.py` checkpoint, and live 81-worker census. |
| [`sanitize_and_export.py`](sanitize_and_export.py) | Zero-dependency Python 3.9+ exporter that reads campaign & swarm files read-only, deterministically anonymizes all UUIDs/paths/secrets, runs an automated zero-leak self-audit, and regenerates the bundle. |
| [`SANITIZATION.md`](SANITIZATION.md) | Complete anonymization contract, deterministic ID mapping scheme, scrubbing rules, and verification results. |

## Quick Inspection Commands

```bash
# 1. Verify worker census & node totals
python3 -c 'import json; d=json.load(open("fleet-status-sanitized.json")); print(json.dumps(d["census"], indent=2))'

# 2. Inspect collaboration edge totals and peer-to-peer share
python3 -c 'import json; g=json.load(open("collaboration-edges-sanitized.json")); print(json.dumps(g["totals"], indent=2))'

# 3. Pretty-print chronological milestone timeline
python3 -c 'import json; [print(f"{r[\"ts\"]} [{r[\"phase\"]}] {r[\"summary\"]}") for r in map(json.loads, open("timeline-milestones.jsonl"))]'
```

## Refreshing Once the Campaign Finishes

`sanitize_and_export.py` supports two read-only export modes:

- `--mode snapshot` (default): reproduces the locked `latest_status.json` 81-worker live snapshot.
- `--mode live`: re-scans live child `members.json`, `board.jsonl`, and slice handoffs to capture post-completion worker counts, final collaboration graphs, and acceptance milestones in one command:

```bash
python3 sanitize_and_export.py \
  --campaign-dir <path-to-campaign-root> \
  --brain-root <path-to-antigravity-brain> \
  --out-dir . \
  --mode live
```

See the full experiment analysis and **Native Swarm vs SuperSwarm** comparison in [`../../docs/experiments/2026-12-27-fleet-81-workers-live.md`](../../docs/experiments/2026-12-27-fleet-81-workers-live.md).
