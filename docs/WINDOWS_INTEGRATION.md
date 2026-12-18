# Windows integration (`src/tacet/win32.py`)

Everything here uses `ctypes`. Every public function:

- returns `False` immediately when `sys.platform != "win32"`;
- catches `OSError`/`AttributeError`, logs at debug level, and returns `False` on failure;
- never raises into the game.

Functions that return a value (`frame_hwnd`, `outer_size`, `fit_outer_size`) give it on
success and `False` otherwise. `outer_size(hwnd)` returns the visible outer size (DWM
extended frame bounds) and is logged by `--debug` for check W3.

The code below is a sketch for the implementer. Verify each call on Windows 11 using the
checklist in [TESTING.md](TESTING.md) §5.

## 1. Startup order

```text
1. enable_dpi_awareness()                 # before tk.Tk() exists
2. root = tk.Tk(); root.attributes("-alpha", 0.0)
3. S = scale_factor(root)                  # dpi / 96
4. build UI (menu strip, canvas), root.resizable(False, False)
5. root.update_idletasks(); root.update()  # wrapper HWND now exists
6. hwnd = frame_hwnd(root)
7. apply_dark_frame(hwnd, palette)         # DWM attributes
8. enable_dark_menus()                     # optional uxtheme ordinals
9. fit_outer_size(root, hwnd, 400*S, 400*S)
10. refresh_frame(hwnd)                    # SWP_FRAMECHANGED repaint
11. root.attributes("-alpha", 1.0)         # first visible frame is already dark
```

If step 5 isn't enough for `wm_frame()` to return the wrapper on some Tk build, fall back
to `GetParent(root.winfo_id())`. Both return the top-level frame window.

## 2. DPI awareness

```python
import ctypes
from ctypes import wintypes

DPI_AWARENESS_CONTEXT_SYSTEM_AWARE = ctypes.c_void_p(-2)


def enable_dpi_awareness() -> bool:
    user32 = ctypes.windll.user32
    try:
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        if user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_SYSTEM_AWARE):
            return True
    except AttributeError:
        pass
    try:
        return ctypes.windll.shcore.SetProcessDpiAwareness(1) == 0  # PROCESS_SYSTEM_DPI_AWARE
    except AttributeError, OSError:
        return False
```

Scale factor: `S = root.winfo_fpixels("1i") / 96`, snapped to quarter steps (100, 125,
150, 175 %) with a minimum of 1; `--strict-pixels` forces 1. This works on every platform
(Tk on macOS also reports about 96) and reflects the awareness we set. Round layout values with `round(v * S)`. Tk's font
scaling (points → pixels) adjusts automatically once the process is DPI-aware.

## 3. Dark title bar (DWM)

| Attribute | Value | Min. build | Our value |
|---|---|---|---|
| `DWMWA_USE_IMMERSIVE_DARK_MODE` | 20 (19 before Win10 20H1) | 18985 | `TRUE` |
| `DWMWA_WINDOW_CORNER_PREFERENCE` | 33 | 22000 | `DWMWCP_ROUNDSMALL = 3` |
| `DWMWA_BORDER_COLOR` | 34 | 22000 | `colorref(palette.surface)` |
| `DWMWA_CAPTION_COLOR` | 35 | 22000 | `colorref(palette.bg)` |
| `DWMWA_TEXT_COLOR` | 36 | 22000 | `colorref(palette.text)` |

`COLORREF` is `0x00BBGGRR`: `colorref("#6f8fae") == 0x00AE8F6F`.

```python
def _set_attr(hwnd: int, attr: int, value: int) -> bool:
    v = ctypes.c_int(value)
    hr = ctypes.windll.dwmapi.DwmSetWindowAttribute(
        wintypes.HWND(hwnd), wintypes.DWORD(attr), ctypes.byref(v), ctypes.sizeof(v)
    )
    return hr == 0  # S_OK


def apply_dark_frame(hwnd: int, p: Palette) -> bool:
    ok = _set_attr(hwnd, 20, 1) or _set_attr(hwnd, 19, 1)
    _set_attr(hwnd, 33, 3)
    _set_attr(hwnd, 34, colorref(p.surface))
    _set_attr(hwnd, 35, colorref(p.bg))
    _set_attr(hwnd, 36, colorref(p.text))
    return ok
```

Repaint the frame after setting attributes:

