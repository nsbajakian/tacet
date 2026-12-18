# Plan: a small, quiet space-trading game (repo `elite`)

A minimal, keyboard-driven, wireframe 3D space trading and combat game in the spirit of
the original 1984 *Elite* (the game *Elite Dangerous* descends from): fly between star
systems, trade, fight, dock. It runs in a 400×400 window on Windows 11, uses dark mode
throughout, and its muted colors sit unobtrusively next to Outlook in dark mode.

**Working title:** *Tacet* (a musical term for "silent"). The repo/folder stays `elite`.

## 1. Assumptions and constraints

| Item | Decision |
|---|---|
| Language | Python 3.14, standard library only (no runtime dependencies) |
| Platform | Windows 11 (22H2+). Development on macOS also works: Win32 calls become no-ops |
| UI toolkit | **tkinter only** (see §2) |
| Window | Outer window ≤ 400×400 including the title bar; fixed size, not resizable |
| Input | Keyboard only; mouse optional for menus |
| Sound | None by default (discreet) |
| Originality | Same genre and mechanics as Elite, but original: own game name, ship designs and names, star and planet names, galaxy generator, commodity list, rank names and dashboard layout. No assets, names or algorithms taken from Elite |

## 2. Toolkit decision: tkinter, not curses

- **tkinter** gives a real Win32 window: exact pixel size, a `Canvas` that draws antialiased
  lines (ideal for wireframe 3D), and an HWND we can pass to DWM for dark title bars and
  custom caption colors.
- **curses** needs the third-party `windows-curses` package, runs inside a console whose
  size, font and title bar belong to Windows Terminal, and character cells make wireframe
  3D look poor. Dropped.

## 3. Windows integration (`win32.py`, via `ctypes`)

All functions check `sys.platform == "win32"` and do nothing elsewhere.

1. **DPI awareness**, before creating `Tk()`:
   `SetProcessDpiAwarenessContext(-4)` (per-monitor v2). Read the DPI with
   `GetDpiForWindow` and scale every layout constant by `dpi / 96` so the window looks
   400×400 at any scaling and is never blurry.
2. **Dark title bar**, after `root.update_idletasks()`:
   - `hwnd = int(root.wm_frame(), 16)` (the outer frame window, not the Tk child).
   - `DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE=20, TRUE)`.
   - Windows 11 only: `DWMWA_CAPTION_COLOR=35`, `DWMWA_TEXT_COLOR=36`,
     `DWMWA_BORDER_COLOR=34` set to the palette (§4) so the caption blends with the window body.
   - `DWMWA_WINDOW_CORNER_PREFERENCE=33` set to `DWMWCP_ROUNDSMALL` to match Outlook.
   - Force a frame repaint with `SetWindowPos(..., SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER)`.
3. **Menus.** The native Win32 menu bar that `tk.Menu` creates cannot reliably be made
   dark: the strip stays light. So:
   - Don't attach a native menubar. Draw a **custom 20 px menu strip** (a `Frame` with
     `Label`s styled from the palette) at the top of the client area.
   - Drop-downs are `tk.Menu` popups (`tk_popup`) with explicit dark `bg`, `fg`,
     `activebackground` and `activeforeground`. Optionally call the undocumented uxtheme
     `SetPreferredAppMode(ForceDark)` (ordinal 135) plus `FlushMenuThemes` (ordinal 136)
     for dark popup borders. Guard these with try/except, since they aren't public API.
4. **ttk widgets** (market lists, scrollbars): a custom style based on the `clam` theme
   with palette colors. The native `vista` theme ignores dark colors.
5. **Icon:** a small generic `.ico` (a muted wireframe glyph), set with `iconbitmap`.
   It should not imitate any other app's branding.

## 4. Visual design

Muted, low-contrast, close to Outlook's dark-mode neutrals. Nothing saturated, nothing bright.

| Token | Hex | Use |
|---|---|---|
| `bg` | `#1f1f1f` | Window and viewport background, title bar caption |
| `surface` | `#262626` | Menu strip, dashboard panel |
| `line` | `#363636` | Dividers, scanner grid, inactive borders |
| `dim` | `#5c6168` | Distant or hidden-side wires, stars, secondary text |
| `wire` | `#8b9098` | Primary wireframe and HUD strokes |
| `text` | `#c4c4c4` | Main text, title bar text |
| `accent` | `#6f8fae` | Selection, player-related highlights (muted steel blue) |
| `ok` | `#7d977d` | Docking OK, full shields (sage) |
| `warn` | `#ad9a68` | Low fuel, mass lock, cargo full (dull amber) |
| `danger` | `#a66a62` | Hostiles, low energy, missile lock (dusty rust) |

