# bg-prop-firm-guru

Automated **LLM 360° Institutional Trade Desk** (Zero-MT5, $0/month) for Samuel Amoakoh's **Blue Guardian $5K 1-Step Nano** evaluation account (`#…9761`, `BlueGuardian-Server`).

**Production runtime (Dec 14, 2026+):** 100% free **GitHub Actions `ubuntu-latest` LLM 360° Desk** (`.github/workflows/bg-360-ai-desk.yml` + `src/bot/bg_360_desk.py` + `src/bot/bg_360_scan.py`), powered by `gemini-3.8-flash` (with `gemini-3.5-flash-lite` fallback) and deterministic Python prop-firm risk guardrails. Triggered Mon–Fri at **`08:25 UTC`** (London) and **`14:15 UTC`** (NY) via `cron-job.org` (`repository_dispatch: scheduled-bg`), pushing actionable `BG 360 ENTER` / `BG 360 LIMIT` tickets to Samuel's phone via `ntfy.sh` for manual execution on **MT5 Mobile (Ghana IP)**.

> **Important:** Direct cloud MT5 logins from GitHub-hosted `windows-latest` runners (Azure US IPs) are **permanently disabled** because Blue Guardian locks `#…9761` to Read-only (`retcode=10017`) on any US IP. See **[`HANDOVER.md`](HANDOVER.md)** for full details, edge audit, and operational rules.

- **Live KPI Terminal:** https://amoakoh22.github.io/bg-terminal/ (`amoakoh22/bg-terminal`)
- **Complete Handover & Edge Audit:** [`HANDOVER.md`](HANDOVER.md) | [`docs/PROFIT_FIRST_AUDIT.md`](docs/PROFIT_FIRST_AUDIT.md) | [`docs/how-it-runs.md`](docs/how-it-runs.md)

| Folder / File | Contents |
|---|---|
| `HANDOVER.md` | Complete operational handover (current live system, what failed/is banned, honest edge status, `cron-job.org` schedule, secrets, and next-agent protocol) |
| `.github/workflows/bg-360-ai-desk.yml` | **ACTIVE** $0/month `ubuntu-latest` LLM 360° Trade Desk (`gemini-3.8-flash` → `ntfy.sh`) |
| `.github/workflows/bg-ntfy-relay.yml` | **ACTIVE** on-demand `workflow_dispatch` relay for pushing agent briefings to `ntfy.sh` |
| `.github/workflows/bg-signal-alerts.yml` | *Disabled* — retired mechanical `EURUSD` London ORB alerter |
| `.github/workflows/bg-windows-cloud-247.yml` | *Disabled (DO NOT ENABLE)* — legacy Windows MT5 runner (blocked by Blue Guardian US-IP policy) |
| `src/bot/bg_360_desk.py` & `bg_360_scan.py` | Live 1D/1H/15M market scanner, Forex Factory calendar + RSS ingestion, Gemini LLM synthesis, deterministic lot/risk/news guardrails, and `ntfy` push |
| `src/bot/` | Legacy MT5 engine (`observer.py`, `london_orb.py`, `core.py`, `bg_cloud_runner.py`, `bg_signal_alerter.py`) + **70 unit tests** (`src/bot/tests/`) |
| `journal/` | Authoritative manual execution log (`manual_trades.jsonl`, `journal.md`) + historical `live-trades.csv` |
| `docs/` | `PROFIT_FIRST_AUDIT.md`, `how-it-runs.md`, `roadmap.md`, `plans.md`, `SECURITY_AUDIT.md`, `MT5_AUTONOMOUS_LOGIN.md` |
| `migration/` | Project rules (`AGENTS.md`, `GEMINI.md`) including the permanent Profit-First Operating Mandate |
| `src/windows/`, `src/server/`, `src/android/` | Legacy PC, droplet, and abandoned Termux SOCKS5 gateway scripts (archived for reference) |

Rules for the project: `migration/AGENTS.md`. Secrets are never committed — GitHub Secret names only (`GEMINI_API_KEY`, `NTFY_TOPIC`; optional fallbacks `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY`).

Quick checks:
- Tests: `python3 -m pytest -q src/bot/tests` (**70 unit tests**)
- Security SAST: `bandit -r src/bot src/windows src/android research/btc_nn -x "*/tests/*" -ll -ii`

## Large research archive

Raw market data and the large research folders are kept out of git and stored in Samuel's Google Drive (restricted to his account — not public):
**Drive folder:** https://drive.google.com/drive/folders/1r2ZQ6qyRmt0zq3HOItyhdNntzVCzgI_Q (`Antigravity-Migration/bg-prop-firm-guru`)

| File | Size |
|---|---|
| `bg-prop-firm-guru-research-archive-2026-11-16.zip.part000` | 99,614,720 B (95 MiB) |
| `bg-prop-firm-guru-research-archive-2026-11-16.zip.part001` | 99,614,720 B (95 MiB) |
| `bg-prop-firm-guru-research-archive-2026-11-16.zip.part002` | 14,509,245 B (13.8 MiB) |
| `MANIFEST-research-archive-2026-11-16.md` | contents, checksums, rejoin steps |
