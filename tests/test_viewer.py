"""M1.6: model viewer, headless (fake pools and app)."""

import math
from types import SimpleNamespace

import pytest

from tacet.input import Action
from tacet.layout import Rect
from tacet.render import models
from tacet.render.camera import Camera
from tacet.render.math3d import Mat3, Vec3
from tacet.render.wire import WireRenderer
from tacet.screens.viewer import BENCH_SCENE, BenchScreen, ViewerScreen

VP = Rect(0, 20, 400, 256)


class Lines:
    def __init__(self):
        self.drawn = []

    def line(self, x0, y0, x1, y1, color, width=1):
        self.drawn.append((x0, y0, x1, y1))


class Text:
    def __init__(self):
        self.drawn = []

    def text(self, x, y, s, color, font, anchor="nw"):
        self.drawn.append(s)


def draw_mesh(lines, cam, vp, mesh, ori, pos, color, decals=()):
    w = WireRenderer(cam, vp)
    w.begin(Vec3(), Mat3())
    return w.draw(lines, mesh, pos, ori, color, decals)


def orientations(n=8):
    out = []
    for i in range(n):
        for j in range(n):
            o = Mat3()
            o.yaw(2 * math.pi * i / n)
            o.pitch(math.pi * (j / (n - 1) - 0.5))
            o.roll(0.37 * j)
            out.append(o)
    return out


def front_facing(mesh, ori, pos):
    pts = [ori.to_world(v) + pos for v in mesh.verts]
    return [
        ori.to_world(n).dot(pts[f[0]]) < 0 for f, n in zip(mesh.faces, mesh.normals, strict=True)
    ]


@pytest.mark.parametrize("mesh", models.MODELS, ids=lambda m: m.name)
def test_every_model_renders_from_all_angles(mesh):
    cam = Camera(VP.w, VP.h)
    dist = cam.focal * mesh.radius / (0.35 * min(VP.w, VP.h))
    pos = Vec3(0, 0, dist)
    decals = models.DECALS.get(mesh.name, ())
    for ori in orientations():
        lines = Lines()
        n = draw_mesh(lines, cam, VP, mesh, ori, pos, "c", decals)
        facing = front_facing(mesh, ori, pos)
        want = sum(1 for _, _, fa, fb in mesh.edges if facing[fa] or facing[fb])
        want += sum(len(loop) for face, loop in decals if facing[face])
        assert n == len(lines.drawn) == want  # fully on screen: nothing clipped away
        assert 3 <= n < len(mesh.edges) + 4  # some edges are always hidden
        for x0, y0, x1, y1 in lines.drawn:
            for x, y in ((x0, y0), (x1, y1)):
                assert VP.x0 <= x <= VP.x1 and VP.y0 <= y <= VP.y1


def test_cube_head_on_shows_only_the_front_face():
    cam = Camera(VP.w, VP.h)
    lines = Lines()
    assert draw_mesh(lines, cam, VP, models.CANISTER, Mat3(), Vec3(0, 0, 20), "c") == 4


def test_drum_slot_drawn_only_when_cap_faces_camera():
    cam = Camera(VP.w, VP.h)
    pos = Vec3(0, 0, 900)
    decals = models.DECALS["drum"]
    facing_cam = Mat3()
    facing_cam.yaw(math.pi)  # +fwd cap turned toward the camera
    with_slot = draw_mesh(Lines(), cam, VP, models.DRUM, facing_cam, pos, "c", decals)
    plain = draw_mesh(Lines(), cam, VP, models.DRUM, facing_cam, pos, "c")
    assert with_slot == plain + 4
    away = Mat3()
    assert draw_mesh(Lines(), cam, VP, models.DRUM, away, pos, "c", decals) == draw_mesh(
        Lines(), cam, VP, models.DRUM, away, pos, "c"
    )


def test_partly_behind_camera_is_clipped():
    cam = Camera(VP.w, VP.h)
    lines = Lines()
    draw_mesh(lines, cam, VP, models.BARGE, Mat3(), Vec3(0, 0, 10), "c")
    for x0, y0, x1, y1 in lines.drawn:
        for x, y in ((x0, y0), (x1, y1)):
            assert VP.x0 <= x <= VP.x1 and VP.y0 <= y <= VP.y1


