"""Read-only public Binance Spot API client and 607-input symbol mapping."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..backtest import Candle

DEFAULT_BASE_URL = "https://data-api.binance.vision"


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


def map_base_assets(base_assets: list[str], exchange_info: dict[str, Any]) -> list[SymbolMapping]:
    """Map every input ticker to BASEUSDT without dropping or rewriting inputs."""
    records = exchange_info.get("symbols", [])
    by_symbol = {str(item.get("symbol", "")): item for item in records}
    mapped: list[SymbolMapping] = []
    for index, raw in enumerate(base_assets, start=1):
        base = raw.strip().upper()
        candidate = f"{base}USDT"
        record = by_symbol.get(candidate)
        if record is None:
            mapped.append(SymbolMapping(index, raw, candidate, None, None, None, False, "PAIR_NOT_LISTED"))
            continue

        resolved = str(record.get("symbol", candidate))
        quote = record.get("quoteAsset")
        status = record.get("status")
        if record.get("baseAsset") != base:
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
            index, raw, candidate, resolved, quote, status, eligible, reason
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

    def klines(self, symbol: str, limit: int = 1000) -> list[Candle]:
        if not 1 <= int(limit) <= 1000:
            raise ValueError("Binance kline limit must be between 1 and 1000")
        rows = self._get_json("/api/v3/klines", {
            "symbol": symbol, "interval": "1d", "limit": int(limit)
        })
        if not isinstance(rows, list):
            raise RuntimeError(f"Unexpected kline response for {symbol}")
        candles: list[Candle] = []
        for row in rows:
            if not isinstance(row, list) or len(row) < 7:
                raise RuntimeError(f"Malformed kline row for {symbol}")
            candles.append(Candle(
                open_time=int(row[0]),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                close_time=int(row[6]),
            ))
        return candles
