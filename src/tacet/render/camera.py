"""Projection, culling and clipping (RENDERING §2, §3, §5).

Camera space: `x` right, `y` up, `z` forward. Screen space: origin at the top left of
the viewport, `y` down.
"""

import math

from tacet.render.math3d import Mat3, Vec3

HFOV = math.radians(70.0)
NEAR = 2.0
DRAW_FAR = 30_000.0

Point = tuple[float, float]


class Camera:
    """Projection constants for a `width × height` viewport."""

    __slots__ = ("width", "height", "focal", "cx", "cy", "kx", "ky")

    def __init__(self, width: float, height: float):
        self.resize(width, height)

    def resize(self, width: float, height: float) -> None:
        if width <= 0 or height <= 0:
            raise ValueError(f"viewport must be positive, got {width} × {height}")
        self.width = float(width)
        self.height = float(height)
        self.focal = (self.width / 2) / math.tan(HFOV / 2)
        self.cx = self.width / 2
        self.cy = self.height / 2
        # half-extent of the view per unit depth, for frustum tests
        self.kx = self.width / (2 * self.focal)
        self.ky = self.height / (2 * self.focal)

    @property
    def vfov(self) -> float:
        return 2 * math.atan(self.ky)

    def project(self, p: Vec3) -> Point:
        """Camera-space point (with `z >= NEAR`) to screen pixels."""
        f = self.focal / p.z
        return (self.cx + p.x * f, self.cy - p.y * f)

    def sphere_visible(self, t: Vec3, radius: float) -> bool:
        """False if a sphere at camera-space `t` is behind, outside the frustum or too far."""
        if t.z + radius < NEAR or t.z > DRAW_FAR:
            return False
        if abs(t.x) - radius > t.z * self.kx:
            return False
        return abs(t.y) - radius <= t.z * self.ky

    def projected_radius(self, t: Vec3, radius: float) -> float:
        """Screen radius in pixels of a sphere at camera-space `t` (`t.z > 0`)."""
        return self.focal * radius / t.z


def view_basis(ori: Mat3, rear: bool = False) -> Mat3:
    """The camera basis for a ship's orientation; rear view is `(−right, up, −fwd)`."""
    if rear:
        return Mat3(-ori.right, ori.up, -ori.fwd)
    return ori


def clip_near(a: Vec3, b: Vec3) -> tuple[Vec3, Vec3] | None:
    """Clip a camera-space segment to `z >= NEAR`; None if it is fully behind."""
    a_out = a.z < NEAR
    b_out = b.z < NEAR
    if a_out and b_out:
        return None
    if a_out:
        return (a + (b - a) * ((NEAR - a.z) / (b.z - a.z)), b)
    if b_out:
        return (a, b + (a - b) * ((NEAR - b.z) / (a.z - b.z)))
    return (a, b)


def clip_rect(
    x0: float, y0: float, x1: float, y1: float, width: float, height: float
) -> tuple[float, float, float, float] | None:
    """Liang–Barsky clip of a 2D segment to `[0, width] × [0, height]`.

    Returns the clipped endpoints, or None if the segment lies fully outside. A
    zero-length segment is kept if its point is inside.
    """
    dx = x1 - x0
    dy = y1 - y0
    t0 = 0.0
    t1 = 1.0
    for p, q in ((-dx, x0), (dx, width - x0), (-dy, y0), (dy, height - y0)):
        if p == 0.0:
            if q < 0.0:  # parallel to this edge and outside it
                return None
            continue
        r = q / p
        if p < 0.0:
            if r > t1:
                return None
            if r > t0:
                t0 = r
        else:
            if r < t0:
                return None
            if r < t1:
                t1 = r
    return (x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy)
