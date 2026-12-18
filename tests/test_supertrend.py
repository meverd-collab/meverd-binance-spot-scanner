import unittest

from meverd_scanner.indicators.supertrend import calculate_supertrend


class TestSuperTrend(unittest.TestCase):
    def test_uninitialized_prefix_and_bullish_initial_state(self):
        highs = [11.0] * 14
        lows = [9.0] * 14
        closes = [10.0] * 14
        result = calculate_supertrend(highs, lows, closes, atr_period=2, multiplier=1.0)
        self.assertTrue(all(p.trend is None for p in result[:3]))
        self.assertEqual(result[3].trend, "bullish")
        self.assertEqual(result[3].value, result[3].final_upper)
        self.assertFalse(result[3].flipped)

    def test_bullish_to_bearish_flip(self):
        highs = [11.0] * 4 + [11.0, 11.0]
        lows = [9.0] * 4 + [9.0, 0.0]
        closes = [10.0] * 5 + [0.5]
        result = calculate_supertrend(highs, lows, closes, atr_period=2, multiplier=1.0)
        self.assertEqual(result[3].trend, "bullish")
        self.assertEqual(result[5].trend, "bearish")
        self.assertEqual(result[5].value, result[5].final_lower)
        self.assertTrue(result[5].flipped)

    def test_bearish_to_bullish_flip(self):
        highs = [11.0] * 6 + [25.0]
        lows = [9.0] * 5 + [0.0, 9.0]
        closes = [10.0] * 5 + [0.5, 20.0]
        result = calculate_supertrend(highs, lows, closes, atr_period=2, multiplier=1.0)
        self.assertEqual(result[5].trend, "bearish")
        self.assertEqual(result[6].trend, "bullish")
        self.assertEqual(result[6].value, result[6].final_upper)
        self.assertTrue(result[6].flipped)

    def test_length_mismatch_and_bad_multiplier(self):
        with self.assertRaises(ValueError):
            calculate_supertrend([1, 2], [0], [1, 1])
        with self.assertRaises(ValueError):
            calculate_supertrend([2], [1], [1], multiplier=0)


if __name__ == "__main__":
    unittest.main()
