# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool is next (phases 0 setup and 1 recon are done; 1 on 2026-12-29). No build yet.
- **Done:** recon in `docs/re/` (archive, text, fonts, graphics survey). `tools/archive.py` (data.dat),
  `tools/tex.py` (textures), `tools/debug/ramdump.py` and `breakread.py`. Glossary seeded with character names.
- **Key facts:** plain Shift-JIS; dialogue in data.dat 14-77 (15.6k unique lines, 380k characters); about 3,400
  strings in the EBOOT; the game already has a proportional single-byte Latin font (prove it with a marker).
- **Next (phase 2):**
  - Warp: PPSSPP has no Lua; poke RAM over the debugger (`psp.py`: `memory.write`). `scene_states.py` doesn't cover PSP,
    so write `tools/debug/warp.py` that regenerates states and proof shots and exits 1 on a miss.
  - Start from the script loader: entries 14-77 and the `FLG_*` / `pm*` names (`h[8]`, `h[9]`) are the story state.
    Search the EBOOT for a leftover debug menu (there is a `- debug -` string near 0x199E00 and debug character names).
  - `work/states/` (gitignored): `prologue.ppst` = opening movie playing, `prologue_dlg.ppst` = first in-engine dialogue
    (route: `tools/routes/newgame.txt`, then hold Start for each movie and press circle).
- **Later, from recon:** movies 3051-3067 need subtitles; `INSDIR/DATA.DAT` (memory-stick install copy) must be
  rebuilt or the install disabled, or an installed game shows Japanese; script entries 13, 46, 52, 65 have another
  layout; map and model textures were not surveyed for signs.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). One try on 2026-12-27: Windows gave the
  background window no focus, so no key was sent. Input through `emu.py` is proven.
- **Waiting on the user:** nothing blocking. For information: a complete English fan patch already exists ("Suikoden:
  Woven Web of the Centuries" 1.0.2, Twisted Phoenix, 2021, same base dump). This project continues as its own
  translation and takes only name spellings from it (D2); say so if you'd rather stop.
