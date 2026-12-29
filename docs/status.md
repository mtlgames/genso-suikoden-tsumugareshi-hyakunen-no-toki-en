# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build is next (phases 0 setup, 1 recon, and 2 debug tool are done; phase 2 on 2026-12-29). No build yet.
- **Done:**
  - Phase 1 recon in `docs/re/` (archive, text, fonts, graphics survey), `tools/archive.py`, `tools/tex.py`, `glossary.md`.
  - Phase 2 debug tool (`docs/re/debug.md`):
    - `tools/debug/warp.py` + `tools/debug/scenes.tsv`: cold-boot PPSSPPHeadless warps for 29 distinct scenes (title, name entry, prologue dialogue, world map, home base & facilities, 4 towns, weapon & item shops, present/100y/200y/Zoe fields, battle results, pause menu & every submenu incl. config/controls and rulebook, movie playback, clear data prompt, 108-stars epilogue/credits), with RAM-flag proofs, duplicate-shot detection, and opt-in `--god`/`--noenc`/`--fast` (`FLG_DB_*`).
    - `tools/debug/save.py` + `tools/debug/save_layout.md` + `tools/debug/ppsspp_plain_save.ini` + game-written base save `tests/saves/base/NPJH50535DATA00/`: edits names, potch, levels, mode/location, flags, items/weapons, stress presets, and 4-word checksum (`0x8008..0x8018`); 3 edited saves (`test_world`, `test_home`, `test_stress`) verified via cold-boot Continue load.
    - `tools/debug/msgview.py`: renders any script (`14-77`) or EBOOT string in the game's live dialogue box (`0x08A6CC68`) with `TEXT <id>` coverage logging and cropped 2x contact sheets; also proved the built-in proportional single-byte Latin font live in-game.
    - `tools/debug/verify.py` (all 29 scenes + 3 edited saves + string viewer + `tools/check.py` exit 0) and `tests/test_debug.py`.
- **Key facts:** plain Shift-JIS; dialogue in data.dat 14-77 (15.6k unique lines, 380k characters; entries 13, 46, 52, 65 use the same header with 0 messages); ~3,400 strings in the EBOOT; built-in proportional single-byte Latin font verified in-game via `msgview.py`.
- **Next (phase 3 — Identity build):**
  - Write `tools/build.py` (checking `rom.sha1` first via `tools/check_rom.py`) that unpacks and repacks `data.dat`, decrypts/re-signs `EBOOT.BIN` (`pyeboot`), and patches the ISO (`iso9660.patch`) with no edits.
  - Prove byte-identical repack (`data.dat` identity + unmodified ISO identity test) in `tests/test_build.py` and verify `tools/smoke.py` boots `build/suikoden_tsumu_en.iso`.
  - Also investigate `INSDIR/DATA.DAT` (PGD memory-stick install copy) so an installed game does not serve Japanese data.
- **Later, from recon:** movies 3051-3067 need subtitles; map and model textures were not surveyed for signs.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). Input through `emu.py` is proven.
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own translation and takes only name spellings from it (D2); say so if you'd rather stop.
