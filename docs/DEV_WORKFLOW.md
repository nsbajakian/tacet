# Development workflow: sessions, models and effort

The goal is the lowest practical usage. Each session is one row of the table below:
start it fresh, do only its tasks, commit, then `/clear`. The repo and its docs carry all
context between sessions, so no chat history is needed.

## Cost basis (API list prices per million tokens, input / output)

| Model | Price | Use here |
|---|---|---|
| Haiku 5.5 | $0.10 / $0.50 | Fully specified, mechanical work: scaffolding, packaging, docs |
| Sonnet 5.5 | $2 / $10 | Default for almost all coding |
| Opus 5.5 | $4 / $20 | Judgment work: balance tuning, and debugging Windows issues you report but that can't be reproduced on the Mac |
| Fable 5.2 | $8 / $40 | Not needed for this project |

**Effort:** `low` for trivial edits, `medium` by default, `high` only for math, steering
and Win32 code that must be right the first time. Never use `xhigh` or `max` here.

## Rules that keep usage down

1. **One session = one row.** When it's done: tests green, commit, `/clear`.
2. **Read only what the prompt names.** Every prompt lists the exact doc sections.
   `CLAUDE.md` loads automatically and stays short.
3. **No subagents or workflows.** These tasks are small enough to do inline.
4. **Quiet test output:** use `pytest -q -x` and `ruff check --quiet`, and read only failures.
5. **Balance values go in TOML.** Any session that introduces a balance number adds it to
   its domain's schema and default file (BALANCE_CONFIG §3), never as a code constant.
6. **Escalate one step at a time.** If a task fails twice, raise the effort one level, or
   switch Sonnet to Opus, for that fix only. Then return to the row's setting.
7. **Windows checks happen on the Windows PC.** Rows marked 🪟 need you to run the app
   and the checklist in [TESTING.md](TESTING.md) §5 on Windows 11, then paste the results
   into the session. The repo must be on that PC: push it to a private GitHub repo or
   copy the folder.

## Sessions

| # | Roadmap tasks | Model | Effort | Read these | Notes |
|---|---|---|---|---|---|
| S1 | M0.1, M0.2, M0.3, M0.6: scaffold, theme, style-rule test, settings | Haiku 5.5 | medium | ROADMAP M0; ARCHITECTURE §1, §7; UI_STYLE §2–3; DECISIONS ADR-002 | Creates `.venv` |
| S2 | M0.4, M0.5, M0.12: `win32.py`, window startup, quiet features | Sonnet 5.5 | high | WINDOWS_INTEGRATION (all); ARCHITECTURE §3; UI_STYLE §5 Pause | Can't be tested on the Mac, so code carefully |
| S3 | M0.7–M0.11: menu strip, pools, loop and screens, input, messages | Sonnet 5.5 | medium | ARCHITECTURE §2–6; UI_STYLE §6; RENDERING §7 | |
| S3b | M0.14: balance config framework | Sonnet 5.5 | medium | BALANCE_CONFIG (all); DECISIONS ADR-011 | Must finish before S8 and S11 |
| S4 🪟 | M0.13: Windows pass and fixes | Opus 5.5 | medium | TESTING §5; WINDOWS_INTEGRATION | Paste the checklist results and any errors |
| S5 | M1.1–M1.3: math3d, camera, mesh | Sonnet 5.5 | high | RENDERING §1–6; TESTING §2 (math, camera, mesh rows) | |
| S6 | M1.4, M1.6: original meshes, model viewer | Sonnet 5.5 | high | RENDERING §6; DECISIONS ADR-007, ADR-008 | If mesh validation keeps failing: Opus 5.5 medium |
| S7 | M1.5, M1.7: wire renderer, bench | Sonnet 5.5 | medium | RENDERING §3–5, §7; TESTING §6 | |
| S8 | M4.1–M4.3: rng, names, galaxy | Sonnet 5.5 | medium | GAME_DESIGN §2; DECISIONS ADR-006 | Can run before M2 |
| S9a | M4.4, M4.4a–M4.4c: economy balance domain, market pricing, daily tick with production chains, trade flows | Sonnet 5.5 | high | ECONOMY §2–6, §12, §13 | The core of the economy; tests first |
| S9b | M4.4d–M4.4e, M4.5–M4.7: events, news and price memory, equipment, commander and law, save schema 2 | Sonnet 5.5 | medium | ECONOMY §7–10; GAME_DESIGN §11, §13, §14; ARCHITECTURE §7 | |
| S10 | M4.8: economy soak, interaction checks and tuning | Opus 5.5 | medium | ECONOMY §3, §5–7, §11; TESTING §2 (economy rows) | Tunes numbers in ECONOMY.md |
| S11 | M2.1–M2.5: entity, flight, space, scenery, flight screen | Sonnet 5.5 | medium | GAME_DESIGN §3, §4, §7; RENDERING §8 | |
| S12 | M2.6–M2.8: HUD and radar, time-skip, collisions | Sonnet 5.5 | high | UI_STYLE §4; RENDERING §9; GAME_DESIGN §3, §4 | |
| S13 | M3.1–M3.6: docking, launch, station hub, docking computer | Sonnet 5.5 | high | GAME_DESIGN §5, §8 (steering); UI_STYLE §5 Station | |
| S14 | M4.9–M4.17: market, chart with knowledge overlay, hyperspace, saves in the app, status, bulletin, rest, economy test tools | Sonnet 5.5 | medium | UI_STYLE §5; GAME_DESIGN §12; ECONOMY §4, §8–9; ARCHITECTURE §4, §7 | Large: split at M4.12 if the session runs long |
| S15 | M5.1–M5.2: lasers, targeting, missiles, ECM | Sonnet 5.5 | medium | GAME_DESIGN §6 | |
| S16 | M5.3–M5.4: AI state machine, spawner | Sonnet 5.5 | high | GAME_DESIGN §8, §9 | |
| S17 | M5.5–M5.8: police and law in flight, Barge shipments and convoy fee, destruction, soak test, combat test tools | Sonnet 5.5 | medium | GAME_DESIGN §13, §15; ECONOMY §6; RENDERING §8 (debris); BALANCE_CONFIG §4–5 | |
| S18 | M6.1–M6.5: outfitting, scoop and heat, options, help, icon | Sonnet 5.5 | medium | GAME_DESIGN §4, §11; UI_STYLE §5–7 | |
| S19 | M6.6: balance pass | Opus 5.5 | medium | GAME_DESIGN (all); your playtest notes | Paste your notes |
| S20 🪟 | M6.7: full Windows checklist and fixes | Opus 5.5 | medium | TESTING §5 | Paste the checklist results |
| S21 | M7.1–M7.4: README, launcher, exe build, release tag | Haiku 5.5 | medium | ROADMAP M7; WINDOWS_INTEGRATION §9 | Final 🪟 check of the exe by you |

