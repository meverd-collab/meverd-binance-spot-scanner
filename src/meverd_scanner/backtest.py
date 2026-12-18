"""Offline signal generation and historical trade simulation.

Input candles must be chronological and contain exchange OHLC timestamps/prices.
No network calls or exchange credentials are used here.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Iterable, Literal

from .indicators.atr import calculate_atr
from .indicators.ema import SLOW_EMA_PERIOD, calculate_ema20_ema50
from .indicators.supertrend import calculate_supertrend
from .signals import SL_MODES, calculate_stop_loss, calculate_take_profit

Side = Literal["buy", "sell"]
Outcome = Literal["win", "loss", "open", "invalid"]
SignalStatus = Literal["traded", "skipped_busy", "invalid_risk"]


@dataclass(frozen=True)
class Candle:
    open_time: int
    close_time: int
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class SignalTrade:
    signal_index: int
    entry_index: int
    side: Side
    signal_time: int
    entry_time: int
    entry_price: float
    stop_loss: float | None
    take_profit: float | None
    sl_mode: str
    status: SignalStatus
    outcome: Outcome
    exit_index: int | None
    exit_price: float | None
    outcome_r: float | None
    reason: str | None = None


@dataclass(frozen=True)
class PerformanceStats:
    signals: int
    closed: int
    wins: int
    losses: int
    open: int
    invalid: int
    win_rate_percent: float | None
    total_r: float
    profit_factor: float | None


@dataclass(frozen=True)
class BacktestResult:
    candles_received: int
    closed_candles: int
    valid_candles: int
    sl_mode: str
    all_signals: tuple[SignalTrade, ...]
    traded_signals: tuple[SignalTrade, ...]
    all_stats: PerformanceStats
    traded_stats: PerformanceStats
    qualifies: bool


def _validate_candles(candles: Iterable[Candle]) -> list[Candle]:
    rows = list(candles)
    previous_open = None
    for row in rows:
        values = (row.open, row.high, row.low, row.close)
        if not all(isfinite(float(v)) for v in values):
            raise ValueError("candle OHLC prices must be finite")
        if row.low > row.high or row.low > min(row.open, row.close) or row.high < max(row.open, row.close):
            raise ValueError("invalid OHLC relationship")
        if row.close_time < row.open_time:
            raise ValueError("close_time must be >= open_time")
        if previous_open is not None and row.open_time <= previous_open:
            raise ValueError("candles must be strictly chronological")
        previous_open = row.open_time
    return rows


def qualifies_by_win_rate(stats: PerformanceStats, threshold_percent: float = 40.0) -> bool:
    """A symbol qualifies only when closed-trade win rate is strictly above threshold."""
    if not isfinite(float(threshold_percent)):
        raise ValueError("win-rate threshold must be finite")
    return stats.win_rate_percent is not None and stats.win_rate_percent > threshold_percent


def _stats(items: Iterable[SignalTrade]) -> PerformanceStats:
    rows = list(items)
    wins = sum(x.outcome == "win" for x in rows)
    losses = sum(x.outcome == "loss" for x in rows)
    opens = sum(x.outcome == "open" for x in rows)
    invalid = sum(x.outcome == "invalid" for x in rows)
    closed = wins + losses
    total_r = float(2 * wins - losses)
    pf = (2.0 * wins / losses) if losses else (float("inf") if wins else None)
    return PerformanceStats(
        signals=len(rows),
        closed=closed,
        wins=wins,
        losses=losses,
        open=opens,
        invalid=invalid,
        win_rate_percent=(100.0 * wins / closed) if closed else None,
        total_r=total_r,
        profit_factor=pf,
    )


def _resolve_outcome(
    candles: list[Candle], side: Side, entry_index: int, stop: float, target: float,
    last_closed_index: int | None = None,
) -> tuple[Outcome, int | None, float | None, float | None]:
    """Resolve from entry_index + 1, using only fully closed outcome candles."""
    final_index = len(candles) - 1 if last_closed_index is None else min(last_closed_index, len(candles) - 1)
    for index in range(entry_index + 1, final_index + 1):
        candle = candles[index]
        if side == "buy":
            stop_hit = candle.low <= stop
            target_hit = candle.high >= target
        else:
            stop_hit = candle.high >= stop
            target_hit = candle.low <= target
        if stop_hit:  # stop-first tie break is intentional
            return "loss", index, stop, -1.0
        if target_hit:
            return "win", index, target, 2.0
    return "open", None, None, None


def backtest_candles(
    candles: Iterable[Candle],
    *,
    sl_mode: str = "signal_candle",
    as_of_time_ms: int | None = None,
    atr_period: int = 10,
    supertrend_multiplier: float = 3.0,
    risk_reward: float = 2.0,
    win_rate_threshold_percent: float = 40.0,
) -> BacktestResult:
    """Generate signals and simulate both all-signal and non-overlapping trades.

    If as_of_time_ms is supplied, indicators use only candles closed by that
    time. The next candle may still be forming: its Open is a valid entry price,
    but its High/Low/Close are never used for indicators or outcome resolution.
    """
    if sl_mode not in SL_MODES:
        raise ValueError(f"sl_mode must be one of {SL_MODES}")
    if not isfinite(float(win_rate_threshold_percent)):
        raise ValueError("win-rate threshold must be finite")
    source = _validate_candles(candles)
    if as_of_time_ms is None:
        last_closed_index = len(source) - 1
    else:
        closed_positions = [i for i, candle in enumerate(source) if candle.close_time <= as_of_time_ms]
        last_closed_index = max(closed_positions) if closed_positions else -1
        if any(source[i].close_time <= as_of_time_ms for i in range(last_closed_index + 1, len(source))):
            raise ValueError("closed candles must form a chronological prefix")
    closed = source[: last_closed_index + 1]
    n = len(closed)
    if n == 0:
        empty = _stats([])
        return BacktestResult(len(source), 0, 0, sl_mode, (), (), empty, empty, False)

    highs = [c.high for c in closed]
    lows = [c.low for c in closed]
    closes = [c.close for c in closed]
    ema_fast, ema_slow = calculate_ema20_ema50(closes)
    atr_values = calculate_atr(highs, lows, closes, atr_period)
    st = calculate_supertrend(highs, lows, closes, atr_period, supertrend_multiplier)
    # Match the MT5 report's warm-up boundary: max(stFirst + 1, EMA slow + 2).
    # The last fully closed candle may signal if the next candle is already
    # present: its open is known even when that entry candle is still forming.
    # The final source row is the next-open entry candidate when incomplete.
    signal_start = max(atr_period + 2, SLOW_EMA_PERIOD + 2)
    last_signal_index = min(last_closed_index, len(source) - 2)
    valid_count = max(0, last_signal_index - signal_start + 1)

    candidates: list[SignalTrade] = []
    for i in range(signal_start, last_signal_index + 1):
        if atr_values[i] is None or atr_values[i] <= 0:
            continue
        if ema_fast[i] == 0 or ema_slow[i] == 0:
            continue
        point = st[i]
        if not point.flipped or point.trend is None or point.value is None:
            continue
        side: Side | None = None
        if point.trend == "bullish" and ema_fast[i] > ema_slow[i]:
            side = "buy"
        elif point.trend == "bearish" and ema_fast[i] < ema_slow[i]:
            side = "sell"
        if side is None:
            continue

        entry_index = i + 1
        entry_price = source[entry_index].open
        try:
            stop = calculate_stop_loss(
                side, sl_mode, signal_low=closed[i].low,
                signal_high=closed[i].high, supertrend_level=point.value,
            )
            target = calculate_take_profit(side, entry_price, stop, risk_reward)
        except ValueError as exc:
            candidates.append(SignalTrade(
                signal_index=i, entry_index=entry_index, side=side,
                signal_time=closed[i].close_time, entry_time=source[entry_index].open_time,
                entry_price=entry_price, stop_loss=None, take_profit=None,
                sl_mode=sl_mode, status="invalid_risk", outcome="invalid",
                exit_index=None, exit_price=None, outcome_r=None, reason=str(exc),
            ))
            continue

        outcome, exit_index, exit_price, outcome_r = _resolve_outcome(
            source, side, entry_index, stop, target, last_closed_index
        )
        candidates.append(SignalTrade(
            signal_index=i, entry_index=entry_index, side=side,
            signal_time=closed[i].close_time, entry_time=source[entry_index].open_time,
            entry_price=entry_price, stop_loss=stop, take_profit=target,
            sl_mode=sl_mode, status="skipped_busy", outcome=outcome,
            exit_index=exit_index, exit_price=exit_price, outcome_r=outcome_r,
        ))

    # Determine traded subset chronologically. All signals retain their
    # independently simulated outcome; overlapping ones are excluded only
    # from Traded Signals statistics.
    finalized: list[SignalTrade] = []
    traded: list[SignalTrade] = []
    busy_until = -1
    for item in candidates:
        if item.outcome == "invalid":
            finalized.append(item)
            continue
        if item.entry_index <= busy_until:
            skipped = SignalTrade(**{**item.__dict__, "status": "skipped_busy"})
            finalized.append(skipped)
            continue
        selected = SignalTrade(**{**item.__dict__, "status": "traded"})
        finalized.append(selected)
        traded.append(selected)
        # An unresolved trade blocks every later signal, including a signal
        # whose entry would be the current forming candle Open.
        busy_until = item.exit_index if item.exit_index is not None else len(source)

    all_stats = _stats(finalized)
    traded_stats = _stats(traded)
    qualifies = qualifies_by_win_rate(traded_stats, win_rate_threshold_percent)
    return BacktestResult(
        candles_received=len(source),
        closed_candles=n,
        valid_candles=valid_count,
        sl_mode=sl_mode,
        all_signals=tuple(finalized),
        traded_signals=tuple(traded),
        all_stats=all_stats,
        traded_stats=traded_stats,
        qualifies=qualifies,
    )
