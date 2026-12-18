# Project State — MEVERD Binance Spot Scanner

Last updated: 2026-12-18

## Current implementation

| Component | Status | Notes |
|---|---|---|
| Repository specification and configuration | Complete | Binance Spot, USDT, D1, ATR10/ST3, EMA20/EMA50 |
| Input universe | Complete | 607 unique base-asset tickers; original order retained |
| EMA20/EMA50 | Implemented | MT5 first-close seed and recursive formula |
| True Range / SMA-ATR | Implemented | First TR=0; ATR first available at index=period, matching source |
| SuperTrend | Implemented | MT5 band recurrence, initialization and flip rules |
| MT5 signal warm-up | Implemented | `max(ATR period + 2, EMA slow + 2)`; index 52 for ATR10/EMA50 |
| Selectable SL / 2R TP | Implemented | `supertrend_level_entry` and `signal_candle` |
| Signal generation and trade simulation | Implemented | Closed-bar signal; next-open entry; current forming candle OHLC excluded from outcomes |
| One-trade-at-a-time and statistics | Implemented | Separate All Signals / Traded Signals; strict >40% traded WR |
| Binance Spot symbol mapping | Implemented | Every input retained with explicit eligibility reason |
| Binance public daily kline client | Implemented | Up to 1,000 candles; no API key; retry and request pacing |
| Excel report | Implemented | Five agreed sheets; valid candle count, short-history reasons, mean and pooled win rates |
| Manual workflow integration | Implemented | Offline tests plus scanner; live API requires input YES |
| Offline tests | Authored | Includes ATR/EMA/SuperTrend, signals, backtest, mapping, scanner, and Excel tests; not executed because this environment cannot resolve github.com for a local checkout |
| Live API scan | Not run | Requires explicit approval; no Binance calls made in this session |
| GitHub Actions | Not run | No workflow execution performed in this session |

## Approved configuration

- Binance Spot, quote asset USDT; candidate pair BASEUSDT.
- D1, up to 1,000 candles per symbol.
- SuperTrend ATR 10, multiplier 3.
- EMA20 and EMA50.
- Buy: bullish SuperTrend flip plus EMA20 > EMA50.
- Sell: bearish SuperTrend flip plus EMA20 < EMA50.
- MT5 signal warm-up begins at index 52 with ATR10/EMA50.
- Signals use closed candles; next candle Open may be used for entry while that candle is forming. Its High/Low/Close are excluded from indicator and outcome calculations.
- SL is selected per run: `supertrend_level_entry` or `signal_candle`.
- TP 1:2; same-candle stop/target resolves as stop first.
- Outcome scan starts one candle after entry candle.
- One trade at a time per symbol; overlapping signals remain in All Signals.
- Qualification requires Traded Win Rate strictly >40%; open trades excluded from denominator.
- Recent signals: preceding 48 hours, qualifying symbols only.
- Preserve all 607 tickers and report ineligible/unavailable symbols with reasons.

## Safety gates

- Public market data only; no private credentials.
- No orders, trading, purchases, transfers, or financial commitments.
- No scheduled workflow.
- Manual workflow has explicit `confirm_live_scan` choice. NO runs offline tests only; YES authorizes public Binance requests for that run.
- No live API scan or Actions workflow has been run in this session. Local test execution was blocked because the container could not resolve github.com; Actions were intentionally not triggered. Do not claim test pass or scan success until actually executed.

## Next validation steps

1. Run offline tests in a Python environment with `openpyxl` installed.
2. Review test output and repair any failures.
3. Only after explicit user approval, run the manual workflow with `confirm_live_scan=YES`.
4. Verify the resulting Excel artifact and inspect mapping, candle counts, and sample signals against MT5.

## Change log

- 2026-12-18: Added initial specification, configuration, and 607-symbol input.
- 2026-12-18: Added EMA, ATR, SuperTrend, SL/TP and backtest engine.
- 2026-12-18: Corrected backtest entry-price variable and initial bullish SuperTrend line.
- 2026-12-18: Aligned ATR index and signal warm-up with recovered MT5 source.
- 2026-12-18: Added current-forming-candle next-open entry handling without using its OHLC for outcomes.
- 2026-12-18: Added Binance symbol mapping, public kline client, scan orchestration, Excel report, tests, and gated manual workflow.
