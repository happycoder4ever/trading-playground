from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from app.session_recorder import SessionRecorder
from engine.clock import ClockState, ReplayClock
from engine.models import Order, OrderStatus, SimulationConfig
from engine.trading_engine import TradingEngine
from market.historical import HistoricalReplayProvider
from market.store import CandleStore

logger = logging.getLogger(__name__)


class ReplaySession:
    """Runs the shared TradingEngine against HistoricalReplayProvider."""

    def __init__(
        self,
        *,
        store: CandleStore,
        symbol: str,
        interval: str,
        start: datetime,
        speed: float,
        initial_balance: Decimal,
        fee_bps: Decimal,
        slippage_bps: Decimal,
        pace: bool = True,
        on_update: Any | None = None,
        lookback_candles: list | None = None,
    ) -> None:
        self.symbol = symbol.upper()
        self.interval = interval
        self.start_time = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
        self.store = store
        self.on_update = on_update
        self.initial_balance = initial_balance
        self.lookback_candles = list(lookback_candles or [])
        self.clock = ReplayClock(speed=speed)
        candles = store.slice_from(self.symbol, interval, self.start_time)
        if not candles:
            raise ValueError("No candles available for the requested start time")
        if not self.lookback_candles:
            raise ValueError("Lookback history is required before trading decisions")

        self.provider = HistoricalReplayProvider(
            candles=candles,
            clock=self.clock,
            pace=pace,
        )
        self.provider.load_from(self.start_time)
        config = SimulationConfig(
            fee_bps=fee_bps,
            slippage_bps=slippage_bps,
            initial_balance=initial_balance,
        )
        self.engine = TradingEngine(config=config, symbol=self.symbol)
        self._task: asyncio.Task[None] | None = None
        self._finished = False
        self.recorder = SessionRecorder.create(
            market=self.symbol,
            interval=interval,
            start_market_time=self.start_time,
            initial_balance=initial_balance,
            replay_speed=speed,
            settings={
                "fee_bps": format(fee_bps, "f"),
                "slippage_bps": format(slippage_bps, "f"),
                "pace": pace,
            },
        )
        self._fill_count = 0
        self.saved: dict[str, Any] | None = None

    @property
    def status(self) -> dict[str, Any]:
        return {
            "state": self.clock.state.value,
            "speed": self.clock.speed,
            "symbol": self.symbol,
            "interval": self.interval,
            "start": self.start_time.isoformat(),
            "current_time": self.clock.current_time.isoformat()
            if self.clock.current_time
            else None,
            "remaining_candles": self.provider.remaining,
            "finished": self._finished,
            "session_id": self.recorder.session_id,
        }

    async def start(self) -> None:
        await self.provider.connect()
        seed = self.provider.consume_next_tick(self.symbol)
        if seed is not None:
            self._on_market(seed)
        self._task = asyncio.create_task(self._run(), name="historical-replay")

    async def _run(self) -> None:
        try:
            async for tick in self.provider.subscribe(self.symbol):
                self._on_market(tick)
                if self.on_update is not None:
                    await self.on_update()
            self._finished = True
            logger.info("Historical replay finished")
            if self.saved is None:
                self.saved = self.recorder.finalize(
                    self.engine.get_account_state(),
                    self.clock.current_time,
                )
            if self.on_update is not None:
                await self.on_update()
        except asyncio.CancelledError:
            self.provider.stop()
            raise
        finally:
            await self.provider.disconnect()

    def _on_market(self, tick) -> None:
        self.engine.process_market_event(tick)
        account = self.engine.get_account_state()
        self.recorder.record_tick(tick, account)
        self._sync_fills_from_engine()

    def _sync_fills_from_engine(self) -> None:
        fills = self.engine.get_fills()
        if len(fills) <= self._fill_count:
            return
        new_fills = fills[self._fill_count :]
        self._fill_count = len(fills)
        account = self.engine.get_account_state()
        for fill in new_fills:
            self.recorder.record_fill(
                fill,
                entry_before_sell=fill.entry_price,
                account=account,
            )

    def note_order(self, order: Order) -> None:
        account = self.engine.get_account_state()
        market_ts = self.clock.current_time or self.start_time
        self.recorder.record_order(order, account, market_ts)
        if order.status is OrderStatus.FILLED:
            self._sync_fills_from_engine()

    def pause(self) -> None:
        self.provider.pause()

    def resume(self) -> None:
        if self.clock.state is ClockState.STOPPED:
            raise ValueError("Replay already stopped")
        self.provider.resume()

    def stop(self) -> None:
        self.provider.stop()
        if self._task and not self._task.done():
            self._task.cancel()

    def set_speed(self, speed: float) -> None:
        self.provider.set_speed(speed)
        self.recorder.replay_speed = speed

    def save_if_needed(self) -> dict[str, Any]:
        if self.saved is not None:
            return self.saved
        self.saved = self.recorder.finalize(
            self.engine.get_account_state(),
            self.clock.current_time,
        )
        return self.saved

    async def wait_closed(self) -> None:
        if self._task is None:
            return
        try:
            await self._task
        except asyncio.CancelledError:
            pass
