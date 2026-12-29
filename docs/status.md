# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator is next. Phases 0 through 7 passed. `tools/build.py` builds the English ISO.
- **Done:**
  - Phases 1-5: recon, debug tool, identity build, extraction, marker build. Notes in `docs/re/` (index: `docs/re/README.md`), decisions in `docs/decisions.md`.
  - Phase 6 (check `python -X utf8 tools/phase6.py`): all 20,824 text rows in English, graphics labels redrawn, every batch and the 31 story chapters reviewed by codex.
  - Phase 7 review rework (2026-12-30): the 5 Important and 4 Minor findings are fixed.
    - Movies: 124 cues retimed to the voice stems; `movies/speech.tsv` lists every voiced stretch and `tools/subtitles.py check` holds the cues to it. Codex reviewed it (`movies/review.md`). All 124 cues shot in PPSSPP (`tools/debug/movies.py`).
    - `tools/phase7.py` audits the built ISO against ranges declared from the original and the build's write log (`tools/audit.py`); `tools/check.py` now runs the lint, graphics, subtitle, review and final-text gates (`tools/textgate.py`, verified non-dialogue hits in `docs/jp_left.tsv`).
  - Phase 7 second review rework (2026-12-30): the 3 Important and 2 Minor findings are fixed. The gate derives the required entries from the original (`audit.required`), compares each texture with its redraw and each movie with its cues (`subtitles.missing`); `movies/speech.tsv` is one row per turn. 125 cues.
  - Phase 7 (2026-12-30, check `python -X utf8 tools/phase7.py`, about 2 min, 5 more when the movies are not cached):
    - EXE text that does not fit the pools goes into an added loaded segment (`tools/insert.py`).
    - Textures redrawn in the build; sprite records widened to the English (`tools/sprites.py`).
    - 13 movies subtitled from `movies/subs.tsv` (`tools/subtitles.py`, D17).
    - The open review Minors were applied and every changed chapter reviewed again; `docs/polish.md` is fully ticked.
    - All 29 debug-tool scenes reach from a cold boot on the English ISO (`work/qa/en/`).
- **Next (phase 8):**
  1. QA manifest, tours and visual-QA verdicts (codex, D8). Include every movie: `tools/debug/movies.py` writes a sheet per subtitled movie.
  2. Name entry opens on the Katakana tab, so a player starts on a kana grid. Try opening it on "ABC 123", and check what that tab types (full-width or ASCII) and how the name reads in dialogue.
  3. Sprite widths were checked on the status, equip, item, settings and battle-result screens only. Not yet seen: shop lists, smithing, production, cooking, hunting, labyrinth, Unite and Bond tabs, the sheets of textures 7 and 12. A clipped label there is a record missing from `tools/sprites.py` RANGES, or a rectangle in code.
  4. Still to check in the game, from phase 6:
     - Whether the 伝承 label on the character sheet (`gfx/sheets.tsv`, "Legacy") heads the inherited skills or is the Teach command.
     - Rows of footer hints: a hint may be 108 px wide, but four share x230..474 (`docs/boxes.tsv`, button).
     - The underline label e19ce80; "*Note" in e198630 and e1986d8; the `%s x%d` order in "Obtained %s x%d."; 薬 and 矢, single strings shared by several menus.
     - The riddle in s59_0205-0213 against its room.
     - English EXE strings longer than the Japanese may overrun a fixed buffer: watch the menus with the longest names (stress saves).
     - `rectcover.py --new` returns 1 on seven redrawn textures (8:1d6980, 1780:70bc0, 1815:1780, 5:12c6c0, 6:0, 5:114a40, 11:0). The harness's reviewer compared the images: no Japanese left.
  5. The movie transcripts are by ear (Demucs voice stem, faster-whisper). Doubtful spots: the spell chants (3060, 3063), and the speakers marked `?` in `movies/subs.tsv`.
- **Later, from recon:** map and model textures were not surveyed for signs.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). Input through `emu.py` is proven.
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own translation and takes only name spellings from it (D2); say so if you'd rather stop.
