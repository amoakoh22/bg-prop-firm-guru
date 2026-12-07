# bg-prop-firm-guru

Live autonomous algorithmic trader for Samuel Amoakoh's **Blue Guardian \$5K 1-Step Nano** account (MT5 login `<BG_MT5_LOGIN>`, `BlueGuardian-Server`), running strategies `london_orb` (`EURUSD`, `US30`) and `nas_overnight` (`NAS100`) with hard Blue Guardian prop-firm risk guards.

**Production runtime (Dec 2026+):** 100% free **GitHub Actions `windows-latest` cloud runner** (`.github/workflows/bg-windows-cloud-247.yml` + `src/bot/bg_cloud_runner.py`), triggered on exact session times via `cron-job.org` (`repository_dispatch: scheduled-bg`) with live dashboard sync to [`amoakoh22/bg-terminal`](https://amoakoh22.github.io/bg-terminal/). See **[`HANDOVER.md`](HANDOVER.md)** and **[`docs/how-it-runs.md`](docs/how-it-runs.md)** for full operational details.

| Folder / File | Contents |
|---|---|
| `HANDOVER.md` | Complete operational handover for the 24/7 free cloud MT5 architecture, `cron-job.org` schedule, and secrets |
| `.github/workflows/bg-windows-cloud-247.yml` | 100% free GitHub Actions `windows-latest` cloud runner (official `blueguardian5setup.exe`, `cloud_algo.ini`, private state cache, `bg-terminal` publish) |
| `.agents/environment.json` | Cloud Linux devbox setup (`numpy`, `pytest`, `bandit`) |
| `src/bot/` | Core trading engine (`observer.py`, `london_orb.py`, `core.py`, `state.py`, `mt5_readonly.py`), cloud entrypoint (`bg_cloud_runner.py`), + 63 unit tests |
| `src/windows/` | Dashboard builder (`dashboard_build.py` + `dashboard/`), plus legacy Windows PC scripts (`observer.py`, `bg_status.py`, `autotrade_watchdog_win.py`) |
| `src/server/` | Legacy DigitalOcean droplet systemd units & Wine/Xvfb launch scripts (archived for reference) |
| `research/` | Strategy research reports (`bg-*.md`), `bg2/` ORB/NAS research code, and `btc_nn/` |
| `journal/` | Historical daily P&L, `live-trades.csv`, lessons, and log/state snapshots |
| `migration/` | Project rules (`AGENTS.md`, `GEMINI.md`) and historical PC migration package |
| `docs/` | `how-it-runs.md`, `MT5_AUTONOMOUS_LOGIN.md`, `plans.md`, `roadmap.md`, `SECURITY_AUDIT.md` |
| `issues/issues.json` | Open to-dos and roadmap ideas |

Rules for the project: `migration/AGENTS.md`. Secrets are never committed — env var / GitHub Secret names only (`BG_MT5_LOGIN`, `BG_MT5_PASSWORD`, `BG_TERMINAL_TOKEN`, `NTFY_TOPIC`, `HC_PING_URL`).

Quick test: `python -m pytest -q src/bot/tests` (63 unit tests) and `bandit -r src/bot src/windows research/btc_nn -x "*/tests/*" -ll -ii`.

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
