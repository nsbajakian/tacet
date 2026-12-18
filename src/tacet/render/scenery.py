"""Scenery: stars, planet, sun (RENDERING §8). No tkinter, no sim imports.

Drawing goes through the pools in `render/pool.py`; everything is clipped to the
viewport because canvas items would otherwise paint over the dashboard.
"""

import math
import random
from typing import Any

from tacet.layout import Rect
from tacet.render.camera import NEAR, Camera, clip_near, clip_rect
from tacet.render.math3d import Mat3, Vec3

STAR_COUNT = 48
STAR_BOX = 1000.0  # |x|, |y| limit in camera space
STAR_NEAR = 50.0
STAR_FAR = 2000.0
STREAK_MIN = 1.0  # px
STREAK_MAX = 6.0  # px, also the time-skip cap
RING_POINTS = 24
FAR_FACTOR = 20.0  # beyond this many radii the tangent-cone radius equals F·R/z
MAX_RADIUS_PX = 4000.0  # a body this large on screen is a flat wall; skip its outline
SUN_CHORDS = (-0.5, 0.0, 0.5)  # chord heights as a fraction of the radius
JOIN = 1e-6


def screen_radius(cam: Camera, dist: float, z: float, radius: float) -> float:
    """Projected radius of a sphere whose center is `dist` away and `z` ahead."""
    if dist > FAR_FACTOR * radius:
        return cam.focal * radius / z
    return cam.focal * radius / math.sqrt(dist * dist - radius * radius)


class Runs:
    """Joins connected 2D segments into polylines so each becomes one pooled item."""

    def __init__(self, out: Any, vp: Rect, color: str) -> None:
        self.out, self.vp, self.color = out, vp, color
        self.pts: list[float] = []

    def segment(self, x0: float, y0: float, x1: float, y1: float, w: float, h: float) -> None:
        c = clip_rect(x0, y0, x1, y1, w, h)
        if c is None:
            self.flush()
            return
        a, b, d, e = c
        if self.pts and (abs(self.pts[-2] - a) > JOIN or abs(self.pts[-1] - b) > JOIN):
            self.flush()
        if not self.pts:
            self.pts += [a, b]
        self.pts += [d, e]
        if abs(d - x1) > JOIN or abs(e - y1) > JOIN:  # the segment left the viewport
            self.flush()

    def flush(self) -> None:
        if len(self.pts) >= 4:
            vp = self.vp
            self.out.polyline(
                [v + (vp.x0 if i % 2 == 0 else vp.y0) for i, v in enumerate(self.pts)],
                self.color,
            )
        self.pts = []


class Stars:
    """Points in a camera-space box that stream past as the ship moves and turns."""

    def __init__(self, seed: int = 0) -> None:
        self._rng = random.Random(seed)  # cosmetic only
        self.pos = [self._fresh() for _ in range(STAR_COUNT)]
        self.prev = list(self.pos)
        self.reduced = False

    def _fresh(self) -> Vec3:
        r = self._rng
        return Vec3(
            r.uniform(-STAR_BOX, STAR_BOX),
            r.uniform(-STAR_BOX, STAR_BOX),
            r.uniform(STAR_NEAR, STAR_FAR),
        )

    def update(
        self,
        dt: float,
        speed: float,
        pitch: float = 0.0,
        roll: float = 0.0,
        rear: bool = False,
        yaw: float = 0.0,
    ) -> None:
        """Move by `speed·dt` toward the viewer and by the inverse of the ship's `pitch`,
        `roll` and `yaw` (radians turned this tick), then wrap. `rear` mirrors pitch and
        roll; yaw turns the rear camera the same way as the front one."""
        if rear:
            pitch, roll = -pitch, -roll
        cp, sp = math.cos(pitch), math.sin(pitch)
        cr, sr = math.cos(roll), math.sin(roll)
        cy, sy = math.cos(yaw), math.sin(yaw)
        dz = -speed * dt * (-1.0 if rear else 1.0)
        span = STAR_FAR - STAR_NEAR
        for i, p in enumerate(self.pos):
            self.prev[i] = p
            y, z = p.y * cp - p.z * sp, p.z * cp + p.y * sp  # pitch
            x, y = p.x * cr - y * sr, y * cr + p.x * sr  # roll
            x, z = x * cy - z * sy, z * cy + x * sy  # yaw
            z += dz
            wrapped = False
            if abs(x) > STAR_BOX:
                x -= math.copysign(2 * STAR_BOX, x)
                wrapped = True
            if abs(y) > STAR_BOX:
                y -= math.copysign(2 * STAR_BOX, y)
                wrapped = True
            if z < STAR_NEAR:
                z += span
                wrapped = True
            elif z > STAR_FAR:
                z -= span
                wrapped = True
            self.pos[i] = Vec3(x, y, z)
            if wrapped:
                self.prev[i] = self.pos[i]

    def draw(self, out: Any, cam: Camera, vp: Rect, color: str) -> int:
        """One short line per visible star; returns how many were drawn."""
        n = 0
        for p, q in zip(self.pos, self.prev, strict=True):
            x1, y1 = cam.project(p)
            if self.reduced:
                x0, y0 = x1 - STREAK_MIN, y1
            else:
                x0, y0 = cam.project(q)
                dx, dy = x0 - x1, y0 - y1
                length = math.hypot(dx, dy)
                if length < STREAK_MIN:  # slow or still: a 1 px dot, along the motion if any
                    ux, uy = (dx / length, dy / length) if length > 0.0 else (-1.0, 0.0)
                    x0, y0 = x1 + ux * STREAK_MIN, y1 + uy * STREAK_MIN
                elif length > STREAK_MAX:
                    k = STREAK_MAX / length
                    x0, y0 = x1 + dx * k, y1 + dy * k
            c = clip_rect(x0, y0, x1, y1, cam.width, cam.height)
            if c is None:
                continue
            out.line(vp.x0 + c[0], vp.y0 + c[1], vp.x0 + c[2], vp.y0 + c[3], color)
            n += 1
        return n


