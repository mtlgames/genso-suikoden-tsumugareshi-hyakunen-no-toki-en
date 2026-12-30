# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** Published. v1.0 is public since 2026-12-30: https://github.com/mtlgames/genso-suikoden-tsumugareshi-hyakunen-no-toki-en/releases/tag/v1.0 (D26). Phases 0 through 9 passed. `tools/build.py` builds the English ISO (`build/suikoden_tsumu_en.iso`, SHA-1 `b3b3ca2008a643798720b61b15856cd000f25f62`).
- **Done:**
  - Phases 1-5: recon, debug tool, identity build, extraction, marker build. Notes in `docs/re/` (index: `docs/re/README.md`), decisions in `docs/decisions.md`.
  - Phase 6 (check `python -X utf8 tools/phase6.py`): all 20,824 text rows in English, graphics labels redrawn, every batch and the 31 story chapters reviewed by codex.
  - Phase 7 (check `python -X utf8 tools/phase7.py`, about 2 min, 5 more when the movies are not cached): text, textures and 13 subtitled movies in the ISO, audited against ranges declared from the original. `docs/polish.md` fully ticked.
  - Phase 8 (check `python -X utf8 tools/phase8.py`, D20-D24):
    - 1,550 sheets judged by codex, all ok: 20,544 of 20,672 strings, 41 played screen tours, all 37 redrawn textures, all 125 subtitle cues in 13 movies. What each tour shows is in `docs/re/debug.md`.
    - Fixed on the way: text centred by letter count, epilogue cards cut after 120 letters, battle skill descriptions on two lines, a tight "i" in the font, labels cut or touching numbers, an English name keyboard, a script over its buffer, three textures still in Japanese.
    - Strings no route shows: 128 developer names (`docs/text_unshown.tsv`).
  - Phase 9 (check `python -X utf8 tools/release.py --version 1.0 --force`, D25):
    - Agent playtests completed across Title/Name Entry/Prologue/FMVs/first battle (`pt_prologue`), Headquarters (`pt_home`), World Map & Pause Menus (`pt_world`), Towns & Shops (`pt_towns`), 100y Field & Live Battles (`pt_fields`), Tower of Zoe (`pt_zoe`), Clear Data/Save Metadata (`pt_ending`), and full 108 Stars Epilogue & Credits Roll (`pt_credits`).
    - Fixed and re-verified playtest findings (`docs/bugs.md`, all ticked): restored `: ` separator on all 26 consumable skill suffixes (`e194f94`–`e19507c`, fixing `"Magic BoltFlame"` / `"Magic BoltIce"` -> `"Magic Bolt: Flame"` / `"Magic Bolt: Ice"`), centered Title/Game Data menu labels (`gfx/shop.tsv`), and verified the `Magicite Lab` crash in the minimal `home_base` warp state reproduces identically (`PC=088f9bb8`) on the unmodified Japanese ISO. Re-toured and re-reviewed all 8 changed/added QA sheets with codex (8/8 ok, `qa_gate.py scope` = 0 scenes to re-tour).
    - Committed 4 page screenshots in `docs/screenshots/` (`01-title.png`..`04-menu.png`), filled `README.md` and `docs/release/README.md` with base ISO hashes, translation status table, and known issues.
    - Built and verified `release/Suikoden_Tsumugareshi_Hyakunen_no_Toki_EN_v1.0.zip` (`Suikoden_Tsumugareshi_Hyakunen_no_Toki_EN_v1.0.xdelta` [41.4 MB, 45.0 MB carried, 0 original bytes verbatim per `patchaudit.py`, re-applied to clean original and byte-compared identical] + `README.md`). Zip SHA-1 `1eea456830969896f3bbfa341ba4cdf9856fbd36`; the public download matches it.
  - Cleaned after the release with the skill's `clean.py`: `build/`, `tools/ppsspp/`, `tools/xdelta3/` and most of `work/` are gone. Kept: states, saves, reviews, QA verdicts and the sheets they name. Before more work, run `tools/skill.py fetch_emu.py ppsspp` and `xdelta3`, then `tools/build.py`; until that build exists the phase 8 gate calls every sheet stale. The clean showed that a fresh clone could not build or check (nothing made `work/re/EBOOT.ELF`); `extract.ensure_elf()` now decrypts it from the ROM. This fix is on main, after the v1.0 tag, and changes nothing in the patch. Small files that can't be rebuilt (scratch scripts such as `make_screens.py`, recon notes, speech transcripts) are in `work/review/pre-clean-notes.zip` (local only).
- **Next:** player bug reports (`gh issue list --label bug`); a boot test on a real PSP or Vita.
- **Doubtful, not blocking:** the spell chants in movies 3060 and 3063 and the speakers marked `?` in `movies/subs.tsv` are by ear. `rectcover.py --new` returns 1 on seven redrawn textures; codex compared the images and found no Japanese left.
- **Open bugs:** none (`docs/bugs.md` fully ticked).
- **Not checked:** real PSP / PS Vita (Adrenaline) hardware boot (tested in PPSSPP v2.0.2 / PPSSPPHeadless only, noted in README). Keyboard input in the windowed PPSSPP GUI (`tools/ppsspp/`); input through `emu.py` is proven. The labyrinth's next-day result page was not reached in play (its labels were judged on the texture sheet).
- **Waiting on the user:** nothing. For information:
  1. The owner confirmed the 45 MB patch with re-encoded movies (D25) and the test save in the public history (D27).
  2. A complete English fan patch already exists ("Suikoden: Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump); this project is an independent translation taking only name spellings from it (D2).
