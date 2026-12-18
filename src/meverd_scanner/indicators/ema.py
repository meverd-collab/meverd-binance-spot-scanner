"""EMA calculations matching the reference MT5 scanner's initialization.

The reference seeds each EMA with the first close (not an SMA seed):
    ema[0] = close[0]
    alpha = 2 / (period + 1)
    ema[i] = alpha * close[i] + (1 - alpha) * ema[i - 1]

The approved scanner periods are EMA20 and EMA50. This module is offline
and has no exchange/API dependencies.
"""

from __future__ import annotations

from collections.abc import Iterable
from math import isfinite

FAST_EMA_PERIOD = 20
SLOW_EMA_PERIOD = 50


def calculate_ema(closes: Iterable[float], period: int) -> list[float]:
    """Return the full EMA series using the MT5 reference's first-close seed.

    Raises:
        ValueError: if period is not positive, or a close is non-finite.
    """
    if isinstance(period, bool) or not isinstance(period, int) or period <= 0:
        raise ValueError("period must be a positive integer")

    values = [float(value) for value in closes]
    if not values:
        return []

    if not all(isfinite(value) for value in values):
        raise ValueError("all closing prices must be finite numbers")

    alpha = 2.0 / (period + 1.0)
    result = [values[0]]

    for close in values[1:]:
        previous = result[-1]
        result.append((alpha * close) + ((1.0 - alpha) * previous))

    return result


def calculate_ema20_ema50(closes: Iterable[float]) -> tuple[list[float], list[float]]:
    """Return (EMA20, EMA50), both calculated from the same close series."""
    values = list(closes)
    return (
        calculate_ema(values, FAST_EMA_PERIOD),
        calculate_ema(values, SLOW_EMA_PERIOD),
    )
