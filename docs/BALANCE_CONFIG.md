# Balance configuration

Every value that affects game balance can be changed in plain TOML files, without
touching code. This covers flight, ships, combat, AI, spawns, docking, the star system,
travel, law, ranks, equipment, the starting commander, galaxy generation and the
economy. The game code holds no balance numbers of its own; it reads them from a typed
`Balance` object built from these files (ADR-011).

Python 3.14 reads TOML with the standard library `tomllib`, so this adds no dependency.

## 1. Files and precedence

| Layer | Location | Notes |
|---|---|---|
| Defaults | `src/tacet/data/balance/<domain>.toml` (package data) | One file per domain (§3). These are the values the design docs list |
| Your overrides | `<data dir>/balance/<domain>.toml`, i.e. `%APPDATA%\Tacet\balance\` | Same file names and layout as the defaults. List **only the keys you change**; each file is deep-merged over its default |
| Scenario | `--balance DIR` | Use another override folder instead, e.g. `scenarios/pirate-heavy/` |

- `python -m tacet --write-balance-config` copies every default file, fully commented,
  into your override folder. It never overwrites existing files, and it prints the path.
  Delete the keys you don't want to change, or keep them all.
- To remove an override, delete the key or the file. Defaults apply again on the next
  reload.

## 2. Validation, reload and saves

- **Typed schema in code:** each domain is a frozen dataclass tree in
  `tacet/balance/schema/`. Each field declares its type and allowed range, e.g.
  `field(metadata={"min": 0, "max": 500, "unit": "u/s"})`. Loading checks types,
  ranges, unknown keys and cross-references (a laser named by a ship exists, recipe
  inputs are real commodities…).
- **Errors are specific:** the domain, key path, file and line, what was expected, and
  the closest valid key names ("did you mean `max_speed`?"). A bad file stops startup.
  On hot reload the old values stay in force and the error shows on the status line.
- **Hot reload (F9, `--debug`):** reloads every domain. The table in §3 shows when each
  domain takes effect.
- **Fingerprint:** each domain's effective values are hashed into the save. Loading a
  save made under different values works, and shows e.g. "Balance changed since this
  save: combat, spawns".
- **Dependency injection, no globals:** `App` builds one `Balance` and passes the
  relevant parts into `Space`, `EconomySim`, the spawner, AI and screens. Tests build
  their own `Balance` with any overrides, which keeps them isolated.

## 3. Domains

| Domain file | Covers | Defaults documented in | Reload takes effect |
|---|---|---|---|
| `flight.toml` | Player and NPC speed limits, acceleration, pitch/roll rates and ramps, time-skip speed, mass-lock radii, collision damage and bounce | GAME_DESIGN §4 | Immediately |
| `ships.toml` | Per class: radius, max speed, rates, energy, shields, laser, missiles, bounty, wanted chance and bonus | GAME_DESIGN §7 | Immediately for max values (current values are clamped); new spawns use the new stats |
| `combat.toml` | Energy bank and recharge, shield recharge and routing; lasers (damage, rate, heat, range, aim tolerance, energy per shot, cooling, overheat and recovery); missiles (speed, turn, lifetime, damage, radius, lock angle and time, lead, max carried); ECM; debris | GAME_DESIGN §6 | Immediately |
| `ai.toml` | State thresholds (engage range, evade shield fraction, pass distance, evade duration, flee energy, despawn distance), skill range, aim jitter, fire cone, hostility chances | GAME_DESIGN §8 | Immediately |
| `spawns.toml` | Check interval (normal and time-skip), max NPCs, spawn distance and cone, per-type probability coefficients, group compositions, event spawn multipliers | GAME_DESIGN §9 | Next spawn check |
| `docking.toml` | Station spin, slot size, approach angle, roll tolerance, max speed, scrape/bump/crash damage, launch speed, docking computer parameters | GAME_DESIGN §5 | Immediately |
| `system.toml` | Planet radius, station orbit, sun distance and radius, arrival distance, safe zone, sun heat zones and rates, fuel scoop zone, rate and minimum speed, altitude warning | GAME_DESIGN §3, §4, §11 | Next system entry (launch or jump), so nothing teleports |
| `travel.toml` | Max fuel, fuel price, jump countdown, legal decay per jump | GAME_DESIGN §12 | Immediately |
| `law.toml` | Offense points, status thresholds, fines (per point, minimum government), bounty payouts | GAME_DESIGN §13 | Immediately |
| `ranks.toml` | Rank names and kill thresholds | GAME_DESIGN §14 | Immediately |
| `equipment.toml` | Per item: price, minimum tech, effect values (hold size, recharge rate…), trade-in fraction | GAME_DESIGN §11 | Immediately (prices); effects on the next dock |
| `start.toml` | New commander: credits, laser, missiles, fuel, hold, equipment, start-system rule | GAME_DESIGN §11 | New games |
| `galaxy.toml` | System count, chart size, minimum spacing, connectivity range, economy/wealth weights, tech bands, population formula | GAME_DESIGN §2 | New games (it changes the generated galaxy) |
| `economy.toml` | Everything in ECONOMY.md: switches, roles, prices, flows, events, news, commodities, recipes | ECONOMY §13 | As ECONOMY §13 |
| `debug.toml` | Testing aids (§4); read only with `--debug` | this file | Immediately, or for new games / next arrival |

Example override (`%APPDATA%\Tacet\balance\combat.toml`), making beam lasers stronger
and missiles slower:

```toml
[lasers.beam]
damage = 9

[missiles]
speed = 110
```

## 4. Debug domain (`debug.toml`, `--debug` only)

```toml
invulnerable       = false
infinite_fuel      = false
infinite_missiles  = false
reveal_prices      = false      # price memory filled with every system's current prices
time_scale         = 1.0        # simulation speed multiplier (0.25–4)
speed_scale        = 1.0        # player max speed, acceleration and time-skip speed (1–20)

[start]                         # overrides start.toml for new games
credits   = 120
system    = "start"             # or a system name
laser     = "pulse"
equipment = []

[[spawn_on_arrival]]            # ships placed 3,000 u ahead on every arrival
class = "moth"
count = 2
hostile = true

[[force_events]]                # economy events forced at new game
id = "epidemic"
system = "start"
days = 10
```

## 5. Testing tools

| Tool | Purpose |
|---|---|
| **F9** (`--debug`) | Reload all balance files (§2) |
| **F10** (`--debug`) | Economy inspector (ECONOMY §13) |
| **F11** (`--debug`, in flight) | Flight debug panel: spawn any class (hostile or neutral) ahead; refill energy, shields, missiles and fuel; toggle invulnerability; end all NPCs; shows the target's live stats and AI state |
| `python -m tacet econ-sim` | Headless economy run to CSV, plus a summary of the balance targets (ECONOMY §13) |
| `python -m tacet duel-sim` | Headless combat: `--a kestrel --a-laser beam --a-skill 0.8 --b moth --b-count 2 --runs 200`. Both sides are flown by the AI. Reports win rate, median time to kill, damage taken and missiles used |
| `python -m tacet trade-sim` | Runs the greedy trader bot from the balance tests for `--days 60`. Reports credits over time, routes used and equipment bought |

Every tool accepts `--balance DIR` and `--seed N`. They use the same loader as the game,
so a scenario folder behaves identically everywhere.
