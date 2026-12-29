# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit and check is next. Phases 0 through 6 passed. `tools/build.py` still builds the Japanese identity ISO.
- **Done:**
  - Phases 1-5: recon, debug tool, identity build, extraction, marker build. Notes in `docs/re/` (index: `docs/re/README.md`), decisions in `docs/decisions.md`.
  - Phase 6 (2026-12-29), check `python -X utf8 tools/phase6.py`:
    - `script/*.json`: all 20,824 text rows in English, stored without line breaks (D11). `tools/layout.py` wraps them against `docs/boxes.tsv`; `batches.py lint` finds 0 problems.
    - Codex reviewed all 114 batches and then all 29 story chapters; the fixes are applied and counted in `docs/reviews.tsv`.
    - `gfx/*.tsv` holds the English of every graphics label, drawn into 36 textures by `tools/gfx.py all`. The output `gfx/out/` holds original art, so it is not in git.
    - The condensed font (`tools/latin.py`, D10) was checked in the game's dialogue box with ten real lines (`work/qa/pilot2/sheet.png`).
- **Next (phase 7):**
  1. **The English does not fit in the ELF yet.** EBOOT text needs about 155,600 bytes and its pools hold 130,544, so `tools/english.py` stops with "ELF text pools exhausted". Nearly all the excess is in `eboot_database`, and sharing identical strings saves only about 1,500 bytes. Find room for about 25 KB (a new loaded segment, or text moved to an archive entry); do not cut the text.
  2. Build the English ISO from `tools/english.py` in `tools/build.py`: script banks, EBOOT text, font, textures. Until then only a pilot without the long EBOOT rows has been booted.
  3. `docs/polish.md`: menu labels limited by width. Widen the box or window first (D4).
  4. Movies 3051-3067 need English subtitles.
  5. Measure in the game what phase 6 took from the code or the textures:
     - Sprite rectangles of the graphics labels, and the tight ones: Thunder Blade, Shadow Stitch, Radiant Edge, Radiant Armor, Potency, Accuracy, Critical; the Unite and Bond tabs (44 px), "Learned" (36 px).
     - Whether the 伝承 label on the character sheet (`gfx/sheets.tsv`, "Legacy") heads the inherited skills or is the Teach command.
     - Graphics say "Smith Limit" where the menu text says "Smithing Limit"; "Craft" and "Smith" where the menus say Production and Smithing.
     - The underline label e19ce80; "*Note" in e198630 and e1986d8; the `%s x%d` order in "Obtained %s x%d."; 薬 and 矢, single strings shared by several menus.
     - The riddle in s59_0205-0213 against its room.
     - The title logo: keep the Japanese one only if there is no official English version (D5).
- **Later, from recon:** map and model textures were not surveyed for signs.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). Input through `emu.py` is proven. The redrawn textures have been checked as images only, never in the game.
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own translation and takes only name spellings from it (D2); say so if you'd rather stop.
