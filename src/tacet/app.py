"""The App: Tk root, startup order, scale factor, layout, loop, pause and quiet features.

Startup follows WINDOWS_INTEGRATION §1 so the first visible frame is already dark.
"""

import atexit
import logging
import sys
import time
import tkinter as tk
import traceback
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from tkinter import font as tkfont
from typing import Any

from tacet import __version__, theme, win32
from tacet import settings as settings_mod
from tacet.balance import BalanceError, load_balance, override_dir
from tacet.framestats import FrameStats
from tacet.input import Action, Input, build_key_map
from tacet.layout import CLIENT_H, CLIENT_W, Layout, compute_layout
from tacet.messages import Messages
from tacet.render.pool import Pools
from tacet.screens.base import ScreenManager
from tacet.screens.error import ErrorScreen
from tacet.screens.flight import FlightScreen
from tacet.screens.pause import PauseScreen
from tacet.screens.title import TitleScreen
from tacet.screens.viewer import BenchScreen, ViewerScreen
from tacet.ui.menubar import MenuStrip

log = logging.getLogger(__name__)

TICK = 1 / 30
FOCUS_CHECK_MS = 60
OUTER_MAX = 400  # outer window limit at S = 1 (W3)
REPORT_EVERY = 5.0  # seconds between debug-log frame reports
CTRL = 0x4  # Tk event.state bit for Control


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


def make_font(root: tk.Misc, spec: theme.FontSpec) -> tkfont.Font:
    """A Tk font for a resolved spec; `Tk*Font` fallbacks keep their named-font size."""
    if spec.family.startswith("Tk"):
        return tkfont.nametofont(spec.family, root=root).copy()
    return tkfont.Font(root=root, family=spec.family, size=spec.size)