- **Fonts:** Segoe UI 9 for menus; Cascadia Mono 9 for the HUD and tables, falling back to
  Consolas.
- **No flashing.** Alerts change a color or show a single static glyph. Explosions are
  brief expanding dim line segments.
- **Layout** at 100% scaling (title bar ≈ 32 px, so the client area is ≈ 400×368):

```
┌────────────────────────────────────────┐  title bar (dark, caption #1f1f1f)
│ Game  View  Help            12:04  ◦   │  20 px  custom menu strip
├────────────────────────────────────────┤
│                                        │
│          3D wireframe viewport         │  240 px
│                                        │
├────────────────────────────────────────┤
│ SPD ▮▮▮▯   ╭──── scanner ────╮  FUEL 6.2│
│ SHD ▮▮▯▯   │    (ellipse)    │  CR 1204 │  100 px dashboard
│ ENG ▮▮▮▮   ╰─────────────────╯  ⌖ 2 msl │
├────────────────────────────────────────┤
│ status / message line                  │  8 px padding + 1 text line
└────────────────────────────────────────┘
```

## 5. Architecture

```
elite/
  PLAN.md  README.md  pyproject.toml  .gitignore
  src/tacet/
    __main__.py          # python -m tacet
    app.py               # Tk root, screen manager, fixed-step loop via root.after
    win32.py             # DPI, DWM dark title bar, uxtheme menus (no-op off Windows)
    theme.py             # palette, fonts, ttk style
    input.py             # held-key set from KeyPress/KeyRelease, action bindings
    ui/
      menubar.py         # custom dark menu strip and popups
      hud.py             # dashboard: scanner, bars, readouts
      widgets.py         # small themed table/list helpers
    render/
      math3d.py          # Vec3, Mat3 (dataclass slots), rotations, orthonormalize
      camera.py          # projection, near-plane clipping, viewport clipping
      wire.py            # model → line list, back-face culling, Canvas item pool
      models.py          # original ship/station meshes (vertices, edges, faces)
    sim/
      entity.py          # position, orientation, velocity, role
      flight.py          # pitch/roll/speed model (arcade, not Newtonian)
      ai.py              # trader/pirate/police behaviors
      combat.py          # lasers, missiles, shields/energy, damage
      docking.py         # rotating station, slot alignment test
    world/
      galaxy.py          # seeded procedural systems: name, position, economy, tech, government
      economy.py         # commodities, price formula, market fluctuation
      player.py          # credits, cargo, equipment, legal status, rank
      save.py            # JSON saves in %APPDATA%\Tacet\
    screens/
      flight.py  station.py  market.py  outfit.py  chart.py  status.py  options.py
  tests/
    test_math3d.py  test_galaxy.py  test_economy.py  test_save.py
```

**Key technical choices**

- **Loop:** fixed 30 Hz simulation step with an accumulator driven by
  `time.perf_counter()`, scheduled with `root.after`. Rendering runs once per tick.
- **Rendering:** a pure-Python vector and matrix library; no numpy. Per frame, transform
  each visible model, cull back faces, and draw an edge only if one of its adjacent faces
  is visible. That gives cheap hidden-line removal, which suits the wireframe look.
  Canvas line items come from a **pool** and are updated with `canvas.coords()` rather
  than deleted and recreated, which avoids churn. Budget: ≤ 300 lines per frame.
- **Input:** a set of held keys. Windows auto-repeat sends repeated KeyPress events
  without releases, so a set handles it correctly.
- **Determinism:** the galaxy comes from a fixed seed through our own generator
  (`random.Random(hash((seed, index)))` and syllable tables we write ourselves).
  Tests pin the output.
- **Python 3.14:** use deferred annotations (no `from __future__ import annotations`),
  `dataclass(slots=True)`, and `match` for screen and state dispatch. No free-threading
  needed.

## 6. Gameplay scope (minimal but complete)

- **Galaxy:** about 128 systems on a 2D chart. Each has an economy (agricultural to
  industrial), a tech level, a government type (affects pirate and police density) and a
  short generated description.
