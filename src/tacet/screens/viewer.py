"""Model viewer (`--viewer`, ROADMAP M1.6).

←/→ cycle through the models, W/S move the camera closer or farther, and the model
turns on its own so every side comes into view. The top line shows the model name, the
bottom line the mesh line count and the frame work time.

Drawing goes through `WireRenderer` (M1.5). `BenchScreen` (M1.7, `--bench`) renders a
static scene (the station and 6 ships) for 20 s and reports frame times and line counts.
"""

from collections.abc import Sequence
from typing import Any

from tacet.input import Action
from tacet.render.camera import NEAR, Camera
from tacet.render.math3d import Mat3, Vec3
from tacet.render.mesh import Mesh
from tacet.render.models import BARGE, DRUM, HARRIER, HOUND, KESTREL, MODELS, MOTH, WARDEN
from tacet.render.wire import WireRenderer
from tacet.screens.title import TitleScreen

YAW_RATE = 0.6  # rad/s
PITCH_RATE = 0.23  # rad/s; not a multiple of the yaw rate, so all sides come round
ZOOM_RATE = 2.0  # distance factor per second while W or S is held
FILL = 0.35  # starting projected radius as a fraction of the shorter viewport side
MAX_DIST = 12.0  # farthest distance, as a multiple of the starting distance
MARGIN = 6  # px at S = 1
HINT = "←/→ model   W/S distance   Esc back"


class ViewerScreen:
    paused_by_focus = True

    def __init__(self, models: Sequence[Mesh] = MODELS) -> None:
        self.app: Any = None
        self.models = tuple(models)
        self.index = 0
        self.ori = Mat3()
        self.dist = 0.0
        self.cam: Camera | None = None
        self.wire: WireRenderer | None = None
        self.line_count = 0

    @property
    def mesh(self) -> Mesh:
        return self.models[self.index]

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        vp = app.layout.viewport
        self.cam = Camera(vp.w, vp.h)
        self.wire = WireRenderer(self.cam, vp)
        app.context_text = HINT
        self._select(kw.get("index", 0))

    def exit(self) -> None:
        self.app.context_text = ""

    # -- distance ------------------------------------------------------------------------

    def start_dist(self) -> float:
        cam = self.cam
        assert cam is not None
        return max(
            self.min_dist(), cam.focal * self.mesh.radius / (FILL * min(cam.width, cam.height))
        )

    def min_dist(self) -> float:
        return self.mesh.radius + NEAR + 1.0

    def max_dist(self) -> float:
        return MAX_DIST * self.start_dist()

    def _select(self, i: int) -> None:
        self.index = i % len(self.models)
        self.dist = self.start_dist()

    # -- screen protocol -------------------------------------------------------------------

    def on_action(self, a: Action) -> None:
        if a is Action.ROLL_LEFT:
            self._select(self.index - 1)
        elif a is Action.ROLL_RIGHT:
            self._select(self.index + 1)
        elif a is Action.BACK:
            self.app.screens.replace(TitleScreen())

    def update(self, dt: float) -> None:
        self.ori.yaw(YAW_RATE * dt)
        self.ori.pitch(PITCH_RATE * dt)
        self.ori.orthonormalize()
        held = self.app.input.is_held
        zoom = int(held(Action.THROTTLE_DOWN)) - int(held(Action.THROTTLE_UP))
        if zoom:
            d = self.dist * ZOOM_RATE ** (zoom * dt)
            self.dist = min(self.max_dist(), max(self.min_dist(), d))

    def draw(self) -> None:
        app = self.app
        p, s, pools, vp = app.palette, app.S, app.pools, app.layout.viewport
        assert self.cam is not None and self.wire is not None
        if (self.cam.width, self.cam.height) != (vp.w, vp.h):
            self.cam.resize(vp.w, vp.h)
            self.wire.vp = vp
        mesh = self.mesh
        self.wire.begin(Vec3(), Mat3())
        self.line_count = self.wire.draw(
            pools.lines, mesh, Vec3(0.0, 0.0, self.dist), self.ori, p.wire
        )
        m = round(MARGIN * s)
        title = f"{mesh.name}   {self.index + 1}/{len(self.models)}"
        pools.text.text(vp.x0 + m, vp.y0 + m, title, p.text, app.font_mono, "nw")
        ms = app.stats.work_ms
        info = f"L:{self.line_count}   {ms:.1f} ms   d {self.dist:.0f}"
        pools.text.text(vp.x0 + m, vp.y1 - m, info, p.dim, app.font_mono, "sw")


