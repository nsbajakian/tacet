"""Find the line of a key in TOML text (tomllib reports none for valid files)."""

import re

_TABLE = re.compile(r"^\s*(\[\[?)\s*([^\]]+?)\s*\]\]?\s*(#.*)?$")
_KEY = re.compile(r"""^\s*("[^"]+"|'[^']+'|[A-Za-z0-9_-]+)\s*=""")


def _split(dotted: str) -> tuple[str, ...]:
    return tuple(p.strip().strip("\"'") for p in dotted.split("."))


def locate(text: str, path: tuple[str | int, ...]) -> int:
    """1-based line of `path` (the longest part of it that is found), or 0."""
    counts: dict[tuple[str, ...], int] = {}
    table: tuple[str | int, ...] = ()
    lines = text.splitlines()
    # Walk the path from longest prefix to shortest until some prefix is found.
    for n in range(len(path), 0, -1):
        want = path[:n]
        counts.clear()
        table = ()
        for i, raw in enumerate(lines, 1):
            m = _TABLE.match(raw)
            if m:
                name = _split(m.group(2))
                if m.group(1) == "[[":
                    idx = counts.get(name, -1) + 1
                    counts[name] = idx
                    table = (*name[:-1], name[-1], idx)
                    if want == table:
                        return i
                else:
                    table = name
                    if want == table:
                        return i
                continue
            k = _KEY.match(raw)
            if k and (*table, k.group(1).strip("\"'")) == want:
                return i
    return 0
