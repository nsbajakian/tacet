"""M2.7: time-skip drive and mass lock (GAME_DESIGN §3, §4)."""

import pytest

from tacet.balance import load_balance
from tacet.input import Controls
from tacet.render.math3d import Mat3, Vec3
from tacet.sim.entity import Entity, Role, ShipClass
from tacet.sim.space import MSG_DISENGAGED, MSG_ENGAGED, MSG_LOCKED, Space, look_along
from tacet.world.rng import SplitMix64

BAL = load_balance()
ML = BAL.flight.mass_lock
DT = 1 / 30


def make() -> Space:
    return Space.new(BAL, SplitMix64(1))


def texts(sp):
    return [t for t, _ in sp.drain_events()]


def add(sp, role_cls: str, pos: Vec3) -> Entity:
    ship = ShipClass.from_spec(role_cls, BAL.ships.classes[role_cls])
    e = Entity.spawn(len(sp.entities) + 10, ship, pos, Mat3.identity())
    sp.entities[e.id] = e
    return e


def test_free_at_arrival_and_engages_and_disengages():
    sp = make()
    assert not sp.mass_locked()
    sp.toggle_time_skip()
    assert sp.time_skip and texts(sp) == [MSG_ENGAGED]
    sp.toggle_time_skip()
    assert not sp.time_skip and texts(sp) == [MSG_DISENGAGED]


def test_moves_at_time_skip_speed_keeping_the_throttle_speed():
    sp = make()
    sp.player.speed = 20
    p0 = sp.player.pos
    sp.toggle_time_skip()
    sp.step(DT, Controls())
    assert (sp.player.pos - p0).length() == pytest.approx(BAL.flight.time_skip_speed * DT)
    assert sp.player.speed == 20


@pytest.mark.parametrize("where", ["station", "planet", "sun"])
def test_bodies_and_station_lock(where):
    sp = make()
    p = sp.player
    if where == "station":
        p.pos = sp.station.pos + Vec3(0, 0, ML.station_range - 1)
    else:
        body = sp.planet if where == "planet" else sp.sun
        p.pos = body.center + Vec3(0, ML.body_factor * body.radius - 1, 0)
    assert sp.mass_locked()
    sp.toggle_time_skip()
    assert not sp.time_skip and texts(sp) == [MSG_LOCKED]


def test_lock_edges_are_exclusive():
    sp = make()
    p = sp.player
    p.pos = sp.station.pos + sp.station.ori.fwd * (ML.station_range + 1)  # away from planet
    assert not sp.mass_locked()
    p.pos = sp.station.pos + sp.station.ori.fwd * (ML.station_range - 1)
    assert sp.mass_locked()


def test_ships_lock_but_canisters_and_dead_ships_do_not():
    sp = make()
    near = sp.player.pos + Vec3(ML.ship_range - 1, 0, 0)
    can = add(sp, "kestrel", near)
    can.role = Role.CANISTER
    assert not sp.mass_locked()
    moth = add(sp, "moth", near)
    assert sp.mass_locked()
    moth.alive = False
    assert not sp.mass_locked()
    moth.alive = True
    moth.pos = sp.player.pos + Vec3(ML.ship_range + 1, 0, 0)
    assert not sp.mass_locked()


def test_drops_out_when_a_ship_comes_near():
    sp = make()
    sp.toggle_time_skip()
    sp.drain_events()
    add(sp, "moth", sp.player.pos + Vec3(0, 1000, 0))
    sp.step(DT, Controls())
    assert not sp.time_skip and texts(sp) == [MSG_LOCKED]


def test_flying_at_the_planet_drops_out_before_reaching_it():
    sp = make()
    p = sp.player
    p.ori = look_along(sp.planet.center - p.pos)
    sp.toggle_time_skip()
    for _ in range(30 * 60):
        sp.step(DT, Controls())
        if not sp.time_skip:
            break
    assert not sp.time_skip and p.alive
    d = (p.pos - sp.planet.center).length()
    assert d < ML.body_factor * sp.planet.radius or (p.pos - sp.station.pos).length() < (
        ML.station_range
    )
    assert d > sp.planet.radius


def test_debug_speed_scale_applies_only_in_debug_mode(tmp_path):
    from dataclasses import replace

    dbg = replace(BAL.debug, speed_scale=5.0)
    parts = dict(BAL.parts, debug=dbg)
    off = Space.new(replace(BAL, parts=parts), SplitMix64(1))
    assert off.player.cls.max_speed == 60
    on = Space.new(replace(BAL, parts=parts, debug_mode=True), SplitMix64(1))
    assert on.player.cls.max_speed == 300
    assert on.flight.time_skip_speed == 7500 and on.flight.acceleration == 150
    on.player.speed = 300
    on.toggle_time_skip()
    p0 = on.player.pos
    on.step(DT, Controls())
    assert (on.player.pos - p0).length() == pytest.approx(7500 * DT)


def test_yaw_control_turns_the_player():
    sp = make()
    fwd0 = sp.player.ori.fwd
    for _ in range(15):
        sp.step(DT, Controls(yaw=1))
    assert sp.player.yaw_rate > 0 and sp.player.ori.to_local(fwd0).x < 0  # old heading now left
