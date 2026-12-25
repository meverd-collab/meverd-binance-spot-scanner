# Project State — MEVERD Binance Spot Scanner

Last updated: 2026-12-25

## Current implementation

| Component | Status | Notes |
|---|---|---|
| Repository specification and configuration | Complete | Binance Spot, USDT, D1, ATR10/ST3, EMA20/EMA50 |
| Input universes | Complete | Tabdil List preserved (606 actual unique tickers); Kifpool added as a separate 542-ticker active Spot/USDT snapshot |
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
| Offline tests | New source-selection tests added; full suite run pending | Includes validation that both lists resolve independently and contain the expected unique ticker counts |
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
- Preserve every ticker in the selected input file and report ineligible/unavailable symbols with reasons.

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


## Selectable symbol lists — 2026-12-19

- Manual Workflow input `symbol_list` offers exactly `Tabdil List` and `Kifpool`; default is `Tabdil List`.
- Tabdil List continues to use the original `data/input/symbols_607.txt` file, unchanged. The actual file contains 606 unique entries; its historical filename is retained.
- Kifpool uses the separate `data/input/kifpool_symbols.txt` snapshot containing 542 unique Binance baseAsset tickers marked active Spot/USDT by the Validator run dated 2026-12-19.
- The selected list is passed to the existing scanner. Signal logic, candle interval, indicator parameters, backtest behavior, and report sheets are unchanged.
- Selecting `confirm_live_scan=NO` runs offline tests and exits without Binance API requests. Live scanning still requires the separate `YES` choice.
- Source-selection regression tests added; GitHub Actions offline run still needs to be dispatched manually because no workflow-dispatch action is available in this session.


## Multi-exchange SuperTrend integration — 2026-12-25

### Target architecture
- Target repository remains `meverd-collab/meverd-binance-spot-scanner`; no repository was created.
- The integration was merged into `main` via PR #3 (squash merge `e899bf211e27a845deb0f3d03cd5b5554898646b`).
- Existing Binance scanner and its original manual workflow are retained.
- The coordinator adds Binance plus seven implemented Iranian Spot adapters: Kifpool, Bit24, Bitpin, Nobitex, OMPFinex, Tabdeal, and Wallex.
- The seven adapter modules are ported to the target repository and route analysis through `src/meverd_scanner/supertrend_bridge.py`, which calls the existing SuperTrend `backtest_candles` engine. Ichimoku calculations are not used in the multi-exchange path.
- Cross-exchange coordinator uses daily candles; Binance input list and candle limit remain configurable. The Iranian adapters retain their own market discovery/history limits.
- Combined workbook: `Run_Summary`, `Confirmed_Signals`, and `Exchange_Status`; individual per-exchange workbooks are also collected. Signal rows carry `Source_Exchange`.
- Strategy remains ATR10 × 3 SuperTrend, EMA20/EMA50, selectable SL mode, RR 1:2, and strict traded win rate >40%. No orders are placed. Fees, spread, slippage, and execution effects are excluded.

### Safety and validation
- A syntax defect in the initial SuperTrend bridge was corrected; the strategy metadata now records RR 1:2.
- The coordinator now requires explicit `confirm_live_scan=True`; its CLI defaults to `--confirm-live-scan NO` and exits without launching exchange processes. The Binance subprocess is no longer authorized by an unguarded hard-coded path; it is reachable only after the coordinator gate passes.
- Added `tests/test_multi_exchange_coordinator.py` for the default-offline path, the programmatic authorization guard, and the exact configured adapter set.
- Added workflow `.github/workflows/multi-exchange-supertrend.yml`. Pull requests and pushes to `main` run offline compilation/tests only. Live public read-only API requests are possible only through manual `workflow_dispatch` with explicit `confirm_live_scan=YES`. No schedule is configured.
- No live exchange API scan was started and no trading or order action exists.
- Post-merge validation passed on `main` in GitHub Actions run `51809900687`: dependency installation succeeded, `compileall` succeeded, and all 60 unit tests passed. The live scan step was skipped; the log confirms no exchange API requests were made. Live exchange behavior and the real-data workbook remain unvalidated.

### Coverage boundary
- Seven active Spot adapters are included in the coordinator, in addition to Binance.
- Ramzinex is not included because the source repository does not contain an implemented active Spot adapter for it.
- Gate EU is not included because its source module is a probe, not a full Spot scanner in the source aggregate workflow.
- The original Ichimoku repository has not been modified.

### Next steps
1. PR #3 is merged; see `https://github.com/meverd-collab/meverd-binance-spot-scanner/pull/3`.
2. Offline validation on `main` passed (60/60 tests); see `https://github.com/meverd-collab/meverd-binance-spot-scanner/actions/runs/51809900687`.
3. A live read-only exchange scan still requires a separate explicit instruction to set `confirm_live_scan=YES`.
4. After an authorized live scan, inspect the aggregate workbook and all eight exchange statuses; confirm that failed/incomplete exchanges remain visible rather than silently disappearing.


## Selectable exchange runs — 2026-12-25
- The manual workflow now exposes eight independent boolean checkboxes: Binance, Kifpool, Bit24, Bitpin, Nobitex, OMPFinex, Tabdeal, and Wallex.
- All checkboxes default to unchecked. The workflow refuses an empty selection before starting any exchange API request.
- The coordinator accepts `--exchanges` as a comma-separated allowlisted list, validates unknown/empty names, deduplicates entries, and runs only the selected exchanges in a stable order.
- The consolidated workbook contains only selected exchanges and records the selected count. Existing strategy remains the same.
- To remain within GitHub's workflow_dispatch input limit, the workflow fixes Binance's universe to `Tabdil List` and daily candle limit to 2,000; stop-loss mode remains selectable.
- This change does not authorize or start a live scan. The live scan still requires explicit `confirm_live_scan=YES`.
- The selection change is on `main` at commit `04d57951a751efe5dd5a536705549b12144e520f`. Post-change offline validation passed in Actions run `51810300602`: compile succeeded and all 64 tests passed. The log confirms no exchange API requests were made. Live scanning has not started.
