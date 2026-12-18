# Project State — MEVERD Binance Spot Scanner

Last updated: 2026-12-18

## Implementation status

| Component | Status | Notes |
|---|---|---|
| Repository and specification | Complete | Public repo; files committed and read-back verified |
| 607-symbol input | Complete | 607 unique base-asset tickers; original order retained |
| EMA20/EMA50 | Implemented | MT5 first-close seed and recursive formula; tests authored, not executed |
| True Range / SMA-ATR | Implemented | MT5-style first TR=0 and simple average; tests authored, not executed |
| SuperTrend | Implemented | Uses recovered spec's initialization and band/flip rules; tests authored, not executed |
| Stop-loss mode selection | Implemented in calculation layer | `supertrend_level_entry` and `signal_candle` |
| Manual workflow input | Added | `workflow_dispatch` choice for SL mode; workflow validates inputs only |
| Signal generation | Implemented | Closed-candle SuperTrend flips gated by EMA20/EMA50 |
| Historical trade simulation | Implemented | Next-open entry; reference-compatible outcome start; SL-first tie; 1:2 target |
| One-trade-at-a-time | Implemented | Overlapping signals retained in All Signals, excluded from Traded Signals |
| Win-rate qualification | Implemented | Traded win rate must be strictly >40%; open outcomes excluded |
| Unit tests | Authored | Not yet executed in a local Python environment |
| Binance symbol mapping / candle retrieval | Not started | Public API only; requires separate approval before live requests |
| Excel report | Not started | Must include all 607 mappings and valid-candle counts |
| Full scanner workflow integration | Not started | Do not connect live scan until engine is complete and user approves |

## Approved configuration

- Binance Spot, quote asset USDT.
- D1 candles, up to 1,000 per symbol.
- SuperTrend ATR 10, multiplier 3.
- EMA20 and EMA50.
- Buy: bullish SuperTrend flip plus EMA20 > EMA50.
- Sell: bearish SuperTrend flip plus EMA20 < EMA50.
- Closed candles only; entry at next candle open.
- SL selected per manual run:
  - `supertrend_level_entry`: SuperTrend line on the closed signal candle, carried forward to next-open entry.
  - `signal_candle`: signal candle low for Buy / high for Sell.
- TP 1:2; same-candle SL/TP tie resolves as SL first.
- Outcome scan starts one candle after the entry candle, preserving the reference EA behavior.
- One trade at a time per symbol; overlapping signals remain in all-signal statistics.
- Qualification requires traded win rate >40%.
- Recent signals: latest two days, qualifying symbols only.
- Preserve all 607 input tickers and report ineligible/unavailable symbols with reasons.

## Safety gates

- Public market data only; no private exchange credentials.
- No order placement or financial commitments.
- No live API probe, full scan, GitHub Actions test run, schedule, or potentially costly execution without separate explicit approval.
- Workflow currently accepts configuration inputs and validates/displays them only. It does not call Binance or execute the scanner.
- No scheduled workflow.

## Next steps

1. Execute and fix offline deterministic tests.
2. Implement Binance symbol mapping and public candle retrieval after explicit live-data approval.
3. Build the Excel workbook with the required five sheets.
4. Wire workflow inputs to the completed scanner, with an explicit live-run gate.
5. Run an end-to-end scan only after explicit approval.

## Change log

- 2026-12-18: Added repository documentation, configuration, algorithm specification, and 607-symbol input.
- 2026-12-18: Added EMA20/EMA50 implementation and unit tests.
- 2026-12-18: Added MT5-style True Range/SMA-ATR and SuperTrend modules with tests.
- 2026-12-18: Added two stop-loss modes, risk/target calculation, and manual workflow input.
- 2026-12-18: Added offline signal generation, outcome simulation, overlap handling, performance statistics, and tests.
