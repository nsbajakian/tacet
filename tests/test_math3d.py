import math
import random

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tacet.render.math3d import Mat3, Vec3

finite = st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False)
vecs = st.builds(Vec3, finite, finite, finite)
angles = st.floats(min_value=-math.pi, max_value=math.pi, allow_nan=False)


def assert_orthonormal(m: Mat3, tol: float = 1e-9) -> None:
    for axis in (m.right, m.up, m.fwd):
        assert axis.length() == pytest.approx(1.0, abs=tol)
    assert m.right.dot(m.up) == pytest.approx(0.0, abs=tol)
    assert m.up.dot(m.fwd) == pytest.approx(0.0, abs=tol)
    assert m.fwd.dot(m.right) == pytest.approx(0.0, abs=tol)
    # right-handed per RENDERING §1: right = up × fwd
    assert m.up.cross(m.fwd).is_close(m.right, tol)


def test_vec_ops():
    a, b = Vec3(1, 2, 3), Vec3(4, -5, 6)
    assert a + b == Vec3(5, -3, 9)
    assert a - b == Vec3(-3, 7, -3)
    assert a * 2 == 2 * a == Vec3(2, 4, 6)
    assert a / 2 == Vec3(0.5, 1, 1.5)
    assert -a == Vec3(-1, -2, -3)
    assert a.dot(b) == 4 - 10 + 18
    assert Vec3(1, 0, 0).cross(Vec3(0, 1, 0)) == Vec3(0, 0, 1)
    assert Vec3(3, 4, 0).length() == 5
    assert Vec3(0, 0, 9).normalized() == Vec3(0, 0, 1)
    assert tuple(a) == (1.0, 2.0, 3.0)
    assert hash(a) == hash(Vec3(1, 2, 3))
    assert Vec3.of((1, 2, 3)) == a
    with pytest.raises(ValueError):
        Vec3().normalized()


def test_identity_axes_are_right_handed():
    assert_orthonormal(Mat3.identity())


def test_pitch_up_raises_nose():
    m = Mat3()
    m.pitch(0.1)
    assert m.fwd.y > 0
    assert m.up.z < 0
    assert m.right == Vec3(1, 0, 0)


def test_roll_right_drops_right_wing():
    m = Mat3()
    m.roll(0.1)
    assert m.right.y < 0
    assert m.up.x > 0
    assert m.fwd == Vec3(0, 0, 1)


def test_yaw_right_turns_nose_right():
    m = Mat3()
    m.yaw(0.1)
    assert m.fwd.x > 0
    assert m.right.z < 0
    assert m.up == Vec3(0, 1, 0)


@pytest.mark.parametrize("op", ["pitch", "roll", "yaw"])
def test_quarter_turns_keep_handedness(op):
    m = Mat3()
    getattr(m, op)(math.pi / 2)
    assert_orthonormal(m, 1e-12)


@pytest.mark.parametrize("op", ["pitch", "roll", "yaw"])
def test_rotation_inverse(op):
    m = Mat3()
    getattr(m, op)(0.7)
    getattr(m, op)(-0.7)
    for got, want in zip(
        (m.right, m.up, m.fwd), (Vec3(1, 0, 0), Vec3(0, 1, 0), Vec3(0, 0, 1)), strict=True
    ):
        assert got.is_close(want, 1e-12)


@settings(max_examples=5, deadline=None)
@given(st.integers(min_value=0, max_value=2**32 - 1))
def test_orthonormal_after_10000_rotations(seed):
    rnd = random.Random(seed)
    m = Mat3()
    for tick in range(10_000):
        m.pitch(rnd.uniform(-0.1, 0.1))
        m.roll(rnd.uniform(-0.1, 0.1))
        m.yaw(rnd.uniform(-0.1, 0.1))
        if tick % 30 == 29:
            m.orthonormalize()
    m.orthonormalize()
    assert_orthonormal(m)


def test_orthonormalize_repairs_drift():
    m = Mat3(Vec3(1.1, 0.05, 0), Vec3(0.02, 0.9, 0.1), Vec3(0, 0.03, 1.2))
    m.orthonormalize()
    assert_orthonormal(m)
    assert m.fwd.is_close(Vec3(0, 0.03, 1.2).normalized())


@settings(max_examples=200)
@given(vecs, angles, angles, angles)
def test_to_local_to_world_round_trip(v, p, r, y):
    m = Mat3()
    m.pitch(p)
    m.roll(r)
    m.yaw(y)
    tol = 1e-9 * max(1.0, v.length())
    assert m.to_world(m.to_local(v)).is_close(v, tol)
    assert m.to_local(m.to_world(v)).is_close(v, tol)


def test_to_local_axes():
    m = Mat3()
    m.yaw(math.pi / 2)  # nose now points along world +x
    assert m.to_local(Vec3(1, 0, 0)).is_close(Vec3(0, 0, 1), 1e-12)
    assert m.to_world(Vec3(0, 0, 1)).is_close(Vec3(1, 0, 0), 1e-12)
