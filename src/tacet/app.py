"""The App: Tk root, startup order, scale factor, layout, pause and quiet features.

Startup follows WINDOWS_INTEGRATION §1 so the first visible frame is already dark.
The loop, menu strip, pools and input arrive in M0.7-M0.10; this module leaves their slots.
"""

import logging
import sys
import tkinter as tk
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import Any

from tacet import settings as settings_mod
from tacet import theme, win32
from tacet.layout import CLIENT_H, CLIENT_W, Layout, compute_layout
from tacet.screens.pause import PauseScreen

log = logging.getLogger(__name__)

FOCUS_CHECK_MS = 60
OUTER_MAX = 400  # outer window limit at S = 1 (W3)
QUIET_KEYS = ("grave", "Pause")


def scale_factor(root: tk.Misc, strict: bool = False) -> float:
    """S = dpi / 96, snapped to quarter steps (100/125/150/175 %); 1 with --strict-pixels."""
    if strict:
        return 1.0
    try:
        dpi = root.winfo_fpixels("1i")
    except tk.TclError:
        return 1.0
    return max(1.0, round(dpi / 96 * 4) / 4)


def asset_path(name: str) -> Path:
    return Path(str(resources.files("tacet") / "assets" / name))


class App:
    def __init__(self, opts: Any):
        self.opts = opts
        self.debug: bool = bool(getattr(opts, "debug", False))
        self.data_dir = settings_mod.data_dir(getattr(opts, "data_dir", None))
        self.settings = settings_mod.load(self.data_dir)
        self.palette = theme.PALETTE
        self.paused = False
        # Hook for the screen manager (M0.9): does the current screen pause on focus loss?
        self.pauses_on_focus_loss: Callable[[], bool] = lambda: True
        self._focus_job: str | None = None
        if self.debug:
            self._start_log()

        win32.enable_dpi_awareness()  # 1: before tk.Tk() exists
        self.root = root = tk.Tk()  # 2
        root.attributes("-alpha", 0.0)
        root.title("Tacet")
        self.S = scale_factor(root, bool(getattr(opts, "strict_pixels", False)))  # 3
        self._build()  # 4
        root.update_idletasks()  # 5
        root.update()
        self._style_frame()  # 6-10
        self.layout: Layout = self._relayout()
        self._set_icon()
        root.attributes("-topmost", self.settings.always_on_top)
        root.attributes("-alpha", 1.0)  # 11
        self._bind()

    # -- construction ----------------------------------------------------------------

    def _build(self) -> None:
        root, p, s = self.root, self.palette, self.S
        root.configure(bg=p.bg)
        w, h = round(CLIENT_W * s), round(CLIENT_H * s)
        root.geometry(f"{w}x{h}")
        root.resizable(False, False)
        lay = compute_layout(w, h, s)
        # Placeholder host for the custom menu strip (M0.7).
        self.menu_host = tk.Frame(root, bg=p.surface, height=lay.menu.h, bd=0, highlightthickness=0)
        self.menu_host.pack(side="top", fill="x")
        self.menu_host.pack_propagate(False)
        self.canvas = tk.Canvas(root, bg=p.bg, bd=0, highlightthickness=0)
        self.canvas.pack(side="top", fill="both", expand=True)
        self.fonts = theme.resolve_fonts(self._families(), sys.platform)

    def _families(self) -> list[str]:
        from tkinter import font

        return list(font.families(self.root))

    def _style_frame(self) -> None:
        hwnd = win32.frame_hwnd(self.root)  # 6
        if hwnd:
            win32.apply_dark_frame(hwnd, self.palette)  # 7
            win32.enable_dark_menus()  # 8
            outer = round(OUTER_MAX * self.S)
            fitted = win32.fit_outer_size(self.root, hwnd, outer, outer)  # 9
            win32.refresh_frame(hwnd)  # 10
            self.root.update_idletasks()
            log.debug("outer frame size: %s, client: %s", win32.outer_size(hwnd), fitted)

    def _relayout(self) -> Layout:
        self.root.update_idletasks()
        return compute_layout(self.root.winfo_width(), self.root.winfo_height(), self.S)

    def _set_icon(self) -> None:
        try:
            if sys.platform == "win32":
                self.root.iconbitmap(default=str(asset_path("tacet.ico")))
            else:
                self._icon = tk.PhotoImage(file=str(asset_path("tacet.png")))
                self.root.iconphoto(True, self._icon)
        except (tk.TclError, OSError) as exc:
            log.debug("icon not set: %r", exc)

    def _start_log(self) -> None:
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            logging.basicConfig(
                filename=self.data_dir / "tacet.log",
                level=logging.DEBUG,
                format="%(asctime)s %(name)s %(message)s",
            )
        except OSError:
            pass

    # -- pause, quiet key, focus -------------------------------------------------------

    def _bind(self) -> None:
        r = self.root
        r.bind("<FocusOut>", self._on_focus_out)
        for key in QUIET_KEYS:
            r.bind(f"<KeyPress-{key}>", self._on_quiet_key)
        r.bind("<KeyPress>", self._on_key, add="+")

    def pause_card_size(self) -> tuple[int, int]:
        return self.layout.canvas.w, self.layout.canvas.h

    def pause(self) -> None:
        if self.paused:
            return
        self.paused = True
        self._pause_screen = PauseScreen(
            self.canvas, self.palette, (self.fonts.mono.family, self.fonts.mono.size),
            self.pause_card_size(),
        )  # fmt: skip
        self._pause_screen.enter(self)
        self.canvas.update_idletasks()

    def resume(self) -> None:
        if not self.paused:
            return
        self.paused = False
        self._pause_screen.exit()

    def quiet(self) -> None:
        """Quiet key: draw the pause card first, then minimize."""
        self.pause()
        self.root.update_idletasks()
        self.root.iconify()

    def set_always_on_top(self, on: bool) -> None:
        self.settings.always_on_top = on
        self.root.attributes("-topmost", on)
        settings_mod.save(self.settings, self.data_dir)

    def _on_quiet_key(self, event: tk.Event) -> str:
        self.quiet()
        return "break"

    def _on_key(self, event: tk.Event) -> None:
        # Any key resumes from the pause card. Restoring a minimized window does not, so the
        # game stays paused until a key is pressed. (Quiet keys have their own, more
        # specific binding and never reach this one.)
        if self.paused:
            self.resume()

    def _on_focus_out(self, event: tk.Event) -> None:
        if event.widget is not self.root or self._focus_job is not None:
            return
        # FocusOut also fires when focus moves into our own popup menus: check 60 ms later.
        self._focus_job = self.root.after(FOCUS_CHECK_MS, self._check_deactivated)

    def _check_deactivated(self) -> None:
        self._focus_job = None
        try:
            lost = self.root.focus_displayof() is None
        except tk.TclError, KeyError:
            lost = True
        if lost and self.settings.auto_pause and self.pauses_on_focus_loss():
            self.pause()

    # -- run -------------------------------------------------------------------------

    def run(self) -> int:
        self.root.mainloop()
        return 0


def run(opts: Any) -> int:
    return App(opts).run()
