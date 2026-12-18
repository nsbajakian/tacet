# Game design

All names, tables and numbers here are original to this project (ADR-007). Numbers are
starting values: M6 tunes them, and this document is updated to match the code.

## 1. Core loop

```
dock → sell/buy cargo, buy fuel and equipment → launch → pick a target on the chart
→ hyperspace → fly to the station (pirates may attack) → dock → …
```

The game is open-ended. There's no win condition; progress shows in credits, equipment
and combat rank.

## 2. Galaxy (`world/galaxy.py`)

- **Seed:** a 32-bit integer. The default seed is a constant; `--seed` overrides it for
  new games. All values come from `SplitMix64(seed)` in a fixed order.
- **Systems:** 128, placed on a chart 100 × 50 light-years (ly).
  - Positions are uniform random with at least 2.5 ly between systems (retry up to 50
    times per system).
  - **Connectivity:** build a graph with edges ≤ 7 ly. While it has more than one
    component, move the smallest component's closest system to 6.5 ly from the nearest
    system in another component, along the line between them. The result is deterministic.
- **Per-system attributes:**

| Attribute | Values | Generation |
|---|---|---|
| `name` | 2–3 syllables, unique | syllable tables in `names.py`; regenerate on collision |
| `economy` | Agrarian, Extraction, Refinery, Industrial, High-Tech, Service | weights 22/18/16/18/12/14 % |
| `wealth` | Poor, Average, Rich | weights 30/50/20 % |
| `government` | 0 Lawless, 1 Warlord, 2 Syndicate, 3 Junta, 4 Cooperative, 5 League, 6 Republic, 7 Charter | uniform |
| `tech` | 1–12 | economy band (below) + 1 if government ≥ 5, clamped |
| `population` | 0.1–9.9 billion | `tech × 0.6 + wealth × 1.2 + rnd(0, 2)` |
| `description` | one sentence | template + word lists in `names.py` |

Tech bands: Agrarian 2–6, Extraction 3–7, Refinery 4–8, Industrial 5–10, High-Tech
8–12, Service 6–11.

- **Starting system:** of the systems with government ≥ 5 and tech ≥ 7, the one closest
  to the chart center.
- **Syllables** (original list, extended during implementation):
  `ka ve ro sun mal ith or bel tan qu ra des ny ol fen ar is mu ce lo tav rin ez hal po dra ul sem`.
  A name is a random first syllable, plus 1–2 more, plus an optional terminal from `n s r th x`.
  Capitalize the first letter. Reject names longer than 10 characters.
- **Descriptions:** `"{A} {econ_noun} world noted for its {feature}."`, for example
  "A quiet refinery world noted for its glass storms." Word lists have at least 12
  entries each.

## 3. System layout (`sim/space.py`)

Distances are in units (u).

| Object | Placement | Size |
|---|---|---|
| Planet | origin | radius 8,000 |
| Station | 16,000 from the planet center on a random direction; its slot axis (`fwd`) points away from the planet | hull radius 160 |
| Sun | 120,000 from the planet, random direction | radius 15,000 |
| Arrival point | 45,000 from the station, on the side away from the sun; player faces the planet | — |

