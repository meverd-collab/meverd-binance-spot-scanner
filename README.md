# MEVERD Binance Spot Scanner

A read-only scanner for Binance Spot USDT markets. It reproduces the approved MT5 report logic where specified and exports a seven-sheet Excel workbook. A separate multi-exchange coordinator consolidates Binance and seven supported Iranian Spot exchanges.

## Selectable symbol lists

At manual Workflow dispatch, choose exactly one source:

- **Tabdil List** — the original user-provided Tabdeal list at `data/input/symbols_607.txt`. This file is preserved unchanged (606 unique tickers are currently present).
- **Kifpool** — a separate 542-ticker snapshot at `data/input/kifpool_symbols.txt`, exported from the Binance Validator's active Spot/USDT inventory on 2026-12-19.

The selected source is passed to the scanner for that run only. The two files are independent; choosing Kifpool never overwrites or modifies Tabdil List. Both lists are interpreted as Binance base-asset tickers and are validated against the current public Binance exchange information before any live scan.

## Approved strategy

- Binance Spot; only active Spot markets with quote asset USDT.
- Daily candles for the multi-exchange run; Binance accepts 200-6,000 candles per symbol. The standalone Binance workflow retains its selectable timeframe.
- SuperTrend: ATR period 10, multiplier 3.
- EMA20 and EMA50, seeded from the first close using the MT5 recursive formula.
- Buy: bullish SuperTrend flip and EMA20 > EMA50.
- Sell: bearish SuperTrend flip and EMA20 < EMA50.
- MT5 warm-up boundary: signal evaluation begins at `max(ATR period + 2, EMA slow period + 2)`; with ATR10/EMA50 this is candle index 52.
- Signals use fully closed candles. The next candle Open may be used for entry even if that candle is still forming; its High/Low/Close are not used in indicators or outcome resolution.
- SL is selected per run: `supertrend_level_entry` (closed signal candle's SuperTrend line) or `signal_candle` (signal candle low for Buy / high for Sell).
- TP is 2R; same-candle SL/TP is resolved as SL first.
- Outcome checks start after the entry candle, matching the reference EA.
- One trade at a time per symbol; overlapping signals remain in All Signals but are excluded from Traded Signals.
- Qualification requires Traded Win Rate strictly above 40%; open outcomes are excluded from the denominator.
- Recent signals are limited to the preceding 48 hours and qualifying symbols.

## Excel workbook

The generated workbook contains:
1. `Qualified_Symbols`
2. `Recent_Signals`
3. `All_Symbol_Stats`
4. `Symbol_Mapping`
5. `Run_Summary`
6. `Buy_Trade_Stats`
7. `Sell_Trade_Stats`

It reports received, closed, and valid candles; both all/traded statistics; per-symbol mean and pooled win rates separately; short-history reasons; selected SL mode; run time; and the exact recent-signal cutoff.

## Safety and execution

- Public Binance market-data endpoints only. No API key, private endpoint, order placement, or trading.
- The scanner makes no network requests unless `--confirm-live-scan YES` is passed.
- No scheduled workflow is configured.
- Manual GitHub Actions dispatch requires the user to select the symbol list, SL mode, and explicit live-scan authorization.
- Selecting `NO` runs offline tests only and the CLI exits without making Binance requests. The offline tests include checks that both source files exist, have their expected counts, and resolve to the correct selection.
- A `YES` run scans the selected eligible universe sequentially with request pacing and retry handling for HTTP 418/429. A generated workbook is uploaded as a workflow artifact.

## Run locally

```bash
python -m pip install -r requirements.txt
PYTHONPATH=src python -m unittest discover -s tests -v
```

Offline tests do not contact Binance.

To run the public API scan after explicitly authorizing it:

```bash
PYTHONPATH=src python -m meverd_scanner.cli \
  --symbol-list "Kifpool" \
  --sl-mode signal_candle \
  --confirm-live-scan YES
```

To select a list but skip live scanning without contacting Binance:

```bash
PYTHONPATH=src python -m meverd_scanner.cli \
  --symbol-list "Tabdil List" \
  --sl-mode signal_candle \
  --confirm-live-scan NO
```

## Limitations

This is research/reporting software, not an automated trading system. Binance candles can differ from broker-specific MT5 candles. Results exclude fees, spread, slippage, commissions, and execution effects; they are not realized trading performance.


## Multi-exchange SuperTrend coordinator

The multi-exchange workflow lives in `.github/workflows/multi-exchange-supertrend.yml` and runs the existing Binance scanner together with the seven implemented Spot adapters copied from the Ichimoku repository:

- Binance
- Kifpool
- Bit24
- Bitpin
- Nobitex
- OMPFinex
- Tabdeal
- Wallex

All eight participants route signal evaluation through this repository's SuperTrend backtest engine; Ichimoku calculations are not used. The coordinator uses daily candles for a consistent cross-exchange comparison, ATR(10) × 3 SuperTrend, EMA20/EMA50 direction filtering, selectable stop-loss mode, and 1:2 risk/reward. The existing strict traded win-rate qualification rule (>40%) is retained. The Binance `candle_limit` setting applies to Binance; each Iranian exchange adapter retains its own validated history and market-discovery rules.

The consolidated workbook contains only the exchanges selected for that run:

1. `Run_Summary` — run-level totals, strategy settings, and safety metadata.
2. `Confirmed_Signals` — qualified recent signals with `Source_Exchange`.
3. `Exchange_Status` — per-exchange success/partial/failure status, source report, and log tail.

Individual exchange workbooks are also retained in the workflow artifact. No orders are placed. Fees, spread, slippage, and execution effects are not included.

**Safety:** this workflow is manual only. Its `confirm_live_scan` input defaults to `NO`; that path runs offline compilation and tests and makes no exchange API requests. Public read-only API scans start only when the user explicitly selects `YES`. No scheduled run is configured.

**Coverage boundary:** the source repository currently has seven implemented Spot adapters listed above. Ramzinex has no implemented active Spot adapter in that source set, and the Gate EU probe is not a full Spot scanner in its aggregate workflow; neither is represented as supported here.
