"""docking.toml: station and docking numbers (GAME_DESIGN §5). Grows with M3."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Hull:
    bump_speed: float = field(metadata={"min": 0, "max": 1000, "unit": "u/s"})
    bump_damage: float = field(metadata={"min": 0, "max": 1000})
    crash_damage_factor: float = field(metadata={"min": 0, "max": 100})  # × speed


@dataclass(frozen=True)
class DockingBalance:
    station_spin: float = field(metadata={"min": 0, "max": 3.0, "unit": "rad/s"})
    station_depth: float = field(metadata={"min": 1, "max": 10_000, "unit": "u"})
    hull: Hull
