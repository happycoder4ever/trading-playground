from __future__ import annotations

from decimal import Decimal

from engine.models import MarketTick, Side


class ExecutionModel:
    """Isolated fill-price logic so execution can grow more sophisticated later."""

    def calculate_fill_price(self, tick: MarketTick, side: Side) -> Decimal:
        raise NotImplementedError

    def calculate_fee(self, notional: Decimal) -> Decimal:
        raise NotImplementedError

    def can_fill_limit(self, tick: MarketTick, side: Side, limit_price: Decimal) -> bool:
        raise NotImplementedError

    def calculate_limit_fill_price(
        self,
        tick: MarketTick,
        side: Side,
        limit_price: Decimal,
    ) -> Decimal:
        raise NotImplementedError


class SimpleExecutionModel(ExecutionModel):
    """MVP execution: market at bid/ask, limits when price crosses, fee + slippage."""

    def __init__(
        self,
        fee_bps: Decimal = Decimal("10"),
        slippage_bps: Decimal = Decimal("5"),
    ) -> None:
        self.fee_bps = fee_bps
        self.slippage_bps = slippage_bps

    def calculate_fill_price(self, tick: MarketTick, side: Side) -> Decimal:
        slip = self.slippage_bps / Decimal("10000")
        if side is Side.BUY:
            if tick.ask is not None:
                return tick.ask
            return tick.mid * (Decimal("1") + slip)
        if tick.bid is not None:
            return tick.bid
        return tick.mid * (Decimal("1") - slip)

    def calculate_fee(self, notional: Decimal) -> Decimal:
        return (notional * self.fee_bps / Decimal("10000")).quantize(Decimal("0.00000001"))

    def can_fill_limit(self, tick: MarketTick, side: Side, limit_price: Decimal) -> bool:
        if side is Side.BUY:
            market = tick.ask if tick.ask is not None else tick.mid
            return market <= limit_price
        market = tick.bid if tick.bid is not None else tick.mid
        return market >= limit_price

    def calculate_limit_fill_price(
        self,
        tick: MarketTick,
        side: Side,
        limit_price: Decimal,
    ) -> Decimal:
        """Fill at the better of limit vs current bid/ask (price improvement)."""
        if side is Side.BUY:
            if tick.ask is not None and tick.ask <= limit_price:
                return tick.ask
            return limit_price
        if tick.bid is not None and tick.bid >= limit_price:
            return tick.bid
        return limit_price
