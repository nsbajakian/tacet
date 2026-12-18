"""M2.6: dashboard (UI_STYLE §4) and radar/compass math (RENDERING §9)."""

import itertools
from types import SimpleNamespace

import pytest

from tacet.layout import compute_layout
from tacet.render.camera import Camera, view_basis
from tacet.render.math3d import Mat3, Vec3
from tacet.theme import PALETTE as P
from tacet.ui.hud import (
    RADAR_R,
    RADAR_RANGE,
    Contact,
    HudState,
    compass_dot,
    contact_color,
    draw_hud,
    format_distance,
    heat_color,
    radar_blip,
    shield_color,
)

CX, CY, R = 200.0, 284.0, float(RADAR_R)


def test_radar_blip_follows_the_formula():
    b = radar_blip(Vec3(4000, 0, 2000), CX, CY, R)
    k = R / RADAR_RANGE
    assert (b.x, b.y) == pytest.approx((CX + 4000 * k, CY - 2000 * k))
    assert b.in_range and b.above and b.stalk == 0


def test_stalk_is_clamped_and_marker_hollow_below():
    up = radar_blip(Vec3(0, 5000, 0), CX, CY, R)
    down = radar_blip(Vec3(0, -500, 100), CX, CY, R)
    assert up.stalk == 10 and up.above
    assert down.stalk == pytest.approx(-500 * R / RADAR_RANGE) and not down.above


def test_out_of_range_contacts_sit_on_the_ring():
    b = radar_blip(Vec3(30000, 100, -30000), CX, CY, R)
    assert not b.in_range
    assert ((b.x - CX) ** 2 + (b.y - CY) ** 2) ** 0.5 == pytest.approx(R)
    assert b.x > CX and b.y > CY  # right and behind


def test_radar_scales_with_s():
    b = radar_blip(Vec3(0, 3000, 4000), CX, CY, 2 * R)
    assert b.stalk == 20 and b.y == pytest.approx(CY - R)


def test_compass_dot_center_ahead_and_hollow_behind():
    assert compass_dot(Vec3(0, 0, 100), 0, 0, 10) == (0, 0, True)
    x, y, ahead = compass_dot(Vec3(1, 1, -1), 0, 0, 10)
    assert x > 0 and y < 0 and not ahead


DIRS = [Vec3(*d).normalized() * 3000 for d in itertools.product((-1, 0, 1), repeat=3) if any(d)]


def _screen(cam, basis, world):
    c = basis.to_local(world)
    return c, cam.project(c) if c.z > 1 else None


@pytest.mark.parametrize("d", DIRS, ids=str)
def test_radar_and_compass_agree_with_the_front_view(d):
    """Ship at the origin with a tilted orientation: any contact the viewport shows lands
    on the same side of the radar and compass."""
    ori = Mat3.identity()
    ori.pitch(0.4)
    ori.roll(1.1)
    world = ori.to_world(d)
    cam = Camera(400, 236)
    c, pt = _screen(cam, view_basis(ori), world)
    local = ori.to_local(world)
    b = radar_blip(local, CX, CY, R)
    cx, cy, ahead = compass_dot(local, CX, CY, 10)
    assert ahead == (c.z > 0)
    assert (b.y < CY) == (c.z > 0) or c.z == pytest.approx(0, abs=1e-6)
    if abs(c.y) > 1e-6:
        assert b.above == (c.y > 0)
    if pt is not None:
        sx, sy = pt
        if abs(sx - cam.cx) > 1e-6:
            assert (b.x > CX) == (sx > cam.cx) == (cx > CX)
        if abs(sy - cam.cy) > 1e-6:
            assert (sy < cam.cy) == (b.stalk > 0) == (cy < CY)


@pytest.mark.parametrize("d", DIRS, ids=str)
def test_radar_agrees_with_the_rear_view(d):
    """Rear view shows what is behind (lower radar half), mirrored left-right."""
    ori = Mat3.identity()
    cam = Camera(400, 236)
    c, pt = _screen(cam, view_basis(ori, rear=True), d)
    b = radar_blip(d, CX, CY, R)
    if pt is None:
        return
    sx, sy = pt
    assert b.y > CY
    if abs(sx - cam.cx) > 1e-6:
        assert (b.x > CX) == (sx < cam.cx)
    if abs(sy - cam.cy) > 1e-6:
        assert (sy < cam.cy) == b.above


