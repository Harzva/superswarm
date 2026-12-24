# SuperSwarm

**Unleash `+ / ++ / +++` Berserk Mode on Google Antigravity Native Swarm.**

Don't reinvent the runtime — max out **all 12 native Antigravity Swarm capabilities**. Ships with **`plus (+)` / `pro (++)` / `ultra (+++)` / `uncapped (<N>)`** concurrency tiers, a zero-dependency CLI (`superswarm.py`), a **crisp native HTML/CSS/SVG interactive workbench** (4-state cockpit simulator, 12-capability matrix, clickable 33m swimlane, board replay), and **5 sanitized real evidence screenshots**.

[![License: MIT](https://img.shields.io/badge/License-MIT-191c1d.svg)](LICENSE)
[![Python 3.9+ Zero Deps](https://img.shields.io/badge/Python-3.9%2B%20Zero%20Deps-2563eb.svg)](superswarm.py)
[![Live Workbench](https://img.shields.io/badge/Interactive-Workbench-2563eb.svg)](https://harzva.github.io/superswarm/)

**[Open Interactive Workbench](https://harzva.github.io/superswarm/)** · **[Deep Internals](docs/internals.md)** · **[中文主文档](README.md)**

![SuperSwarm Native 12-Capability Matrix & Concurrency Tiers](docs/screens/workbench-overview.png)

---

## 4-Tier Concurrency (No Hardcoded Horizontal Cap)

Antigravity imposes **no hardcoded limit on horizontal swarm workers** (only nesting depth `<= 10`). Our anonymized local benchmark across 32 real swarms reached **`99` cumulative members** in a single session (and `73` members / `641` posts in another).

| Tier / Symbol | Active Workers | Best For | Auto-Enabled Native Features |
| :--- | :---: | :--- | :--- |
| **`/superswarm +`** (`plus`) | **6–8** | Daily features, single-repo + QA | `plan.json` + single-owner + verifier + `monitor` |
| **`/superswarm ++`** (`pro` / `turbo`) | **8–16** | Full-stack & cross-platform sprints | + `#channel` routing + `workspace:"share"` + `Screenshot:` reel |
| **`/superswarm +++`** (`ultra`) | **16–32** (wave **50–100+**) | Large migrations, deep research, batch sweeps | + `tasks`/`n` sharding + sub-coordinators (≤10) + `fork` + `-j2` + hot-swap |
| **`/superswarm <N>`** (`uncapped`) | **No hard cap** | 30–50+ read-only audits / lit reviews | Warns above `32`; wave-pool coupled writers `<= 24` |

Backward-compatible with `/swarmpro` and `swarmpower.py`.

---

## All 12 Native Capabilities Maxed Out

The right-panel Swarm UI (`Overview / Board / Members / Graph`, `GOAL`, `Running`, `Threads`, `Waiting`, `Stuck`, `Zzz`) is **100% native Google Antigravity**. SuperSwarm unlocks every one of its 12 native capabilities:

1. `swarm{action:"title"}` · 2. Live `plan.json` (`swarm_pane`) · 3. `Screenshot:` visual timeline · 4. `swarm_wait` 0-token parking (`Zzz`) · 5. `#seq` citation ledger (`57.4%` observed) · 6. Doorbell `@mention` (`0.5%` `@all`) · 7. `#channel` partitioning · 8. `workspace:"share"` / `"branch"` isolation · 9. `tasks` / `n` batch sharding · 10. Warm `fork:"<member>"` · 11. In-place `swarm{action:"model"}` hot-swap · 12. `monitor` (`*/3 * * * *`) + `Stuck`/`Waiting` recovery + stackable `/goal`.

## 30-Second Quickstart (Pure Native Default)

Default install adds only the lightweight `SKILL.md` and keeps **100% native Antigravity Swarm UI** — no extra plugin and no in-chat status cards:

```bash
git clone https://github.com/Harzva/superswarm
cd superswarm
python3 superswarm.py install --target both
python3 superswarm.py doctor
python3 superswarm.py compose --mode +++ --workers 24 --stack-goal
```

## Optional / Experimental: MCP App Plugin & Inline Card (Default OFF)

The `plugin/` folder includes an experimental **MCP App plugin** (`superswarm_live_card` inline chat card + `open_superswarm_observatory` side-pane/global observatory). It is **not installed or enabled by default** while still being polished. Only pass `--with-mcp-app` if you explicitly want to opt in.

MIT Licensed · 100% offline, zero telemetry. Star it if SuperSwarm unlocks your Swarms!
