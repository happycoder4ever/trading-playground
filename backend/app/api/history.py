from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.serializers import account_to_dict, candle_to_dict, order_to_dict, tick_to_dict
from app.api.ws import broadcast_replay_update
from app.deps import get_state
from app.replay import ReplaySession
from engine.clock import ALLOWED_SPEEDS

router = APIRouter(prefix="/api")


class IngestBody(BaseModel):
    symbol: str = "BTCUSDT"
    interval: str = "1m"
    start: datetime
    end: datetime | None = None


class ReplayStartBody(BaseModel):
    symbol: str = "BTCUSDT"
    interval: str = "1m"
    start: datetime
    speed: float = 1.0
    initial_balance: str | None = None
    pace: bool = True
    lookback_hours: int | None = None


class ReplaySpeedBody(BaseModel):
    speed: float = Field(..., description="One of 0.5, 1, 2, 5, 10")


class ReplayOrderBody(BaseModel):
    side: str
    type: str = "MARKET"
    quantity: str
    limit_price: str | None = None


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def _replay_payload(lookback: list | None = None) -> dict:
    state = get_state()
    if state.replay is None:
        return {
            "active": False,
            "status": None,
            "account": None,
            "tick": None,
            "open_orders": [],
            "lookback_candles": [],
        }
    session = state.replay
    tick = session.engine.get_last_tick()
    candles = lookback
    if candles is None:
        candles = [candle_to_dict(c) for c in getattr(session, "lookback_candles", [])]
    return {
        "active": True,
        "status": session.status,
        "account": account_to_dict(session.engine.get_account_state()),
        "tick": tick_to_dict(tick) if tick else None,
        "open_orders": [order_to_dict(o) for o in session.engine.get_open_orders()],
        "lookback_candles": candles,
    }


async def _ensure_candles(
    *,
    symbol: str,
    interval: str,
    start: datetime,
    end: datetime | None = None,
) -> None:
    state = get_state()
    existing = state.candle_store.slice_from(symbol, interval, start, end)
    if not existing:
        await state.history_loader.ingest(
            symbol=symbol,
            interval=interval,
            start=start,
            end=end,
        )


@router.get("/history/range")
async def history_range(symbol: str = "BTCUSDT", interval: str = "1m") -> dict:
    state = get_state()
    span = state.candle_store.range(symbol, interval)
    return {
        "symbol": symbol.upper(),
        "interval": interval,
        "count": state.candle_store.count(symbol, interval),
        "start": span[0].isoformat() if span else None,
        "end": span[1].isoformat() if span else None,
        "lookback_hours": state.settings.lookback_hours,
    }


@router.get("/history/candles")
async def history_candles(
    symbol: str = "BTCUSDT",
    interval: str = "1m",
    as_of: datetime | None = None,
    lookback_hours: int | None = None,
) -> dict:
    """Return OHLC lookback ending at `as_of` (default: now). Used to seed charts."""
    state = get_state()
    hours = lookback_hours or state.settings.lookback_hours
    end = _aware(as_of or datetime.now(timezone.utc))
    start = end - timedelta(hours=hours)
    try:
        await _ensure_candles(symbol=symbol, interval=interval, start=start, end=end)
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Binance candle fetch failed: {exc}"
        ) from exc

    candles = state.candle_store.slice_lookback(symbol, interval, end, hours)
    if not candles:
        raise HTTPException(
            status_code=404,
            detail="No lookback candles available for the requested window",
        )
    return {
        "symbol": symbol.upper(),
        "interval": interval,
        "lookback_hours": hours,
        "as_of": end.isoformat(),
        "count": len(candles),
        "candles": [candle_to_dict(c) for c in candles],
    }


