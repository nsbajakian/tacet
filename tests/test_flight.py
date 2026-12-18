"""M2.2: flight model: rate ramping, throttle, clamps, periodic orthonormalize."""

import math

import pytest

from tacet.balance import load_balance
from tacet.render.math3d import Mat3, Vec3
from tacet.sim.entity import Entity, Role, ShipClass
from tacet.sim.flight import approach, step_flight

BAL = load_balance()
FB = BAL.flight
KESTREL = ShipClass.from_spec("kestrel", BAL.ships.classes["kestrel"])
DT = 0.025  # divides the ramp times and their halves and thirds


def ship(**kw) -> Entity:
    return Entity.spawn(0, KESTREL, Vec3(), Mat3()) if not kw else _with(**kw)


def _with(**kw) -> Entity:
    e = Entity.spawn(0, KESTREL, Vec3(), Mat3())
    for k, v in kw.items():
        setattr(e, k, v)
    return e


def run(e, seconds, dt=DT, **inputs):
    for _ in range(round(seconds / dt)):
        step_flight(e, FB, dt, **inputs)


def test_approach_never_overshoots():
    assert approach(0.0, 1.0, 0.4) == pytest.approx(0.4)
    assert approach(0.9, 1.0, 0.4) == 1.0
    assert approach(0.1, -1.0, 0.4) == pytest.approx(-0.3)
    assert approach(-0.9, 0.0, 5.0) == 0.0


def test_class_comes_from_balance():
    assert KESTREL.role is Role.PLAYER and KESTREL.mesh == "kestrel"
    assert (KESTREL.max_speed, KESTREL.max_pitch, KESTREL.max_roll) == (60, 1.4, 2.2)


def test_rate_ramps_to_max_in_ramp_up_seconds():
    e = ship()
    run(e, FB.ramp_up / 2, roll=1)
    assert e.roll_rate == pytest.approx(KESTREL.max_roll / 2)
    run(e, FB.ramp_up / 2, roll=1)
    assert e.roll_rate == pytest.approx(KESTREL.max_roll)
    run(e, 1.0, roll=1)  # held longer: clamped, not growing
    assert e.roll_rate == pytest.approx(KESTREL.max_roll)


def test_rate_decays_to_zero_in_ramp_down_seconds():
    e = ship(pitch_rate=KESTREL.max_pitch)
    run(e, FB.ramp_down / 3)
    assert e.pitch_rate == pytest.approx(KESTREL.max_pitch * 2 / 3)
    run(e, FB.ramp_down * 2 / 3)
    assert e.pitch_rate == pytest.approx(0.0, abs=1e-12)
    run(e, 1.0)
    assert e.pitch_rate == 0.0  # does not overshoot into the opposite direction


def test_negative_input_ramps_negative_and_clamps():
    e = ship()
    run(e, 2.0, pitch=-1, roll=-1)
    assert e.pitch_rate == pytest.approx(-KESTREL.max_pitch)
    assert e.roll_rate == pytest.approx(-KESTREL.max_roll)


def test_oversized_input_is_clamped():
    e = ship()
    run(e, 2.0, roll=5)
    assert e.roll_rate == pytest.approx(KESTREL.max_roll)


def test_reversing_goes_through_zero_without_exceeding_max():
    e = ship(roll_rate=KESTREL.max_roll)
    seen = []
    for _ in range(40):
        step_flight(e, FB, DT, roll=-1)
        seen.append(e.roll_rate)
    assert max(seen) <= KESTREL.max_roll and min(seen) == pytest.approx(-KESTREL.max_roll)


def test_throttle_accelerates_and_brakes():
    e = ship()
    run(e, 1.0, throttle=1)
    assert e.speed == pytest.approx(FB.acceleration)
    run(e, 0.5, throttle=-1)
    assert e.speed == pytest.approx(FB.acceleration - 0.5 * FB.braking)
    run(e, 5.0, throttle=-1)
    assert e.speed == 0.0  # never reverses


def test_speed_is_held_and_clamped_to_class_max():
    e = ship()
    run(e, 10.0, throttle=1)
    assert e.speed == KESTREL.max_speed
    run(e, 2.0)  # no throttle: speed holds
    assert e.speed == KESTREL.max_speed


def test_velocity_is_fwd_times_speed():
    e = ship(speed=40.0)
    e.ori.yaw(math.pi / 2)  # nose to +x
    step_flight(e, FB, 0.5)
    assert e.pos.is_close(Vec3(20.0, 0.0, 0.0), 1e-9)


def test_turn_signs_follow_rendering_conventions():
    e = ship()
    run(e, 1.0, pitch=1)
    assert e.ori.fwd.y > 0  # nose up
    e = ship()
    run(e, 1.0, roll=1)
    assert e.ori.right.y < 0  # right wing down
    e = ship()
    run(e, 0.1, yaw=1)
    assert e.ori.fwd.x > 0 and e.pitch_rate == 0.0


def test_npc_yaw_is_limited_to_npc_yaw_max():
    moth = ShipClass.from_spec("moth", BAL.ships.classes["moth"])
    e = Entity.spawn(1, moth, Vec3(), Mat3())
    run(e, 1.0, yaw=50)
    assert e.yaw_rate == pytest.approx(FB.npc_yaw_max)


def test_player_yaw_ramps_to_the_class_rate_and_decays():
    e = ship()
    run(e, FB.ramp_up, yaw=1)
    assert e.yaw_rate == pytest.approx(KESTREL.max_yaw) and e.ori.fwd.x > 0
    run(e, FB.ramp_down)
    assert e.yaw_rate == 0.0
    run(e, FB.ramp_up, yaw=-1)
    assert e.yaw_rate == pytest.approx(-KESTREL.max_yaw)


def test_orthonormalize_runs_every_n_ticks():
    e = ship()
    e.ori.up = e.ori.up + Vec3(0.0, 0.0, 0.01)  # skew it
    for _ in range(FB.orthonormalize_every - 1):
        step_flight(e, FB, 1 / 30)
    assert abs(e.ori.up.dot(e.ori.fwd)) > 1e-3
    step_flight(e, FB, 1 / 30)
    assert abs(e.ori.up.dot(e.ori.fwd)) < 1e-12
    assert e.ori.right.is_close(e.ori.up.cross(e.ori.fwd), 1e-12)


def test_long_flight_stays_orthonormal():
    e = ship()
    for i in range(3000):
        step_flight(e, FB, 1 / 30, pitch=1 if i % 90 < 60 else -1, roll=1, throttle=1)
    for v in (e.ori.right, e.ori.up, e.ori.fwd):
        assert v.length() == pytest.approx(1.0, abs=1e-3)
    assert abs(e.ori.right.dot(e.ori.up)) < 1e-3
