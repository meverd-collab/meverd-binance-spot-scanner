"""Excel workbook output for MEVERD Binance Spot Scanner."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def _append_table(ws, rows: list[dict[str, Any]]) -> None:
    if not rows:
        ws.append(["No records"])
        return
    headers = list(dict.fromkeys(key for row in rows for key in row.keys()))
    ws.append(headers)
    for row in rows:
        ws.append([row.get(header) for header in headers])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="243247")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 30
    for col_idx, header in enumerate(headers, start=1):
        values = [str(header)] + [str(row.get(header, "")) if row.get(header) is not None else "" for row in rows[:100]]
        width = min(max(max((len(value) for value in values), default=12) + 2, 12), 34)
        ws.column_dimensions[get_column_letter(col_idx)].width = width


def write_excel_report(scan: dict[str, Any], output_path: str | Path) -> Path:
    """Write seven report sheets, including separate BUY/SELL trade statistics."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    qualified = wb.active
    qualified.title = "Qualified_Symbols"
    _append_table(qualified, scan["qualified_symbols"])

    recent = wb.create_sheet("Recent_Signals")
    _append_table(recent, scan["recent_signals"])

    stats = wb.create_sheet("All_Symbol_Stats")
    _append_table(stats, scan["all_symbol_stats"])

    mapping = wb.create_sheet("Symbol_Mapping")
    _append_table(mapping, scan["mapping"])

    buy_stats = wb.create_sheet("Buy_Trade_Stats")
    _append_table(buy_stats, scan.get("buy_trade_stats", []))

    sell_stats = wb.create_sheet("Sell_Trade_Stats")
    _append_table(sell_stats, scan.get("sell_trade_stats", []))

    summary = wb.create_sheet("Run_Summary")
    summary_rows = [
        {"item": "Run Time UTC", "value": scan["run_time_utc"]},
        {"item": "Recent Signal Cutoff UTC", "value": scan["recent_cutoff_utc"]},
        {"item": "Stop Loss Mode", "value": scan["sl_mode"]},
        {"item": "Timeframe", "value": scan.get("timeframe", "4h")},
        {"item": "Recent Signal Direction Filter", "value": scan.get("signal_direction", "BOTH")},
        {"item": "Candles per Symbol (max)", "value": scan["candle_limit"]},
        {"item": "Input Tickers", "value": scan["input_count"]},
        {"item": "Eligible Binance Spot BASEUSDT", "value": scan["eligible_count"]},
        {"item": "Successfully Scanned", "value": scan["scanned_count"]},
        {"item": "API/Processing Errors", "value": scan["api_error_count"]},
        {"item": "Qualified Symbols (>40% traded WR)", "value": scan["qualified_count"]},
        {"item": "Recent Signals (qualified only)", "value": scan["recent_signal_count"]},
        {"item": "Mean Traded Win Rate per Symbol (%)", "value": scan["aggregate_stats"]["mean_traded_win_rate_pct"]},
        {"item": "Pooled Traded Win Rate (%)", "value": scan["aggregate_stats"]["pooled_traded_win_rate_pct"]},
        {"item": "Mean All-Signals Win Rate per Symbol (%)", "value": scan["aggregate_stats"]["mean_all_win_rate_pct"]},
        {"item": "Pooled All-Signals Win Rate (%)", "value": scan["aggregate_stats"]["pooled_all_win_rate_pct"]},
        {"item": "Symbols with Closed Traded Outcomes", "value": scan["aggregate_stats"]["symbols_with_traded_closed_trades"]},
        {"item": "Total Closed Traded Outcomes", "value": scan["aggregate_stats"]["total_traded_closed_trades"]},
    ]
    summary_rows.extend({"item": "Methodology", "value": note} for note in scan["methodology"])
    _append_table(summary, summary_rows)
    for row in summary.iter_rows(min_row=2, min_col=2, max_col=2):
        row[0].alignment = Alignment(wrap_text=True, vertical="top")
    summary.column_dimensions["A"].width = 38
    summary.column_dimensions["B"].width = 100
    wb.properties.title = "MEVERD Binance Spot Scanner"
    wb.properties.subject = "Read-only historical signal and supplier-universe style market scan"
    wb.properties.creator = "MEVERD"
    wb.save(target)
    return target
