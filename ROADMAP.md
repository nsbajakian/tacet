# Implementation roadmap

Eight milestones, each ending in something playable or visible. Task IDs (`M2.4`) are
used in branch names, commits and checklists.

**Sizes:** **S** ≤ 2 h · **M** about half a day · **L** 1–2 days. The total is roughly
25–30 working days for one developer.

**Definition of done (every task):** code + tests written; balance values only in the balance TOML files (BALANCE_CONFIG); `pytest` and `ruff` clean; any
doc whose numbers or behavior changed is updated; for UI tasks, checked on Windows 11 or
flagged "needs Windows check" in the milestone checklist.

## Overview and dependencies

```
M0 Shell ──▶ M1 Renderer ──▶ M2 Flight ──▶ M3 Docking ──┐
   │                                                    ├──▶ M5 Combat ──▶ M6 Polish ──▶ M7 Release
   └──────▶ M4a Galaxy/economy (pure logic) ──▶ M4b Trade UI + hyperspace + saves ──┘
```

- **Track A** (window, render, sim) and **Track B** (`world/`: galaxy, economy, player,
  save) can run in parallel after M0.1. Track B is pure Python with no Tk.
- M4b needs M3 (docking/station screens) and M4a.
- M5 needs M2 (flight) and M4b (commander, legal, credits).

---

## M0: Shell (≈ 3 days)

**Goal:** a themed 400×400 window with a menu strip, loop, input and quiet key. Empty
but correct on Windows 11.

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M0.1 | Scaffold: `pyproject.toml` (`requires-python >= 3.14`, runtime dependency `platformdirs`, gui-script `tacet`, `dev` group: pytest, hypothesis, ruff), `src/` layout, ruff and pytest config, `__main__` with argparse (`--version`, `--debug`, `--seed`, `--data-dir`, `--strict-pixels`) | S | `pyproject.toml`, `src/tacet/__init__.py`, `__main__.py` | `pip install -e . --group dev` works; `python -m tacet --version` prints; `pytest` and `ruff` run clean |
| M0.2 | Theme: `Palette` dataclass, `colorref()`, font resolution, menu colors | S | `theme.py`, `tests/test_theme.py` | Contrast and saturation tests pass; `colorref("#6f8fae") == 0xAE8F6F` |
| M0.3 | Style-rule test (no hex outside theme, layering rules, no print) | S | `tests/test_style_rules.py` | Fails on a planted violation, passes otherwise |
| M0.4 | `win32.py`: DPI awareness, `frame_hwnd`, `apply_dark_frame`, `enable_dark_menus`, `fit_outer_size` (using DWM extended frame bounds), `refresh_frame`, `timer_period` helpers. All no-op off Windows | M | `win32.py` | Import and call all on macOS: no errors, all return `False`. Windows: W1–W3 pass |
| M0.5 | App window: startup order from WINDOWS_INTEGRATION §1 (alpha 0 → theme → alpha 1), fixed size, icon placeholder, scale factor `S`, layout regions computed from the client size | M | `app.py`, `assets/` | W1–W3, W15 (placeholder icon OK) |
| M0.6 | Settings: dataclass, load/save JSON atomically, data-dir resolution via `platformdirs` | S | `settings.py`, `tests/test_save.py` (settings part) | Round trip; corrupt file falls back to defaults |
| M0.7 | Menu strip: labels, hover, popups with dark colors, View toggles bound to settings, Alt-key handling, pause while open | M | `ui/menubar.py` | W4, W5; toggles persist across restarts |
| M0.8 | Canvas pools (lines, ovals, text) with begin/end frame | M | `render/pool.py` | Tk smoke test draws 300 lines for 100 frames; item count stays constant |
| M0.9 | Loop and screen manager: fixed 30 Hz step, accumulator, stack, error card. Title screen placeholder (wordmark + menu list) | M | `app.py`, `screens/base.py`, `screens/title.py` | Title shows; `--debug` overlay shows fps and frame ms; a raised exception shows the error card |
| M0.10 | Input: held set, press queue with repeat filter, action map, focus handling | S | `input.py`, `tests/test_input.py` | Tests pass; W11 (partly; no flight yet) |
| M0.11 | Messages queue and status line | S | `messages.py` | Messages show and expire |
| M0.12 | Quiet features: pause card, quiet key (card → iconify), auto-pause on real deactivation (60 ms check), always-on-top | S | `screens/pause.py`, `app.py` | W6–W8 |
| M0.14 | Balance config framework: `tacet/balance/` loader (defaults + override dir + `--balance DIR`), deep merge, typed dataclass schemas with ranges, cross-reference checks, errors with file/line and suggestions, per-domain fingerprints, hot reload API, `--write-balance-config`; `debug` domain; package data in `pyproject.toml` (BALANCE_CONFIG §1–4) | M | `src/tacet/balance/`, `src/tacet/data/balance/debug.toml`, `tests/test_balance_config.py` | Framework tests pass with a sample domain; a one-key override changes only that key; errors name domain, key, file and line |
| M0.13 | Windows pass: run the checklist, measure timer jitter, decide on `timeBeginPeriod` | S | `docs/checklists/…-M0.md` | W1–W8, W12 recorded; decision noted in DECISIONS.md if timer change is needed |

