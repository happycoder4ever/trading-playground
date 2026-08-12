from __future__ import annotations

from decimal import Decimal

from engine.execution import ExecutionModel, SimpleExecutionModel
from engine.models import (
    DEFAULT_SYMBOL,
    AccountState,
    MarketTick,
    Order,
    OrderRequest,
    OrderStatus,
    OrderType,
    Position,
    Side,
    SimulationConfig,
    TradeFill,
    new_id,
    utc_now,
)
from engine.pnl import build_account_state


class TradingEngine:
    """Shared paper-trading engine for live and historical modes."""

    def __init__(
        self,
        config: SimulationConfig | None = None,
        execution: ExecutionModel | None = None,
        symbol: str = DEFAULT_SYMBOL,
    ) -> None:
        self.config = config or SimulationConfig()
        self.execution = execution or SimpleExecutionModel(
            fee_bps=self.config.fee_bps,
            slippage_bps=self.config.slippage_bps,
        )
        self.symbol = symbol
        self._cash = self.config.initial_balance
        self._position = Position(symbol=symbol)
        self._realized_pnl = Decimal("0")
        self._total_fees = Decimal("0")
        self._mark_price: Decimal | None = None
        self._last_tick: MarketTick | None = None
        self._orders: dict[str, Order] = {}
        self._open_order_ids: list[str] = []
        self._fills: list[TradeFill] = []
        self._reserved_cash: dict[str, Decimal] = {}
        self._reserved_qty: dict[str, Decimal] = {}

    def process_market_event(self, tick: MarketTick) -> list[TradeFill]:
        if tick.symbol != self.symbol:
            return []
        self._last_tick = tick
        self._mark_price = tick.mid
        return self._match_open_limits(tick)

    def submit_order(self, request: OrderRequest) -> Order:
        now = utc_now()
        order = Order(
            id=new_id(),
            symbol=request.symbol,
            side=request.side,
            type=request.type,
            quantity=request.quantity,
            limit_price=request.limit_price,
            status=OrderStatus.NEW,
            created_at=now,
        )
        self._orders[order.id] = order

        if request.symbol != self.symbol:
            return self._reject(order, "Unsupported symbol")
        if request.quantity <= 0:
            return self._reject(order, "Quantity must be positive")
        if self._last_tick is None or self._mark_price is None:
            return self._reject(order, "No market data available")

        if request.type is OrderType.MARKET:
            return self._execute_market(order, request)
        if request.type is OrderType.LIMIT:
            return self._accept_limit(order, request)
        return self._reject(order, f"Unsupported order type: {request.type}")

    def cancel_order(self, order_id: str) -> Order:
        order = self._orders.get(order_id)
        if order is None:
            raise KeyError(f"Unknown order: {order_id}")
        if order.status is not OrderStatus.NEW:
            raise ValueError(f"Cannot cancel order in status {order.status.value}")
        self._release_reservation(order_id)
        order.status = OrderStatus.CANCELLED
        if order_id in self._open_order_ids:
            self._open_order_ids.remove(order_id)
        return order

    def get_account_state(self) -> AccountState:
        reserved = sum(self._reserved_cash.values(), Decimal("0"))
        return build_account_state(
            cash=self._cash,
            position=self._position,
            realized=self._realized_pnl,
            total_fees=self._total_fees,
            mark_price=self._mark_price,
            initial_balance=self.config.initial_balance,
            reserved_cash=reserved,
        )

    def get_open_orders(self) -> list[Order]:
        return [
            self._orders[oid]
            for oid in self._open_order_ids
            if oid in self._orders and self._orders[oid].status is OrderStatus.NEW
        ]

    def get_orders(self) -> list[Order]:
        return sorted(self._orders.values(), key=lambda o: o.created_at)

    def get_fills(self) -> list[TradeFill]:
        return list(self._fills)

    def get_last_tick(self) -> MarketTick | None:
        return self._last_tick

    def available_position(self) -> Decimal:
        reserved = sum(self._reserved_qty.values(), Decimal("0"))
        return self._position.quantity - reserved

    def top_up(self, amount: Decimal) -> AccountState:
        """Blind top-up: add cash without resetting positions or P&L."""
        if amount <= 0:
            raise ValueError("Top-up amount must be positive")
        self._cash += amount
        self.config = SimulationConfig(
            fee_bps=self.config.fee_bps,
            slippage_bps=self.config.slippage_bps,
            initial_balance=self.config.initial_balance + amount,
        )
        return self.get_account_state()

    def export_wallet(self) -> dict[str, Decimal | None]:
        """Snapshot for persistence. Reserved buy cash is folded back into cash."""
        reserved_cash = sum(self._reserved_cash.values(), Decimal("0"))
        return {
            "cash": self._cash + reserved_cash,
            "position_qty": self._position.quantity,
            "avg_entry": self._position.avg_entry,
            "realized_pnl": self._realized_pnl,
            "total_fees": self._total_fees,
            "initial_balance": self.config.initial_balance,
        }

    def restore_wallet(
        self,
        *,
        cash: Decimal,
        position_qty: Decimal,
        avg_entry: Decimal | None,
        realized_pnl: Decimal,
        total_fees: Decimal,
        initial_balance: Decimal,
    ) -> None:
        """Replace balances from storage. Open orders / reservations are cleared."""
        self._orders.clear()
        self._open_order_ids.clear()
        self._reserved_cash.clear()
        self._reserved_qty.clear()
        self._fills.clear()
        self._cash = cash
        self._position = Position(
            symbol=self.symbol,
            quantity=position_qty,
            avg_entry=avg_entry if position_qty > 0 else None,
        )
        self._realized_pnl = realized_pnl
        self._total_fees = total_fees
        self.config = SimulationConfig(
            fee_bps=self.config.fee_bps,
            slippage_bps=self.config.slippage_bps,
            initial_balance=initial_balance,
        )

    def _execute_market(self, order: Order, request: OrderRequest) -> Order:
        assert self._last_tick is not None
        fill_price = self.execution.calculate_fill_price(self._last_tick, request.side)
        return self._fill_order(order, fill_price, reserved_cash=None)

    def _accept_limit(self, order: Order, request: OrderRequest) -> Order:
        if request.limit_price is None or request.limit_price <= 0:
            return self._reject(order, "Limit price must be positive")

        assert self._last_tick is not None
        # If already marketable, fill immediately at limit execution price.
        if self.execution.can_fill_limit(
            self._last_tick, request.side, request.limit_price
        ):
            fill_price = self.execution.calculate_limit_fill_price(
                self._last_tick, request.side, request.limit_price
            )
            return self._fill_order(order, fill_price, reserved_cash=None)

        if request.side is Side.BUY:
            notional = request.limit_price * request.quantity
            fee = self.execution.calculate_fee(notional)
            reserve = notional + fee
            if reserve > self._cash:
                return self._reject(order, "Insufficient cash")
            self._cash -= reserve
            self._reserved_cash[order.id] = reserve
        else:
            if request.quantity > self.available_position():
                return self._reject(order, "Insufficient position")
            self._reserved_qty[order.id] = request.quantity

        self._open_order_ids.append(order.id)
        return order

    def _match_open_limits(self, tick: MarketTick) -> list[TradeFill]:
        fills: list[TradeFill] = []
        for order_id in list(self._open_order_ids):
            order = self._orders.get(order_id)
            if order is None or order.status is not OrderStatus.NEW:
                continue
            if order.limit_price is None:
                continue
            if not self.execution.can_fill_limit(tick, order.side, order.limit_price):
                continue
            fill_price = self.execution.calculate_limit_fill_price(
                tick, order.side, order.limit_price
            )
            reserved = self._reserved_cash.get(order_id)
            filled = self._fill_order(order, fill_price, reserved_cash=reserved)
            if filled.status is OrderStatus.FILLED:
                fill = self._fills[-1]
                fills.append(fill)
                if order_id in self._open_order_ids:
                    self._open_order_ids.remove(order_id)
        return fills

    def _fill_order(
        self,
        order: Order,
        fill_price: Decimal,
        reserved_cash: Decimal | None,
    ) -> Order:
        qty = order.quantity
        notional = fill_price * qty
        fee = self.execution.calculate_fee(notional)
        now = utc_now()

        entry_price: Decimal | None = None
        if order.side is Side.BUY:
            cost = notional + fee
            if reserved_cash is not None:
                if cost > reserved_cash:
                    # Should be rare with limit <= reserve price; top up if cash allows.
                    extra = cost - reserved_cash
                    if extra > self._cash:
                        return self._reject(order, "Insufficient cash to complete fill")
                    self._cash -= extra
                else:
                    self._cash += reserved_cash - cost
                self._reserved_cash.pop(order.id, None)
            else:
                if cost > self._cash:
                    return self._reject(order, "Insufficient cash")
                self._cash -= cost
            self._apply_buy(qty, fill_price)
        else:
            # Sell: reserved qty or free position
            if order.id in self._reserved_qty:
                self._reserved_qty.pop(order.id, None)
            elif qty > self._position.quantity:
                return self._reject(order, "Insufficient position")
            proceeds = notional - fee
            if proceeds < 0:
                return self._reject(order, "Fee exceeds proceeds")
            entry_price = self._position.avg_entry
            self._apply_sell(qty, fill_price)
            self._cash += proceeds

        self._total_fees += fee
        order.status = OrderStatus.FILLED
        order.filled_at = now
        order.fill_price = fill_price
        order.fee = fee

        fill = TradeFill(
            order_id=order.id,
            side=order.side,
            quantity=qty,
            price=fill_price,
            fee=fee,
            ts=now,
            symbol=order.symbol,
            entry_price=entry_price,
        )
        self._fills.append(fill)
        return order

    def _release_reservation(self, order_id: str) -> None:
        reserved = self._reserved_cash.pop(order_id, None)
        if reserved is not None:
            self._cash += reserved
        self._reserved_qty.pop(order_id, None)

    def _reject(self, order: Order, reason: str) -> Order:
        self._release_reservation(order.id)
        if order.id in self._open_order_ids:
            self._open_order_ids.remove(order.id)
        order.status = OrderStatus.REJECTED
        order.reject_reason = reason
        return order

    def _apply_buy(self, qty: Decimal, price: Decimal) -> None:
        pos = self._position
        if pos.quantity == 0 or pos.avg_entry is None:
            pos.avg_entry = price
            pos.quantity = qty
            return
        total_cost = pos.avg_entry * pos.quantity + price * qty
        pos.quantity += qty
        pos.avg_entry = total_cost / pos.quantity

    def _apply_sell(self, qty: Decimal, price: Decimal) -> None:
        pos = self._position
        assert pos.avg_entry is not None
        self._realized_pnl += (price - pos.avg_entry) * qty
        pos.quantity -= qty
        if pos.quantity == 0:
            pos.avg_entry = None
