# Plans

1. **Migrate to Antigravity on Samuel's Windows PC** (migration/migration-steps.md): paper shadow on PC → weekend flat cutover → verify → keep droplet rollback ≥ 2 weeks → decide on dropping the droplet (it also hosts the Binance bot).
2. **Keep trading live at current risk** ($20 london_orb, ~$74 nas_overnight) — no resets, no risk increases until an edge is proven (≥ 30–50 live trades with positive expectancy and drawdown inside the trailing budget, or a pre-registered statistical test).
3. **Consistency:** the target only counts when the best Accra day < 50% of total profit. At $20 risk/2R, days are small relative to $500, so consistency should resolve itself as profit grows; never take a "catch-up" trade.
4. **Inactivity:** if no live trade by Dec 4, 2026, flag (deadline ~Dec 8 conservative). Never force a trade.
5. **Original strategy research** building on the Exness Bot (Fx TRADER) strategy and its self-learning journal loop — not textbook strategies. Candidates: journal-weighted playbook ranking on BG symbols, session-regime filters learned from live fills, cross-checking against Exness positions to avoid cross-account hedging.
6. **Fix monitoring bugs in the bot** (server-time day buckets) in a reviewed release; deploy only while flat.
7. **Same-PC safety:** add a read-only Exness-position check that blocks BG entries opposite to open Exness positions on related instruments.