**Exit demo:** launch on Windows 11 next to Outlook. Dark themed window, menus work,
quiet key hides it, title screen visible.

---

## M1: Wireframe renderer (≈ 3 days)

**Goal:** hidden-line 3D meshes at 30 fps, and a model viewer.

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M1.1 | `Vec3`, `Mat3`: ops, pitch/roll/yaw per RENDERING §1, orthonormalize, to_local/to_world | M | `render/math3d.py`, `tests/test_math3d.py` | All sign and stability tests pass |
| M1.2 | Camera: projection constants from viewport size, rear-view basis, sphere frustum culling, near-plane clip, Liang–Barsky | M | `render/camera.py`, `tests/test_camera.py` | Tests pass, including degenerate cases |
| M1.3 | `Mesh.build`: derive normals, edges and face adjacency, radius; validation | M | `render/mesh.py`, `tests/test_mesh.py` | Canister validates; deliberately broken meshes raise |
| M1.4 | Original meshes: kestrel, moth, hound, barge, warden, harrier, drum (+ slot decal), missile, canister | L | `render/models.py` | All pass mesh tests; reviewed in the viewer; none copies an existing game's design |
| M1.5 | `WireRenderer`: per-entity K-matrix transform, back-face edge selection, clipping, LOD dot, line budget counter | M | `render/wire.py`, `tests/test_wire.py` | Visible-edge tests pass; ≤ 300 lines in the bench scene |
| M1.6 | Model viewer screen (`--viewer`): cycle with ←/→, auto-rotate, distance with W/S, shows line count and frame ms | S | `screens/viewer.py` | All models render correctly from all angles |
| M1.7 | Bench harness (`--bench`, `--profile`) with a static scene (drum + 6 ships) | S | `app.py`, `screens/viewer.py` | Prints stats; p95 ≤ 20 ms on the target laptop |

**Exit demo:** the viewer cycling through all models, smooth and crisp.

---

## M2: Flight (≈ 4 days)

**Goal:** fly around a system with a HUD.

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M2.1 | `Entity`, `ShipClass`; `ships`, `flight` and `system` balance domains (schema + default TOML) | M | `sim/entity.py`, `balance/schema/`, `data/balance/` | Defaults match GAME_DESIGN §3, §4, §7 |
| M2.2 | Flight model: rate ramping, throttle, max values per class, periodic orthonormalize | M | `sim/flight.py`, `tests/test_flight.py` | Ramp and clamp tests |
| M2.3 | `Space` setup for a test system: planet, sun, station (rotating), arrival placement (GAME_DESIGN §3) | M | `sim/space.py` | Positions match the spec for a fixed seed |
| M2.4 | Scenery: stars (streaks, reduced motion), planet outline + equator, sun | M | `render/scenery.py` | Looks right in flight; reduced motion stops streaks |
| M2.5 | Flight screen: camera from player, front/rear view, crosshair, laser-beam placeholder | M | `screens/flight.py` | Fly with W/S pitch, A/D yaw, Q/E roll, ↑/↓ throttle; V toggles rear |
| M2.6 | Dashboard: bars, readouts, flags, radar with stalks and role colors, compass | L | `ui/hud.py`, radar math unit-tested | Radar and compass agree with the viewport in all directions |
| M2.7 | Time-skip drive + mass lock rules + messages | S | `sim/space.py` | Engages and disengages per the rules; tests |
| M2.8 | Collisions: planet (death placeholder message), sun heat, station hull bump | M | `sim/space.py`, `sim/docking.py` (hull part) | Tests for each |

