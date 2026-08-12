from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from decimal import Decimal

import httpx
import websockets
from websockets.exceptions import ConnectionClosed

from engine.models import DEFAULT_SYMBOL, MarketTick

logger = logging.getLogger(__name__)


class LiveBinanceProvider:
    """Public Binance market data. Never places orders."""

    def __init__(
        self,
        symbol: str = DEFAULT_SYMBOL,
        ws_base: str = "wss://stream.binance.com:9443/ws",
        rest_base: str = "https://api.binance.com",
    ) -> None:
        self.symbol = symbol.upper()
        self.ws_base = ws_base.rstrip("/")
        self.rest_base = rest_base.rstrip("/")
        self._latest: MarketTick | None = None
        self._connected = False
        self._stop = asyncio.Event()

    async def connect(self) -> None:
        self._stop.clear()
        await self._seed_from_rest()
        self._connected = True

    async def disconnect(self) -> None:
        self._stop.set()
        self._connected = False

    async def get_latest(self, symbol: str) -> MarketTick | None:
        if symbol.upper() != self.symbol:
            return None
        return self._latest

    async def subscribe(self, symbol: str) -> AsyncIterator[MarketTick]:
        if symbol.upper() != self.symbol:
            raise ValueError(f"Unsupported symbol: {symbol}")
        stream = f"{self.symbol.lower()}@bookTicker"
        url = f"{self.ws_base}/{stream}"
        backoff = 1.0

        while not self._stop.is_set():
            try:
                async with websockets.connect(url, ping_interval=20, ping_timeout=20) as ws:
                    logger.info("Connected to Binance stream %s", stream)
                    backoff = 1.0
                    async for raw in ws:
                        if self._stop.is_set():
                            break
                        tick = self._parse_book_ticker(raw)
                        if tick is None:
                            continue
                        self._latest = tick
                        yield tick
            except asyncio.CancelledError:
                raise
            except ConnectionClosed as exc:
                logger.warning("Binance WS closed: %s", exc)
            except Exception:
                logger.exception("Binance WS error")

            if self._stop.is_set():
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30.0)

    async def _seed_from_rest(self) -> None:
        url = f"{self.rest_base}/api/v3/ticker/bookTicker"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, params={"symbol": self.symbol})
                resp.raise_for_status()
                data = resp.json()
            bid = Decimal(str(data["bidPrice"]))
            ask = Decimal(str(data["askPrice"]))
            mid = (bid + ask) / Decimal("2")
            self._latest = MarketTick(
                symbol=self.symbol,
                ts=datetime.now(timezone.utc),
                mid=mid,
                bid=bid,
                ask=ask,
            )
        except Exception:
            logger.exception("Failed to seed book ticker from REST")

    def _parse_book_ticker(self, raw: str | bytes) -> MarketTick | None:
        try:
            data = json.loads(raw)
            bid = Decimal(str(data["b"]))
            ask = Decimal(str(data["a"]))
            if bid <= 0 or ask <= 0:
                return None
            mid = (bid + ask) / Decimal("2")
            return MarketTick(
                symbol=self.symbol,
                ts=datetime.now(timezone.utc),
                mid=mid,
                bid=bid,
                ask=ask,
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            logger.debug("Ignoring malformed bookTicker payload")
            return None
