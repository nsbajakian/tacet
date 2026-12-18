import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tacet.render.camera import DRAW_FAR, NEAR, Camera, clip_near, clip_rect, view_basis
from tacet.render.math3d import Mat3, Vec3

W, H = 400, 236


@pytest.fixture
def cam():
    return Camera(W, H)


def test_constants(cam):
    assert cam.focal == pytest.approx(285.6, abs=0.05)
    assert math.degrees(cam.vfov) == pytest.approx(45, abs=1)


def test_resize_scales_focal(cam):
    cam.resize(2 * W, 2 * H)
    assert cam.focal == pytest.approx(2 * 285.6, abs=0.1)
    with pytest.raises(ValueError):
        cam.resize(0, H)


def test_center_maps_to_viewport_center(cam):
    assert cam.project(Vec3(0, 0, 100)) == (W / 2, H / 2)


def test_projection_directions(cam):
    sx, sy = cam.project(Vec3(10, 10, 100))
    assert sx > W / 2  # right is right
    assert sy < H / 2  # up is up the screen
    # a point on the horizontal FOV edge lands on the viewport edge
    edge = Vec3(100 * math.tan(math.radians(35)), 0, 100)
    assert cam.project(edge)[0] == pytest.approx(W)


def test_rear_view_basis():
    ori = Mat3()
    rear = view_basis(ori, rear=True)
    assert (rear.right, rear.up, rear.fwd) == (Vec3(-1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, -1))
    assert view_basis(ori) is ori
    # something behind the ship is in front of the rear camera
    assert rear.to_local(Vec3(0, 0, -50)).z == 50


class TestSphereCulling:
    def test_in_front(self, cam):
        assert cam.sphere_visible(Vec3(0, 0, 100), 10)

    def test_behind(self, cam):
        assert not cam.sphere_visible(Vec3(0, 0, -50), 10)
        assert not cam.sphere_visible(Vec3(0, 0, NEAR - 10.5), 10)

    def test_straddling_near_plane(self, cam):
        assert cam.sphere_visible(Vec3(0, 0, 0), 10)

    def test_outside_frustum_sides(self, cam):
        z = 100
        x_edge = z * cam.kx
        y_edge = z * cam.ky
        assert not cam.sphere_visible(Vec3(x_edge + 11, 0, z), 10)
        assert not cam.sphere_visible(Vec3(-x_edge - 11, 0, z), 10)
        assert not cam.sphere_visible(Vec3(0, y_edge + 11, z), 10)
        assert not cam.sphere_visible(Vec3(0, -y_edge - 11, z), 10)
        assert cam.sphere_visible(Vec3(x_edge + 9, 0, z), 10)
        assert cam.sphere_visible(Vec3(0, -y_edge - 9, z), 10)

    def test_too_far(self, cam):
        assert not cam.sphere_visible(Vec3(0, 0, DRAW_FAR + 1), 10)
        assert cam.sphere_visible(Vec3(0, 0, DRAW_FAR), 10)

    def test_projected_radius(self, cam):
        assert cam.projected_radius(Vec3(0, 0, 1000), 2) == pytest.approx(cam.focal * 0.002)


class TestNearClip:
    def test_fully_in(self):
        a, b = Vec3(0, 0, 5), Vec3(1, 1, 50)
        assert clip_near(a, b) == (a, b)

    def test_fully_behind(self):
        assert clip_near(Vec3(0, 0, 1), Vec3(5, 5, -20)) is None
        assert clip_near(Vec3(0, 0, -1), Vec3(0, 0, -1)) is None

    def test_crossing_a_behind(self):
        a, b = Vec3(0, 0, 0), Vec3(10, -10, 10)
        ca, cb = clip_near(a, b)
        assert cb == b
        assert ca.z == pytest.approx(NEAR)
        assert ca.is_close(Vec3(2, -2, NEAR), 1e-12)

    def test_crossing_b_behind(self):
        a, b = Vec3(4, 0, 12), Vec3(4, 0, -8)
        ca, cb = clip_near(a, b)
        assert ca == a
        assert cb.is_close(Vec3(4, 0, NEAR), 1e-12)

    def test_endpoint_on_plane_kept(self):
        a, b = Vec3(0, 0, NEAR), Vec3(0, 0, 9)
        assert clip_near(a, b) == (a, b)

    def test_degenerate(self):
        p = Vec3(1, 2, 10)
        assert clip_near(p, p) == (p, p)
        q = Vec3(1, 2, 0)
        assert clip_near(q, q) is None


class TestLiangBarsky:
    def test_inside(self):
        assert clip_rect(10, 10, 100, 200, W, H) == (10, 10, 100, 200)

    def test_fully_outside(self):
        assert clip_rect(-10, -10, -1, 50, W, H) is None
        assert clip_rect(500, 10, 600, 20, W, H) is None
        assert clip_rect(10, 300, 300, 400, W, H) is None

    def test_misses_corner(self):
        # passes outside the top-left corner, crossing both extended edges
        assert clip_rect(-20, 10, 10, -20, W, H) is None

    def test_crosses_corner(self):
        got = clip_rect(-10, 10, 10, -10, W, H)
        assert got == pytest.approx((0, 0, 0, 0))

    def test_diagonal_through_viewport(self):
        got = clip_rect(-W, -H, 2 * W, 2 * H, W, H)
        assert got == pytest.approx((0, 0, W, H))

    def test_horizontal_crossing(self):
        assert clip_rect(-50, 100, 450, 100, W, H) == pytest.approx((0, 100, W, 100))

    def test_on_boundary(self):
        assert clip_rect(0, 0, W, 0, W, H) == (0, 0, W, 0)

    def test_degenerate_point(self):
        assert clip_rect(5, 5, 5, 5, W, H) == (5, 5, 5, 5)
        assert clip_rect(-5, 5, -5, 5, W, H) is None

    def test_huge_values(self):
        got = clip_rect(200, 118, 1e12, -1e12, W, H)
        assert got is not None
        assert 0 <= got[2] <= W and 0 <= got[3] <= H


coords = st.floats(min_value=-5000, max_value=5000, allow_nan=False)


@given(coords, coords, coords, coords)
def test_clipped_endpoints_inside_viewport(x0, y0, x1, y1):
    got = clip_rect(x0, y0, x1, y1, W, H)
    if got is None:
        # no sampled point of the segment is strictly inside the viewport
        for i in range(101):
            t = i / 100
            x, y = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
            assert not (1e-6 < x < W - 1e-6 and 1e-6 < y < H - 1e-6)
        return
    eps = 1e-6
    for x, y in (got[:2], got[2:]):
        assert -eps <= x <= W + eps
        assert -eps <= y <= H + eps


@given(coords, coords, st.floats(-100, 100), coords, coords, st.floats(-100, 100))
def test_near_clip_property(ax, ay, az, bx, by, bz):
    got = clip_near(Vec3(ax, ay, az), Vec3(bx, by, bz))
    if az < NEAR and bz < NEAR:
        assert got is None
    else:
        assert got is not None
        for p in got:
            assert p.z >= NEAR - 1e-9
