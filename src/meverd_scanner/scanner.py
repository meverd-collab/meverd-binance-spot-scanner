"""Manual, read-only Binance universe scan orchestration."""
from __future__ import annotations

import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .backtest import BacktestResult, Candle, backtest_candles
from .exchange.binance import (
    BinancePublicClient, SymbolMapping, is_valid_input_ticker,
    map_base_assets, normalize_input_ticker,
)
from .signals import SL_MODES

MIN_CANDLES = 200
MAX_CANDLES = 6000
TIMEFRAMES = ("1h", "2h", "4h", "6h", "8h", "12h", "1d")
QUOTE_ASSET = "USDT"
RECENT_WINDOW_MS = 2 * 24 * 60 * 60 * 1000


def load_base_assets(path: str | Path, expected_count: int = 607) -> list[str]:
    """Load tickers, removing BOM/outer whitespace and normalizing case only."""
    values = [
        normalize_input_ticker(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip() and not line.lstrip("\ufeff").lstrip().startswith("#")
    ]
    if len(values) != expected_count:
        raise ValueError(f"Expected {expected_count} input tickers; found {len(values)}")
    if len(set(values)) != len(values):
        raise ValueError("Input ticker file contains duplicates after normalization")
    return values


def _stats_columns(prefix: str, result: BacktestResult) -> dict[str, Any]:
    stats = result.traded_stats if prefix == "traded" else result.all_stats
    return {
        f"{prefix}_signals": stats.signals,
        f"{prefix}_closed": stats.closed,
        f"{prefix}_wins": stats.wins,
        f"{prefix}_losses": stats.losses,
        f"{prefix}_open": stats.open,
        f"{prefix}_invalid": stats.invalid,
        f"{prefix}_win_rate_pct": stats.win_rate_percent,
        f"{prefix}_total_r": stats.total_r,
        f"{prefix}_profit_factor": (
            "Infinity" if stats.profit_factor == float("inf") else stats.profit_factor
        ),
    }


def _utc(ms: int | None) -> str | None:
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _mapping_dict(item: SymbolMapping) -> dict[str, Any]:
    return asdict(item)


def scan_universe(
    base_assets: list[str],
    *,
    client: BinancePublicClient,
    sl_mode: str = "supertrend_level_entry",
    signal_direction: str = "BOTH",
    as_of_time_ms: int | None = None,
    candle_limit: int = MAX_CANDLES,
    timeframe: str = "4h",
    request_interval_seconds: float = 0.12,
) -> dict[str, Any]:
    """Scan eligible BASEUSDT symbols; retain a mapping/stat row for every input."""
    if sl_mode not in SL_MODES:
        raise ValueError(f"sl_mode must be one of {SL_MODES}")
    if signal_direction not in ("BUY", "SELL", "BOTH"):
        raise ValueError("signal_direction must be BUY, SELL, or BOTH")
    if timeframe not in TIMEFRAMES:
        raise ValueError(f"timeframe must be one of {TIMEFRAMES}")
    if not MIN_CANDLES <= int(candle_limit) <= MAX_CANDLES:
        raise ValueError(f"candle_limit must be between {MIN_CANDLES} and {MAX_CANDLES}")
    if request_interval_seconds < 0:
        raise ValueError("request_interval_seconds must be non-negative")
    run_ms = int(time.time() * 1000) if as_of_time_ms is None else int(as_of_time_ms)
    run_time = _utc(run_ms)
    try:
        exchange_info = client.exchange_info()
        mapping = map_base_assets(base_assets, exchange_info)
        exchange_info_error = None
    except Exception as exc:
        exchange_info_error = str(exc)[:500]
        mapping = []
        for index, raw in enumerate(base_assets, start=1):
            normalized = normalize_input_ticker(raw)
            valid_format = is_valid_input_ticker(raw)
            mapping.append(SymbolMapping(
                index, raw,
                f"{normalized}USDT" if valid_format else "INVALID_INPUT",
                None, None, None, False,
                "EXCHANGE_INFO_ERROR" if valid_format else "INVALID_INPUT_FORMAT",
                normalized,
            ))

    all_stats: list[dict[str, Any]] = []
    recent_signals: list[dict[str, Any]] = []
    buy_trade_stats: list[dict[str, Any]] = []
    sell_trade_stats: list[dict[str, Any]] = []
    qualified: list[dict[str, Any]] = []
    scanned = 0
    api_errors = 1 if exchange_info_error else 0
    eligible_count = sum(item.eligible for item in mapping)
    last_request_at = 0.0

    for item in mapping:
        row: dict[str, Any] = {
            "input_index": item.input_index,
            "input_base_asset": item.input_base_asset,
            "normalized_base_asset": item.normalized_base_asset,
            "suggested_base_assets": item.suggested_base_assets,
            "available_pairs": item.available_pairs,
            "symbol": item.resolved_symbol or item.candidate_pair,
            "mapping_status": item.reason,
            "scan_status": "ERROR" if exchange_info_error else ("NOT_ELIGIBLE" if not item.eligible else "PENDING"),
            "error": exchange_info_error,
            "data_status": "NOT_REQUESTED",
            "data_shortfall_reason": None,
            "candles_received": 0,
            "closed_candles": 0,
            "valid_candles": 0,
            "sl_mode": sl_mode,
            "timeframe": timeframe,
            "qualifies": False,
        }
        if exchange_info_error or not item.eligible or item.resolved_symbol is None:
            all_stats.append(row)
            continue

        try:
            wait = request_interval_seconds - (time.monotonic() - last_request_at)
            if last_request_at and wait > 0:
                time.sleep(wait)
            candles: list[Candle] = client.klines(item.resolved_symbol, limit=candle_limit, interval=timeframe)
            last_request_at = time.monotonic()
            row["candles_received"] = len(candles)
            row["data_status"] = (
                "OK" if len(candles) == candle_limit
                else ("NO_DATA" if not candles else "SHORT_HISTORY")
            )
            row["data_shortfall_reason"] = (
                None if len(candles) == candle_limit
                else ("NO_CANDLES_RETURNED" if not candles else "BINANCE_RETURNED_FEWER_THAN_REQUESTED_LIMIT")
            )
            result = backtest_candles(
                candles, sl_mode=sl_mode, as_of_time_ms=run_ms
            )
            scanned += 1
            row.update({
                "scan_status": "SCANNED",
                "data_status": "OK" if result.candles_received == candle_limit else ("NO_DATA" if result.candles_received == 0 else "SHORT_HISTORY"),
                "data_shortfall_reason": None if result.candles_received == candle_limit else ("NO_CANDLES_RETURNED" if result.candles_received == 0 else "BINANCE_RETURNED_FEWER_THAN_REQUESTED_LIMIT"),
                "candles_received": result.candles_received,
                "closed_candles": result.closed_candles,
                "valid_candles": result.valid_candles,
                "qualifies": result.qualifies,
            })
            row.update(_stats_columns("traded", result))
            row.update(_stats_columns("all", result))
            for side_name, side_trades, destination in (
                ("BUY", [t for t in result.traded_signals if t.side == "buy"], buy_trade_stats),
                ("SELL", [t for t in result.traded_signals if t.side == "sell"], sell_trade_stats),
            ):
                wins = sum(t.outcome == "win" for t in side_trades)
                losses = sum(t.outcome == "loss" for t in side_trades)
                opens = sum(t.outcome == "open" for t in side_trades)
                closed = wins + losses
                destination.append({
                    "symbol": item.resolved_symbol,
                    "signals": len(side_trades),
                    "closed": closed,
                    "wins": wins,
                    "losses": losses,
                    "open": opens,
                    "win_rate_pct": (100.0 * wins / closed) if closed else None,
                    "total_r": float(2 * wins - losses),
                    "profit_factor": (2.0 * wins / losses) if losses else ("Infinity" if wins else None),
                })

            if result.qualifies:
                qualified.append(row.copy())
                cutoff = run_ms - RECENT_WINDOW_MS
                for trade in result.all_signals:
                    if signal_direction != "BOTH" and trade.side.upper() != signal_direction:
                        continue
                    if trade.signal_time < cutoff:
                        continue
                    recent_signals.append({
                        "symbol": item.resolved_symbol,
                        "side": trade.side.upper(),
                        "signal_time_utc": _utc(trade.signal_time),
                        "entry_time_utc": _utc(trade.entry_time),
                        "entry_price": trade.entry_price,
                        "stop_loss": trade.stop_loss,
                        "take_profit": trade.take_profit,
                        "sl_mode": trade.sl_mode,
                        "trade_status": trade.status,
                        "outcome": trade.outcome,
                        "exit_time_utc": _utc(candles[trade.exit_index].close_time) if trade.exit_index is not None else None,
                        "exit_price": trade.exit_price,
                        "outcome_r": trade.outcome_r,
                    })
        except Exception as exc:
            api_errors += 1
            row.update({"scan_status": "ERROR", "error": str(exc)[:500]})
        all_stats.append(row)

    def aggregate_rates(prefix: str) -> dict[str, Any]:
        valid_rows = [row for row in all_stats if row.get(f"{prefix}_closed", 0) > 0]
        total_closed = sum(row.get(f"{prefix}_closed", 0) for row in all_stats)
        total_wins = sum(row.get(f"{prefix}_wins", 0) for row in all_stats)
        mean_rate = (
            sum(row[f"{prefix}_win_rate_pct"] for row in valid_rows) / len(valid_rows)
            if valid_rows else None
        )
        pooled_rate = (100.0 * total_wins / total_closed) if total_closed else None
        return {
            f"mean_{prefix}_win_rate_pct": mean_rate,
            f"pooled_{prefix}_win_rate_pct": pooled_rate,
            f"symbols_with_{prefix}_closed_trades": len(valid_rows),
            f"total_{prefix}_closed_trades": total_closed,
        }

    aggregate_stats = {}
    aggregate_stats.update(aggregate_rates("traded"))
    aggregate_stats.update(aggregate_rates("all"))

    return {
        "run_time_utc": run_time,
        "run_time_ms": run_ms,
        "recent_cutoff_utc": _utc(run_ms - RECENT_WINDOW_MS),
        "sl_mode": sl_mode,
        "timeframe": timeframe,
        "signal_direction": signal_direction,
        "buy_trade_stats": buy_trade_stats,
        "sell_trade_stats": sell_trade_stats,
        "candle_limit": candle_limit,
        "input_count": len(base_assets),
        "eligible_count": eligible_count,
        "scanned_count": scanned,
        "api_error_count": api_errors,
        "qualified_count": len(qualified),
        "recent_signal_count": len(recent_signals),
        "aggregate_stats": aggregate_stats,
        "mapping": [_mapping_dict(item) for item in mapping],
        "all_symbol_stats": all_stats,
        "qualified_symbols": qualified,
        "recent_signals": recent_signals,
        "methodology": [
            "Binance public Spot API; no API key or private endpoint.",
            "Input tickers are BOM/whitespace/case normalized, then matched exactly against Binance baseAsset; no fuzzy auto-correction is applied.",
            "Only BASEUSDT symbols with TRADING status and Spot trading allowed are scanned.",
            "Unmatched inputs include closest ticker suggestions and available active Spot pairs when the asset exists on Binance.",
            f"Up to {candle_limit:,} {timeframe} candles per eligible symbol, fetched in API batches of at most 1,000; indicators use closed candles only.",
            "The next candle Open may be used for entry even if that candle is still forming; its OHLC is excluded from outcomes.",
            "SuperTrend ATR is SMA(TR, 10); EMA20/EMA50 use first-close seed and recursive EMA.",
            "Signals use SuperTrend flips with EMA20/EMA50 direction filter; entry is next candle Open.",
            "SL mode is selected for the run (default: SuperTrend level); TP is 2R; same-candle stop/target resolves as stop first.",
            "Buy_Trade_Stats and Sell_Trade_Stats report non-overlapping traded outcomes separately; the direction filter applies only to Recent_Signals."
            "One trade at a time per symbol; qualification uses Traded Win Rate strictly above 40%.",
            "Open trades are excluded from win-rate denominator; fees, spread, slippage and commissions are not included.",
            "Recent signals are limited to the preceding 48 hours and qualified symbols.",
        ],
    }
