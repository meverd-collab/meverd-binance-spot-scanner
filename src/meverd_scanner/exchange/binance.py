"""Read-only public Binance Spot API client and validated input symbol mapping."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from difflib import get_close_matches
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..backtest import Candle

DEFAULT_BASE_URL = "https://data-api.binance.vision"
_TICKER_PATTERN = re.compile(r"^[A-Z0-9]{1,30}$")


def normalize_input_ticker(value: str) -> str:
    """Normalize harmless formatting only; never guess or rewrite an asset identity."""
    return str(value).replace("\ufeff", "").strip().upper()


def is_valid_input_ticker(value: str) -> bool:
    """Return whether a normalized input has a valid base-asset ticker shape."""
    return bool(_TICKER_PATTERN.fullmatch(normalize_input_ticker(value)))


@dataclass(frozen=True)
class SymbolMapping:
    input_index: int
    input_base_asset: str
    candidate_pair: str
    resolved_symbol: str | None
    quote_asset: str | None
    exchange_status: str | None
    eligible: bool
    reason: str
    normalized_base_asset: str = ""
    suggested_base_assets: str = ""
    available_pairs: str = ""


def map_base_assets(base_assets: list[str], exchange_info: dict[str, Any]) -> list[SymbolMapping]:
    """Validate input tickers against Binance's authoritative baseAsset/quoteAsset fields."""
    records = exchange_info.get("symbols", [])
    by_symbol = {str(item.get("symbol", "")).upper(): item for item in records}
    by_base: dict[str, list[dict[str, Any]]] = {}
    quote_assets: set[str] = set()
    for item in records:
        base = str(item.get("baseAsset", "")).upper()
        quote = str(item.get("quoteAsset", "")).upper()
        if base:
            by_base.setdefault(base, []).append(item)
        if quote:
            quote_assets.add(quote)

    official_bases = sorted(by_base)
    mapped: list[SymbolMapping] = []
    for index, raw in enumerate(base_assets, start=1):
        base = normalize_input_ticker(raw)
        candidate = f"{base}USDT" if base else ""
        if not _TICKER_PATTERN.fullmatch(base):
            mapped.append(SymbolMapping(
                index, raw, "INVALID_INPUT", None, None, None, False,
                "INVALID_INPUT_FORMAT", base
            ))
            continue

        base_records = by_base.get(base, [])
        available = sorted({
            str(item.get("symbol", "")).upper()
            for item in base_records
            if item.get("status") == "TRADING" and item.get("isSpotTradingAllowed") is True
        })
        available_text = ", ".join(available)

        if not base_records:
            suggestions = get_close_matches(base, official_bases, n=3, cutoff=0.72)
            reason = "INPUT_IS_QUOTE_ASSET_ONLY" if base in quote_assets else "BASE_ASSET_NOT_FOUND"
            mapped.append(SymbolMapping(
                index, raw, candidate, None, None, None, False, reason, base,
                ", ".join(suggestions), available_text
            ))
            continue

        record = by_symbol.get(candidate)
        if record is None:
            mapped.append(SymbolMapping(
                index, raw, candidate, None, None, None, False,
                "USDT_PAIR_NOT_LISTED", base, "", available_text
            ))
            continue

        resolved = str(record.get("symbol", candidate)).upper()
        quote = str(record.get("quoteAsset", "")).upper() or None
        status = record.get("status")
        if str(record.get("baseAsset", "")).upper() != base:
            eligible, reason = False, "BASE_ASSET_MISMATCH"
        elif quote != "USDT":
            eligible, reason = False, "QUOTE_ASSET_NOT_USDT"
        elif status != "TRADING":
            eligible, reason = False, "NOT_TRADING"
        elif record.get("isSpotTradingAllowed") is not True:
            eligible, reason = False, "SPOT_TRADING_NOT_ALLOWED"
        else:
            eligible, reason = True, "ELIGIBLE"

        mapped.append(SymbolMapping(
            index, raw, candidate, resolved, quote, status, eligible, reason,
            base, "", available_text
        ))
    return mapped


class BinancePublicClient:
    """Minimal public market-data client. No API key or private endpoints."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: int = 25, retries: int = 3):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        query = f"?{urlencode(params)}" if params else ""
        url = f"{self.base_url}{path}{query}"
        request = Request(url, headers={"User-Agent": "MEVERD-Binance-Spot-Scanner/1.0"})
        for attempt in range(self.retries + 1):
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode("utf-8"))
            except HTTPError as exc:
                if exc.code in (418, 429) and attempt < self.retries:
                    retry_after = exc.headers.get("Retry-After")
                    try:
                        delay = max(1.0, float(retry_after)) if retry_after else 5.0 * (attempt + 1)
                    except ValueError:
                        try:
                            delay = max(1.0, (parsedate_to_datetime(retry_after).timestamp() - time.time()))
                        except Exception:
                            delay = 5.0 * (attempt + 1)
                    time.sleep(min(delay, 120.0))
                    continue
                raise RuntimeError(f"Binance HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:500]}") from exc
            except (URLError, TimeoutError) as exc:
                if attempt >= self.retries:
                    raise RuntimeError(f"Binance network error: {exc}") from exc
                time.sleep(min(2 ** attempt, 10))
        raise RuntimeError("Binance request failed after retries")

    def exchange_info(self) -> dict[str, Any]:
        result = self._get_json("/api/v3/exchangeInfo")
        if not isinstance(result, dict) or not isinstance(result.get("symbols"), list):
            raise RuntimeError("Unexpected Binance exchangeInfo response")
        return result

    def klines(self, symbol: str, limit: int = 1000, interval: str = "4h") -> list[Candle]:
        """Fetch up to 6,000 candles for a supported interval in 1,000-row pages."""
        supported_intervals = {"1h", "2h", "4h", "6h", "8h", "12h", "1d"}
        if interval not in supported_intervals:
            raise ValueError(f"Unsupported kline interval: {interval}")
        if not 1 <= int(limit) <= 6000:
            raise ValueError("Requested candle limit must be between 1 and 6000")

        candles: list[Candle] = []
        end_time: int | None = None
        while len(candles) < int(limit):
            batch_limit = min(1000, int(limit) - len(candles))
            params: dict[str, Any] = {
                "symbol": symbol, "interval": interval, "limit": batch_limit
            }
            if end_time is not None:
                params["endTime"] = end_time
            rows = self._get_json("/api/v3/klines", params)
            if not isinstance(rows, list):
                raise RuntimeError(f"Unexpected kline response for {symbol}")
            if not rows:
                break

            batch: list[Candle] = []
            for row in rows:
                if not isinstance(row, list) or len(row) < 7:
                    raise RuntimeError(f"Malformed kline row for {symbol}")
                batch.append(Candle(
                    open_time=int(row[0]),
                    open=float(row[1]),
                    high=float(row[2]),
                    low=float(row[3]),
                    close=float(row[4]),
                    close_time=int(row[6]),
                ))

            # Binance returns each page oldest-first. Earlier pages are prepended.
            if candles and batch[-1].open_time >= candles[0].open_time:
                raise RuntimeError(f"Non-chronological kline pagination for {symbol}")
            candles = batch + candles
            if len(batch) < batch_limit:
                break
            end_time = batch[0].open_time - 1

        return candles[-int(limit):]