@router.post("/history/ingest")
async def history_ingest(body: IngestBody) -> dict:
    state = get_state()
    try:
        result = await state.history_loader.ingest(
            symbol=body.symbol,
            interval=body.interval,
            start=body.start,
            end=body.end,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Binance ingest failed: {exc}") from exc
    return result


@router.get("/replay/status")
async def replay_status() -> dict:
    return _replay_payload()


@router.post("/replay/start")
async def replay_start(body: ReplayStartBody) -> dict:
    state = get_state()
    if body.speed not in ALLOWED_SPEEDS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported speed. Allowed: {ALLOWED_SPEEDS}",
        )
    if state.replay is not None and state.replay.clock.state.value in {
        "RUNNING",
        "PAUSED",
    }:
        raise HTTPException(status_code=409, detail="Replay already active; stop it first")

    if state.replay is not None:
        state.replay.stop()
        await state.replay.wait_closed()
        state.replay = None

    balance = Decimal(state.settings.initial_balance_usdt)
    if body.initial_balance is not None:
        try:
            balance = Decimal(body.initial_balance)
        except (InvalidOperation, TypeError) as exc:
            raise HTTPException(status_code=400, detail="Invalid initial_balance") from exc

    lookback_hours = body.lookback_hours or state.settings.lookback_hours
    start = _aware(body.start)
    lookback_start = start - timedelta(hours=lookback_hours)

    try:
        await _ensure_candles(
            symbol=body.symbol,
            interval=body.interval,
            start=lookback_start,
            end=None,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to load lookback history: {exc}",
        ) from exc

    lookback = state.candle_store.slice_lookback(
        body.symbol, body.interval, start, lookback_hours
    )
    if not lookback:
        raise HTTPException(
            status_code=400,
            detail=(
                f"No lookback candles before start ({lookback_hours}h). "
                "Pick a later start time with available Binance history."
            ),
        )

    available = state.candle_store.slice_from(body.symbol, body.interval, start)
    if not available:
        raise HTTPException(
            status_code=400,
            detail="No candles available from the requested start time forward.",
        )

    try:
        session = ReplaySession(
            store=state.candle_store,
            symbol=body.symbol,
            interval=body.interval,
            start=start,
            speed=body.speed,
            initial_balance=balance,
            fee_bps=Decimal(state.settings.fee_bps),
            slippage_bps=Decimal(state.settings.slippage_bps),
            pace=body.pace,
            on_update=broadcast_replay_update,
            lookback_candles=lookback,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    state.replay = session
    await session.start()
    return _replay_payload([candle_to_dict(c) for c in lookback])


@router.post("/replay/pause")
async def replay_pause() -> dict:
    state = get_state()
    if state.replay is None:
        raise HTTPException(status_code=404, detail="No active replay")
    state.replay.pause()
    await broadcast_replay_update()
    return _replay_payload()


@router.post("/replay/resume")
async def replay_resume() -> dict:
    state = get_state()
    if state.replay is None:
        raise HTTPException(status_code=404, detail="No active replay")
    try:
        state.replay.resume()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_replay_update()
    return _replay_payload()


@router.post("/replay/stop")
async def replay_stop() -> dict:
    state = get_state()
    if state.replay is None:
        raise HTTPException(status_code=404, detail="No active replay")
    session = state.replay
    session.stop()
    await session.wait_closed()
    saved = session.save_if_needed()
    payload = _replay_payload()
    payload["saved"] = saved
    state.replay = None
    await broadcast_replay_update()
    return payload


@router.post("/replay/speed")
async def replay_speed(body: ReplaySpeedBody) -> dict:
    state = get_state()
    if state.replay is None:
        raise HTTPException(status_code=404, detail="No active replay")
    try:
        state.replay.set_speed(body.speed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await broadcast_replay_update()
    return _replay_payload()


@router.post("/replay/orders")
async def replay_create_order(body: ReplayOrderBody) -> dict:
    from engine.models import OrderRequest, OrderType, Side

    state = get_state()
    if state.replay is None:
        raise HTTPException(status_code=404, detail="No active replay")
    try:
        qty = Decimal(body.quantity)
        side = Side(body.side)
        otype = OrderType(body.type)
        limit_price = Decimal(body.limit_price) if body.limit_price else None
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid order: {exc}") from exc

    order = state.replay.engine.submit_order(
        OrderRequest(
            symbol=state.replay.symbol,
            side=side,
            type=otype,
            quantity=qty,
            limit_price=limit_price,
        )
    )
    state.replay.note_order(order)
    payload = order_to_dict(order)
    payload["account"] = account_to_dict(state.replay.engine.get_account_state())
    payload["open_orders"] = [
        order_to_dict(o) for o in state.replay.engine.get_open_orders()
    ]
    await broadcast_replay_update()
    if order.status.value == "REJECTED":
        raise HTTPException(status_code=400, detail=payload)
    return payload


@router.delete("/replay/orders/{order_id}")
async def replay_cancel_order(order_id: str) -> dict:
    state = get_state()
    if state.replay is None:
        raise HTTPException(status_code=404, detail="No active replay")
    try:
        order = state.replay.engine.cancel_order(order_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Order not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    state.replay.note_order(order)
    payload = order_to_dict(order)
    payload["account"] = account_to_dict(state.replay.engine.get_account_state())
    payload["open_orders"] = [
        order_to_dict(o) for o in state.replay.engine.get_open_orders()
    ]
    await broadcast_replay_update()
    return payload
