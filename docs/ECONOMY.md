# Economy simulation

The economy is a living, stateful simulation, not a price table. Every market holds real
stock that is produced, consumed, shipped and disrupted day by day. The player's trades,
piracy and deliveries change it, and the changes persist.

All names, recipes, events and numbers are original (ADR-007). They're starting values,
tuned by the balance tests (§11) and M6.6. Every value is read from the economy
config file (§13), which you can edit to test effects by hand.

## 1. What makes it rich

| Layer | What it does | Why it matters to the player |
|---|---|---|
| **Stock-driven prices** (§3) | Each market has a stock level and an equilibrium; price follows scarcity | Prices have causes you can reason about |
| **Marginal trading** (§4) | Every tonne bought or sold moves the stock, and so the price | Big trades have diminishing returns; dumping a hold crashes a price |
| **Production chains** (§5) | Factories consume inputs; missing inputs cut output | Shortages cascade; supplying inputs restores production |
| **NPC trade flows** (§6) | Abstract traders move goods along arbitrage gaps, with travel time | Easy routes close over time; you compete with traffic |
| **Piracy and shipments** (§6) | In-flight Barges are real shipments; lawless space loses cargo | Combat and law feed back into prices |
| **Events** (§7) | Blights, strikes, booms, epidemics, conflicts… with durations and spread | New opportunities keep appearing; deliveries can end crises sooner |
| **News with delay** (§8) | Station bulletins report events, shortages and surpluses; far news arrives late | Information has value; exploring pays |
| **Price memory** (§9) | Prices you've seen are remembered with their age | Planning uses stale, imperfect knowledge |
| **Persistence** (§10) | Full state saved; time passes on every jump or rest | The galaxy remembers what you did |

## 2. Time

- The economy advances in whole **days**. Each hyperspace jump is +1 day. At a station,
  **Rest one day** is +1 day and costs a 2 cr berth fee.
- Each new day, `EconomySim.step_day()` runs the following for the whole galaxy, in
  this fixed order:
  1. arrivals (shipments due today);
  2. events (start, expire, spread);
  3. production;
  4. consumption;
  5. trade flows (dispatch new shipments);
  6. noise;
  7. history.
- **Warm-up:** a new game simulates 30 days before the player starts, so markets begin
  varied, with events already running.
- **Cost:** 128 systems × 13 commodities ≈ 1.7k market cells and about 300 routes. One
  day takes a few ms in Python. The tick runs while the jump effect plays.

## 3. Market cell and price

Every system has one cell per commodity:

```python
@dataclass(slots=True)
class Cell:
    stock: float          # tonnes on the market
    target: float         # equilibrium stock T
    prod: float           # base production per day
    cons: float           # base consumption per day
    prod_mul: float = 1.0 # event multipliers (product of active effects)
    cons_mul: float = 1.0
    unmet: float = 0.0    # consumption that couldn't be satisfied today
    history: deque[float] # last 8 days of mid price
```

**Role of each system for a commodity:**

| Role | Target `T` | Production/day | Consumption/day |
|---|---|---|---|
| Producer | 40 | 12 | 1 |
| Neutral | 15 | 0 | 3 |
| Consumer | 6 | 0 | 10 |

Each value is multiplied by the system's **size**: `0.5 + population / 10`, so a size of
0.5–1.5. For luxury goods, consumption is also multiplied by wealth: Poor 0.6, Average
1.0, Rich 1.5. Stock is capped at `4 × T`.

**Mid price:**

```
p = base × R × W × (T / max(stock, 0.15·T)) ^ ε
p = clamp(p, 0.35·base, 3.5·base)
```

- `R`: producer 0.9, neutral 1.0, consumer 1.1.
- `W`: for luxury goods, Poor 0.9, Rich 1.15; otherwise 1.
- `ε`: the commodity's elasticity (§5 table).

**Spread and quotes:**

```
h    = 0.04 + 0.04 × clamp(1 − stock/T, 0, 1)    # wider when scarce
buy  = p × (1 + h)                                # what the player pays
sell = p × (1 − h) × (1 − tariff)                 # what the player receives
```

The tariff on sales is 0% for governments 0–4 and 3% for governments 5–7.

## 4. Player trading

- **Marginal pricing:** each tonne is priced at the current stock, then the stock
  changes by 1 t. The market screen previews the total and average before you confirm:
  `10 t = 87 cr (avg 8.7)`.
