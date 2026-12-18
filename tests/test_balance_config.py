"""Balance config framework (M0.14), tested with a sample domain and the debug domain."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from tacet.__main__ import main
from tacet.balance import (
    BalanceError,
    deep_merge,
    load_balance,
    reload_balance,
    write_balance_config,
)
from tacet.balance.schema import DOMAINS, Domain


@dataclass(frozen=True)
class Gun:
    damage: int = field(metadata={"min": 1, "max": 50})
    rate: float = field(metadata={"min": 0.1, "max": 10.0, "unit": "shots/s"})


@dataclass(frozen=True)
class Ship:
    max_speed: int = field(metadata={"min": 0, "max": 500, "unit": "u/s"})
    gun: str


@dataclass(frozen=True)
class Sample:
    guns: dict[str, Gun]
    ships: dict[str, Ship]
    tags: tuple[str, ...]
    enabled: bool


def _check(parts, fail):
    for name, ship in parts["sample"].ships.items():
        if ship.gun not in parts["sample"].guns:
            fail("sample", ("ships", name, "gun"), f"unknown gun `{ship.gun}`")


SAMPLE_TOML = """\
tags = ["a", "b"]
enabled = true

[guns.pulse]
damage = 5
rate = 2

[guns.beam]
damage = 8
rate = 1.5

