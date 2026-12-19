import tempfile
import unittest
from pathlib import Path

from openpyxl import load_workbook

from meverd_scanner.report import write_excel_report


class TestExcelReport(unittest.TestCase):
    def test_workbook_contains_seven_sheets_including_buy_sell_stats(self):
        scan = {
            "run_time_utc": "2026-12-18T00:00:00+00:00",
            "recent_cutoff_utc": "2026-12-16T00:00:00+00:00",
            "sl_mode": "supertrend_level_entry",
            "signal_direction": "BOTH",
            "buy_trade_stats": [{"symbol": "BTCUSDT", "wins": 2, "losses": 1}],
            "sell_trade_stats": [{"symbol": "ETHUSDT", "wins": 1, "losses": 2}],
            "candle_limit": 1000,
            "input_count": 607,
            "eligible_count": 1,
            "scanned_count": 1,
            "api_error_count": 0,
            "qualified_count": 0,
            "recent_signal_count": 0,
            "aggregate_stats": {
                "mean_traded_win_rate_pct": None,
                "pooled_traded_win_rate_pct": None,
                "mean_all_win_rate_pct": None,
                "pooled_all_win_rate_pct": None,
                "symbols_with_traded_closed_trades": 0,
                "total_traded_closed_trades": 0,
            },
            "qualified_symbols": [],
            "recent_signals": [],
            "all_symbol_stats": [{"symbol": "BTCUSDT", "valid_candles": 7}],
            "mapping": [{"input_base_asset": "BTC", "candidate_pair": "BTCUSDT"}],
            "methodology": ["Read-only test"],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = write_excel_report(scan, Path(temp) / "report.xlsx")
            workbook = load_workbook(path, read_only=True)
            self.assertEqual(workbook.sheetnames, [
                "Qualified_Symbols", "Recent_Signals", "All_Symbol_Stats",
                "Symbol_Mapping", "Buy_Trade_Stats", "Sell_Trade_Stats", "Run_Summary"
            ])
            self.assertEqual(workbook["All_Symbol_Stats"]["A1"].value, "symbol")
            self.assertEqual(workbook["All_Symbol_Stats"]["B2"].value, 7)
            self.assertEqual(workbook["Buy_Trade_Stats"]["A2"].value, "BTCUSDT")
            self.assertEqual(workbook["Sell_Trade_Stats"]["A2"].value, "ETHUSDT")


if __name__ == "__main__":
    unittest.main()
