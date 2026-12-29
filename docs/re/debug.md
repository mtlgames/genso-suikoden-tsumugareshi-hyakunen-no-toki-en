# Debug, mode dispatcher, warps, dialogue box, and saves

All addresses below are **verified** live in PPSSPPHeadless on the original ISO (`tools/debug/verify.py`, `work/re/dlg/ram.bin`).

## Main mode loop (`0x0880458C`, jump table `0x08982C48`)
- `gameState = [0x08AEBB78] = 0x08A69C90`
- `config    = [0x08AEBB7C] = 0x08A69BC4`
- `scriptObj = [0x08AEBB84] = 0x08A6C4E0`
- `fieldObj  = [0x08AEBBE0] = 0x08A6D8D0`
- Current mode at `gameState + 0x2790` (`0x08A6C420`):
  - `0` (`0x088EA988`): Title Menu (`config+0x12 == 0..3`) and 108 Stars Epilogue / Credits Roll (`config+0x12 == 4`, entered cleanly by setting `config+0x30 |= 0x00200000` when switching to mode `0`).
  - `1` (`0x088891B0`): Field / Dungeon / Name Entry / Battle / Battle Results (`config+0x04 = 0x46` triggers battle/results on current map; `0x4A` = active battle/results; `0x54` = Game Over).
  - `2` (`0x0891B310`): World Map (loads `data.dat` script `14`).
  - `3` (`0x088EEBB8`): Home Base / Lake Fortress (loads `data.dat` script `15`; set `FLG_HOME_OK` bit 5 and `FLG_HOME_NAME` bit 17).
  - `4` (`0x08923D54`): Town (loads scripts `16..25` from town table at `0x08A67650`, stride `0x60`; `townId` at `gameState+0x1EF8+0x4DC = 0x08A6C064`, `subArea` at `0x08A6C065`).
  - `5`: Exit main loop.
  - `6` (`0x08929B8C`): Movie Player (`config+0x7D` / `scriptObj+0x689` = movie index `0..16` -> `data.dat` `3051..3067`; `config+0x04 = 0x50` -> `0x52` jumps to Clear Data Save prompt).
- **Clean cold-boot warp:** boot to Title (`tools/routes/boot.txt`), press `up` + `circle` (New Game calls `initNewGame` at `0x0880C838` and enters mode `1`), populate `gameState`/`scriptObj`, clear cutscene active bit `0x20` in `scriptObj+0x974` (`0x08A6CE54`), write target mode to `0x08A6C420`, and set bit `0x00080000` in `config+0x30` (`0x08A69BF4`). For mode `6`, wait ~200 frames in mode `1` until Name Entry finishes loading so `isLoading()` is clear.

## Map and town tables
- **Map table (`STGP 1.00`)**: `[0x08AEBB40]->0 + 0xBB000` (`0x08BA8040`), 224 entries (`0..0xDF`). Each entry has `map_dat` (`+0x28`, u16), `script_dat` (`+0x2A`, u16), and `(era << 8) | area` (`+0x00`, u16: era `0`=Present, `1`=100y ago, `2`=200y ago). Current `mapId` lives in bits 17..25 of `gameState+0x1F04` (`0x08A6BB94`).
- **Town table (`0x08A67650`, stride `0x60`)**: `0/1`=Terube (script 16), `2/3`=Shraat (17), `4`=Orosk (18), `5`=Fairpeak (19), `6`=Googrewon (20), `7/8`=Martyrion (21), `9`=Bayan Oasis (22), `10`=Acrites (23), `11`=Navale (24), `12`=Taxis (25).

## Built-in debug flags (`scriptObj + 0x14 = 0x08A6C4F4`, 1,753 `FLG_*` bits)
- Bit 25 `FLG_DB_LVMAX`, bit 26 `FLG_DB_MAPOBJ_OFF`, bit 27 `FLG_DB_SKIP_ENCT` (`--noenc`), bit 28 `FLG_DB_ENE_HP1` (`--god`), bit 1385 `FLG_DB_PLYR_OFF`.
- Leftover debug-menu strings (`- debug -`, `message test`, `event test`, `--- field debug menu guide ---`) exist in EBOOT `.rodata`/`.data`, while RAM-poking `warp.py` and `msgview.py` drive modes and dialogue directly without EBOOT patches.

