from __future__ import annotations

from decimal import Decimal

from engine.models import AccountState, Side, TradeFill


def max_drawdown(equities: list[Decimal]) -> Decimal:
    if not equities:
        return Decimal("0")
    peak = equities[0]
    worst = Decimal("0")
    for equity in equities:
        if equity > peak:
            peak = equity
        if peak <= 0:
            continue
        dd = (peak - equity) / peak
        if dd > worst:
            worst = dd
    return worst


def compute_statistics(
    *,
    initial_balance: Decimal,
    account: AccountState,
    fills: list[TradeFill],
    sell_fills: list[TradeFill],
    sell_entries: list[Decimal],
    equity_curve: list[Decimal],
    duration_seconds: int,
) -> dict[str, Decimal | int | str]:
    ending = account.equity
    total_return = (
        (ending - initial_balance) / initial_balance if initial_balance != 0 else Decimal("0")
    )
    wins = 0
    losses = 0
    for fill, entry in zip(sell_fills, sell_entries, strict=True):
        pnl = (fill.price - entry) * fill.quantity
        if pnl > 0:
            wins += 1
        elif pnl < 0:
            losses += 1
    closed = wins + losses
    win_rate = (Decimal(wins) / Decimal(closed)) if closed else Decimal("0")
    return {
        "starting_balance": format(initial_balance, "f"),
        "ending_balance": format(ending, "f"),
        "total_return": format(total_return, "f"),
        "realized_pnl": format(account.realized_pnl, "f"),
        "unrealized_pnl": format(account.unrealized_pnl, "f"),
        "trade_count": len(fills),
        "winning_trades": wins,
        "losing_trades": losses,
        "win_rate": format(win_rate, "f"),
        "total_fees": format(account.total_fees, "f"),
        "max_drawdown": format(max_drawdown(equity_curve), "f"),
        "duration_seconds": max(0, duration_seconds),
    }
