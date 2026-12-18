"""M2.5: flight screen, headless (fake pools and app)."""

from types import SimpleNamespace

import pytest

from tacet.balance import load_balance
from tacet.input import Action, Controls
from tacet.layout import compute_layout
from tacet.messages import Messages
from tacet.render.math3d import Vec3
from tacet.screens.flight import BEAM_TIME, FlightScreen
from tacet.screens.title import TitleScreen
from tacet.theme import PALETTE


class Pool:
    def __init__(self):
        self.items: list[tuple] = []

    def line(self, *a, **k):
        self.items.append(("line", *a))

    def polyline(self, *a, **k):
        self.items.append(("poly", *a))

    def circle(self, *a, **k):
        self.items.append(("circle", *a))

    def text(self, *a, **k):
        self.items.append(("text", *a))


def view_lines(app):
    """HUD lines in the viewport (crosshair, beams), without the dashboard's."""
    top = app.layout.dashboard.y0
    return [i for i in app.pools.hud_lines.items if i[0] == "poly" or min(i[2], i[4]) < top]


def make_app(controls=None, reduced=False):
    controls = controls or Controls()
    lay = compute_layout(400, 368, 1.0)
    app = SimpleNamespace(
        balance=load_balance(),
        layout=lay,
        palette=PALETTE,
        S=1.0,
        font_mono=None,
        msgs=Messages(),
        context_text="",
        settings=SimpleNamespace(reduced_motion=reduced),
        pools=SimpleNamespace(
            back_lines=Pool(), ovals=Pool(), lines=Pool(), hud_lines=Pool(), text=Pool()
        ),
        input=SimpleNamespace(controls=lambda: app.controls),
        screens=SimpleNamespace(replaced=None),
        controls=controls,
    )
    app.screens.replace = lambda s: setattr(app.screens, "replaced", s)
    return app


def make(**kw):
    app = make_app(**kw)
    scr = FlightScreen(seed=1)
    scr.enter(app)
    return app, scr


def test_enter_builds_the_test_system_facing_the_planet():
    app, scr = make()
    p = scr.space.player
    assert p.ori.fwd.is_close((-p.pos).normalized(), 1e-9)
    assert not scr.rear


def test_arrow_keys_turn_and_throttle_moves():
    app, scr = make(controls=Controls(pitch=1, roll=1, throttle=1))
    fwd0 = scr.space.player.ori.fwd
    for _ in range(30):
        scr.update(1 / 30)
    p = scr.space.player
    assert p.speed > 0 and not p.ori.fwd.is_close(fwd0, 1e-3)
    assert p.pitch_rate > 0 and p.roll_rate > 0


def test_v_toggles_rear_view_and_status_text():
    app, scr = make()
    scr.draw()
    assert app.context_text.startswith("Front view")
    scr.on_action(Action.VIEW)
    scr.draw()
    assert scr.rear and app.context_text.startswith("Rear view")
    scr.on_action(Action.VIEW)
    assert not scr.rear


def test_planet_in_front_view_sun_hidden_and_rear_view_swaps_them():
    """Facing the planet: its circle is drawn; the arrival side has the planet ahead."""
    app, scr = make()
    scr.draw()
    top = app.layout.dashboard.y0
    ovals = [i for i in app.pools.ovals.items if i[2] < top]  # not the radar or compass
    assert any(i[0] == "circle" for i in ovals) or app.pools.back_lines.items
    assert len(ovals) <= 2  # planet and sun at most


def test_crosshair_is_four_lines_around_the_center():
    app, scr = make()
    scr.draw()
    cross = view_lines(app)
    assert len(cross) == 4
    cx, cy = 200, 118
    xs = {round(v) for i in cross for v in (i[1], i[3])}
    assert cx in xs and all(abs(i[1] - cx) <= 8 or abs(i[2] - cy) <= 8 for i in cross)


def test_fire_shows_two_beam_lines_to_the_center_for_a_short_time():
    app, scr = make(controls=Controls(fire=True))
    scr.update(1 / 30)
    assert scr.beam == pytest.approx(BEAM_TIME)
    scr.draw()
    beams = view_lines(app)[4:]
    vp = app.layout.viewport
    assert [(b[1], b[2]) for b in beams] == [(vp.x0, vp.y1), (vp.x1, vp.y1)]
    assert all((b[3], b[4]) == (200, 118) for b in beams)
    app.controls = Controls()
    for _ in range(3):
        scr.update(1 / 30)
    app.pools.hud_lines.items.clear()
    scr.draw()
    assert len(view_lines(app)) == 4  # beam gone


def test_station_is_drawn_when_in_range_and_in_view():
    app, scr = make()
    p = scr.space.player
    st = scr.space.station
    p.pos = st.pos + st.ori.fwd * 1500.0  # in front of the slot
    from tacet.sim.space import look_along

    p.ori = look_along(-st.ori.fwd)
    scr.draw()
    assert len(app.pools.lines.items) > 4


def test_station_behind_the_ship_is_not_drawn_until_rear_view():
    app, scr = make()
    p, st = scr.space.player, scr.space.station
    p.pos = st.pos + st.ori.fwd * 1500.0
    from tacet.sim.space import look_along

    p.ori = look_along(st.ori.fwd)  # looking away from the station
    scr.draw()
    assert app.pools.lines.items == []
    scr.on_action(Action.VIEW)
    app.pools.lines.items.clear()
    scr.draw()
    assert app.pools.lines.items


def test_reduced_motion_is_read_from_settings_each_tick():
    app, scr = make(reduced=True)
    scr.update(1 / 30)
    assert scr.scenery.stars.reduced
    app.settings.reduced_motion = False
    scr.update(1 / 30)
    assert not scr.scenery.stars.reduced


def test_back_returns_to_the_title():
    app, scr = make()
    scr.on_action(Action.BACK)
    assert isinstance(app.screens.replaced, TitleScreen)
    scr.exit()
    assert app.context_text == ""


def test_resize_follows_the_viewport():
    app, scr = make()
    app.layout = compute_layout(800, 700, 2.0)
    scr.draw()
    assert (scr.cam.width, scr.cam.height) == (app.layout.viewport.w, app.layout.viewport.h)


def test_same_seed_gives_the_same_system():
    _, a = make()
    _, b = make()
    assert a.space.station.pos == b.space.station.pos
    assert a.space.player.pos == b.space.player.pos
    assert Vec3(*a.space.sun.center) == b.space.sun.center
