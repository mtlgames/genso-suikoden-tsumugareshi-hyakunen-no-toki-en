# Bugs

Tick `- [x] (fixed in <build>)` once re-checked from the cited state.

## 2026-12-30 text fixes after v1.0 - no build yet
Corrected in `script/`, fit their boxes by `batches.py fit` (D28). Tick each once seen on screen in the next release's build.

- [ ] `e235f18` - credits - アニメ効果音制作 named the wrong job, "Anime Sound Production" | "Anime Sound FX Production": 147 of 148 px, so check its edges. "Anime Sound Effects Production" is 167 px.
- [ ] `e1829d0` - Orosk blacksmith's biography, last clause - "his sword" read as Thorwad's | "it's his smithing that made Thorwad a hero": 9 of 9 lines, widest 184 of 185 px.
- [ ] `e18fd9c` - Wolf Fang description - lost the item's name | "A roughly forged machete worthy of the name Wolf Fang.": 4 of 4 lines, widest 133 of 151 px.
- [ ] `e18fcdc` - used mercenary and army gear description - left out the black market | "gear sold on the black market": 4 of 4 lines, widest 147 of 151 px.

## 2026-12-30 playtest - suikoden_tsumu_en.iso sha1 03e2cb4d93f7
Evidence: `work/playtest/pt_prologue/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in b3b3ca2008a6) step 0045, 0051 - text - Battle skill banner - missing space or separator between spell name and element suffix when Myra casts Magic Bolt with Flame Magicite - "Magic BoltFlame" | Added `: ` separator to all 26 consumable skill suffixes (`e194f94`–`e19507c`, matching Japanese leading `・`) and moved them to `skill_bar` in `tools/layout.py`; re-verified live as `"Magic Bolt: Flame"` in battle and across `menus/bar/sheet_skill_bar_02.png`–`03.png` (codex 8/8 ok). Also centered the title/Game Data menu labels (`gfx/shop.tsv` `align=center`) noted in `pt_prologue` Notes.

## 2026-12-30 playtest - suikoden_tsumu_en.iso sha1 03e2cb4d93f7
Evidence: `work/playtest/pt_fields/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in b3b3ca2008a6) step 0019-0020 - text - battle target selection & cast top banner (Magicite spell) - missing space or separator between the skill name and the Magicite element name (also reproduces at step 0027) - "Magic BoltIce" | Same root cause as `pt_prologue` above (`e194f94`–`e19507c`); re-verified `: Ice` in `menus/bar/sheet_skill_bar_02.png` and live `"Magic Bolt: Flame"` in battle.

## 2026-12-30 playtest - suikoden_tsumu_en.iso sha1 03e2cb4d93f7
Evidence: `work/playtest/pt_home/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (waived: original game behaviour on unstocked warp state) step 0037 - blocker - Magicite Lab / About Production tutorial - Dismissing the "About Production" tutorial popup with either Circle or Cross freezes/crashes the game in an infinite null-pointer read loop (`PC=088f9bb8`) | Replayed on the unmodified Japanese ISO from `work/states/home_base.ppst` (`Facility List -> Production -> Magicite Lab -> Circle`) and reproduced the exact same `SIGSEGV at 00000000` at `PC=088f9bb8` (`z_un_088f98a0+318`). As documented in `tools/debug/screens.py` line 39, the minimal `home_base` warp sets `FLG_HOME_OK` without assigning a workshop crafter/kind in `gameState+0x27D4`; stocked production workshops pass cleanly in `screens/make_0`–`make_3`.
