"""Everything in the current star system (GAME_DESIGN §3, ARCHITECTURE §2).

M2.3: the planet, sun, rotating station and the player's arrival. M2.7: the time-skip
drive and mass lock. M2.8: planet and sun surface, sun heat and station hull collisions.
Status-line text goes to `events` as (text, level); the flight screen posts it.
"""

import math
from dataclasses import dataclass, field, replace

from tacet.balance import Balance
from tacet.balance.schema.flight import FlightBalance
from tacet.input import Controls
from tacet.render.math3d import Mat3, Vec3
from tacet.sim.docking import Outcome, hull_collision
from tacet.sim.entity import Entity, Role, ShipClass
from tacet.sim.flight import step_flight
from tacet.world.rng import SplitMix64

PLAYER_CLASS = "kestrel"
NOT_SHIPS = (Role.PLAYER, Role.STATION, Role.CANISTER)  # don't cause mass lock

MSG_LOCKED = "Mass locked"
MSG_ENGAGED = "Time-skip engaged"
MSG_DISENGAGED = "Time-skip disengaged"
MSG_BUMP = "Hull contact"
MSG_CRASH = "Collision damage"
MSG_HOT = "Cabin overheating"
MSG_LOST_PLANET = "Impact with the surface. Ship lost"
MSG_LOST_SUN = "Burned up in the sun. Ship lost"
MSG_LOST_HEAT = "Energy drained by heat. Ship lost"
MSG_LOST_HULL = "Collision with the station. Ship lost"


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
    time_skip: bool = False
    flight: FlightBalance | None = None  # the player's, with the debug speed_scale applied
    events: list[tuple[str, str]] = field(default_factory=list)  # (text, level), drained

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
        flight = balance.flight
        k = balance.debug.speed_scale if balance.debug_mode else 1.0
        if k != 1.0:  # testing aid (BALANCE_CONFIG §4)
            ship = replace(ship, max_speed=ship.max_speed * k)
            flight = replace(
                flight, acceleration=flight.acceleration * k, braking=flight.braking * k,
                time_skip_speed=flight.time_skip_speed * k,
            )  # fmt: skip
        player = Entity.spawn(0, ship, arrival, look_along(planet.center - arrival))

        return cls(
            balance, planet, sun, station, player,
            {player.id: player, station.id: station}, sun_dir, flight=flight,
        )  # fmt: skip

    # -- queries ----------------------------------------------------------------------

    def mass_locked(self) -> bool:
        """GAME_DESIGN §3: a ship nearby, the station nearby, or close to the planet or sun."""
        ml = self.balance.flight.mass_lock
        pos = self.player.pos
        if (pos - self.station.pos).length() < ml.station_range:
            return True
        for body in (self.planet, self.sun):
            if (pos - body.center).length() < ml.body_factor * body.radius:
                return True
        r2 = ml.ship_range * ml.ship_range
        return any(
            e.alive and e.role not in NOT_SHIPS and (e.pos - pos).length_sq() < r2
            for e in self.entities.values()
        )

    def in_safe_zone(self) -> bool:
        return (self.player.pos - self.station.pos).length() < self.balance.system.safe_zone

    def altitude(self) -> float:
        """Height of the player above the planet surface."""
        return (self.player.pos - self.planet.center).length() - self.planet.radius

    def altitude_low(self) -> bool:
        return self.altitude() < self.balance.system.altitude_warning * self.planet.radius

    # -- commands ---------------------------------------------------------------------

    def toggle_time_skip(self) -> None:
        """J: engage unless mass locked; pressed again, disengage."""
        if not self.player.alive:
            return
        if self.time_skip:
            self.time_skip = False
            self._say(MSG_DISENGAGED)
        elif self.mass_locked():
            self._say(MSG_LOCKED)
        else:
            self.time_skip = True
            self._say(MSG_ENGAGED)

    def _say(self, text: str, level: str = "info") -> None:
        self.events.append((text, level))

    def drain_events(self) -> list[tuple[str, str]]:
        out, self.events = self.events, []
        return out

    # -- tick -------------------------------------------------------------------------

    def step(self, dt: float, controls: Controls) -> None:
        bal = self.balance
        self.station.ori.roll(bal.docking.station_spin * dt)
        self.station.ticks += 1
        if self.station.ticks % bal.flight.orthonormalize_every == 0:
            self.station.ori.orthonormalize()
        p = self.player
        if not p.alive:
            return
        fb = self.flight or bal.flight
        travel = fb.time_skip_speed if self.time_skip else None
        step_flight(p, fb, dt, controls.pitch, controls.roll, controls.throttle, controls.yaw,
                    travel_speed=travel)  # fmt: skip
        if self.time_skip and self.mass_locked():
            self.time_skip = False
            self._say(MSG_LOCKED)
        self._collide()
        if p.alive:
            self._sun_heat(dt)

    def _lose(self, text: str) -> None:
        p = self.player
        p.alive = False
        p.speed = 0.0
        self.time_skip = False
        self._say(text, "danger")

    def _collide(self) -> None:
        """Planet and sun surfaces destroy the ship; the station hull bumps or crashes."""
        p = self.player
        r = p.cls.radius
        if (p.pos - self.planet.center).length() < self.planet.radius + r:
            self._lose(MSG_LOST_PLANET)
            return
        if (p.pos - self.sun.center).length() < self.sun.radius + r:
            self._lose(MSG_LOST_SUN)
            return
        outcome = hull_collision(p, self.station, self.balance.docking, self.station.cls.radius)
        if outcome is None:
            return
        if not p.alive:
            self._lose(MSG_LOST_HULL)
        elif outcome is Outcome.BUMP:
            self._say(MSG_BUMP, "warn")
        else:
            self._say(MSG_CRASH, "danger")

    def _sun_heat(self, dt: float) -> None:
        """GAME_DESIGN §4: heat rises inside the zone, drains energy above the limit."""
        h = self.balance.system.sun_heat
        p = self.player
        hot = (p.pos - self.sun.center).length() < h.zone_factor * self.sun.radius
        before = p.cabin_heat
        if hot:
            p.cabin_heat += h.heat_rate * dt
        else:
            p.cabin_heat = max(0.0, p.cabin_heat - h.cooling_rate * dt)
        if p.cabin_heat > h.heat_limit:
            if before <= h.heat_limit:
                self._say(MSG_HOT, "warn")
            p.energy -= h.energy_drain * dt
            if p.energy <= 0.0:
                p.energy = 0.0
                self._lose(MSG_LOST_HEAT)
