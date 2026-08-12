from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from db.models import TrainingSessionRow
from db.session import get_session_factory


def session_summary(row: TrainingSessionRow) -> dict[str, Any]:
    stats = row.statistics
    return {
        "id": row.id,
        "market": row.market,
        "interval": row.interval,
        "start_market_time": row.start_market_time.isoformat(),
        "end_market_time": row.end_market_time.isoformat() if row.end_market_time else None,
        "initial_balance": row.initial_balance,
        "replay_speed": row.replay_speed,
        "status": row.status,
        "created_at": row.created_at.isoformat(),
        "stopped_at": row.stopped_at.isoformat() if row.stopped_at else None,
        "statistics": None
        if stats is None
        else {
            "starting_balance": stats.starting_balance,
            "ending_balance": stats.ending_balance,
            "total_return": stats.total_return,
            "realized_pnl": stats.realized_pnl,
            "unrealized_pnl": stats.unrealized_pnl,
            "trade_count": stats.trade_count,
            "winning_trades": stats.winning_trades,
            "losing_trades": stats.losing_trades,
            "win_rate": stats.win_rate,
            "total_fees": stats.total_fees,
            "max_drawdown": stats.max_drawdown,
            "duration_seconds": stats.duration_seconds,
        },
    }


def list_sessions(limit: int = 50) -> list[dict[str, Any]]:
    factory = get_session_factory()
    with factory() as db:
        stmt = (
            select(TrainingSessionRow)
            .options(joinedload(TrainingSessionRow.statistics))
            .order_by(TrainingSessionRow.created_at.desc())
            .limit(limit)
        )
        rows = db.scalars(stmt).unique().all()
        return [session_summary(row) for row in rows]


def get_session(session_id: str) -> dict[str, Any] | None:
    factory = get_session_factory()
    with factory() as db:
        stmt = (
            select(TrainingSessionRow)
            .options(
                joinedload(TrainingSessionRow.statistics),
                joinedload(TrainingSessionRow.trades),
                joinedload(TrainingSessionRow.snapshots),
                joinedload(TrainingSessionRow.events),
            )
            .where(TrainingSessionRow.id == session_id)
        )
        row = db.scalars(stmt).unique().first()
        if row is None:
            return None
        payload = session_summary(row)
        payload["trades"] = [
            {
                "id": t.id,
                "order_id": t.order_id,
                "symbol": t.symbol,
                "side": t.side,
                "quantity": t.quantity,
                "price": t.price,
                "fee": t.fee,
                "ts": t.ts.isoformat(),
            }
            for t in sorted(row.trades, key=lambda x: x.ts)
        ]
        payload["snapshots"] = [
            {
                "market_ts": s.market_ts.isoformat(),
                "cash": s.cash,
                "equity": s.equity,
                "position_qty": s.position_qty,
                "avg_entry": s.avg_entry,
                "realized_pnl": s.realized_pnl,
                "unrealized_pnl": s.unrealized_pnl,
                "mark_price": s.mark_price,
            }
            for s in sorted(row.snapshots, key=lambda x: x.market_ts)
        ]
        payload["events"] = [
            {
                "id": e.id,
                "event_type": e.event_type,
                "market_ts": e.market_ts.isoformat(),
                "payload": e.payload,
            }
            for e in sorted(row.events, key=lambda x: x.market_ts)
        ]
        return payload
