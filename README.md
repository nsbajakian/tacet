# Tacet

A small, quiet wireframe space-trading game for Windows 11,
written in Python 3.14 with tkinter.

Status: planning. Nothing is implemented yet.

## Install (Windows)

Install Python 3.14 from python.org (with "tcl/tk and IDLE" and the py launcher), then
double-click `install.cmd` or run it from a prompt in the repository folder:

```bat
install.cmd             :: .venv with the game and dev tools
install.cmd -NoDev      :: game only
install.cmd -Recreate   :: delete .venv and start over
.venv\Scripts\python -m tacet
```

## Docs

- [PLAN.md](PLAN.md): goals, constraints, key decisions
- [ROADMAP.md](ROADMAP.md): milestone and task breakdown
- [docs/](docs/): architecture, Windows integration, rendering, game design, UI style,
  testing and decision records
