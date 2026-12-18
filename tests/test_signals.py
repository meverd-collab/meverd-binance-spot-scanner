import unittest

from meverd_scanner.signals import calculate_stop_loss, calculate_take_profit


class TestStopLossModes(unittest.TestCase):
    def test_signal_candle_mode_buy_and_sell(self):
        self.assertEqual(calculate_stop_loss("buy", "signal_candle", signal_low=95, signal_high=105, supertrend_level=97), 95)
        self.assertEqual(calculate_stop_loss("sell", "signal_candle", signal_low=95, signal_high=105, supertrend_level=107), 105)

    def test_supertrend_level_mode(self):
        self.assertEqual(calculate_stop_loss("buy", "supertrend_level_entry", signal_low=95, signal_high=105, supertrend_level=97), 97)
        self.assertEqual(calculate_stop_loss("sell", "supertrend_level_entry", signal_low=95, signal_high=105, supertrend_level=107), 107)

    def test_take_profit_uses_two_r(self):
        self.assertEqual(calculate_take_profit("buy", 100, 95), 110)
        self.assertEqual(calculate_take_profit("sell", 100, 105), 90)

    def test_invalid_risk_rejected(self):
        with self.assertRaises(ValueError):
            calculate_take_profit("buy", 100, 100)
        with self.assertRaises(ValueError):
            calculate_stop_loss("hold", "signal_candle", signal_low=1, signal_high=2, supertrend_level=1.5)


if __name__ == "__main__":
    unittest.main()