[ships.moth]
max_speed = 300
gun = "pulse"
"""

SAMPLE = {"sample": Domain("sample", Sample, _check)}


@pytest.fixture
def defaults(tmp_path: Path) -> Path:
    d = tmp_path / "defaults"
    d.mkdir()
    (d / "sample.toml").write_text(SAMPLE_TOML)
    return d


def load(defaults: Path, override: Path | None = None):
    return load_balance(override, domains=SAMPLE, defaults=defaults)


def write_override(tmp_path: Path, text: str) -> Path:
    o = tmp_path / "over"
    o.mkdir(exist_ok=True)
    (o / "sample.toml").write_text(text)
    return o


def test_defaults_load(defaults):
    b = load(defaults)
    assert b.sample.guns["beam"].damage == 8
    assert b.sample.guns["pulse"].rate == 2.0
    assert isinstance(b.sample.guns["pulse"].rate, float)
    assert b.sample.tags == ("a", "b")


def test_one_key_override_changes_only_that_key(defaults, tmp_path):
    base = load(defaults)
    o = write_override(tmp_path, "[guns.beam]\ndamage = 9\n")
    b = load(defaults, o)
    assert b.sample.guns["beam"].damage == 9
    assert b.sample.guns["beam"].rate == base.sample.guns["beam"].rate
    assert b.sample.guns["pulse"] == base.sample.guns["pulse"]
    assert b.sample.ships == base.sample.ships and b.sample.tags == base.sample.tags


def test_deep_merge_replaces_lists_and_keeps_inputs():
    base = {"a": {"x": 1, "y": 2}, "l": [1, 2]}
    out = deep_merge(base, {"a": {"y": 3}, "l": [9]})
    assert out == {"a": {"x": 1, "y": 3}, "l": [9]}
    assert base == {"a": {"x": 1, "y": 2}, "l": [1, 2]}


def test_range_error_names_domain_key_file_line(defaults, tmp_path):
    o = write_override(tmp_path, "# comment\n\n[guns.beam]\ndamage = 99\n")
    with pytest.raises(BalanceError) as ei:
        load(defaults, o)
    e = ei.value
    assert (e.domain, e.path) == ("sample", ("guns", "beam", "damage"))
    assert e.file == str(o / "sample.toml") and e.line == 4
    assert "maximum 50" in str(e) and "sample.guns.beam.damage" in str(e)


def test_unknown_key_suggests(defaults, tmp_path):
    o = write_override(tmp_path, "[ships.moth]\nmax_sped = 10\n")
    with pytest.raises(BalanceError) as ei:
        load(defaults, o)
    assert ei.value.line == 2 and ei.value.suggestions == ("max_speed",)
    assert "did you mean `max_speed`" in str(ei.value)


def test_wrong_type(defaults, tmp_path):
    o = write_override(tmp_path, 'enabled = "yes"\n')
    with pytest.raises(BalanceError, match="expected true or false"):
        load(defaults, o)


def test_cross_reference(defaults, tmp_path):
    o = write_override(tmp_path, '[ships.moth]\ngun = "laser"\n')
    with pytest.raises(BalanceError) as ei:
        load(defaults, o)
    assert ei.value.path == ("ships", "moth", "gun") and ei.value.line == 2


def test_error_in_default_file_names_default(defaults):
    (defaults / "sample.toml").write_text(SAMPLE_TOML.replace("damage = 5", "damage = 0"))
    with pytest.raises(BalanceError) as ei:
        load(defaults)
    assert ei.value.file.endswith("sample.toml") and ei.value.line == 5


def test_missing_key_and_syntax_error(defaults, tmp_path):
    (defaults / "sample.toml").write_text(SAMPLE_TOML.replace("enabled = true\n", ""))
    with pytest.raises(BalanceError, match="missing key"):
        load(defaults)
    (defaults / "sample.toml").write_text(SAMPLE_TOML)
    o = write_override(tmp_path, "tags = [\n")
    with pytest.raises(BalanceError, match="invalid TOML") as ei:
        load(defaults, o)
    assert ei.value.line >= 1


def test_unknown_domain_file(defaults, tmp_path):
    o = write_override(tmp_path, "")
    (o / "sampel.toml").write_text("")
    with pytest.raises(BalanceError) as ei:
        load(defaults, o)
    assert ei.value.suggestions == ("sample",)


def test_fingerprints_change_per_domain(defaults, tmp_path):
    base = load(defaults)
    b = load(defaults, write_override(tmp_path, "[guns.beam]\ndamage = 9\n"))
    assert b.fingerprints["sample"] != base.fingerprints["sample"]
    assert b.changed_since(base.fingerprints) == ["sample"]
    assert load(defaults).fingerprints == base.fingerprints


def test_hot_reload_keeps_old_values_on_error(defaults, tmp_path):
    o = write_override(tmp_path, "[guns.beam]\ndamage = 9\n")
    b = load(defaults, o)
    (o / "sample.toml").write_text("[guns.beam]\ndamage = 999\n")
    same, err = reload_balance(b, domains=SAMPLE, defaults=defaults)
    assert same is b and isinstance(err, BalanceError)
    (o / "sample.toml").write_text("[guns.beam]\ndamage = 10\n")
    new, err = reload_balance(b, domains=SAMPLE, defaults=defaults)
    assert err is None and new.sample.guns["beam"].damage == 10


def test_write_balance_config_commented_and_never_overwrites(defaults, tmp_path):
    target = tmp_path / "out"
    assert len(write_balance_config(target, domains=SAMPLE, defaults=defaults)) == 1
    text = (target / "sample.toml").read_text()
    assert tomllib.loads(text) == {}  # fully commented: changes nothing
    assert load(defaults, target).fingerprints == load(defaults).fingerprints
    (target / "sample.toml").write_text("mine = 1\n")
    assert write_balance_config(target, domains=SAMPLE, defaults=defaults) == []
    assert (target / "sample.toml").read_text() == "mine = 1\n"


# --- the real debug domain ---------------------------------------------------------------


def test_debug_defaults_load():
    b = load_balance()
    assert b.debug.time_scale == 1.0 and b.debug.start.credits == 120
    assert b.debug.spawn_on_arrival == () and b.debug.force_events == ()


def test_debug_overrides_only_with_debug_flag(tmp_path):
    o = tmp_path / "o"
    o.mkdir()
    (o / "debug.toml").write_text(
        'invulnerable = true\n[[spawn_on_arrival]]\nclass = "moth"\ncount = 2\nhostile = true\n'
    )
    assert load_balance(o).debug.invulnerable is False
    b = load_balance(o, debug=True)
    assert b.debug.invulnerable is True
    assert b.debug.spawn_on_arrival[0].ship_class == "moth"
    assert b.debug.start.credits == 120  # untouched keys keep defaults


def test_debug_error_in_array_table_line(tmp_path):
    o = tmp_path / "o"
    o.mkdir()
    (o / "debug.toml").write_text(
        '[[force_events]]\nid = "a"\nsystem = "start"\ndays = 1\n\n'
        '[[force_events]]\nid = "b"\nsystem = "start"\ndays = 0\n'
    )
    with pytest.raises(BalanceError) as ei:
        load_balance(o, debug=True)
    assert ei.value.path == ("force_events", 1, "days") and ei.value.line == 9


def test_debug_time_scale_range(tmp_path):
    o = tmp_path / "o"
    o.mkdir()
    (o / "debug.toml").write_text("time_scale = 8\n")
    with pytest.raises(BalanceError, match="maximum 4"):
        load_balance(o, debug=True)


def test_cli_write_balance_config(tmp_path, capsys):
    assert main(["--write-balance-config", "--data-dir", str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == str(tmp_path / "balance")
    assert (tmp_path / "balance" / "debug.toml").is_file()
    assert set(DOMAINS) == {p.stem for p in (tmp_path / "balance").glob("*.toml")}


def test_balance_flag_parses():
    from tacet.__main__ import build_parser

    assert build_parser().parse_args(["--balance", "x"]).balance == "x"


# --- M2.1: ships, flight, system, docking defaults match GAME_DESIGN §3, §4, §5, §7 ---------


def test_ship_defaults_match_game_design_table_7():
    ships = load_balance().ships.classes
    # name: (role, radius, max speed, pitch, roll, energy, shield, laser, missiles, bounty)
    expected = {
        "kestrel": ("player", 22, 60, 1.4, 2.2, 200, 100, "equipment", 4, 0),
        "moth": ("pirate", 14, 70, 1.8, 2.6, 50, 30, "pulse", 0, 25),
        "hound": ("pirate", 24, 52, 1.1, 1.8, 140, 60, "beam", 1, 70),
        "barge": ("trader", 34, 34, 0.6, 1.0, 160, 40, "none", 0, 0),
        "warden": ("police", 20, 76, 1.6, 2.4, 140, 80, "beam", 2, 0),
        "harrier": ("hunter", 18, 66, 1.5, 2.3, 110, 60, "beam", 1, 0),
    }
    assert set(ships) == set(expected)
    for name, row in expected.items():
        s = ships[name]
        got = (s.role, s.radius, s.max_speed, s.pitch, s.roll, s.energy, s.shield)
        assert got + (s.laser, s.missiles, s.bounty) == row, name
    assert [ships[n].wanted_chance for n in ("moth", "hound", "barge")] == [0.2, 0.2, 0.0]
    assert ships["moth"].wanted_bonus == 0.5


def test_flight_defaults_match_game_design_section_4():
    f = load_balance().flight
    assert (f.acceleration, f.braking, f.ramp_up, f.ramp_down) == (30, 45, 0.25, 0.15)
    assert (f.time_skip_speed, f.npc_yaw_max, f.orthonormalize_every) == (1500, 0.3, 30)
    assert (f.mass_lock.ship_range, f.mass_lock.station_range) == (5000, 6000)
    assert f.mass_lock.body_factor == 1.4
    assert (f.collisions.ship_damage_factor, f.collisions.bounce) == (2, 20)


def test_system_and_docking_defaults_match_game_design_sections_3_and_5():
    b = load_balance()
    s = b.system
    assert (s.planet_radius, s.station_distance, s.station_radius) == (8000, 16000, 160)
    assert (s.sun_distance, s.sun_radius, s.arrival_distance, s.safe_zone) == (
        120000, 15000, 45000, 6000,
    )  # fmt: skip
    assert s.altitude_warning == 0.1
    h = s.sun_heat
    assert (h.zone_factor, h.heat_rate, h.heat_limit, h.energy_drain, h.cooling_rate) == (
        1.3, 10, 100, 20, 15,
    )  # fmt: skip
    assert b.docking.station_spin == 0.3
    assert b.docking.station_depth == 200
    hull = b.docking.hull
    assert (hull.bump_speed, hull.bump_damage, hull.crash_damage_factor) == (25, 10, 2.5)


def test_unknown_ship_role_is_a_balance_error(tmp_path):
    (tmp_path / "ships.toml").write_text('[classes.moth]\nrole = "ghost"\n')
    with pytest.raises(BalanceError, match=r"ships\.classes\.moth\.role.*ghost"):
        load_balance(tmp_path)


def test_ship_stat_override_changes_only_that_key(tmp_path):
    (tmp_path / "ships.toml").write_text("[classes.moth]\nmax_speed = 80\n")
    b = load_balance(tmp_path)
    assert b.ships.classes["moth"].max_speed == 80
    assert b.ships.classes["moth"].pitch == 1.8
    assert b.ships.classes["hound"].max_speed == 52
