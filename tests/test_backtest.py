import unittest

from unittest.mock import patch

from meverd_scanner.backtest import (
    Candle, SignalTrade, _resolve_outcome, _stats, backtest_candles,
    qualifies_by_win_rate,
)
from meverd_scanner.indicators.supertrend import SuperTrendPoint


def candle(i, o, h, l, c, close_time=None):
    return Candle(i * 1000, close_time if close_time is not None else i * 1000 + 999, o, h, l, c)


class TestOutcomeResolution(unittest.TestCase):
    def test_entry_candle_is_not_checked(self):
        rows = [
            candle(0, 100, 101, 99, 100),
            candle(1, 100, 120, 80, 100),  # entry candle; must be ignored
            candle(2, 100, 101, 99, 100),  # neither target nor stop
        ]
        outcome, exit_index, _, _ = _resolve_outcome(rows, "buy", 1, 95, 110)
        self.assertEqual(outcome, "open")
        self.assertIsNone(exit_index)

    def test_stop_first_when_both_hit(self):
        rows = [candle(0, 100, 101, 99, 100), candle(1, 100, 101, 99, 100),
                candle(2, 100, 112, 94, 100)]
        self.assertEqual(_resolve_outcome(rows, "buy", 1, 95, 110),
                         ("loss", 2, 95, -1.0))

    def test_target_only(self):
        rows = [candle(0, 100, 101, 99, 100), candle(1, 100, 101, 99, 100),
                candle(2, 100, 111, 99, 108)]
        self.assertEqual(_resolve_outcome(rows, "buy", 1, 95, 110),
                         ("win", 2, 110, 2.0))

    def test_sell_stop_and_target(self):
        rows = [candle(0, 100, 101, 99, 100), candle(1, 100, 101, 99, 100),
                candle(2, 100, 106, 88, 95)]
        self.assertEqual(_resolve_outcome(rows, "sell", 1, 105, 90),
                         ("loss", 2, 105, -1.0))


class TestStatistics(unittest.TestCase):
    def test_40_percent_boundary(self):
        rows = []
        for i, outcome in enumerate(["win", "loss", "loss", "loss", "loss"]):
            rows.append(SignalTrade(i, i + 1, "buy", i, i + 1, 100, 95, 110,
                                    "signal_candle", "traded", outcome, None, None, None))
        stats = _stats(rows)
        self.assertEqual(stats.win_rate_percent, 20.0)
        self.assertEqual(stats.total_r, -2.0)
        self.assertEqual(stats.profit_factor, 0.5)

    def test_qualification_requires_strictly_more_than_40_percent(self):
        exactly_40 = _stats([
            SignalTrade(i, i + 1, "buy", i, i + 1, 100, 95, 110,
                        "signal_candle", "traded", outcome, None, None, None)
            for i, outcome in enumerate(["win", "win", "loss", "loss", "loss"])
        ])
        above_40 = _stats([
            SignalTrade(i, i + 1, "buy", i, i + 1, 100, 95, 110,
                        "signal_candle", "traded", outcome, None, None, None)
            for i, outcome in enumerate(["win", "win", "win", "loss", "loss"])
        ])
        self.assertFalse(qualifies_by_win_rate(exactly_40))
        self.assertTrue(qualifies_by_win_rate(above_40))

    def test_open_excluded_from_win_rate(self):
        rows = [
            SignalTrade(0, 1, "buy", 0, 1, 100, 95, 110, "signal_candle",
                        "traded", "win", 3, 110, 2.0),
            SignalTrade(1, 2, "buy", 1, 2, 100, 95, 110, "signal_candle",
                        "traded", "open", None, None, None),
        ]
        stats = _stats(rows)
        self.assertEqual(stats.win_rate_percent, 100.0)
        self.assertEqual(stats.open, 1)


