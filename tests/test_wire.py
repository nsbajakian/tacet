"""M1.5: WireRenderer — K-matrix transform, back-face selection, clipping, LOD, budget."""

import math

import pytest

from tacet.layout import Rect
from tacet.render import models
from tacet.render.camera import Camera, view_basis
from tacet.render.math3d import Mat3, Vec3
from tacet.render.wire import LOD_RADIUS, WireRenderer

VP = Rect(0, 20, 400, 256)


class Lines:
    def __init__(self):
        self.drawn = []

    def line(self, x0, y0, x1, y1, color, width=1):
        self.drawn.append((x0, y0, x1, y1))


def make(cam_pos=None, basis=None, budget=300):
    cam = Camera(VP.w, VP.h)
    w = WireRenderer(cam, VP, budget)
    w.begin(cam_pos or Vec3(), basis or Mat3())
    return w, Lines()


def test_cube_head_on_shows_only_the_front_face():
    w, out = make()
    assert w.draw(out, models.CANISTER, Vec3(0, 0, 20), Mat3(), "c") == 4
    assert w.lines == 4


def test_cube_at_angle_shows_three_faces():
    w, out = make()
    ori = Mat3()
    ori.yaw(0.6)
    ori.pitch(0.5)
    n = w.draw(out, models.CANISTER, Vec3(0, 0, 20), ori, "c")
    assert n == 9  # three visible faces share 3 edges: 12 − 3 hidden


def test_visible_edges_match_world_space_back_face_test():
    # Camera and entity both rotated: K must combine both orientations.
    cam_ori = Mat3()
    cam_ori.yaw(0.4)
    cam_ori.roll(0.3)
    ent = Mat3()
    ent.pitch(0.7)
    ent.yaw(-1.1)
    cpos = Vec3(10, -5, 3)
    mesh = models.HOUND
    epos = cpos + cam_ori.to_world(Vec3(4, 2, 90))
    w, out = make(cpos, cam_ori)
    got = w.draw(out, mesh, epos, ent, "c")
    pts = [ent.to_world(v) + epos - cpos for v in mesh.verts]
    facing = [
        ent.to_world(n).dot(pts[f[0]]) < 0 for f, n in zip(mesh.faces, mesh.normals, strict=True)
    ]
    want = sum(1 for _, _, fa, fb in mesh.edges if facing[fa] or facing[fb])
    assert got == want > 0


def test_rear_view_sees_what_is_behind():
    ship = Mat3()
    mesh = models.CANISTER
    w, out = make(basis=view_basis(ship, rear=True))
    assert w.draw(out, mesh, Vec3(0, 0, 20), ship, "c") == 0  # in front: behind the rear camera
    assert w.draw(out, mesh, Vec3(0, 0, -20), ship, "c") == 4


def test_culled_behind_outside_and_too_far():
    w, out = make()
    m = models.CANISTER
    assert w.draw(out, m, Vec3(0, 0, -50), Mat3(), "c") == 0
    assert w.draw(out, m, Vec3(500, 0, 50), Mat3(), "c") == 0
    assert w.draw(out, m, Vec3(0, 0, 40_000), Mat3(), "c") == 0
    assert out.drawn == []


def test_clipped_to_viewport_and_near_plane():
    w, out = make()
    w.draw(out, models.BARGE, Vec3(25, 0, 20), Mat3(), "c")
    assert out.drawn
    for x0, y0, x1, y1 in out.drawn:
        for x, y in ((x0, y0), (x1, y1)):
            assert VP.x0 <= x <= VP.x1 and VP.y0 <= y <= VP.y1


def test_distant_entity_is_a_two_pixel_dot():
    w, out = make()
    cam = w.cam
    dist = cam.focal * models.HOUND.radius / (LOD_RADIUS * 0.5)
    n = w.draw(out, models.HOUND, Vec3(0, 0, dist), Mat3(), "c")
    assert n == 1
    x0, y0, x1, y1 = out.drawn[0]
    assert math.hypot(x1 - x0, y1 - y0) == pytest.approx(2.0)
    assert (x0 + x1) / 2 == pytest.approx(VP.x0 + cam.cx)
    assert (y0 + y1) / 2 == pytest.approx(VP.y0 + cam.cy)


def test_drum_slot_decal_only_when_cap_faces_camera():
    w, out = make()
    pos = Vec3(0, 0, 900)
    toward = Mat3()
    toward.yaw(math.pi)
    with_slot = w.draw(out, models.DRUM, pos, toward, "c")
    plain = w.draw(out, models.DRUM, pos, toward, "c", decals=())
    assert with_slot == plain + 4
    away = Mat3()
    assert w.draw(out, models.DRUM, pos, away, "c") == w.draw(out, models.DRUM, pos, away, "c", ())


def test_line_budget_counter_and_max():
    w, out = make(budget=10)
    w.draw(out, models.CANISTER, Vec3(0, 0, 20), Mat3(), "c")
    assert not w.over_budget
    w.draw(out, models.CANISTER, Vec3(0, 0, 25), Mat3(), "c")
    w.draw(out, models.CANISTER, Vec3(0, 0, 30), Mat3(), "c")
    assert w.lines == 12 and w.over_budget
    w.begin(Vec3(), Mat3())
    assert w.lines == 0 and w.max_lines == 12


def test_bench_scene_stays_under_300_lines():
    from tacet.screens.viewer import BENCH_SCENE

    w, out = make()
    worst = 0
    for step in range(60):
        w.begin(Vec3(), Mat3())
        for mesh, pos, rate in BENCH_SCENE:
            o = Mat3()
            o.yaw(rate * step * 0.4)
            o.pitch(0.05 * step)
            w.draw(out, mesh, pos, o, "c")
        worst = max(worst, w.lines)
    assert 0 < worst <= 300
