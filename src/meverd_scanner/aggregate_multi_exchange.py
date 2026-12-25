"""Manual coordinator for Binance plus all implemented MEVERD exchange adapters.

All exchanges use the target repository's SuperTrend backtest engine. Each
adapter remains read-only and writes its own workbook; this coordinator creates
one consolidated Excel report and a per-exchange execution/status sheet.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
ADAPTERS = {
    "Kifpool": ("meverd_scanner.exchanges.kifpool_spot", "MEVERD_Kifpool_Spot_Full_Universe_Scan_*.xlsx"),
    "Bit24": ("meverd_scanner.exchanges.bit24_spot", "MEVERD_Bit24_Spot_Full_Universe_Scan_*.xlsx"),
    "Bitpin": ("meverd_scanner.exchanges.bitpin_spot", "MEVERD_Bitpin_Spot_Full_Universe_Scan_*.xlsx"),
    "Nobitex": ("meverd_scanner.exchanges.nobitex_spot", "MEVERD_Nobitex_Spot_Full_Universe_Scan_*.xlsx"),
    "OMPFinex": ("meverd_scanner.exchanges.ompfinex_spot", "MEVERD_OMPFinex_Spot_Full_Universe_Scan_*.xlsx"),
    "Tabdeal": ("meverd_scanner.exchanges.tabdeal_spot", "MEVERD_Tabdeal_Spot_Full_Universe_Scan_*.xlsx"),
    "Wallex": ("meverd_scanner.exchanges.wallex_spot", "MEVERD_Wallex_Spot_Full_Universe_Scan_*.xlsx"),
}
ALL_EXCHANGES = ("Binance", *ADAPTERS.keys())


COLUMNS = [
    "Source_Exchange", "Symbol", "Base_Asset", "Quote_Asset", "Strategy",
    "Category", "Direction", "Traded_Win_Rate_%", "Closed_N", "Wins",
    "Losses", "Open", "Bars_Ago", "Signal_Time_UTC", "Entry",
    "Stop_Loss", "Take_Profit", "State", "Outcome", "SL_Mode",
]
ALIASES = {
    "Symbol": ("Pair", "Bitpin_Symbol", "Bit24_Symbol", "Kifpool_Symbol", "Symbol", "Wallex_Symbol", "Tabdeal_Symbol"),
    "Base_Asset": ("Base_Asset",), "Quote_Asset": ("Quote_Asset",),
    "Category": ("Category",), "Direction": ("Direction",),
    "Traded_Win_Rate_%": ("Traded_Win_Rate_At_Signal_%",),
    "Closed_N": ("Traded_Closed_N",), "Wins": ("Wins",), "Losses": ("Losses",),
    "Open": ("Open",), "Bars_Ago": ("Bars_Ago",), "Signal_Time_UTC": ("Signal_Time_UTC",),
    "Entry": ("Entry",), "Stop_Loss": ("Stop_Loss",), "Take_Profit": ("Take_Profit",),
    "State": ("State",),
}


def _newest_report(pattern: str, before: set[Path]) -> Path | None:
    candidates = [p for p in REPORTS.glob(pattern) if p not in before]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def _read_adapter_report(path: Path, exchange: str, sl_mode: str) -> list[dict[str, Any]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        if "Qualified_Signals" not in wb.sheetnames:
            raise ValueError(f"{path.name} has no Qualified_Signals sheet")
        ws = wb["Qualified_Signals"]
        iterator = ws.iter_rows(values_only=True)
        headers = next(iterator, None)
        if not headers:
            return []
        index = {str(value): i for i, value in enumerate(headers) if value is not None}
        rows = []
        for raw in iterator:
            if not raw or not any(value is not None for value in raw):
                continue
            row = {"Source_Exchange": exchange, "Strategy": "SuperTrend"}
            for output, aliases in ALIASES.items():
                source = next((name for name in aliases if name in index), None)
                row[output] = raw[index[source]] if source else None
            row["Outcome"] = row.get("State")
            row["SL_Mode"] = sl_mode
            rows.append(row)
        return rows
    finally:
        wb.close()


def _read_binance_report(path: Path) -> list[dict[str, Any]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        if "Recent_Signals" not in wb.sheetnames:
            raise ValueError(f"{path.name} has no Recent_Signals sheet")
        stats_by_symbol = {}
        if "Qualified_Symbols" in wb.sheetnames:
            ws_stats = wb["Qualified_Symbols"]
            it = ws_stats.iter_rows(values_only=True)
            headers = next(it, None)
            if headers:
                ix = {str(v): i for i, v in enumerate(headers) if v is not None}
                for raw in it:
                    symbol = raw[ix["symbol"]] if "symbol" in ix else None
                    if symbol:
                        stats_by_symbol[str(symbol)] = {
                            "Traded_Win_Rate_%": raw[ix["traded_win_rate_pct"]] if "traded_win_rate_pct" in ix else None,
                            "Closed_N": raw[ix["traded_closed"]] if "traded_closed" in ix else None,
                            "Wins": raw[ix["traded_wins"]] if "traded_wins" in ix else None,
                            "Losses": raw[ix["traded_losses"]] if "traded_losses" in ix else None,
                            "Open": raw[ix["traded_open"]] if "traded_open" in ix else None,
                        }
        ws = wb["Recent_Signals"]
        iterator = ws.iter_rows(values_only=True)
        headers = next(iterator, None)
        if not headers:
            return []
        ix = {str(v): i for i, v in enumerate(headers) if v is not None}
        rows = []
        for raw in iterator:
            if not raw or not any(v is not None for v in raw):
                continue
            symbol = raw[ix["symbol"]]
            stats = stats_by_symbol.get(str(symbol), {})
            side = raw[ix["side"]]
            rows.append({
                "Source_Exchange": "Binance", "Symbol": symbol,
                "Base_Asset": str(symbol).removesuffix("USDT"),
                "Quote_Asset": "USDT", "Strategy": "SuperTrend",
                "Category": "SuperTrend", "Direction": str(side).upper(),
                **stats,
                "Bars_Ago": None, "Signal_Time_UTC": raw[ix["signal_time_utc"]],
                "Entry": raw[ix["entry_price"]], "Stop_Loss": raw[ix["stop_loss"]],
                "Take_Profit": raw[ix["take_profit"]],
                "State": raw[ix["trade_status"]], "Outcome": raw[ix["outcome"]],
                "SL_Mode": raw[ix["sl_mode"]] if "sl_mode" in ix else None,
            })
        return rows
    finally:
        wb.close()


def _run_module(exchange: str, module: str, pattern: str, sl_mode: str) -> dict[str, Any]:
    REPORTS.mkdir(parents=True, exist_ok=True)
    before = set(REPORTS.glob(pattern))
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["MEVERD_SL_MODE"] = sl_mode
    env["MEVERD_CONFIRM_LIVE_SCAN"] = "YES"
    completed = subprocess.run(
        [sys.executable, "-m", module], cwd=ROOT, env=env,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False,
    )
    report = _newest_report(pattern, before)
    rows: list[dict[str, Any]] = []
    error = ""
    if report:
        try:
            rows = _read_adapter_report(report, exchange, sl_mode)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
    status = "SUCCESS" if completed.returncode == 0 and report and not error else (
        "PARTIAL" if report and not error else "FAILED"
    )
    return {
        "exchange": exchange, "module": module, "return_code": completed.returncode,
        "status": status, "report": str(report.relative_to(ROOT)) if report else "",
        "qualified_signals": len(rows), "error": error,
        "log_tail": completed.stdout[-3000:], "rows": rows,
    }


def _run_binance(symbol_list: str, sl_mode: str, candle_limit: int) -> dict[str, Any]:
    pattern = "meverd_binance_spot_scan_*.xlsx"
    before = set(REPORTS.glob(pattern)) if REPORTS.exists() else set()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["MEVERD_CONFIRM_LIVE_SCAN"] = "YES"
    command = [
        sys.executable, "-m", "meverd_scanner.cli",
        "--symbol-list", symbol_list, "--sl-mode", sl_mode,
        "--signal-direction", "BOTH", "--candle-limit", str(candle_limit),
        "--timeframe", "1d", "--confirm-live-scan", "YES",
        "--output-dir", str(REPORTS),
    ]
    completed = subprocess.run(command, cwd=ROOT, env=env, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    report = _newest_report(pattern, before)
    rows: list[dict[str, Any]] = []
    error = ""
    if report:
        try:
            rows = _read_binance_report(report)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
    status = "SUCCESS" if completed.returncode == 0 and report and not error else (
        "PARTIAL" if report and not error else "FAILED"
    )
    return {
        "exchange": "Binance", "module": "meverd_scanner.cli",
        "return_code": completed.returncode, "status": status,
        "report": str(report.relative_to(ROOT)) if report else "",
        "qualified_signals": len(rows), "error": error,
        "log_tail": completed.stdout[-3000:], "rows": rows,
    }


def _write_report(rows: list[dict[str, Any]], statuses: list[dict[str, Any]], sl_mode: str) -> Path:
    wb = Workbook()
    summary = wb.active
    summary.title = "Run_Summary"
    summary.append(["Metric", "Value"])
    summary_rows = [
        ("Run_Time_UTC", datetime.now(timezone.utc).isoformat()),
        ("Exchanges_Selected", len(statuses)),
        ("Exchanges_Successful", sum(x["status"] == "SUCCESS" for x in statuses)),
        ("Exchanges_Partial", sum(x["status"] == "PARTIAL" for x in statuses)),
        ("Exchanges_Failed", sum(x["status"] == "FAILED" for x in statuses)),
        ("Confirmed_Signal_Rows", len(rows)),
        ("Strategy", "SuperTrend ATR10 x3 + EMA20/EMA50"),
        ("Timeframe", "1d (all exchange adapters)"),
        ("Risk_Reward", "1:2"),
        ("Stop_Loss_Mode", sl_mode),
        ("Read_Only", True), ("Orders_Placed", False),
        ("Fees_Spread_Slippage_Included", False),
    ]
    for item, value in summary_rows:
        summary.append([item, value])
    signals = wb.create_sheet("Confirmed_Signals")
    signals.append(COLUMNS)
    for row in sorted(rows, key=lambda x: (str(x.get("Signal_Time_UTC") or ""), str(x.get("Source_Exchange") or "")), reverse=True):
        signals.append([row.get(column) for column in COLUMNS])
    status_ws = wb.create_sheet("Exchange_Status")
    status_ws.append(["Exchange", "Status", "Return_Code", "Qualified_Signals", "Source_Report", "Error", "Log_Tail"])
    for item in statuses:
        status_ws.append([item["exchange"], item["status"], item["return_code"],
                          item["qualified_signals"], item["report"], item["error"], item["log_tail"]])
    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 30
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="243247")
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        for col in ws.columns:
            letter = get_column_letter(col[0].column)
            width = min(60, max(12, max((len(str(c.value)) if c.value is not None else 0) for c in col[:200]) + 2))
            ws.column_dimensions[letter].width = width
    path = REPORTS / ("meverd_multi_exchange_supertrend_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + ".xlsx")
    wb.save(path)
    return path


def _normalize_selection(exchanges: list[str] | None) -> list[str]:
    """Validate and normalize the user-selected exchange set."""
    if exchanges is None:
        return list(ALL_EXCHANGES)
    requested = [str(name).strip() for name in exchanges if str(name).strip()]
    if not requested:
        raise ValueError("Select at least one exchange before starting a scan.")
    unknown = sorted(set(requested) - set(ALL_EXCHANGES))
    if unknown:
        raise ValueError(f"Unknown exchange selection: {', '.join(unknown)}")
    chosen = set(requested)
    return [name for name in ALL_EXCHANGES if name in chosen]


def run_all(
    symbol_list: str, sl_mode: str, candle_limit: int, *, confirm_live_scan: bool = False,
    exchanges: list[str] | None = None,
) -> dict[str, Any]:
    if not confirm_live_scan:
        raise PermissionError("Live scanning is blocked unless confirm_live_scan=True is explicitly supplied.")
    selected = _normalize_selection(exchanges)
    statuses: list[dict[str, Any]] = []
    if "Binance" in selected:
        statuses.append(_run_binance(symbol_list, sl_mode, candle_limit))
    # Sequential execution avoids multiplying public API concurrency across exchanges.
    for exchange in selected:
        if exchange == "Binance":
            continue
        module, pattern = ADAPTERS[exchange]
        statuses.append(_run_module(exchange, module, pattern, sl_mode))
    rows = [row for item in statuses for row in item["rows"]]
    report = _write_report(rows, statuses, sl_mode)
    result = {
        "report": str(report.relative_to(ROOT)),
        "exchanges": [{k: v for k, v in item.items() if k not in ("rows", "log_tail")} for item in statuses],
        "confirmed_signal_rows": len(rows),
        "orders_placed": False,
    }
    print(result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MEVERD multi-exchange SuperTrend scanner")
    parser.add_argument("--symbol-list", choices=("Tabdil List", "Kifpool"), default="Tabdil List")
    parser.add_argument("--sl-mode", choices=("supertrend_level_entry", "signal_candle"), default="supertrend_level_entry")
    parser.add_argument("--candle-limit", type=int, default=2000)
    parser.add_argument("--exchanges", default=",".join(ALL_EXCHANGES),
                        help="Comma-separated exchange names; available: " + ", ".join(ALL_EXCHANGES))
    parser.add_argument("--confirm-live-scan", choices=("NO", "YES"), default="NO",
                        help="Explicitly authorize read-only public API requests to all configured exchanges")
    args = parser.parse_args(argv)
    if not 200 <= args.candle_limit <= 6000:
        parser.error("--candle-limit must be between 200 and 6000")
    try:
        selected_exchanges = _normalize_selection(args.exchanges.split(","))
    except ValueError as exc:
        parser.error(str(exc))
    if args.confirm_live_scan != "YES":
        print("Live multi-exchange scan was NOT authorized. No exchange API requests were made.")
        return 2
    run_all(args.symbol_list, args.sl_mode, args.candle_limit,
            confirm_live_scan=True, exchanges=selected_exchanges)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
