# Disc and archive

## Disc (UMD ISO, NPJH50535; CRC32 D746B3AB)
Extracted copy: `work/iso/` (`$SKILL/scripts/iso9660.py x`).

| File | What | State |
|---|---|---|
| `PSP_GAME/USRDIR/data.dat` (842 MB) | the only asset archive | verified: `tests/test_archive.py` |
| `PSP_GAME/SYSDIR/EBOOT.BIN` | `~PSP` encrypted; `pyeboot.decrypt(in_path, out_path)` gives the ELF (`work/re/EBOOT.ELF`) | verified |
| `PSP_GAME/SYSDIR/BOOT.BIN` | all zeros | verified |
| `PSP_GAME/INSDIR/DATA.DAT` (410 MB) | PGD, drm type 1: the memory-stick install copy (title menu "データインストール") | guess: not decrypted yet |

## data.dat (verified)
- Starts with a table of little-endian `(u32 offset, u32 size)`; the file id is the index. 13,031 entries, then
  `0xCDCDCDCD` fill up to 0x19800, where the first entry starts.
- No copy of the offsets was found in the EBOOT: the game reads this table, so an entry can move or grow (not yet proven
  by a boot test; phase 3).
- A **packed** entry: `u32 toc_offset, u32 0x20000 (chunk), u32 unpacked_size`, gzip streams from 0x40 (each holds up to
  128 KB, padded with 0xCD to 64 bytes), and at `toc_offset`: `u32 count`, `(u32 offset, u32 unpacked_size) x count`.
- Reader: `tools/archive.py`.

## Entries by id
| Ids | Content |
|---|---|
| 0-12 | UI textures; **5** = character-code table, **fonts** and most UI atlases (`text.md`, `graphics.md`) |
| 14-77 | field and event scripts with the dialogue (`text.md`); 13, 46, 52, 65 are script-shaped but laid out differently |
| 819-... (11,233) | RIFF audio |
| 1103-1345 | `.MAP` map and model data |
| 3051-3067 | PSMF movies (17) |
| others | `.tx` textures (`xt.` on disk), `.ax` / `.bx` data, GIM |

## Free space
No need for any: data.dat entries are addressed by the table above, so larger entries can be appended at the end of
data.dat and repointed, and `iso9660.patch` moves a grown file to the end of the image. The EBOOT grows as
`$SKILL/references/platform-psp.md` describes (give the `.bss` segment file bytes, move the relocations).
Open: keep unchanged entries at their offsets so the xdelta patch carries no game data.
