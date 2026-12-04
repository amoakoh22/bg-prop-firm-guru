# bg-prop-firm-guru

Planned private repo **Catalpa-Automations/bg-prop-firm-guru** (local only — not created on GitHub, not pushed).

Live algorithmic trader for Samuel Amoakoh's **Blue Guardian $5K 1 Step Nano** account (MT5 login <BG_MT5_LOGIN>, BlueGuardian-Server), strategies `london_orb` (EURUSD, US30) and `nas_overnight` (NAS100), with hard Blue Guardian rule guards. Currently runs on a DigitalOcean droplet under Wine; migrating to Samuel's Windows PC under Google Antigravity.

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

## Large research archive

Raw market data and the large research folders are kept out of git and stored in Samuel's Google Drive (restricted to his account — not public):
**Drive folder:** https://drive.google.com/drive/folders/1r2ZQ6qyRmt0zq3HOItyhdNntzVCzgI_Q (`Antigravity-Migration/bg-prop-firm-guru`)

| File | Size |
|---|---|
| `bg-prop-firm-guru-research-archive-2026-11-16.zip.part000` | 99,614,720 B (95 MiB) |
| `bg-prop-firm-guru-research-archive-2026-11-16.zip.part001` | 99,614,720 B (95 MiB) |
| `bg-prop-firm-guru-research-archive-2026-11-16.zip.part002` | 14,509,245 B (13.8 MiB) |
| `MANIFEST-research-archive-2026-11-16.md` | contents, checksums, rejoin steps |

Full zip: 213,738,685 B (~204 MiB, 1,118 files, ~636 MB unzipped), SHA-256 `0e091d214cdcc743ff7ce64f336bdc36988906eaf9f3f843a20bf16ed72c6c5f`. Rejoin on Windows with `copy /b part000+part001+part002 archive.zip` (full names in the manifest).
Contents: `bg2/data` (M15 bid data 2018→2026-11-07, 10 instruments), `bg-backtest`, `bg-strategy-search`, `bg-llm`, `bg-gbm`, `bg-round4`, `bg-llm-nvidia`, `bg-observer-build`.
Excluded as re-downloadable: `bg-llm/venv` (647 MB), `bg-llm/model.gguf` (369 MB LLM weights), `bg-strategy-search/vendor` (264 MB pip packages), `__pycache__`. No secrets included (gitleaks clean).