**Optional review:** run `/code-review low` at the end of S4, S13 and S17 with Sonnet 5.5.
Skip it if those milestones' tests and play checks passed cleanly.

S8–S10 (including S9a and S9b) depend only on S1 and S3b, so they can run any time after S3b, including in parallel in
another session.

## Prompt template

Every session prompt follows this shape:

```
Session S<n> (docs/DEV_WORKFLOW.md). Implement ROADMAP tasks <ids>.
Read only: CLAUDE.md (auto), ROADMAP.md rows <ids>, <doc sections from the table>.
Use .venv (Python 3.14). Done when each task's acceptance criteria are met,
`pytest -q -x` and `ruff check --quiet` pass, and changes are committed with task IDs
in the message. Do not start other sessions' tasks. End with a 3-line summary and
anything I must check by hand.
```

## Session prompts

Copy the one for the next session. Set the model and effort first, in the app's model
menu (`/model` in the CLI).

**S1** (Haiku 5.5, medium)

```
Session S1 (docs/DEV_WORKFLOW.md). Implement ROADMAP tasks M0.1, M0.2, M0.3, M0.6.
Read only: ROADMAP.md section "M0", docs/ARCHITECTURE.md §1 and §7, docs/UI_STYLE.md
§2–3, docs/DECISIONS.md ADR-002. First create the venv:
`python3.14 -m venv .venv && .venv/bin/pip install -e . --group dev`.
Done when each task's acceptance criteria are met, `.venv/bin/pytest -q -x` and
`.venv/bin/ruff check --quiet` pass, and changes are committed with task IDs in the
message. Do not start other sessions' tasks. End with a 3-line summary.
```

**S2** (Sonnet 5.5, high)

```
Session S2 (docs/DEV_WORKFLOW.md). Implement ROADMAP tasks M0.4, M0.5, M0.12.
Read only: ROADMAP.md rows M0.4, M0.5, M0.12; docs/WINDOWS_INTEGRATION.md;
docs/ARCHITECTURE.md §3; docs/UI_STYLE.md §5 "Pause". The Windows code can't run on this
Mac: write it to the doc exactly, keep every call guarded, and make the macOS path run.
Done when acceptance criteria that can be checked on macOS pass, `.venv/bin/pytest -q -x`
and `.venv/bin/ruff check --quiet` pass, and changes are committed with task IDs. List
which W-checklist items I must verify on Windows.
```

**S3 onward:** fill in the template from the table row. Paste checklist results or
playtest notes into the 🪟 and Opus sessions.
