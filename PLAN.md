# Plan: a small, quiet space-trading game (repo `elite`)

A minimal, keyboard-driven, wireframe 3D space trading and combat game in the spirit of
the original 1984 *Elite* (the game *Elite Dangerous* descends from): fly between star
systems, trade, fight, dock. It runs in a 400×400 window on Windows 11, uses dark mode
throughout, and its muted colors sit unobtrusively next to Outlook in dark mode.

**Working title:** *Tacet* (a musical term for "silent"). The repo/folder stays `elite`;
the Python package is `tacet`.

## Document map

| Document | What it covers |
|---|---|
| **PLAN.md** (this file) | Goals, constraints, key decisions, scope summary |
| [ROADMAP.md](ROADMAP.md) | Task-by-task implementation roadmap with acceptance criteria |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Modules, interfaces, game loop, state, data flow, save format |
| [docs/WINDOWS_INTEGRATION.md](docs/WINDOWS_INTEGRATION.md) | DPI, dark title bar, dark menus, window sizing, timers: exact Win32 calls |
| [docs/RENDERING.md](docs/RENDERING.md) | 3D conventions, projection, clipping, hidden lines, Canvas pooling, HUD drawing |
| [docs/GAME_DESIGN.md](docs/GAME_DESIGN.md) | Mechanics and numbers: flight, combat, AI, galaxy, equipment, ranks |
| [docs/ECONOMY.md](docs/ECONOMY.md) | The economy simulation: markets, production chains, trade flows, events, news, price memory |
| [docs/BALANCE_CONFIG.md](docs/BALANCE_CONFIG.md) | Every balance value in editable TOML files; hot reload; debug cheats; headless economy, combat and trade simulators |
| [docs/DEV_WORKFLOW.md](docs/DEV_WORKFLOW.md) | Session plan: model, effort and prompt per session |
| [docs/UI_STYLE.md](docs/UI_STYLE.md) | Palette, typography, pixel layout, every screen, menus, controls |
| [docs/TESTING.md](docs/TESTING.md) | Automated tests, balance tests, Windows manual checklist, performance |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision records (why each choice was made) |
| [CLAUDE.md](CLAUDE.md) | Working conventions for coding sessions in this repo |

## 1. Goals

1. **Small:** the window is at most 400×400 (at 100% display scaling), fixed size.
2. **Quiet:** dark mode everywhere, muted low-contrast palette, no sound, no flashing,
   instant pause-and-hide key.
3. **Complete but minimal:** flight, docking, trading, hyperspace, combat, upgrades and
   saves, with nothing beyond that in v1.
4. **Simple to run:** Python 3.14 plus one small pip package (`platformdirs`).
   `pip install .` then `tacet`, and it runs.

## 2. Constraints and assumptions

| Item | Decision |
|---|---|
| Language | Python 3.14. Any pip package is allowed, but the runtime uses only `platformdirs` ([ADR-002](docs/DECISIONS.md)). Dev-only: `pytest`, `hypothesis`, `ruff`, `pyinstaller` |
| Platform | Windows 11 (22H2+) is the target. Windows 10 works with a plain dark title bar. macOS works for development: Win32 calls become no-ops |
| UI toolkit | tkinter (Tk 8.6 or 9.0); no curses ([ADR-001](docs/DECISIONS.md)) |
| Window | Outer window ≤ 400×400 at 100% scaling (≤ 400·S at scale S), not resizable |
| Input | Keyboard first; mouse only for the menu strip and screen lists |
| Sound | None |
| Originality | Same genre and mechanics as Elite, but everything concrete is original: game name, ship names and designs, station design, star names, galaxy generator, commodities, ranks, government and economy types, dashboard layout. No assets, names, text or algorithms are taken from Elite or its successors |

## 3. Key decisions (details in the linked docs)

- **tkinter Canvas** for all drawing. One canvas holds the 3D viewport, dashboard and
  status line; a separate themed frame above it is the menu strip. Lines are plain 1 px
  GDI lines (Tk on Windows doesn't antialias), which suits the wireframe look.
- **Dark title bar** via `DwmSetWindowAttribute`: immersive dark mode, plus caption,
  text and border colors from the palette on Windows 11. The window starts fully
  transparent and is shown only after it's themed, so there's no white flash.
- **Custom menu strip.** The native Win32 menu bar can't be made dark reliably, so we
  draw our own and use dark-colored `tk.Menu` popups.
- **System DPI awareness.** Tk doesn't handle per-monitor DPI changes, so the process is
  system-DPI-aware and every layout constant is multiplied by one scale factor `S`.
- **Fixed 30 Hz simulation** in a `root.after` loop with a time accumulator.
- **Pure-Python 3D:** small `Vec3`/`Mat3` classes, back-face-based hidden-line removal,
  and pooled Canvas items (move existing lines, never recreate them).
- **Deterministic content:** our own SplitMix64 PRNG generates the galaxy and markets
  from a seed, so tests can pin exact output.
- **JSON saves and settings** in `%APPDATA%\Tacet\`, written atomically.

## 4. Scope summary (v1)

- **Galaxy:** 128 generated systems; each has an economy type, wealth, government, tech
  level and a one-line description.
- **Flight:** arcade pitch/roll/throttle model, a time-skip drive that is disabled near
  other ships, a planet, a sun and an orbital station per system.
- **Docking:** a rotating drum station with a slot. Manual docking, or buy a docking computer.
- **Economy:** a living day-by-day simulation ([ECONOMY.md](docs/ECONOMY.md)). It has
  stock-driven prices, production chains, NPC trade flows tied to the Barges you see
  in flight, events (blights, strikes, epidemics, booms, conflicts), station bulletins
  with delayed news, and remembered prices. Your trades, piracy and relief deliveries
  change it, and the changes persist. 13 original commodities; a 20 t hold that can be
  extended.
- **Hyperspace:** fuel-limited jumps (7 ly max) chosen on a chart.
- **Combat:** lasers with heat, homing missiles and ECM, fore/aft shields fed by an energy
  bank. Five NPC roles: trader, light pirate, heavy pirate, police, bounty hunter.
- **Progression:** credits, equipment, kill-based rank, legal status, bounties.
- **Quiet features:** quiet key, auto-pause when the window loses focus, optional
  always-on-top, reduced motion, no sound.
- **Out of scope for v1:** planet landings, missions, multiple galaxies, sound, mouse
  flight, buying other hulls, multiplayer.

## 5. Milestones (full breakdown in [ROADMAP.md](ROADMAP.md))

| # | Milestone | Outcome |
|---|---|---|
| M0 | Shell | Themed 400×400 window, menu strip, game loop, input, quiet key |
| M1 | Wireframe renderer | Hidden-line 3D models at 30 fps; model viewer |
| M2 | Flight | Flying in a system: planet, sun, station, HUD, radar, time-skip drive |
| M3 | Docking | Rotating station, docking rules, launch, station menu |
| M4 | Galaxy and trade | Generated galaxy, chart, market, hyperspace, saves |
| M5 | Combat | Weapons, missiles, NPC AI, spawns, police, bounties |
| M6 | Progression and polish | Outfitting, ranks, options, help, balance |
| M7 | Packaging | No-console launcher, optional single-file `.exe`, v1.0 |
