# MEVERD Binance Spot Scanner

A read-only market scanner for Binance Spot USDT markets. The project is intended to reproduce the user's approved MT5 signal and historical-performance logic and export results to Excel.

## Approved scanner specification

- Exchange: Binance
- Market: Spot
- Quote asset: USDT
- Candle interval: 1 day (D1)
- Historical candles: up to 1,000 closed daily candles per symbol
- SuperTrend: ATR period 10, multiplier 3
- Moving averages: EMA 20 and EMA 50
- Buy signal: SuperTrend flips bullish and EMA 20 > EMA 50
- Sell signal: SuperTrend flips bearish and EMA 20 < EMA 50
- Signal evaluation: closed candles only
- Entry: next candle open
- Stop loss: signal candle low for Buy; signal candle high for Sell
- Take profit: risk/reward 1:2
- If SL and TP are both touched in the same candle, count SL first
- Include a symbol only when its historical win rate is strictly greater than 40%
- Show signals from the latest two days only for qualifying symbols
- Excel output must include the actual number of valid candles evaluated for each symbol
- Preserve the MT5 report's key statistics and distinguish all signals from traded signals

## Symbol universe and mapping

- Input universe: the user's fixed list of 607 base-asset tickers, preserved in original order.
- Validate each requested symbol against Binance Spot exchange information.
- Accept only active Spot symbols whose quote asset is USDT.
- Record unavailable, inactive, or non-USDT symbols in a mapping/report output; do not silently discard them.
- Do not impose a smaller symbol cap.

## Data access and safety

- Use public Binance market-data endpoints only; no private API key is required.
- This project is a research scanner, not an automated trading system.
- It must not place orders, transfer funds, make purchases, enter contracts, or perform any financial commitment.
- No live scan, API probing, GitHub Actions run, scheduled workflow, or other potentially costly execution without separate explicit user approval.
- Keep execution manual by default, with clear approval gates and usage controls.
- Never commit API keys, credentials, or other secrets.

## Project status

- [x] Repository created and made public by the owner.
- [x] Initial README committed.
- [ ] Recover and add the user's 607-symbol input list.
- [ ] Document the exact MT5 calculation and reporting parity in an algorithm specification.
- [ ] Implement symbol validation and historical data retrieval.
- [ ] Implement indicator, signal, and trade-outcome calculations.
- [ ] Generate and validate the Excel report.
- [ ] Add a manually triggered workflow only after explicit approval.
- [ ] Run a controlled end-to-end test only after explicit approval.

## Important implementation notes

The implementation must port the reference MT5 calculation rules rather than substitute library defaults with potentially different behavior. Binance candle data and broker-specific MT5 data may differ, so identical historical results cannot be assumed. The scanner must disclose missing data and actual valid-candle counts.
