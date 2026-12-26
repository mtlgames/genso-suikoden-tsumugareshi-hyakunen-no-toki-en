# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon is next (phase 0, setup, is done: 2026-12-27). No build yet.
- **Done:** repo wiring, hooks, guard, emulator and xdelta3 fetched; `emu.py --selfcheck` passes on the original dump;
  `tools/routes/boot.txt` cold-boots to the title menu (はじめから / 続きから / ゲームデータ).
- **Next:** phase 1. First look at the disc (guesses until recon proves them; `work/iso/` holds the extracted files):
  - `PSP_GAME/USRDIR/data.dat` (842 MB) seems to start with a table of little-endian u32 (offset, size) pairs.
  - `PSP_GAME/INSDIR/DATA.DAT` (410 MB) is a PGD (drm type 1), probably the install copy of part of the same data.
  - `BOOT.BIN` starts with zeros, so expect to decrypt `EBOOT.BIN` (`pyeboot`).
  - Graphics text seen so far: piracy notice, title logo, title menu.
  - Look for an earlier fan patch (names, D2) and an official English title.
- **Open bugs:** none.
- **Not checked:** keyboard input in the PPSSPP window (`tools/ppsspp/`). One try on 2026-12-27: Windows gave the
  background window no focus, so no key was sent. Input through `emu.py` is proven.
- **Waiting on the user:** nothing.
