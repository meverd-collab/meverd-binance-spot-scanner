"""Compatibility bridge for reusing exchange adapters with the SuperTrend engine.

The adapter modules from the Ichimoku project expect an analyze_symbol() result
with category rows and signal details. This bridge preserves that reporting
contract while routing every candle through MEVERD's approved SuperTrend
backtest implementation. No Ichimoku calculations are performed here.
"""
from __future__ import annotations

from dataclasses import dataclass\nimport os
from typing import Any

from .backtest import Candle as SuperTrendCandle, backtest_candles

@dataclass(frozen=True)
class Candle:
    open_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    close_time: int = 0


def _stats(items: list[Any]) -> dict[str, Any]:
    wins = sum(x.outcome == "win" for x in items)
    losses = sum(x.outcome == "loss" for x in items)
    opens = sum(x.outcome == "open" for x in items)
    invalid = sum(x.outcome == "invalid" for x in items)
    closed = wins + losses
    return {
        "closed": closed, "wins": wins, "losses": losses, "open": opens,
        "invalid": invalid,
        "win_rate": (100.0 * wins / closed) if closed else None,
        "gross_r": float(2 * wins - losses),
    }


def analyze_symbol(symbol: str, candles: list[Candle], min_wr: float = 40.0,
                   stats_n: int = 100, fresh_bars: int = 2) -> dict[str, Any]:
    """Return adapter-compatible results generated exclusively by SuperTrend."""
    if len(candles) < 2:
        raise ValueError(f"{symbol}: at least one closed candle and one entry reference are required")
    rows = [
        SuperTrendCandle(
            open_time=int(c.open_time), close_time=int(c.close_time),
            open=float(c.open), high=float(c.high), low=float(c.low), close=float(c.close),
        )
        for c in candles
    ]
    # The final candle is the forming daily candle. Its open can be an entry
    # reference, but its OHLC must not enter indicator or outcome calculations.
    as_of = rows[-2].close_time
    sl_mode = os.environ.get("MEVERD_SL_MODE", "supertrend_level_entry")\n    if sl_mode not in ("supertrend_level_entry", "signal_candle"):\n        raise ValueError("MEVERD_SL_MODE must be supertrend_level_entry or signal_candle")\n    result = backtest_candles(rows, sl_mode=sl_mode,
                              as_of_time_ms=as_of, risk_reward=2.0,
                              win_rate_threshold_percent=float(min_wr))
    closed_count = result.closed_candles
    category_rows = []
    signals = []
    for side, direction, category_index in (("buy", "BUY", 0), ("sell", "SELL", 1)):
        all_side = [x for x in result.all_signals if x.side == side]
        traded_side = [x for x in result.traded_signals if x.side == side]
        # Keep the latest N closed outcomes for parity with the existing report.
        all_stats = _stats(all_side[-stats_n:])
        traded_stats = _stats(traded_side[-stats_n:])
        latest = traded_side[-1] if traded_side else None
        latest_obj = None
        if latest:
            bars_ago = max(0, closed_count - 1 - latest.signal_index)
            state = "OPEN" if latest.outcome == "open" else ("TP" if latest.outcome == "win" else "SL")
            latest_obj = {
                "signal_index": latest.signal_index,
                "signal_time": latest.signal_time,
                "bars_ago": bars_ago,
                "entry_time": latest.entry_time,
                "entry": latest.entry_price,
                "stop_loss": latest.stop_loss,
                "take_profit": latest.take_profit,
                "state": state,
                "result": 1 if latest.outcome == "win" else (-1 if latest.outcome == "loss" else 0),
            }
        is_fresh = latest_obj is not None and latest_obj["bars_ago"] <= int(fresh_bars)
        qualified = bool(is_fresh and traded_stats["closed"] > 0
                         and traded_stats["win_rate"] is not None
                         and traded_stats["win_rate"] > float(min_wr))
        category_rows.append({
            "category_index": category_index,
            "category": f"SuperTrend {direction.title()}",
            "short_name": f"ST-{direction}",
            "direction": direction,
            "all_stats": all_stats,
            "traded_stats": traded_stats,
            "latest_traded_signal": latest_obj,
            "qualified": qualified,
        })
        for item in all_side:
            bars_ago = max(0, closed_count - 1 - item.signal_index)
            signals.append({
                "category": f"SuperTrend {direction.title()}",
                "direction": direction,
                "signal_time": item.signal_time,
                "bars_ago": bars_ago,
                "entry_time": item.entry_time,
                "entry": item.entry_price,
                "stop_loss": item.stop_loss,
                "take_profit": item.take_profit,
                "result": 1 if item.outcome == "win" else (-1 if item.outcome == "loss" else 0),
                "traded": item.status == "traded",
                "rr": 2.0,
            })
    qualified_count = sum(x["qualified"] for x in category_rows)
    return {
        "symbol": symbol,
        "data_status": "ANALYZED",
        "closed_bars": closed_count,
        "closed_bars_available": closed_count,
        "closed_bars_used": closed_count,
        "history_capped_at_2000": closed_count >= 2000,
        "current_bar_available": True,
        "total_signal_events": len(signals),
        "qualified_count": qualified_count,
        "categories": category_rows,
        "signals": signals,
        "strategy": "SuperTrend ATR10 x3 + EMA20/EMA50, RR 1:2",
        "sl_mode": sl_mode,
    }
