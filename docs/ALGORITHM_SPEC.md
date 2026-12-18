# Algorithm Specification — MEVERD Binance Spot Scanner

Status: specification draft based on the recovered MT5 report source and the user's approved Binance settings.
Reference source: `SuperTrend_MA_WinRate_Report.mq5`, contained in the user's uploaded text file `Pasted text(20261218-131112).txt`.
Important: this is a report-only Expert Advisor. The separate `TED_SuperTrend_Pro` indicator is not the reference for this scanner.

## 1. Approved Binance parameters

| Parameter | Value |
|---|---|
| Exchange / market | Binance Spot |
| Quote asset | USDT |
| Timeframe | D1 (1 day) |
| Maximum history request | 1,000 candles per symbol |
| ATR period | 10 |
| SuperTrend multiplier | 3.0 |
| Fast EMA | 20 |
| Slow EMA | 50 |
| Stop loss | Signal candle low (Buy) / high (Sell) |
| Take profit | Risk/reward 1:2 |
| Entry | Open of the candle immediately after the signal candle |
| Signal evaluation | Closed candles only |
| Trade concurrency | One trade at a time per symbol |
| Direction | Buy and Sell |
| Qualification | Historical traded win rate strictly greater than 40% |
| Recent signal display | Latest two days, for qualified symbols only |

The EMA periods are the user's explicit replacement for the reference file's original defaults (50 and 200). Do not revert to 50/200.

## 2. Source-derived indicator calculations

The reference implementation uses its own calculations. The port must reproduce these calculations explicitly and must not silently substitute a library indicator whose initialization or smoothing differs.

### 2.1 True Range and ATR

For candle index i (chronological order), the source calculates:

- First candle: TR = 0.
- Subsequent candles: TR = max(High[i], Close[i-1]) - min(Low[i], Close[i-1]).
- ATR is a simple moving average of the latest 10 True Range values.
- ATR is unavailable/zero before 10 prior TR values have accumulated.

This is the source's SMA-of-TR behavior, not Wilder's recursive ATR smoothing.

### 2.2 EMA

The source seeds each EMA with the first available candle close:

- EMA[0] = Close[0]
- k = 2 / (period + 1)
- EMA[i] = Close[i] * k + EMA[i-1] * (1-k)

Use periods 20 and 50 for this project. Both EMAs are calculated from candle closes.

### 2.3 SuperTrend

The source calculates:

- HL2 = (High + Low) / 2
- Basic upper band = HL2 - 3.0 * ATR
- Basic lower band = HL2 + 3.0 * ATR

