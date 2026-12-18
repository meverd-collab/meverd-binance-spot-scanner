"""Signal risk calculations with selectable stop-loss mode."""
from __future__ import annotations

from math import isfinite

SL_MODES = ("supertrend_level_entry", "signal_candle")


def calculate_stop_loss(
    side: str,
    mode: str,
    *,
    signal_low: float,
    signal_high: float,
    supertrend_level: float,
) -> float:
    """Return SL from the chosen mode.

    supertrend_level is the SuperTrend line on the *closed signal candle*.
    It is carried forward to the next candle's open entry to avoid look-ahead.
    """
    normalized_side = side.strip().lower()
    if normalized_side not in ("buy", "sell"):
        raise ValueError("side must be 'buy' or 'sell'")
    if mode not in SL_MODES:
        raise ValueError(f"mode must be one of {SL_MODES}")
    values = (float(signal_low), float(signal_high), float(supertrend_level))
    if not all(isfinite(v) for v in values):
        raise ValueError("stop-loss inputs must be finite")
    low, high, st = values
    if low > high:
        raise ValueError("signal_low must be <= signal_high")
    if mode == "supertrend_level_entry":
        return st
    return low if normalized_side == "buy" else high


def calculate_take_profit(side: str, entry: float, stop_loss: float, risk_reward: float = 2.0) -> float:
    """Calculate a 1:R take-profit; reject invalid/non-positive risk."""
    normalized_side = side.strip().lower()
    entry = float(entry)
    stop_loss = float(stop_loss)
    risk_reward = float(risk_reward)
    if normalized_side not in ("buy", "sell"):
        raise ValueError("side must be 'buy' or 'sell'")
    if not all(isfinite(v) for v in (entry, stop_loss, risk_reward)) or risk_reward <= 0:
        raise ValueError("entry, stop_loss and risk_reward must be finite; risk_reward > 0")
    risk = entry - stop_loss if normalized_side == "buy" else stop_loss - entry
    if risk <= 0:
        raise ValueError("stop loss is on the wrong side of entry or risk is zero")
    return entry + risk_reward * risk if normalized_side == "buy" else entry - risk_reward * risk
