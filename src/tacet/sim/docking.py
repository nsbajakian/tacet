"""Docking (GAME_DESIGN §5). M2.8: the hull part only, bumps and crashes against the drum.

M3 adds the slot test (docked or scrape) in front of this; until then every hull touch
is a bump or a crash. The drum is treated as a cylinder of `system.station_radius` and
`docking.station_depth` along the station's `fwd` axis, so its spin doesn't matter here.
"""

import math
from enum import Enum, auto

from tacet.balance.schema.docking import DockingBalance
from tacet.render.math3d import Vec3
from tacet.sim.entity import Entity, take_damage


class Outcome(Enum):
    BUMP = auto()
    CRASH = auto()


def hull_contact(local: Vec3, radius: float, half_depth: float, r: float) -> Vec3 | None:
    """Where a sphere of radius `r` at station-local `local` must move to stop touching a
    cylinder (`radius`, `±half_depth` along z), or None if they don't touch."""
    radial = math.hypot(local.x, local.y)
    rx, ry = (local.x / radial, local.y / radial) if radial > 1e-9 else (1.0, 0.0)
    inside = radial < radius and abs(local.z) < half_depth
    if inside:  # leave through the nearest face
        side = 1.0 if local.z >= 0.0 else -1.0
        if radius - radial < half_depth - abs(local.z):
            return Vec3(rx * (radius + r), ry * (radius + r), local.z)
        return Vec3(local.x, local.y, side * (half_depth + r))
    cr = min(radial, radius)
    q = Vec3(rx * cr, ry * cr, max(-half_depth, min(half_depth, local.z)))  # closest point
    d = local - q
    dist = d.length()
    if dist >= r:
        return None
    return q + d * (r / dist)


def hull_collision(
    player: Entity, station: Entity, db: DockingBalance, hull_radius: float
) -> Outcome | None:
    """Bump (≤ `bump_speed`) or crash against the hull: damage, speed 0, pushed clear."""
    local = station.ori.to_local(player.pos - station.pos)
    out = hull_contact(local, hull_radius, db.station_depth / 2, player.cls.radius)
    if out is None:
        return None
    hit_dir = station.ori.to_world(out - local) * -1.0  # from the player toward the hull
    from_front = player.ori.fwd.dot(hit_dir) > 0.0
    h = db.hull
    if player.speed <= h.bump_speed:
        outcome, damage = Outcome.BUMP, h.bump_damage
    else:
        outcome, damage = Outcome.CRASH, player.speed * h.crash_damage_factor
    take_damage(player, damage, from_front)
    player.speed = 0.0
    player.pos = station.pos + station.ori.to_world(out)
    return outcome
