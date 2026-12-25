from __future__ import annotations

import importlib
import unittest
from unittest.mock import patch

from meverd_scanner import aggregate_multi_exchange as coordinator


class MultiExchangeCoordinatorTests(unittest.TestCase):
    def test_default_cli_is_offline_and_does_not_start_scans(self):
        with patch.object(coordinator, "run_all") as run_all:
            self.assertEqual(coordinator.main([]), 2)
            run_all.assert_not_called()

    def test_run_all_requires_explicit_live_authorization(self):
        with patch.object(coordinator, "_run_binance") as run_binance:
            with self.assertRaises(PermissionError):
                coordinator.run_all("Tabdil List", "supertrend_level_entry", 2000)
            run_binance.assert_not_called()

    def test_all_implemented_spot_adapters_are_configured(self):
        self.assertEqual(
            set(coordinator.ADAPTERS),
            {"Kifpool", "Bit24", "Bitpin", "Nobitex", "OMPFinex", "Tabdeal", "Wallex"},
        )
        self.assertEqual(len(coordinator.ADAPTERS) + 1, 8)  # plus Binance

    def test_selection_runs_only_the_requested_exchanges_in_canonical_order(self):
        self.assertEqual(
            coordinator._normalize_selection(["Wallex", "Binance", "Wallex"]),
            ["Binance", "Wallex"],
        )

    def test_empty_selection_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            coordinator._normalize_selection([])

    def test_unknown_exchange_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown exchange"):
            coordinator._normalize_selection(["NotAnExchange"])

    def test_default_selection_contains_all_eight_exchanges(self):
        self.assertEqual(coordinator._normalize_selection(None), list(coordinator.ALL_EXCHANGES))

    def test_all_configured_adapters_import_without_network_access(self):
        for module, _ in coordinator.ADAPTERS.values():
            with self.subTest(module=module):
                imported = importlib.import_module(module)
                self.assertEqual(imported.ROOT, coordinator.ROOT)


if __name__ == "__main__":
    unittest.main()
