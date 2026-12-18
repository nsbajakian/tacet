"""flight.toml: the flight model, mass lock and collisions (GAME_DESIGN §3, §4)."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class MassLock:
    ship_range: float = field(metadata={"min": 0, "max": 100_000, "unit": "u"})
    station_range: float = field(metadata={"min": 0, "max": 100_000, "unit": "u"})
    body_factor: float = field(metadata={"min": 1.0, "max": 10.0})  # × planet or sun radius


@dataclass(frozen=True)
class Collisions:
    ship_damage_factor: float = field(metadata={"min": 0, "max": 20})  # × relative speed
    bounce: float = field(metadata={"min": 0, "max": 500, "unit": "u"})


@dataclass(frozen=True)
class FlightBalance:
    acceleration: float = field(metadata={"min": 1, "max": 1000, "unit": "u/s²"})
    braking: float = field(metadata={"min": 1, "max": 1000, "unit": "u/s²"})
    ramp_up: float = field(metadata={"min": 0.01, "max": 5.0, "unit": "s"})  # rate 0 to max
    ramp_down: float = field(metadata={"min": 0.01, "max": 5.0, "unit": "s"})  # rate max to 0
    time_skip_speed: float = field(metadata={"min": 100, "max": 20_000, "unit": "u/s"})
    npc_yaw_max: float = field(metadata={"min": 0, "max": 3.0, "unit": "rad/s"})
    orthonormalize_every: int = field(metadata={"min": 1, "max": 3000, "unit": "ticks"})
    mass_lock: MassLock
    collisions: Collisions
