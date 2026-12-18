"""User settings: a dataclass round-tripped through `settings.json`."""

import json
import os
import time
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

import platformdirs

SETTINGS_FILE = "settings.json"


def data_dir(override: str | os.PathLike[str] | None = None) -> Path:
    """Directory for settings, saves and log (ARCHITECTURE §7)."""
    if override:
        return Path(override)
    return Path(platformdirs.user_data_dir("Tacet", appauthor=False, roaming=True))


@dataclass
class Settings:
    always_on_top: bool = False
    auto_pause: bool = True
    reduced_motion: bool = False
    show_fps: bool = False
    invert_pitch: bool = False
    keys: dict[str, str] = field(default_factory=dict)  # action -> key overrides

    @classmethod
    def from_dict(cls, raw: Any) -> Settings:
        """Build from decoded JSON; unknown keys and wrongly typed values are ignored."""
        base = cls()
        if not isinstance(raw, dict):
            return base
        for f in fields(cls):
            if f.name not in raw:
                continue
            value, default = raw[f.name], getattr(base, f.name)
            if isinstance(default, bool):
                ok = isinstance(value, bool)
            elif isinstance(default, dict):
                ok = isinstance(value, dict) and all(
                    isinstance(k, str) and isinstance(v, str) for k, v in value.items()
                )
            else:
                ok = isinstance(value, type(default))
            if ok:
                setattr(base, f.name, value)
        return base


def settings_path(directory: Path) -> Path:
    return directory / SETTINGS_FILE


def _quarantine(path: Path) -> None:
    try:
        path.rename(path.with_name(f"{path.name}.bad-{int(time.time())}"))
    except OSError:
        pass


def load(directory: Path) -> Settings:
    """Load settings; a missing file gives defaults, a corrupt one is set aside."""
    path = settings_path(directory)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Settings()
    except OSError:
        return Settings()
    try:
        return Settings.from_dict(json.loads(text))
    except ValueError:
        _quarantine(path)
        return Settings()


def save(settings: Settings, directory: Path) -> None:
    """Write atomically: temp file, then `os.replace`."""
    directory.mkdir(parents=True, exist_ok=True)
    path = settings_path(directory)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(asdict(settings), indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
