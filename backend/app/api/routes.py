from __future__ import annotations

from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.serializers import account_to_dict, order_to_dict
from app.api.ws import broadcast_tick_and_account
from app.deps import get_state
from app.paper_wallet import save_paper_wallet
from engine.models import OrderRequest, OrderType, Side

router = APIRouter(prefix="/api")


class CreateOrderBody(BaseModel):
    side: Side
    type: OrderType = OrderType.MARKET
    quantity: str = Field(..., description="BTC quantity as decimal string")
    limit_price: str | None = None


class TopUpBody(BaseModel):
    amount: str = Field(..., description="USDT amount to add (blind top-up)")


def _order_response(order) -> dict:
    state = get_state()
    payload = order_to_dict(order)
    payload["account"] = account_to_dict(state.engine.get_account_state())
    payload["open_orders"] = [order_to_dict(o) for o in state.engine.get_open_orders()]
    return payload


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/account")
async def get_account() -> dict:
    state = get_state()
    return account_to_dict(state.engine.get_account_state())


@router.post("/account/topup")
async def topup_account(body: TopUpBody) -> dict:
    """Blind top-up: add USDT cash without resetting positions or realized P&L."""
    state = get_state()
    try:
        amount = Decimal(body.amount)
    except (InvalidOperation, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid amount") from exc
    try:
        account = state.engine.top_up(amount)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    save_paper_wallet(state.engine)
    await broadcast_tick_and_account()
    return account_to_dict(account)


@router.get("/orders")
async def list_orders() -> dict:
    state = get_state()
    return {
        "orders": [order_to_dict(o) for o in state.engine.get_orders()],
        "open_orders": [order_to_dict(o) for o in state.engine.get_open_orders()],
    }


@router.post("/orders")
async def create_order(body: CreateOrderBody) -> dict:
    state = get_state()
    try:
        qty = Decimal(body.quantity)
    except (InvalidOperation, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid quantity") from exc

    limit_price = None
    if body.limit_price is not None:
        try:
            limit_price = Decimal(body.limit_price)
        except (InvalidOperation, TypeError) as exc:
            raise HTTPException(status_code=400, detail="Invalid limit_price") from exc

    order = state.engine.submit_order(
        OrderRequest(
            symbol=state.settings.symbol,
            side=body.side,
            type=body.type,
            quantity=qty,
            limit_price=limit_price,
        )
    )
    save_paper_wallet(state.engine)
    payload = _order_response(order)
    await broadcast_tick_and_account()
    if order.status.value == "REJECTED":
        raise HTTPException(status_code=400, detail=payload)
    return payload


@router.delete("/orders/{order_id}")
async def cancel_order(order_id: str) -> dict:
    state = get_state()
    try:
        order = state.engine.cancel_order(order_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Order not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    save_paper_wallet(state.engine)
    payload = _order_response(order)
    await broadcast_tick_and_account()
    return payload
