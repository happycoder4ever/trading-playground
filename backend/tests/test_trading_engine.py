from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from engine.execution import SimpleExecutionModel
from engine.models import MarketTick, OrderRequest, OrderStatus, OrderType, Side, SimulationConfig
from engine.pnl import equity, unrealized_pnl
from engine.trading_engine import TradingEngine


def _tick(
    mid: str = "100000",
    bid: str | None = "99995",
    ask: str | None = "100005",
) -> MarketTick:
    return MarketTick(
        symbol="BTCUSDT",
        ts=datetime(2026, 8, 5, 14, 0, tzinfo=timezone.utc),
        mid=Decimal(mid),
        bid=Decimal(bid) if bid is not None else None,
        ask=Decimal(ask) if ask is not None else None,
    )


@pytest.fixture
def engine() -> TradingEngine:
    cfg = SimulationConfig(
        fee_bps=Decimal("10"),
        slippage_bps=Decimal("5"),
        initial_balance=Decimal("10000"),
    )
    eng = TradingEngine(config=cfg)
    eng.process_market_event(_tick())
    return eng


def test_buy_fills_at_ask(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    assert order.status is OrderStatus.FILLED
    assert order.fill_price == Decimal("100005")
    state = engine.get_account_state()
    assert state.position.quantity == Decimal("0.01")
    assert state.position.avg_entry == Decimal("100005")
    # 10 bps = 0.10% → fee on 1000.05 = 1.00005
    assert state.cash == Decimal("10000") - Decimal("1000.05") - Decimal("1.00005")


def test_sell_fills_at_bid(engine: TradingEngine) -> None:
    engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.SELL,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    assert order.status is OrderStatus.FILLED
    assert order.fill_price == Decimal("99995")
    state = engine.get_account_state()
    assert state.position.quantity == Decimal("0")
    assert state.position.avg_entry is None
    # realized = (99995 - 100005) * 0.01 = -0.10
    assert state.realized_pnl == Decimal("-0.10")


def test_reject_oversized_sell(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.SELL,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    assert order.status is OrderStatus.REJECTED
    assert order.reject_reason == "Insufficient position"


def test_reject_insufficient_cash(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("1"),
        )
    )
    assert order.status is OrderStatus.REJECTED
    assert order.reject_reason == "Insufficient cash"


def test_equity_equals_cash_plus_mark_value(engine: TradingEngine) -> None:
    engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    engine.process_market_event(_tick(mid="101000", bid="100995", ask="101005"))
    state = engine.get_account_state()
    expected = state.cash + state.position.quantity * Decimal("101000")
    assert state.equity == expected
    assert state.unrealized_pnl == unrealized_pnl(state.position, Decimal("101000"))
    assert equity(state.cash, state.position, Decimal("101000")) == expected


def test_fee_deduction() -> None:
    model = SimpleExecutionModel(fee_bps=Decimal("10"))
    fee = model.calculate_fee(Decimal("1000"))
    assert fee == Decimal("1.00000000")


def test_slippage_fallback_when_no_book() -> None:
    model = SimpleExecutionModel(slippage_bps=Decimal("5"))
    tick = _tick(bid=None, ask=None)
    buy = model.calculate_fill_price(tick, Side.BUY)
    sell = model.calculate_fill_price(tick, Side.SELL)
    assert buy == Decimal("100000") * Decimal("1.0005")
    assert sell == Decimal("100000") * Decimal("0.9995")


def test_limit_buy_rests_then_fills(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            limit_price=Decimal("99000"),
        )
    )
    assert order.status is OrderStatus.NEW
    assert len(engine.get_open_orders()) == 1
    # Cash reserved at limit + fee
    reserved = Decimal("99000") * Decimal("0.01") + Decimal("0.99000000")
    state = engine.get_account_state()
    assert state.reserved_cash == reserved
    assert state.cash == Decimal("10000") - reserved

    # Price still above limit — no fill
    fills = engine.process_market_event(_tick(mid="99500", bid="99495", ask="99505"))
    assert fills == []
    assert engine.get_open_orders()[0].status is OrderStatus.NEW

    # Ask crosses limit — fill at ask (price improvement)
    fills = engine.process_market_event(_tick(mid="98900", bid="98895", ask="98900"))
    assert len(fills) == 1
    assert fills[0].price == Decimal("98900")
    assert engine.get_open_orders() == []
    state = engine.get_account_state()
    assert state.position.quantity == Decimal("0.01")
    assert state.reserved_cash == Decimal("0")


def test_limit_sell_rests_then_fills(engine: TradingEngine) -> None:
    engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.SELL,
            type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            limit_price=Decimal("101000"),
        )
    )
    assert order.status is OrderStatus.NEW
    assert engine.available_position() == Decimal("0")

    fills = engine.process_market_event(_tick(mid="100500", bid="100495", ask="100505"))
    assert fills == []

    fills = engine.process_market_event(_tick(mid="101100", bid="101050", ask="101150"))
    assert len(fills) == 1
    assert fills[0].price == Decimal("101050")
    assert engine.get_account_state().position.quantity == Decimal("0")


def test_cancel_limit_releases_reservation(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            limit_price=Decimal("90000"),
        )
    )
    assert order.status is OrderStatus.NEW
    cancelled = engine.cancel_order(order.id)
    assert cancelled.status is OrderStatus.CANCELLED
    state = engine.get_account_state()
    assert state.cash == Decimal("10000")
    assert state.reserved_cash == Decimal("0")
    assert engine.get_open_orders() == []


def test_marketable_limit_fills_immediately(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            limit_price=Decimal("100010"),
        )
    )
    assert order.status is OrderStatus.FILLED
    assert order.fill_price == Decimal("100005")
    assert engine.get_open_orders() == []


def test_limit_sell_rejects_without_free_position(engine: TradingEngine) -> None:
    order = engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.SELL,
            type=OrderType.LIMIT,
            quantity=Decimal("0.01"),
            limit_price=Decimal("110000"),
        )
    )
    assert order.status is OrderStatus.REJECTED
    assert order.reject_reason == "Insufficient position"


def test_average_entry_on_multiple_buys(engine: TradingEngine) -> None:
    engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    engine.process_market_event(_tick(mid="110000", bid="109995", ask="110005"))
    engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    state = engine.get_account_state()
    assert state.position.quantity == Decimal("0.02")
    expected_avg = (Decimal("100005") + Decimal("110005")) / Decimal("2")
    assert state.position.avg_entry == expected_avg
