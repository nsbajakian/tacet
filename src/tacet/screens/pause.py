"""The neutral pause card (UI_STYLE §5 Pause).

The whole canvas is filled with `bg` and `Paused` is centered in `dim`, so taskbar and
Alt-Tab previews look blank. The quiet key and focus-loss pause both show this card.
It is pushed over the current screen; any key resumes (the quiet key minimizes again).
"""

from typing import Any

from tacet.input import Action

TAG = "pause_card"
LABEL = "Paused"


class PauseScreen:
    paused_by_focus = False  # already paused

    def __init__(self) -> None:
        self.app: Any = None

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        canvas, p = app.canvas, app.palette
        w, h = app.layout.canvas.w, app.layout.canvas.h
        canvas.delete(TAG)
        canvas.create_rectangle(0, 0, w, h, fill=p.bg, outline=p.bg, tags=TAG)
        canvas.create_text(
            w / 2, h / 2, text=LABEL, fill=p.dim, font=app.font_mono, tags=TAG
        )  # fmt: skip
        canvas.tag_raise(TAG)

    def exit(self) -> None:
        self.app.canvas.delete(TAG)

    def on_action(self, a: Action) -> None:
        if a is Action.QUIET:
            self.app.quiet()
        else:
            self.app.resume()

    def update(self, dt: float) -> None:
        pass

    def draw(self) -> None:
        pass
