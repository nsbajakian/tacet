"""3D vectors and orientation matrices (RENDERING §1).

`Vec3` is immutable. `Mat3` holds a body's axes as rows `right`, `up`, `fwd` (unit
vectors in world space) and is rotated in place every tick, so it is mutable.
"""

import math
from collections.abc import Iterator


class Vec3:
    __slots__ = ("x", "y", "z")

    x: float
    y: float
    z: float

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    @classmethod
    def of(cls, v: Vec3 | tuple[float, float, float]) -> Vec3:
        return v if isinstance(v, Vec3) else cls(*v)

    def __add__(self, o: Vec3) -> Vec3:
        return Vec3(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o: Vec3) -> Vec3:
        return Vec3(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, k: float) -> Vec3:
        return Vec3(self.x * k, self.y * k, self.z * k)

    __rmul__ = __mul__

    def __truediv__(self, k: float) -> Vec3:
        return Vec3(self.x / k, self.y / k, self.z / k)

    def __neg__(self) -> Vec3:
        return Vec3(-self.x, -self.y, -self.z)

    def __iter__(self) -> Iterator[float]:
        yield self.x
        yield self.y
        yield self.z

    def __eq__(self, o: object) -> bool:
        if not isinstance(o, Vec3):
            return NotImplemented
        return self.x == o.x and self.y == o.y and self.z == o.z

    def __hash__(self) -> int:
        return hash((self.x, self.y, self.z))

    def __repr__(self) -> str:
        return f"Vec3({self.x:g}, {self.y:g}, {self.z:g})"

    def dot(self, o: Vec3) -> float:
        return self.x * o.x + self.y * o.y + self.z * o.z

    def cross(self, o: Vec3) -> Vec3:
        return Vec3(
            self.y * o.z - self.z * o.y,
            self.z * o.x - self.x * o.z,
            self.x * o.y - self.y * o.x,
        )

    def length_sq(self) -> float:
        return self.x * self.x + self.y * self.y + self.z * self.z

    def length(self) -> float:
        return math.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def normalized(self) -> Vec3:
        n = self.length()
        if n == 0.0:
            raise ValueError("cannot normalize a zero vector")
        return Vec3(self.x / n, self.y / n, self.z / n)

    def is_close(self, o: Vec3, tol: float = 1e-9) -> bool:
        return abs(self.x - o.x) <= tol and abs(self.y - o.y) <= tol and abs(self.z - o.z) <= tol


class Mat3:
    """Orientation: rows `right`, `up`, `fwd`. Rotations follow RENDERING §1."""

    __slots__ = ("right", "up", "fwd")

    def __init__(
        self,
        right: Vec3 | None = None,
        up: Vec3 | None = None,
        fwd: Vec3 | None = None,
    ):
        self.right = right if right is not None else Vec3(1.0, 0.0, 0.0)
        self.up = up if up is not None else Vec3(0.0, 1.0, 0.0)
        self.fwd = fwd if fwd is not None else Vec3(0.0, 0.0, 1.0)

    @classmethod
    def identity(cls) -> Mat3:
        return cls()

    def copy(self) -> Mat3:
        return Mat3(self.right, self.up, self.fwd)

    def __repr__(self) -> str:
        return f"Mat3(right={self.right!r}, up={self.up!r}, fwd={self.fwd!r})"

    def pitch(self, a: float) -> None:
        """Nose up for `a > 0`."""
        c, s = math.cos(a), math.sin(a)
        fwd, up = self.fwd, self.up
        self.fwd = fwd * c + up * s
        self.up = up * c - fwd * s

    def roll(self, a: float) -> None:
        """Clockwise (right wing down) for `a > 0`."""
        c, s = math.cos(a), math.sin(a)
        right, up = self.right, self.up
        self.right = right * c - up * s
        self.up = up * c + right * s

    def yaw(self, a: float) -> None:
        """Nose right for `a > 0`."""
        c, s = math.cos(a), math.sin(a)
        fwd, right = self.fwd, self.right
        self.fwd = fwd * c + right * s
        self.right = right * c - fwd * s

    def orthonormalize(self) -> None:
        """Gram–Schmidt: `fwd`, then `up`, then `right = up × fwd`."""
        fwd = self.fwd.normalized()
        up = (self.up - fwd * self.up.dot(fwd)).normalized()
        self.fwd = fwd
        self.up = up
        self.right = up.cross(fwd)

    def to_local(self, v: Vec3) -> Vec3:
        """World-space direction into body space (`x` right, `y` up, `z` fwd)."""
        return Vec3(self.right.dot(v), self.up.dot(v), self.fwd.dot(v))

    def to_world(self, v: Vec3) -> Vec3:
        """Body-space direction into world space."""
        r, u, f = self.right, self.up, self.fwd
        return Vec3(
            r.x * v.x + u.x * v.y + f.x * v.z,
            r.y * v.x + u.y * v.y + f.y * v.z,
            r.z * v.x + u.z * v.y + f.z * v.z,
        )
