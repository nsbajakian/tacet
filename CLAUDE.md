# CLAUDE.md

A small, quiet wireframe space-trading game (*Tacet*) in Python 3.14 + tkinter for
Windows 11. Start with [PLAN.md](PLAN.md); the work is ordered in [ROADMAP.md](ROADMAP.md).

## Commands

```bash
python -m pip install -e . --group dev   # setup (venv recommended)
install.cmd                              # Windows: create .venv and set up
python -m tacet --debug                  # run with fps overlay
python -m tacet --viewer                 # model viewer
python -m tacet --bench                  # performance scene
pytest                                   # headless tests
pytest -m tk                             # Tk smoke tests (needs a display)
ruff check . && ruff format --check .
```

On macOS, tkinter for Homebrew Python needs `brew install python-tk@3.14`; the
python.org installer includes it.

## Rules

- **Runtime dependencies:** `platformdirs` only. Adding another needs an ADR in
  `docs/DECISIONS.md` (see ADR-002). Dev tools go in dependency groups.
- **Colors** come from `theme.py` tokens; no hex literals anywhere else (a test enforces it).
- **Layering:** `world/`, `sim/`, `render/math3d.py`, `render/camera.py` and
  `render/mesh.py` never import tkinter. `sim` and `render` don't import each other;
  `screens/flight.py` connects them.
- **Win32:** all calls live in `win32.py`, are no-ops off Windows, and never raise.
- **Original content only** (ADR-007): never copy names, meshes, tables, text or
  algorithms from Elite, Oolite or other games. Invent new ones.
- **Balance values** (flight, ships, combat, AI, spawns, docking, system, travel, law,
  ranks, equipment, start, galaxy, economy) live only in `src/tacet/data/balance/*.toml`
  with typed schemas in `src/tacet/balance/schema/` (see `docs/BALANCE_CONFIG.md`). Pass
  `Balance` parts in; never hard-code them or read them from globals. Changing a default
  means updating the matching table in GAME_DESIGN or ECONOMY.
- **Design numbers** live in `docs/GAME_DESIGN.md`. When code changes a number,
  update the doc in the same commit.
- **Determinism:** generated content uses `world/rng.py` (SplitMix64), not `random`.
  `random` is fine for cosmetic effects.
- **Pixels:** every layout constant is multiplied by `app.S`. No hard-coded positions
  that ignore it.
- **Quiet:** no sound, no flashing or blinking, nothing brighter than the `text` token.
- Commit messages reference roadmap task IDs, e.g. `M2.6: radar stalks and role colors`.

## Docs

`docs/ARCHITECTURE.md` (modules, interfaces, loop, save format),
`docs/WINDOWS_INTEGRATION.md` (DWM/DPI calls), `docs/RENDERING.md` (3D math, pools),
`docs/GAME_DESIGN.md` (mechanics and numbers), `docs/ECONOMY.md` (economy simulation),
`docs/BALANCE_CONFIG.md` (tunable values and test tools), `docs/UI_STYLE.md` (palette, layout,
screens, controls), `docs/TESTING.md` (tests and the Windows checklist),
`docs/DECISIONS.md` (ADRs), `docs/DEV_WORKFLOW.md` (model, effort and prompt per session).
