"""docking.toml: station and docking numbers (GAME_DESIGN §5). Grows with M3."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DockingBalance:
    station_spin: float = field(metadata={"min": 0, "max": 3.0, "unit": "rad/s"})
