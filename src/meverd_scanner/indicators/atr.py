"""MT5-reference True Range and simple-moving-average ATR calculations."""
from __future__ import annotations

from collections.abc import Sequence
from math import isfinite


def calculate_true_range(
    highs: Sequence[float], lows: Sequence[float], closes: Sequence[float]
) -> list[float]:
    """Calculate source-compatible TR; the first chronological candle has TR=0."""
    if not (len(highs) == len(lows) == len(closes)):
        raise ValueError("highs, lows, and closes must have equal lengths")
    h = [float(v) for v in highs]
    l = [float(v) for v in lows]
    c = [float(v) for v in closes]
    if not all(isfinite(v) for series in (h, l, c) for v in series):
        raise ValueError("OHLC values must be finite")
    if any(low > high for high, low in zip(h, l)):
        raise ValueError("each low must be <= its high")
    if not h:
        return []
    result = [0.0]
    for i in range(1, len(h)):
        result.append(max(h[i], c[i - 1]) - min(l[i], c[i - 1]))
    return result


def calculate_atr(
    highs: Sequence[float],
    lows: Sequence[float],
    closes: Sequence[float],
    period: int = 10,
) -> list[float | None]:
    """Return SMA(TR, period); None until a full period of TR values exists.

    The first TR is zero, matching the recovered MT5 source. No Wilder
    smoothing is used.
    """
    if isinstance(period, bool) or not isinstance(period, int) or period <= 0:
        raise ValueError("period must be a positive integer")
    tr = calculate_true_range(highs, lows, closes)
    out: list[float | None] = [None] * len(tr)
    # The MT5 source first emits ATR at index `period` because its rolling
    # sum contains TR[1] through TR[period]; TR[0] is the initial zero.
    for i in range(period, len(tr)):
        out[i] = sum(tr[i - period + 1 : i + 1]) / period
    return out
