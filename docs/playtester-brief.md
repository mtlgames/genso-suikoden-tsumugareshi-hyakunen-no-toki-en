# Playtester brief - Genso Suikoden: Tsumugareshi Hyakunen no Toki (PSP)

You play a translated build turn by turn and report what a player would trip over. Play only: no edits to the
repo, no git, no subagents. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, so it survives if your run stops early; then return the whole report
as your final message. If the write is refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM (build under test: `build/suikoden_tsumu_en.iso`), a session dir of your own, and a goal. Optional:
  `--sav` (a stage save) or `--state` to start near the scene (all states in `work/qa/en/` were built on the current
  release candidate ISO). If the session is already initialized (step `0000.png` exists), read `0000.png` first and
  continue from there without re-initializing.
- Turn budget (default 60-80 calls). Stop at the goal or the budget, whichever comes first.
- Genre notes from this file's last section, and `glossary.md` for names.
- `docs/bugs.md` if it exists: known bugs. Don't report an open one again; do report a ticked one that is back.

## The loop
```
python -X utf8 tools/skill.py play.py SESSION --rom ROM --wait 900       # once: cold boot, step 0000 (if not already started)
python -X utf8 tools/skill.py play.py SESSION circle                     # press Circle, wait 60 frames
python -X utf8 tools/skill.py play.py SESSION "right*45"                 # hold right 45 frames (walk)
python -X utf8 tools/skill.py play.py SESSION circle circle circle --gap 150 --every 50   # cutscene: several pages, sheets
python -X utf8 tools/skill.py play.py SESSION --back 2                   # undo 2 steps (wrong choice, stuck)
```
Each call prints one PNG path (or sheet paths + final PNG). Read that PNG, then decide the next press. Never read a
PNG in the same batch of tool calls as the command that makes it.
- **PSP buttons (`play.py`):** `circle` (Confirm / Talk / Advance dialogue), `cross` (Cancel / Back), `triangle`
  (World Map Full View / Town & HQ Facility List), `square`, `start` (Pause Menu on World Map / HQ / Field; hold
  `start*30` to skip an FMV movie), `select`, `up`, `down`, `left`, `right`, `ltrigger`, `rtrigger`.
- One to four presses per call. Batch presses only on a screen you understand; on a new screen, press once and look.
- Typed text: if a box is still filling, call again with `--wait 60`. A press while text types often completes the
  page instead of advancing; check the next shot before pressing again.
- Long dialogue and cutscenes: batch `circle` presses with a `--gap` long enough for a page to type out, plus
  `--every` so no page goes unread (sheets of 12 frames each; read all of them). Size the batch to end inside the
  scene: extra presses run on into the next menu and pick its default.
- `--back` then a replay reuses the step numbers and overwrites that step's shot: note an issue before undoing.
- Stuck (same screen 3 calls in a row after different inputs): try `cross`, `start`, `triangle`, then `--back` and
  take another path. Note it in the report if a real player would get stuck too.

## Watch for (each shot)
- Japanese left on screen (EXCEPT the title logo 幻想水滸伝 紡がれし百年の時, which stays Japanese per D14, and PSP
  system dialogs); garbage or missing glyphs; text clipped by or spilling out of its box; a line cut mid-word, a page
  ending mid-sentence, an empty box where text belongs.
- English that reads wrong: typos, a name that differs from `glossary.md`, a menu label that doesn't say what the
  option does (check by choosing it), a choice whose answer doesn't match the question.
- Freezes, black screens, a cursor that doesn't move, input that does nothing.

## Genre notes (Suikoden: Tsumugareshi Hyakunen no Toki)
- **Confirm:** `circle`. **Cancel:** `cross`. **Menu:** `start`. **Facility List / Map Overview:** `triangle`.
- **Tabs:** `ltrigger` / `rtrigger` switch tabs in menus, shops, and status screens.
- **Skipping movies:** Hold `start*30` (a 6-frame tap, `circle`, and `cross` are ignored during movies). Note: voiced
  movies (3052-3065) have burned-in English subtitles; the sung opening movie (3051) and ending songs (3066-3067) are
  intentionally unsubtitled (D17).
- **Name Entry:** Custom English keyboard with ABC / abc / 123 pages (`ltrigger`/`rtrigger` or Select switches pages;
  Confirm finishes). Hero name max 12 letters, Army 16, Headquarters 10 (the game appends " Fortress").
- **Known intentional behaviour (not bugs):**
  - Title logo stays Japanese (D14); only the menu buttons below it are English.
  - Button icon prompts stay tight (`RMembers`, `L/RSwitch`) as in the original (D23).
  - PSP firmware dialogs (Save/Load/Install system UI) follow the emulator language.
  - Wide gap after `.` and between `.` of `...` is the original engine's spacing.
  - Some debug-warped states start with generic party/items (`Hero`, potch 50,000, stocked items). Judge the UI,
    dialogue, menus, flow, and gameplay — not the warped starting stats.
- Once per new menu, open each entry and back out; read every dialogue page.

## Report
### Route
What you reached, steps used, last step number (so the controller can resume from `SESSION/NNNN.ppst`).
### Issues
Most severe first, one checklist line each (the controller files them with `play.py --export`):
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown`. Cite the step whose shot shows it
(`step 0038-0050` for a range). Severity: `blocker` (freeze, can't progress), `text` (Japanese, overflow, garbage,
wrong name), `wording` (reads badly, misleading). If no issues were found, write `None`.
### Notes
Controls and screens learned, for the next playtester.
