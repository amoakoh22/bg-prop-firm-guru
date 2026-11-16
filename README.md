# bg-prop-firm-guru

Planned private repo **Catalpa-Automations/bg-prop-firm-guru** (local only — not created on GitHub, not pushed).

Live algorithmic trader for Samuel Amoakoh's **Blue Guardian $5K 1 Step Nano** account (MT5 login 619761, BlueGuardian-Server), strategies `london_orb` (EURUSD, US30) and `nas_overnight` (NAS100), with hard Blue Guardian rule guards. Currently runs on a DigitalOcean droplet under Wine; migrating to Samuel's Windows PC under Google Antigravity.

| Folder | Contents |
|---|---|
| `src/bot/` | Bot source as deployed on the droplet `/opt/mt5/bot` (Nov 16, 2026), + 58 unit tests |
| `src/windows/` | Windows port: patched observer (env `BG_MT5_PATH`), read-only `bg_status.py`, Task Scheduler start script, pywinauto AutoTrading watchdog |
| `src/server/` | systemd units and Wine/Xvfb launch scripts (droplet) |
| `research/` | All strategy research reports (`bg-*.md`) and `bg2/` ORB/NAS research code (raw market data excluded) |
| `journal/` | Daily P&L, live trade history (`live-trades.csv`), lessons, log/state snapshots |
| `migration/` | Antigravity migration package (rules GEMINI.md/AGENTS.md, setup & test prompts, automation, cutover steps, same-PC/Exness research) |
| `docs/` | How it runs now, plans, roadmap |
| `issues/issues.json` | Open to-dos/ideas to create as GitHub issues later |

Rules for the project: `migration/AGENTS.md`. Secrets are never committed — env var names only (`NVIDIA_API_KEY`); the MT5 password is never stored anywhere in this repo.

Quick test: `python -m pytest -q src/bot/tests` (needs numpy).
