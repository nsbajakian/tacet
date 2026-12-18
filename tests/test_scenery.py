"""M2.4: scenery: stars, planet, equator ring, sun (RENDERING §8)."""

import math

import pytest

from tacet.layout import Rect
from tacet.render.camera import Camera
from tacet.render.math3d import Mat3, Vec3
from tacet.render.scenery import (
    RING_POINTS,
    STAR_BOX,
    STAR_COUNT,
    STAR_FAR,
    STAR_NEAR,
    STREAK_MAX,
    Runs,
    Scenery,
    Stars,
    screen_radius,
)

VP = Rect(0, 0, 400, 236)
CAM = Camera(VP.w, VP.h)


class Lines:
    def __init__(self):
        self.segs: list[tuple] = []
        self.polys: list[list[float]] = []
        self.poly_colors: list[str] = []

    def line(self, x0, y0, x1, y1, color, width=1):
        self.segs.append((x0, y0, x1, y1, color))

    def polyline(self, pts, color, width=1):
        self.polys.append(list(pts))
        self.poly_colors.append(color)


class Ovals:
    def __init__(self):
        self.circles: list[tuple] = []

    def circle(self, cx, cy, r, outline="", fill="", width=1):
        self.circles.append((cx, cy, r, outline))


def length(s):
    return math.hypot(s[2] - s[0], s[3] - s[1])


def inside(x, y):
    return -1e-6 <= x <= VP.w + 1e-6 and -1e-6 <= y <= VP.h + 1e-6


# -- stars ----------------------------------------------------------------------------------


def test_stars_start_in_the_box():
    st = Stars(1)
    assert len(st.pos) == STAR_COUNT == 48
    for p in st.pos:
        assert abs(p.x) <= STAR_BOX and abs(p.y) <= STAR_BOX
        assert STAR_NEAR <= p.z <= STAR_FAR


def test_stars_move_toward_the_viewer_by_speed_dt():
    st = Stars(1)
    before = [p.z for p in st.pos]
    st.update(0.5, 40.0)
    for z0, p, q in zip(before, st.pos, st.prev, strict=True):
        if q.z == z0:  # not wrapped
            assert p.z == pytest.approx(z0 - 20.0)


def test_stars_wrap_and_stay_in_range_over_a_long_run():
    st = Stars(2)
    for i in range(2000):
        st.update(1 / 30, 60.0, 0.04 * math.sin(i / 50), 0.05)
    for p in st.pos:
        assert abs(p.x) <= STAR_BOX and abs(p.y) <= STAR_BOX
        assert STAR_NEAR <= p.z <= STAR_FAR


def test_wrapped_star_has_no_streak_from_the_other_side():
    st = Stars(3)
    st.pos[0] = Vec3(10.0, 10.0, STAR_NEAR + 1.0)
    st.update(1.0, 60.0)
    assert st.prev[0] is st.pos[0] and st.pos[0].z > STAR_FAR / 2


def test_pitch_up_moves_stars_down_and_roll_right_moves_right_stars_up():
    st = Stars(1)
    st.pos = [Vec3(0.0, 0.0, 1000.0), Vec3(100.0, 0.0, 1000.0)]
    st.prev = list(st.pos)
    st.update(0.0, 0.0, pitch=0.1)
    assert st.pos[0].y < 0
    st.pos = [Vec3(100.0, 0.0, 1000.0)]
    st.prev = list(st.pos)
    st.update(0.0, 0.0, roll=0.1)
    assert st.pos[0].y > 0 and st.pos[0].x == pytest.approx(100 * math.cos(0.1))


def test_yaw_right_moves_stars_left_in_both_views():
    for rear in (False, True):
        st = Stars(1)
        st.pos = [Vec3(0.0, 0.0, 1000.0)]
        st.prev = list(st.pos)
        st.update(0.0, 0.0, rear=rear, yaw=0.1)
        assert st.pos[0].x < 0 and st.pos[0].y == 0