class Scenery:
    """Stars, planet and sun for one camera and viewport."""

    def __init__(self, cam: Camera, vp: Rect, seed: int = 0) -> None:
        self.cam = cam
        self.vp = vp
        self.stars = Stars(seed)

    # -- helpers -------------------------------------------------------------------------

    def _inside(self, cx: float, cy: float, r: float) -> bool:
        cam = self.cam
        return cx - r >= 0 and cy - r >= 0 and cx + r <= cam.width and cy + r <= cam.height

    def _overlaps(self, cx: float, cy: float, r: float) -> bool:
        cam = self.cam
        return cx + r >= 0 and cy + r >= 0 and cx - r <= cam.width and cy - r <= cam.height

    def _circle(self, ovals: Any, lines: Any, cx: float, cy: float, r: float, color: str) -> None:
        """A full circle as an oval, or a clipped polyline when it leaves the viewport."""
        cam, vp = self.cam, self.vp
        if self._inside(cx, cy, r):
            ovals.circle(vp.x0 + cx, vp.y0 + cy, r, outline=color)
            return
        n = max(32, min(160, int(r)))
        pts = [
            (cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n))
            for i in range(n + 1)
        ]
        runs = Runs(lines, vp, color)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
            runs.segment(x0, y0, x1, y1, cam.width, cam.height)
        runs.flush()

    def _locate(self, center: Vec3, radius: float, cam_pos: Vec3, basis: Mat3):
        """(camera-space center, projected x, y, radius) or None if not drawable."""
        t = basis.to_local(center - cam_pos)
        dist = t.length()
        if t.z <= NEAR or dist <= radius:
            return None
        r = screen_radius(self.cam, dist, t.z, radius)
        if r > MAX_RADIUS_PX:
            return None
        x, y = self.cam.project(t)
        if not self._overlaps(x, y, r):
            return None
        return t, x, y, r

    # -- drawing -------------------------------------------------------------------------

    def draw_stars(self, lines: Any, color: str) -> int:
        return self.stars.draw(lines, self.cam, self.vp, color)

    def draw_planet(
        self,
        ovals: Any,
        lines: Any,
        center: Vec3,
        radius: float,
        cam_pos: Vec3,
        basis: Mat3,
        outline: str,
        ring: str,
    ) -> None:
        """Outline circle in `outline` plus the equator's front arc in `ring`."""
        found = self._locate(center, radius, cam_pos, basis)
        if found is None:
            return
        t, x, y, r = found
        self._circle(ovals, lines, x, y, r, outline)
        self._equator(lines, center, radius, cam_pos, basis, t, ring)

    def _equator(
        self,
        lines: Any,
        center: Vec3,
        radius: float,
        cam_pos: Vec3,
        basis: Mat3,
        t: Vec3,
        color: str,
    ) -> None:
        """24-point ring around the world y axis; points behind the center are skipped."""
        cam = self.cam
        base = t.length_sq()
        pts: list[Vec3 | None] = []
        for i in range(RING_POINTS):
            a = 2 * math.pi * i / RING_POINTS
            p = t + basis.to_local(Vec3(math.cos(a), 0.0, math.sin(a)) * radius)
            pts.append(p if p.length_sq() <= base else None)
        runs = Runs(lines, self.vp, color)
        for i, a in enumerate(pts):
            b = pts[(i + 1) % RING_POINTS]
            if a is None or b is None:
                runs.flush()
                continue
            seg = clip_near(a, b)
            if seg is None:
                runs.flush()
                continue
            x0, y0 = cam.project(seg[0])
            x1, y1 = cam.project(seg[1])
            runs.segment(x0, y0, x1, y1, cam.width, cam.height)
            if seg[0] is not a or seg[1] is not b:
                runs.flush()
        runs.flush()

    def draw_sun(
        self,
        ovals: Any,
        lines: Any,
        center: Vec3,
        radius: float,
        cam_pos: Vec3,
        basis: Mat3,
        outline: str,
        chords: str,
    ) -> None:
        """Circle outline in `outline` with three horizontal chords in `chords`."""
        found = self._locate(center, radius, cam_pos, basis)
        if found is None:
            return
        _, x, y, r = found
        self._circle(ovals, lines, x, y, r, outline)
        cam, vp = self.cam, self.vp
        for k in SUN_CHORDS:
            dy = k * r
            half = math.sqrt(r * r - dy * dy)
            c = clip_rect(x - half, y + dy, x + half, y + dy, cam.width, cam.height)
            if c is not None:
                lines.line(vp.x0 + c[0], vp.y0 + c[1], vp.x0 + c[2], vp.y0 + c[3], chords)
