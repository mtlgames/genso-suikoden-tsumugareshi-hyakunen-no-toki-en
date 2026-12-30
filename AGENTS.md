# Genso Suikoden: Tsumugareshi Hyakunen no Toki (PSP) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `~/.claude/plugins/marketplaces/retro-translation/skills/translate-retro-game/SKILL.md`). `python tools/skill.py` prints its folder; `python tools/skill.py X.py ...` runs one of its scripts. Read SKILL.md before ROM, text or QA work.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py`  -> build/suikoden_tsumu_en.iso (checks `rom.sha1` first). Add `--identity --smoke` for the no-edit rebuild, byte comparisons and cold boot.
- Markers:  `python -X utf8 tools/marker.py --tour` -> build/suikoden_tsumu_marker.iso and work/qa/marker/. Then `python -X utf8 tools/marker.py --verify`. Width and insertion notes in docs/re/markers.md.
- Text:     `python -X utf8 tools/batches.py lint | fix FILE.tsv | fit "text" --id ID`; reviews `tools/review.py` (`story` -> `fixes` -> `apply` -> `verdicts`; a text edit needs a new review of its chapter); menu labels in the game `tools/debug/pilot.py`; graphics labels `tools/gfx.py all` / `--check` (from `gfx/*.tsv`); phase 6 gate `tools/phase6.py`
- Movies:   subtitles in `movies/subs.tsv`, held to the voices in `movies/speech.tsv`; `tools/subtitles.py check | sheet ID OUT.png` (needs ffmpeg with libx264); in-game shots `tools/debug/movies.py [ID..]`; phase 7 gate `tools/phase7.py`
- Check:    `python -X utf8 tools/check.py`  (tests, lint, graphics, subtitles, reviews, final-text scans in `tools/textgate.py` with `docs/jp_left.tsv`; the pre-commit hook runs this)
- QA:       `python -X utf8 tools/phase8.py` (phase 8 gate); after a new build `phase8.py tour` (all tours, about 90 min, skips what is current), `phase8.py manifest`, `phase8.py review` (codex verdicts). What each tour shows: docs/re/debug.md
- Smoke:    `python -X utf8 tools/smoke.py` (built ISO, cold boot to the title menu); `tools/smoke.py rom` does the original
- Emulator: `python -X utf8 tools/skill.py emu.py IMAGE --out work/qa/NAME --route-str "1500 -;30 start;500 -" --sheet` (never pipe it: the exit code is the result)
- Warp:     `python -X utf8 tools/debug/warp.py regen tools/debug/scenes.tsv --out work/states --jobs 3 --resume --make-test-saves` (cold-boot states + proof shots + edited-save checks); single scene: `warp.py run SCENE --out DIR [--god --noenc --fast]`; save editor: `tools/debug/save.py`; string viewer: `tools/debug/msgview.py`; all-in-one check: `tools/debug/verify.py`; never ask the user to play to a scene
- Release:  `python -X utf8 tools/release.py` (phase 9; patch + verify; never publish without the user)
- Clean:    `python -X utf8 tools/skill.py clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes). Never copy skill scripts into `tools/`: the skill updates and phase 0's check fails on a stale copy
- Fresh clone or after a clean: `git config core.hooksPath tools/hooks`; `python -X utf8 tools/skill.py iso9660.py x ROM work/iso` (the archive and texture tests skip without it)

## Paths
- Original ISO: `rom/Genso Suikoden - Tsumugareshi Hyakunen no Toki.iso` (NPJH50535; gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`; paths in `tools/paths.py`).
- Emulator: PPSSPP v2.0.2 in `tools/ppsspp/` for playing (`tools/skill.py fetch_emu.py ppsspp`, https://github.com/hrydgard/ppsspp/releases/download/v2.0.2/PPSSPP-v2.0.2-Windows-x64.zip; gitignored, default settings). QA runs use the shared PPSSPPHeadless fork qa-4 (`fetch_emu.py ppsspp-headless`).
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- The opening movie is skipped by holding Start (~30 frames); a 6-frame tap, circle and cross are ignored.
- Keep commands quick: run independent slow jobs side by side; a check script should finish in about a minute. Leave `EMU_SLOTS` alone: other projects share the machine.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
