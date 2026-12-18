"""debug.toml: testing aids (BALANCE_CONFIG §4)."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DebugStart:
    credits: int = field(metadata={"min": 0, "max": 100_000_000, "unit": "cr"})
    system: str  # "start" or a system name
    laser: str
    equipment: tuple[str, ...]


@dataclass(frozen=True)
class SpawnOnArrival:
    ship_class: str = field(metadata={"key": "class"})
    count: int = field(metadata={"min": 1, "max": 50})
    hostile: bool


@dataclass(frozen=True)
class ForceEvent:
    id: str
    system: str
    days: int = field(metadata={"min": 1, "max": 3650, "unit": "days"})


@dataclass(frozen=True)
class DebugBalance:
    invulnerable: bool
    infinite_fuel: bool
    infinite_missiles: bool
    reveal_prices: bool
    time_scale: float = field(metadata={"min": 0.25, "max": 4.0})
    speed_scale: float = field(metadata={"min": 1.0, "max": 20.0})
    start: DebugStart
    spawn_on_arrival: tuple[SpawnOnArrival, ...]
    force_events: tuple[ForceEvent, ...]
