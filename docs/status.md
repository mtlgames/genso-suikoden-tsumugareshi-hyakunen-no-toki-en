# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release is next. Phases 0 through 8 passed. `tools/build.py` builds the English ISO.
- **Done:**
  - Phases 1-5: recon, debug tool, identity build, extraction, marker build. Notes in `docs/re/` (index: `docs/re/README.md`), decisions in `docs/decisions.md`.
  - Phase 6 (check `python -X utf8 tools/phase6.py`): all 20,824 text rows in English, graphics labels redrawn, every batch and the 31 story chapters reviewed by codex.
  - Phase 7 (check `python -X utf8 tools/phase7.py`, about 2 min, 5 more when the movies are not cached): text, textures and 13 subtitled movies in the ISO, audited against ranges declared from the original. `docs/polish.md` fully ticked.
  - Phase 8 (check `python -X utf8 tools/phase8.py`, D20-D24):
    - 1,551 sheets judged by codex, all ok: 20,544 of 20,672 strings, 41 played screen tours, all redrawn textures, all subtitles. What each tour shows is in `docs/re/debug.md`. After a text edit: build, `phase8.py tour` (about 10 min when only text changed), `manifest`, `review`, then the gate.
    - Fixed on the way: text centred by letter count, epilogue cards cut after 120 letters, battle skill descriptions on two lines, a tight "i" in the font, labels cut or touching numbers, an English name keyboard, a script over its buffer, three textures still in Japanese.
    - Strings no route shows: 128 developer names (`docs/text_unshown.tsv`).
- **Next (phase 9):**
  1. `tools/release.py` from the skill's `assets/release.py`: build, tests, smoke, leftover-Japanese scan, QA manifests, screenshots, patch and zip. Never `gh release create` (D9).
  2. Agent playtests of the chapters on the release candidate; every report line fixed or ruled in `docs/bugs.md`.
  3. README: base ROM hashes; known issues (sung opening and ending music not subtitled, D17; movie transcripts by ear).
- **Doubtful, not blocking:** the spell chants in movies 3060 and 3063 and the speakers marked `?` in `movies/subs.tsv` are by ear. `rectcover.py --new` returns 1 on seven redrawn textures; codex compared the images and found no Japanese left.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). Input through `emu.py` is proven. The labyrinth's result page of the next day was not reached (its labels were judged on the texture sheet).
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own translation and takes only name spellings from it (D2); say so if you'd rather stop.
