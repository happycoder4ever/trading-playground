from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from engine.models import (
    MarketTick,
    OrderRequest,
    OrderType,
    Side,
    SimulationConfig,
)
from engine.trading_engine import TradingEngine


def _tick(mid: str = "100000") -> MarketTick:
    return MarketTick(
        symbol="BTCUSDT",
        ts=datetime.now(timezone.utc),
        mid=Decimal(mid),
        bid=Decimal(mid) - Decimal("5"),
        ask=Decimal(mid) + Decimal("5"),
    )


def test_top_up_increases_cash_and_initial_balance() -> None:
    engine = TradingEngine(
        config=SimulationConfig(initial_balance=Decimal("10000"))
    )
    engine.process_market_event(_tick())
    state = engine.top_up(Decimal("2500"))
    assert state.cash == Decimal("12500")
    assert state.initial_balance == Decimal("12500")


def test_top_up_preserves_position() -> None:
    engine = TradingEngine(
        config=SimulationConfig(
            initial_balance=Decimal("10000"),
            fee_bps=Decimal("0"),
            slippage_bps=Decimal("0"),
        )
    )
    engine.process_market_event(_tick())
    engine.submit_order(
        OrderRequest(
            symbol="BTCUSDT",
            side=Side.BUY,
            type=OrderType.MARKET,
            quantity=Decimal("0.01"),
        )
    )
    qty_before = engine.get_account_state().position.quantity
    cash_before = engine.get_account_state().cash
    engine.top_up(Decimal("1000"))
    state = engine.get_account_state()
    assert state.position.quantity == qty_before
    assert state.cash == cash_before + Decimal("1000")


def test_export_restore_wallet_roundtrip() -> None:
    engine = TradingEngine(
        config=SimulationConfig(initial_balance=Decimal("10000"))
    )
    engine.process_market_event(_tick())
    engine.top_up(Decimal("3000"))
    snap = engine.export_wallet()

    other = TradingEngine(
        config=SimulationConfig(initial_balance=Decimal("10000"))
    )
    other.restore_wallet(
        cash=Decimal(str(snap["cash"])),
        position_qty=Decimal(str(snap["position_qty"])),
        avg_entry=(
            Decimal(str(snap["avg_entry"]))
            if snap["avg_entry"] is not None
            else None
        ),
        realized_pnl=Decimal(str(snap["realized_pnl"])),
        total_fees=Decimal(str(snap["total_fees"])),
        initial_balance=Decimal(str(snap["initial_balance"])),
    )
    assert other.get_account_state().cash == Decimal("13000")
    assert other.get_account_state().initial_balance == Decimal("13000")
