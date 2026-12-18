import pytest

from tacet import theme
from tacet.theme import PALETTE, colorref, contrast, resolve_fonts, saturation


def test_colorref_byte_order():
    assert colorref("#6f8fae") == 0xAE8F6F
    assert colorref("#000000") == 0
    assert colorref("#ff0000") == 0x0000FF


def test_colorref_rejects_bad_input():
    with pytest.raises(ValueError):
        colorref("#fff")


def test_contrast_against_bg():
    assert contrast(PALETTE.text, PALETTE.bg) >= 7
    assert contrast(PALETTE.wire, PALETTE.bg) >= 4.5
    assert contrast(PALETTE.dim, PALETTE.bg) >= 2.5


def test_text_not_brighter_than_limit():
    assert theme.luminance(PALETTE.text) <= theme.luminance("#d0d0d0")
    for name, color in PALETTE.tokens().items():
        assert theme.luminance(color) <= theme.luminance(PALETTE.text), name


@pytest.mark.parametrize("name", list(PALETTE.tokens()))
def test_saturation_limit(name):
    assert saturation(PALETTE.tokens()[name]) <= 0.30


def test_tokens_are_the_spec_ten():
    assert list(PALETTE.tokens()) == [
        "bg", "surface", "line", "dim", "wire", "text", "accent", "ok", "warn", "danger",
    ]  # fmt: skip


def test_menu_colors():
    m = theme.menu_colors()
    assert m["bg"] == PALETTE.surface and m["activebackground"] == PALETTE.line
    assert m["disabledforeground"] == PALETTE.dim and m["selectcolor"] == PALETTE.text
    assert (m["relief"], m["borderwidth"], m["activeborderwidth"]) == ("flat", 0, 0)


def test_font_resolution():
    f = resolve_fonts(["Consolas", "Segoe UI"], "win32")
    assert (f.mono.family, f.mono.size) == ("Consolas", 9)
    assert f.menu.family == "Segoe UI"
    f = resolve_fonts(["Menlo"], "darwin")
    assert (f.mono.family, f.mono.size, f.wordmark.size) == ("Menlo", 11, 15)
    f = resolve_fonts([], "win32")
    assert (f.menu.family, f.mono.family) == ("TkDefaultFont", "TkFixedFont")
