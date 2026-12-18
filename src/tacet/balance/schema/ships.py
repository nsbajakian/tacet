"""ships.toml: per-class stats (GAME_DESIGN §7)."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

ROLES = ("player", "trader", "pirate", "police", "hunter")


@dataclass(frozen=True)
class ShipSpec:
    role: str
    mesh: str
    radius: float = field(metadata={"min": 1, "max": 1000, "unit": "u"})
    max_speed: float = field(metadata={"min": 0, "max": 1000, "unit": "u/s"})
    pitch: float = field(metadata={"min": 0, "max": 10, "unit": "rad/s"})  # max rate
    roll: float = field(metadata={"min": 0, "max": 10, "unit": "rad/s"})  # max rate
    yaw: float = field(metadata={"min": 0, "max": 10, "unit": "rad/s"})  # max rate (player)
    energy: float = field(metadata={"min": 1, "max": 10_000})
    shield: float = field(metadata={"min": 0, "max": 10_000})  # per side (fore, aft)
    laser: str  # "pulse", "beam", "none", or "equipment" (the player's fitted laser)
    missiles: int = field(metadata={"min": 0, "max": 20})  # carried; the player's maximum
    bounty: int = field(metadata={"min": 0, "max": 100_000, "unit": "cr"})
    wanted_chance: float = field(metadata={"min": 0.0, "max": 1.0})
    wanted_bonus: float = field(metadata={"min": 0.0, "max": 10.0})  # fraction added to bounty


@dataclass(frozen=True)
class ShipsBalance:
    classes: dict[str, ShipSpec]


def check(parts: Mapping[str, Any], fail: Any) -> None:
    for name, spec in parts["ships"].classes.items():
        if spec.role not in ROLES:
            fail("ships", ("classes", name, "role"), f"unknown role `{spec.role}`")
