# BG Prop Firm Guru — Security Audit & Hardening Report

**Date:** 2026-12-04  
**Scope:**
1. Public GitHub repositories: `amoakoh22/bg-prop-firm-guru` and `amoakoh22/bg-terminal` (GitHub Actions CI, repository security settings, tracked files, and public dashboard `data.json`/`data.js`).
2. Static application security & web dashboard: `src/bot/*.py`, `src/windows/*.py`, `src/windows/*.ps1`, `src/windows/dashboard/app.js`, `C:\BG\bot\dashboard\app.js`, `research/btc_nn/*.py`, and `research/bg2/*.py`.
3. Windows local secret storage (read-only on live bot processes): NTFS ACLs on `C:\Users\KOJO\.agents-secrets\bg_vault.clixml` and `C:\MT5\BlueGuardian\config\accounts.dat`, plus plaintext secret checks across `C:\BG\bot\`, `C:\MT5\BlueGuardian\config\common.ini`, and `%TEMP%\bg_*.ini`.

---

## Executive Summary

- **Critical Findings:** 0
- **High Findings:** 0
- **Medium Findings:** 4 (2 fixed in this pass, 2 require owner decision)
- **Low Findings:** 4 (2 fixed in this pass, 2 require owner decision)

### Verified Passing Controls
- **No leaked credentials, private keys, or API tokens** were found in tracked files across `amoakoh22/bg-prop-firm-guru` or `amoakoh22/bg-terminal`.
- **Gitleaks full-history secret scan** (`fetch-depth: 0`) passed on GitHub Actions CI (run `47439669055`).
- **GitHub Secret Scanning, Push Protection, Dependabot Security Updates, and Vulnerability Alerts** are all enabled on both public repositories.
- **Public dashboard PII hygiene**: `data/data.json` and `data/data.js` in `amoakoh22/bg-terminal` contain only aggregated KPIs and trade metrics — no MT5 login, server name, passwords, IPs, or local file paths.
- **Windows local plaintext checks**:
  - `C:\MT5\BlueGuardian\config\common.ini` contains only `Login` and `Server` — no `Password` or proxy credential entries.
  - `%TEMP%\bg_*.ini` contains zero leftover temporary login files.
  - `C:\BG\bot\` contains no plaintext passwords or tokens; `vault_load.ps1` uses Windows user-scoped DPAPI (`Import-Clixml`) and zeroes BSTR memory in a `finally` block.
- **Account identity & execution guards**: `src/bot/observer.py` and `src/windows/observer.py` strictly enforce `619761@BlueGuardian-Server` + `USD` currency + `mt5_readonly.ReadOnly` allowlist wrapper before any live cycle.

---

## Severity-Ranked Findings

### Medium

| ID | Finding | Location | Status |
|---|---|---|---|
| **M-1** | **DOM XSS via unescaped `innerHTML` interpolation.** `app.js` interpolated `d.orb_error`, `r.day`, `r.symbol`, `r.reasons`, and `t.*` trade fields directly into `innerHTML`. If an error string or external JSON payload contained HTML/JS, it would execute in the dashboard origin. | `src/windows/dashboard/app.js`, `C:\BG\bot\dashboard\app.js` | **Fixed** — refactored both copies to use `document.createElement`, `document.createElementNS`, `textContent`, and `replaceChildren`; zero `innerHTML` remains. |
| **M-2** | **Overly broad NTFS ACL on MT5 credential cache (`accounts.dat`).** `C:\MT5\BlueGuardian\config\accounts.dat` inherits `BUILTIN\Users:(I)(RX)` and `NT AUTHORITY\Authenticated Users:(I)(M)` from `C:\MT5`, allowing any local Windows user to read or modify the file. | `C:\MT5\BlueGuardian\config\accounts.dat` | **Owner Decision** — left untouched during live trading session; see remediation command below. |
| **M-3** | **Unverified executable download run as Administrator.** `harden_pc_admin.ps1` downloaded `https://live.sysinternals.com/Autologon64.exe` into `%TEMP%` and executed it without Authenticode signature verification. | `src/windows/harden_pc_admin.ps1` | **Fixed** — added `Get-AuthenticodeSignature` check requiring `Valid` status signed by `CN=Microsoft Corporation` before execution. |
| **M-4** | **No branch protection on `main` (both public repos).** `gh api repos/amoakoh22/{repo}/branches/main/protection` returned `404 Branch not protected` for both `bg-prop-firm-guru` and `bg-terminal`. | `amoakoh22/bg-prop-firm-guru`, `amoakoh22/bg-terminal` | **Owner Decision** — enable branch protection on `bg-prop-firm-guru` `main` (requiring `secret-scan`, `bandit`, and `test` checks). Note: `dashboard_publish.ps1` currently force-pushes to `bg-terminal` `main`; switch it to normal push (or `gh-pages`) before protecting `bg-terminal`. |

### Low

