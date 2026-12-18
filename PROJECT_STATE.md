# Project State — MEVERD Binance Spot Scanner

Last updated: 2026-12-18

## Current status

The repository is initialized. The first documentation commit has been created and verified.

| Area | Status | Notes |
|---|---|---|
| Repository access | Complete | Public repository; read and write verified by creating and reading README.md |
| Project overview | Complete | README.md |
| Approved scanner configuration | In progress | Configuration file is being added |
| 607-symbol source list | Pending | Must be recovered from the user's previously supplied list; do not recreate or guess symbols |
| MT5 reference algorithm audit | Pending | Inspect the supplied reference source before implementing calculations |
| Binance symbol mapping | Pending | Must validate status, Spot eligibility, and quoteAsset=USDT |
| Historical candle retrieval | Not started | Public market-data endpoints only; no live probe without separate approval |
| Indicator and signal engine | Not started | Must match the audited MT5 calculation rules |
| Historical outcome/statistics engine | Not started | Includes one-trade-at-a-time behavior and SL-first tie handling |
| Excel report | Not started | Must include actual valid-candle count per symbol |
| Manual workflow | Not started | Requires separate explicit approval |
| End-to-end test | Not started | Requires separate explicit approval |

## Approved operating constraints

- Binance Spot only; USDT quote asset.
- Daily candles, maximum 1,000 candles per requested symbol.
- SuperTrend: ATR 10, multiplier 3.
- EMA 20 and EMA 50.
- Buy: bullish SuperTrend flip and EMA20 > EMA50.
- Sell: bearish SuperTrend flip and EMA20 < EMA50.
- Evaluate closed candles only; enter at the next candle open.
- Stop loss is the signal candle low for Buy and high for Sell.
- Take profit uses a 1:2 risk/reward ratio.
- If stop loss and take profit are both touched within the same candle, count stop loss first.
- A symbol qualifies only when its historical win rate is strictly greater than 40%.
- Show signals from the latest two days only for qualifying symbols.
- Preserve the reference MT5 report's key statistics and distinguish all signals from traded signals.
- Report the actual number of valid candles evaluated for every symbol.
- Process the complete user-provided 607-symbol universe; do not silently drop unsupported symbols.
- Record missing, inactive, non-Spot, or non-USDT symbols in the symbol-mapping output with a reason.

## Safety and execution gates

- Public market data only; no private Binance API credentials.
- No order placement, trading, transfer, purchase, contract, or financial commitment.
- No live API probe, full scan, GitHub Actions run, schedule, or potentially costly execution without separate explicit user approval.
- Keep the default operating mode manual and read-only.
- Never commit secrets or credentials.

## Next steps (in order)

1. Recover and preserve the exact 607-symbol input list supplied by the user.
2. Audit the reference MT5 source and document exact indicator, trade sequencing, and report-statistic behavior.
3. Finalize the scanner configuration and algorithm specification against that evidence.
4. Implement offline/unit-testable logic before connecting live market data.
5. Add Binance symbol mapping and historical data retrieval with rate-limit and retry controls.
6. Generate the Excel workbook and validate its structure and calculations.
7. Propose a manual GitHub Actions workflow for review; do not enable or run it without approval.
8. Conduct a controlled end-to-end run only after explicit approval.

## Change log

- 2026-12-18: Created and verified the initial README.md.
- 2026-12-18: Added this project-state record.
