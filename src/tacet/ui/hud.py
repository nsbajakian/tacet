"""Dashboard and viewport overlays (UI_STYLE §4, RENDERING §9).

The HUD never reads the sim: `screens/flight.py` fills a `HudState` with plain numbers
and player-relative vectors, and `draw_hud` turns it into pooled canvas items. The radar
and compass math is pure so it can be unit-tested.
"""

import math
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from tacet.layout import Rect
from tacet.render.math3d import Vec3
from tacet.theme import ROLE_COLORS, Palette

RADAR_RANGE = 8000.0  # u (RENDERING §9)
RADAR_R = 42  # px at S = 1
RADAR_CY = 48
STALK_MAX = 10
MARKER = 3
WEDGE = math.radians(40)
COMPASS_R = 10
COMPASS_DOT = 2
BAR_X0, BAR_X1, BAR_H, BAR_Y0, BAR_DY, LABEL_X = 40, 124, 6, 9, 15, 8
READOUT_W = 126  # right column starts at W - this
VALUE_DX = 36  # value column, from the readout labels
MSL_SIZE, MSL_STEP = 5, 8
FLAG_STEP = 12
COMPASS_DX, COMPASS_Y = 18, 78
FUEL_LOW = 2.0  # ly, FUEL turns warn below this
OVERLAY_M = 6  # viewport overlay margin
BAR_LABELS = ("SPD", "FSH", "ASH", "NRG", "LAS", "TMP")


class Blip(NamedTuple):
    x: float
    y: float
    stalk: float  # px, + is up the screen
    above: bool
    in_range: bool


@dataclass(frozen=True)
class Contact:
    local: Vec3  # player-relative, in the player's body frame (x right, y up, z fwd)
    role: str  # Role name in lower case
    hostile: bool = False


@dataclass(frozen=True)
class HudState:
    speed: float = 0.0  # fractions 0..1
    speed_set: float | None = None  # tick at the throttle setting while time-skip runs
    fore: float = 1.0
    aft: float = 1.0
    energy: float = 1.0
    laser: float = 0.0
    heat: float = 0.0
    fuel: float | None = None  # ly
    credits: int | None = None
    missiles: int = 0
    missiles_max: int = 4
    missile_locked: int | None = None  # index of the locked one
    target: tuple[str, float, bool] | None = None  # class, distance, hostile
    time_skip: bool = False
    mass_locked: bool = False
    safe_zone: bool = False
    contacts: list[Contact] = field(default_factory=list)
    compass: Vec3 | None = None  # player-relative, body frame
    altitude_low: bool = False
    rear: bool = False


# -- pure math ---------------------------------------------------------------------------


def radar_blip(local: Vec3, cx: float, cy: float, r: float, rng: float = RADAR_RANGE) -> Blip:
    """RENDERING §9: top-down, ahead is up. Beyond range, clamped to the ring."""
    k = r / rng
    stalk = max(-STALK_MAX * r / RADAR_R, min(STALK_MAX * r / RADAR_R, local.y * k))
    dx, dy = local.x * k, -local.z * k
    in_range = local.length_sq() <= rng * rng
    if not in_range:
        flat = math.hypot(dx, dy)
        if flat > 1e-9:
            dx, dy = dx / flat * r, dy / flat * r
        stalk = 0.0
    return Blip(cx + dx, cy + dy, stalk, local.y >= 0.0, in_range)


def compass_dot(local: Vec3, cx: float, cy: float, r: float) -> tuple[float, float, bool]:
    """RENDERING §9: (l.x, l.y) of the normalized direction × radius; filled if ahead."""
    n = local.normalized()
    return cx + n.x * r, cy - n.y * r, local.z > 0.0


def format_distance(d: float) -> str:
    """`840`, `1.8k`, `12k` (UI_STYLE §4)."""
    if d < 1000:
        return f"{d:.0f}"
    if d < 10_000:
        return f"{d / 1000:.1f}k"
    return f"{d / 1000:.0f}k"


def shield_color(frac: float, p: Palette) -> str:
    """Shields and energy: `warn` below 30 %, `danger` below 15 %."""
    return p.danger if frac < 0.15 else p.warn if frac < 0.30 else p.wire


def heat_color(frac: float, p: Palette) -> str:
    """Laser and cabin heat: `warn` above 70 %, `danger` above 90 %."""
    return p.danger if frac > 0.90 else p.warn if frac > 0.70 else p.wire


def contact_color(c: Contact, p: Palette) -> str:
    return p.danger if c.hostile else ROLE_COLORS.get(c.role, p.wire)


# -- drawing -----------------------------------------------------------------------------


def draw_hud(pools: Any, p: Palette, s: float, font: Any, dash: Rect, vp: Rect, st: HudState):
    _background(pools, p, s, dash)
    _bars(pools, p, s, font, dash, st)
    _radar(pools, p, s, font, dash, st)
    _readouts(pools, p, s, font, dash, st)
    _overlays(pools, p, s, font, vp, st)


def _background(pools: Any, p: Palette, s: float, d: Rect) -> None:
    mid = (d.y0 + d.y1) / 2
    pools.back_lines.line(d.x0, mid, d.x1, mid, p.surface, d.h)
    pools.hud_lines.line(d.x0, d.y0, d.x1, d.y0, p.line, max(1, round(s)))  # divider