## Dialogue box and string viewer (`tools/debug/msgview.py`)
- `getScriptMessage`: `0x08817978(scriptObj, outBuf, msgId)` (reads `scriptObj+0x40C`).
- `formatScriptMessage`: `0x08817770(scriptObj, outBuf, rawOrNull, msgId)` (expands `@PLYER`, `@MYGROUP`, `@MYHOMENM`).
- `showDialogueBox`: `0x088124F0` copies into `scriptObj+0x788` (`0x08A6CC68`, 332 bytes). Every frame `0x08816C70` calls the wrapper/drawer `0x0881824C` on `0x08A6CC68` with character count `scriptObj+0x8D4` (`0x08A6CDB4`, `0xFFFF` = show all immediately) and speaker ID `scriptObj+0x438` (`0x08A6C918`, u16).

## Save data (`tools/debug/save.py`, `tools/debug/save_layout.md`)
- Plain saves (`tools/debug/ppsspp_plain_save.ini`, `EncryptSave = False`) are `0x8020` bytes: mode at `0x0004`, `gameState` at `0x0008..0x2678`, `scriptObj` flags/vars at `0x2678..0x2A84`, 4-word checksum at `0x8008..0x8018`, magic `0x11080400` at `0x8018`. Verified against game-written `tests/saves/base/NPJH50535DATA00/DATA.BIN` and cold-booted via `warp.py regen --make-test-saves`.

## Units, characters and party (verified live: `tools/debug/screens.py` writes them)
- Battle units: `0x08A6E1D0`, stride `0x198`; nine party slots, then the enemies (unit 9 = `0x08A6F028`). HP is a u16 `| 0x8000` at `+0x1C` and `+0x2C`. The flag `FLG_DB_ENE_HP1` does nothing in the prologue fight.
- Character record: `0x08A6A494 + id * 0x6C`. `+0x02` weapon, `+0x06` armour, `+0x16` six u16 skill masteries (100 = learned), `+0x3A` bonds, `+0x60` EXP, `+0x64` level.
- Party slots: `gameState+0xF9C`, six records `<HHI` (id, `0x4001`, place); id `0xFFFF` = empty. Ids 0-15: Hero, Myra, Ilia, Ducas, Boldon, Meamei, Luseri, Regius, Bhutruga, Tserendrum, Moudi, Ermione, Zephon, Guilleriga, Laskaris, Zaveed.
- Two characters of one class in a Unite, one knowing more skills, become master and student: the battle menu then has Teach, and the result shows "Mastery UP!".
- Flag 54 toggles when Gino's first labyrinth talk ends. Commissioning a labyrinth writes `gameState+0x24FC` and `+0x2500`; the result page of the next day was not reached (guess: the inn's morning event).

## Showing everything (phase 8)
| Tool | What it shows | Output |
|---|---|---|
| `tools/debug/viewer.py` | every speech, notice and prompt of the 65 scripts, in the game's own boxes | `work/qa/tour/view` |
| `tools/debug/menutour.py` | every numbered menu string, swapped into a real screen (`menus.py`) | `work/qa/tour/menus` |
| `tools/debug/screens.py` | 41 played tours of the real screens; `--jp` does the original at the same steps | `work/qa/tour/screens`, `tour_jp` |
| `tools/debug/labels.py` | every redrawn texture beside its original, as sheets | `work/qa/tour/labels` |
| `tools/debug/movies.py` | every subtitle cue | `work/qa/tour/movies` |
| `tools/tourcover.py` | fails on a string no tour has shown; exceptions in `docs/text_unshown.tsv` | |

- The first two skip what is unchanged (a hash of the text, font and centring code); `screens.py` keys on the ISO.
- PPSSPPHeadless sometimes dies in the prologue battle, on the original too: the tools try again.

## Centring (verified: `tools/popups.py`)
- `0x0896FF20(-, text, columns, size, &width, &height)` adds up the real letter widths. The program centres text in 34 places without it: 12 through the estimate `0x0893D77C(text, size)`, 22 with strlen times half the size. Both now use the measure.
- Numbered strings 3444, 3456 and 4049-4055 ("*Note", "< Master", the 師弟 underline) have no reference in the code.
