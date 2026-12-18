"""Title screen placeholder: wordmark and menu list (UI_STYLE §5 Title)."""

from typing import Any

from tacet import __version__
from tacet.input import Action

WORDMARK = "TACET"
ENTRIES = ("New game", "Continue", "Quit")
MARGIN = 6  # px at S = 1
ROW_H = 15  # px at S = 1


class TitleScreen:
    paused_by_focus = True

    def __init__(self) -> None:
        self.app: Any = None
        self.sel = 0
        self.has_save = False

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        self.has_save = (app.data_dir / "save1.json").exists()
        self.sel = 0

    def exit(self) -> None:
        pass

    def enabled(self, i: int) -> bool:
        return not (ENTRIES[i] == "Continue" and not self.has_save)

    def _move(self, step: int) -> None:
        for _ in range(len(ENTRIES)):
            self.sel = (self.sel + step) % len(ENTRIES)
            if self.enabled(self.sel):
                return

    def on_action(self, a: Action) -> None:
        if a is Action.MENU_UP:
            self._move(-1)
        elif a is Action.MENU_DOWN:
            self._move(1)
        elif a is Action.SELECT and self.enabled(self.sel):
            name = ENTRIES[self.sel]
            if name == "Quit":
                self.app.quit()
            else:
                self.app.msgs.post(f"{name} is not available yet")

    def update(self, dt: float) -> None:
        pass

    def draw(self) -> None:
        app = self.app
        p, s, pools = app.palette, app.S, app.pools
        lay = app.layout
        w, h = lay.width, lay.status.y0  # viewport + dashboard
        m = round(MARGIN * s)

        # Wordmark, letter-spaced: one glyph at a time.
        adv = app.wordmark_w + round(app.wordmark_w * 0.8)
        x0 = (w - (len(WORDMARK) * adv - round(app.wordmark_w * 0.8))) / 2
        y = round(h * 0.2)
        for i, ch in enumerate(WORDMARK):
            pools.text.text(x0 + i * adv, y, ch, p.wire, app.font_wordmark, "n")

        # Menu list; the selected row has a surface bar and an accent marker.
        row_h = max(app.line_h, round(ROW_H * s))
        label_w = max(len(e) for e in ENTRIES) * app.char_w
        lx = (w - label_w) / 2
        top = round(h * 0.5)
        for i, name in enumerate(ENTRIES):
            ry = top + i * row_h
            if i == self.sel:
                pools.back_lines.line(
                    lx - 3 * app.char_w, ry + row_h / 2, lx + label_w + app.char_w, ry + row_h / 2,
                    p.surface, row_h,
                )  # fmt: skip
                pools.text.text(lx - 2 * app.char_w, ry, "▸", p.accent, app.font_mono)
            color = p.text if self.enabled(i) else p.dim
            pools.text.text(lx, ry, name, color, app.font_mono)

        pools.text.text(w - m, h - m, f"v{__version__}", p.dim, app.font_mono, "se")