def _bars(pools: Any, p: Palette, s: float, font: Any, d: Rect, st: HudState) -> None:
    x0, x1, h = d.x0 + BAR_X0 * s, d.x0 + BAR_X1 * s, round(BAR_H * s)
    rows = (
        (st.speed, p.wire),
        (st.fore, shield_color(st.fore, p)),
        (st.aft, shield_color(st.aft, p)),
        (st.energy, shield_color(st.energy, p)),
        (st.laser, heat_color(st.laser, p)),
        (st.heat, heat_color(st.heat, p)),
    )
    for i, (label, (frac, color)) in enumerate(zip(BAR_LABELS, rows, strict=True)):
        y = d.y0 + (BAR_Y0 + BAR_DY * i + BAR_H / 2) * s
        pools.text.text(d.x0 + LABEL_X * s, y, label, p.dim, font, "w")
        pools.hud_lines.line(x0, y, x1, y, p.line, h)
        frac = max(0.0, min(1.0, frac))
        if frac > 0.0:
            pools.hud_lines.line(x0, y, x0 + (x1 - x0) * frac, y, color, h)
        if i == 0 and st.speed_set is not None:
            tx = x0 + (x1 - x0) * max(0.0, min(1.0, st.speed_set))
            pools.hud_lines.line(tx, y - h, tx, y + h, p.dim, max(1, round(s)))


def _radar(pools: Any, p: Palette, s: float, font: Any, d: Rect, st: HudState) -> None:
    cx, cy, r = (d.x0 + d.x1) / 2, d.y0 + RADAR_CY * s, RADAR_R * s
    w1 = max(1, round(s))
    pools.ovals.circle(cx, cy, r, outline=p.line, width=w1)
    for side in (-1, 1):
        a = side * WEDGE / 2
        pools.hud_lines.line(cx, cy, cx + r * math.sin(a), cy - r * math.cos(a), p.line, w1)
    m = max(1, round(MARKER * s))
    for c in st.contacts:
        b = radar_blip(c.local, cx, cy, r)
        if not b.in_range:
            pools.hud_lines.line(b.x, b.y, b.x + w1, b.y, p.dim, w1)
            continue
        color = contact_color(c, p)
        if b.stalk:
            pools.hud_lines.line(b.x, b.y, b.x, b.y - b.stalk, color, w1)
        if c.role == "station":
            pools.text.text(b.x, b.y, "S", color, font, "center")
        elif b.above:
            pools.hud_lines.line(b.x - m / 2, b.y, b.x + m / 2, b.y, color, m)
        else:
            h = m / 2
            pools.hud_lines.polyline(
                (b.x - h, b.y - h, b.x + h, b.y - h, b.x + h, b.y + h, b.x - h, b.y + h,
                 b.x - h, b.y - h), color, w1,
            )  # fmt: skip


def _readouts(pools: Any, p: Palette, s: float, font: Any, d: Rect, st: HudState) -> None:
    x0 = d.x1 - READOUT_W * s
    xv = x0 + VALUE_DX * s
    w1 = max(1, round(s))

    def row(i: int) -> float:
        return d.y0 + (BAR_Y0 + BAR_DY * i + BAR_H / 2) * s

    fuel = "–" if st.fuel is None else f"{st.fuel:.1f} ly"
    fuel_color = p.warn if st.fuel is not None and st.fuel < FUEL_LOW else p.text
    cr = "–" if st.credits is None else f"{st.credits:,}"
    for i, (label, value, color) in enumerate((("FUEL", fuel, fuel_color), ("CR", cr, p.text))):
        pools.text.text(x0, row(i), label, p.dim, font, "w")
        pools.text.text(xv, row(i), value, color, font, "w")

    y = row(2)
    pools.text.text(x0, y, "MSL", p.dim, font, "w")
    half = MSL_SIZE * s / 2
    for k in range(st.missiles_max):
        mx = xv + k * MSL_STEP * s + half
        color = p.accent if k == st.missile_locked else p.wire
        if k < st.missiles:
            pools.hud_lines.line(mx - half, y, mx + half, y, color, round(MSL_SIZE * s))
        else:
            pools.hud_lines.polyline(
                (mx - half, y - half, mx + half, y - half, mx + half, y + half,
                 mx - half, y + half, mx - half, y - half), p.dim, w1,
            )  # fmt: skip

    y = row(3)
    pools.text.text(x0, y, "TGT", p.dim, font, "w")
    if st.target:
        name, dist, hostile = st.target
        pools.text.text(
            xv, y, f"{name} {format_distance(dist)}", p.danger if hostile else p.text, font, "w"
        )

    y = row(4)
    flags = (("J", st.time_skip, p.text), ("M", st.mass_locked, p.text), ("S", st.safe_zone, p.ok))
    for k, (ch, on, color) in enumerate(flags):
        pools.text.text(x0 + k * FLAG_STEP * s, y, ch, color if on else p.dim, font, "w")

    if st.compass is not None:
        ccx, ccy, cr_ = d.x1 - COMPASS_DX * s, d.y0 + COMPASS_Y * s, COMPASS_R * s
        pools.ovals.circle(ccx, ccy, cr_, outline=p.line, width=w1)
        x, y, ahead = compass_dot(st.compass, ccx, ccy, cr_)
        dot = COMPASS_DOT * s
        pools.ovals.circle(x, y, dot, outline=p.accent, fill=p.accent if ahead else "", width=w1)


def _overlays(pools: Any, p: Palette, s: float, font: Any, vp: Rect, st: HudState) -> None:
    m = OVERLAY_M * s
    if st.altitude_low:
        pools.text.text(vp.x1 - m, vp.y0 + m, "ALT", p.warn, font, "ne")
    if st.rear:
        pools.text.text(vp.x0 + m, vp.y0 + m, "REAR", p.dim, font, "nw")
