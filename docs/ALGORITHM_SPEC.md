# Algorithm Specification — MEVERD Binance Spot Scanner

Status: implementation specification based on the recovered MT5 report source and the user's approved Binance settings.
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
| Stop loss mode | User-selectable at manual workflow dispatch |
| Stop loss choices | SuperTrend level at signal/entry; Signal candle |
| Take profit | Risk/reward 1:2 |
| Entry | Open of the candle immediately after the signal candle |
| Signal evaluation | Closed candles only |
| Trade concurrency | One trade at a time per symbol |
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
- The rolling ATR first becomes available at zero-based index 10; because TR[0]=0, that first value averages TR[1] through TR[10]. Subsequent values use the latest 10 TR values.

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

At the first initialized SuperTrend index (ATR period + 1 in zero-based indexing), final bands are initialized to the basic bands and trend is initialized bullish.

For each later candle:
- final upper = max(basic upper, previous final upper) if previous candle close > previous final upper; otherwise basic upper.
- final lower = min(basic lower, previous final lower) if previous candle close < previous final lower; otherwise basic lower.
- If prior trend is bearish and current close > previous final lower, trend flips bullish.
- Else if prior trend is bullish and current close < previous final upper, trend flips bearish.
- Otherwise retain prior trend.

A Buy event is a bearish-to-bullish trend flip. A Sell event is a bullish-to-bearish trend flip. The source's `fUp` band is `HL2 - ATR*multiplier` (the lower-price band) and is used as the SuperTrend line during bullish trend. The source's `fDn` band is `HL2 + ATR*multiplier` (the upper-price band) and is used during bearish trend. In the Python dataclass these correspond to `final_upper` for bullish and `final_lower` for bearish; the field names preserve the original port's band naming.

## 3. Signal conditions

Evaluate only fully closed daily candles. Match the reference EA warm-up boundary: `sigFirst = max(stFirst + 1, EMA_slow_period + 2)`, where `stFirst = ATR_period + 1`. With ATR10 and EMA50, signal evaluation begins at zero-based index 52.
- Buy: bullish SuperTrend flip AND EMA20 > EMA50 on the signal candle.
- Sell: bearish SuperTrend flip AND EMA20 < EMA50 on the signal candle.
- Equality does not pass either EMA filter.
- Do not create a signal when ATR is unavailable or the risk/reward distances are invalid.

## 4. Entry, selectable stop loss, and target

For a signal on candle i:
- Entry price = Open of candle i+1.
- The user selects one stop-loss mode at manual GitHub Actions workflow dispatch. The selection applies consistently to the whole run.
- `signal_candle` mode: Buy SL = Low of signal candle i; Sell SL = High of signal candle i.
- `supertrend_level_entry` mode: use the SuperTrend line value calculated on the fully closed signal candle i, carried forward as the stop for the next-candle-open entry. Do not use the still-forming entry candle's future SuperTrend value; that would introduce look-ahead.
- Risk distance must be positive and the stop must be on the protective side of entry. Invalid trades are rejected and counted with a reason; do not silently substitute the other SL mode.
- Buy target = entry + 2 * (entry - SL).
- Sell target = entry - 2 * (SL - entry).

No commissions, fees, spread, slippage, or funding costs are included. The Excel report must disclose that results are gross price-movement statistics, not realized trading performance.

## 5. Trade outcome resolution

For Buy:
- Stop touched when Low <= SL.
- Target touched when High >= TP.

For Sell:
- Stop touched when High >= SL.
- Target touched when Low <= TP.

If both stop and target are touched in the same candle, check stop first and record a loss. The recovered source begins outcome checks at entry candle index + 1, excluding the high/low of the candle whose Open was used as entry. Preserve this compatibility behavior initially and include deterministic tests documenting it. The newest still-forming candle must never be evaluated for indicators or outcome checks. Its Open may be used solely as the next-candle entry price for a signal on the immediately preceding closed candle.

## 6. One-trade-at-a-time sequencing

Process signals chronologically and maintain a busy-end candle index per symbol:
- A signal is traded only when its entry index is later than the end index of the last traded signal.
- A traded signal with unresolved outcome blocks later signals.
- Signals occurring while a prior trade is active remain visible in all-signals statistics but are skipped from traded statistics.
- Once a trade resolves, a later signal may be traded only when its entry index is strictly greater than the prior resolution index.
- Apply independently per symbol.

## 7. Statistics and win-rate qualification

Maintain two populations: Traded signals and All signals (traded plus skipped). Track total signals, closed outcomes, wins, losses, and unresolved/open signals. Open outcomes are excluded from win-rate denominator.

Win Rate = 100 * wins / (wins + losses). A symbol qualifies only if traded win rate is strictly greater than 40%. Exactly 40.00% does not qualify. If there are no closed traded outcomes, the symbol does not qualify.

Preserve core measures: Bars Counted, Signals All, Signals Traded, Traded Closed/Wins/Losses/Open/Win Rate/TotalR/Profit Factor, All Closed/Wins/Losses/Open/Win Rate/TotalR/Profit Factor, and data status.
- TotalR = wins * 2 - losses.
- Profit Factor = gross winning R / absolute losing R.
- Keep unweighted mean per-symbol win rate and pooled win rate separate.
- No hidden signal cap; use all available history.

## 8. Candle count and lookback

Request at most 1,000 daily candles per symbol. Retain the newest in-progress candle only as a possible next-open entry source; never use its High/Low/Close in indicators or trade-outcome checks. Report candles received, fully closed candles available, valid candles actually evaluated for signal generation, and any shortfall/data-quality reason. Bars Counted follows the reference warm-up boundary and counts signal-evaluation bars, not simply downloaded candle count.

## 9. Recent signals

After historical qualification, show only signals whose signal-candle close time falls within the latest two calendar days, and only for symbols with traded win rate >40%. Use UTC exchange timestamps and report scan timestamp and cutoff.

## 10. Symbol validation and mapping

Input universe is the exact fixed list of 607 base-asset tickers, preserved in original order. For each input:
1. Preserve original input and order.
2. Resolve candidate BASEUSDT against Binance Spot exchange information.
3. Require status TRADING, Spot trading permission, and quoteAsset=USDT.
4. Record resolved symbol and eligibility result.

Every input must appear in mapping output, including missing, inactive, non-Spot, or non-USDT entries with a clear reason. Never silently remove or rewrite an input.

## 11. Excel deliverables

Workbook sheets:
- Qualified_Symbols
- Recent_Signals
- All_Symbol_Stats
- Symbol_Mapping
- Run_Summary

Include actual valid-candle count, both traded/all-signal statistics, SL mode used, run timestamp, recent cutoff, methodology notes, and reasons for missing/ineligible symbols.

## 12. Validation requirements

Offline deterministic tests must cover:
- TR and SMA-ATR values.
- EMA seed and recursion.
- SuperTrend initialization and both flip directions.
- EMA filter boundaries.
- Both SL modes for Buy and Sell; protective-side validation; 1:2 target calculation.
- Stop-only, target-only, both-hit (stop-first), neither-hit outcomes.
- Entry-candle outcome compatibility behavior.
- One-trade-at-a-time sequencing.
- Win-rate boundary (40% fails; above 40% passes) and open outcomes excluded from denominator.
- All 607 inputs preserved.
- Closed-candle filtering.

No live API probe, full scan, scheduled run, or order placement is authorized by this specification. Any live data execution requires separate explicit user approval.
