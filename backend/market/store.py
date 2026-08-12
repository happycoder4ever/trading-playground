from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from market.candles import Candle


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


class CandleStore:
    """In-memory historical candle store (TimescaleDB plugs in later)."""

    def __init__(self) -> None:
        self._candles: dict[tuple[str, str], list[Candle]] = {}

    def upsert_many(self, candles: list[Candle]) -> int:
        if not candles:
            return 0
        added = 0
        for candle in candles:
            key = (candle.symbol.upper(), candle.interval)
            series = self._candles.setdefault(key, [])
            ts = _aware(candle.ts)
            # Replace same timestamp if present.
            idx = next((i for i, c in enumerate(series) if _aware(c.ts) == ts), None)
            if idx is None:
                series.append(
                    Candle(
                        symbol=candle.symbol.upper(),
                        interval=candle.interval,
                        ts=ts,
                        open=candle.open,
                        high=candle.high,
                        low=candle.low,
                        close=candle.close,
                        volume=candle.volume,
                    )
                )
                added += 1
            else:
                series[idx] = Candle(
                    symbol=candle.symbol.upper(),
                    interval=candle.interval,
                    ts=ts,
                    open=candle.open,
                    high=candle.high,
                    low=candle.low,
                    close=candle.close,
                    volume=candle.volume,
                )
            series.sort(key=lambda c: _aware(c.ts))
        return added

    def count(self, symbol: str, interval: str) -> int:
        return len(self._candles.get((symbol.upper(), interval), []))

    def range(self, symbol: str, interval: str) -> tuple[datetime, datetime] | None:
        series = self._candles.get((symbol.upper(), interval), [])
        if not series:
            return None
        return _aware(series[0].ts), _aware(series[-1].ts)

    def slice_from(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: datetime | None = None,
        *,
        end_exclusive: bool = False,
    ) -> list[Candle]:
        series = self._candles.get((symbol.upper(), interval), [])
        start_aware = _aware(start)
        end_aware = _aware(end) if end is not None else None
        out: list[Candle] = []
        for candle in series:
            ts = _aware(candle.ts)
            if ts < start_aware:
                continue
            if end_aware is not None:
                if end_exclusive and ts >= end_aware:
                    break
                if not end_exclusive and ts > end_aware:
                    break
            out.append(candle)
        return out

    def slice_lookback(
        self,
        symbol: str,
        interval: str,
        as_of: datetime,
        lookback_hours: int,
    ) -> list[Candle]:
        as_of_aware = _aware(as_of)
        from datetime import timedelta

        start = as_of_aware - timedelta(hours=lookback_hours)
        return self.slice_from(
            symbol, interval, start, as_of_aware, end_exclusive=True
        )

    def clear(self, symbol: str | None = None, interval: str | None = None) -> None:
        if symbol is None:
            self._candles.clear()
            return
        if interval is None:
            for key in list(self._candles):
                if key[0] == symbol.upper():
                    del self._candles[key]
            return
        self._candles.pop((symbol.upper(), interval), None)