class TestBacktestInput(unittest.TestCase):
    def test_in_progress_candle_is_filtered(self):
        rows = [candle(i, 100, 102, 98, 101) for i in range(60)]
        result = backtest_candles(rows, as_of_time_ms=58 * 1000 + 999)
        self.assertEqual(result.candles_received, 60)
        self.assertEqual(result.closed_candles, 59)
        self.assertEqual(result.valid_candles, 7)

    def test_one_trade_at_a_time_keeps_overlapping_signal_in_all_population(self):
        rows = [candle(i, 100, 102, 98, 100) for i in range(60)]
        rows[52] = candle(52, 100, 105, 95, 103)
        rows[53] = candle(53, 100, 106, 94, 99)
        rows[54] = candle(54, 100, 111, 99, 108)
        points = [SuperTrendPoint(None, None, None, None, False) for _ in rows]
        points[52] = SuperTrendPoint(98, "bullish", 98, 102, True)
        points[53] = SuperTrendPoint(102, "bearish", 98, 102, True)
        fast = [1] * len(rows)
        slow = [2] * len(rows)
        fast[52], slow[52] = 2, 1
        with patch("meverd_scanner.backtest.calculate_supertrend", return_value=points), \
             patch("meverd_scanner.backtest.calculate_ema20_ema50", return_value=(fast, slow)):
            result = backtest_candles(rows, sl_mode="signal_candle")
        self.assertEqual(len(result.all_signals), 2)
        self.assertEqual(len(result.traded_signals), 1)
        self.assertEqual(result.all_signals[0].status, "traded")
        self.assertEqual(result.all_signals[1].status, "skipped_busy")
        self.assertEqual(result.traded_signals[0].outcome, "win")

    def test_unresolved_trade_blocks_all_later_signals(self):
        rows = [candle(i, 100, 102, 98, 100) for i in range(60)]
        points = [SuperTrendPoint(None, None, None, None, False) for _ in rows]
        points[52] = SuperTrendPoint(98, "bullish", 98, 102, True)
        rows[52] = candle(52, 100, 105, 90, 103)  # keep later bars from hitting this trade's SL
        points[57] = SuperTrendPoint(102, "bearish", 98, 102, True)
        fast = [1] * len(rows)
        slow = [2] * len(rows)
        fast[52], slow[52] = 2, 1
        with patch("meverd_scanner.backtest.calculate_supertrend", return_value=points), \
             patch("meverd_scanner.backtest.calculate_ema20_ema50", return_value=(fast, slow)):
            result = backtest_candles(rows)
        self.assertEqual(len(result.all_signals), 2)
        self.assertEqual(len(result.traded_signals), 1)
        self.assertEqual(result.all_signals[0].outcome, "open")
        self.assertEqual(result.all_signals[1].status, "skipped_busy")

    def test_latest_closed_signal_can_enter_at_forming_candle_open_only(self):
        rows = [candle(i, 100, 102, 98, 100) for i in range(60)]
        rows[58] = candle(58, 100, 105, 95, 103)
        rows[59] = candle(59, 100, 150, 50, 100, close_time=60_999)
        points = [SuperTrendPoint(None, None, None, None, False) for _ in range(59)]
        points[58] = SuperTrendPoint(98, "bullish", 98, 102, True)
        fast = [2] * 59
        slow = [1] * 59
        with patch("meverd_scanner.backtest.calculate_supertrend", return_value=points), \
             patch("meverd_scanner.backtest.calculate_ema20_ema50", return_value=(fast, slow)):
            result = backtest_candles(rows, sl_mode="signal_candle", as_of_time_ms=58_999)
        self.assertEqual(result.candles_received, 60)
        self.assertEqual(result.closed_candles, 59)
        self.assertEqual(len(result.all_signals), 1)
        trade = result.all_signals[0]
        self.assertEqual(trade.signal_index, 58)
        self.assertEqual(trade.entry_index, 59)
        self.assertEqual(trade.entry_price, 100)
        self.assertEqual(trade.outcome, "open")

    def test_zero_atr_does_not_generate_signal(self):
        rows = [candle(i, 100, 100, 100, 100) for i in range(60)]
        points = [SuperTrendPoint(None, None, None, None, False) for _ in rows]
        points[52] = SuperTrendPoint(100, "bullish", 100, 100, True)
        fast = [2] * len(rows)
        slow = [1] * len(rows)
        with patch("meverd_scanner.backtest.calculate_supertrend", return_value=points), \
             patch("meverd_scanner.backtest.calculate_ema20_ema50", return_value=(fast, slow)):
            result = backtest_candles(rows)
        self.assertEqual(result.all_signals, ())

    def test_equal_ema_values_do_not_pass_signal_filter(self):
        rows = [candle(i, 100, 102, 98, 100) for i in range(60)]
        points = [SuperTrendPoint(None, None, None, None, False) for _ in rows]
        points[52] = SuperTrendPoint(98, "bullish", 98, 102, True)
        equal = [1] * len(rows)
        with patch("meverd_scanner.backtest.calculate_supertrend", return_value=points), \
             patch("meverd_scanner.backtest.calculate_ema20_ema50", return_value=(equal, equal)):
            result = backtest_candles(rows)
        self.assertEqual(result.all_signals, ())

    def test_mt5_ema_warmup_boundary_controls_valid_candle_count(self):
        rows = [candle(i, 100, 102, 98, 101) for i in range(60)]
        result = backtest_candles(rows)
        # signal_start=max(ATR10+2, EMA50+2)=52; signal bars 52..58.
        self.assertEqual(result.valid_candles, 7)

    def test_invalid_sl_mode(self):
        with self.assertRaises(ValueError):
            backtest_candles([], sl_mode="other")


if __name__ == "__main__":
    unittest.main()
