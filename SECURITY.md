# Security Policy

## Scope & Architecture

BG Prop Firm Guru is a quantitative trading automation system and KPI dashboard for a Blue Guardian MetaTrader 5 account.

Key security boundaries:
- **Account identity lock**: `observer.py` enforces strict account login, broker server, and currency validation (`<BG_MT5_LOGIN>@BlueGuardian-Server`, `USD`) and wraps MT5 calls through `mt5_readonly.ReadOnly` except for explicitly gated live execution.
- **Local credential storage**: MT5 credentials are stored locally on Windows in a user-scoped DPAPI-encrypted XML vault (`%USERPROFILE%\.agents-secrets\bg_vault.clixml`), loaded only into process-level environment variables via `src/windows/vault_load.ps1` and never written to git or echoed to logs.
- **Public dashboard isolation**: `src/windows/dashboard_build.py` publishes only aggregated KPIs and trade metrics to `amoakoh22/bg-terminal`; credentials, account logins, server names, and local file paths are excluded.
- **Automated CI security checks**: Every push and pull request runs Gitleaks secret scanning, Bandit Python SAST, and unit tests.

## Reporting a Vulnerability

If you discover a security vulnerability, exposed secret, or unsafe behavior in this repository or its published dashboard:

1. **Do not** open a public GitHub issue containing exploit details or sensitive data.
2. Report it privately using GitHub Security Advisories (**Security -> Advisories -> Report a vulnerability**) on `amoakoh22/bg-prop-firm-guru`, or contact the repository owner directly.
3. Include a clear description of the issue, affected file(s), and reproduction steps.

## Secret Hygiene Rules for Contributors

- Never commit passwords, API keys, SSH private keys, `.env` files, `.clixml` vaults, or MT5 `accounts.dat` / `common.ini` credential files.
- Never print or log `BG_MT5_PASSWORD` or other secret environment variables.
- Any temporary MT5 startup `.ini` files containing credentials must be securely deleted immediately after login.
