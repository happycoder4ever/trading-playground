from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal

import httpx

from market.candles import Candle
from market.store import CandleStore

logger = logging.getLogger(__name__)

INTERVAL_MS = {
    "1m": 60_000,
    "3m": 180_000,
    "5m": 300_000,
    "15m": 900_000,
    "1h": 3_600_000,
}


class BinanceHistoryLoader:
    """Loads public Binance klines into a CandleStore. Never places orders."""

    def __init__(
        self,
        store: CandleStore,
        rest_base: str = "https://api.binance.com",
    ) -> None:
        self.store = store
        self.rest_base = rest_base.rstrip("/")

    async def ingest(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: datetime | None = None,
        *,
        limit_per_request: int = 1000,
    ) -> dict[str, int | str]:
        if interval not in INTERVAL_MS:
            raise ValueError(f"Unsupported interval: {interval}")

        symbol = symbol.upper()
        start_ms = int(_aware(start).timestamp() * 1000)
        end_ms = int(_aware(end).timestamp() * 1000) if end else None
        fetched = 0
        cursor = start_ms

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                params: dict[str, str | int] = {
                    "symbol": symbol,
                    "interval": interval,
                    "startTime": cursor,
                    "limit": limit_per_request,
                }
                if end_ms is not None:
                    params["endTime"] = end_ms

                resp = await client.get(f"{self.rest_base}/api/v3/klines", params=params)
                resp.raise_for_status()
                rows = resp.json()
                if not rows:
                    break

                candles = [_parse_kline(symbol, interval, row) for row in rows]
                self.store.upsert_many(candles)
                fetched += len(candles)

                last_open = int(rows[-1][0])
                next_cursor = last_open + INTERVAL_MS[interval]
                if next_cursor <= cursor:
                    break
                cursor = next_cursor
                if end_ms is not None and cursor > end_ms:
                    break
                if len(rows) < limit_per_request:
                    break

        span = self.store.range(symbol, interval)
        logger.info(
            "Ingested %s %s %s candles (store now %s)",
            fetched,
            symbol,
            interval,
            self.store.count(symbol, interval),
        )
        return {
            "fetched": fetched,
            "stored": self.store.count(symbol, interval),
            "symbol": symbol,
            "interval": interval,
            "start": span[0].isoformat() if span else "",
            "end": span[1].isoformat() if span else "",
        }


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _parse_kline(symbol: str, interval: str, row: list) -> Candle:
    # Binance kline: [open_time, open, high, low, close, volume, ...]
    return Candle(
        symbol=symbol,
        interval=interval,
        ts=datetime.fromtimestamp(int(row[0]) / 1000, tz=timezone.utc),
        open=Decimal(str(row[1])),
        high=Decimal(str(row[2])),
        low=Decimal(str(row[3])),
        close=Decimal(str(row[4])),
        volume=Decimal(str(row[5])),
    )
