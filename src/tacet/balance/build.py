"""Turn merged TOML data into frozen dataclasses, checking types, ranges and keys."""

import difflib
import types
import typing
from collections.abc import Callable, Mapping, Sequence
from dataclasses import fields, is_dataclass
from typing import Any, NoReturn

Fail = Callable[..., NoReturn]  # fail(path, message, suggestions=())


def _type_name(tp: Any) -> str:
    return getattr(tp, "__name__", str(tp))


def _key(f: Any) -> str:
    return f.metadata.get("key", f.name)


def convert(tp: Any, value: Any, path: tuple[str | int, ...], fail: Fail, meta: Mapping) -> Any:
    origin = typing.get_origin(tp)
    if is_dataclass(tp):
        return build(tp, value, path, fail)
    if origin is tuple:
        if not isinstance(value, list):
            fail(path, f"expected a list, got {_describe(value)}")
        (item,) = typing.get_args(tp)[:1]
        return tuple(convert(item, v, (*path, i), fail, {}) for i, v in enumerate(value))
    if origin is dict or origin is types.MappingProxyType:
        if not isinstance(value, dict):
            fail(path, f"expected a table, got {_describe(value)}")
        item = typing.get_args(tp)[1]
        return {k: convert(item, v, (*path, k), fail, {}) for k, v in value.items()}
    if tp is bool:
        if not isinstance(value, bool):
            fail(path, f"expected true or false, got {_describe(value)}")
        return value
    if tp is int:
        if isinstance(value, bool) or not isinstance(value, int):
            fail(path, f"expected an integer, got {_describe(value)}")
    elif tp is float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            fail(path, f"expected a number, got {_describe(value)}")
        value = float(value)
    elif tp is str:
        if not isinstance(value, str):
            fail(path, f"expected a string, got {_describe(value)}")
        return value
    else:
        raise TypeError(f"unsupported schema type {_type_name(tp)} at {path}")
    lo, hi, unit = meta.get("min"), meta.get("max"), meta.get("unit")
    suffix = f" {unit}" if unit else ""
    if lo is not None and value < lo:
        fail(path, f"{value}{suffix} is below the minimum {lo}{suffix} (allowed {lo} to {hi})")
    if hi is not None and value > hi:
        fail(path, f"{value}{suffix} is above the maximum {hi}{suffix} (allowed {lo} to {hi})")
    return value


def _describe(value: Any) -> str:
    return f"{type(value).__name__} {value!r}"


def build(cls: type, data: Any, path: tuple[str | int, ...], fail: Fail) -> Any:
    if not isinstance(data, dict):
        fail(path, f"expected a table, got {_describe(data)}")
    hints = typing.get_type_hints(cls)
    flds = fields(cls)
    known = [_key(f) for f in flds]
    for k in data:
        if k not in known:
            close = difflib.get_close_matches(k, known, n=2, cutoff=0.6)
            fail((*path, k), "unknown key", close)
    kwargs = {}
    for f in flds:
        k = _key(f)
        if k not in data:
            fail((*path, k), f"missing key (expected {_type_name(hints[f.name])})")
        kwargs[f.name] = convert(hints[f.name], data[k], (*path, k), fail, f.metadata)
    return cls(**kwargs)


def to_plain(obj: Any) -> Any:
    """Canonical plain data (for fingerprints)."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return {_key(f): to_plain(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, Mapping):
        return {k: to_plain(v) for k, v in obj.items()}
    if isinstance(obj, Sequence) and not isinstance(obj, str):
        return [to_plain(v) for v in obj]
    return obj