BENCH_SECONDS = 20.0
# (mesh, position, yaw rate rad/s) for the bench scene: the station and 6 ships.
BENCH_SCENE: tuple[tuple[Mesh, Vec3, float], ...] = (
    (DRUM, Vec3(120.0, 20.0, 800.0), 0.2),
    (KESTREL, Vec3(-30.0, -10.0, 90.0), 0.5),
    (MOTH, Vec3(25.0, 8.0, 120.0), -0.7),
    (HOUND, Vec3(-60.0, 15.0, 200.0), 0.4),
    (BARGE, Vec3(70.0, -12.0, 260.0), -0.3),
    (WARDEN, Vec3(0.0, 25.0, 150.0), 0.8),
    (HARRIER, Vec3(-100.0, 0.0, 340.0), -0.6),
)


class BenchScreen:
    """`--bench`: a static scene for `BENCH_SECONDS`, then print stats and quit."""

    paused_by_focus = False

    def __init__(self, seconds: float = BENCH_SECONDS) -> None:
        self.app: Any = None
        self.seconds = seconds
        self.elapsed = 0.0
        self.done = False
        self.cam: Camera | None = None
        self.wire: WireRenderer | None = None
        self.oris = [Mat3() for _ in BENCH_SCENE]
        self.work: list[float] = []  # seconds of work per frame

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        vp = app.layout.viewport
        self.cam = Camera(vp.w, vp.h)
        self.wire = WireRenderer(self.cam, vp)
        app.stats.log = self.work
        app.context_text = "benchmark"

    def exit(self) -> None:
        self.app.stats.log = None
        self.app.context_text = ""

    def on_action(self, a: Action) -> None:
        if a is Action.BACK:
            self.finish()

    def update(self, dt: float) -> None:
        for (_, _, rate), ori in zip(BENCH_SCENE, self.oris, strict=True):
            ori.yaw(rate * dt)
            ori.orthonormalize()
        self.elapsed += dt
        if self.elapsed >= self.seconds:
            self.finish()

    def finish(self) -> None:
        if not self.done:
            self.done = True
            self.app.bench_report = self.report()
            self.app.root.after_idle(self.app.quit)

    def report(self) -> str:
        ms = sorted(1000 * w for w in self.work)
        if not ms:
            return "bench: no frames"
        p95 = ms[min(len(ms) - 1, int(0.95 * len(ms)))]
        assert self.wire is not None
        return (
            f"bench: {len(ms)} frames, avg {sum(ms) / len(ms):.2f} ms, p95 {p95:.2f} ms, "
            f"max {ms[-1]:.2f} ms, max lines {self.wire.max_lines} "
            f"(budget {self.wire.budget} lines, p95 ≤ 20 ms)"
        )

    def draw(self) -> None:
        app = self.app
        pools, vp = app.pools, app.layout.viewport
        assert self.cam is not None and self.wire is not None
        if (self.cam.width, self.cam.height) != (vp.w, vp.h):
            self.cam.resize(vp.w, vp.h)
            self.wire.vp = vp
        self.wire.begin(Vec3(), Mat3())
        for (mesh, pos, _), ori in zip(BENCH_SCENE, self.oris, strict=True):
            self.wire.draw(pools.lines, mesh, pos, ori, app.palette.wire)
        self.wire.max_lines = max(self.wire.max_lines, self.wire.lines)