- **Trading:** about 12 original commodities. Price = base + economy modifier + small
  random drift. Cargo hold capacity limits purchases. Some goods are illegal.
- **Travel:** a fuel-limited hyperspace jump to a system in range; arrival near the
  planet; fly to the station. A time-skip drive works when no ships are nearby
  ("mass lock").
- **Docking:** the station rotates. Match its roll, aim at the slot and stay under a
  speed limit. A docking computer can be bought to do it automatically.
- **Combat:** forward laser with heat, missiles with lock-on, front and rear shields
  feeding from an energy bank. NPC roles: trader, pirate, police, bounty hunter.
- **Progression:** bounties and trade profit → credits → equipment (bigger hold, better
  laser, fuel scoop, ECM, docking computer). Combat rank by kill count, with our own rank
  names. Legal status: clean, offender, fugitive.
- **Out of scope (v1):** planet landings, missions, multiple galaxies, sound, mouse
  flight, ship purchase beyond one hull.

## 7. Controls (defaults, rebindable later)

| Key | Action |
|---|---|
| ↑ / ↓ | Pitch |
| ← / → | Roll |
| W / S | Speed up / down |
| Space | Fire laser |
| T / M / E | Target missile / launch missile / ECM |
| J | Time-skip drive |
| H | Hyperspace to selected system |
| C | Docking computer |
| F1–F4 | Front view / chart / market / status |
| P | Pause |
| `` ` `` (backtick) | **Quiet key:** pause instantly and minimize |

## 8. Discretion features

- No sound. No flashing. Static, low-contrast alerts.
- **Quiet key** pauses the game and minimizes it. When restored, it stays paused until a
  key is pressed.
- Auto-pause when the window loses focus (`<FocusOut>`), on by default.
- Optional "always on top" and "reduced motion" (no starfield streaks) in View options.
- Window title is just the game name. Taskbar icon is a generic, muted glyph.

## 9. Milestones

| # | Milestone | Done when |
|---|---|---|
| M0 | **Shell** | 400×400 window on Win 11 with dark caption in palette colors, custom menu strip with dark popups, DPI-correct at 100/125/150%, quiet key and auto-pause work. Runs (without DWM effects) on macOS |
| M1 | **Wireframe renderer** | A rotating original ship model in the viewport at 30 fps with hidden-line removal and correct clipping. `math3d` unit tests pass |
| M2 | **Flight** | Pitch/roll/speed, starfield, planet and sun drawn as circles, a station; the scanner shows relative positions |
| M3 | **Docking** | Rotating station, alignment check, crash vs. dock outcome, station screen |
| M4 | **Galaxy and trade** | Generated galaxy with chart screens, market buy/sell, fuel, hyperspace; deterministic generator tests |
| M5 | **Combat** | NPCs with roles and AI, lasers, missiles, shields/energy, bounties, legal status |
| M6 | **Progression and saves** | Outfitting, ranks, save/load to `%APPDATA%`, options screen |
| M7 | **Packaging** | `pyw -3.14 -m tacet` launches with no console. Optional single-file `.exe` via PyInstaller (dev-only dependency). README with install and controls |

## 10. Testing

- `pytest` for pure logic: math, clipping, galaxy determinism, prices, save round-trip.
  No Tk needed.
- `ruff` for lint and format (dev dependencies only).
- Manual check on Windows 11 per milestone: title bar color, menu popups, DPI scaling at
  100/125/150%, side by side with Outlook in dark mode.
- Performance check: a frame-time readout (debug toggle) with ≥ 30 fps and ≤ 300 lines on
  a modest laptop.

## 11. Risks

| Risk | Mitigation |
|---|---|
| `DWMWA_CAPTION_COLOR` etc. need Windows 11 (build 22000+) | Fall back to `IMMERSIVE_DARK_MODE` alone; ignore failure HRESULTs |
| Undocumented uxtheme ordinals change | Optional, wrapped in try/except; the custom menu strip doesn't depend on them |
| Canvas speed with many lines | Item pooling, line budget, cull off-screen objects early |
| Tk version in the 3.14 installer (8.6 vs 9.0) | Use only APIs common to both; log `tkinter.TkVersion` at startup |
| Window size at high DPI | Scale all constants from one `S = dpi/96` factor; test at 150% |
