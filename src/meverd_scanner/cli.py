"""Command-line entry point; live public API access requires explicit YES."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from .exchange.binance import BinancePublicClient
from .report import write_excel_report
from .scanner import load_base_assets, scan_universe

# Keep the original Tabdil file untouched. Kifpool is a separate snapshot
# exported from the Binance Validator's active Spot/USDT inventory.
SYMBOL_SOURCES = {
    "Tabdil List": ("data/input/symbols_607.txt", 606),
    "Kifpool": ("data/input/kifpool_symbols.txt", 542),
}


def resolve_symbol_source(name: str) -> tuple[str, int]:
    """Return the input path and expected ticker count for a named list."""
    try:
        return SYMBOL_SOURCES[name]
    except KeyError as exc:
        raise ValueError(
            f"Unknown symbol list {name!r}; choose one of: {', '.join(SYMBOL_SOURCES)}"
        ) from exc


def main() -> int:
    parser = argparse.ArgumentParser(description="MEVERD read-only Binance Spot scanner")
    parser.add_argument(
        "--symbol-list",
        choices=tuple(SYMBOL_SOURCES),
        default="Tabdil List",
        help="Symbol universe to scan (default: Tabdil List)",
    )
    parser.add_argument("--sl-mode", choices=("supertrend_level_entry", "signal_candle"), default="supertrend_level_entry")
    parser.add_argument("--signal-direction", choices=("BUY", "SELL", "BOTH"), default="BOTH")
    parser.add_argument("--candle-limit", type=int, default=6000, help="Candles per symbol (200-6000; default: 6000)")
    parser.add_argument("--timeframe", choices=("1h", "2h", "4h", "6h", "8h", "12h", "1d"), default="4h", help="Binance Spot candle interval (default: 4h)")
    parser.add_argument("--confirm-live-scan", choices=("YES", "NO"), default="NO")
    parser.add_argument("--output-dir", default="reports")
    args = parser.parse_args()

    symbol_path, expected_count = resolve_symbol_source(args.symbol_list)

    if args.confirm_live_scan != "YES":
        print(
            f"Selected symbol list: {args.symbol_list} "
            f"({symbol_path}; expected {expected_count} tickers)."
        )
        if not 200 <= args.candle_limit <= 6000:
            parser.error("--candle-limit must be between 200 and 6000")
        print(f"Stop-loss mode: {args.sl_mode}; signal direction: {args.signal_direction}; timeframe: {args.timeframe}; candle limit: {args.candle_limit}.")
        print("Live scan was not authorized. No Binance requests were made.")
        return 0

    assets = load_base_assets(symbol_path, expected_count=expected_count)
    client = BinancePublicClient()
    scan = scan_universe(assets, client=client, sl_mode=args.sl_mode, signal_direction=args.signal_direction, candle_limit=args.candle_limit, timeframe=args.timeframe)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = Path(args.output_dir) / f"meverd_binance_spot_scan_{stamp}.xlsx"
    write_excel_report(scan, path)
    print(f"Report created: {path}")
    print(
        f"List={args.symbol_list} Input={scan['input_count']} "
        f"eligible={scan['eligible_count']} scanned={scan['scanned_count']} "
        f"errors={scan['api_error_count']} qualified={scan['qualified_count']} "
        f"recent_signals={scan['recent_signal_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
