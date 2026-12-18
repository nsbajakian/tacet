"""Everything in the current star system (GAME_DESIGN §3, ARCHITECTURE §2).

M2.3: the planet, sun, rotating station and the player's arrival. Later tasks add NPCs,
mass lock, collisions and the time-skip drive.
"""

import math
from dataclasses import dataclass, field

from tacet.balance import Balance
from tacet.input import Controls
from tacet.render.math3d import Mat3, Vec3
from tacet.sim.entity import Entity, ShipClass
from tacet.sim.flight import step_flight
from tacet.world.rng import SplitMix64

PLAYER_CLASS = "kestrel"


@dataclass(frozen=True)
class Body:
    center: Vec3
    radius: float


def random_direction(rng: SplitMix64) -> Vec3:
    """A uniformly distributed unit vector (two draws)."""
    y = rng.uniform(-1.0, 1.0)
    a = rng.uniform(0.0, 2.0 * math.pi)
    r = math.sqrt(1.0 - y * y)
    return Vec3(r * math.cos(a), y, r * math.sin(a))


def look_along(fwd: Vec3) -> Mat3:
    """An orientation with `fwd` ahead and `up` as close to world +y as possible."""
    fwd = fwd.normalized()
    hint = Vec3(0.0, 1.0, 0.0) if abs(fwd.y) < 0.999 else Vec3(1.0, 0.0, 0.0)
    right = hint.cross(fwd).normalized()
    return Mat3(right, fwd.cross(right), fwd)


@dataclass
class Space:
    balance: Balance
    planet: Body
    sun: Body
    station: Entity
    player: Entity
    entities: dict[int, Entity] = field(default_factory=dict)  # includes player and station
    sun_direction: Vec3 = field(default_factory=Vec3)

    @classmethod
    def new(cls, balance: Balance, rng: SplitMix64, player_class: str = PLAYER_CLASS) -> Space:
        """Set up the test system: planet at the origin, a station and the sun in random
        directions, and the player on the far side of the station from the sun, facing
        the planet. Draw order from `rng`: station direction, then sun direction."""
        sysb = balance.system
        planet = Body(Vec3(), sysb.planet_radius)

        station_dir = random_direction(rng)
        station_pos = station_dir * sysb.station_distance
        sun_dir = random_direction(rng)
        sun = Body(sun_dir * sysb.sun_distance, sysb.sun_radius)

        station = Entity.spawn(
            1, ShipClass.station(sysb), station_pos, look_along(station_dir)
        )  # slot axis points away from the planet

        away = (station_pos - sun.center).normalized()
        arrival = station_pos + away * sysb.arrival_distance
        ship = ShipClass.from_spec(player_class, balance.ships.classes[player_class])
        player = Entity.spawn(0, ship, arrival, look_along(planet.center - arrival))

        return cls(
            balance, planet, sun, station, player,
            {player.id: player, station.id: station}, sun_dir,
        )  # fmt: skip

    def step(self, dt: float, controls: Controls) -> None:
        bal = self.balance
        step_flight(self.player, bal.flight, dt, controls.pitch, controls.roll, controls.throttle)
        self.station.ori.roll(bal.docking.station_spin * dt)
        self.station.ticks += 1
        if self.station.ticks % bal.flight.orthonormalize_every == 0:
            self.station.ori.orthonormalize()
