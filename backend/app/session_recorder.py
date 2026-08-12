from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from app.api.serializers import account_to_dict, order_to_dict, tick_to_dict
from db.models import (
    AccountSnapshotRow,
    SessionStatisticsRow,
    SessionTradeRow,
    TrainingEventRow,
    TrainingSessionRow,
)
from db.session import get_session_factory
from engine.models import AccountState, MarketTick, Order, TradeFill, utc_now
from engine.statistics import compute_statistics


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@dataclass
class SessionRecorder:
    """Buffers session data in memory and flushes to DB on stop."""

    session_id: str
    market: str
    interval: str
    start_market_time: datetime
    initial_balance: Decimal
    replay_speed: float
    settings: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    snapshots: list[dict[str, Any]] = field(default_factory=list)
    trades: list[dict[str, Any]] = field(default_factory=list)
    equity_curve: list[Decimal] = field(default_factory=list)
    fills: list[TradeFill] = field(default_factory=list)
    sell_fills: list[TradeFill] = field(default_factory=list)
    sell_entries: list[Decimal] = field(default_factory=list)
    created_at: datetime = field(default_factory=utc_now)
    _last_snapshot_ts: datetime | None = None

    @classmethod
    def create(
        cls,
        *,
        market: str,
        interval: str,
        start_market_time: datetime,
        initial_balance: Decimal,
        replay_speed: float,
        settings: dict[str, Any] | None = None,
    ) -> SessionRecorder:
        session_id = str(uuid4())
        recorder = cls(
            session_id=session_id,
            market=market,
            interval=interval,
            start_market_time=_aware(start_market_time),
            initial_balance=initial_balance,
            replay_speed=replay_speed,
            settings=settings or {},
        )
        factory = get_session_factory()
        with factory() as db:
            db.add(
                TrainingSessionRow(
                    id=session_id,
                    market=market,
                    interval=interval,
                    start_market_time=recorder.start_market_time,
                    initial_balance=format(initial_balance, "f"),
                    replay_speed=replay_speed,
                    simulation_settings=recorder.settings,
                    status="RUNNING",
                    created_at=recorder.created_at,
                )
            )
            db.commit()
        return recorder

    def record_tick(self, tick: MarketTick, account: AccountState) -> None:
        market_ts = _aware(tick.ts)
        # Snapshot every tick for reconstructability (1m bars stay manageable).
        if self._last_snapshot_ts == market_ts:
            return
        self._last_snapshot_ts = market_ts
        self.snapshots.append(
            {
                "id": str(uuid4()),
                "market_ts": market_ts,
                "cash": format(account.cash, "f"),
                "equity": format(account.equity, "f"),
                "position_qty": format(account.position.quantity, "f"),
                "avg_entry": format(account.position.avg_entry, "f")
                if account.position.avg_entry is not None
                else None,
                "realized_pnl": format(account.realized_pnl, "f"),
                "unrealized_pnl": format(account.unrealized_pnl, "f"),
                "mark_price": format(account.mark_price, "f")
                if account.mark_price is not None
                else None,
            }
        )
        self.equity_curve.append(account.equity)
        self.events.append(
            {
                "id": str(uuid4()),
                "event_type": "market_tick",
                "market_ts": market_ts,
                "payload": {"tick": tick_to_dict(tick)},
                "created_at": utc_now(),
            }
        )

    def record_order(self, order: Order, account: AccountState, market_ts: datetime) -> None:
        self.events.append(
            {
                "id": str(uuid4()),
                "event_type": f"order_{order.status.value.lower()}",
                "market_ts": _aware(market_ts),
                "payload": {
                    "order": order_to_dict(order),
                    "account": account_to_dict(account),
                },
                "created_at": utc_now(),
            }
        )

    def record_fill(
        self,
        fill: TradeFill,
        *,
        entry_before_sell: Decimal | None,
        account: AccountState,
    ) -> None:
        from engine.models import Side

        self.fills.append(fill)
        if fill.side is Side.SELL:
            self.sell_fills.append(fill)
            self.sell_entries.append(
                entry_before_sell or fill.entry_price or Decimal("0")
            )
        self.trades.append(
            {
                "id": str(uuid4()),
                "order_id": fill.order_id,
                "symbol": fill.symbol,
                "side": fill.side.value,
                "quantity": format(fill.quantity, "f"),
                "price": format(fill.price, "f"),
                "fee": format(fill.fee, "f"),
                "ts": _aware(fill.ts),
            }
        )
        self.events.append(
            {
                "id": str(uuid4()),
                "event_type": "order_filled",
                "market_ts": _aware(fill.ts),
                "payload": {
                    "fill": {
                        "order_id": fill.order_id,
                        "side": fill.side.value,
                        "quantity": format(fill.quantity, "f"),
                        "price": format(fill.price, "f"),
                        "fee": format(fill.fee, "f"),
                        "ts": fill.ts.isoformat(),
                    },
                    "account": account_to_dict(account),
                },
                "created_at": utc_now(),
            }
        )

    def finalize(self, account: AccountState, end_market_time: datetime | None) -> dict[str, Any]:
        end_ts = _aware(end_market_time or utc_now())
        duration = int((end_ts - self.start_market_time).total_seconds())
        stats = compute_statistics(
            initial_balance=self.initial_balance,
            account=account,
            fills=self.fills,
            sell_fills=self.sell_fills,
            sell_entries=self.sell_entries,
            equity_curve=self.equity_curve,
            duration_seconds=duration,
        )
        stopped_at = utc_now()
        factory = get_session_factory()
        with factory() as db:
            row = db.get(TrainingSessionRow, self.session_id)
            if row is None:
                raise RuntimeError(f"Missing session row {self.session_id}")
            row.end_market_time = end_ts
            row.status = "STOPPED"
            row.stopped_at = stopped_at

            for snap in self.snapshots:
                db.add(
                    AccountSnapshotRow(
                        id=snap["id"],
                        session_id=self.session_id,
                        market_ts=snap["market_ts"],
                        cash=snap["cash"],
                        equity=snap["equity"],
                        position_qty=snap["position_qty"],
                        avg_entry=snap["avg_entry"],
                        realized_pnl=snap["realized_pnl"],
                        unrealized_pnl=snap["unrealized_pnl"],
                        mark_price=snap["mark_price"],
                    )
                )
            for event in self.events:
                # Skip raw market ticks in DB to keep size reasonable; snapshots cover equity.
                if event["event_type"] == "market_tick":
                    continue
                db.add(
                    TrainingEventRow(
                        id=event["id"],
                        session_id=self.session_id,
                        event_type=event["event_type"],
                        market_ts=event["market_ts"],
                        payload=event["payload"],
                        created_at=event["created_at"],
                    )
                )
            for trade in self.trades:
                db.add(
                    SessionTradeRow(
                        id=trade["id"],
                        session_id=self.session_id,
                        order_id=trade["order_id"],
                        symbol=trade["symbol"],
                        side=trade["side"],
                        quantity=trade["quantity"],
                        price=trade["price"],
                        fee=trade["fee"],
                        ts=trade["ts"],
                    )
                )
            db.add(
                SessionStatisticsRow(
                    session_id=self.session_id,
                    starting_balance=str(stats["starting_balance"]),
                    ending_balance=str(stats["ending_balance"]),
                    total_return=str(stats["total_return"]),
                    realized_pnl=str(stats["realized_pnl"]),
                    unrealized_pnl=str(stats["unrealized_pnl"]),
                    trade_count=int(stats["trade_count"]),
                    winning_trades=int(stats["winning_trades"]),
                    losing_trades=int(stats["losing_trades"]),
                    win_rate=str(stats["win_rate"]),
                    total_fees=str(stats["total_fees"]),
                    max_drawdown=str(stats["max_drawdown"]),
                    duration_seconds=int(stats["duration_seconds"]),
                )
            )
            db.commit()

        return {
            "session_id": self.session_id,
            "status": "STOPPED",
            "statistics": stats,
            "trade_count": len(self.trades),
            "snapshot_count": len(self.snapshots),
            "event_count": len([e for e in self.events if e["event_type"] != "market_tick"]),
        }
