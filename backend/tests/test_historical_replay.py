from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from engine.clock import ClockState, ReplayClock
from engine.models import OrderRequest, OrderStatus, OrderType, Side, SimulationConfig
from engine.trading_engine import TradingEngine
from market.candles import Candle
from market.historical import HistoricalReplayProvider
from market.store import CandleStore


def _candle(i: int, close: str, start: datetime | None = None) -> Candle:
    base = start or datetime(2026, 8, 5, 14, 0, tzinfo=timezone.utc)
    return Candle(
        symbol="BTCUSDT",
        interval="1m",
        ts=base + timedelta(minutes=i),
        open=Decimal(close),
        high=Decimal(close) + Decimal("10"),
        low=Decimal(close) - Decimal("10"),
        close=Decimal(close),
        volume=Decimal("1.5"),
    )


def test_clock_speeds_and_states() -> None:
    clock = ReplayClock()
    start = datetime(2026, 8, 5, 14, 0, tzinfo=timezone.utc)
    clock.start(start)
    assert clock.state is ClockState.RUNNING
    clock.pause()
    assert clock.state is ClockState.PAUSED
    clock.resume()
    assert clock.state is ClockState.RUNNING
    clock.set_speed(5.0)
    assert clock.step_delay_seconds(60) == 12.0
    with pytest.raises(ValueError):
        clock.set_speed(3.0)


def test_information_boundary_hides_future() -> None:
    candles = [_candle(i, str(100000 + i * 10)) for i in range(5)]
    clock = ReplayClock()
    provider = HistoricalReplayProvider(candles=candles, clock=clock, pace=False)
    start = candles[0].ts
    provider.load_from(start)
    clock.advance_to(candles[0].ts)
    assert clock.visible_at(candles[0].ts)
    assert not clock.visible_at(candles[2].ts)


@pytest.mark.asyncio
async def test_replay_is_chronological_and_deterministic() -> None:
    candles = [_candle(i, str(100000 + i * 100)) for i in range(4)]
    provider = HistoricalReplayProvider(candles=candles, pace=False)
    provider.load_from(candles[0].ts)
    await provider.connect()

    times: list[datetime] = []
    mids: list[Decimal] = []
    async for tick in provider.subscribe("BTCUSDT"):
        times.append(tick.ts)
        mids.append(tick.mid)

    assert times == [c.ts for c in candles]
    assert mids == [c.close for c in candles]
    assert provider.clock.state is ClockState.STOPPED


@pytest.mark.asyncio
async def test_engine_on_replay_is_deterministic() -> None:
    candles = [
        _candle(0, "100000"),
        _candle(1, "100200"),
        _candle(2, "100100"),
    ]
    provider = HistoricalReplayProvider(candles=candles, pace=False)
    provider.load_from(candles[0].ts)
    await provider.connect()

    engine = TradingEngine(
        config=SimulationConfig(initial_balance=Decimal("10000"), fee_bps=Decimal("10"))
    )
    ticks = []
    async for tick in provider.subscribe("BTCUSDT"):
        ticks.append(tick)
        engine.process_market_event(tick)
        if len(ticks) == 1:
            order = engine.submit_order(
                OrderRequest(
                    symbol="BTCUSDT",
                    side=Side.BUY,
                    type=OrderType.MARKET,
                    quantity=Decimal("0.01"),
                )
            )
            assert order.status is OrderStatus.FILLED

    state = engine.get_account_state()
    assert state.position.quantity == Decimal("0.01")
    assert state.position.avg_entry is not None


def test_candle_store_slice_from() -> None:
    store = CandleStore()
    start = datetime(2026, 8, 5, 14, 0, tzinfo=timezone.utc)
    store.upsert_many([_candle(i, str(100000 + i), start) for i in range(10)])
    sliced = store.slice_from("BTCUSDT", "1m", start + timedelta(minutes=5))
    assert len(sliced) == 5
    assert sliced[0].ts == start + timedelta(minutes=5)
    span = store.range("BTCUSDT", "1m")
    assert span is not None
    assert span[0] == start