- **Buying** is limited by stock, credits and hold space. **Selling** is limited by the
  stock cap: a full market won't take more ("Market saturated").
- The changes **persist**. Selling 30 t of Grain at a consumer world leaves it well
  stocked, and its price recovers only as consumption draws the stock down over the
  following days.
- **Illegal goods** follow GAME_DESIGN §13 (where they can be bought, and legal points on
  sale). A `crackdown` event raises the penalty (§7).

## 5. Commodities and production chains

| id | Name | Base | ε | Class | Produced by | Consumed by | Recipe (input t per output t) |
|---|---|---|---|---|---|---|---|
| grain | Grain | 6 | 0.5 | staple | Agrarian | Extraction, Industrial, Service | — |
| water | Water ice | 4 | 0.4 | staple | Extraction | Agrarian, Refinery | — |
| textiles | Textiles | 11 | 0.5 | goods | Agrarian | Service, High-Tech | 0.5 grain |
| fuelcells | Fuel cells | 22 | 0.6 | goods | Refinery | Agrarian, Service, Industrial | 1.0 water |
| polymers | Polymers | 18 | 0.5 | goods | Refinery | Industrial, High-Tech | 1.0 water |
| alloys | Alloys | 26 | 0.5 | goods | Refinery | Industrial, Extraction | 0.3 fuel cells |
| parts | Machine parts | 40 | 0.6 | goods | Industrial | Extraction, Agrarian, Refinery | 0.6 alloys + 0.2 polymers |
| rare | Rare earths | 55 | 0.7 | goods | Extraction | High-Tech, Industrial | — |
| electronics | Electronics | 72 | 0.6 | luxury | High-Tech | Industrial, Service, Agrarian | 0.4 rare + 0.3 polymers |
| medicine | Medicine | 48 | 0.8 | luxury | High-Tech | Extraction, Agrarian | 0.3 grain + 0.2 polymers |
| art | Art & antiques | 120 | 0.9 | luxury | Service | High-Tech | — |
| arms | Restricted arms | 90 | 0.8 | illegal | Industrial | governments ≤ 1 (as consumers) | 0.5 alloys + 0.2 parts |
| stims | Neural stims | 70 | 0.9 | illegal | High-Tech | Service | 0.3 medicine |

**Chains:**

```
water ─▶ fuel cells ─▶ alloys ─▶ machine parts ─▶ restricted arms
   └──▶ polymers ──┬──▶ machine parts
                   ├──▶ electronics ◀── rare earths
                   └──▶ medicine ◀── grain ──▶ textiles
medicine ─▶ neural stims
```

**Production step:**

```
want   = prod × prod_mul
limit  = min over inputs i of  stock_i / (recipe_i × want), capped at 1   # 1 if no inputs
made   = want × limit
stock_i -= recipe_i × made  for each input
stock  += made
```

Producers draw their inputs from their own system's market, which is why a Refinery
also consumes Water ice. A starved factory shows up on the bulletin as "Production
halted: Machine parts (no Alloys)". Selling the missing input there restores output the
next day.

**Consumption step:**

```
need = cons × cons_mul
used = min(need, stock)
stock -= used
unmet = need − used       # feeds the bulletin's "Wanted" notices
```

**Noise:** after these steps, `stock += T × 0.05 × n`, where `n ∈ [−1, 1]` comes from
SplitMix64(seed, day, system, commodity). Stock is then clamped to `[0, 4T]`.

## 6. NPC trade flows and shipments

Abstract traders keep the galaxy connected. Once per day, for each route `(a, b)` (any
pair within 7 ly, in a fixed order) and each legal commodity:

```
gap = sell_b − buy_a − 0.4 × distance_ly          # per-tonne profit after transport
if gap > 0.08 × base:
    q = min(0.3 × gap / base × T_b,  stock_a − 0.5 × T_a,  8)    # ≥ 0
    stock_a −= q
    add Shipment(origin=a, dest=b, commodity, q, arrive_day = day + ceil(distance/3.5))
```

- **Arrival:** due shipments add their `q` to the destination's stock.
- **Piracy loss:** shipments into governments 0–1 lose 15% in transit, and governments
  2–3 lose 5%. This makes lawless markets scarcer and pricier.
