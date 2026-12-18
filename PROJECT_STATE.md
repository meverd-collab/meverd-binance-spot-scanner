# Project State — MEVERD Binance Spot Scanner

Last updated: 2026-12-18

## Current implementation

| Component | Status | Notes |
|---|---|---|
| Repository specification and configuration | Complete | Binance Spot, USDT, D1, ATR10/ST3, EMA20/EMA50 |
| Input universe | Complete | 607 unique base-asset tickers; original list retained |
| Input ticker normalization | Implemented | UTF-8 BOM, outer whitespace, and case normalized; identity is never guessed |
| Binance asset identity validation | Implemented | Exact matching against exchangeInfo.baseAsset, not string-concatenated symbol assumptions |
| Ticker diagnostics | Implemented | Invalid format, quote-only asset, unknown base asset, unavailable USDT pair, closest official ticker suggestions, and available active Spot pairs are reported |
| EMA20/EMA50 | Implemented | MT5 first-close seed and recursive formula |
| True Range / SMA-ATR | Implemented | First TR=0; ATR first available at index=period, matching source |
| SuperTrend | Implemented | MT5 band recurrence, initialization and flip rules |
| MT5 signal warm-up | Implemented | max(ATR period + 2, EMA slow + 2); index 52 for ATR10/EMA50 |
| Selectable SL / 2R TP | Implemented | supertrend_level_entry and signal_candle |
| Signal generation and trade simulation | Implemented | Closed-bar signal; next-open entry; current forming candle OHLC excluded from outcomes |
| One-trade-at-a-time and statistics | Implemented | Separate All Signals / Traded Signals; strict >40% traded WR |
| Binance Spot symbol mapping | Implemented | Every input retained with explicit eligibility reason; USDT pair remains the configured scan market |
| Binance public daily kline client | Implemented | Up to 1,000 candles; no API key; retry and request pacing |
| Excel report | Implemented | Five agreed sheets; mapping now includes normalized ticker, suggestions, and available pairs |
| Manual workflow integration | Implemented | Offline tests plus scanner; live API requires input YES |
| Offline tests | 47 passed on 2026-12-18; final fallback-path regression test added and pending rerun | Includes normalization, exact asset matching, ticker suggestions, mapping, scanner, and Excel tests |
| Live API scan | Not run | Requires explicit approval; no Binance calls made |
| GitHub Actions | Offline validation only | Latest completed run on prior PR head passed 47/47 tests; final fallback-path regression test requires a fresh offline run |

## Approved configuration

- Binance Spot, quote asset USDT; candidate pair BASEUSDT.
- Input tickers are normalized only for UTF-8 BOM, outer whitespace, and case.
- Official identity comes from exact Binance exchangeInfo baseAsset matching.
- Fuzzy matching is diagnostic only; it never silently changes a ticker.
- D1, up to 1,000 candles per symbol.
- SuperTrend ATR 10, multiplier 3.
- EMA20 and EMA50.
- Buy: bullish SuperTrend flip plus EMA20 > EMA50.
- Sell: bearish SuperTrend flip plus EMA20 < EMA50.
- MT5 signal warm-up begins at index 52 with ATR10/EMA50.
- Signals use closed candles; next candle Open may be used for entry while that candle is forming. Its High/Low/Close are excluded from indicator and outcome calculations.
- SL is selected per run: supertrend_level_entry or signal_candle.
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
- Manual workflow has explicit confirm_live_scan choice. NO runs offline tests only; YES authorizes public Binance requests for that run.
- No live API scan or Actions workflow has been run in this change. Do not claim test pass or scan success until actually executed.

## Next validation steps

1. Run the manual workflow with confirm_live_scan=NO to validate the final fallback-path regression test; this must make no Binance requests.
2. Review the complete test output and repair any failures.
3. Only after separate explicit user approval, run the manual workflow with confirm_live_scan=YES.
4. Verify the resulting Excel artifact and inspect ticker diagnostics, mapping, candle counts, and sample signals against MT5.

## Change log

- 2026-12-18: Added initial specification, configuration, and 607-symbol input.
- 2026-12-18: Added EMA, ATR, SuperTrend, SL/TP and backtest engine.
- 2026-12-18: Corrected backtest entry-price variable and initial bullish SuperTrend line.
- 2026-12-18: Aligned ATR index and signal warm-up with recovered MT5 source.
- 2026-12-18: Added current-forming-candle next-open entry handling without using its OHLC for outcomes.
- 2026-12-18: Added Binance symbol mapping, public kline client, scan orchestration, Excel report, tests, and gated manual workflow.
- 2026-12-18: Added normalized input ticker validation against Binance exchangeInfo, safe ticker suggestions, and active-pair diagnostics; no automatic ticker substitutions.

- 2026-12-18: Preserved INVALID_INPUT_FORMAT and INVALID_INPUT candidate reporting when Binance exchangeInfo is unavailable; added an offline regression test. Final test rerun pending.
