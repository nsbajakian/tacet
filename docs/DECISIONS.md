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

## ADR-002: Standard library only at runtime

**Context.** A small, easy-to-run game. numpy would speed up the math, but at this scale
(≤ 10 models, ≤ 300 lines per frame) pure Python is fast enough.

**Decision.** No runtime dependencies. Dev-only: `pytest`, `ruff`, `pyinstaller`.

**Consequences.** The 3D math is hand-written and must stay lean. Measure in M1.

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
