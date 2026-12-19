import unittest
from unittest.mock import patch

from meverd_scanner.exchange.binance import BinancePublicClient, map_base_assets, normalize_input_ticker


class TestSymbolMapping(unittest.TestCase):
    def test_normalizes_harmless_input_formatting(self):
        self.assertEqual(normalize_input_ticker("\ufeff btc "), "BTC")
        self.assertEqual(normalize_input_ticker("eth"), "ETH")

    def test_matches_official_base_asset_not_only_constructed_pair(self):
        result = map_base_assets(["ABC"], {"symbols": [
            {"symbol": "ABCBTC", "baseAsset": "ABC", "quoteAsset": "BTC",
             "status": "TRADING", "isSpotTradingAllowed": True},
        ]})
        self.assertEqual(result[0].reason, "USDT_PAIR_NOT_LISTED")
        self.assertEqual(result[0].available_pairs, "ABCBTC")

    def test_reports_quote_only_input(self):
        result = map_base_assets(["USDT"], {"symbols": [
            {"symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": True},
        ]})
        self.assertEqual(result[0].reason, "INPUT_IS_QUOTE_ASSET_ONLY")

    def test_reports_suggestions_without_auto_correcting(self):
        result = map_base_assets(["BTCC"], {"symbols": [
            {"symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": True},
        ]})
        self.assertEqual(result[0].reason, "BASE_ASSET_NOT_FOUND")
        self.assertEqual(result[0].suggested_base_assets, "BTC")
        self.assertFalse(result[0].eligible)

    def test_invalid_input_format_is_explicit(self):
        result = map_base_assets(["BTC/USDT"], {"symbols": []})
        self.assertEqual(result[0].reason, "INVALID_INPUT_FORMAT")
        self.assertEqual(result[0].candidate_pair, "INVALID_INPUT")
        self.assertNotIn("BTC/USDTUSDT", result[0].candidate_pair)

    def test_all_inputs_are_preserved_with_explicit_reasons(self):
        assets = ["BTC", "USDT", "OLD", "NOSPOT", "WRONG", "MISSING"]
        info = {"symbols": [
            {"symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": True},
            {"symbol": "OLDUSDT", "baseAsset": "OLD", "quoteAsset": "USDT",
             "status": "BREAK", "isSpotTradingAllowed": True},
            {"symbol": "NOSPOTUSDT", "baseAsset": "NOSPOT", "quoteAsset": "USDT",
             "status": "TRADING", "isSpotTradingAllowed": False},
            {"symbol": "WRONGUSDT", "baseAsset": "WRONG", "quoteAsset": "BUSD",
             "status": "TRADING", "isSpotTradingAllowed": True},
        ]}
        result = map_base_assets(assets, info)
        self.assertEqual(len(result), len(assets))
        self.assertEqual([x.input_base_asset for x in result], assets)
        self.assertTrue(result[0].eligible)
        self.assertEqual(result[1].reason, "INPUT_IS_QUOTE_ASSET_ONLY")
        self.assertEqual(result[2].reason, "NOT_TRADING")
        self.assertEqual(result[3].reason, "SPOT_TRADING_NOT_ALLOWED")
        self.assertEqual(result[4].reason, "QUOTE_ASSET_NOT_USDT")
        self.assertEqual(result[5].reason, "BASE_ASSET_NOT_FOUND")

    def test_607_inputs_are_never_silently_dropped(self):
        assets = [f"COIN{i}" for i in range(607)]
        result = map_base_assets(assets, {"symbols": []})
        self.assertEqual(len(result), 607)
        self.assertTrue(all(not row.eligible for row in result))


class TestBinanceClient(unittest.TestCase):
    @staticmethod
    def _raw_page(start: int, count: int):
        return [
            [i, "10", "12", "9", "11", "100", i + 86_399_999, "0", 5, "0", "0", "0"]
            for i in range(start, start + count)
        ]

    def test_klines_are_parsed_to_candles(self):
        client = BinancePublicClient()
        raw = [[1000, "10", "12", "9", "11", "100", 1999, "0", 5, "0", "0", "0"]]
        with patch.object(client, "_get_json", return_value=raw):
            candles = client.klines("BTCUSDT", limit=1)
        self.assertEqual(len(candles), 1)
        self.assertEqual(candles[0].open_time, 1000)
        self.assertEqual(candles[0].close_time, 1999)
        self.assertEqual(candles[0].open, 10.0)

    def test_3000_candles_are_fetched_in_three_chronological_pages(self):
        client = BinancePublicClient()
        pages = [
            self._raw_page(5000, 1000),
            self._raw_page(4000, 1000),
            self._raw_page(3000, 1000),
            self._raw_page(2000, 1000),
            self._raw_page(1000, 1000),
            self._raw_page(0, 1000),
        ]
        with patch.object(client, "_get_json", side_effect=pages) as request:
            candles = client.klines("BTCUSDT", limit=6000, interval="4h")

        self.assertEqual(len(candles), 6000)
        self.assertEqual(candles[0].open_time, 0)
        self.assertEqual(candles[-1].open_time, 5999)
        self.assertEqual(request.call_count, 6)
        self.assertEqual([call.args[1]["limit"] for call in request.call_args_list], [1000] * 6)
        self.assertTrue(all(call.args[1]["interval"] == "4h" for call in request.call_args_list))
        self.assertNotIn("endTime", request.call_args_list[0].args[1])
        self.assertEqual(request.call_args_list[1].args[1]["endTime"], 4999)
        self.assertEqual(request.call_args_list[5].args[1]["endTime"], 999)

    def test_kline_limit_cannot_exceed_6000_and_interval_is_validated(self):
        client = BinancePublicClient()
        with self.assertRaises(ValueError):
            client.klines("BTCUSDT", limit=6001)
        with patch.object(client, "_get_json", return_value=[]):
            with self.assertRaises(ValueError):
                client.klines("BTCUSDT", limit=0)
            with self.assertRaises(ValueError):
                client.klines("BTCUSDT", limit=10, interval="5m")


if __name__ == "__main__":
    unittest.main()
