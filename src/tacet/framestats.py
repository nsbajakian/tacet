"""Rolling frame-time statistics for the --debug overlay and checks W12 and M1 bench."""

from collections import deque


class FrameStats:
    def __init__(self, window: int = 300) -> None:
        self.intervals: deque[float] = deque(maxlen=window)  # seconds between frames
        self.work: deque[float] = deque(maxlen=window)  # seconds spent in a frame
        self.log: list[float] | None = None  # when set, every frame's work time is appended

    def record(self, interval: float, work: float) -> None:
        self.intervals.append(interval)
        self.work.append(work)
        if self.log is not None:
            self.log.append(work)

    @property
    def fps(self) -> float:
        total = sum(self.intervals)
        return len(self.intervals) / total if total > 0 else 0.0

    @property
    def work_ms(self) -> float:
        return 1000 * sum(self.work) / len(self.work) if self.work else 0.0

    def p95_interval_ms(self) -> float:
        if not self.intervals:
            return 0.0
        ordered = sorted(self.intervals)
        return 1000 * ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
