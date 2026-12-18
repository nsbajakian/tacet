"""Load balance domains: package defaults, deep-merged with an override folder."""

import difflib
import hashlib
import json
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any, NoReturn

from tacet.balance.build import build, to_plain
from tacet.balance.errors import BalanceError
from tacet.balance.locate import locate
from tacet.balance.schema import DOMAINS, Domain

BALANCE_DIRNAME = "balance"


def default_dir() -> Traversable:
    return resources.files("tacet") / "data" / BALANCE_DIRNAME


def override_dir(data_dir: Path, scenario: str | Path | None = None) -> Path:
    """`--balance DIR` replaces the data-dir override folder."""
    return Path(scenario) if scenario else data_dir / BALANCE_DIRNAME


def deep_merge(base: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    """Tables merge key by key; every other value (lists included) is replaced."""
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, Mapping) and isinstance(out.get(k), Mapping):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


@dataclass(frozen=True)
class _Source:
    label: str
    text: str
    data: dict[str, Any]


def _has(data: Any, path: tuple[str | int, ...]) -> bool:
    for part in path:
        if isinstance(part, int):
            if not isinstance(data, list) or part >= len(data):
                return False
        elif not isinstance(data, dict) or part not in data:
            return False
        data = data[part]
    return True


def _parse(domain: str, label: str, text: str) -> _Source:
    try:
        return _Source(label, text, tomllib.loads(text))
    except tomllib.TOMLDecodeError as e:
        line = getattr(e, "lineno", None)
        if not line and (m := re.search(r"line (\d+)", str(e))):
            line = int(m.group(1))
        raise BalanceError(domain, (), f"invalid TOML: {e}", label, line or 0) from e


@dataclass(frozen=True)
class Balance:
    """The loaded domains as attributes (`balance.debug`), plus fingerprints."""

    parts: Mapping[str, Any]
    fingerprints: Mapping[str, str]
    override_dir: Path | None = None
    debug_mode: bool = field(default=False, repr=False)

    def __getattr__(self, name: str) -> Any:
        try:
            return self.__dict__["parts"][name]
        except KeyError:
            raise AttributeError(name) from None

    def changed_since(self, other: Mapping[str, str]) -> list[str]:
        """Domains whose effective values differ from fingerprints stored in a save."""
        return sorted(d for d, fp in self.fingerprints.items() if d in other and other[d] != fp)


def fingerprint(part: Any) -> str:
    blob = json.dumps(to_plain(part), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def load_balance(
    override: Path | str | None = None,
    *,
    debug: bool = False,
    domains: Mapping[str, Domain] = DOMAINS,
    defaults: Traversable | None = None,
) -> Balance:
    """Build a Balance. Raises BalanceError (the first problem found)."""
    defaults = defaults if defaults is not None else default_dir()
    odir = Path(override) if override else None
    sources: dict[str, list[_Source]] = {}  # per domain: [default, override?]
    merged: dict[str, dict[str, Any]] = {}

    if odir and odir.is_dir():
        for f in sorted(odir.glob("*.toml")):
            if f.stem not in domains:
                close = difflib.get_close_matches(f.stem, list(domains), n=2, cutoff=0.6)
                raise BalanceError("", (), f"no balance domain named `{f.stem}`", str(f), 0, close)

    for name, dom in domains.items():
        d = defaults / f"{name}.toml"
        if not d.is_file():
            raise BalanceError(name, (), "default file is missing", f"{name}.toml")
        srcs = [_parse(name, f"data/balance/{name}.toml", d.read_text(encoding="utf-8"))]
        o = odir / f"{name}.toml" if odir else None
        if o and o.is_file() and (debug or not dom.debug_only):
            srcs.append(_parse(name, str(o), o.read_text(encoding="utf-8")))
        sources[name] = srcs
        merged[name] = deep_merge(srcs[0].data, srcs[-1].data) if len(srcs) > 1 else srcs[0].data

    def failer(name: str):
        def fail(path: tuple[str | int, ...], message: str, suggestions=()) -> NoReturn:
            # Report the override file if it set this key, else the default file.
            src = sources[name][-1] if _has(sources[name][-1].data, path) else sources[name][0]
            raise BalanceError(name, path, message, src.label, locate(src.text, path), suggestions)

        return fail

    parts = {
        name: build(dom.schema, merged[name], (), failer(name)) for name, dom in domains.items()
    }

    for dom in domains.values():
        if dom.check:
            dom.check(parts, lambda d, p, m: failer(d)(p, m))

    return Balance(parts, {n: fingerprint(p) for n, p in parts.items()}, odir, debug)


def reload_balance(current: Balance, **kw: Any) -> tuple[Balance, BalanceError | None]:
    """Hot reload (F9): on error the old values stay in force and the error is returned."""
    kw.setdefault("debug", current.debug_mode)
    try:
        return load_balance(current.override_dir, **kw), None
    except BalanceError as e:
        return current, e


def write_balance_config(
    target: Path,
    *,
    domains: Mapping[str, Domain] = DOMAINS,
    defaults: Traversable | None = None,
) -> list[Path]:
    """Copy every default file, fully commented out, into `target`. Never overwrites."""
    defaults = defaults if defaults is not None else default_dir()
    target.mkdir(parents=True, exist_ok=True)
    written = []
    for name in domains:
        dest = target / f"{name}.toml"
        if dest.exists():
            continue
        text = (defaults / f"{name}.toml").read_text(encoding="utf-8")
        lines = [
            ln if not ln.strip() or ln.lstrip().startswith("#") else f"# {ln}"
            for ln in text.splitlines()
        ]
        dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(dest)
    return written
