"""Self-drawn popup menu (ADR-013): a borderless Toplevel with one Canvas.

Replaces `tk.Menu`, whose Windows popup frame can't be themed. The look follows VS Code's
dark menus: a 1 px border, a check column, labels on the left, shortcuts on the right in
`dim`, thin separators and a full-width hover row. Every color comes from the palette.

The API mirrors the parts of `tk.Menu` the menu strip uses: `add_command`,
`add_checkbutton`, `add_separator`, `index("end")`, `entrycget`, `entryconfigure`,
`invoke`, `post` and `unpost`.
"""

import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tacet.theme import Palette

# Pixels at S = 1.
BORDER = 1
PAD_Y = 4  # above the first and below the last row
ROW_PAD = 4  # above and below the text in a row
CHECK_W = 26  # check column
GAP = 36  # between the label and its shortcut
PAD_R = 14
MIN_W = 170
SEP_H = 9
CHECK_SIZE = 7  # check mark box


@dataclass
class Entry:
    kind: str  # "command", "check" or "separator"
    label: str = ""
    accelerator: str = ""
    command: Callable[[], Any] | None = None
    variable: tk.BooleanVar | None = None
    state: str = "normal"

    @property
    def selectable(self) -> bool:
        return self.kind != "separator" and self.state == "normal"