def make_viewer():
    held = set()
    replaced = []
    app = SimpleNamespace(
        layout=SimpleNamespace(viewport=VP),
        context_text="",
        input=SimpleNamespace(is_held=lambda a: a in held),
        palette=SimpleNamespace(wire="w", text="t", dim="d"),
        S=1.0,
        pools=SimpleNamespace(lines=Lines(), text=Text()),
        stats=SimpleNamespace(work_ms=3.25),
        font_mono=None,
        screens=SimpleNamespace(replace=replaced.append),
    )
    v = ViewerScreen()
    v.enter(app)
    return v, app, held, replaced


def test_cycle_wraps_both_ways():
    v, *_ = make_viewer()
    assert v.mesh.name == "kestrel"
    v.on_action(Action.ROLL_LEFT)
    assert v.mesh.name == "canister"
    v.on_action(Action.ROLL_RIGHT)
    v.on_action(Action.ROLL_RIGHT)
    assert v.mesh.name == "moth"


def test_switching_resets_distance_to_fit_the_model():
    v, *_ = make_viewer()
    for _ in range(len(models.MODELS)):
        assert v.dist == pytest.approx(v.start_dist())
        assert v.dist >= v.min_dist()
        v.on_action(Action.ROLL_RIGHT)
    v.index = models.MODELS.index(models.DRUM)
    assert v.start_dist() > v.mesh.radius


def test_auto_rotate_keeps_basis_orthonormal():
    v, *_ = make_viewer()
    fwd = v.ori.fwd
    for _ in range(300):
        v.update(1 / 30)
    assert not v.ori.fwd.is_close(fwd, 1e-3)
    o = v.ori
    for a in (o.right, o.up, o.fwd):
        assert a.length() == pytest.approx(1.0, abs=1e-9)
    assert o.right.dot(o.up) == pytest.approx(0.0, abs=1e-9)
    assert o.up.dot(o.fwd) == pytest.approx(0.0, abs=1e-9)


def test_w_and_s_change_distance_within_limits():
    v, _, held, _ = make_viewer()
    d0 = v.dist
    held.add(Action.THROTTLE_UP)  # W: closer
    v.update(1 / 30)
    assert v.dist < d0
    for _ in range(600):
        v.update(1 / 30)
    assert v.dist == pytest.approx(v.min_dist())
    held.clear()
    held.add(Action.THROTTLE_DOWN)  # S: farther
    for _ in range(900):
        v.update(1 / 30)
    assert v.dist == pytest.approx(v.max_dist())


def test_draw_shows_name_line_count_and_frame_ms():
    v, app, *_ = make_viewer()
    v.draw()
    texts = app.pools.text.drawn
    assert texts[0].startswith("kestrel")
    assert f"L:{v.line_count}" in texts[1] and "3.2 ms" in texts[1]
    assert v.line_count == len(app.pools.lines.drawn) > 0
    assert app.context_text


def test_back_returns_to_title_and_clears_hint():
    from tacet.screens.title import TitleScreen

    v, app, _, replaced = make_viewer()
    v.on_action(Action.BACK)
    assert isinstance(replaced[0], TitleScreen)
    v.exit()
    assert app.context_text == ""


def test_bench_scene_fits_budget_and_reports():
    v, app, *_ = make_viewer()
    app.stats = SimpleNamespace(log=None, work_ms=0.0)
    app.root = SimpleNamespace(after_idle=lambda f: None)
    app.bench_report = ""
    app.quit = lambda: None
    b = BenchScreen(seconds=1.0)
    b.enter(app)
    assert len(BENCH_SCENE) == 7  # drum + 6 ships
    for _ in range(40):
        b.update(1 / 30)
        app.pools.lines.drawn.clear()
        b.draw()
        app.stats.log.append(0.004)
    assert b.done and b.wire.max_lines <= 300
    assert "p95" in app.bench_report and "max lines" in app.bench_report
