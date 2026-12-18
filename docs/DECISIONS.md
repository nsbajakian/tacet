# Architecture decision records

Each record: the context, the decision, and its consequences. Add a new record rather
than editing an accepted one; mark superseded ones.

---

## ADR-001: tkinter, not curses

**Context.** The brief allowed curses and/or tkinter. On Windows, curses needs the
third-party `windows-curses` package and runs inside a console (Windows Terminal or
conhost). The terminal owns the window size, font and title bar, and a character grid
renders wireframe 3D badly.

**Decision.** Use tkinter only.

**Consequences.** We get exact pixel sizing, a vector Canvas, and an HWND for DWM
theming. No terminal fallback mode.

---

## ADR-002: Minimal runtime dependencies (pip packages allowed)

**Context.** Any pip-installable package may be used. Each dependency still costs
install steps, startup time and packaging size, so a package is added only where it
clearly beats a few lines of our own code.

**Decision.**

- **Runtime:** `platformdirs` only, for the correct per-OS save and settings folders.
- **Dev:** `pytest`, `hypothesis` (property tests for math and clipping), `ruff`,
  `pyinstaller` (M7).
- **Considered and not adopted:**
  - `numpy`: slower than plain Python for single 3-vectors, and the frame budget is
    small (≤ 10 models, ≤ 300 lines). It stays the first fallback if the M1 bench misses
    its budget.
  - `pywinstyles` and `darkdetect`: the window-styling calls are about 60 lines of
    `ctypes`, and owning them gives full control over call order and caption colors.
    `pywinstyles` stays a fallback if the `ctypes` route proves unreliable.
  - `customtkinter` and `sv-ttk`: everything is drawn on the Canvas (ADR-010), so a
    widget theme adds weight without benefit.
  - `pygame` / SDL: we'd lose tkinter's simple native window and gain nothing a
    wireframe game needs.

**Consequences.** The 3D math is hand-written and must stay lean; measure it in M1.
Adding any other runtime dependency needs a new ADR.

---

## ADR-003: Custom menu strip instead of a native menu bar

**Context.** `root.config(menu=...)` creates a Win32 menu bar. Windows draws its strip in
the light theme; making it dark needs undocumented owner-draw hooks (`WM_UAHDRAWMENU`)
that we can't install from Tk.

**Decision.** Draw a 20 px menu strip from themed Tk widgets. Its drop-downs are
`tk.Menu` popups with explicit dark colors. Optionally, the undocumented uxtheme ordinals
switch popup chrome to dark; failure is harmless.

**Consequences.** We handle menu hover, click and Alt-key behavior ourselves (see
UI_STYLE §6).

---

## ADR-004: System DPI awareness with one scale factor

**Context.** A DPI-unaware Tk app on a 125–150% display is bitmap-stretched and blurry.
Per-monitor-v2 awareness would be sharpest, but Tk 8.6 doesn't handle `WM_DPICHANGED`,
so moving between monitors would leave the window the wrong size.

**Decision.** At startup, call `SetProcessDpiAwarenessContext(SYSTEM_AWARE)` (falling
back to `SetProcessDpiAwareness(1)`). Compute `S = system_dpi / 96` and multiply all
pixel constants by `S`. "At most 400×400" means 400 logical px; an optional `--strict-pixels`
flag forces `S = 1`.

**Consequences.** Sharp on the primary monitor. On a secondary monitor with a different
DPI, Windows scales the window (slightly soft, but the right size).

---

## ADR-005: World coordinates, fixed 30 Hz simulation step

**Context.** One common approach for this genre keeps the player at the origin and
moves the universe around them. Doubles make plain world coordinates precise enough for
our distances (< 10⁶ units).

**Decision.** All entities live in world coordinates; the camera is the player ship.
Simulation runs at a fixed 1/30 s step using an accumulator. Rendering runs once per
`after` callback.

**Consequences.** Physics stays deterministic per tick, so it's testable. Windows timer
granularity (≈15.6 ms) causes jitter; the accumulator absorbs it, and M0 measures
whether `timeBeginPeriod(1)` is needed (WINDOWS_INTEGRATION §6).

---

## ADR-006: Own PRNG (SplitMix64) for generated content

**Context.** Python's `random` module has changed its algorithms for some methods
across versions, and `hash()` of `str` is randomized per process.

**Decision.** `tacet.world.rng.SplitMix64` (about 20 lines) generates galaxy and market
values. `random` is used only for cosmetic effects such as debris and stars.

**Consequences.** The same seed always produces the same galaxy on every Python version.
Tests pin known output.

---

## ADR-007: Original content in a familiar genre

