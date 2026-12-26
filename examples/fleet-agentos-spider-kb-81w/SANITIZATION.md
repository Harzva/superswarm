# Sanitization & Anonymization Record (`fleet-agentos-spider-kb-81w`)

This document explains honestly and reproducibly how the public telemetry bundle in `examples/fleet-agentos-spider-kb-81w/` was derived from real local **SuperSwarm SSS v2 (`+++ sss`)** artifacts while guaranteeing **zero privacy, credential, or local filesystem leakage**.

## 1. What Was Preserved Verbatim (Authentic Telemetry)

To keep the public engineering benchmark verifiable and non-synthetic, the following real measurements were preserved verbatim:

- **Fleet & Slice Architecture:** `fleet_id` (`agentos-spider-kb-20261227`), 6 slice names (`s1-spider-crawl` through `s6-spidermap-v06`), domains, goals, planned task counts, and sidebar HUD states (`boot` → `running`).
- **Exact Worker Census:** `6 + 13 + 14 + 13 + 14 + 14 = 74` child workers + `7` meta-coordinator workers = **`81` real workers** (`87` execution nodes + `1` meta coordinator = **`88` total nodes**).
- **Worker Roles & Live States:** Exact worker roster names (e.g., `colony-runner`, `k0-discovery-dev`, `size-optimizer`, `parity-ui-verifier`, `quota-guard`, `monitor`), `wake_mode` (`working` vs `mentions` / `anything`), and active running counts (`18` child + `1` meta active at snapshot).
- **Collaboration Graph Weights:** Exact directed edge weights (`129` unique directed child edges / `310` weighted `@mention` interactions + `11` meta unique edges / `20` weighted mentions), board message counts (`95` across `s1`–`s6`), and edge kind splits (`255` coord→worker, `17` worker→coord, `38` peer-to-peer).
- **Chronological Timestamps:** Exact UTC and CST timestamps from `swarm.json`, `fleet_manifest.json`, `board.jsonl`, and `latest_status.json`.

## 2. Deterministic Anonymization Rules

All host-local identifiers were replaced deterministically by [`sanitize_and_export.py`](sanitize_and_export.py) so graph connectivity and per-agent provenance remain intact without exposing any raw host UUIDs:

| Raw Source Artifact | Deterministic Public Alias | Notes |
| :--- | :--- | :--- |
| Meta-coordinator conversation UUID | `fleet-81w-meta` | Mapped before text scrubbing; `parent:<8hex>` tags become `parent:fleet-81w-meta` |
| Child slice `k` (`1..6`) conversation UUID | `fleet-81w-s1` .. `fleet-81w-s6` | Ordered identically to `fleet_manifest.json` / `latest_status.json` |
| Meta-coordinator worker `i` (`01..07`) UUID | `w-meta-01` .. `w-meta-07` | Sorted alphabetically by worker name for deterministic stability |
| Child slice `k` worker `i` (`01..NN`) UUID | `w-s<k>-01` .. `w-s<k>-<NN>` | Sorted alphabetically by worker name within each slice |
| Host project UUID | `proj-agentos-spider-kb` | Static symbolic project identifier |
| Any unrecognized 36-char UUID (`xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`) | `anon-<sha256[:8]>` | Fail-safe deterministic fallback; never leaves a 36-char UUID intact |

## 3. Path, Account & Credential Scrubbing

Every exported string field (`title`, `sidebar_title`, `delivery_md_path`, `last_board_line`, `tags`, `timeline-milestones.jsonl` summaries) passes through the regex sanitizer in `sanitize_and_export.py`:

| Sensitive Pattern Class | Replacement Token |
| :--- | :--- |
| Campaign workspace root directory | `<CAMPAIGN_ROOT>` |
| External/mounted volume prefixes | `<VOLUME>` |
| Local OS user home directory prefixes | `<HOME>` |
| Email addresses | `<REDACTED_EMAIL>` |
| API keys, bearer strings, access tokens, and session headers | `<REDACTED_SECRET>` |
| Optional private account handles passed via `--redact-term` | `<ACCOUNT_1>`, `<ACCOUNT_2>`, ... |

## 4. Automated Self-Audit Receipt

Every run of `sanitize_and_export.py` executes `self_audit_files()` across all generated outputs and exits with status code `2` if any prohibited pattern remains.

Locked snapshot run summary (`--mode snapshot`):
- **Outputs checked:** `fleet-status-sanitized.json`, `collaboration-edges-sanitized.json`, `timeline-milestones.jsonl`
- **UUIDs deterministically mapped:** `74` worker UUIDs + `7` session UUIDs + `6` short `parent:` tag prefixes
- **Absolute paths scrubbed:** `4` board preview path fragments + all `delivery_md_path` entries normalized to `<CAMPAIGN_ROOT>/slices/...`
- **Post-export leak audit findings:** **`0` (`leaks: []`)**
- **Live refresh smoke test (`--mode live` in isolated scratch directory):** **`0` (`leaks: []`)**
