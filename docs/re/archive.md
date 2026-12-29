# Disc and archive

## Disc (UMD ISO, NPJH50535; CRC32 D746B3AB)
Extracted copy: `work/iso/` (`$SKILL/scripts/iso9660.py x`).

| File | What | State |
|---|---|---|
| `PSP_GAME/USRDIR/data.dat` (842 MB) | the only asset archive | verified: `tests/test_archive.py` |
| `PSP_GAME/SYSDIR/EBOOT.BIN` | `~PSP` encrypted; `pyeboot.decrypt(in_path, out_path)` gives the ELF (`work/re/EBOOT.ELF`) | verified |
| `PSP_GAME/SYSDIR/BOOT.BIN` | all zeros | verified |
| `PSP_GAME/INSDIR/DATA.DAT` (410 MB) | PGD memory-stick install copy (title menu "データインストール") | verified byte-for-byte copy, contents and lookup precedence untested |

## Optional install (verified in PPSSPP)
From the title menu after `tools/routes/boot.txt`, press Down, Circle, Down, Circle to select Game Data
then Data Install. The identity ISO copied all 409,670,704 bytes of INSDIR/DATA.DAT verbatim to
`PSP/SAVEDATA/NPJH50535INST11121201/DATA.DAT` (compared with `filecmp.cmp(..., shallow=False)`).
The test memstick is under `work/qa/identity_install_full/memstick/`. This is a separate folder from
the player's normal save. A cold boot of the first signed marker ISO with that memstick showed
`[54_0000]` in the dialogue buffer, just like a clean boot (work/qa/marker/install/installed.png).
That tests script 54 only. Check edited graphics separately before release.

When USRDIR/data.dat grows, `build.insert_archive` keeps its LBA and copies the disc suffix
starting at the original end of that file. It advances the INSDIR extent by the growth in
sectors and updates the ISO volume length. This keeps the install data and inter-file gap
intact. Only the identity path uses the original archive size unconditionally.

## data.dat (verified)
- Starts with a table of little-endian `(u32 offset, u32 size)`; the file id is the index. 13,031 entries, then
  `0xCDCDCDCD` fill up to 0x19800, where the first entry starts.
- Every entry starts on a 2048-byte sector. Fill between entries and after the last entry is 0xCD. ID 3047 has
  zero size and shares its offset with the next entry.
- A **packed** entry: `u32 toc_offset, u32 0x20000 (chunk), u32 unpacked_size`, gzip streams from 0x40 (each holds up to
  128 KB, padded with 0xCD to 64 bytes), and at `toc_offset`: `u32 count`, `(u32 offset, u32 unpacked_size) x count`.
- Reader and writer in `tools/archive.py`. All 243 packed files use the above format. The 2,328 gzip members
  include 49 with nonstandard trailing padding. The writer decodes every member and reuses its original stream
  and padding if the bytes match. It rebuilds both tables and every packed header, gzip-compresses changed
  chunks and checks the modified entry by unpacking it. Entries 14-77 are stored plain.

## Identity build (verified)
`python -X utf8 tools/build.py --identity --smoke` checks the input against `rom.sha1`, reads the archive
directly from the ISO, rebuilds all 13,031 entries, compares the archive, reinserts it through `iso9660.patch`
and compares the entire ISO before cold booting it. No extracted files are needed. The signed EBOOT and
the optional install package pass through unchanged. This check does not cover modifications to either.
`tests/test_build.py` does the same byte comparisons in a temporary directory and tests edits on synthetic data.

## Entries by id
| Ids | Content |
|---|---|
| 0-12 | UI textures; **5** = character-code table, **fonts** and most UI atlases (`text.md`, `graphics.md`) |
| 14-77 | field and event scripts with the dialogue (`text.md`); 13, 46, 52, 65 are script-shaped but laid out differently |
| 819-... (11,233) | RIFF audio |
| 1103-1345 | `.MAP` map and model data |
| 3051-3067 | PSMF movies (17) |
| others | `.tx` textures (`xt.` on disk), `.ax` / `.bx` data, GIM |

## Growth
`archive.rebuild` keeps unchanged slots fixed. A replacement too large for its sector allocation goes at the
end of data.dat. Verified for the title assets on PPSSPP by freshly compressing the same decoded entry 6,
clearing its original slot, moving it from offset 1,157,120 to 841,775,104 (113,124 to 108,324 stored bytes)
and updating its table row. The cold boot still showed the title art at `work/qa/moved6/f002335.png`.
This proves the game followed the new location and accepted a new gzip stream for that entry.

Watch the disc size before the marker build. `iso9660.patch` appends the whole grown archive, leaving
the old copy in place. The move test made a 2,209,652,736-byte ISO. Prefer using freed slots or moving
the following INSDIR file to make room for growth. Test installed data and audit the eventual patch separately.
