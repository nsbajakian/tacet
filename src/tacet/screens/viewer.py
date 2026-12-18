"""Model viewer (`--viewer`, ROADMAP M1.6).

←/→ cycle through the models, W/S move the camera closer or farther, and the model
turns on its own so every side comes into view. The top line shows the model name, the
bottom line the mesh line count and the frame work time.

`draw_mesh` is a stand-in for `WireRenderer` (M1.5): the same back-face edge selection
(ADR-008) and clipping, for one mesh in front of a fixed camera.
"""

from collections.abc import Sequence
from typing import Any

from tacet.input import Action
from tacet.layout import Rect
from tacet.render.camera import NEAR, Camera, clip_near, clip_rect
from tacet.render.math3d import Mat3, Vec3
from tacet.render.mesh import Mesh
from tacet.render.models import DECALS, MODELS
from tacet.screens.title import TitleScreen

YAW_RATE = 0.6  # rad/s
PITCH_RATE = 0.23  # rad/s; not a multiple of the yaw rate, so all sides come round
ZOOM_RATE = 2.0  # distance factor per second while W or S is held
FILL = 0.35  # starting projected radius as a fraction of the shorter viewport side
MAX_DIST = 12.0  # farthest distance, as a multiple of the starting distance
MARGIN = 6  # px at S = 1
HINT = "←/→ model   W/S distance   Esc back"


def draw_mesh(
    lines: Any,
    cam: Camera,
    vp: Rect,
    mesh: Mesh,
    ori: Mat3,
    pos: Vec3,
    color: str,
    decals: Sequence[tuple[int, Sequence[Vec3]]] = (),
) -> int:
    """Draw the visible edges of `mesh` at camera-space `pos`; return the line count.

    An edge is drawn if at least one of its two faces faces the camera (ADR-008). A
    decal loop is drawn while its face does.
    """
    pts = [ori.to_world(v) + pos for v in mesh.verts]
    facing = [
        ori.to_world(n).dot(pts[face[0]]) < 0.0
        for face, n in zip(mesh.faces, mesh.normals, strict=True)
    ]
    count = 0
    for a, b, fa, fb in mesh.edges:
        if facing[fa] or facing[fb]:
            count += _segment(lines, cam, vp, pts[a], pts[b], color)
    for face, loop in decals:
        if facing[face]:
            cps = [ori.to_world(v) + pos for v in loop]
            for i, p in enumerate(cps):
                count += _segment(lines, cam, vp, p, cps[(i + 1) % len(cps)], color)
    return count


def _segment(lines: Any, cam: Camera, vp: Rect, a: Vec3, b: Vec3, color: str) -> int:
    seg = clip_near(a, b)
    if seg is None:
        return 0
    x0, y0 = cam.project(seg[0])
    x1, y1 = cam.project(seg[1])
    clipped = clip_rect(x0, y0, x1, y1, cam.width, cam.height)
    if clipped is None:
        return 0
    x0, y0, x1, y1 = clipped
    lines.line(vp.x0 + x0, vp.y0 + y0, vp.x0 + x1, vp.y0 + y1, color)
    return 1


class ViewerScreen:
    paused_by_focus = True

    def __init__(self, models: Sequence[Mesh] = MODELS) -> None:
        self.app: Any = None
        self.models = tuple(models)
        self.index = 0
        self.ori = Mat3()
        self.dist = 0.0
        self.cam: Camera | None = None
        self.line_count = 0

    @property
    def mesh(self) -> Mesh:
        return self.models[self.index]

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        vp = app.layout.viewport
        self.cam = Camera(vp.w, vp.h)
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
        assert self.cam is not None
        if (self.cam.width, self.cam.height) != (vp.w, vp.h):
            self.cam.resize(vp.w, vp.h)
        mesh = self.mesh
        self.line_count = draw_mesh(
            pools.lines, self.cam, vp, mesh, self.ori, Vec3(0.0, 0.0, self.dist), p.wire,
            DECALS.get(mesh.name, ()),
        )  # fmt: skip
        m = round(MARGIN * s)
        title = f"{mesh.name}   {self.index + 1}/{len(self.models)}"
        pools.text.text(vp.x0 + m, vp.y0 + m, title, p.text, app.font_mono, "nw")
        ms = app.stats.work_ms
        info = f"L:{self.line_count}   {ms:.1f} ms   d {self.dist:.0f}"
        pools.text.text(vp.x0 + m, vp.y1 - m, info, p.dim, app.font_mono, "sw")
