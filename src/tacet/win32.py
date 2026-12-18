"""Win32 calls (DPI, DWM, uxtheme, timers). See docs/WINDOWS_INTEGRATION.md.

Every public function returns ``False`` immediately off Windows, catches OS and attribute
errors, and never raises into the game. Functions that produce a value return it on
success and ``False`` otherwise.
"""

import ctypes
import logging
import sys
from typing import Any

from tacet.theme import Palette, colorref

log = logging.getLogger(__name__)

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19  # before Windows 10 20H1
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWCP_ROUNDSMALL = 3

SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_FRAMECHANGED = 0x1, 0x2, 0x4, 0x20
DPI_AWARENESS_CONTEXT_SYSTEM_AWARE = -2
PROCESS_SYSTEM_DPI_AWARE = 1
UXTHEME_SET_PREFERRED_APP_MODE = 135
UXTHEME_FLUSH_MENU_THEMES = 136
APP_MODE_FORCE_DARK = 2


def _on_windows() -> bool:
    return sys.platform == "win32"


def _fail(what: str, exc: BaseException) -> bool:
    log.debug("win32.%s failed: %r", what, exc)
    return False


def _windll() -> Any:
    return ctypes.windll  # type: ignore[attr-defined]  # only exists on Windows


def _rect_type() -> Any:
    from ctypes import wintypes

    class RECT(ctypes.Structure):
        _fields_ = [
            ("l", wintypes.LONG),
            ("t", wintypes.LONG),
            ("r", wintypes.LONG),
            ("b", wintypes.LONG),
        ]

    return RECT


def enable_dpi_awareness() -> bool:
    """System DPI awareness; call before the Tk root exists."""
    if not _on_windows():
        return False
    try:
        from ctypes import wintypes

        user32 = _windll().user32
        try:
            user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
            user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
            if user32.SetProcessDpiAwarenessContext(
                ctypes.c_void_p(DPI_AWARENESS_CONTEXT_SYSTEM_AWARE)
            ):
                return True
        except AttributeError:
            pass
        return _windll().shcore.SetProcessDpiAwareness(PROCESS_SYSTEM_DPI_AWARE) == 0
    except (OSError, AttributeError, ValueError) as exc:
        return _fail("enable_dpi_awareness", exc)


def frame_hwnd(root: Any) -> int | bool:
    """HWND of the top-level frame window (the wrapper around Tk's client window)."""
    if not _on_windows():
        return False
    try:
        try:
            hwnd = int(root.wm_frame(), 16)
        except ValueError, TypeError:
            hwnd = 0
        if not hwnd:
            hwnd = int(_windll().user32.GetParent(root.winfo_id()))
        return hwnd or False
    except Exception as exc:  # OSError, AttributeError, tkinter.TclError ...
        return _fail("frame_hwnd", exc)


def _set_attr(hwnd: int, attr: int, value: int) -> bool:
    from ctypes import wintypes

    v = ctypes.c_int(value)
    hr = _windll().dwmapi.DwmSetWindowAttribute(
        wintypes.HWND(hwnd), wintypes.DWORD(attr), ctypes.byref(v), ctypes.sizeof(v)
    )
    return hr == 0  # S_OK


def apply_dark_frame(hwnd: int, p: Palette) -> bool:
    """Dark title bar. Attributes 33-36 fail on Windows 10 and are ignored."""
    if not _on_windows() or not hwnd:
        return False
    try:
        ok = _set_attr(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1) or _set_attr(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD, 1
        )
        _set_attr(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUNDSMALL)
        _set_attr(hwnd, DWMWA_BORDER_COLOR, colorref(p.surface))
        _set_attr(hwnd, DWMWA_CAPTION_COLOR, colorref(p.bg))
        _set_attr(hwnd, DWMWA_TEXT_COLOR, colorref(p.text))
        return ok
    except (OSError, AttributeError, ValueError) as exc:
        return _fail("apply_dark_frame", exc)


def enable_dark_menus() -> bool:
    """Dark popup chrome through uxtheme ordinals (optional, undocumented)."""
    if not _on_windows():
        return False
    try:
        ux = ctypes.WinDLL("uxtheme")  # type: ignore[attr-defined]
        ux[UXTHEME_SET_PREFERRED_APP_MODE](APP_MODE_FORCE_DARK)
        ux[UXTHEME_FLUSH_MENU_THEMES]()
        return True
    except (OSError, AttributeError) as exc:
        return _fail("enable_dark_menus", exc)


def outer_size(hwnd: int) -> tuple[int, int] | bool:
    """Visible outer window size from DWM extended frame bounds (no invisible borders)."""
    if not _on_windows() or not hwnd:
        return False
    try:
        from ctypes import wintypes

        rect = _rect_type()()
        hr = _windll().dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
            ctypes.byref(rect),
            ctypes.sizeof(rect),
        )
        if hr != 0:
            _windll().user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect))
        return rect.r - rect.l, rect.b - rect.t
    except (OSError, AttributeError, ValueError) as exc:
        return _fail("outer_size", exc)


def fit_outer_size(root: Any, hwnd: int, max_w: int, max_h: int) -> tuple[int, int] | bool:
    """Size the client area so the visible outer frame is at most max_w x max_h.

    Returns the client size it set, or False if it could not measure.
    """
    if not _on_windows() or not hwnd:
        return False
    try:
        outer = outer_size(hwnd)
        if not outer:
            return False
        cw, ch = root.winfo_width(), root.winfo_height()
        extra_w, extra_h = outer[0] - cw, outer[1] - ch
        client = (int(max_w) - extra_w, int(max_h) - extra_h)
        root.geometry(f"{client[0]}x{client[1]}")
        return client
    except Exception as exc:  # OSError, AttributeError, tkinter.TclError ...
        return _fail("fit_outer_size", exc)


def refresh_frame(hwnd: int) -> bool:
    """Repaint the non-client area after changing DWM attributes."""
    if not _on_windows() or not hwnd:
        return False
    try:
        from ctypes import wintypes

        flags = SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_FRAMECHANGED
        return bool(_windll().user32.SetWindowPos(wintypes.HWND(hwnd), None, 0, 0, 0, 0, flags))
    except (OSError, AttributeError, ValueError) as exc:
        return _fail("refresh_frame", exc)


def timer_period(on: bool, ms: int = 1) -> bool:
    """`timeBeginPeriod(ms)` when `on`, else `timeEndPeriod(ms)`. Calls must be paired."""
    if not _on_windows():
        return False
    try:
        winmm = _windll().winmm
        fn = winmm.timeBeginPeriod if on else winmm.timeEndPeriod
        return fn(int(ms)) == 0  # TIMERR_NOERROR
    except (OSError, AttributeError, ValueError) as exc:
        return _fail("timer_period", exc)
