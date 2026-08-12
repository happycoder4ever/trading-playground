from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Sequence
from datetime import datetime, timezone
from decimal import Decimal

from engine.clock import ClockState, ReplayClock
from engine.models import MarketTick
from market.candles import Candle

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = {
    "1m": 60.0,
    "3m": 180.0,
    "5m": 300.0,
    "15m": 900.0,
    "1h": 3600.0,
}


class HistoricalReplayProvider:
    """Chronological historical replay with a hard information boundary."""

    def __init__(
        self,
        candles: Sequence[Candle] | None = None,
        clock: ReplayClock | None = None,
        *,
        spread_bps: Decimal = Decimal("5"),
        pace: bool = True,
    ) -> None:
        self.clock = clock or ReplayClock()
        self.spread_bps = spread_bps
        self.pace = pace
        self._candles: list[Candle] = []
        self._index = 0
        self._latest: MarketTick | None = None
        self._pause_event = asyncio.Event()
        self._pause_event.set()
        self._stop = asyncio.Event()
        if candles:
            self.load_candles(candles)

    def load_candles(self, candles: Sequence[Candle]) -> None:
        self._candles = sorted(
            candles,
            key=lambda c: c.ts if c.ts.tzinfo else c.ts.replace(tzinfo=timezone.utc),
        )
        self._index = 0
        self._latest = None

    async def connect(self) -> None:
        self._stop.clear()
        self._pause_event.set()

    async def disconnect(self) -> None:
        self._stop.set()
        self._pause_event.set()
        self.clock.stop()

    async def get_latest(self, symbol: str) -> MarketTick | None:
        if self._latest is None:
            return None
        if self._latest.symbol != symbol.upper():
            return None
        # Enforce information boundary.
        if not self.clock.visible_at(self._latest.ts):
            return None
        return self._latest

    def load_from(self, start: datetime) -> None:
        start_aware = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
        self._index = 0
        while self._index < len(self._candles):
            ts = self._candles[self._index].ts
            aware = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
            if aware >= start_aware:
                break
            self._index += 1
        self.clock.start(start_aware)
        self._latest = None

    def pause(self) -> None:
        self.clock.pause()
        self._pause_event.clear()

    def resume(self) -> None:
        self.clock.resume()
        self._pause_event.set()

    def stop(self) -> None:
        self.clock.stop()
        self._stop.set()
        self._pause_event.set()

    def set_speed(self, speed: float) -> None:
        self.clock.set_speed(speed)

    @property
    def remaining(self) -> int:
        return max(0, len(self._candles) - self._index)

    def peek_next_candle(self) -> Candle | None:
        if self._index >= len(self._candles):
            return None
        return self._candles[self._index]

    def consume_next_tick(self, symbol: str) -> MarketTick | None:
        """Synchronously advance one candle (used to seed a session)."""
        if self._stop.is_set() or self.clock.state is ClockState.STOPPED:
            return None
        while self._index < len(self._candles):
            candle = self._candles[self._index]
            self._index += 1
            if candle.symbol != symbol.upper():
                continue
            tick = candle.to_tick(self.spread_bps)
            if self.clock.state is ClockState.IDLE:
                self.clock.start(tick.ts)
            else:
                self.clock.advance_to(tick.ts)
            self._latest = tick
            return tick
        return None

    async def subscribe(self, symbol: str) -> AsyncIterator[MarketTick]:
        symbol = symbol.upper()
        if not self._candles:
            raise ValueError("No historical candles loaded")

        while not self._stop.is_set() and self._index < len(self._candles):
            await self._pause_event.wait()
            if self._stop.is_set() or self.clock.state is ClockState.STOPPED:
                break
            if self.clock.state is ClockState.PAUSED:
                continue

            tick = self.consume_next_tick(symbol)
            if tick is None:
                break
            yield tick

            if self._index >= len(self._candles):
                break

            if self.pace and self.clock.state is ClockState.RUNNING:
                # Infer interval from last consumed candle series.
                interval = INTERVAL_SECONDS.get(
                    self._candles[max(0, self._index - 1)].interval,
                    60.0,
                )
                delay = self.clock.step_delay_seconds(interval)
                await self._interruptible_sleep(delay)

        self.clock.stop()

    async def _interruptible_sleep(self, seconds: float) -> None:
        remaining = seconds
        slice_s = 0.05
        while remaining > 0:
            if self._stop.is_set() or self.clock.state is ClockState.STOPPED:
                return
            if self.clock.state is ClockState.PAUSED:
                await self._pause_event.wait()
                continue
            step = min(slice_s, remaining)
            await asyncio.sleep(step)
            remaining -= step
