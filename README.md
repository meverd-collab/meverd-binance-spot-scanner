# MEVERD Binance Spot Scanner

A read-only scanner for Binance Spot USDT markets. It reproduces the approved MT5 report logic where specified and exports a five-sheet Excel workbook.

## Approved strategy

- Binance Spot; only active Spot markets with quote asset USDT.
- Daily candles; request up to 1,000 per symbol.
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

## 607-ticker universe

The fixed input list is `data/input/symbols_607.txt` and contains base-asset tickers, not pre-confirmed trading pairs. The scanner constructs BASEUSDT candidates, validates each against Binance Spot exchange information, and preserves every input in the mapping sheet. Missing, inactive, non-Spot, or wrong-quote symbols receive explicit reasons.

## Excel workbook

The generated workbook contains:
1. `Qualified_Symbols`
2. `Recent_Signals`
3. `All_Symbol_Stats`
4. `Symbol_Mapping`
5. `Run_Summary`

It reports received, closed, and valid candles; both all/traded statistics; per-symbol mean and pooled win rates separately; short-history reasons; selected SL mode; run time; and the exact recent-signal cutoff.

## Safety and execution

- Public Binance market-data endpoints only. No API key, private endpoint, order placement, or trading.
- The scanner makes no network requests unless `--confirm-live-scan YES` is passed.
- No scheduled workflow is configured.
- Manual GitHub Actions dispatch requires the user to select both SL mode and explicit live-scan authorization. Selecting NO runs offline tests only and makes no Binance requests.
- A YES run scans the eligible universe sequentially with request pacing and retry handling for HTTP 418/429. A generated workbook is uploaded as a workflow artifact.
- No workflow has been executed by the maintainer in this session. Live scanning and GitHub Actions execution remain unverified.

## Run locally

```bash
python -m pip install -r requirements.txt
PYTHONPATH=src python -m unittest discover -s tests -v
```

Offline tests do not contact Binance.

To run the public API scan after explicitly authorizing it:

```bash
PYTHONPATH=src python -m meverd_scanner.cli \
  --sl-mode signal_candle \
  --confirm-live-scan YES
```

To skip the live scan without contacting Binance (the command exits without network access):

```bash
PYTHONPATH=src python -m meverd_scanner.cli \
  --sl-mode signal_candle \
  --confirm-live-scan NO
```

## Limitations

This is research/reporting software, not an automated trading system. Binance candles can differ from broker-specific MT5 candles. Results exclude fees, spread, slippage, commissions, and execution effects; they are not realized trading performance.
