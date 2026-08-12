from __future__ import annotations

from decimal import Decimal

from engine.models import AccountState, Position


def unrealized_pnl(position: Position, mark_price: Decimal | None) -> Decimal:
    if mark_price is None or position.quantity == 0 or position.avg_entry is None:
        return Decimal("0")
    return (mark_price - position.avg_entry) * position.quantity


def equity(cash: Decimal, position: Position, mark_price: Decimal | None) -> Decimal:
    if mark_price is None or position.quantity == 0:
        return cash
    return cash + position.quantity * mark_price


def build_account_state(
    *,
    cash: Decimal,
    position: Position,
    realized: Decimal,
    total_fees: Decimal,
    mark_price: Decimal | None,
    initial_balance: Decimal,
    reserved_cash: Decimal = Decimal("0"),
) -> AccountState:
    upnl = unrealized_pnl(position, mark_price)
    return AccountState(
        cash=cash,
        position=position,
        equity=equity(cash + reserved_cash, position, mark_price),
        realized_pnl=realized,
        unrealized_pnl=upnl,
        total_fees=total_fees,
        mark_price=mark_price,
        initial_balance=initial_balance,
        reserved_cash=reserved_cash,
    )
