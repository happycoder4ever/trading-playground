from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from engine.models import MarketTick


@dataclass(frozen=True, slots=True)
class Candle:
    symbol: str
    interval: str
    ts: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal

    def to_tick(self, spread_bps: Decimal = Decimal("5")) -> MarketTick:
        """Derive a MarketTick from the candle close with a synthetic bid/ask."""
        mid = self.close
        half = mid * (spread_bps / Decimal("20000"))
        return MarketTick(
            symbol=self.symbol,
            ts=self.ts if self.ts.tzinfo else self.ts.replace(tzinfo=timezone.utc),
            mid=mid,
            bid=mid - half,
            ask=mid + half,
            volume=self.volume,
            open=self.open,
            high=self.high,
            low=self.low,
            close=self.close,
        )
