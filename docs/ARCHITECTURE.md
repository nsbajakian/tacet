# Architecture

## 1. Repository layout

```
tacet/
  PLAN.md  ROADMAP.md  README.md  CLAUDE.md  pyproject.toml  .gitignore
  docs/                         # planning and design documents
  src/tacet/
    __init__.py                 # __version__
    __main__.py                 # argparse → app.run(opts)
    app.py                      # App: Tk root, layout, loop, screen manager
    win32.py                    # DPI, DWM, uxtheme, timers (no-op off Windows)
    layout.py                   # Layout regions from the client size (no Tk)
    theme.py                    # Palette, fonts, colorref(), ttk style
    settings.py                 # Settings dataclass ⇄ settings.json
    balance/                    # balance config: loader.py, schema/<domain>.py (BALANCE_CONFIG)
    tools/                      # econ-sim, duel-sim, trade-sim CLIs (headless)
    data/balance/               # default <domain>.toml files (package data)
    input.py                    # Input: held keys, action map, press queue
    messages.py                 # status-line message queue
    framestats.py               # rolling fps, frame ms and p95 for --debug
    ui/
      menubar.py                # MenuStrip (custom dark menu strip)
      popup.py                  # PopupMenu: self-drawn dropdown (ADR-013)
      hud.py                    # Dashboard: bars, radar, compass, readouts
      table.py                  # canvas-drawn list/table with keyboard cursor
    render/
      math3d.py                 # Vec3, Mat3
      camera.py                 # Camera, projection, clipping
      mesh.py                   # Mesh: vertices, faces, derived edges/normals
      models.py                 # original mesh definitions
      pool.py                   # LinePool, OvalPool, TextPool on a Canvas
      wire.py                   # WireRenderer: entities → pooled lines
      scenery.py                # stars, planet, sun, debris, laser beams
    sim/
      entity.py                 # Entity, ShipClass
      flight.py                 # player and NPC flight model
      space.py                  # Space: everything in the current system
      ai.py                     # NPC state machines, steering
      combat.py                 # lasers, missiles, ECM, damage
      docking.py                # station rotation, docking rules, launch
      spawner.py                # NPC arrivals by government/location
    world/
      rng.py                    # SplitMix64
      names.py                  # syllable tables, name/description generator
      galaxy.py                 # Galaxy, StarSystem
      economy/                  # simulation, see ECONOMY.md §12
        commodities.py  market.py  sim.py  flows.py  events.py  news.py  memory.py
      equipment.py              # Equipment table, effects
      player.py                 # Commander (player career state)
      save.py                   # load/save, schema upgrades
    screens/
      base.py                   # Screen protocol, ScreenManager
      title.py  flight.py  station.py  market.py  outfit.py  error.py
      chart.py  status.py  options.py  help.py  pause.py  gameover.py
      viewer.py                 # debug model viewer
    assets/
      tacet.ico  tacet.png
  tests/
    ...                         # see TESTING.md
```

**Dependency direction** (imports flow downward only):

```
screens, ui, app
   ↓
sim  →  render   (sim never imports render, and render never imports sim;
   ↓                 screens/flight.py connects them)
world
   ↓
math3d, rng, theme  (no tkinter imports)
```

`world/`, `sim/`, `render/math3d.py`, `render/camera.py` and `render/mesh.py` must not
import `tkinter`, so they're testable headless.

## 2. Core types (signatures)

