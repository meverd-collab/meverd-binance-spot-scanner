"""SuperTrend port following the project's recovered MT5 algorithm spec."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite

from .atr import calculate_atr


@dataclass(frozen=True)
class SuperTrendPoint:
    value: float | None
    trend: str | None
    final_upper: float | None
    final_lower: float | None
    flipped: bool


def calculate_supertrend(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    atr_period: int = 10,
    multiplier: float = 3.0,
) -> list[SuperTrendPoint]:
    """Calculate SuperTrend using the recovered source's band naming/flip rules.

    The source initializes trend bullish at index atr_period + 1 (zero-based).
    Its variable fUp is the lower-price band used in bullish trend; fDn is the
    upper-price band used in bearish trend. Earlier points are unavailable.
    """
    if not (len(highs) == len(lows) == len(closes)):
        raise ValueError("highs, lows, and closes must have equal lengths")
    if isinstance(multiplier, bool) or not isfinite(float(multiplier)) or multiplier <= 0:
        raise ValueError("multiplier must be a positive finite number")

    h = [float(v) for v in highs]
    l = [float(v) for v in lows]
    c = [float(v) for v in closes]
    if not all(isfinite(v) for seq in (h, l, c) for v in seq):
        raise ValueError("OHLC values must be finite")
    if any(lo > hi for hi, lo in zip(h, l)):
        raise ValueError("each low must be <= its high")

    atr = calculate_atr(h, l, c, atr_period)
    n = len(c)
    points = [SuperTrendPoint(None, None, None, None, False) for _ in range(n)]
    start = atr_period + 1
    if n <= start:
        return points

    basic_upper = [None if atr[i] is None else (h[i] + l[i]) / 2.0 - multiplier * atr[i] for i in range(n)]
    basic_lower = [None if atr[i] is None else (h[i] + l[i]) / 2.0 + multiplier * atr[i] for i in range(n)]

    prev_upper = float(basic_upper[start])
    prev_lower = float(basic_lower[start])
    trend = "bullish"
    points[start] = SuperTrendPoint(prev_upper, trend, prev_upper, prev_lower, False)

    for i in range(start + 1, n):
        bu = basic_upper[i]
        bl = basic_lower[i]
        if bu is None or bl is None:
            continue

        # These recurrences and comparisons intentionally preserve the
        # recovered source's upper/lower band naming convention.
        final_upper = max(bu, prev_upper) if c[i - 1] > prev_upper else bu
        final_lower = min(bl, prev_lower) if c[i - 1] < prev_lower else bl

        prior_trend = trend
        if prior_trend == "bearish" and c[i] > prev_lower:
            trend = "bullish"
        elif prior_trend == "bullish" and c[i] < prev_upper:
            trend = "bearish"

        line = final_lower if trend == "bearish" else final_upper
        points[i] = SuperTrendPoint(
            line, trend, final_upper, final_lower, trend != prior_trend
        )
        prev_upper, prev_lower = final_upper, final_lower

    return points
