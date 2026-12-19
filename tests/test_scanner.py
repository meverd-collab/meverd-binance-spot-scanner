import tempfile
import unittest
from pathlib import Path

from meverd_scanner.scanner import load_base_assets, scan_universe
from meverd_scanner.backtest import Candle


class FakeClient:
    def __init__(self):
        self.kline_calls = []

    def exchange_info(self):
        return {"symbols": [{
            "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
            "status": "TRADING", "isSpotTradingAllowed": True,
        }]}

    def klines(self, symbol, limit=1000, interval="4h"):
        self.kline_calls.append((symbol, limit, interval))
        return [
            Candle(i * 86_400_000, i * 86_400_000 + 86_399_999,
                   100, 102, 98, 101)
            for i in range(60)
        ]


class TestScanner(unittest.TestCase):
    def test_load_base_assets_enforces_count_and_uniqueness(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "symbols.txt"
            path.write_text("# comment\nBTC\nETH\n", encoding="utf-8")
            self.assertEqual(load_base_assets(path, expected_count=2), ["BTC", "ETH"])
            path.write_text("BTC\nBTC\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_base_assets(path, expected_count=2)

    def test_repository_symbol_file_has_all_606_inputs(self):
        source = Path(__file__).resolve().parents[1] / "data" / "input" / "symbols_607.txt"
        self.assertEqual(len(load_base_assets(source, expected_count=606)), 606)

    def test_exchange_info_failure_still_preserves_every_input(self):
        class BrokenClient:
            def exchange_info(self):
                raise RuntimeError("offline")
        result = scan_universe(
            ["BTC", "ETH", "SOL", "BTC/USDT"], client=BrokenClient(),
            sl_mode="signal_candle", as_of_time_ms=1_000,
        )
        self.assertEqual(len(result["mapping"]), 4)
        self.assertEqual(len(result["all_symbol_stats"]), 4)
        self.assertEqual(result["api_error_count"], 1)
        self.assertTrue(all(
            row["mapping_status"] == "EXCHANGE_INFO_ERROR"
            for row in result["all_symbol_stats"][:3]
        ))
        invalid_row = result["all_symbol_stats"][3]
        self.assertEqual(invalid_row["mapping_status"], "INVALID_INPUT_FORMAT")
        self.assertEqual(invalid_row["symbol"], "INVALID_INPUT")
        self.assertEqual(invalid_row["normalized_base_asset"], "BTC/USDT")

    def test_default_risk_mode_and_signal_direction(self):
        class BrokenClient:
            def exchange_info(self):
                raise RuntimeError("offline")
        result = scan_universe(["BTC"], client=BrokenClient(), as_of_time_ms=1_000)
        self.assertEqual(result["sl_mode"], "supertrend_level_entry")
        self.assertEqual(result["signal_direction"], "BOTH")
        with self.assertRaises(ValueError):
            scan_universe(["BTC"], client=BrokenClient(), signal_direction="LONG", as_of_time_ms=1_000)

    def test_scan_retains_ineligible_mapping_and_scans_eligible_symbol(self):
        client = FakeClient()
        result = scan_universe(
            ["BTC", "MISSING"], client=client, sl_mode="signal_candle",
            as_of_time_ms=60 * 86_400_000, request_interval_seconds=0,
        )
        self.assertEqual(result["input_count"], 2)
        self.assertEqual(result["eligible_count"], 1)
        self.assertEqual(result["scanned_count"], 1)
        self.assertEqual(len(result["mapping"]), 2)
        self.assertEqual(len(result["all_symbol_stats"]), 2)
        self.assertEqual(client.kline_calls, [("BTCUSDT", 6000, "4h")])
        self.assertEqual(result["all_symbol_stats"][0]["valid_candles"], 7)
        self.assertEqual(result["all_symbol_stats"][0]["data_status"], "SHORT_HISTORY")
        self.assertEqual(result["all_symbol_stats"][1]["scan_status"], "NOT_ELIGIBLE")

    def test_candle_limit_is_restricted_to_200_through_6000(self):
        client = FakeClient()
        for invalid in (199, 6001):
            with self.assertRaises(ValueError):
                scan_universe(["BTC"], client=client, candle_limit=invalid, request_interval_seconds=0)
        result = scan_universe(["BTC"], client=client, candle_limit=200, request_interval_seconds=0)
        self.assertEqual(client.kline_calls[-1], ("BTCUSDT", 200, "4h"))
        self.assertEqual(result["candle_limit"], 200)
        self.assertEqual(result["timeframe"], "4h")
        with self.assertRaises(ValueError):
            scan_universe(["BTC"], client=client, timeframe="5m", request_interval_seconds=0)
        scan_universe(["BTC"], client=client, candle_limit=6000, timeframe="4h", request_interval_seconds=0)
        self.assertEqual(client.kline_calls[-1], ("BTCUSDT", 6000, "4h"))


if __name__ == "__main__":
    unittest.main()