```python
# render/math3d.py
@dataclass(slots=True, frozen=True)
class Vec3:
    x: float
    y: float
    z: float

    def __add__(self, o: Vec3) -> Vec3: ...
    def __sub__(self, o: Vec3) -> Vec3: ...
    def __mul__(self, k: float) -> Vec3: ...
    def dot(self, o: Vec3) -> float: ...
    def cross(self, o: Vec3) -> Vec3: ...
    def length(self) -> float: ...
    def normalized(self) -> Vec3: ...


@dataclass(slots=True)
class Mat3:  # rows are the body axes in world space
    right: Vec3
    up: Vec3
    fwd: Vec3

    @staticmethod
    def identity() -> Mat3: ...
    def pitch(self, a: float) -> None: ...  # nose up for a > 0
    def roll(self, a: float) -> None: ...  # clockwise (right wing down) for a > 0
    def yaw(self, a: float) -> None: ...  # NPC/missile only
    def orthonormalize(self) -> None: ...
    def to_local(self, v: Vec3) -> Vec3: ...  # (v·right, v·up, v·fwd)
    def to_world(self, v: Vec3) -> Vec3: ...  # right*v.x + up*v.y + fwd*v.z


# sim/entity.py
class Role(Enum):
    PLAYER, TRADER, PIRATE, POLICE, HUNTER, STATION, MISSILE, CANISTER


@dataclass(slots=True)
class Entity:
    id: int
    cls: ShipClass  # static stats + mesh name
    role: Role
    pos: Vec3
    ori: Mat3
    speed: float  # along ori.fwd
    pitch_rate: float = 0.0  # current, ramped
    roll_rate: float = 0.0
    energy: float = 0.0
    shield_fore: float = 0.0
    shield_aft: float = 0.0
    laser_heat: float = 0.0
    missiles: int = 0
    target: int | None = None
    ai: AIState | None = None
    hostile_to_player: bool = False
    bounty: int = 0
    alive: bool = True


# sim/space.py
@dataclass
class Space:
    system: StarSystem
    planet: Body  # center, radius
    sun: Body
    station: Entity
    entities: dict[int, Entity]
    player: Entity
    debris: list[Debris]
    beams: list[Beam]  # short-lived laser lines for drawing
    time_skip: bool
    mass_locked: bool

    def step(
        self, dt: float, controls: Controls, cmdr: Commander, msgs: Messages
    ) -> SpaceEvent | None: ...

    # SpaceEvent: Docked | PlayerDestroyed | HyperspaceArrived | None


# world/player.py
@dataclass
class Commander:
    name: str
    credits: int
    fuel: float  # light years
    cargo: dict[str, int]  # commodity id → tonnes
    cargo_paid: dict[str, int]  # avg purchase price, for profit hints
    price_log: dict[int, PriceSnapshot]  # remembered prices per system (ECONOMY §9)
    equipment: set[str]
    laser: str  # "pulse" | "beam" | "lance"
    missiles: int
    legal: int  # points; 0 clean
    kills: int
    system: int  # galaxy index
    day: int
    seed: int


# screens/base.py
class Screen(Protocol):
    def enter(self, app: App, **kw) -> None: ...
    def exit(self) -> None: ...
    def on_action(self, a: Action) -> None: ...  # discrete presses
    def update(self, dt: float) -> None: ...  # fixed-step, 1/30 s
    def draw(self) -> None: ...  # once per frame

    paused_by_focus: bool  # True if this screen pauses on focus loss
```

## 3. The App and the loop

```python
class App:
    root: tk.Tk
    S: float
    palette: Palette
    menu: MenuStrip
    canvas: tk.Canvas
    pools: Pools  # LinePool, OvalPool, TextPool
    input: Input
    settings: Settings
    balance: Balance  # passed into Space, EconomySim, spawner, AI, screens
    msgs: Messages
    cmdr: Commander | None
    galaxy: Galaxy | None
    space: Space | None
    screens: ScreenManager  # stack: push/pop/replace
    paused: bool


TICK = 1 / 30


def _frame(self):
    now = time.perf_counter()
    self._acc += min(now - self._last, 0.25)  # clamp after stalls
    self._last = now
    if not self.paused:
        for a in self.input.drain_presses():
            self.screens.top.on_action(a)
        while self._acc >= TICK:
            self.screens.top.update(TICK)
            self._acc -= TICK
    else:
        self._acc = 0.0
        for a in self.input.drain_presses():
            self.screens.top.on_action(a)  # the pause card handles resume
    self.pools.begin()
    self.screens.top.draw()
    self.pools.end()  # hide unused pooled items
    delay = max(1, int((self._last + TICK - time.perf_counter()) * 1000))
    self.root.after(delay, self._frame)
```

The first `_frame` is scheduled after the window is themed and shown.

## 4. Screens and transitions

The screen manager holds a stack. Overlays (pause, help) are pushed over another screen;
everything else replaces the top.