def test_rear_view_stars_fly_away_instead_of_toward_the_viewer():
    a, b = Stars(1), Stars(1)
    z0 = [p.z for p in a.pos]
    a.update(0.5, 40.0, rear=False)
    b.update(0.5, 40.0, rear=True)
    for z, p, q in zip(z0, a.pos, b.pos, strict=True):
        if abs(p.z - z) < 100:  # not wrapped
            assert p.z == pytest.approx(z - 20.0)
        if abs(q.z - z) < 100:
            assert q.z == pytest.approx(z + 20.0)


def test_streaks_are_one_to_six_px_and_stationary_stars_are_dots():
    st = Stars(4)
    out = Lines()
    st.draw(out, CAM, VP, "d")  # at rest: prev == pos
    assert out.segs and all(length(s) == pytest.approx(1.0) for s in out.segs)
    st.update(1 / 30, 600.0)  # a fast tick
    out = Lines()
    st.draw(out, CAM, VP, "d")
    assert all(1.0 - 1e-9 <= length(s) <= STREAK_MAX + 1e-9 for s in out.segs)
    assert any(length(s) > 1.5 for s in out.segs)  # some really streak


def test_reduced_motion_stops_streaks():
    st = Stars(4)
    st.reduced = True
    st.update(1 / 30, 600.0)
    out = Lines()
    n = st.draw(out, CAM, VP, "d")
    assert n == len(out.segs) > 0
    assert all(length(s) == pytest.approx(1.0) and s[1] == s[3] for s in out.segs)


def test_star_lines_stay_inside_the_viewport():
    vp = Rect(0, 20, 400, 256)
    st = Stars(5)
    st.update(1 / 30, 300.0, 0.02, 0.02)
    out = Lines()
    st.draw(out, CAM, vp, "d")
    for s in out.segs:
        assert 0 <= s[0] <= 400 and 20 <= s[1] <= 256 and 0 <= s[2] <= 400 and 20 <= s[3] <= 256


# -- planet and sun -------------------------------------------------------------------------


def scene(vp=VP):
    return Scenery(Camera(vp.w, vp.h), vp, 1), Ovals(), Lines()


def test_screen_radius_uses_the_tangent_cone_up_close_and_f_r_over_z_far_away():
    R = 8000.0
    assert screen_radius(CAM, 40000.0, 40000.0, R) == pytest.approx(
        CAM.focal * R / math.sqrt(40000.0**2 - R**2)
    )
    assert screen_radius(CAM, 1e6, 1e6, R) == pytest.approx(CAM.focal * R / 1e6)


def test_planet_ahead_is_a_centered_circle_of_the_right_radius():
    sc, ov, ln = scene()
    sc.draw_planet(ov, ln, Vec3(0, 0, 40000), 8000, Vec3(), Mat3(), "w", "d")
    ((cx, cy, r, color),) = ov.circles
    assert (cx, cy) == (pytest.approx(200), pytest.approx(118))
    assert r == pytest.approx(CAM.focal * 8000 / math.sqrt(40000**2 - 8000**2))
    assert color == "w"


def test_planet_behind_is_not_drawn_in_front_view_but_is_in_rear_view():
    from tacet.render.camera import view_basis

    sc, ov, ln = scene()
    sc.draw_planet(ov, ln, Vec3(0, 0, -40000), 8000, Vec3(), Mat3(), "w", "d")
    assert ov.circles == [] and ln.polys == []
    sc.draw_planet(ov, ln, Vec3(0, 0, -40000), 8000, Vec3(), view_basis(Mat3(), True), "w", "d")
    assert len(ov.circles) == 1


def test_inside_the_planet_draws_nothing():
    sc, ov, ln = scene()
    sc.draw_planet(ov, ln, Vec3(0, 0, 100), 8000, Vec3(), Mat3(), "w", "d")
    assert ov.circles == [] and ln.polys == []


def ring_polys(ln):
    return [p for p, c in zip(ln.polys, ln.poly_colors, strict=True) if c == "d"]


