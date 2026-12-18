# Testing

## 1. Tooling

- `pytest`, `hypothesis` and `ruff` are installed via the `dev` dependency group
  (`pip install --group dev`).
- Commands:
  - `pytest` runs all automated tests; they're headless and need no Tk.
  - `pytest -m tk` runs Tk smoke tests, which need a display (Windows desktop or macOS).
  - `ruff check . && ruff format --check .`
- Every milestone ends with: tests green, ruff clean, the Windows checklist items for that
  milestone ticked (§5), and the performance check (§6) from M1 onward.

## 2. Automated tests (`tests/`)

| File | Covers | Key cases |
|---|---|---|
| `test_math3d.py` | Vec3/Mat3 (with `hypothesis` property tests) | Rotation signs (pitch up gives fwd.y > 0; roll right gives right.y < 0; yaw right gives fwd.x > 0); orthonormality after 10,000 random rotations + orthonormalize; to_local/to_world round trip |
| `test_camera.py` | projection, clipping (with `hypothesis`: clipped endpoints always inside the viewport) | Center maps to viewport center; near-plane clip of crossing, fully-behind and fully-in segments; Liang–Barsky corner and degenerate cases; frustum culling of spheres |
| `test_mesh.py` | every mesh in `models.py` | Closed manifold, planar faces, outward normals, convex, ≤ 16 vertices / ≤ 40 edges; radius correct |
| `test_wire.py` | hidden-line selection | Canister seen face-on shows exactly 4 edges; corner-on shows 9; behind-camera shows 0 |
| `test_rng.py` | SplitMix64 | Known first outputs for seed 0 and 1; `uniform` and `randint` bounds |
| `test_galaxy.py` | generator | Same seed gives an identical galaxy (snapshot hash of all fields); names unique; min spacing ≥ 2.5 ly; 7 ly graph connected; starting system meets the criteria; attribute distributions within ±8% of the weights (over 20 seeds) |
| `test_balance_config.py` | balance config | Every default domain loads; one-key override changes only that key; unknown key, wrong type, out-of-range and broken cross-reference errors name domain, key, file and line; fingerprints change only for edited domains; hot reload follows the BALANCE_CONFIG §3 timing table; economy switches disable their subsystem; defaults match the tables in GAME_DESIGN and ECONOMY (spot checks); style rule: no numeric literals other than 0, 1, −1, 2 and 0.5 in `sim/`, `world/economy/`, `world/player.py` and `world/equipment.py` |
| `test_tools.py` | CLIs | `econ-sim --days 30`, `duel-sim --runs 20` and `trade-sim --days 10` run headless with `--balance` pointing at a temp scenario and produce their reports |
| `test_market.py` | pricing and trading | Price strictly decreasing in stock until the clamps; sell < buy; spread widens when scarce; tariff by government; marginal total equals the sum of per-tonne quotes; saturation cap; illegal goods buyable only where government ≤ 2 |
| `test_econ_sim.py` | daily tick | Determinism (same seed and actions give an identical state hash); stocks within `[0, 4T]`; production limited by inputs (chain test); unmet demand recorded; warm-up runs 30 days; `hypothesis`: random trades never break invariants |
| `test_flows.py` | trade flows | Shipments arrive on the computed day; piracy loss by government; illegal goods never shipped; artificial gap halves within 5 days |
| `test_events.py` | events | Triggers respect type and cooldown; effects applied and removed; spread at most once; relief shortens and gives goodwill |
| `test_news.py` | bulletin and memory | News delay `ceil(d/7)`; shortage, surplus and halt notices; best-known lookup by age and range |
| `test_balance.py` | economy balance | ECONOMY §11 targets (365-day soak over 10 seeds, saturation, chain, relief, flows, start); a greedy trader bot affords a beam laser in 10–30 in-game days |
| `test_flight.py` | flight model | Rate ramps; speed clamps; time-skip disabled by mass lock; planet collision |
| `test_docking.py` | `docking.check` | Each outcome: dock, scrape (roll off by 15°), bump, crash; docking computer docks within 60 s of sim time from 5 start poses |
| `test_combat.py` | lasers, shields, missiles | Hit/miss geometry; fore/aft routing; overflow to energy; heat lockout and recovery; missile hits a stationary target; ECM clears missiles |
| `test_ai.py` | steering, states | Steering converges on a target in each octant within 5 s; state transitions on the thresholds in GAME_DESIGN §8 |
| `test_spawner.py` | spawn odds | Frequencies match the formulas over 10,000 checks (±2%) |
| `test_law.py` | legal points | Offense table; fines; decay per jump; status thresholds |
| `test_save.py` | persistence | Round trip equals the original; atomic write leaves the old file intact if writing fails; a corrupt file is renamed `.bad-*`; schema upgrade hook called |
| `test_input.py` | key mapping | Auto-repeat filtered; held set cleared on focus loss; case-insensitive letters |
| `test_theme.py` | palette | Contrast and saturation rules (UI_STYLE §2); `colorref` byte order |
| `test_style_rules.py` | codebase rules | No hex color literals outside `theme.py`; no `tkinter` import under `world/`, `sim/` or the math, camera and mesh modules; no `print(` in `src/` |
| `test_sim_soak.py` | stability | 10 simulated minutes with spawns and a scripted player: no exceptions, entity count ≤ 6, no NaNs |
| `test_tk_smoke.py` (`-m tk`) | app startup | App starts with `--data-dir tmp`, runs 60 frames, every screen can be entered and left, quits cleanly |

