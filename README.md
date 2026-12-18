# MEVERD Binance Spot Scanner

A read-only market scanner for Binance Spot USDT markets. The project is intended to reproduce the user's approved MT5 signal and historical-performance logic and export results to Excel.

## Approved scanner specification

- Exchange: Binance Spot; quote asset USDT.
- Timeframe: D1; up to 1,000 closed daily candles per symbol.
- SuperTrend: ATR period 10, multiplier 3.
- Moving averages: EMA20 and EMA50.
- Buy: bullish SuperTrend flip and EMA20 > EMA50.
- Sell: bearish SuperTrend flip and EMA20 < EMA50.
- Evaluate closed candles only; enter at the next candle open.
- Stop-loss mode is selected for each run:
  - `supertrend_level_entry`: SuperTrend line on the closed signal candle, carried forward to the next-open entry.
  - `signal_candle`: signal candle low for Buy / high for Sell.
- Take profit: risk/reward 1:2.
- If SL and TP are both touched in the same candle, count SL first.
- Outcome checks begin one candle after the entry candle, matching the reference EA.
- One-trade-at-a-time is enforced independently per symbol. Overlapping signals remain in All Signals but are excluded from Traded Signals.
- Qualification: historical traded win rate strictly greater than 40%.
- Show signals from the latest two days only for qualifying symbols.
- Excel output must include actual valid-candle count and both All Signals / Traded Signals statistics.

## Symbol universe

- Input: fixed list of 607 base-asset tickers, preserved in original order.
- Validate each BASEUSDT candidate against Binance Spot exchange information.
- Accept only TRADING Spot markets with quoteAsset=USDT.
- Keep missing, inactive, non-Spot, and non-USDT inputs in mapping output with an explicit reason. Never silently discard an input.

## Data access and safety

- Public Binance market-data endpoints only; no private API key.
- No orders, trading, transfers, purchases, contracts, or financial commitments.
- No live API probe or full scan without separate explicit approval.
- The manual workflow currently collects the SL mode and authorization choice, but validates inputs only. It does not yet execute Binance requests or the scanner.
- Scheduled runs are not configured. Never commit secrets or credentials.

## Current implementation

- [x] Repository and project specification.
- [x] 607-ticker input list.
- [x] MT5-compatible EMA20/EMA50 calculation and unit tests authored.
- [x] MT5-compatible TR/SMA-ATR implementation and unit tests authored.
- [x] SuperTrend implementation and deterministic tests authored.
- [x] Selectable SL calculation functions and tests authored.
- [x] Manual workflow dispatch input for SL mode.
- [x] Offline signal generation and historical trade simulation.
- [x] Stop-first same-candle resolution, entry-candle compatibility, open-trade tracking, one-trade-at-a-time, and strict >40% qualification.
- [ ] Execute unit tests in a local environment; no GitHub Actions run has been performed.
- [ ] Binance symbol mapping and historical data retrieval.
- [ ] Excel workbook generation.
- [ ] Wire workflow inputs to the completed scanner after explicit approval.

The scanner is research/reporting software, not an automated trading system. Binance candle data can differ from broker-specific MT5 data, so identical historical results cannot be assumed. Statistics are gross price-movement results and exclude fees, spread, and slippage.
