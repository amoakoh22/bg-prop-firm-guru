# Roadmap (Africa/Accra)

| When | Milestone | Status |
|---|---|---|
| Nov 16–17, 2026 | Migration package + repo staged; Grok Bot subscription ended Nov 17 | Done |
| Nov 16 – Dec 4 | Local Windows PC MT5 setup, security hardening (Bandit SAST, Gitleaks, SHA-pinned CI, pre-commit hook), live `bg-terminal` GitHub Pages dashboard | Done |
| Dec 5–7, 2026 | **100% Free Cloud Migration:** GitHub Actions `windows-latest` runner (`bg-windows-cloud-247.yml` + `bg_cloud_runner.py`), official `blueguardian5setup.exe` cache, `cloud_algo.ini` (`trade_allowed=True`), MT5 history `4 × 3s` retry + server-TZ buffer, `bg-terminal` cloud sync, and 4 `cron-job.org` `repository_dispatch` triggers (`scheduled-bg`) | **Done (Live)** |
| Dec 2026 | Edge review after ≥ 30 live trades; research round on Exness-Bot-derived original strategy (paper/shadow only, then live at the same risk) | Upcoming |
| Before Mar 7, 2027 | Rotate `cronjob-dispatch-trigger` fine-grained GitHub PAT (expires `2027-03-07`) and update `cron-job.org` headers | Upcoming |
| On \$5,500 + consistency met | Final review → funded; KYC before first payout; funded news rule (±5 min high-impact) must be implemented before trading funded | Upcoming |