**Exit demo:** arrival → time-skip → slow down near the station → fly around it.

---

## M3: Docking (≈ 2.5 days)

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M3.1 | Station spin, slot frame, safe zone flag; `docking` balance domain | S | `sim/docking.py` | Slot decal rotates with the station |
| M3.2 | `docking.check` → Docked/Scrape/Bump/Crash per GAME_DESIGN §5 | M | `sim/docking.py`, `tests/test_docking.py` | One test per outcome, plus boundary cases |
| M3.3 | Launch: placement, launch effect (and reduced-motion variant) | S | `sim/docking.py`, `render/scenery.py` | Player exits the slot facing out at speed 12 |
| M3.4 | Station hub screen with list navigation (keyboard and mouse), shared `table.py` widget | M | `screens/station.py`, `ui/table.py` | Launch works; other entries stubbed |
| M3.5 | Docking computer autopilot using the shared steering helper (also used by AI in M5) | M | `sim/docking.py`, `sim/ai.py` (steering only) | Docks from 5 test poses within 60 s of sim time |
| M3.6 | Playtest docking difficulty; tune tolerances | S | GAME_DESIGN §5 | Manual check M3 in TESTING §4 |

**Exit demo:** launch, fly a loop, dock manually; then dock with the computer (debug flag).

---

## M4a: Galaxy and economy simulation, pure logic (≈ 5 days, parallel with M1–M3)

The economy spec is [docs/ECONOMY.md](docs/ECONOMY.md).

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M4.1 | SplitMix64 + helpers (`uniform`, `randint`, `choice`, `weighted`) | S | `world/rng.py`, `tests/test_rng.py` | Known-vector tests |
| M4.2 | Names and descriptions: syllable and word tables (original) | S | `world/names.py` | Unique names over 20 seeds |
| M4.3 | Galaxy generation incl. spacing and connectivity repair; starting system; `galaxy` balance domain | M | `world/galaxy.py`, `tests/test_galaxy.py` | All galaxy tests |
| M4.4 | `economy` balance domain: schema and default TOML with every ECONOMY value, cross-reference checks (recipes, events), reload hooks that keep state (ECONOMY §13) | M | `balance/schema/economy.py`, `data/balance/economy.toml`, `tests/test_balance_config.py` | Switches disable their subsystem; reload keeps stock and events; no economy literals in `world/economy/` |
| M4.4a | Commodity table (loaded from config), recipes, `Cell`, pricing with spread, tariff and clamps, marginal buy/sell (ECONOMY §3–5) | M | `world/economy/commodities.py`, `market.py`, `tests/test_market.py` | Price rises as stock falls; quotes and marginal totals correct; saturation limit |
| M4.4b | Daily tick: production with input limits, consumption with unmet demand, noise, history, warm-up; derived fields from the galaxy (ECONOMY §2, §5) | M | `world/economy/sim.py`, `tests/test_econ_sim.py` | Chain test passes; deterministic per seed and day |
| M4.4c | Trade flows: routes, dispatch, shipments in transit, arrival, piracy loss (ECONOMY §6) | M | `world/economy/flows.py`, `tests/test_flows.py` | Gap-halving test; illegal goods never shipped |
| M4.4d | Events: catalog, triggers, cooldowns, effects, spread, relief deliveries (ECONOMY §7) | M | `world/economy/events.py`, `tests/test_events.py` | Relief test; spread fires at most once; 3–8 active on average |
| M4.4e | News and memory: bulletin generation with delay, rumors, `price_log` record and best-known queries (ECONOMY §8–9) | M | `world/economy/news.py`, `memory.py`, `tests/test_news.py` | Delay is `ceil(d/7)` days; best-known picks the highest remembered sell price within 7 ly |
| M4.5 | Equipment table and effects lookup; `equipment` and `start` balance domains | S | `world/equipment.py` | Table matches the doc |
| M4.6 | `Commander` + law rules (offenses, fines, decay, status, rank); `law`, `ranks` and `travel` balance domains | M | `world/player.py`, `tests/test_law.py` | Law tests |
| M4.7 | Save/load schema 2 incl. economy state and `price_log`; atomic, `.bad-*` handling, upgrade hook | M | `world/save.py`, `tests/test_save.py` | Save tests; economy round trip gives identical next-day state |
| M4.8 | Economy balance: 365-day soak over 10 seeds, interaction checks, greedy trader bot (ECONOMY §11) | L | `tests/test_balance.py`, `tests/test_econ_sim.py` | All ECONOMY §11 targets met (tune numbers in ECONOMY.md if not) |