- **Effect:** price gaps narrow over a few days unless something keeps them open (an
  event, or a chain bottleneck). Gaps never close completely, because the transport cost
  and the threshold leave room for the player.
- **Illegal goods** never move through NPC flows, so their markets are driven only by
  production, consumption and the player.

### Link to flight (M5)

- The spawner's **Barges** (GAME_DESIGN §9) are drawn from the shipments arriving at or
  leaving the current system. Each Barge carries one shipment (commodity and tonnes,
  shown in the target readout).
- **Destroying a Barge** removes its shipment, so the destination never receives it, and
  drops canisters of that cargo (with M6.8). Pirates attacking Barges in lawless systems
  is the visible face of the piracy loss.
- **Escorting:** if a Barge targeted by pirates reaches the station while the player is
  in the system, that shipment arrives a day early and the player earns 5 cr per tonne
  as a convoy fee (bulletin message).

## 7. Events

- Each system without an active event has a 1.2% chance per day to start one that
  matches its type. After an event ends, there's a 10-day cooldown in that system.
- Effects multiply the cells' `prod_mul` or `cons_mul`, and some also change spawns.
- Expect about 3–8 events active across the galaxy at any time.

| id | Name | Where | Effects | Days | Spread |
|---|---|---|---|---|---|
| blight | Crop blight | Agrarian | grain prod ×0.3, textiles prod ×0.6 | 6–12 | — |
| harvest | Bumper harvest | Agrarian | grain prod ×2, textiles prod ×1.5 | 5–9 | — |
| strike | Hauler strike | Extraction | water and rare prod ×0.2 | 4–8 | — |
| vein | Rich vein | Extraction | rare prod ×2.5 | 6–12 | — |
| fire | Refinery fire | Refinery | fuel cells, polymers, alloys prod ×0.4 | 5–10 | — |
| retool | Factory retooling | Industrial | parts prod ×0.5, alloys cons ×1.5 | 5–9 | — |
| outage | Grid outage | Industrial, High-Tech | all prod ×0.6, fuel cells cons ×2 | 3–6 | — |
| epidemic | Epidemic | population ≥ 2 bn | medicine cons ×3, grain cons ×1.3 | 6–14 | 30% chance per day to one neighbor, once |
| boom | Consumer boom | Service or High-Tech, wealth ≥ Average | electronics, art, textiles cons ×2 | 8–14 | — |
| festival | Festival season | Service, Agrarian | art, textiles, grain cons ×1.8 | 3–6 | — |
| conflict | Border conflict | government ≤ 3 | arms cons ×3, parts and fuel cells cons ×1.5; pirate spawns ×1.5 | 8–16 | to one neighbor with government ≤ 3, once |
| crackdown | Crackdown | government ≥ 4 | illegal sales +4 legal points per tonne (instead of 2); police spawns ×1.5 | 6–10 | — |

**Relief:** while a shortage event is active (blight, strike, fire, retool, outage,
epidemic, conflict), each 10 t the player sells of an affected commodity there:

- shortens the event by 1 day (minimum 1 day remaining);
- removes 3 legal points (goodwill, floor 0);
- posts a bulletin line ("Relief: 20 t Medicine delivered").

## 8. News and bulletin

The station hub has a **Bulletin** screen with up to 10 lines, newest first, generated
from templates.

| Kind | Source | Example |
|---|---|---|
| Local shortage | this system, cells with `unmet > 0` or `stock < 0.4 T` (top 3) | `Wanted here: Medicine (stock low)` |
| Local surplus | this system, `stock > 2 T` (top 2) | `Surplus: Grain, prices falling` |
| Production halt | this system, a recipe limited below 50% | `Machine parts output halted — no Alloys` |
| Event news | events in systems within 15 ly | `Ostrin: Crop blight (day 3)` |
| Trade rumor | biggest known gap from here to a system within 7 ly, using real prices that are 1 day old | `Traders report Polymers dear at Kavel` |

**News delay:** news of an event in a system `d` ly away appears `ceil(d / 7)` days after
it started. Nearby news is fresh; distant news is late.

The chart marks systems with known events using a small `warn` `!` beside the dot.

## 9. Price memory and planning

- `Commander.price_log[system] = {"day": d, "buy": {...}, "sell": {...}, "stock": {...}}`
  is recorded every time the player docks, or opens the market in flight (read-only).
