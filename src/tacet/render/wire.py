"""Hidden-line wireframe renderer (RENDERING §3–5, ADR-008).

For each entity: cull by bounding sphere, build the model→camera matrix `K`, pick the
edges whose faces point at the camera, clip them to the near plane and the viewport, and
hand the segments to a line pool. Far or tiny entities become a 2 px dot (LOD).

No tkinter: `lines` only needs a `line(x0, y0, x1, y1, color)` method.
"""

from collections.abc import Sequence
from typing import Any

from tacet.layout import Rect
from tacet.render.camera import NEAR, Camera, clip_near, clip_rect
from tacet.render.math3d import Mat3, Vec3
from tacet.render.mesh import Mesh
from tacet.render.models import DECALS

LOD_RADIUS = 1.5  # projected radius in px below which a mesh is drawn as a dot
LOD_SIZE = 2.0  # dot length in px
LINE_BUDGET = 300  # lines per frame in combat scenes (RENDERING §7)

Decals = Sequence[tuple[int, Sequence[Vec3]]]


class WireRenderer:
    """Draws meshes for one camera into a viewport; counts the lines it emits per frame."""

    def __init__(self, cam: Camera, vp: Rect, budget: int = LINE_BUDGET) -> None:
        self.cam = cam
        self.vp = vp
        self.budget = budget
        self.lines = 0  # lines emitted since `begin`
        self.max_lines = 0  # most lines in any finished frame
        self._basis = Mat3()
        self._pos = Vec3()

    @property
    def over_budget(self) -> bool:
        return self.lines > self.budget

    def begin(self, cam_pos: Vec3, cam_basis: Mat3) -> None:
        """Start a frame. `cam_basis` is the camera's axes (use `view_basis` for rear view)."""
        self.max_lines = max(self.max_lines, self.lines)
        self.lines = 0
        self._pos = cam_pos
        self._basis = cam_basis

    def draw(
        self,
        out: Any,
        mesh: Mesh,
        pos: Vec3,
        ori: Mat3,
        color: str,
        decals: Decals | None = None,
    ) -> int:
        """Draw one entity at world `pos` with orientation `ori`; return its line count.

        `decals` defaults to the mesh's entry in `models.DECALS`.
        """
        cam, mc = self.cam, self._basis
        t = mc.to_local(pos - self._pos)
        if not cam.sphere_visible(t, mesh.radius):
            return 0
        if t.z >= NEAR and cam.projected_radius(t, mesh.radius) < LOD_RADIUS:
            return self._dot(out, t, color)

        # K[i][j] = camera axis i · body axis j: one row per camera axis, columns are
        # where the body's right/up/fwd land in camera space.
        mr, mu, mf = mc.right, mc.up, mc.fwd
        er, eu, ef = ori.right, ori.up, ori.fwd
        k00, k01, k02 = mr.dot(er), mr.dot(eu), mr.dot(ef)
        k10, k11, k12 = mu.dot(er), mu.dot(eu), mu.dot(ef)
        k20, k21, k22 = mf.dot(er), mf.dot(eu), mf.dot(ef)
        tx, ty, tz = t.x, t.y, t.z

        def to_cam(v: Vec3) -> Vec3:
            return Vec3(
                tx + k00 * v.x + k01 * v.y + k02 * v.z,
                ty + k10 * v.x + k11 * v.y + k12 * v.z,
                tz + k20 * v.x + k21 * v.y + k22 * v.z,
            )

        pts = [to_cam(v) for v in mesh.verts]
        facing = []
        for face, n in zip(mesh.faces, mesh.normals, strict=True):
            nx = k00 * n.x + k01 * n.y + k02 * n.z
            ny = k10 * n.x + k11 * n.y + k12 * n.z
            nz = k20 * n.x + k21 * n.y + k22 * n.z
            p = pts[face[0]]
            facing.append(nx * p.x + ny * p.y + nz * p.z < 0.0)

        count = 0
        for a, b, fa, fb in mesh.edges:
            if facing[fa] or facing[fb]:
                count += self._segment(out, pts[a], pts[b], color)
        if decals is None:
            decals = DECALS.get(mesh.name, ())
        for face, loop in decals:
            if facing[face]:
                cps = [to_cam(v) for v in loop]
                for i, p in enumerate(cps):
                    count += self._segment(out, p, cps[(i + 1) % len(cps)], color)
        self.lines += count
        return count

    def _dot(self, out: Any, t: Vec3, color: str) -> int:
        cam = self.cam
        x, y = cam.project(t)
        h = LOD_SIZE / 2
        n = self._emit(out, x - h, y, x + h, y, color)
        self.lines += n
        return n

    def _segment(self, out: Any, a: Vec3, b: Vec3, color: str) -> int:
        seg = clip_near(a, b)
        if seg is None:
            return 0
        cam = self.cam
        x0, y0 = cam.project(seg[0])
        x1, y1 = cam.project(seg[1])
        return self._emit(out, x0, y0, x1, y1, color)

    def _emit(self, out: Any, x0: float, y0: float, x1: float, y1: float, color: str) -> int:
        cam, vp = self.cam, self.vp
        clipped = clip_rect(x0, y0, x1, y1, cam.width, cam.height)
        if clipped is None:
            return 0
        x0, y0, x1, y1 = clipped
        out.line(vp.x0 + x0, vp.y0 + y0, vp.x0 + x1, vp.y0 + y1, color)
        return 1
