# Dimension 4: Real Production Corpus Goodput & Orchestration Overhead

- **Schema:** `superswarm.bench.dim4_goodput.v1`
- **Source Mode:** `local_production_corpus_scan`
- **Privacy:** 100% sanitized (0 raw UUIDs, 0 local paths, 0 private project names)

## Cross-Cohort Summary (Real Completed Antigravity Sessions & Fleets)

| Cohort | Sample (`n`) | Total Workers (+Meta) | Median Goodput (%) | Median Prod Tool Share (%) | Board Chatter (%) | Zero-Token Sleep Cov. (%) | `#seq` Cite (Normal) | `@all` Spam (%) | Pooled Cache Hit (%) | Per-Coord Cache Hit (%) | Burst Eff. Output (`tok/min`) | Burst Prod. Calls (`calls/min`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Solo Single-Agent Coding** | `46` | `46` | `93.53%` | `77.03%` | `0.00%` | `75.6%` | `N/A` | `N/A` | `92.28%` | `N/A` | `2,997.4` | `3.48` |
| **Native Single-Session Swarm** | `51` | `875` | `83.99%` | `55.59%` | `13.86%` | `78.4%` | `48.5%` | `0.34%` | `93.15%` | `90.0%` | `8,128.0` | `9.20` |
| **SuperSwarm Multi-Session Fleet** | `11` | `373 (+54)` | `84.33%` | `59.22%` | `14.89%` | `84.5%` | `50.9%` | `0.10%` | `93.81%` | `88.6%` | `27,185.6` | `21.96` |

## Honest Empirical Takeaways

- Single-agent solo coding achieves the highest raw per-token efficiency (93.5% median Goodput, 0.0% coordination chatter) because it pays zero orchestration overhead.
- SuperSwarm multi-session fleets hold 84.3% median output Goodput (on par with Native Single-Session Swarms at 84.0%, and +3.6 pp higher productive tool-call share) while multiplying median effective burst output to 9.07x Solo (3.34x Native Swarm).
- Honest cold-start cache tax: fresh multi-session slice coordinators average 88.6% median prompt cache hit (-4.1 pp vs Solo's 92.7%), even though long-lived workers pull fleet-pooled cache hit back up to 93.8%.
- Zero-token sleep coverage rises from 78.4% in Native Swarms to 84.5% in SuperSwarm Fleets (shell sleep loops dropped from 144 to 2), with @all broadcast spam at 0.10% and #seq citation rate at 50.9%.
- **Burst Throughput Multipliers (Median):** SuperSwarm Fleets deliver `9.07x` Solo (`3.34x` Native Swarm) effective output tokens/min and `6.31x` Solo (`2.39x` Native Swarm) productive tool calls/min.

## Controlled A/B Quota-to-Deliverable Goodput (`S-2` / `M-6` / `L-12`, Pinned `gemini-4-neon-xhigh`)

| Scale | Arm | Workers | Wall Clock (s) | Speedup | Resolved | Mods/min | Mods/15m Sprint | Prod Tools (%) | Coord Tools (%) | Output Goodput (%) | Cache Hit (%) | Out Tok / Mod |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `S-2` | `arm_a_single` | `1` | `107.63s` | `1.00x` | `2/2` | `1.115` | `16.7` | `85.7%` | `14.3%` | `93.7%` | `75.0%` | `5,158` |
| `S-2` | `arm_b_native_swarm` | `2` | `129.11s` | `0.83x` | `2/2` | `0.929` | `13.9` | `58.6%` | `41.4%` | `73.5%` | `79.8%` | `9,360` |
| `S-2` | `arm_c_superswarm` | `3` | `178.07s` | `0.60x` | `2/2` | `0.674` | `10.1` | `87.2%` | `12.8%` | `89.2%` | `82.4%` | `16,788` |
| `M-6` | `arm_a_single` | `1` | `267.81s` | `1.00x` | `6/6` | `1.344` | `20.2` | `92.0%` | `8.0%` | `93.0%` | `71.8%` | `6,307` |
| `M-6` | `arm_b_native_swarm` | `3` | `261.03s` | `1.03x` | `6/6` | `1.379` | `20.7` | `58.9%` | `41.1%` | `84.5%` | `82.6%` | `12,145` |
| `M-6` | `arm_c_superswarm` | `4` | `290.67s` | `0.92x` | `6/6` | `1.239` | `18.6` | `88.0%` | `12.1%` | `93.5%` | `80.5%` | `15,428` |
| `L-12` | `arm_a_single` | `1` | `393.83s` | `1.00x` | `12/12` | `1.828` | `27.4` | `93.5%` | `6.5%` | `96.1%` | `69.0%` | `5,331` |
| `L-12` | `arm_b_native_swarm` | `6` | `280.99s` | `1.40x` | `12/12` | `2.562` | `38.4` | `51.6%` | `48.4%` | `89.1%` | `86.4%` | `11,860` |
| `L-12` | `arm_c_superswarm` | `7` | `364.18s` | `1.08x` | `12/12` | `1.977` | `29.7` | `89.9%` | `10.1%` | `96.5%` | `81.7%` | `17,546` |
| `L-12` | `arm_c_superswarm_berserk_12w` | `14` | `291.57s` | `1.35x` | `12/12` | `2.469` | `37.0` | `57.5%` | `42.5%` | `93.8%` | `75.5%` | `18,056` |

- Small-scale crossover honesty (S-2): Arm A Single Agent wins both wall-clock (107.63s vs 178.07s) and token cost (5158 vs 16788 out_tok/module); worktree + cold-verifier setup hurts on 2-module tasks.
- Large-scale orchestration contrast (L-12): Arm C SuperSwarm beats Single Agent (364.18s vs 393.83s, 29.7 vs 27.4 mods/15-min sprint) even with 6 isolated worktrees + SHA-256 gate + cold verifier, and cuts coordination tool-call tax by 38.2 pp vs Arm B Native Swarm (10.1% vs 48.4%).
- L-12 output Goodput & quota cost: Arm C holds 96.5% effective output Goodput (vs 89.1% Native Swarm and 96.1% Single), while honestly spending 17546 out_tok/mod (vs 11860 Native and 5331 Single) due to independent cold-start verification + worktree isolation.
- L-12 Full-Firepower Berserk 12w bonus trial (12 pre-built worktrees + 12 parallel coders + 2 pipelined cold verifiers): cuts SuperSwarm wall-clock from 364.18s to 291.57s (1.35x Single, -72.61s / -19.9% vs 6w parity, within +10.58s of unguarded Native Swarm 280.99s while keeping 12 worktrees + 4/4 SHA-256 gate + 2 independent cold verifiers; all 12 coders finished at 237.16s and both pipelined verifiers finished at 266.16s). Delivers 37.0 mods/15-min sprint and 41,828.2 eff tok/min (4.46x Single) with 93.81% output Goodput and 100.0% zero-token sleep coverage (22 parks, 0 polls), while honestly paying a 75.5% cold-start cache hit rate and 42.5% coordination tool-call share (driven by 2 streaming verifiers waking 5x each) at 18056 out_tok/mod (+2.9% vs 6w).

## Completed SuperSwarm Multi-Session Fleet Records (Anonymized)

| ID | Slices | Workers (+Meta) | Wall Clock (m) | Goodput (%) | Prod Tools (%) | Sleep Cov. (%) | Pooled Cache (%) | Slice-Coord Cache (%) | Eff. Output (`tok/min`) | Board Msgs |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `corp-fleet-01` | `4` | `18 (+8)` | `105.82` | `84.80%` | `55.50%` | `89.19%` | `94.67%` | `86.19%` | `11,402.1` | `52` |
| `corp-fleet-02` | `6` | `27 (+1)` | `43.58` | `86.24%` | `60.65%` | `87.57%` | `93.19%` | `88.10%` | `27,185.6` | `81` |
| `corp-fleet-03` | `5` | `19 (+1)` | `33.61` | `83.45%` | `63.08%` | `90.91%` | `93.46%` | `87.35%` | `23,075.5` | `56` |
| `corp-fleet-04` | `6` | `43 (+6)` | `102.79` | `86.81%` | `59.22%` | `84.86%` | `95.09%` | `90.59%` | `23,620.6` | `140` |
| `corp-fleet-05` | `6` | `35 (+9)` | `9.70` | `74.17%` | `76.77%` | `73.06%` | `91.03%` | `91.41%` | `97,892.1` | `80` |
| `corp-fleet-06` | `6` | `32` | `64.11` | `87.45%` | `66.91%` | `92.17%` | `91.50%` | `84.01%` | `12,258.9` | `65` |
| `corp-fleet-07` | `6` | `37 (+3)` | `55.03` | `81.83%` | `51.88%` | `87.45%` | `93.36%` | `85.27%` | `19,268.0` | `89` |
| `corp-fleet-08` | `6` | `31` | `56.50` | `95.05%` | `70.98%` | `87.17%` | `96.11%` | `90.34%` | `67,035.4` | `94` |
| `corp-fleet-09` | `5` | `27 (+17)` | `22.89` | `84.33%` | `54.37%` | `86.74%` | `91.78%` | `91.55%` | `38,509.3` | `69` |
| `corp-fleet-10` | `6` | `79 (+7)` | `44.42` | `80.85%` | `51.19%` | `78.50%` | `92.97%` | `91.73%` | `46,278.1` | `169` |
| `corp-fleet-11` | `5` | `25 (+2)` | `24.66` | `82.31%` | `53.02%` | `88.37%` | `90.70%` | `88.58%` | `28,648.5` | `58` |
