"""Canvas item pools (RENDERING §7): create items once, reuse them every frame.

A pool never imports tkinter; it only needs a canvas with `create_*`, `coords` and
`itemconfigure`. Call `begin()` before drawing a frame and `end()` after: items that
weren't used this frame are hidden.
"""

from typing import Any

GROW = 64


class _Pool:
    kind = "line"

    def __init__(self, canvas: Any, size: int):
        self.canvas = canvas
        self.items: list[int] = []
        self.style: list[tuple | None] = []
        self.hidden: list[bool] = []
        self.n = 0  # used this frame
        self.last_n = 0  # used last frame
        self._grow(size)

    def _create(self) -> int:
        raise NotImplementedError

    def _grow(self, count: int) -> None:
        above = self.items[-1] if self.items else None
        for _ in range(count):
            item = self._create()
            if above is not None:  # keep this pool's z-order block together
                self.canvas.tag_raise(item, above)
            above = item
            self.items.append(item)
            self.style.append(None)
            self.hidden.append(True)

    def begin(self) -> None:
        self.n = 0

    def _next(self) -> int:
        if self.n >= len(self.items):
            self._grow(GROW)
        i = self.n
        self.n += 1
        return i

    def _show(self, i: int) -> None:
        if self.hidden[i]:
            self.canvas.itemconfigure(self.items[i], state="normal")
            self.hidden[i] = False

    def end(self) -> None:
        for i in range(self.n, min(self.last_n, len(self.items))):
            if not self.hidden[i]:
                self.canvas.itemconfigure(self.items[i], state="hidden")
                self.hidden[i] = True
        self.last_n = self.n

    def __len__(self) -> int:
        return len(self.items)


class LinePool(_Pool):
    def __init__(self, canvas: Any, size: int = 320):
        super().__init__(canvas, size)

    def _create(self) -> int:
        return self.canvas.create_line(0, 0, 0, 0, state="hidden")

    def line(self, x0: float, y0: float, x1: float, y1: float, color: str, width: int = 1) -> None:
        self.polyline((x0, y0, x1, y1), color, width)

    def polyline(self, points: tuple[float, ...] | list[float], color: str, width: int = 1) -> None:
        """One item through many points, given as a flat x0, y0, x1, y1, ... sequence."""
        i = self._next()
        item = self.items[i]
        self.canvas.coords(item, *points)
        if self.style[i] != (color, width):
            self.canvas.itemconfigure(item, fill=color, width=width)
            self.style[i] = (color, width)
        self._show(i)


class OvalPool(_Pool):
    def __init__(self, canvas: Any, size: int = 48):
        super().__init__(canvas, size)

    def _create(self) -> int:
        return self.canvas.create_oval(0, 0, 0, 0, state="hidden")

    def oval(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        outline: str = "",
        fill: str = "",
        width: int = 1,
    ) -> None:
        i = self._next()
        item = self.items[i]
        self.canvas.coords(item, x0, y0, x1, y1)
        if self.style[i] != (outline, fill, width):
            self.canvas.itemconfigure(item, outline=outline, fill=fill, width=width)
            self.style[i] = (outline, fill, width)
        self._show(i)

    def circle(
        self, cx: float, cy: float, r: float, outline: str = "", fill: str = "", width: int = 1
    ) -> None:
        self.oval(cx - r, cy - r, cx + r, cy + r, outline, fill, width)


class TextPool(_Pool):
    def __init__(self, canvas: Any, size: int = 80):
        self._text: list[str | None] = []
        self._pos: list[tuple[float, float] | None] = []
        super().__init__(canvas, size)

    def _create(self) -> int:
        self._text.append(None)
        self._pos.append(None)
        return self.canvas.create_text(0, 0, text="", state="hidden")

    def text(
        self,
        x: float,
        y: float,
        s: str,
        color: str,
        font: Any,
        anchor: str = "nw",
    ) -> None:
        i = self._next()
        item = self.items[i]
        if self._pos[i] != (x, y):
            self.canvas.coords(item, x, y)
            self._pos[i] = (x, y)
        if self.style[i] != (color, font, anchor):
            self.canvas.itemconfigure(item, fill=color, font=font, anchor=anchor)
            self.style[i] = (color, font, anchor)
        if self._text[i] != s:  # unchanged text isn't redrawn
            self.canvas.itemconfigure(item, text=s)
            self._text[i] = s
        self._show(i)


class Pools:
    """All pools, created in z-order (RENDERING §7): stars, ovals, mesh, HUD lines, text."""

    def __init__(self, canvas: Any):
        self.back_lines = LinePool(canvas, 160)  # stars, row highlights
        self.ovals = OvalPool(canvas)
        self.lines = LinePool(canvas, 320)  # meshes
        self.hud_lines = LinePool(canvas, 160)
        self.text = TextPool(canvas)
        self._all = (self.back_lines, self.ovals, self.lines, self.hud_lines, self.text)

    def begin(self) -> None:
        for p in self._all:
            p.begin()

    def end(self) -> None:
        for p in self._all:
            p.end()

    def lines_used(self) -> int:
        return self.back_lines.n + self.lines.n + self.hud_lines.n

    def item_count(self) -> int:
        return sum(len(p) for p in self._all)