At the first initialized SuperTrend index (ATR period + 1 in the source's zero-based indexing), final upper/lower bands are initialized to the basic bands and trend is initialized bullish.

For each later candle:
- final upper = max(basic upper, previous final upper) if previous candle close > previous final upper; otherwise basic upper.
- final lower = min(basic lower, previous final lower) if previous candle close < previous final lower; otherwise basic lower.
- If prior trend is bearish and current close > previous final lower, trend flips bullish.
- Else if prior trend is bullish and current close < previous final upper, trend flips bearish.
- Otherwise retain prior trend.

A Buy event is a bearish-to-bullish trend flip. A Sell event is a bullish-to-bearish trend flip.

## 3. Signal conditions

Evaluate only fully closed daily candles.

- Buy: bullish SuperTrend flip AND EMA20 > EMA50 on the signal candle.
- Sell: bearish SuperTrend flip AND EMA20 < EMA50 on the signal candle.
- Equality does not pass either EMA filter.
- Do not create a signal when ATR is unavailable or the risk/reward distances are invalid.

## 4. Entry, stop loss, and target

For a signal on candle i:

- Entry price = Open of candle i+1.
- Buy stop = Low of signal candle i.
- Sell stop = High of signal candle i.
- Risk distance must be positive.
- Buy target = entry + 2 * risk.
- Sell target = entry - 2 * risk.

No commissions, fees, spread, slippage, or funding costs are included in the reference calculation. The Excel report must disclose that the historical results are gross price-movement statistics and not realized trading performance.

## 5. Trade outcome resolution

The reference source's Resolve routine checks subsequent fully closed candles in chronological order and returns:
- Loss when the stop is touched.
- Win when the target is touched.
- Open when neither is touched in the available closed history.

For Buy:
- Stop touched when Low <= SL.
- Target touched when High >= TP.

For Sell:
- Stop touched when High >= SL.
- Target touched when Low <= TP.

If both stop and target are touched in the same candle, the source checks the stop first; record a loss.

### Compatibility issue requiring explicit validation

The recovered source begins outcome checks at `entry candle index + 1`, not at the entry candle itself. Thus, it excludes the high/low of the candle whose Open was used as the entry. This is a material source behavior and may omit an SL/TP hit on the entry candle.

Do not silently change this behavior during the first port. Before finalizing the backtest engine, compare both interpretations on deterministic test candles and record the selected behavior in the test report. The compatibility default is to reproduce the source (start checking one candle after entry) unless the user explicitly approves changing it.

The source also excludes the newest still-forming candle from signal and outcome evaluation. The Binance implementation must identify the last fully closed daily candle using exchange timestamps; it must not assume that the newest returned kline is closed.

## 6. One-trade-at-a-time sequencing

The reference source processes signals in chronological order and maintains a per-symbol busy-end candle index.

- A signal is marked traded when one-trade-at-a-time is disabled, or when its entry index is later than the end index of the last traded signal.
- A traded signal with unresolved outcome blocks later signals because its busy-end is set to an open-ended sentinel.
- Signals occurring while a prior trade is active remain visible in the all-signals count but are skipped from traded statistics.
- Once a traded position resolves, a later signal may be traded only when its entry index is strictly greater than the prior trade's resolution index.

Apply this independently per symbol. Do not let one symbol's open trade block another symbol.

## 7. Statistics and win-rate qualification

The reference report maintains two populations:
- Traded signals: signals accepted by one-trade-at-a-time sequencing.
- All signals: traded plus skipped signals.

For each population, track total signals, closed outcomes, wins, losses, and unresolved/open signals. Open outcomes are excluded from the win-rate denominator.

The reference source's default win-rate basis is TRADED. Therefore the project qualification rule uses:

Win Rate = 100 * wins / (wins + losses)

A symbol qualifies only if the traded win rate is strictly greater than 40%. Exactly 40.00% does not qualify. If there are no closed traded outcomes, the symbol does not qualify.

For each row, preserve the source report's core measures:
- Bars Counted
- Signals All
- Signals Traded
- Traded Closed / Wins / Losses / Open / Win Rate / TotalR / Profit Factor
- All Closed / Wins / Losses / Open / Win Rate / TotalR / Profit Factor
- Data status

Definitions:
- TotalR = (wins * 2.0) - losses, because each win earns +2R and each loss earns -1R.
- Profit Factor = gross winning R / absolute losing R. If there are no losses but positive winning R, display infinity; if there are no wins or losses, display a dash.
- Per-symbol win rate is wins divided by closed outcomes.
- The reference summary reports both the unweighted mean of per-symbol win rates and the pooled win rate across all closed outcomes. Keep these as separate metrics.

The source has an optional last-N-per-direction limit; project behavior is all available history, equivalent to N=0. Do not apply a hidden signal cap.

## 8. Candle count and lookback

Request at most 1,000 daily candles per symbol. Report:
- candles received,
- fully closed candles available,
- valid candles actually evaluated for signal generation (the source's Bars Counted equivalent),
- any shortfall or data-quality reason.

The reference source's Bars Counted is the number of signal-evaluation bars from its calculated first eligible index through the newest closed bar, not simply the number of downloaded candles. Preserve that distinction.

## 9. Recent signals

After historical qualification is calculated, show only signals whose signal-candle close time falls within the latest two calendar days, and only for symbols with traded win rate >40%.

Use UTC exchange timestamps consistently. The report must state the scan timestamp and the exact recent-signal cutoff. Historical qualification and recent-signal display are separate stages.

## 10. Symbol validation and mapping

Input universe is the user's exact fixed list of 607 base-asset tickers, extracted from the ticker column of the supplied file. The committed input file contains 607 unique tickers in original order.

For each input:
1. Preserve the original input string and input order.
2. Resolve against Binance Spot exchange information.
3. Require symbol status TRADING.
4. Require Spot trading permission.
5. Require quoteAsset = USDT.
6. Record the resolved Binance symbol and eligibility result.

Every input must appear in the mapping output, including missing, inactive, non-Spot, or non-USDT entries with a clear reason. Never silently remove or rewrite an input symbol. Do not invent replacements.

## 11. Excel deliverables

The final workbook should contain at least:
- Qualified_Symbols: symbols with traded win rate >40%, sorted by traded win rate descending.
- Recent_Signals: latest-two-day signals for qualified symbols only.
- All_Symbol_Stats: one row per requested symbol, including failed mappings and data errors.
- Symbol_Mapping: all 607 original inputs and their Binance eligibility/resolution.
- Run_Summary: run timestamp, data coverage, counts, filters, and methodology notes.

Include the actual valid-candle count per symbol. Include both traded and all-signal statistics. Clearly distinguish no-data, not-listed, inactive, ineligible-market, and insufficient-history states.

## 12. Validation requirements before live execution

Build offline deterministic tests for:
- TR and SMA-ATR values.
- EMA seed and recursive values.
- SuperTrend initial state and both flip directions.
- EMA filter boundaries and equality rejection.
- Buy and Sell entry/SL/TP calculations.
- Stop-only, target-only, both-hit (stop-first), and neither-hit outcomes.
- Entry-candle hit compatibility behavior described above.
- One-trade-at-a-time blocking and reopening.
- Win-rate boundary: 40.00% fails; any value above 40.00% passes.
- Open outcomes excluded from win-rate denominator.
- All 607 inputs preserved in mapping output.
- Closed-candle filtering around Binance daily candle close.

No live API probe, full scan, GitHub Actions run, schedule, or order placement is authorized by this specification. Any live data execution or workflow requires separate explicit user approval.