def test_equator_is_a_front_arc_in_dim():
    sc, ov, ln = scene()
    basis = Mat3()
    basis.pitch(-0.6)  # look down at the planet, so the equator opens into an ellipse
    sc.draw_planet(ov, ln, Vec3(0, -10000, 40000), 8000, Vec3(), basis, "w", "d")
    rings = ring_polys(ln)
    assert rings, "front arc of the equator should be drawn"
    pts = [(p[i], p[i + 1]) for p in rings for i in range(0, len(p), 2)]
    assert all(inside(x, y) for x, y in pts)
    assert len(pts) < RING_POINTS  # about half the ring, never all of it


def test_equator_far_side_points_are_skipped():
    sc, ov, ln = scene()
    center = Vec3(0, 0, 30000)
    kept = 0
    for i in range(RING_POINTS):
        a = 2 * math.pi * i / RING_POINTS
        p = center + Vec3(math.cos(a), 0, math.sin(a)) * 8000
        kept += p.length_sq() <= center.length_sq()
    assert 0 < kept < RING_POINTS
    sc.draw_planet(ov, ln, center, 8000, Vec3(), Mat3(), "w", "d")
    segments = sum(len(p) // 2 - 1 for p in ring_polys(ln))
    assert 0 < segments <= kept - 1


def test_planet_partly_outside_the_viewport_is_clipped_not_an_oval():
    sc, ov, ln = scene()
    sc.draw_planet(ov, ln, Vec3(0, 0, 12000), 8000, Vec3(), Mat3(), "w", "d")
    assert ov.circles == []
    assert ln.polys
    for p in ln.polys:
        for i in range(0, len(p), 2):
            assert inside(p[i], p[i + 1])


def test_clipped_polylines_respect_the_viewport_offset():
    vp = Rect(0, 20, 400, 256)
    sc, ov, ln = scene(vp)
    sc.draw_planet(ov, ln, Vec3(0, 0, 12000), 8000, Vec3(), Mat3(), "w", "d")
    ys = [p[i] for p in ln.polys for i in range(1, len(p), 2)]
    assert min(ys) >= 20 - 1e-6 and max(ys) <= 256 + 1e-6


def test_sun_is_a_warn_circle_with_three_dim_chords():
    sc, ov, ln = scene()
    sc.draw_sun(ov, ln, Vec3(0, 0, 120000), 15000, Vec3(), Mat3(), "warn", "dim")
    ((cx, cy, r, color),) = ov.circles
    assert color == "warn"
    assert r == pytest.approx(CAM.focal * 15000 / math.sqrt(120000**2 - 15000**2))
    chords = [s for s in ln.segs if s[4] == "dim"]
    assert len(chords) == 3
    assert sorted(round(s[1] - cy, 6) for s in chords) == pytest.approx([-r / 2, 0.0, r / 2])
    for s in chords:
        assert s[1] == s[3] and s[2] > s[0]


def test_sun_is_visible_beyond_the_ship_draw_distance():
    sc, ov, ln = scene()
    sc.draw_sun(ov, ln, Vec3(0, 0, 120000), 15000, Vec3(), Mat3(), "warn", "dim")
    assert len(ov.circles) == 1  # 120,000 u is far past DRAW_FAR for meshes


def test_runs_joins_connected_segments_and_splits_at_gaps():
    ln = Lines()
    r = Runs(ln, VP, "c")
    r.segment(10, 10, 20, 10, VP.w, VP.h)
    r.segment(20, 10, 30, 10, VP.w, VP.h)
    r.segment(100, 100, 110, 100, VP.w, VP.h)  # a gap
    r.flush()
    assert ln.polys == [[10, 10, 20, 10, 30, 10], [100, 100, 110, 100]]


def test_runs_breaks_when_a_segment_leaves_the_viewport():
    ln = Lines()
    r = Runs(ln, VP, "c")
    r.segment(300, 100, 500, 100, VP.w, VP.h)  # exits at x = 400
    r.segment(500, 100, 300, 100, VP.w, VP.h)  # comes back in
    r.flush()
    assert len(ln.polys) == 2
