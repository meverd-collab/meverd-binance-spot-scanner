"""MEVERD Binance Spot Scanner core package."""

from .backtest import (
    BacktestResult,
    Candle,
    PerformanceStats,
    SignalTrade,
    backtest_candles,
    qualifies_by_win_rate,
)

__all__ = [
    "BacktestResult",
    "Candle",
    "PerformanceStats",
    "SignalTrade",
    "backtest_candles",
    "qualifies_by_win_rate",
]