- The **market screen** shows, for the selected commodity:
  - an 8-day sparkline of the local mid price (`dim`);
  - a trend arrow comparing today with yesterday (`▲`/`▼`/`·`);
  - a stock bar from 0 to 2T;
  - **Best known:** the highest remembered sell price within 7 ly, with its age
    (`Ostrin 14 · 3d`).
- The **chart info panel** for a selected system shows:
  - when you last saw it (`seen 5d ago`, or `never`);
  - the 3 best remembered opportunities from the current system to it, as profit per
    tonne after the tariff, with their age;
  - any known event.
- Remembered prices are never updated silently, so stale data can mislead. That's
  intentional.

## 10. State and persistence

`EconomyState` lives in the save file (schema 2):

```json
"economy": {
  "day": 41,
  "stock": [[...13 floats...], ...128 rows],
  "history": [[[...8 floats...], ...13], ...128],
  "events": [{"id": "blight", "system": 17, "start": 38, "end": 47, "spread_done": false}],
  "cooldown": {"17": 57},
  "shipments": [{"o": 3, "d": 17, "c": "grain", "q": 6.5, "arrive": 42}],
  "rng_day_seed": 1234567
},
"commander": { "...": "...", "price_log": {"17": {"day": 40, "buy": {}, "sell": {}, "stock": {}}} }
```

`target`, `prod`, `cons` and the multipliers are derived from the galaxy and the active
events when loading, so they aren't stored. The size is about 100 KB, which is fine.

**Determinism:** given the seed, the day and the same player actions, the state is
identical. Every random draw uses `SplitMix64(seed, day, system, commodity, purpose)`.

## 11. Balance targets (`tests/test_econ_sim.py`, `tests/test_balance.py`)

Over 10 seeds and 365 simulated days with no player:

- No cell sits at a price clamp more than 5% of days.
- Each commodity's galaxy-median price stays within ±30% of its base.
- No commodity's total stock drops below 30% of its total target.
- On average, 3–8 events are active.
- The mean best adjacent margin (best trade to a neighbor, per tonne, as a fraction of
  the buy price) is between 10% and 50% on every day.

Interaction checks:

- **Saturation:** selling 20 t of one good at the same consumer market on 3
  consecutive days cuts its sell price by at least 40%. With no further trades it
  recovers to at least 70% of the original within 6 days.
- **Chain:** setting an Industrial system's Alloys stock to 0 cuts its Machine parts
  production by at least 50% the next day. Selling 10 t of Alloys there restores at
  least 80%.
- **Relief:** delivering 30 t of Medicine during an Epidemic shortens it by 3 days.
- **Flows:** a 2-system gap created artificially halves within 5 days.
- **Start:** a profitable first trade exists from the starting system with 120 cr.

## 12. Code layout (`world/economy/`)

| Module | Contents |
|---|---|
| `config.py` | Load defaults + override TOML, deep merge, validation, fingerprint, hot reload (§13) |
| `commodities.py` | Commodity table, recipes, classes, elasticities |
| `market.py` | `Cell`, pricing, quotes, marginal buy/sell |
| `sim.py` | `EconomyState`, `EconomySim.step_day()`, warm-up, derived fields |
| `flows.py` | Route list, shipment dispatch and arrival, piracy loss, Barge link |
| `events.py` | Event catalog, triggers, effects, spread, relief |
| `news.py` | Bulletin generation, news delay, rumors |
| `memory.py` | Price log record and lookup, best-known queries |

None of these modules imports tkinter.

## 13. Configuration file (for tuning and manual testing)

Every number, table and switch in this document lives in one TOML file. Nothing in
`world/economy/` hard-codes an economy value. Python 3.14 reads TOML with the standard
library `tomllib`, so this adds no dependency.

### Files and precedence

| Layer | Location | Purpose |
|---|---|---|
| Defaults | `src/tacet/data/economy.toml` (package data) | The shipped values documented in this file |
| User override | `<data dir>/economy.toml`, i.e. `%APPDATA%\Tacet\economy.toml` | Your changes. List **only the keys you change**; it's deep-merged over the defaults |
| Command line | `--econ-config PATH` | Use another override file (e.g. one per test scenario) |