class PopupMenu:
    def __init__(
        self,
        master: tk.Misc,
        palette: Palette,
        font: Any,
        s: float,
        on_close: Callable[[], None] | None = None,
        on_key: Callable[[str], bool] | None = None,
    ):
        self.master = master
        self.palette = palette
        self.font = font
        self.s = s
        self.on_close = on_close
        self.on_key = on_key  # keys typed while the popup has focus; default handle_key
        self.entries: list[Entry] = []
        self.active: int | None = None
        self.posted = False
        self.top: tk.Toplevel | None = None
        self.canvas: tk.Canvas | None = None
        self._rows: list[tuple[int, int]] = []  # (y0, y1) per entry
        self._w = 0

    # -- tk.Menu-like API ------------------------------------------------------------------

    def add_command(
        self, label: str, command: Callable[[], Any] | None = None, accelerator: str = ""
    ) -> None:
        self.entries.append(Entry("command", label, accelerator, command))

    def add_checkbutton(
        self, label: str, variable: tk.BooleanVar, command: Callable[[], Any] | None = None
    ) -> None:
        self.entries.append(Entry("check", label, command=command, variable=variable))

    def add_separator(self) -> None:
        self.entries.append(Entry("separator"))

    def index(self, what: str) -> int:
        if what != "end":
            raise ValueError(what)
        return len(self.entries) - 1

    def entrycget(self, i: int, option: str) -> Any:
        return getattr(self.entries[i], option)

    def entryconfigure(self, i: int, **kw: Any) -> None:
        for key, value in kw.items():
            setattr(self.entries[i], key, value)
        if self.posted:
            self._draw()

    def invoke(self, i: int) -> None:
        """Run an entry as a click would: toggle a check item, then call its command."""
        e = self.entries[i]
        if not e.selectable:
            return
        if e.kind == "check" and e.variable is not None:
            e.variable.set(not e.variable.get())
        if e.command:
            e.command()

    # -- posting ---------------------------------------------------------------------------

    def post(self, x: int, y: int, keyboard: bool = False) -> None:
        """Show at screen position (x, y). From the keyboard, highlight the first item."""
        if self.posted:
            self.unpost()
        p = self.palette
        top = tk.Toplevel(self.master, bg=p.line, bd=0, highlightthickness=0)
        top.withdraw()
        top.overrideredirect(True)
        top.transient(self.master.winfo_toplevel())
        canvas = tk.Canvas(top, bg=p.surface, bd=0, highlightthickness=0)
        b = self._px(BORDER)
        canvas.pack(fill="both", expand=True, padx=b, pady=b)
        canvas.bind("<Motion>", self._on_motion)
        canvas.bind("<Leave>", lambda _e: self._set_active(None))
        canvas.bind("<ButtonRelease-1>", self._on_click)
        top.bind("<KeyPress>", lambda e: (self.on_key or self.handle_key)(e.keysym))
        self.top, self.canvas, self.posted = top, canvas, True
        self.active = self._step(-1, 1) if keyboard else None
        w, h = self._layout()
        top.geometry(f"{w + 2 * b}x{h + 2 * b}+{x}+{y}")
        self._draw()
        top.deiconify()
        top.lift()

    def unpost(self) -> None:
        if not self.posted:
            return
        self.posted = False
        self.active = None
        if self.top is not None:
            self.top.destroy()
        self.top = self.canvas = None
        if self.on_close:
            self.on_close()

    def contains(self, widget: Any) -> bool:
        return self.posted and widget is not None and str(widget).startswith(str(self.top))

    # -- keyboard --------------------------------------------------------------------------

    def handle_key(self, keysym: str) -> bool:
        """Up/Down move, Return/space run, Escape closes. True if the key was used."""
        if not self.posted:
            return False
        if keysym in ("Down", "Up"):
            start = -1 if self.active is None and keysym == "Down" else self.active
            if start is None:
                start = len(self.entries)
            self._set_active(self._step(start, 1 if keysym == "Down" else -1))
            return True
        if keysym in ("Return", "KP_Enter", "space"):
            if self.active is not None:
                self._run(self.active)
            return True
        if keysym == "Escape":
            self.unpost()
            return True
        return False

    def _step(self, start: int, d: int) -> int | None:
        n = len(self.entries)
        for k in range(1, n + 1):
            i = (start + d * k) % n
            if self.entries[i].selectable:
                return i
        return None

    # -- mouse -----------------------------------------------------------------------------

    def _entry_at(self, y: float) -> int | None:
        for i, (y0, y1) in enumerate(self._rows):
            if y0 <= y < y1:
                return i if self.entries[i].selectable else None
        return None

    def _on_motion(self, e: tk.Event) -> None:
        self._set_active(self._entry_at(e.y))

    def _on_click(self, e: tk.Event) -> None:
        i = self._entry_at(e.y)
        if i is not None:
            self._run(i)

    def _run(self, i: int) -> None:
        self.unpost()
        self.invoke(i)

    def _set_active(self, i: int | None) -> None:
        if i != self.active:
            self.active = i
            if self.posted:
                self._draw()

    # -- drawing ---------------------------------------------------------------------------

    def _px(self, v: float) -> int:
        return max(1, round(v * self.s))

    def _layout(self) -> tuple[int, int]:
        f = self.font
        row_h = f.metrics("linespace") + 2 * self._px(ROW_PAD)
        label_w = max((f.measure(e.label) for e in self.entries), default=0)
        accel_w = max((f.measure(e.accelerator) for e in self.entries), default=0)
        w = self._px(CHECK_W) + label_w + self._px(PAD_R)
        if accel_w:
            w += self._px(GAP) + accel_w
        w = self._w = max(w, self._px(MIN_W))
        y = self._px(PAD_Y)
        self._rows = []
        for e in self.entries:
            h = self._px(SEP_H) if e.kind == "separator" else row_h
            self._rows.append((y, y + h))
            y += h
        return w, y + self._px(PAD_Y)

    def _draw(self) -> None:
        c, p = self.canvas, self.palette
        if c is None:
            return
        c.delete("all")
        w = self._w
        check_x = self._px(CHECK_W)
        for i, (e, (y0, y1)) in enumerate(zip(self.entries, self._rows, strict=True)):
            mid = (y0 + y1) / 2
            if e.kind == "separator":
                c.create_line(self._px(PAD_R) // 2, mid, w - self._px(PAD_R) // 2, mid, fill=p.line)
                continue
            if i == self.active:
                c.create_rectangle(0, y0, w, y1, fill=p.line, outline="")
            fg = p.text if e.state == "normal" else p.dim
            if e.kind == "check" and e.variable is not None and e.variable.get():
                self._check_mark(check_x / 2, mid, fg)
            c.create_text(check_x, mid, text=e.label, anchor="w", font=self.font, fill=fg)
            if e.accelerator:
                c.create_text(
                    w - self._px(PAD_R), mid, text=e.accelerator, anchor="e",
                    font=self.font, fill=p.dim,
                )  # fmt: skip

    def _check_mark(self, cx: float, cy: float, color: str) -> None:
        r = self._px(CHECK_SIZE) / 2
        pts = (cx - r, cy, cx - r / 3, cy + r * 2 / 3, cx + r, cy - r * 2 / 3)
        self.canvas.create_line(*pts, fill=color, width=self._px(1.5), capstyle="round")