## M4b: Trade UI, hyperspace, saves in the app (≈ 4 days)

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M4.9 | Market screen: stock bars, trend arrows, sparkline, best-known line, marginal quote preview, buy/sell, illegal marker; read-only in flight; records `price_log` | L | `screens/market.py` | Manual trade works; prices move as you trade; limits enforced |
| M4.10 | Chart screen (galaxy view, zoom, directional cursor, info panel, set target) | L | `screens/chart.py` | Directional selection feels predictable; range circle correct |
| M4.11 | Hyperspace: countdown, checks, jump effect, new `Space`, day and legal updates, economy `step_day` during the effect | M | `sim/space.py`, `screens/flight.py` | Jump consumes fuel and arrives correctly |
| M4.12 | Fuel purchase on the station screen | S | `screens/station.py` | Refuel to 7.0 ly with cost shown |
| M4.13 | New game / Continue / Save wiring, autosave on dock, game-over → load | M | `app.py`, `screens/title.py`, `screens/gameover.py` | Round trip in the app; M4 manual check |
| M4.14 | Status screen | S | `screens/status.py` | Shows all commander fields |
| M4.15 | Bulletin screen; "Rest one day" on the station hub (berth fee, economy tick) | S | `screens/bulletin.py`, `screens/station.py` | Bulletin shows local shortages and delayed news |
| M4.16 | Chart knowledge overlay: event markers, `seen Nd ago`, remembered opportunities | M | `screens/chart.py` | Info panel matches `price_log`; stale data is shown with its age |
| M4.17 | Test tools (`--debug`): F9 reload of all balance domains, F10 economy inspector with stock, day and event commands; `econ-sim` CLI writing CSV + target summary (ECONOMY §13) | M | `screens/econ_inspector.py`, `world/economy/cli.py` | Reload keeps state and applies new rates; each inspector command works; `econ-sim --days 30` runs in under 2 s |

**Exit demo:** a full trade loop across three systems; quit and continue.

---

## M5: Combat (≈ 4 days)

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M5.1 | Lasers: firing, heat and lockout, energy cost, hit test, damage routing, beam drawing; `combat` balance domain | M | `sim/combat.py`, `tests/test_combat.py` | Combat tests |
| M5.2 | Targeting (T), lock-on, missiles with guidance, ECM, missile radar markers and messages | M | `sim/combat.py` | Missile and ECM tests |
| M5.3 | AI state machine + skill-based aim; `ai` balance domain | L | `sim/ai.py`, `tests/test_ai.py` | Steering and transition tests |
| M5.4 | `spawns` balance domain. Spawner (rates, groups, placement, caps, time-skip interval). Barges are drawn from real shipments to or from this system, and events adjust pirate and police rates | M | `sim/spawner.py`, `tests/test_spawner.py` | Frequency tests; each Barge's cargo matches a shipment |
| M5.5 | Police and law in flight: safe-zone response, station launching Wardens, hostility rules, bounties, kills. A destroyed Barge removes its shipment; an escorted Barge pays the convoy fee (ECONOMY §6) | M | `sim/space.py`, `world/player.py`, `world/economy/flows.py` | Law tests extended; shipment removal tested; manual check |
| M5.6 | Destruction: debris, player death → game over | S | `render/scenery.py`, `screens/gameover.py` | Debris capped at 40 segments; death flow works |
| M5.7 | Soak test and bench with combat scene | S | `tests/test_sim_soak.py` | No NaNs, caps hold; p95 ≤ 20 ms |
| M5.8 | Combat test tools: F11 flight debug panel, `duel-sim` and `trade-sim` CLIs, `spawn_on_arrival` and cheats from `debug.toml` (BALANCE_CONFIG §4–5) | M | `screens/flight_debug.py`, `tacet/tools/` | `duel-sim --runs 50` runs headless in under 10 s; each panel action works |

