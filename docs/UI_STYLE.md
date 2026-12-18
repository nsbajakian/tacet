# UI and visual style

## 1. Principles

1. **Blend in:** sit next to Outlook in dark mode without drawing the eye. No element is
   brighter than Outlook's own body text.
2. **Muted:** low-saturation colors only. Color means something (state or role) and is
   never decoration.
3. **Still:** no flashing, blinking or pulsing. Alerts change a color or add a glyph and
   stay steady.
4. **Dense but legible:** monospaced 9 pt text, about 55 columns × 22 rows in the canvas area.
5. **Keyboard first:** every action has a key. The mouse is optional.

## 2. Palette (`theme.py`)

Only `theme.py` may contain hex colors. Everything else refers to tokens, and a test
enforces this (TESTING §2).

| Token | Hex | Use |
|---|---|---|
| `bg` | `#1f1f1f` | Window, viewport, title bar caption |
| `surface` | `#262626` | Menu strip, dashboard background, selected list row, window border |
| `line` | `#363636` | Dividers, bar tracks, radar ring, inactive outlines |
| `dim` | `#5c6168` | Stars, secondary text, far contacts, labels, debris |
| `wire` | `#8b9098` | Ship wireframes, bars, primary HUD strokes |
| `text` | `#c4c4c4` | Main text, title bar text, menu text |
| `accent` | `#6f8fae` | Selection marker, police, target bracket, player-related highlights |
| `ok` | `#7d977d` | Station marker, "docking permitted", full shields |
| `warn` | `#ad9a68` | Sun, low fuel, overheating, hold full, Offender |
| `danger` | `#a66a62` | Hostiles, missiles, critical energy, Fugitive |

The test computes WCAG contrast against `bg` and requires `text` ≥ 7:1, `wire` ≥ 4.5:1
and `dim` ≥ 2.5:1. `text` must also be no brighter than `#d0d0d0`. Saturation of all
tokens must be ≤ 30% (HSL).

**Radar and target colors by role:**

| Role | Color |
|---|---|
| Trader | `wire` |
| Pirate or any hostile | `danger` |
| Police | `accent` |
| Hunter | `warn` |
| Station | `ok` |
| Missile | `danger` |
| Canister | `dim` |

**Menu colors** (self-drawn popups, `ui/popup.py`, ADR-013):

| Part | Token |
|---|---|
| Background | `surface` |
| 1 px border, hover row, separators | `line` |
| Item text, check marks | `text` |
| Shortcuts, disabled items | `dim` |

## 3. Typography

| Role | Windows | macOS (dev) | Fallback |
|---|---|---|---|
| Menu strip | Segoe UI 9 | SF / system 12 | TkDefaultFont |
| HUD, screens | Cascadia Mono 9 | Menlo 11 | Consolas 9, then Courier New 9, then TkFixedFont |
| Title wordmark | Cascadia Mono 12, letter-spaced (drawn one glyph at a time) | Menlo 15 | mono fallback |

Resolve fonts once with `tkinter.font.families()`. Measure the actual character width
and line height (`font.measure("M")`, `metrics("linespace")`); layouts use those values,
not assumed pixels.

## 4. Layout (at S = 1; multiply by S)

The client area is about 398 × 368 on Windows 11. Layout code takes the actual client
size and gives any difference to the viewport.

```
y=0    ┌──────────────────────────────────────────────┐
       │ Game  View  Help              Varesh · Day 14│  menu strip, 20 px, surface
y=20   ├──────────────────────────────────────────────┤  ── canvas starts (canvas y = 0)
       │                                              │
       │               3D viewport                    │  236 px, bg
       │                    ┼                         │  crosshair at center, dim
       │                                              │
y=256  ├──────────────────────────────────────────────┤  1 px divider, line
       │ SPD ▬▬▬▬▬▭▭▭      ╭─────╮       FUEL  6.2 ly │
       │ FSH ▬▬▬▬▬▬▬▭     ╱   ·   ╲      CR   1,204  │
       │ ASH ▬▬▬▬▬▬▬▬    │  ·  ▫   │     MSL ■■■□    │  dashboard, 96 px, surface
       │ NRG ▬▬▬▬▬▬▭▭     ╲   ▲   ╱      TGT Moth 1.8k│
       │ LAS ▬▭▭▭▭▭▭▭      ╰─────╯       J M S    (◦) │
       │ TMP ▭▭▭▭▭▭▭▭                                │
y=352  ├──────────────────────────────────────────────┤
       │ Docking permitted                            │  status line, 16 px, bg
y=368  └──────────────────────────────────────────────┘
```

