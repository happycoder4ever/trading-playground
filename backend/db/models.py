from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid4())


class TrainingSessionRow(Base):
    __tablename__ = "training_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    market: Mapped[str] = mapped_column(String(32), default="BTCUSDT")
    interval: Mapped[str] = mapped_column(String(8), default="1m")
    start_market_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_market_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    initial_balance: Mapped[str] = mapped_column(String(32))
    replay_speed: Mapped[float] = mapped_column(Float, default=1.0)
    simulation_settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="RUNNING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    events: Mapped[list[TrainingEventRow]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    snapshots: Mapped[list[AccountSnapshotRow]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    trades: Mapped[list[SessionTradeRow]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    statistics: Mapped[SessionStatisticsRow | None] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False
    )


class TrainingEventRow(Base):
    __tablename__ = "training_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(64))
    market_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    session: Mapped[TrainingSessionRow] = relationship(back_populates="events")


class AccountSnapshotRow(Base):
    __tablename__ = "account_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    market_ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    cash: Mapped[str] = mapped_column(String(32))
    equity: Mapped[str] = mapped_column(String(32))
    position_qty: Mapped[str] = mapped_column(String(32))
    avg_entry: Mapped[str | None] = mapped_column(String(32), nullable=True)
    realized_pnl: Mapped[str] = mapped_column(String(32))
    unrealized_pnl: Mapped[str] = mapped_column(String(32))
    mark_price: Mapped[str | None] = mapped_column(String(32), nullable=True)

    session: Mapped[TrainingSessionRow] = relationship(back_populates="snapshots")


class SessionTradeRow(Base):
    __tablename__ = "session_trades"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("training_sessions.id", ondelete="CASCADE"), index=True
    )
    order_id: Mapped[str] = mapped_column(String(36))
    symbol: Mapped[str] = mapped_column(String(32))
    side: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[str] = mapped_column(String(32))
    price: Mapped[str] = mapped_column(String(32))
    fee: Mapped[str] = mapped_column(String(32))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    session: Mapped[TrainingSessionRow] = relationship(back_populates="trades")


class SessionStatisticsRow(Base):
    __tablename__ = "session_statistics"

    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("training_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    starting_balance: Mapped[str] = mapped_column(String(32))
    ending_balance: Mapped[str] = mapped_column(String(32))
    total_return: Mapped[str] = mapped_column(String(32))
    realized_pnl: Mapped[str] = mapped_column(String(32))
    unrealized_pnl: Mapped[str] = mapped_column(String(32))
    trade_count: Mapped[int] = mapped_column(Integer)
    winning_trades: Mapped[int] = mapped_column(Integer)
    losing_trades: Mapped[int] = mapped_column(Integer)
    win_rate: Mapped[str] = mapped_column(String(32))
    total_fees: Mapped[str] = mapped_column(String(32))
    max_drawdown: Mapped[str] = mapped_column(String(32))
    duration_seconds: Mapped[int] = mapped_column(Integer)

    session: Mapped[TrainingSessionRow] = relationship(back_populates="statistics")


class PaperWalletRow(Base):
    """Singleton live paper account — survives API restarts and page reloads."""

    __tablename__ = "paper_wallet"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default="live")
    cash: Mapped[str] = mapped_column(String(32))
    position_qty: Mapped[str] = mapped_column(String(32), default="0")
    avg_entry: Mapped[str | None] = mapped_column(String(32), nullable=True)
    realized_pnl: Mapped[str] = mapped_column(String(32), default="0")
    total_fees: Mapped[str] = mapped_column(String(32), default="0")
    initial_balance: Mapped[str] = mapped_column(String(32))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