## 3. Determinism

- Simulation tests drive `Space.step` with a fixed `dt = 1/30` and an injected seeded RNG.
- Snapshot tests (galaxy hash) are updated only deliberately, by regenerating with
  `pytest --update-snapshots` (a small conftest flag), and the change is noted in the
  commit message.

## 4. Manual play checks (per milestone)

| Milestone | Check |
|---|---|
| M1 | Viewer: each model looks right from all angles; no lines poke through; LOD dot at distance |
| M2 | Fly arrival → station in about a minute using time-skip; radar and compass agree with what's on screen |
| M3 | Manual docking succeeds within 3 attempts after some practice; scrape and crash feel fair |
| M4 | Complete 5 trades across 3 systems; watch a price fall as you sell; follow a bulletin shortage to profit; save, quit, load, and get the same state |
| M5 | Beat a single Moth with a pulse laser; lose to a group of 3 if careless; police respond in the safe zone |
| M6 | One hour of play from a new game reaches at least Apprentice and buys a beam laser |

## 5. Windows 11 manual checklist

Run on Windows 11 at 100%, 125% and 150% scaling, with Outlook (new or classic) open in
dark mode beside the game.

| ID | Check |
|---|---|
| W1 | Title bar is dark, with caption color `#1f1f1f`, text `#c4c4c4` and border `#262626`; no visible seam between title bar and menu strip |
| W2 | No white flash at startup or when restoring from minimized |
| W3 | Outer window (DWM extended frame bounds, printed by `--debug`) ≤ 400·S × 400·S |
| W4 | Menu strip is dark; popups are dark with readable text, dark hover and dim disabled items; check marks visible |
| W5 | Alt, Alt+G/V/H and Esc behave as in UI_STYLE §6; the Windows system menu doesn't open |
| W6 | Taskbar thumbnail and Alt-Tab preview show the blank pause card after the quiet key |
| W7 | Quiet key minimizes instantly; restoring keeps the game paused until a key is pressed |
| W8 | Switching to Outlook auto-pauses; opening our own menus does not |
| W9 | Side by side with Outlook: no game element is brighter than Outlook's text; colors read as muted |
| W10 | Windows 10 (if available): dark title bar via attribute 20; no errors from attributes 33–36 |
| W11 | Holding keys gives smooth rotation; no stutter from auto-repeat; no stuck keys after Alt-Tab |
| W12 | Frame pacing (`--debug`): average ≥ 29 fps, 95th-percentile frame interval ≤ 40 ms |
| W13 | `tacet.exe` (gui-script) and `pyw -3.14 -m tacet` start without a console window |
| W14 | Saves land in `%APPDATA%\Tacet\`; deleting the folder starts a clean game |
| W15 | Window icon and taskbar icon are the Tacet glyph |

Record results in `docs/checklists/YYYY-MM-DD-Mn.md`: copy the table and add ✓/✗ and
notes.

## 6. Performance

- `python -m tacet --bench` runs a scripted 20 s scene: the station, 6 NPCs in combat,
  missiles, debris and a starfield. It prints frames, average and p95 frame time, and
  max lines per frame.
- **Budget:** p95 ≤ 20 ms of work per frame (leaving headroom within the 33 ms tick)
  and ≤ 300 lines.
- When over budget, profile with `python -X importtime` (startup) and `cProfile`
  (`--bench --profile` writes `bench.prof`).
