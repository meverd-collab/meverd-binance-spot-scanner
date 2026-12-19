import unittest
from pathlib import Path

from meverd_scanner.cli import resolve_symbol_source
from meverd_scanner.scanner import load_base_assets


class TestSelectableSymbolLists(unittest.TestCase):
    def test_tabdil_list_keeps_original_file_and_count(self):
        path, expected = resolve_symbol_source("Tabdil List")
        self.assertEqual(path, "data/input/symbols_607.txt")
        self.assertEqual(expected, 606)
        assets = load_base_assets(path, expected_count=expected)
        self.assertEqual(len(assets), 606)

    def test_kifpool_is_a_separate_542_asset_list(self):
        path, expected = resolve_symbol_source("Kifpool")
        self.assertEqual(path, "data/input/kifpool_symbols.txt")
        self.assertEqual(expected, 542)
        assets = load_base_assets(path, expected_count=expected)
        self.assertEqual(len(assets), 542)
        self.assertEqual(len(set(assets)), 542)

    def test_unknown_list_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve_symbol_source("Unknown")

    def test_both_list_files_are_distinct(self):
        tabdil, _ = resolve_symbol_source("Tabdil List")
        kifpool, _ = resolve_symbol_source("Kifpool")
        self.assertNotEqual(Path(tabdil).resolve(), Path(kifpool).resolve())


if __name__ == "__main__":
    unittest.main()
