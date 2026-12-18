"""Error card shown when `_frame` raises (ARCHITECTURE §9)."""

from typing import Any

from tacet.input import Action

TAG = "error_card"
MAX_LINES = 14


class ErrorScreen:
    paused_by_focus = False

    def __init__(self, details: str) -> None:
        self.details = details
        self.app: Any = None

    def enter(self, app: Any, **kw: Any) -> None:
        self.app = app
        canvas, p, s = app.canvas, app.palette, app.S
        w, h = app.layout.canvas.w, app.layout.canvas.h
        m = round(6 * s)
        canvas.delete(TAG)
        canvas.create_rectangle(0, 0, w, h, fill=p.bg, outline=p.bg, tags=TAG)
        canvas.create_text(
            m, m, text="Something went wrong", fill=p.danger, font=app.font_mono, anchor="nw",
            tags=TAG,
        )  # fmt: skip
        tail = "\n".join(self.details.strip().splitlines()[-MAX_LINES:])
        canvas.create_text(
            m, m + 2 * app.line_h, text=tail, fill=p.danger, font=app.font_mono, anchor="nw",
            width=w - 2 * m, tags=TAG,
        )  # fmt: skip
        y = h - m
        for x, label, cmd, anchor in (
            (m, "Quit (Esc)", app.quit, "sw"),
            (w - m, "Copy details (Enter)", self.copy, "se"),
        ):
            item = canvas.create_text(
                x, y, text=label, fill=p.text, font=app.font_mono, anchor=anchor, tags=TAG
            )
            canvas.tag_bind(item, "<Button-1>", lambda _e, c=cmd: c())
        canvas.tag_raise(TAG)

    def exit(self) -> None:
        self.app.canvas.delete(TAG)

    def copy(self) -> None:
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(self.details)

    def on_action(self, a: Action) -> None:
        if a in (Action.BACK, Action.QUIT):
            self.app.quit()
        elif a is Action.SELECT:
            self.copy()

    def update(self, dt: float) -> None:
        pass

    def draw(self) -> None:
        pass
