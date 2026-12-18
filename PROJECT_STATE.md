# Project State — MEVERD Binance Spot Scanner

Last updated: 2026-12-18

## Current status

The repository is initialized. The first documentation commit has been created and verified.

| Area | Status | Notes |
|---|---|---|
| Repository access | Complete | Public repository; read and write verified by creating and reading README.md |
| Project overview | Complete | README.md |
| Approved scanner configuration | Complete | config/scanner.yaml committed and verified |
| 607-symbol source list | Complete | 607 unique base-asset tickers extracted in original order from Pasted markdown(5).md |
| MT5 reference algorithm audit | Complete (draft spec) | SuperTrend_MA_WinRate_Report.mq5 audited; entry-candle outcome handling flagged for validation |
| Binance symbol mapping | Pending | Must validate status, Spot eligibility, and quoteAsset=USDT |
| Historical candle retrieval | Not started | Public market-data endpoints only; no live probe without separate approval |
| EMA20/EMA50 implementation | Complete | MT5-compatible first-close seed and recursive formula implemented with offline unit tests |\n| ATR/SuperTrend and signal engine | Not started | Separate next implementation stage |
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

1. Preserve and validate the recovered 607-entry base-asset ticker file.
2. Implement Binance Spot mapping for each BASEUSDT candidate, preserving every input and recording unsupported entries.
3. Implement and test ATR/SuperTrend, then signal generation and trade simulation.
4. Implement historical data retrieval with rate-limit and retry controls only after approval for live access.
5. Generate and validate the Excel workbook.
6. Propose a manual GitHub Actions workflow for review; do not enable or run it without approval.
7. Conduct a controlled end-to-end run only after explicit approval.


## Change log

- 2026-12-18: Created and verified the initial README.md.
- 2026-12-18: Added this project-state record.
- 2026-12-18: Added scanner configuration, algorithm specification, .gitignore, and the recovered 607-ticker input list.\n- 2026-12-18: Implemented MT5-compatible EMA20/EMA50 calculations and offline unit tests.
