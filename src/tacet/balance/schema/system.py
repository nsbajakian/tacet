"""system.toml: the star system layout, safe zone and sun heat (GAME_DESIGN §3, §4)."""

from dataclasses import dataclass, field

DIST = {"min": 1, "max": 1_000_000, "unit": "u"}


@dataclass(frozen=True)
class SunHeat:
    zone_factor: float = field(metadata={"min": 1.0, "max": 10.0})  # × sun radius
    heat_rate: float = field(metadata={"min": 0, "max": 1000, "unit": "/s"})
    heat_limit: float = field(metadata={"min": 1, "max": 1000})
    energy_drain: float = field(metadata={"min": 0, "max": 1000, "unit": "/s"})
    cooling_rate: float = field(metadata={"min": 0, "max": 1000, "unit": "/s"})


@dataclass(frozen=True)
class SystemBalance:
    planet_radius: float = field(metadata=DIST)
    station_distance: float = field(metadata=DIST)  # from the planet center
    station_radius: float = field(metadata=DIST)  # hull radius
    station_mesh: str
    sun_distance: float = field(metadata=DIST)  # from the planet
    sun_radius: float = field(metadata=DIST)
    arrival_distance: float = field(metadata=DIST)  # from the station, away from the sun
    safe_zone: float = field(metadata=DIST)
    altitude_warning: float = field(metadata={"min": 0.0, "max": 1.0})  # × planet radius
    sun_heat: SunHeat
