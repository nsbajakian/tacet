"""The neutral pause card (UI_STYLE §5 Pause).

The whole canvas is filled with `bg` and `Paused` is centered in `dim`, so taskbar and
Alt-Tab previews look blank. The quiet key and focus-loss pause both show this card.
"""

from typing import Any

from tacet.theme import Palette

TAG = "pause_card"
LABEL = "Paused"


class PauseScreen:
    """Screen-protocol object for the pause card (ARCHITECTURE §2)."""

    paused_by_focus = False  # already paused

    def __init__(self, canvas: Any, palette: Palette, font: Any, size: tuple[int, int]):
        self.canvas, self.palette, self.font, self.size = canvas, palette, font, size

    def enter(self, app: Any = None, **kw: Any) -> None:
        w, h = self.size
        self.exit()
        self.canvas.create_rectangle(
            0, 0, w, h, fill=self.palette.bg, outline=self.palette.bg, tags=TAG
        )
        self.canvas.create_text(
            w / 2, h / 2, text=LABEL, fill=self.palette.dim, font=self.font, tags=TAG
        )
        self.canvas.tag_raise(TAG)

    def exit(self) -> None:
        self.canvas.delete(TAG)

    def on_action(self, a: Any) -> None:  # resume is handled by the App (any key)
        pass

    def update(self, dt: float) -> None:
        pass

    def draw(self) -> None:
        pass