- `python -m tacet --write-econ-config` writes a fully commented copy of the defaults to
  the data dir (it won't overwrite an existing file) and prints the path.
- **Validation:** an unknown key, a wrong type or an out-of-range value stops loading
  with a message naming the key, the file and the line, plus the valid keys nearby. At
  startup the game refuses to start with a bad file; on hot reload it keeps the old
  config and shows the error on the status line.
- **Fingerprint:** a hash of the effective config is stored in the save. Loading a save
  made under a different config works, but shows "Economy config changed since this
  save".
- **Adding content:** you can add new commodities (up to 16 in total, so the market
  screen still fits) and new events by adding tables. Removing a commodity drops its
  stock from loaded saves; a new one starts at its target.

### Layout (excerpt; the shipped file covers every key)

```toml
schema = 1

[time]
warmup_days = 30
rest_fee = 2

[switches]            # turn subsystems off to test one effect at a time
production  = true
consumption = true
chains      = true    # false: producers ignore recipe inputs
flows       = true
events      = true
noise       = true
piracy_loss = true

[roles]               # target stock, production/day, consumption/day (× system size)
producer = { target = 40, prod = 12, cons = 1 }
neutral  = { target = 15, prod = 0,  cons = 3 }
consumer = { target = 6,  prod = 0,  cons = 10 }

[size]
base = 0.5
per_billion = 0.1

[wealth]
luxury_consumption = { Poor = 0.6, Average = 1.0, Rich = 1.5 }
luxury_price       = { Poor = 0.9, Average = 1.0, Rich = 1.15 }

[price]
stock_cap   = 4.0                 # × target
stock_floor = 0.15                # × target, in the scarcity ratio
clamp       = [0.35, 3.5]         # × base
role_factor = { producer = 0.9, neutral = 1.0, consumer = 1.1 }
spread_base = 0.04
spread_scarcity = 0.04
tariff = [0, 0, 0, 0, 0, 0.03, 0.03, 0.03]   # by government 0–7
noise  = 0.05                     # × target per day

[flows]
transport_per_ly  = 0.4
threshold         = 0.08          # × base
rate              = 0.3
max_per_route     = 8
travel_ly_per_day = 3.5
piracy_loss = [0.15, 0.15, 0.05, 0.05, 0, 0, 0, 0]

[events]
daily_chance    = 0.012
cooldown_days   = 10
relief_tonnes   = 10
relief_days     = 1
relief_goodwill = 3

[news]
radius_ly = 15
delay_ly_per_day = 7

[commodity.parts]
name = "Machine parts"
base = 40
elasticity = 0.6
class = "goods"                   # staple | goods | luxury | illegal
producers = ["Industrial"]
consumers = ["Extraction", "Agrarian", "Refinery"]
recipe = { alloys = 0.6, polymers = 0.2 }

[event.epidemic]
name = "Epidemic"
where  = { min_population = 2.0 }
cons   = { medicine = 3.0, grain = 1.3 }
days   = [6, 14]
spread = { chance = 0.3, max = 1 }
relief = true

[debug]                           # read only when started with --debug
start_credits = 120
start_system  = "start"           # or a system name
force_events  = [ { id = "epidemic", system = "start", days = 10 } ]
```

### Manual-testing tools (`--debug` only)

| Tool | What it does |
|---|---|
| **F9 Reload economy config** | Re-reads the files. Recomputes targets, rates, multipliers and prices; keeps stock, shipments and active events, whose effects are re-read from the new values. Shows "Economy config reloaded" or the validation error |
| **F10 Economy inspector** (overlay, docked or in flight) | For the current system, lists every cell: stock / T, production and consumption after multipliers, input limit, unmet, mid price, active event. Keys while open: |
| ↑/↓ | Select a commodity |
| `+` / `-` | Stock ±10 t |
| `0` / `T` | Set stock to 0 / to target |
| `N` | Advance one day |
| `E` | Cycle through events valid here, and force the selected one |
| `X` | End the active event |
| **`python -m tacet econ-sim`** | Runs the economy headless, with no window, and writes a CSV: one row per day, system and commodity (stock, price, events) plus a summary of the ECONOMY §11 targets. Options: `--days 365 --seed N --econ-config PATH --out econ.csv --systems 0,17` |

`econ-sim` and the balance tests use the same loader, so a config file that passes
`econ-sim` behaves the same in the game.
