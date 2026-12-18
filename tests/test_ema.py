import unittest

from meverd_scanner.indicators.ema import (
    FAST_EMA_PERIOD,
    SLOW_EMA_PERIOD,
    calculate_ema,
    calculate_ema20_ema50,
)


class TestEMA(unittest.TestCase):
    def test_reference_first_close_seed_and_recursive_formula(self):
        actual = calculate_ema([10.0, 13.0, 16.0], 2)
        expected = [10.0, 12.0, 14.666666666666666]
        for got, want in zip(actual, expected):
            self.assertAlmostEqual(got, want, places=12)

    def test_constant_prices_remain_constant(self):
        self.assertEqual(calculate_ema([7.5] * 60, 20), [7.5] * 60)

    def test_empty_input(self):
        self.assertEqual(calculate_ema([], 20), [])

    def test_invalid_period_rejected(self):
        for period in (0, -1, 1.5, True):
            with self.subTest(period=period):
                with self.assertRaises(ValueError):
                    calculate_ema([1.0, 2.0], period)

    def test_non_finite_close_rejected(self):
        with self.assertRaises(ValueError):
            calculate_ema([1.0, float("nan")], 20)

    def test_approved_pair_is_ema20_and_ema50(self):
        self.assertEqual(FAST_EMA_PERIOD, 20)
        self.assertEqual(SLOW_EMA_PERIOD, 50)
        closes = [float(i) for i in range(1, 101)]
        ema20, ema50 = calculate_ema20_ema50(closes)
        self.assertEqual(len(ema20), len(closes))
        self.assertEqual(len(ema50), len(closes))
        self.assertAlmostEqual(ema20[0], closes[0])
        self.assertAlmostEqual(ema50[0], closes[0])
        self.assertGreater(ema20[-1], ema50[-1])


if __name__ == "__main__":
    unittest.main()
