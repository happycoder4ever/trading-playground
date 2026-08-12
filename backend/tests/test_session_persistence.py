from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from engine.models import (
    AccountState,
    OrderRequest,
    OrderStatus,
    OrderType,
    Position,
    Side,
    SimulationConfig,
    TradeFill,
)
from engine.statistics import compute_statistics, max_drawdown
from engine.trading_engine import TradingEngine
from market.candles import Candle
from market.store import CandleStore


def test_max_drawdown() -> None:
    curve = [Decimal("100"), Decimal("110"), Decimal("90"), Decimal("95")]
    assert max_drawdown(curve) == Decimal("20") / Decimal("110")


def test_compute_statistics_win_rate() -> None:
    account = AccountState(
        cash=Decimal("10050"),
        position=Position(symbol="BTCUSDT"),
        equity=Decimal("10050"),
        realized_pnl=Decimal("50"),
        unrealized_pnl=Decimal("0"),
        total_fees=Decimal("2"),
        mark_price=Decimal("100000"),
        initial_balance=Decimal("10000"),
    )
    sells = [
        TradeFill(
            order_id="1",
            side=Side.SELL,
            quantity=Decimal("0.01"),
            price=Decimal("101000"),
            fee=Decimal("1"),
            ts=datetime.now(timezone.utc),
            symbol="BTCUSDT",
            entry_price=Decimal("100000"),
        ),
        TradeFill(
            order_id="2",
            side=Side.SELL,
            quantity=Decimal("0.01"),
            price=Decimal("99000"),
            fee=Decimal("1"),
            ts=datetime.now(timezone.utc),
            symbol="BTCUSDT",
            entry_price=Decimal("100000"),
        ),
    ]
    stats = compute_statistics(
        initial_balance=Decimal("10000"),
        account=account,
        fills=sells,
        sell_fills=sells,
        sell_entries=[Decimal("100000"), Decimal("100000")],
        equity_curve=[Decimal("10000"), Decimal("10050")],
        duration_seconds=120,
    )
    assert stats["winning_trades"] == 1
    assert stats["losing_trades"] == 1
    assert stats["win_rate"] == format(Decimal("0.5"), "f")
    assert stats["trade_count"] == 2


def test_session_persist_roundtrip(tmp_path) -> None:
    from app.session_recorder import SessionRecorder
    from db.session import init_db
    from app.sessions_repo import get_session, list_sessions

    db_url = f"sqlite:///{tmp_path / 'test.db'}"
    init_db(db_url)

    start = datetime(2026, 8, 5, 14, 0, tzinfo=timezone.utc)
    store = CandleStore()
    candles = [
        Candle(
            symbol="BTCUSDT",
            interval="1m",
            ts=start + timedelta(minutes=i),
            open=Decimal("100000"),
            high=Decimal("100010"),
            low=Decimal("99990"),
            close=Decimal(str(100000 + i * 50)),
            volume=Decimal("1"),
        )
        for i in range(5)
    ]
    store.upsert_many(candles)

    recorder = SessionRecorder.create(
        market="BTCUSDT",
        interval="1m",
        start_market_time=start,
        initial_balance=Decimal("10000"),
        replay_speed=5,
    )
    engine = TradingEngine(
        config=SimulationConfig(initial_balance=Decimal("10000"), fee_bps=Decimal("10"))
    )
    for candle in candles:
        tick = candle.to_tick()
        engine.process_market_event(tick)
        recorder.record_tick(tick, engine.get_account_state())
        if candle == candles[0]:
            order = engine.submit_order(
                OrderRequest(
                    symbol="BTCUSDT",
                    side=Side.BUY,
                    type=OrderType.MARKET,
                    quantity=Decimal("0.01"),
                )
            )
            assert order.status is OrderStatus.FILLED
            fill = engine.get_fills()[-1]
            recorder.record_fill(
                fill,
                entry_before_sell=None,
                account=engine.get_account_state(),
            )

    saved = recorder.finalize(engine.get_account_state(), candles[-1].ts)
    assert saved["session_id"] == recorder.session_id
    assert saved["snapshot_count"] == 5

    listed = list_sessions()
    assert any(s["id"] == recorder.session_id for s in listed)
    detail = get_session(recorder.session_id)
    assert detail is not None
    assert detail["statistics"] is not None
    assert len(detail["trades"]) == 1
    assert len(detail["snapshots"]) == 5
