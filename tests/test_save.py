"""Persistence tests. Settings part (M0.6); save-file tests arrive with M4.7."""

import json

import pytest

from tacet import settings
from tacet.settings import Settings


def test_round_trip(tmp_path):
    s = Settings(always_on_top=True, auto_pause=False, keys={"fire": "x"})
    settings.save(s, tmp_path)
    assert settings.load(tmp_path) == s


def test_missing_file_gives_defaults(tmp_path):
    assert settings.load(tmp_path) == Settings()


def test_save_creates_directory(tmp_path):
    settings.save(Settings(), tmp_path / "a" / "b")
    assert (tmp_path / "a" / "b" / "settings.json").exists()


@pytest.mark.parametrize("garbage", ["{not json", "", "[1, 2]", "\x00\x01"])
def test_corrupt_file_falls_back_to_defaults(tmp_path, garbage):
    (tmp_path / "settings.json").write_text(garbage)
    assert settings.load(tmp_path) == Settings()


def test_corrupt_file_is_set_aside(tmp_path):
    (tmp_path / "settings.json").write_text("{oops")
    settings.load(tmp_path)
    assert not (tmp_path / "settings.json").exists()
    assert list(tmp_path.glob("settings.json.bad-*"))


def test_bad_types_and_unknown_keys_ignored(tmp_path):
    (tmp_path / "settings.json").write_text(
        json.dumps({"always_on_top": "yes", "auto_pause": False, "keys": {"a": 1}, "zzz": 3})
    )
    assert settings.load(tmp_path) == Settings(auto_pause=False)


def test_failed_write_keeps_old_file(tmp_path, monkeypatch):
    settings.save(Settings(always_on_top=True), tmp_path)

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(settings.os, "replace", boom)
    with pytest.raises(OSError):
        settings.save(Settings(always_on_top=False), tmp_path)
    monkeypatch.undo()
    assert settings.load(tmp_path).always_on_top is True


def test_data_dir_override_and_default(tmp_path):
    assert settings.data_dir(tmp_path) == tmp_path
    assert settings.data_dir().name.lower() == "tacet"