def test_format_distance():
    assert [format_distance(d) for d in (840, 1800, 12000, 999.4)] == ["840", "1.8k", "12k", "999"]


def test_bar_colors():
    assert [shield_color(f, P) for f in (1.0, 0.29, 0.14)] == [P.wire, P.warn, P.danger]
    assert [heat_color(f, P) for f in (0.5, 0.71, 0.95)] == [P.wire, P.warn, P.danger]


def test_role_colors_and_hostiles():
    v = Vec3(0, 0, 1)
    assert contact_color(Contact(v, "police"), P) == P.accent
    assert contact_color(Contact(v, "station"), P) == P.ok
    assert contact_color(Contact(v, "trader", hostile=True), P) == P.danger


class Rec:
    def __init__(self):
        self.items = []

    def __getattr__(self, name):
        return lambda *a, **k: self.items.append((name, a, k))


def draw(st: HudState, s=1.0):
    lay = compute_layout(round(400 * s), round(368 * s), s)
    pools = SimpleNamespace(back_lines=Rec(), ovals=Rec(), hud_lines=Rec(), text=Rec())
    draw_hud(pools, P, s, None, lay.dashboard, lay.viewport, st)
    return pools, lay


def texts(pools):
    return {a[2]: (a[3], a[0], a[1]) for _, a, _ in pools.text.items}


def test_dashboard_layout_labels_flags_and_readouts():
    st = HudState(time_skip=True, safe_zone=True, fuel=1.5, credits=1204, missiles=3,
                  missile_locked=0, target=("Moth", 1800, True))  # fmt: skip
    pools, lay = draw(st)
    t = texts(pools)
    d = lay.dashboard
    for i, label in enumerate(("SPD", "FSH", "ASH", "NRG", "LAS", "TMP")):
        color, x, y = t[label]
        assert (color, x, y) == (P.dim, 8, d.y0 + 9 + 15 * i + 3)
    assert t["1.5 ly"][0] == P.warn and t["1,204"][0] == P.text
    assert t["Moth 1.8k"][0] == P.danger
    assert t["J"][0] == P.text and t["M"][0] == P.dim and t["S"][0] == P.ok
    assert t["FUEL"][1] == 400 - 126
    rings = [a for _, a, k in pools.ovals.items if k.get("outline") == P.line]
    assert (200, d.y0 + 48, 42) in [a[:3] for a in rings]
    assert (400 - 18, d.y0 + 78, 10) not in [a[:3] for a in rings]  # no compass target
    y = t["MSL"][2]
    lines = [a for n, a, _ in pools.hud_lines.items if n == "line"]
    missiles = [a for a in lines if a[0] > 274 and a[1] == a[3] == y and a[4] != P.line]
    assert [m[4] for m in missiles] == [P.accent, P.wire, P.wire]


def test_compass_and_overlays():
    pools, lay = draw(HudState(compass=Vec3(0, 0, -5), altitude_low=True, rear=True))
    t = texts(pools)
    assert t["ALT"][0] == P.warn and t["REAR"][0] == P.dim
    dot = pools.ovals.items[-1]
    assert dot[2]["fill"] == "" and dot[1][:2] == (382, lay.dashboard.y0 + 78)


def test_speed_tick_and_bar_fill():
    pools, lay = draw(HudState(speed=1.0, speed_set=0.5))
    y = lay.dashboard.y0 + 12
    lines = [a for n, a, _ in pools.hud_lines.items if n == "line"]
    ticks = [a for a in lines if a[4] == P.dim and a[0] == a[2]]
    assert ticks and ticks[0][0] == 40 + 84 * 0.5 and ticks[0][1] < y < ticks[0][3]


def test_contacts_station_glyph_and_far_dots():
    st = HudState(contacts=[Contact(Vec3(0, 0, 1000), "station"),
                            Contact(Vec3(0, 0, 90000), "trader")])  # fmt: skip
    pools, lay = draw(st)
    assert any(a[2] == "S" and a[3] == P.ok and a[5] == "center" for _, a, _ in pools.text.items)
    lines = [a for n, a, _ in pools.hud_lines.items if n == "line"]
    assert any(a[4] == P.dim and a[2] - a[0] == 1 for a in lines)


def test_everything_scales_with_s():
    pools, lay = draw(HudState(), s=2.0)
    t = texts(pools)
    assert t["SPD"][1:] == (16, lay.dashboard.y0 + 24)
