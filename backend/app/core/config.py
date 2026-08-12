from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_host: str = "127.0.0.1"
    api_port: int = 8080
    cors_origins: str = "http://localhost:3000"
    initial_balance_usdt: str = "10000"
    fee_bps: str = "10"
    slippage_bps: str = "5"
    symbol: str = "BTCUSDT"
    binance_ws_base: str = "wss://stream.binance.com:9443/ws"
    binance_rest_base: str = "https://api.binance.com"
    lookback_hours: int = 24
    database_url: str = "sqlite:///./data/trading_playground.db"
    redis_url: str = "redis://localhost:6379/0"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