```
Title ──New/Load──▶ Station (docked hub)
                       │ Launch            ▲ Docked
                       ▼                   │
                     Flight ───────────────┘
                       │ F2 Chart (overlay in flight, select jump target)
                       │ PlayerDestroyed ──▶ GameOver ──▶ Title / Load
Station ──▶ Market | Outfit | Chart | Status | Options  (each returns to Station)
Any ──quiet key / focus loss──▶ Pause (overlay) ──any key──▶ previous
Any ──F1 / Help menu──▶ Help (overlay)
```

## 5. Input

- `KeyPress` adds `event.keysym.lower()` to `held`, and appends the mapped `Action` to
  the press queue if the key wasn't already held. Windows auto-repeat sends repeated
  presses without releases, so repeats are filtered out.
- `KeyRelease` removes the key from `held`.
- `Controls` is built each tick from `held`: `pitch ∈ {-1,0,1}`, `roll ∈ {-1,0,1}`,
  `throttle ∈ {-1,0,1}`, `fire: bool`.
- On focus loss, clear `held` so keys don't get stuck.
- Every press also queues a navigation action from `NAV_KEYS` (↑ `MENU_UP`, ↓ `MENU_DOWN`,
  Return `SELECT`), so lists use the keys that fly the ship. A key with no mapping queues
  `Action.OTHER`, which is how "any key" resumes from the pause card. Control chords
  (`ctrl+q`) are queued but never held.
- `settings.keys` maps an action name to a key (`{"fire": "x"}`); `invert_pitch` swaps the
  pitch keys.
- The key map lives in `input.py` as `DEFAULT_KEYS: dict[str, Action]`. User overrides
  go in `settings.json`, but there's no rebinding UI in v1.

## 6. Messages

`Messages.post(text, ttl=3.0, level="info"|"warn"|"danger")` keeps a short queue. The
status line shows the newest unexpired message; when there's none, it shows context
(system name, docked state).

## 7. Persistence

Paths come from `settings.data_dir()`, which wraps
`platformdirs.user_data_dir("Tacet", appauthor=False, roaming=True)`:

| OS | Directory |
|---|---|
| Windows | `%APPDATA%\Tacet\` |
| macOS | `~/Library/Application Support/Tacet/` |
| Other | `$XDG_DATA_HOME/tacet/` or `~/.local/share/tacet/` |

Files: `settings.json`, `save1.json` (single slot in v1), `tacet.log` (only with
`--debug`).

Save format (schema 2; the `economy` block is specified in ECONOMY §10):

```json
{
  "schema": 2,
  "saved_at": "2026-12-17T12:00:00Z",
  "commander": {
    "name": "Commander", "credits": 120, "fuel": 7.0,
    "cargo": {"grain": 4}, "cargo_paid": {"grain": 6},
    "equipment": ["missile_rack"], "laser": "pulse", "missiles": 3,
    "legal": 0, "kills": 0, "system": 17, "day": 1, "seed": 20261217,
    "price_log": {}
  },
  "economy": { "day": 31, "stock": [], "history": [], "events": [], "cooldown": {}, "shipments": [] }
}
```

The galaxy isn't saved, because it's regenerated from the seed. The economy state is saved,
because player actions change it. The game saves only
while docked; autosave runs on every dock and the Save menu is enabled only while docked.
Writes go to `save1.json.tmp`, then `os.replace` swaps the file in.

## 8. Command-line flags

| Flag | Effect |
|---|---|
| `--version` | Print version, exit |
| `--debug` | FPS/frame-time overlay, debug logging to `tacet.log`, `G` key toggles invulnerability |
| `--seed N` | Galaxy seed for a new game |
| `--viewer` | Start the model viewer |
| `--bench` | Run the scripted performance scene for 20 s, print frame-time stats, exit |
| `--strict-pixels` | Force `S = 1` |
| `--data-dir PATH` | Override the save/settings directory (used by tests) |
| `--balance DIR` | Balance override folder (BALANCE_CONFIG §1) |
| `--write-balance-config` | Copy commented default balance files to the override folder, print the path, exit |
| `econ-sim`, `duel-sim`, `trade-sim` | Headless test subcommands (BALANCE_CONFIG §5) |

## 9. Error handling

- Unhandled exceptions in `_frame` are logged and shown on an error card (palette
  `danger` text) offering "Quit" and "Copy details". The game never dies silently with
  `pythonw`.
- A corrupt save is renamed to `save1.json.bad-<timestamp>`, and the player gets a
  message saying so.
