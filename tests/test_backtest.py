import unittest

from meverd_scanner.backtest import Candle, _resolve_outcome, _stats, backtest_candles
from meverd_scanner.backtest import SignalTrade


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
        self.assertEqual(stats.total_r, -3.0)
        self.assertEqual(stats.profit_factor, 0.5)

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

    def test_invalid_sl_mode(self):
        with self.assertRaises(ValueError):
            backtest_candles([], sl_mode="other")


if __name__ == "__main__":
    unittest.main()
