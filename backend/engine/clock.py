from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class ClockState(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"


ALLOWED_SPEEDS: tuple[float, ...] = (0.5, 1.0, 2.0, 5.0, 10.0)


@dataclass
class ReplayClock:
    """Simulated market clock for historical replay."""

    speed: float = 1.0
    state: ClockState = ClockState.IDLE
    current_time: datetime | None = None
    _allowed_speeds: tuple[float, ...] = field(default=ALLOWED_SPEEDS, repr=False)

    def start(self, at: datetime) -> None:
        self.current_time = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
        self.state = ClockState.RUNNING

    def pause(self) -> None:
        if self.state is ClockState.RUNNING:
            self.state = ClockState.PAUSED

    def resume(self) -> None:
        if self.state is ClockState.PAUSED:
            self.state = ClockState.RUNNING

    def stop(self) -> None:
        self.state = ClockState.STOPPED

    def set_speed(self, speed: float) -> None:
        if speed not in self._allowed_speeds:
            raise ValueError(f"Unsupported replay speed: {speed}")
        self.speed = speed

    def advance_to(self, ts: datetime) -> None:
        if self.state is not ClockState.RUNNING:
            return
        aware = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        if self.current_time is not None and aware < self.current_time:
            raise ValueError("Replay clock cannot move backwards")
        self.current_time = aware

    def step_delay_seconds(self, candle_interval_seconds: float) -> float:
        """Wall-clock sleep between candles at the current speed."""
        if self.speed <= 0:
            return candle_interval_seconds
        return candle_interval_seconds / self.speed

    def visible_at(self, ts: datetime) -> bool:
        """Information boundary: only timestamps at/before current sim time are visible."""
        if self.current_time is None:
            return False
        aware = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        return aware <= self.current_time
