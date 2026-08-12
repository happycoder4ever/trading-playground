from __future__ import annotations

from decimal import Decimal
from typing import Any

from engine.models import AccountState, MarketTick, Order, TradeFill


def dec_str(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def account_to_dict(state: AccountState) -> dict[str, Any]:
    return {
        "cash": dec_str(state.cash),
        "reserved_cash": dec_str(state.reserved_cash),
        "equity": dec_str(state.equity),
        "realized_pnl": dec_str(state.realized_pnl),
        "unrealized_pnl": dec_str(state.unrealized_pnl),
        "total_fees": dec_str(state.total_fees),
        "mark_price": dec_str(state.mark_price),
        "initial_balance": dec_str(state.initial_balance),
        "position": {
            "symbol": state.position.symbol,
            "quantity": dec_str(state.position.quantity),
            "avg_entry": dec_str(state.position.avg_entry),
        },
        "paper": True,
        "label": "Paper Trading",
    }


def order_to_dict(order: Order) -> dict[str, Any]:
    return {
        "id": order.id,
        "symbol": order.symbol,
        "side": order.side.value,
        "type": order.type.value,
        "quantity": dec_str(order.quantity),
        "limit_price": dec_str(order.limit_price),
        "status": order.status.value,
        "created_at": order.created_at.isoformat(),
        "filled_at": order.filled_at.isoformat() if order.filled_at else None,
        "fill_price": dec_str(order.fill_price),
        "fee": dec_str(order.fee),
        "reject_reason": order.reject_reason,
    }


def tick_to_dict(tick: MarketTick) -> dict[str, Any]:
    return {
        "symbol": tick.symbol,
        "ts": tick.ts.isoformat(),
        "mid": dec_str(tick.mid),
        "bid": dec_str(tick.bid),
        "ask": dec_str(tick.ask),
        "volume": dec_str(tick.volume),
        "open": dec_str(tick.open),
        "high": dec_str(tick.high),
        "low": dec_str(tick.low),
        "close": dec_str(tick.close),
    }


def candle_to_dict(candle) -> dict[str, Any]:
    return {
        "symbol": candle.symbol,
        "interval": candle.interval,
        "ts": candle.ts.isoformat(),
        "open": dec_str(candle.open),
        "high": dec_str(candle.high),
        "low": dec_str(candle.low),
        "close": dec_str(candle.close),
        "volume": dec_str(candle.volume),
    }


def fill_to_dict(fill: TradeFill) -> dict[str, Any]:
    return {
        "order_id": fill.order_id,
        "symbol": fill.symbol,
        "side": fill.side.value,
        "quantity": dec_str(fill.quantity),
        "price": dec_str(fill.price),
        "fee": dec_str(fill.fee),
        "ts": fill.ts.isoformat(),
    }
