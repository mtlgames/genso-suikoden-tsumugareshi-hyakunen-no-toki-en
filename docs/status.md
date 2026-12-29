# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit and check is next. Phases 0 through 6 passed. `tools/build.py` still builds the Japanese identity ISO.
- **Done:**
  - Phases 1-5: recon, debug tool, identity build, extraction, marker build. Notes in `docs/re/` (index: `docs/re/README.md`), decisions in `docs/decisions.md`.
  - Phase 6 (2026-12-29), check `python -X utf8 tools/phase6.py`:
    - `script/*.json`: all 20,824 text rows in English, stored without line breaks (D11). `tools/layout.py` wraps them against `docs/boxes.tsv`; `batches.py lint` finds 0 problems.
    - Codex reviewed all 114 batches, then the story twice. The second time it read the 31 chapters of `docs/story/order.tsv`: events in play order, alternative branches marked.
    - Reworked after the harness's review: `docs/reviews.tsv` ties each review to its text and report, `docs/review-issues.tsv` gives every Critical and Important finding its outcome, and `review.py check` compares both with the saved script (D16).
    - Reworked after the harness's second review: `review.py check` compares each outcome with the text the review read, `review.py apply` skips lines edited since, a Minor is closed only by the review that rewrote its line. The two lines changed since the batch reviews came from the harness's review: e180dcc and the credit e235e3c.
    - `gfx/*.tsv` holds the English of the graphics labels, drawn into 34 textures by `tools/gfx.py all`. The title logo stays Japanese (D14). The output `gfx/out/` holds original art, so it is not in git.
    - A menu term has one English in text and art (D15); `gfx.py --check` compares them.
    - The condensed font (`tools/latin.py`, D10) was checked in the game's dialogue box with ten real lines (`work/qa/pilot2/sheet.png`), the longer menu labels on five screens (`work/qa/labels/sheet.png`, ISO from `tools/debug/pilot.py`).
- **Next (phase 7):**
  1. **The English does not fit in the ELF yet.** EBOOT text needs about 155,600 bytes and its pools hold 130,544, so `tools/english.py` stops with "ELF text pools exhausted". Nearly all the excess is in `eboot_database`, and sharing identical strings saves only about 1,500 bytes. Find room for about 25 KB (a new loaded segment, or text moved to an archive entry); do not cut the text.
  2. Build the English ISO from `tools/english.py` in `tools/build.py`: script banks, EBOOT text, font, textures. Until then only pilots without the long EBOOT rows have been booted.
  3. `docs/polish.md`: the open Minors of the last story round, each with a ready line. An edited line needs a new review of its chapter: `batches.py chapters`, `review.py story NN`, `fixes`, `apply`, `verdicts`.
  4. Movies 3051-3067 need English subtitles.
  5. Measure in the game what phase 6 took from the code or the textures:
     - Sprite rectangles of the graphics labels, and the tight ones: Instrument, Ringed Staff (two lines), Smithing Limit, Accuracy, Potency, Critical, Thunder Blade, Shadow Stitch, Radiant Edge, Radiant Armor; the Unite and Bond tabs (44 px), "Learned" (36 px).
     - Whether the 伝承 label on the character sheet (`gfx/sheets.tsv`, "Legacy") heads the inherited skills or is the Teach command.
     - Rows of footer hints: a hint may be 108 px wide, but four share x230..474 (`docs/boxes.tsv`, button).
     - The underline label e19ce80; "*Note" in e198630 and e1986d8; the `%s x%d` order in "Obtained %s x%d."; 薬 and 矢, single strings shared by several menus.
     - The riddle in s59_0205-0213 against its room.
     - `rectcover.py --new` returns 1 on seven redrawn textures (8:1d6980, 1780:70bc0, 1815:1780, 5:12c6c0, 6:0, 5:114a40, 11:0). The harness's reviewer compared the images: neighbouring art or overlapping rectangles, no Japanese left. Look again only if one is redrawn.
- **Later, from recon:** map and model textures were not surveyed for signs.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). Input through `emu.py` is proven. The redrawn textures have been checked as images only, never in the game.
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own translation and takes only name spellings from it (D2); say so if you'd rather stop.