**Context.** The game is inspired by the 1984 original *Elite*, but it must not be a
recreation of it.

**Decision.** Keep the genre mechanics (wireframe 3D, trading, docking, hyperspace,
bounty combat) and make everything concrete our own: names, ships, station shape,
dashboard layout, rank names, government and economy types, commodities, generator
algorithm and text.

**Consequences.** Contributors must not copy names, tables, meshes or algorithms from
Elite, Oolite or other derivatives. CLAUDE.md repeats this rule.

---

## ADR-008: Hidden lines by back-face classification

**Context.** True hidden-line removal is expensive. All our meshes are convex.

**Decision.** Draw an edge if at least one of its two adjacent faces faces the camera.

**Consequences.** Exact for convex meshes. Meshes must be closed and convex, and tests
enforce this (TESTING §2).

---

## ADR-009: JSON saves with a schema version

**Decision.** Saves and settings are JSON files containing `"schema": N`. They're written
to a temp file, then swapped in with `os.replace` (atomic). Loaders upgrade older schemas
step by step.

**Consequences.** Saves are human-readable and diffable, and crash-safe.

---

## ADR-010: One canvas for viewport, dashboard and status

**Context.** Several widgets would each need theming and would add overhead to the
geometry manager.

**Decision.** One `Canvas` below the menu strip, split into regions by coordinates.
Docked screens such as the market also draw on this canvas, using pooled text and
line items.

**Consequences.** One drawing path for everything. Lists and tables are canvas-drawn,
so there are no ttk Treeview theming issues.

---

## ADR-011: All balance values in TOML, with typed schemas in code

**Context.** The user wants to tune and test balance by hand without editing code, and
not only for the economy.

**Decision.** Every balance value lives in per-domain TOML files
(`src/tacet/data/balance/`). Users override any subset in
`%APPDATA%\Tacet\balance\` or in a `--balance DIR` scenario folder. Structure, types
and ranges are defined once as frozen dataclasses in `tacet/balance/schema/`. The loaded
`Balance` is passed into systems explicitly, never read from a global. Values are read
with `tomllib` (standard library).

**Consequences.**

- Balance changes need no code edits, and tests run any scenario in isolation.
- Each balance value is declared in two places: schema and default TOML. A test keeps
  the defaults in sync with the design tables.
- Hot reload has to define when each domain takes effect (BALANCE_CONFIG §3).

---

## ADR-012: 1 ms system timer while the game runs

**Context.** The M0.13 Windows pass (Windows 11, 100% scaling) measured 22.2 fps with
a 95th-percentile frame interval of 48.1 ms and 0.1 ms of work per frame. Tk's `after`
is rounded up to the default 15.6 ms system tick, so a 33 ms request lands at about
47 ms. That fails W12 (≥ 29 fps, p95 ≤ 40 ms) and the threshold in WINDOWS_INTEGRATION §6.

**Decision.** Call `winmm.timeBeginPeriod(1)` (via `win32.timer_period`) when the game
starts and whenever it resumes. Call `timeEndPeriod(1)` when it pauses (including the
quiet key and auto-pause) and on exit, with an `atexit` fallback. Calls are always
paired.

**Consequences.** Frame pacing follows the 33 ms tick. Power use rises slightly while
the game is running, and not at all while it is paused or minimized behind the pause
card. No-op off Windows. Re-measured at 100%: 30.1 fps, p95 33.9 ms (W12 passes).

---

## ADR-013: Self-drawn popup menus instead of `tk.Menu`

**Context.** In the M0.13 Windows pass (W4), the `tk.Menu` popups had dark items but a
thick light frame drawn by Windows. Neither the `tk.Menu` options nor the uxtheme
dark-mode call (WINDOWS_INTEGRATION §4) changed it. This is a personal app, so native
menu accessibility (screen readers) is not a requirement.

**Decision.** `ui/popup.py` draws each dropdown itself: a borderless `Toplevel`
(`overrideredirect`) holding one `Canvas`, styled after VS Code's dark menus, with
palette colors only. Menus are no longer modal. `app.menu_open` pauses the sim while one
is up, the app passes key presses to the open menu first, and a click outside, a
window move or a focus loss closes it. The `PopupMenu` API keeps the `tk.Menu` methods
the strip used (`add_command`, `add_checkbutton`, `add_separator`, `entryconfigure`,
`invoke`, …).

**Consequences.** The menus look the same on every platform and are covered by
headless-display Tk tests. We lose native menu behavior: no drop shadow, no
screen-reader support, and no automatic repositioning at the screen edge.
Keyboard navigation (↑/↓, ←/→, Enter, Esc, Alt) is implemented by us.
