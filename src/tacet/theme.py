"""Palette, fonts and menu colors. The only module allowed to contain hex colors."""

from collections.abc import Iterable
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Palette:
    bg: str = "#1f1f1f"
    surface: str = "#262626"
    line: str = "#363636"
    dim: str = "#5c6168"
    wire: str = "#8b9098"
    text: str = "#c4c4c4"
    accent: str = "#6f8fae"
    ok: str = "#7d977d"
    warn: str = "#ad9a68"
    danger: str = "#a66a62"

    def tokens(self) -> dict[str, str]:
        return {f.name: getattr(self, f.name) for f in fields(self)}


PALETTE = Palette()

# Radar and target colors by role (UI_STYLE §2).
ROLE_COLORS: dict[str, str] = {
    "trader": PALETTE.wire,
    "pirate": PALETTE.danger,
    "police": PALETTE.accent,
    "hunter": PALETTE.warn,
    "station": PALETTE.ok,
    "missile": PALETTE.danger,
    "canister": PALETTE.dim,
}


def _rgb(color: str) -> tuple[int, int, int]:
    h = color.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"expected #rrggbb, got {color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def colorref(color: str) -> int:
    """Win32 COLORREF (0x00BBGGRR) for a #rrggbb string."""
    r, g, b = _rgb(color)
    return (b << 16) | (g << 8) | r


def _linear(c: int) -> float:
    s = c / 255
    return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    r, g, b = _rgb(color)
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two colors."""
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def saturation(color: str) -> float:
    """HSL saturation in 0..1."""
    r, g, b = (c / 255 for c in _rgb(color))
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == mn:
        return 0.0
    light = (mx + mn) / 2
    return (mx - mn) / (1 - abs(2 * light - 1))


def menu_colors(p: Palette = PALETTE) -> dict[str, str | int]:
    """Options for `tk.Menu` (UI_STYLE §2)."""
    return {
        "bg": p.surface,
        "fg": p.text,
        "activebackground": p.line,
        "activeforeground": p.text,
        "disabledforeground": p.dim,
        "selectcolor": p.text,
        "relief": "flat",
        "borderwidth": 0,
        "activeborderwidth": 0,
    }


# Typography (UI_STYLE §3): (family candidates in order, size) per platform.
_MONO = {
    "win32": (("Cascadia Mono", "Consolas", "Courier New"), 9),
    "darwin": (("Menlo",), 11),
}
_UI = {
    "win32": (("Segoe UI",), 9),
    "darwin": (("SF Pro Text", ".AppleSystemUIFont", "Helvetica Neue"), 12),
}
_WORDMARK = {
    "win32": (("Cascadia Mono", "Consolas", "Courier New"), 12),
    "darwin": (("Menlo",), 15),
}


@dataclass(frozen=True)
class FontSpec:
    family: str
    size: int


@dataclass(frozen=True)
class Fonts:
    menu: FontSpec
    mono: FontSpec
    wordmark: FontSpec


def _pick(table: dict, platform: str, families: set[str], fallback: str) -> FontSpec:
    candidates, size = table.get(platform, table["win32"])
    for name in candidates:
        if name in families:
            return FontSpec(name, size)
    return FontSpec(fallback, size)


def resolve_fonts(families: Iterable[str], platform: str) -> Fonts:
    """Pick fonts from the installed `families` (`tkinter.font.families()`).

    Falls back to Tk's named fonts (TkDefaultFont / TkFixedFont). Layouts must still
    measure the result (`font.measure("M")`, `metrics("linespace")`).
    """
    have = set(families)
    return Fonts(
        menu=_pick(_UI, platform, have, "TkDefaultFont"),
        mono=_pick(_MONO, platform, have, "TkFixedFont"),
        wordmark=_pick(_WORDMARK, platform, have, "TkFixedFont"),
    )
