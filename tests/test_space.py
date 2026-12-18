"""M2.3: Space setup for the test system (GAME_DESIGN §3)."""

import math

import pytest

from tacet.balance import load_balance
from tacet.input import Controls
from tacet.render.math3d import Vec3
from tacet.sim.entity import Role
from tacet.sim.space import Space, look_along, random_direction
from tacet.world.rng import SplitMix64

BAL = load_balance()


def make(seed=1) -> Space:
    return Space.new(BAL, SplitMix64(seed))


@pytest.mark.parametrize("seed", [0, 1, 2, 99, 12345])
def test_layout_matches_the_spec(seed):
    sp, s = make(seed), BAL.system
    assert sp.planet.center == Vec3() and sp.planet.radius == 8000
    assert sp.station.pos.length() == pytest.approx(16000)
    # the slot axis points away from the planet
    assert sp.station.ori.fwd.is_close(sp.station.pos.normalized(), 1e-9)
    assert sp.station.cls.radius == 160 and sp.station.role is Role.STATION
    assert sp.sun.center.length() == pytest.approx(120000) and sp.sun.radius == 15000
    to_player = sp.player.pos - sp.station.pos
    assert to_player.length() == pytest.approx(45000)
    # on the side away from the sun
    assert to_player.normalized().is_close((sp.station.pos - sp.sun.center).normalized(), 1e-9)
    assert to_player.dot(sp.sun.center - sp.station.pos) < 0
    # faces the planet
    assert sp.player.ori.fwd.is_close((-sp.player.pos).normalized(), 1e-9)
    assert (sp.planet.radius, s.safe_zone) == (8000, 6000)


def test_fixed_seed_positions_are_pinned():
    sp = make(1)
    assert tuple(round(v) for v in sp.station.pos) == (-420, 2130, -15852)
    assert tuple(round(v) for v in sp.sun.center) == (-37836, 113041, 13794)
    assert tuple(round(v) for v in sp.player.pos) == (13524, -39204, -26900)


def test_same_seed_same_system_and_other_seed_differs():
    a, b, c = make(5), make(5), make(6)
    assert a.station.pos == b.station.pos and a.sun.center == b.sun.center
    assert a.player.pos == b.player.pos
    assert a.station.pos != c.station.pos


def test_player_starts_at_rest_with_full_stats_from_balance():
    p = make().player
    assert p.speed == 0.0 and p.role is Role.PLAYER and p.alive
    assert (p.energy, p.shield_fore, p.shield_aft, p.missiles) == (200, 100, 100, 4)
    sp = make()
    assert set(sp.entities) == {sp.player.id, sp.station.id}


def test_orientations_are_orthonormal():
    sp = make(3)
    for o in (sp.player.ori, sp.station.ori):
        assert o.right.is_close(o.up.cross(o.fwd), 1e-9)
        assert abs(o.right.dot(o.up)) < 1e-9 and abs(o.up.dot(o.fwd)) < 1e-9
        assert o.fwd.length() == pytest.approx(1.0)


def test_random_direction_is_unit_and_uses_two_draws():
    r = SplitMix64(4)
    assert random_direction(r).length() == pytest.approx(1.0)
    ref = SplitMix64(4)
    ref.random(), ref.random()
    assert r.state == ref.state


def test_look_along_handles_straight_up_and_down():
    for v in (Vec3(0, 1, 0), Vec3(0, -1, 0), Vec3(0, 0, 1)):
        o = look_along(v)
        assert o.fwd.is_close(v, 1e-12) and o.right.length() == pytest.approx(1.0)


def test_station_rotates_about_its_slot_axis():
    sp = make()
    right0, fwd0 = sp.station.ori.right, sp.station.ori.fwd
    for _ in range(30):
        sp.step(1 / 30, Controls())
    spin = BAL.docking.station_spin
    assert sp.station.ori.fwd.is_close(fwd0, 1e-9)
    assert sp.station.ori.right.dot(right0) == pytest.approx(math.cos(spin), abs=1e-6)


def test_step_flies_the_player():
    sp = make()
    start = sp.player.pos
    for _ in range(30):
        sp.step(1 / 30, Controls(throttle=1))
    assert sp.player.speed == pytest.approx(BAL.flight.acceleration)
    assert (sp.player.pos - start).length() > 0
    assert (sp.player.pos - start).normalized().is_close(sp.player.ori.fwd, 1e-9)
