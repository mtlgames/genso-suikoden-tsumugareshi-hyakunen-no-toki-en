# Reverse-engineering notes

One file per subsystem. Mark every finding with how far it is proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [archive.md](archive.md) | disc files, data.dat, compression, identity build and growth | verified, including install and prologue with install present |
| [markers.md](markers.md) | marker insertion, proportional widths, glyph changes, native views | signed ISO, readback, PPSSPP measurements |
| [text.md](text.md) | encoding, script and EBOOT strings, control codes, wrapper, fonts, name entry | verified (incl. proportional Latin font in-game via `msgview.py`) |
| [graphics.md](graphics.md) | `.tx` texture format, every graphics-text element, movies | verified decode; map skins not surveyed |
| [debug.md](debug.md) | mode loop, cold-boot warps, map/town tables, dialogue buffer, battle units, characters, save layout & checksum, the QA tours, centring | verified (`tools/debug/verify.py`, the tours) |

Tools: `tools/archive.py`, `tools/tex.py`, `tools/debug/warp.py`, `tools/debug/save.py`, `tools/debug/msgview.py`, `tools/debug/verify.py`, `tools/debug/ramdump.py`, `tools/debug/breakread.py`.
Route to the first in-engine dialogue: `tools/routes/newgame.txt` (to the opening movie), then hold Start per movie.

## Prior work
An English fan patch exists: "Suikoden: Woven Web of the Centuries" 1.0.2 (Twisted Phoenix, 2021;
https://suikodenwoven.website/; built for the same dump, CRC32 D746B3AB). This project uses it only for name spellings
(D2) and copies no script or art from it.