### Dashboard details (canvas coordinates relative to the dashboard's top)

| Element | Geometry | Rules |
|---|---|---|
| Bars (6 rows) | labels at x 8, bars x 40–124, height 6 px, rows every 15 px starting at y 9 | Track `line`, fill `wire`. Shields and energy: fill `warn` below 30%, `danger` below 15%. Laser and cabin heat: `warn` above 70%, `danger` above 90%. Speed: always `wire`; while time-skip runs the bar is full and a `dim` tick marks the throttle speed |
| Radar | circle center (W/2, 48), radius 42 | Ring `line`. A 40° forward wedge from the center in `line`. Contacts per RENDERING §9 |
| Readouts | right column, x from W − 126 | `dim` labels, `text` values. FUEL turns `warn` below 2 ly. MSL shows 4 squares (filled = carried); the locked one is `accent` |
| Target line | `TGT <class> <dist>` | Distance as `840`, `1.8k`, `12k`. Hostile targets in `danger` |
| Flags | `J` time-skip active, `M` mass locked, `S` in safe zone | `dim` when off, `text` when on, `S` in `ok` |
| Compass | circle radius 10 at (W − 18, 78) | Ring `line`, dot `accent` (filled = ahead, hollow = behind) |

### Viewport overlays

| Element | Rules |
|---|---|
| Crosshair | 4 short segments (6 px, 3 px gap) around the center, `dim` |
| Target bracket | 4 corner ticks around a visible target, 6 px, `accent` (hostile `danger`) |
| Altitude warning | text `ALT` at the top right in `warn` when near the planet |
| View label | `REAR` at the top left in `dim` while in rear view |

## 5. Screens

All screens other than flight draw in the 332 px canvas area (viewport + dashboard +
divider). They use the mono font, a 6 px left margin, and one row ≈ 15 px. Lists show
the selected row with a `▸` in `accent` and a `surface` background. Esc goes back.

### Title

```
                    T A C E T                    (wire, letter-spaced)

               [slowly rotating ship]            (wire; static with reduced motion)

                  ▸ New game
                    Continue                     (dim if no save)
                    Quit

                                        v1.0     (dim)
```

**New game** prompts for a commander name: a `tk.Entry` placed on the canvas with
`bg=surface`, `fg=text`, `insertbackground=text`, `relief=flat`, and
`highlightthickness=1` (`highlightcolor=line`).

### Station (docked hub)

```
 VARESH STATION                             Day 14
 Refinery · Rich · League · Tech 8 · 3.1 bn
 A quiet refinery world noted for its glass storms.
 ────────────────────────────────────────────────
  ▸ Launch
    Market
    Bulletin
    Outfitting
    Chart
    Status
    Rest one day (2 cr)
    Save
 ────────────────────────────────────────────────
 Credits 1,204   Fuel 6.2 ly   Legal Clean
```

### Market (F3; read-only in flight)

```
 MARKET · Varesh · Day 14            Hold 12/20 t
 Commodity        Buy  Sell  Stock     Held
 ▸Grain             8     7  ▃ 14 ▼      4
  Water ice         5     4  ▁  2 ▲      ·
  Textiles         12    11  ▅ 20 ·      ·
  …                                              (13 rows)
 ────────────────────────────────────────────────
 Grain  ▁▂▂▃▅▆▆▇  Best known: Ostrin 14 · 3d
 Buy 10 t = 87 cr (avg 8.7)       Paid 6/t
 Credits 1,204    ←/→ qty   Enter buy   Del sell
```

- Illegal goods have a `danger` dot after the name.
- Held goods show a profit hint: sell price minus average paid, in `ok` or `danger`.
- ←/→ sets the quantity (1, 5, 10, max). Enter buys; Delete or Backspace sells.
- Stock shows a 0–2T bar plus tonnes. The trend arrow compares mid price with yesterday
  (`▲` in `warn`, `▼` in `ok`, `·` in `dim`).
- The detail line for the selected commodity shows an 8-day sparkline (`dim`) and the
  best remembered sell price within 7 ly, with its age (ECONOMY §9).
- The quote line previews the marginal total before you confirm (ECONOMY §4).

### Bulletin

Up to 10 one-line items, newest first: shortages, surpluses, halted production, event
news and rumors (ECONOMY §8). Text uses the `text` token; system names use `accent`;
shortage words use `warn`. Read-only; Esc goes back.

### Outfitting

Same table format: `Item  Price  Status`. Status is `Fitted`, `3/4`, `Tech 9` (`dim`,
not available here) or blank. Enter buys.