```python
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_FRAMECHANGED = 0x1, 0x2, 0x4, 0x20
user32.SetWindowPos(
    hwnd, None, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_FRAMECHANGED
)
```

On Windows 10, attributes 33–36 fail with `E_INVALIDARG`. That's expected and ignored:
the title bar is still dark, just Windows' default dark grey.

## 4. Dark popup menus (optional, undocumented)

uxtheme exports these functions by ordinal only (Windows 10 1903 and later):

| Ordinal | Function | Call |
|---|---|---|
| 135 | `SetPreferredAppMode(mode)` | `mode = 2` (ForceDark) |
| 136 | `FlushMenuThemes()` | after setting the mode |

```python
def enable_dark_menus() -> bool:
    try:
        ux = ctypes.WinDLL("uxtheme")
        ux[135](2)
        ux[136]()
        return True
    except OSError, AttributeError:
        return False
```

This affects only native popup chrome (border and shadow). Since ADR-013 the menu strip
no longer uses native `tk.Menu` popups (Windows drew a thick light frame around them
that this call didn't change, M0.13 W4), so the call only affects any remaining native
chrome. It can be dropped if it ever misbehaves.

## 5. Fitting the outer window to 400×400

`root.geometry("WxH")` sets the client size. The caption and frame add a height and
width that depend on the Windows version and DPI, so measure them instead of hard-coding:

```python
class RECT(ctypes.Structure):
    _fields_ = [
        ("l", wintypes.LONG),
        ("t", wintypes.LONG),
        ("r", wintypes.LONG),
        ("b", wintypes.LONG),
    ]


def fit_outer_size(root, hwnd, max_w: int, max_h: int) -> tuple[int, int]:
    wr = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(wr))
    cw, ch = root.winfo_width(), root.winfo_height()
    extra_w = (wr.r - wr.l) - cw
    extra_h = (wr.b - wr.t) - ch
    client = (max_w - extra_w, max_h - extra_h)
    root.geometry(f"{client[0]}x{client[1]}")
    return client
```

Win11 `GetWindowRect` includes the invisible resize borders, even on a non-resizable
window. To measure only the visible frame, use `DwmGetWindowAttribute(hwnd,
DWMWA_EXTENDED_FRAME_BOUNDS=9, ...)` instead. At 100% the result is about 398×368 of
client area. The layout (UI_STYLE §3) takes the client size as input and gives any
spare height to the viewport.

On non-Windows platforms, use client size `400·S × 368·S`.

## 6. Timer resolution

Tk's `after` on Windows rounds up to the system timer tick (often 15.6 ms), so a 33 ms
request can land at 31 or 47 ms. The fixed-step accumulator keeps the simulation
correct. In M0, measure frame-time jitter with `--debug`:

- If the 95th-percentile frame interval is under 40 ms, do nothing.
- Otherwise, call `winmm.timeBeginPeriod(1)` at startup and `timeEndPeriod(1)` at exit
  (registered with `atexit` and the window's close handler). This raises system power
  use slightly, so call it only while the game isn't paused.

Decided in M0.13: p95 was 48.1 ms, so the 1 ms timer is on while the game runs
(ADR-012).

## 7. Focus and minimize

- **Real deactivation:** `<FocusOut>` also fires when focus moves into our own popup
  menus. On `<FocusOut>`, schedule a check 60 ms later: if `root.focus_displayof()` is
  `None`, the app lost focus, so auto-pause.
- **Quiet key:** draw the neutral pause card first, so the taskbar thumbnail and Alt-Tab
  preview show nothing game-like. Then call `root.update_idletasks()` and `root.iconify()`.
- **Always on top:** `root.attributes("-topmost", True/False)`.

## 8. Icon

Ship `src/tacet/assets/tacet.ico` (16, 20, 24, 32, 48 px; a muted wireframe glyph,
not resembling any other app) and set it with `root.iconbitmap(default=path)`. On
non-Windows platforms, use `iconphoto` with a PNG.

## 9. Launching without a console

- `pyproject.toml` declares `[project.gui-scripts] tacet = "tacet.__main__:main"`. pip
  then creates `tacet.exe` as a windowed launcher.
- Direct run: `pyw -3.14 -m tacet`, or `pythonw -m tacet` inside a venv.
- Optional single-file executable: `pyinstaller --windowed --onefile --icon ... ` (M7).
