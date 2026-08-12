from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Literal
from uuid import uuid4


Symbol = Literal["BTCUSDT"]
DEFAULT_SYMBOL: Symbol = "BTCUSDT"


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class OrderStatus(str, Enum):
    NEW = "NEW"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid4())


@dataclass(frozen=True, slots=True)
class MarketTick:
    symbol: str
    ts: datetime
    mid: Decimal
    bid: Decimal | None = None
    ask: Decimal | None = None
    volume: Decimal | None = None
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None


@dataclass(frozen=True, slots=True)
class OrderRequest:
    symbol: str
    side: Side
    type: OrderType
    quantity: Decimal
    limit_price: Decimal | None = None


@dataclass(slots=True)
class Order:
    id: str
    symbol: str
    side: Side
    type: OrderType
    quantity: Decimal
    limit_price: Decimal | None
    status: OrderStatus
    created_at: datetime
    filled_at: datetime | None = None
    fill_price: Decimal | None = None
    fee: Decimal = field(default_factory=lambda: Decimal("0"))
    reject_reason: str | None = None


@dataclass(slots=True)
class Position:
    symbol: str
    quantity: Decimal = field(default_factory=lambda: Decimal("0"))
    avg_entry: Decimal | None = None


@dataclass(slots=True)
class AccountState:
    cash: Decimal
    position: Position
    equity: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    total_fees: Decimal
    mark_price: Decimal | None
    initial_balance: Decimal
    reserved_cash: Decimal = field(default_factory=lambda: Decimal("0"))


@dataclass(frozen=True, slots=True)
class TradeFill:
    order_id: str
    side: Side
    quantity: Decimal
    price: Decimal
    fee: Decimal
    ts: datetime
    symbol: str
    entry_price: Decimal | None = None


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    fee_bps: Decimal = Decimal("10")
    slippage_bps: Decimal = Decimal("5")
    initial_balance: Decimal = Decimal("10000")
