"""Command-line entry point; live public API access requires explicit YES."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from .exchange.binance import BinancePublicClient
from .report import write_excel_report
from .scanner import load_base_assets, scan_universe


def main() -> int:
    parser = argparse.ArgumentParser(description="MEVERD read-only Binance Spot scanner")
    parser.add_argument("--sl-mode", choices=("supertrend_level_entry", "signal_candle"), required=True)
    parser.add_argument("--confirm-live-scan", choices=("YES", "NO"), default="NO")
    parser.add_argument("--symbols", default="data/input/symbols_607.txt")
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args()

    if args.confirm_live_scan != "YES":
        print("Live scan was not authorized. No Binance requests were made.")
        return 0

    assets = load_base_assets(args.symbols, expected_count=606)
    client = BinancePublicClient()
    scan = scan_universe(assets, client=client, sl_mode=args.sl_mode)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = Path(args.output_dir) / f"meverd_binance_spot_scan_{stamp}.xlsx"
    write_excel_report(scan, path)
    print(f"Report created: {path}")
    print(
        f"Input={scan['input_count']} eligible={scan['eligible_count']} "
        f"scanned={scan['scanned_count']} errors={scan['api_error_count']} "
        f"qualified={scan['qualified_count']} recent_signals={scan['recent_signal_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
