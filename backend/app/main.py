from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.history import router as history_router
from app.api.routes import router as api_router
from app.api.sessions import router as sessions_router
from app.api.ws import broadcast_tick_and_account, router as ws_router
from app.core.config import get_settings
from app.deps import get_state, init_state
from app.paper_wallet import save_paper_wallet
from db.session import init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def _market_loop() -> None:
    state = get_state()
    await state.market.connect()
    seed = await state.market.get_latest(state.settings.symbol)
    if seed is not None:
        state.engine.process_market_event(seed)
        await broadcast_tick_and_account()

    try:
        async for tick in state.market.subscribe(state.settings.symbol):
            fills = state.engine.process_market_event(tick)
            if fills:
                save_paper_wallet(state.engine)
            await broadcast_tick_and_account()
    except asyncio.CancelledError:
        raise
    finally:
        await state.market.disconnect()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    init_db(settings.database_url)
    init_state(settings)
    task = asyncio.create_task(_market_loop(), name="binance-market-loop")
    logger.info("Trading Playground API started (paper trading)")
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        logger.info("Trading Playground API stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Trading Playground", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    app.include_router(history_router)
    app.include_router(sessions_router)
    app.include_router(ws_router)
    return app


app = create_app()
