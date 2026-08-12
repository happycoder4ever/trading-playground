from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from db.models import PaperWalletRow
from db.session import get_session_factory
from engine.trading_engine import TradingEngine

WALLET_ID = "live"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def load_paper_wallet(engine: TradingEngine) -> bool:
    """Restore live engine balances from SQLite. Returns True if a row existed."""
    Session = get_session_factory()
    with Session() as session:
        row = session.get(PaperWalletRow, WALLET_ID)
        if row is None:
            return False
        engine.restore_wallet(
            cash=Decimal(row.cash),
            position_qty=Decimal(row.position_qty),
            avg_entry=Decimal(row.avg_entry) if row.avg_entry else None,
            realized_pnl=Decimal(row.realized_pnl),
            total_fees=Decimal(row.total_fees),
            initial_balance=Decimal(row.initial_balance),
        )
        return True


def save_paper_wallet(engine: TradingEngine) -> None:
    """Persist live wallet. Reserved buy cash is folded into cash so open limits
    can be dropped on restart without losing money."""
    snap = engine.export_wallet()
    Session = get_session_factory()
    with Session() as session:
        row = session.get(PaperWalletRow, WALLET_ID)
        if row is None:
            row = PaperWalletRow(id=WALLET_ID)
            session.add(row)
        row.cash = format(snap["cash"], "f")
        row.position_qty = format(snap["position_qty"], "f")
        row.avg_entry = (
            format(snap["avg_entry"], "f") if snap["avg_entry"] is not None else None
        )
        row.realized_pnl = format(snap["realized_pnl"], "f")
        row.total_fees = format(snap["total_fees"], "f")
        row.initial_balance = format(snap["initial_balance"], "f")
        row.updated_at = _now()
        session.commit()


def ensure_paper_wallet(engine: TradingEngine) -> None:
    if not load_paper_wallet(engine):
        save_paper_wallet(engine)
