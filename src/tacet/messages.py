"""Status-line message queue (ARCHITECTURE §6)."""

from dataclasses import dataclass
from typing import Literal

Level = Literal["info", "warn", "danger"]
MAX_QUEUE = 8


@dataclass
class Message:
    text: str
    ttl: float  # seconds left
    level: Level = "info"


class Messages:
    """A short queue; the status line shows the newest unexpired message."""

    def __init__(self) -> None:
        self._queue: list[Message] = []

    def post(self, text: str, ttl: float = 3.0, level: Level = "info") -> None:
        self._queue.append(Message(text, ttl, level))
        del self._queue[:-MAX_QUEUE]

    def update(self, dt: float) -> None:
        for m in self._queue:
            m.ttl -= dt
        self._queue = [m for m in self._queue if m.ttl > 0]

    def current(self) -> Message | None:
        return self._queue[-1] if self._queue else None

    def clear(self) -> None:
        self._queue.clear()

    def __len__(self) -> int:
        return len(self._queue)
