from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from engine.models import MarketTick


class MarketDataProvider(Protocol):
    """Abstraction over live and historical market feeds."""

    async def connect(self) -> None: ...

    async def disconnect(self) -> None: ...

    def subscribe(self, symbol: str) -> AsyncIterator[MarketTick]: ...

    async def get_latest(self, symbol: str) -> MarketTick | None: ...