| ID | Finding | Location | Status |
|---|---|---|---|
| **L-1** | **Missing explicit least-privilege `permissions` block & SAST in CI.** `.github/workflows/ci.yml` lacked a top-level `permissions: contents: read` block and had no Python SAST scanner or Dependabot/SECURITY policy. | `.github/workflows/ci.yml`, `.github/dependabot.yml`, `SECURITY.md` | **Fixed** — added top-level `permissions: contents: read`, Bandit SAST job (`-ll -ii`), `.github/dependabot.yml` (`pip` + `github-actions`), and `SECURITY.md`. |
| **L-2** | **Broadened explicit ACEs on DPAPI vault file.** `C:\Users\KOJO\.agents-secrets\bg_vault.clixml` had explicit `NT AUTHORITY\SYSTEM:(F)` and `BUILTIN\Administrators:(F)` ACEs alongside `SAMUEL-AMOAKOH\KOJO:(F)`. While DPAPI user-scope encryption prevents decryption by other accounts, tightening the ACL provides defense-in-depth against deletion or tampering. | `C:\Users\KOJO\.agents-secrets\bg_vault.clixml` | **Fixed** — restricted ACL strictly to `SAMUEL-AMOAKOH\KOJO:(F)`. |
| **L-3** | **Public infrastructure & account metadata in docs/code.** DigitalOcean droplet IP (`207.154.249.136`), SSH root command/key path (`/home/box/.ssh/binance_droplet`), and MT5 login (`619761`) appear in tracked docs and scripts (`docs/how-it-runs.md`, `migration/*.md`, `research/bg-port-plan.md`). | Multiple docs/scripts in `amoakoh22/bg-prop-firm-guru` | **Owner Decision** — decide whether to scrub droplet IP/login metadata or make `bg-prop-firm-guru` private. |
| **L-4** | **Legacy `pickle` deserialization in offline research & fallback MT5 path in `bg_status.py`.** `research/bg2/*.py` loads local `.pkl` artifacts via `pickle.load`/`pd.read_pickle` (research-only, never used by the live bot). Separately, `src/windows/bg_status.py` defaults `--mt5-path` to `C:\Program Files\MetaTrader 5\terminal64.exe` if `BG_MT5_PATH` is unset and continues reading after flagging `IDENTITY_MISMATCH` (read-only). | `research/bg2/*.py`, `src/windows/bg_status.py` | **Owner Decision / Documented** — avoid loading untrusted `.pkl` files in `research/bg2`; consider failing closed on `IDENTITY_MISMATCH` in `bg_status.py`. |

---

## Fixes Applied in This Pass

1. **Eliminated DOM XSS** in `src/windows/dashboard/app.js` and live `C:\BG\bot\dashboard\app.js` by replacing all `innerHTML` assignments with safe DOM creation (`document.createElement`, `document.createElementNS`, `textContent`, `replaceChildren`). The next scheduled `dashboard_publish.ps1` run will automatically sync the hardened `app.js` to `amoakoh22/bg-terminal`.
2. **Tightened Windows NTFS ACL** on `C:\Users\KOJO\.agents-secrets\bg_vault.clixml` to `SAMUEL-AMOAKOH\KOJO:(F)` only.
3. **Hardened CI/CD & repo posture** in `amoakoh22/bg-prop-firm-guru`:
   - Added explicit minimal top-level `permissions: { contents: read }` to `.github/workflows/ci.yml`.
   - Added a `bandit` Python SAST job scanning `src/bot`, `src/windows`, and `research/btc_nn` (`-x "*/tests/*" -ll -ii`).
   - Added explicit HTTPS scheme enforcement to `research/btc_nn/fetch_binance_and_audit.py` before `urlopen`.
   - Added `SECURITY.md` and `.github/dependabot.yml` (`github-actions` and `pip`).
4. **Hardened `src/windows/harden_pc_admin.ps1`** to verify the Microsoft Authenticode signature of `Autologon64.exe` before execution.

---

## Remaining Owner Decisions

1. **Public repo visibility / droplet IP scrubbing (`L-3`)**:
   - If the DigitalOcean droplet (`207.154.249.136`) is still active, consider either making `amoakoh22/bg-prop-firm-guru` private or replacing the IP and SSH key paths with placeholders (e.g., `<DROPLET_IP>`, `<SSH_KEY_PATH>`) and rewriting/squashing git history if desired.
   - Note that `amoakoh22/bg-terminal` can remain public independently for GitHub Pages.
2. **Branch protection & GitHub Advanced Security toggles (`M-4`)**:
   - Enable branch protection on `amoakoh22/bg-prop-firm-guru` `main` requiring status checks `secret-scan`, `bandit`, and `test`, and disallowing force pushes.
   - Optionally enable `secret_scanning_non_provider_patterns` and `secret_scanning_validity_checks` in GitHub Repository Settings -> Code security.
3. **Tighten `accounts.dat` NTFS ACL (`M-2`)**:
   - During a maintenance window, restrict `C:\MT5\BlueGuardian\config\accounts.dat` to `SAMUEL-AMOAKOH\KOJO` and `SYSTEM`:
     ```powershell
     icacls "C:\MT5\BlueGuardian\config\accounts.dat" /inheritance:r /grant:r "SAMUEL-AMOAKOH\KOJO:(F)" "NT AUTHORITY\SYSTEM:(F)"
     ```
4. **Sanitize `orb_error` in `dashboard_build.py` (optional defense-in-depth)**:
   - Consider stripping Windows paths or truncating `orb_error` to error type only before writing `data.json` so internal host paths are never published to `amoakoh22/bg-terminal`.
