from __future__ import annotations

import unittest

from meverd_scanner.supertrend_bridge import Candle, analyze_symbol


class SuperTrendBridgeTests(unittest.TestCase):
    def test_adapter_contract_contains_buy_and_sell_categories(self):
        start = 1_700_000_000_000
        day = 86_400_000
        candles = [
            Candle(start + i * day, 100 + i, 102 + i, 99 + i, 101 + i,
                   1.0, start + (i + 1) * day - 1)
            for i in range(220)
        ]
        result = analyze_symbol("TESTUSDT", candles)
        self.assertEqual(result["data_status"], "ANALYZED")
        self.assertEqual(result["closed_bars"], 219)
        self.assertEqual([x["direction"] for x in result["categories"]], ["BUY", "SELL"])
        self.assertEqual(result["strategy"], "SuperTrend ATR10 x3 + EMA20/EMA50, RR 1:2")

    def test_forming_candle_is_not_counted_as_closed_history(self):
        start = 1_700_000_000_000
        day = 86_400_000
        candles = [
            Candle(start + i * day, 100 + i, 102 + i, 99 + i, 101 + i,
                   1.0, start + (i + 1) * day - 1)
            for i in range(205)
        ]
        # Last row represents the current, still-forming daily candle.
        result = analyze_symbol("TESTUSDT", candles)
        self.assertEqual(result["closed_bars"], 204)


if __name__ == "__main__":
    unittest.main()