### Chart (F2)

```
 ┌───────────────────── chart ────────────────────┐
 │ ·    ·  ·      ·   ·    ·     ·   ·   ·      · │   galaxy: 100×50 ly → 384×192 px
 │   ·     ·  ( + )  ·   ·    ·    ·      ·  ·    │   current: + in accent; range circle in line
 │ ·   ·    ·   ◦  ·    ·      ·   ·    ·   ·     │   cursor: ◦ ring in text
 └────────────────────────────────────────────────┘
 Ostrin  Agrarian · Poor · Warlord · Tech 4
 4.6 ly · in range                     Enter: set target
 Z zoom   ←↑↓→ select   Esc back
```

- Z toggles a 4× zoom centered on the current system.
- Arrow keys move to the nearest system within a 45° cone in that direction.
- The jump target, once set, is drawn as a small `accent` diamond.
- Systems with a known event show a `!` in `warn` beside the dot.
- The info panel adds `seen Nd ago` (or `never`), plus up to 3 remembered trade
  opportunities from the current system, in profit per tonne with their age
  (ECONOMY §9).

### Status (F4)

Shows the commander name, rank, kills, legal status, credits, fuel, laser, equipment
list and cargo list. Two columns, read-only.

### Pause

The whole canvas is filled with `bg`, with `Paused` centered in `dim`. The quiet key and
focus-loss pause both use this card, so taskbar and Alt-Tab previews look blank.

### Game over

`Ship lost`, then a list: `Load last save` / `Title`.

## 6. Menu strip (`ui/menubar.py`)

- A 20 px `Frame` (`bg=surface`) holding `Label`s with 8 px padding: **Game**, **View**,
  **Help**. A right-aligned context label (`dim`) shows `System · Day N`.
- Hovering a label sets its background to `line`. Clicking it opens a self-drawn popup
  (`ui/popup.py`, ADR-013) just below the label; clicking the label again, clicking
  anywhere else, moving the window or switching apps closes it. The popup is a
  borderless window styled like VS Code's dark menus: 1 px border, 4 px top and bottom
  padding, a 26 px check column, the shortcut right-aligned in `dim`, and a full-width
  hover row. While a menu is open, hovering another label switches
  to that menu.
- Keyboard:
  - Alt alone opens Game.
  - Alt+G, Alt+V and Alt+H open their menus. Handle these on `<Alt-KeyPress-g>` etc.,
    and return `"break"` so the Windows system menu doesn't open.
  - Esc closes a menu, and so does Alt alone while one is open.
  - Menus opened from the keyboard highlight their first item. ↑/↓ move (skipping
    disabled items), ←/→ switch menus, Enter or Space runs the item. Other keys close
    the menu and then act as usual.
- Opening a menu pauses the simulation, and closing it resumes.

| Menu | Items |
|---|---|
| Game | New game… · Continue · Save (only when docked) · ─ · Quit  `Ctrl+Q` |
| View | ☐ Always on top · ☐ Reduced motion · ☑ Pause when inactive · ☐ Show frame rate |
| Help | Controls  `F1` · About |

## 7. Controls

| Key | Action | Context |
|---|---|---|
| W / S | Pitch down / up (plane-style: S pulls the nose up) | flight. Settings option `invert_pitch` |
| A / D | Yaw left / right | flight |
| Q / E | Roll left / right | flight |
| ↑ / ↓ | Throttle up / down | flight |
| Space | Fire laser | flight |
| T | Cycle target (nearest first) | flight |
| M | Launch missile at locked target | flight |
| X | ECM | flight |
| J | Toggle time-skip drive | flight |
| H | Hyperspace to the chart target | flight |
| C | Toggle docking computer | flight, safe zone |
| V | Front / rear view | flight |
| F1 | Help | any |
| F2 | Chart | flight, docked |
| F3 | Market | flight (read-only), docked |
| F4 | Status | flight, docked |
| Esc | Back / close | screens |
| P | Pause | any |
| `` ` `` or Pause/Break | **Quiet key:** pause and minimize | any |
| Ctrl+Q | Quit (saves settings; game saves happen only when docked) | any |

Letter keys are case-insensitive. All keys can be remapped in `settings.json` (no UI in v1).

## 8. Motion and timing

- Text never animates. Counters update in place.
- Transitions are instant (cut), except the launch and jump effects (RENDERING §8),
  which reduced motion replaces with a 0.5 s blank.
- The radar sweep is static. There's no rotating sweep line.
