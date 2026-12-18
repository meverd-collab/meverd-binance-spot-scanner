import unittest

from meverd_scanner.indicators.atr import calculate_atr, calculate_true_range


class TestATR(unittest.TestCase):
    def test_true_range_matches_reference_formula(self):
        highs = [11, 14, 13]
        lows = [9, 10, 11]
        closes = [10, 12, 12]
        self.assertEqual(calculate_true_range(highs, lows, closes), [0.0, 4.0, 2.0])

    def test_atr_is_simple_average_not_wilder(self):
        highs = [11, 14, 13, 16]
        lows = [9, 10, 11, 12]
        closes = [10, 12, 12, 15]
        atr = calculate_atr(highs, lows, closes, period=2)
        self.assertEqual(atr[0], None)
        self.assertAlmostEqual(atr[1], 2.0)
        self.assertAlmostEqual(atr[2], 3.0)
        self.assertAlmostEqual(atr[3], 3.5)

    def test_empty_and_insufficient_history(self):
        self.assertEqual(calculate_atr([], [], [], 10), [])
        self.assertEqual(calculate_atr([2], [1], [1.5], 10), [None])

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            calculate_atr([2], [1, 0], [1], 10)
        with self.assertRaises(ValueError):
            calculate_atr([2], [1], [1], 0)


if __name__ == "__main__":
    unittest.main()
