"""M2.8: planet and sun surfaces, sun heat, station hull bump (GAME_DESIGN §4, §5)."""

import pytest

from tacet.balance import load_balance
from tacet.input import Controls
from tacet.render.math3d import Vec3
from tacet.sim.docking import Outcome, hull_collision, hull_contact
from tacet.sim.entity import take_damage
from tacet.sim.space import (
    MSG_BUMP,
    MSG_CRASH,
    MSG_HOT,
    MSG_LOST_HEAT,
    MSG_LOST_HULL,
    MSG_LOST_PLANET,
    MSG_LOST_SUN,
    Space,
    look_along,
)
from tacet.world.rng import SplitMix64

BAL = load_balance()
H = BAL.system.sun_heat
HULL = BAL.docking.hull
DT = 1 / 30


def make() -> Space:
    return Space.new(BAL, SplitMix64(1))


def events(sp):
    return sp.drain_events()


# -- planet ------------------------------------------------------------------------------


def test_hitting_the_planet_destroys_the_ship_and_stops_the_sim():
    sp = make()
    p = sp.player
    p.pos = Vec3(0, sp.planet.radius + p.cls.radius + 5, 0)
    p.ori = look_along(Vec3(0, -1, 0))
    p.speed = 60
    assert sp.altitude_low()
    for _ in range(10):
        sp.step(DT, Controls(throttle=1))
    assert not p.alive and p.speed == 0
    assert events(sp) == [(MSG_LOST_PLANET, "danger")]
    pos = p.pos
    sp.step(DT, Controls(throttle=1))
    assert p.pos == pos and events(sp) == []
    sp.toggle_time_skip()
    assert not sp.time_skip


def test_altitude_warning_threshold():
    sp = make()
    r = sp.planet.radius
    sp.player.pos = Vec3(0, r * 1.09, 0)
    assert sp.altitude_low()
    sp.player.pos = Vec3(0, r * 1.11, 0)
    assert not sp.altitude_low()


# -- sun ---------------------------------------------------------------------------------


def _at_sun(sp, factor):
    sp.player.pos = sp.sun.center + sp.sun_direction * (-sp.sun.radius * factor)


def test_heat_rises_in_the_zone_and_cools_outside():
    sp = make()
    _at_sun(sp, H.zone_factor - 0.01)
    for _ in range(30):
        sp.step(DT, Controls())
    assert sp.player.cabin_heat == pytest.approx(H.heat_rate)
    _at_sun(sp, H.zone_factor + 0.01)
    for _ in range(15):
        sp.step(DT, Controls())
    assert sp.player.cabin_heat == pytest.approx(H.heat_rate - H.cooling_rate / 2)
    for _ in range(60):
        sp.step(DT, Controls())
    assert sp.player.cabin_heat == 0


def test_above_the_limit_energy_drains_with_one_warning_then_the_ship_is_lost():
    sp = make()
    _at_sun(sp, 1.2)
    p = sp.player
    p.cabin_heat = H.heat_limit
    e0 = p.energy
    for _ in range(30):
        sp.step(DT, Controls())
    assert p.energy == pytest.approx(e0 - H.energy_drain, abs=H.energy_drain * DT)
    assert events(sp) == [(MSG_HOT, "warn")]
    for _ in range(30 * 20):
        sp.step(DT, Controls())
    assert not p.alive and p.energy == 0
    assert events(sp) == [(MSG_LOST_HEAT, "danger")]


def test_sun_surface_destroys_the_ship():
    sp = make()
    _at_sun(sp, 1.0)
    sp.step(DT, Controls())
    assert not sp.player.alive and events(sp) == [(MSG_LOST_SUN, "danger")]


# -- station hull ------------------------------------------------------------------------


def test_hull_contact_geometry():
    R, hd, r = 160.0, 100.0, 22.0
    assert hull_contact(Vec3(0, 200, 0), R, hd, r) is None  # clear of the side
    out = hull_contact(Vec3(0, 170, 0), R, hd, r)
    assert out.is_close(Vec3(0, R + r, 0), 1e-9)  # pushed out radially
    out = hull_contact(Vec3(10, 0, 110), R, hd, r)
    assert out.is_close(Vec3(10, 0, hd + r), 1e-9)  # off the cap
    out = hull_contact(Vec3(0, 50, 95), R, hd, r)  # inside, nearest face is the cap
    assert out.is_close(Vec3(0, 50, hd + r), 1e-9)
    assert hull_contact(Vec3(0, 0, -150), R, hd, r) is None


def _against_hull(sp, speed):
    st, p = sp.station, sp.player
    side = st.ori.right
    p.pos = st.pos + side * (st.cls.radius + p.cls.radius + 0.25)
    p.ori = look_along(-side)
    p.speed = speed


def test_slow_touch_is_a_bump():
    sp = make()
    _against_hull(sp, 20)
    sp.step(DT, Controls())
    p, st = sp.player, sp.station
    assert p.speed == 0 and p.alive
    assert p.shield_fore == p.cls.shield - HULL.bump_damage and p.shield_aft == p.cls.shield
    assert events(sp) == [(MSG_BUMP, "warn")]
    local = st.ori.to_local(p.pos - st.pos)
    assert hull_contact(local, st.cls.radius, BAL.docking.station_depth / 2, p.cls.radius) is None
    sp.step(DT, Controls())
    assert events(sp) == []  # pushed clear: no repeat


def test_fast_touch_is_a_crash():
    sp = make()
    _against_hull(sp, 50)
    sp.step(DT, Controls())
    p = sp.player
    dmg = 50 * HULL.crash_damage_factor
    assert p.speed == 0 and p.alive
    assert p.shield_fore == 0 and p.energy == pytest.approx(p.cls.energy - (dmg - p.cls.shield))
    assert events(sp) == [(MSG_CRASH, "danger")]


def test_crash_can_be_fatal():
    sp = make()
    p = sp.player
    p.energy = 10
    _against_hull(sp, 60)
    sp.step(DT, Controls())
    assert not p.alive and events(sp) == [(MSG_LOST_HULL, "danger")]


def test_reversing_into_the_hull_hits_the_aft_shield():
    sp = make()
    st, p = sp.station, sp.player
    p.pos = st.pos + st.ori.right * (st.cls.radius + p.cls.radius - 2)
    p.ori = look_along(st.ori.right)  # facing away
    assert hull_collision(p, st, BAL.docking, st.cls.radius) is Outcome.BUMP
    assert p.shield_aft == p.cls.shield - HULL.bump_damage


def test_damage_routing_overflows_into_energy():
    sp = make()
    p = sp.player
    take_damage(p, 130, from_front=False)
    assert p.shield_aft == 0 and p.energy == p.cls.energy - 30 and p.alive
    take_damage(p, 500, from_front=True)
    assert not p.alive and p.energy == 0
