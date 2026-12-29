# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build next. Phases 0 through 4 passed. The current ISO is the unedited Japanese identity build.
- **Done:**
  - Phase 1 recon in `docs/re/` (archive, text, fonts, graphics survey), `tools/archive.py`, `tools/tex.py`, `glossary.md`.
  - Phase 2 debug tool (`docs/re/debug.md`):
    - `tools/debug/warp.py` + `tools/debug/scenes.tsv`: cold-boot PPSSPPHeadless warps for 29 distinct scenes (title, name entry, prologue dialogue, world map, home base & facilities, 4 towns, weapon & item shops, present/100y/200y/Zoe fields, battle results, pause menu & every submenu incl. config/controls and rulebook, movie playback, clear data prompt, 108-stars epilogue/credits), with RAM-flag proofs, duplicate-shot detection, and opt-in `--god`/`--noenc`/`--fast` (`FLG_DB_*`).
    - `tools/debug/save.py` + `tools/debug/save_layout.md` + `tools/debug/ppsspp_plain_save.ini` + game-written base save `tests/saves/base/NPJH50535DATA00/`: edits names, potch, levels, mode/location, flags, items/weapons, stress presets, and 4-word checksum (`0x8008..0x8018`); 3 edited saves (`test_world`, `test_home`, `test_stress`) verified via cold-boot Continue load.
    - `tools/debug/msgview.py`: renders any script (`14-77`) or EBOOT string in the game's live dialogue box (`0x08A6CC68`) with `TEXT <id>` coverage logging and cropped 2x contact sheets; also proved the built-in proportional single-byte Latin font live in-game.
    - `tools/debug/verify.py` (all 29 scenes + 3 edited saves + string viewer + `tools/check.py` exit 0) and `tests/test_debug.py`.
  - Phase 3 identity build (2026-12-29) in `tools/build.py`, `tools/archive.py` and `tests/test_build.py`. All 13,031 entries rebuilt directly from the dump. The archive and ISO matched byte for byte (ISO SHA-1 `0fabef0bd8ad9fa5782f9fc9c25dd61728bc6e2c`). Cold boot reached the title menu. A separate relocation test proved entry 6 can move and use new gzip streams. See `docs/re/archive.md`.
  - Phase 4 extraction (2026-12-29). `python -X utf8 tools/extract.py --check` passed on the original ISO and pinned local `work/re/EBOOT.ELF`. 67 JSON banks in `script/`, 17,002 messages plus 3,926 EBOOT targets, all 20,928 rows byte-exact, 22,505 pointer slots. All 13,031 unpacked entries and ELF scanned for kana and glossary names. See `docs/re/text.md` for coverage, exclusions, controls and offsets. `tools/check.py` passed 19 tests.
  - `msgview.py --ids s14_0000,e2326e0,e235214,e248a54,e19737c` accepts JSON IDs. Verified all five in `work/qa/extract_view_final/sheet.png`, including the FA B1 glyph 﨑 and a literal [15].
- **Next (phase 5):** Read the skill's marker, width gate and PSP notes. Test the game's proportional ASCII font and wrapper in each native box, build markers, refine the broad database groups, measure widths with proof shots and pass `boxes.py`. Preserve control codes and all references. Exclude `data` rows from edits. Check the `keep` labels in context. See `docs/re/text.md` for the limits of the phase 4 scan.
- **Before marker QA:** The identity build preserves the signed executable and install package unchanged. Installed asset precedence needs a separate test once markers exist. Plan for archive growth because the current ISO writer appends the entire archive if it grows.
- **Later, from recon:** movies 3051-3067 need subtitles; map and model textures were not surveyed for signs.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). Input through `emu.py` is proven.
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own translation and takes only name spellings from it (D2); say so if you'd rather stop.