class App:
    def __init__(self, opts: Any):
        self.opts = opts
        self.debug: bool = bool(getattr(opts, "debug", False))
        self.data_dir = settings_mod.data_dir(getattr(opts, "data_dir", None))
        self.settings = settings_mod.load(self.data_dir)
        # A bad balance file stops startup with a specific error (BALANCE_CONFIG §2).
        self.balance = load_balance(
            override_dir(self.data_dir, getattr(opts, "balance", None)), debug=self.debug
        )
        self.palette = theme.PALETTE
        self.msgs = Messages()
        self.input = Input(
            build_key_map(self.settings.keys, invert_pitch=self.settings.invert_pitch)
        )
        self.stats = FrameStats()
        self.paused = False
        self.menu_open = False  # set by the menu strip; the sim waits while a menu is up
        self.failed = False
        self.closed = False
        self.context_text = ""  # status line text when there is no message
        self.bench_report = ""  # set by the bench screen; printed when the loop ends
        self.docked = False  # Save is enabled only while docked
        self.commands: dict[str, Callable[[], None] | None] = {
            "new": None,  # M4.x
            "continue": None,
            "save": None,
            "quit": self.quit,
            "controls": None,  # M6.4
            "about": self.about,
        }
        self._focus_job: str | None = None
        self._frame_job: str | None = None
        self._acc = 0.0
        self._last = time.perf_counter()
        self._next_report = self._last + REPORT_EVERY
        self._error_screen: ErrorScreen | None = None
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
        self.pools = Pools(self.canvas)
        self.screens = ScreenManager(self)
        if getattr(opts, "bench", False):
            self.screens.push(BenchScreen())
        elif getattr(opts, "flight", False):
            self.screens.push(FlightScreen(getattr(opts, "seed", None)))
        elif getattr(opts, "viewer", False):
            self.screens.push(ViewerScreen())
        else:
            self.screens.push(TitleScreen())
        self._bind()
        root.attributes("-alpha", 1.0)  # 11
        self._timer_fine = False
        self._fine_timer(True)
        self._last = time.perf_counter()
        self._frame_job = root.after(1, self._frame)

    # -- construction ----------------------------------------------------------------

    def _build(self) -> None:
        root, p, s = self.root, self.palette, self.S
        root.configure(bg=p.bg)
        w, h = round(CLIENT_W * s), round(CLIENT_H * s)
        root.geometry(f"{w}x{h}")
        root.resizable(False, False)
        fonts = theme.resolve_fonts(tkfont.families(root), sys.platform)
        self.font_menu = make_font(root, fonts.menu)
        self.font_mono = make_font(root, fonts.mono)
        self.font_wordmark = make_font(root, fonts.wordmark)
        # Layouts use measured sizes, not assumed pixels (UI_STYLE §3).
        self.char_w = self.font_mono.measure("M")
        self.line_h = self.font_mono.metrics("linespace")
        self.wordmark_w = self.font_wordmark.measure("M")
        self.menu = MenuStrip(root, self)
        self.menu.pack(side="top", fill="x")
        self.canvas = tk.Canvas(root, bg=p.bg, bd=0, highlightthickness=0)
        self.canvas.pack(side="top", fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", self.quit)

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

    def _bind(self) -> None:
        r = self.root
        r.bind("<KeyPress>", self._on_key_press, add="+")
        r.bind("<KeyRelease>", lambda e: self.input.key_release(e.keysym), add="+")
        r.bind("<FocusOut>", self._on_focus_out, add="+")

    # -- settings and commands -----------------------------------------------------------

    def set_setting(self, name: str, value: bool) -> None:
        """Change a boolean setting, apply it and save (View menu toggles)."""
        setattr(self.settings, name, value)
        if name == "always_on_top":
            self.root.attributes("-topmost", value)
        settings_mod.save(self.settings, self.data_dir)

    def set_always_on_top(self, on: bool) -> None:
        self.set_setting("always_on_top", on)
        self.menu.sync_settings()

    def can_save(self) -> bool:
        return self.docked

    def about(self) -> None:
        self.msgs.post(f"Tacet {__version__}", ttl=4.0)

    def quit(self) -> None:
        if self.closed:
            return
        self.closed = True
        for job in (self._frame_job, self._focus_job):
            if job:
                self.root.after_cancel(job)
        self._frame_job = self._focus_job = None
        self._fine_timer(False)
        settings_mod.save(self.settings, self.data_dir)
        self.root.destroy()

    def _fine_timer(self, on: bool) -> None:
        """1 ms system timer while running, so `after(33)` isn't rounded up to 47 ms
        (WINDOWS_INTEGRATION §6, ADR-012). Released while paused and at exit."""
        if on == self._timer_fine:
            return
        if on:
            self._timer_fine = win32.timer_period(True)
            if self._timer_fine:  # paired release even if the window never closes cleanly
                atexit.register(win32.timer_period, False)
        else:
            atexit.unregister(win32.timer_period)
            win32.timer_period(False)
            self._timer_fine = False

    # -- pause, quiet key, focus -------------------------------------------------------------

    def pause(self) -> None:
        if self.paused:
            return
        self.paused = True
        self._fine_timer(False)
        self.input.clear()
        self.screens.push(PauseScreen())
        # Hide pooled items now so the card (and any preview of it) is blank.
        self.pools.begin()
        self.pools.end()
        self.canvas.update_idletasks()

    def resume(self) -> None:
        if not self.paused:
            return
        self.paused = False
        self._fine_timer(True)
        self.screens.pop()
        self._acc = 0.0
        self._last = time.perf_counter()

    def quiet(self) -> None:
        """Quiet key: draw the pause card first, then minimize."""
        self.pause()
        self.root.update_idletasks()
        self.root.iconify()

    def _on_focus_out(self, event: tk.Event) -> None:
        if event.widget is not self.root:
            return
        self.input.clear()
        if self._focus_job is None:
            # FocusOut also fires when focus moves into our own popup menu: check 60 ms later.
            self._focus_job = self.root.after(FOCUS_CHECK_MS, self._check_deactivated)

    def _check_deactivated(self) -> None:
        self._focus_job = None
        try:
            lost = self.root.focus_displayof() is None
        except tk.TclError, KeyError:
            lost = True
        if lost and self.menu_open:
            self.menu.close()  # menus are not modal: close them when the app loses focus
        if (
            lost
            and not self.paused
            and not self.menu_open
            and self.settings.auto_pause
            and self.screens.top.paused_by_focus
        ):
            self.pause()

    # -- input and the loop --------------------------------------------------------------------

    def _on_key_press(self, event: tk.Event) -> None:
        if self.menu.current and self.menu.handle_key(event.keysym):
            return  # used by the open menu
        self.input.key_press(event.keysym, ctrl=bool(event.state & CTRL))

    def _dispatch(self, a: Action) -> None:
        if self._error_screen:
            self._error_screen.on_action(a)
        elif a is Action.QUIT:
            self.quit()
        elif self.paused:
            self.screens.top.on_action(a)  # the pause card handles resume
        elif a is Action.QUIET:
            self.quiet()
        elif a is Action.PAUSE:
            self.pause()
        else:
            self.screens.top.on_action(a)

    def _frame(self) -> None:
        start = time.perf_counter()
        interval = start - self._last
        try:
            self._step(start, interval)
        except Exception:
            if self.closed:
                return
            self._fail(traceback.format_exc())
        if self.closed:
            return
        end = time.perf_counter()
        if not self.failed:
            self.stats.record(interval, end - start)
            self._report(end)
        self._last = start
        delay = max(1, int((start + TICK - time.perf_counter()) * 1000))
        self._frame_job = self.root.after(delay, self._frame)

    def _step(self, now: float, interval: float) -> None:
        for a in self.input.drain_presses():
            self._dispatch(a)
            if self.closed:
                return
        if self.failed:
            return
        top = self.screens.top
        if self.paused or self.menu_open:
            self._acc = 0.0
        else:
            self._acc += min(interval, 0.25)  # clamp after stalls
            self.msgs.update(min(interval, 0.25))
            while self._acc >= TICK:
                top.update(TICK)
                self._acc -= TICK
        self.pools.begin()
        top.draw()
        if not self.paused:
            self._draw_status()
            self._draw_overlay()
        self.pools.end()

    def _draw_status(self) -> None:
        p, s, st = self.palette, self.S, self.layout.status
        m = self.msgs.current()
        if m:
            color = {"info": p.text, "warn": p.warn, "danger": p.danger}[m.level]
            text = m.text
        else:
            color, text = p.dim, self.context_text
        if text:
            self.pools.text.text(
                round(6 * s), (st.y0 + st.y1) / 2, text, color, self.font_mono, "w"
            )

    def _draw_overlay(self) -> None:
        if not (self.debug or self.settings.show_fps):
            return
        s, vp = self.S, self.layout.viewport
        text = f"{self.stats.fps:.0f} fps  {self.stats.work_ms:.1f} ms  L:{self.pools.lines_used()}"
        self.pools.text.text(vp.x1 - round(6 * s), round(4 * s), text, self.palette.dim,
                             self.font_mono, "ne")  # fmt: skip

    def _report(self, now: float) -> None:
        if self.debug and now >= self._next_report:
            self._next_report = now + REPORT_EVERY
            log.debug(
                "frames: %.1f fps, work %.1f ms, p95 interval %.1f ms",
                self.stats.fps, self.stats.work_ms, self.stats.p95_interval_ms(),
            )  # fmt: skip

    def _fail(self, details: str) -> None:
        """An exception in `_frame`: log it and show the error card (ARCHITECTURE §9)."""
        log.error("unhandled exception in frame:\n%s", details)
        self.failed = True
        try:
            self._error_screen = ErrorScreen(details)
            self._error_screen.enter(self)
        except Exception:
            log.exception("error card failed")

    # -- run -------------------------------------------------------------------------------

    def run(self) -> int:
        prof = None
        if getattr(self.opts, "profile", False):
            import cProfile

            prof = cProfile.Profile()
            prof.enable()
        self.root.mainloop()
        if prof:
            prof.disable()
            prof.dump_stats("bench.prof")
        if self.bench_report:
            sys.stdout.write(self.bench_report + "\n")
        return 0


def run(opts: Any) -> int:
    try:
        return App(opts).run()
    except BalanceError as e:
        sys.stderr.write(f"tacet: balance error: {e}\n")
        return 2
