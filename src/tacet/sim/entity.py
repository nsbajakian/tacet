"""Entities and ship classes (ARCHITECTURE §2, GAME_DESIGN §7)."""

from dataclasses import dataclass
from enum import Enum, auto

from tacet.balance.schema.ships import ShipSpec
from tacet.balance.schema.system import SystemBalance
from tacet.render.math3d import Mat3, Vec3


class Role(Enum):
    PLAYER = auto()
    TRADER = auto()
    PIRATE = auto()
    POLICE = auto()
    HUNTER = auto()
    STATION = auto()
    MISSILE = auto()
    CANISTER = auto()


@dataclass(frozen=True)
class ShipClass:
    """Static stats for a kind of ship; built from balance, never hard-coded."""

    name: str
    mesh: str
    role: Role
    radius: float
    max_speed: float
    max_pitch: float  # rad/s
    max_roll: float  # rad/s
    max_yaw: float  # rad/s
    energy: float
    shield: float  # per side
    laser: str
    missiles: int
    bounty: int
    wanted_chance: float
    wanted_bonus: float

    @classmethod
    def from_spec(cls, name: str, spec: ShipSpec) -> ShipClass:
        return cls(
            name, spec.mesh, Role[spec.role.upper()], spec.radius, spec.max_speed, spec.pitch,
            spec.roll, spec.yaw, spec.energy, spec.shield, spec.laser, spec.missiles, spec.bounty,
            spec.wanted_chance, spec.wanted_bonus,
        )  # fmt: skip

    @classmethod
    def station(cls, system: SystemBalance) -> ShipClass:
        return cls("station", system.station_mesh, Role.STATION, system.station_radius,
                   0.0, 0.0, 0.0, 0.0, 0.0, 0.0, "none", 0, 0, 0.0, 0.0)  # fmt: skip


@dataclass(slots=True)
class Entity:
    id: int
    cls: ShipClass
    role: Role
    pos: Vec3
    ori: Mat3
    speed: float = 0.0  # along ori.fwd
    pitch_rate: float = 0.0  # current, ramped
    roll_rate: float = 0.0
    yaw_rate: float = 0.0
    energy: float = 0.0
    shield_fore: float = 0.0
    shield_aft: float = 0.0
    laser_heat: float = 0.0
    cabin_heat: float = 0.0  # player only (GAME_DESIGN §4, sun heat)
    missiles: int = 0
    target: int | None = None
    ai: object | None = None  # AI state, M5
    hostile_to_player: bool = False
    bounty: int = 0
    alive: bool = True
    ticks: int = 0  # flight steps taken, for periodic orthonormalizing

    @classmethod
    def spawn(cls, id: int, ship: ShipClass, pos: Vec3, ori: Mat3) -> Entity:
        """A new entity at full energy and shields."""
        return cls(
            id, ship, ship.role, pos, ori, energy=ship.energy, shield_fore=ship.shield,
            shield_aft=ship.shield, missiles=ship.missiles, bounty=ship.bounty,
        )  # fmt: skip


def take_damage(e: Entity, amount: float, from_front: bool) -> None:
    """Route damage to the fore or aft shield; overflow goes to energy, and energy ≤ 0
    destroys the entity (GAME_DESIGN §6). NPCs keep their single shield in `shield_fore`."""
    if amount <= 0.0 or not e.alive:
        return
    front = from_front or e.role is not Role.PLAYER
    shield = e.shield_fore if front else e.shield_aft
    absorbed = min(shield, amount)
    if front:
        e.shield_fore -= absorbed
    else:
        e.shield_aft -= absorbed
    e.energy -= amount - absorbed
    if e.energy <= 0.0:
        e.energy = 0.0
        e.alive = False