- **Safe zone:** within 6,000 u of the station. Police defend it.
- **Mass lock** (the time-skip drive won't engage): any non-station ship within 5,000 u,
  or the player is within 6,000 u of the station, or within 1.4 × radius of the planet
  or sun.

## 4. Flight model (`sim/flight.py`)

This is an arcade model, not Newtonian physics: velocity is always `fwd × speed`.

| Parameter | Kestrel (player) |
|---|---|
| Max speed | 60 u/s |
| Acceleration / braking | 30 u/s² / 45 u/s² |
| Max pitch rate | 1.4 rad/s |
| Max roll rate | 2.2 rad/s |
| Rate ramp | reaches max in 0.25 s while held; decays to 0 in 0.15 s when released |
| Time-skip speed | 1,500 u/s (J toggles; drops out on mass lock) |

NPCs use the same model with their own limits (§7), plus yaw for small final aiming
corrections (≤ 0.3 rad/s).

**Collisions:** bounding spheres between ships, and the hull test for the station (§5).

- Ship–ship: both take damage `2 × relative speed`, and the player bounces back 20 u.
- Planet surface: the player is destroyed. A warning appears at altitude < 10% of the radius.
- Sun: within 1.3 × radius, cabin heat rises 10/s; above 100 it drains 20 energy/s.
  Heat cools at 15/s outside that zone.

## 5. Docking (`sim/docking.py`)

- **Station:** 8-sided drum (radius 160, depth 200), rotating about its `fwd` axis at
  0.3 rad/s. The slot is 50 × 16 u, centered on the `+fwd` cap, with its long side along
  the station's `right` axis.
- `docking.check(player, station) -> Outcome` runs whenever the player's sphere
  touches the hull. In station-local coordinates:

| Condition | Value |
|---|---|
| In front of the slot | `local.z ≥ depth/2 − 10` and the point lies within the slot rectangle |
| Approach angle | `player.fwd · (−station.fwd) ≥ cos 12°` |
| Roll alignment | the angle between `player.right` and `±station.right` is ≤ 10° |
| Speed | ≤ 20 u/s |

Outcomes:

- **Docked:** all conditions met.
- **Scrape:** at the slot but misaligned. 40 damage to the fore shield, speed set to 0,
  and the player is pushed 30 u out.
- **Bump:** hit the hull elsewhere at ≤ 25 u/s. 10 damage, speed set to 0.
- **Crash:** hit the hull elsewhere at > 25 u/s. Damage `speed × 2.5`, which can be fatal.

- **Launch:** the player starts at `station.pos + station.fwd × 160` facing
  `station.fwd`, at speed 12, with the launch effect (RENDERING §8).
- **Docking computer** (equipment): an autopilot in 4 phases.
  1. Fly to the approach point `station.pos + station.fwd × 1,200`.
  2. Turn to face `−station.fwd`.
  3. Match roll with the station's spin.
  4. Approach at 15 u/s while correcting the line.

  Pressing any flight key or taking damage cancels it. Target: docks from 3,000 u in
  under 60 s. Only available in the safe zone.

## 6. Combat (`sim/combat.py`)

### Energy and shields (player)

| Parameter | Value |
|---|---|
| Energy bank | 200 max, recharges 5/s (10/s with an energy unit) |
| Fore and aft shields | 100 each, recharge 10/s each, paid from the energy bank |
| Damage routing | A hit from the front half (`local.z > 0`) goes to the fore shield, otherwise aft. Overflow goes to energy. Energy ≤ 0 destroys the ship |

NPCs have one shield value and one energy value, with no fore/aft split.

### Lasers

A shot hits if the target's bounding sphere intersects the aim ray within the range
(2,500 u). The ray is the ship's `fwd` axis, plus a 0.5° tolerance.

| Laser | Damage/shot | Shots/s | Heat/shot | Price | Tech |
|---|---|---|---|---|---|
| Pulse | 6 | 4 | 6 | (starting) | 1 |
| Beam | 7 | 8 | 4 | 1,200 | 4 |
| Lance | 12 | 8 | 4.5 | 4,500 | 10 |

Heat cools at 12/s. At 100 the laser overheats and won't fire again until heat drops
below 40. Each shot costs 1 energy. A replaced laser trades in at 50% of its price.

### Missiles and ECM

| Item | Values |
|---|---|
| Missile | speed 140, turn 1.4 rad/s, lifetime 20 s, 150 damage within 20 u; max 4 carried; 30 cr each |
| Lock-on | target selected (T), within 6° of `fwd` for 0.8 s → locked; M launches |
| Guidance | pure pursuit with a 0.4 s lead |
| ECM | 600 cr, tech 2; costs 40 energy; destroys every missile within 4,000 u; 3 s cooldown |

NPC missiles use the same rules. A warning shows on the status line, and the radar
marker turns `danger`.

## 7. Ships (`sim/entity.py`, meshes in RENDERING §6)

| Class | Role | Radius | Max speed | Pitch | Roll | Energy | Shield | Laser | Missiles | Bounty |
|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | player | 22 | 60 | 1.4 | 2.2 | 200 | 100/100 | per equipment | ≤ 4 | — |
| Moth | pirate (light) | 14 | 70 | 1.8 | 2.6 | 50 | 30 | pulse | 0 | 25 |
| Hound | pirate (heavy) | 24 | 52 | 1.1 | 1.8 | 140 | 60 | beam | 1 | 70 |
| Barge | trader | 34 | 34 | 0.6 | 1.0 | 160 | 40 | none | 0 | — |
| Warden | police | 20 | 76 | 1.6 | 2.4 | 140 | 80 | beam | 2 | — |
| Harrier | bounty hunter | 18 | 66 | 1.5 | 2.3 | 110 | 60 | beam | 1 | — |

20% of pirates are "wanted", with +50% bounty, shown in the target readout.

## 8. NPC behavior (`sim/ai.py`)

States: `CRUISE → ENGAGE ⇄ EVADE → FLEE`, plus `DOCK` and `DEPART`.

| State | Behavior | Exits |
|---|---|---|
| CRUISE | Fly toward a waypoint (station, or a far departure point) at 70% speed | Hostile and player within 4,000 u → ENGAGE; reached station → DOCK; reached departure point → despawn |
| ENGAGE | Steer toward target, fire when within aim cone, at 90–100% speed | Shield < 30% or passed within 300 u → EVADE (2–4 s); energy < 25% → FLEE |
| EVADE | Turn away from the target, full speed, random roll | Timer ends → ENGAGE |
| FLEE | Head directly away from the player at full speed | Distance > 9,000 → despawn |
| DOCK | Line up with the slot like the docking computer; disappear on entry | — |

- **Steering** (shared with the docking computer and missiles): take the target in local
  coordinates `l`. First roll so the target lies in the upper half of the vertical plane
  (drive `atan2(l.x, l.y)` toward 0). Then pitch to drive `atan2(l.y, l.z)` toward 0.
  Each rate is limited by the ship class and ramped like the player's.
- **Skill:** each spawn rolls `skill ∈ [0.3, 1.0]`. The aim point is offset by a random
  vector of length `(1 − skill) × 2 × target radius`, resampled every 0.5 s. NPCs fire
  only when the aim point is within `1.5° + (1 − skill) × 3°` of `fwd`.

**Hostility:**

- **Pirates:** hostile if the player carries cargo, otherwise with 50% chance.
- **Traders:** never attack. They flee when hit.
- **Police:** hostile to a Fugitive, and to anyone who attacks a non-hostile ship inside
  the safe zone. In that case the station launches 2 Wardens.
- **Bounty hunters:** hostile to Offenders (50%) and Fugitives (100%).

## 9. Spawning (`sim/spawner.py`)

Every 8 s of in-flight time (not while docked), roll for each type. At most 5 NPCs are
present at a time (excluding the station). New ships appear 4,000–6,000 u away, within
60° of the player's heading.

| Type | Probability per check (`g` = government 0–7) | Group |
|---|---|---|
| Pirate | `0.30 − 0.035·g` | 1–3 Moths, or 1 Hound + 0–1 Moth |
| Trader | `0.20` | 1 Barge |
| Police | `0.04 + 0.03·g` (doubled in the safe zone) | 1–2 Wardens |
| Hunter | 0.02 (Clean), 0.05 (Offender), 0.15 (Fugitive) | 1 Harrier |

During time-skip, checks run every 3 s instead, so long cruises still see traffic.

## 10. Economy (`world/economy.py`)

### Commodities

| id | Name | Base cr/t | Volatility | Produced by | Consumed by | Class |
|---|---|---|---|---|---|---|
| grain | Grain | 6 | 0.10 | Agrarian | Extraction, Industrial, Service | staple |
| water | Water ice | 4 | 0.10 | Extraction | Agrarian, Refinery | staple |
| textiles | Textiles | 11 | 0.10 | Agrarian | Service, High-Tech | goods |
| polymers | Polymers | 18 | 0.12 | Refinery | Industrial, High-Tech | goods |
| alloys | Alloys | 26 | 0.12 | Refinery | Industrial, Extraction | goods |
| parts | Machine parts | 40 | 0.12 | Industrial | Extraction, Agrarian, Refinery | goods |
| fuelcells | Fuel cells | 22 | 0.20 | Refinery | Agrarian, Service | goods |
| rare | Rare earths | 55 | 0.25 | Extraction | High-Tech, Industrial | goods |
| electronics | Electronics | 72 | 0.15 | High-Tech | Industrial, Service, Agrarian | luxury |
| medicine | Medicine | 48 | 0.15 | High-Tech | Extraction, Agrarian | luxury |
| art | Art & antiques | 120 | 0.30 | Service | High-Tech | luxury |
| arms | Restricted arms | 90 | 0.30 | Industrial | (government ≤ 1 pays +50%) | illegal |
| stims | Neural stims | 70 | 0.40 | High-Tech | Service | illegal |

### Prices

```
buy_price(c, s, day) = round(c.base
                             × (1 + E(c, s.economy))     # producer −0.35, consumer +0.35, else 0
                             × (1 + Wm(c, s.wealth))     # see below
                             × (1 + c.vol × n))          # n ∈ [−1, 1] from SplitMix64(seed, s.idx, day, c.idx)
sell_price = floor(buy_price × 0.92)
```

`Wm` (wealth modifier): luxury goods −10% in Poor systems and +10% in Rich ones; staples
+10% in Poor and −5% in Rich; 0 otherwise.

**Supply (tonnes available):** producer 20–60, neutral 6–24, consumer 0–8. Illegal goods
can be bought only where government ≤ 2. Selling them where government ≥ 3 adds 2 legal
points per tonne.

**Market memory:** buying or selling during a visit changes the quantity, and the price
by ±1% per 5 t traded (capped at ±15%). The changes are saved for the current system
and day and reset when the day changes.

**Units and capacity:** everything is in tonnes. The hold is 20 t (35 t with the
extended hold).

**Balance targets** (checked by `tests/test_balance.py`):

- For every system, the best trade to a neighbor within 7 ly yields 15–60% margin on the
  buy price.
- From the starting system with 120 cr, at least one profitable first trade exists.

## 11. Equipment (`world/equipment.py`)

| id | Name | Price | Min tech | Effect |
|---|---|---|---|---|
| fuel | Fuel | 3 cr/ly | 1 | refills up to 7.0 ly |
| missile | Missile | 30 | 1 | +1, max 4 |
| hold_ext | Extended hold | 400 | 1 | hold 20 → 35 t |
| beam | Beam laser | 1,200 | 4 | replaces the current laser |
| lance | Lance laser | 4,500 | 10 | replaces the current laser |
| ecm | ECM | 600 | 2 | see §6 |
| scoop | Fuel scoop | 525 | 5 | +0.25 ly/s within 1.5 × sun radius at speed > 20 |
| dockcomp | Docking computer | 1,500 | 9 | autopilot (C) in the safe zone |
| energy | Energy unit | 1,800 | 8 | energy recharge 5 → 10/s |

**New commander:** 120 cr, pulse laser, 3 missiles, 7.0 ly fuel, 20 t hold, docked at the
starting system on day 1.

## 12. Hyperspace

- Select a system on the chart. It must be within `fuel` ly (max 7.0).
- H starts a 3 s countdown in flight. It aborts if the player docks, and fails with a
  message if the player is mass-locked when it reaches zero.
- On a successful jump:
  - fuel −= distance;
  - day += 1;
  - legal points −= 3 (floor 0);
  - a new `Space` is created for the target system;
  - the player arrives at the arrival point (§3) with the jump effect.

## 13. Law (`world/player.py`)

| Status | Points | Consequences |
|---|---|---|
| Clean | 0 | — |
| Offender | 1–29 | Bounty hunters sometimes hostile. When docking where government ≥ 3, a fine of 15 cr × points is deducted if affordable, and points reset to 0 |
| Fugitive | ≥ 30 | Police and hunters always hostile. No fines offered, so points must decay |

| Offense | Points |
|---|---|
| First hit on a non-hostile ship | +5 (once per target) |
| Destroying a trader | +20 |
| Destroying police | +40 |
| Selling illegal goods where government ≥ 3 | +2 per tonne |

## 14. Rank

Destroying any ship adds 1 kill. Bounties are credited immediately.

| Rank | Kills |
|---|---|
| Unproven | 0 |
| Novice | 4 |
| Apprentice | 12 |
| Capable | 30 |
| Seasoned | 70 |
| Veteran | 150 |
| Ace | 300 |
| Paragon | 600 |

## 15. Death

When the player is destroyed: debris effect, then the game-over card, then "Load last
save" (autosaved at the last dock) or "Title". There's no insurance in v1.

## 16. Status-line messages (examples)

- "Mass locked"
- "Time-skip engaged"
- "Docking permitted" (entering the safe zone)
- "Missile lock"
- "Incoming missile" (`danger`)
- "Laser overheated" (`warn`)
- "Fuel scooping 4.3 ly"
- "Bounty: 25 cr"
- "Fined 75 cr"
- "Insufficient fuel"
- "Hold full" (`warn`)
