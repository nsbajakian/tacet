"""Flight screen (ROADMAP M2.5): the only place sim and render meet (CLAUDE.md layering).

W/S pitch, A/D yaw, Q/E roll, ↑/↓ change the throttle, V toggles the rear view, J toggles
the time-skip drive, Space fires the laser placeholder (two lines to the center for
0.06 s, RENDERING §8), Esc leaves. The dashboard (M2.6) is filled from the sim here.
"""

from typing import Any

from tacet.input import Action
from tacet.render.camera import Camera, view_basis
from tacet.render.models import MODELS
from tacet.render.scenery import Scenery
from tacet.render.wire import WireRenderer
from tacet.sim.space import Space
from tacet.ui.hud import RADAR_RANGE, Contact, HudState, draw_hud
from tacet.world.rng import SplitMix64

BEAM_TIME = 0.06  # s a laser beam stays on screen
BEAM_PERIOD = 0.25  # s between placeholder shots while Space is held
CROSS_GAP = 3  # px at S = 1, from the center to the start of each crosshair arm
CROSS_LEN = 5  # px at S = 1, length of each arm
DEFAULT_SEED = 1
MESHES = {m.name: m for m in MODELS}


class FlightScreen:
    paused_by_focus = True

    def __init__(self, seed: int | None = None) -> None:
        self.app: Any = None
        self.seed = DEFAULT_SEED if seed is None else seed
        self.space: Space | None = None
        self.cam: Camera | None = None
        self.wire: WireRenderer | None = None
        self.scenery: Scenery | None = None
        self.rear = False
        self.beam = 0.0  # seconds of beam left
        self.cooldown = 0.0

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        if self.space is None:
            self.space = Space.new(app.balance, SplitMix64(self.seed))
        vp = app.layout.viewport
        self.cam = Camera(vp.w, vp.h)
        self.wire = WireRenderer(self.cam, vp)
        self.scenery = Scenery(self.cam, vp, self.seed)

    def exit(self) -> None:
        self.app.context_text = ""

    def on_action(self, a: Action) -> None:
        if a is Action.VIEW:
            self.rear = not self.rear
        elif a is Action.TIME_SKIP:
            assert self.space is not None
            self.space.toggle_time_skip()
            self._post_events()
        elif a is Action.BACK:
            from tacet.screens.title import TitleScreen

            self.app.screens.replace(TitleScreen())

    def update(self, dt: float) -> None:
        space, scenery = self.space, self.scenery
        assert space is not None and scenery is not None
        controls = self.app.input.controls()
        space.step(dt, controls)
        self._post_events()
        p = space.player
        scenery.stars.reduced = self.app.settings.reduced_motion
        scenery.stars.update(
            dt, p.speed, p.pitch_rate * dt, p.roll_rate * dt, self.rear, p.yaw_rate * dt
        )
        self.beam = max(0.0, self.beam - dt)
        self.cooldown = max(0.0, self.cooldown - dt)
        if controls.fire and self.cooldown <= 0.0:
            self.beam, self.cooldown = BEAM_TIME, BEAM_PERIOD

    def draw(self) -> None:
        app, space = self.app, self.space
        p, s, pools, vp = app.palette, app.S, app.pools, app.layout.viewport
        assert space is not None and self.cam and self.wire and self.scenery
        if (self.cam.width, self.cam.height) != (vp.w, vp.h):
            self.cam.resize(vp.w, vp.h)
            self.wire.vp = self.scenery.vp = vp
        player = space.player
        basis = view_basis(player.ori, self.rear)
        scenery = self.scenery

        scenery.draw_stars(pools.back_lines, p.dim)
        scenery.draw_planet(
            pools.ovals, pools.back_lines, space.planet.center, space.planet.radius,
            player.pos, basis, p.wire, p.dim,
        )  # fmt: skip
        scenery.draw_sun(
            pools.ovals, pools.back_lines, space.sun.center, space.sun.radius,
            player.pos, basis, p.warn, p.dim,
        )  # fmt: skip

        self.wire.begin(player.pos, basis)
        for e in space.entities.values():
            if e is not player:
                self.wire.draw(pools.lines, MESHES[e.cls.mesh], e.pos, e.ori, p.wire)

        self._crosshair(pools.hud_lines, p.dim, s)
        if self.beam > 0.0:
            cx, cy = vp.x0 + vp.w / 2, vp.y0 + vp.h / 2
            pools.hud_lines.line(vp.x0, vp.y1, cx, cy, p.wire)
            pools.hud_lines.line(vp.x1, vp.y1, cx, cy, p.wire)
        draw_hud(pools, p, s, app.font_mono, app.layout.dashboard, vp, self.hud_state())
        if not player.alive:
            app.context_text = "Ship lost   Esc: title"
        else:
            view = "Rear" if self.rear else "Front"
            app.context_text = f"{view} view   speed {player.speed:.0f}"

    def _post_events(self) -> None:
        assert self.space is not None
        for text, level in self.space.drain_events():
            self.app.msgs.post(text, level=level)

    def hud_state(self) -> HudState:
        """A snapshot of the sim in the player's frame for `ui/hud.py`."""
        space = self.space
        assert space is not None
        pl = space.player
        cls, bal = pl.cls, space.balance
        rel = lambda pos: pl.ori.to_local(pos - pl.pos)  # noqa: E731
        contacts = [
            Contact(rel(e.pos), e.role.name.lower(), e.hostile_to_player)
            for e in space.entities.values()
            if e is not pl and e.alive
        ]
        to_station = rel(space.station.pos)
        compass = to_station if to_station.length() <= RADAR_RANGE else rel(space.planet.center)
        locked = space.mass_locked()
        return HudState(
            speed=((space.flight or bal.flight).time_skip_speed if space.time_skip else pl.speed)
            / cls.max_speed,
            speed_set=pl.speed / cls.max_speed if space.time_skip else None,
            fore=pl.shield_fore / cls.shield if cls.shield else 0.0,
            aft=pl.shield_aft / cls.shield if cls.shield else 0.0,
            energy=pl.energy / cls.energy if cls.energy else 0.0,
            laser=0.0,  # laser heat arrives with combat (M4)
            heat=pl.cabin_heat / bal.system.sun_heat.heat_limit,
            missiles=pl.missiles,
            missiles_max=cls.missiles,
            time_skip=space.time_skip,
            mass_locked=locked,
            safe_zone=space.in_safe_zone(),
            contacts=contacts,
            compass=compass,
            altitude_low=space.altitude_low() and pl.alive,
            rear=self.rear,
        )

    def _crosshair(self, lines: Any, color: str, s: float) -> None:
        vp = self.app.layout.viewport
        cx, cy = vp.x0 + vp.w / 2, vp.y0 + vp.h / 2
        gap, ln = round(CROSS_GAP * s), round(CROSS_LEN * s)
        lines.line(cx - gap - ln, cy, cx - gap, cy, color)
        lines.line(cx + gap, cy, cx + gap + ln, cy, color)
        lines.line(cx, cy - gap - ln, cx, cy - gap, color)
        lines.line(cx, cy + gap, cx, cy + gap + ln, color)