**Exit demo:** pirates attack on arrival in a Lawless system; win, collect the bounty, dock.

---

## M6: Progression and polish (≈ 3 days)

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M6.1 | Outfitting screen + equipment effects (hold, lasers with trade-in, ECM, scoop, docking computer, energy unit, missiles) | M | `screens/outfit.py`, `world/equipment.py` | Each item works in flight |
| M6.2 | Fuel scoop + cabin heat in the HUD | S | `sim/space.py` | Scoop near the sun; heat damage when too close |
| M6.3 | Options screen (mirrors the View menu + `invert_pitch`) | S | `screens/options.py` | Persists |
| M6.4 | Help screen (controls table from the key map) | S | `screens/help.py` | Generated from `DEFAULT_KEYS`, so it can't drift |
| M6.5 | Real icon (`.ico` + `.png`) | S | `assets/` | W15 |
| M6.6 | Balance pass on economy and combat; update GAME_DESIGN numbers | M | docs + constants | M6 manual check |
| M6.7 | Full Windows checklist at 100% | S | `docs/checklists/…-M6.md` | W1–W15 pass |
| M6.8 | *(stretch)* Cargo canisters from destroyed traders, scooped with the fuel scoop | M | `sim/`, `render/` | Optional |

---

## M7: Packaging and release (≈ 1 day)

| ID | Task | Size | Files | Acceptance |
|---|---|---|---|---|
| M7.1 | README: install (Python 3.14 from python.org or the Python install manager with Tcl/Tk), run, controls summary, data location | S | `README.md` | A fresh Windows user can follow it |
| M7.2 | gui-script launcher verified; `pyw` command documented | S | `pyproject.toml` | W13 |
| M7.3 | Optional PyInstaller build script (`build` dependency group), windowed one-file exe with icon | S | `tools/build_exe.py` | `dist/Tacet.exe` runs on a clean machine |
| M7.4 | Final bench + checklist, tag `v1.0.0` | S | `docs/checklists/…-M7.md` | All pass |

---

## Risk register (tracked during the work)

| Risk | Where it bites | Early check | Fallback |
|---|---|---|---|
| Title-bar color attributes behave differently across Win11 builds | M0.4 | M0.13 on the user's PC | Dark mode attribute only |
| `wm_frame()` doesn't return the wrapper before first map | M0.5 | M0.5 | `GetParent(winfo_id())` after `update()` |
| Timer jitter makes motion uneven | M0.13 | `--debug` p95 | `timeBeginPeriod(1)` while unpaused |
| Canvas too slow at 300 lines | M1.7 | Bench | Profile first; then batch transforms with `numpy` (new ADR); lower the line budget; stricter LOD; 25 Hz render |
| Menu popups look light on some builds | M0.7 | W4 | Replace popups with canvas-drawn menus |
| Docking too hard or too easy | M3.6 | Playtest | Tune tolerances; docking computer cheaper |
| Economy degenerate (one dominant route) or unstable (runaway shortages or gluts) | M4.8 | 365-day soak and interaction tests | Tune elasticity, flow rate `k`, event odds and recipe ratios in ECONOMY.md |
| Scope creep | all | Milestone exit demos | Defer to the "after v1" list |

## After v1 (not planned)

Missions, multiple galaxies, a second ship hull, sound (off by default), canister
salvage (if not done in M6.8), a rebinding UI, a colorblind-safe role palette variant.
