from __future__ import annotations

from decimal import Decimal

from app.core.config import Settings, get_settings
from app.paper_wallet import ensure_paper_wallet
from app.replay import ReplaySession
from engine.models import SimulationConfig
from engine.trading_engine import TradingEngine
from market.binance_history import BinanceHistoryLoader
from market.live_binance import LiveBinanceProvider
from market.store import CandleStore


class AppState:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        config = SimulationConfig(
            fee_bps=Decimal(settings.fee_bps),
            slippage_bps=Decimal(settings.slippage_bps),
            initial_balance=Decimal(settings.initial_balance_usdt),
        )
        self.engine = TradingEngine(config=config, symbol=settings.symbol)
        self.market = LiveBinanceProvider(
            symbol=settings.symbol,
            ws_base=settings.binance_ws_base,
            rest_base=settings.binance_rest_base,
        )
        self.candle_store = CandleStore()
        self.history_loader = BinanceHistoryLoader(
            store=self.candle_store,
            rest_base=settings.binance_rest_base,
        )
        self.replay: ReplaySession | None = None


_state: AppState | None = None


def init_state(settings: Settings | None = None) -> AppState:
    global _state
    _state = AppState(settings or get_settings())
    try:
        ensure_paper_wallet(_state.engine)
    except Exception:
        # DB may not be ready in unit tests that never call init_db.
        pass
    return _state


def get_state() -> AppState:
    if _state is None:
        return init_state()
    return _state
