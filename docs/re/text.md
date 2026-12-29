# Text and fonts

Encoding: **Shift-JIS (cp932)** everywhere, no custom table, no UTF-8 (verified: script strings decode and match the
screen).

## Script entries (data.dat 14-77; verified on 61 of them)
- Header: `u32 id, u32 0x2C, u32 section_offset x 8`, the last being the file size (11 u32 words, `h[0..10]`).
- Section `h[1]`: event commands (guess: they name strings by index). `h[7]`, `h[8]`, `h[9]` are string tables:
  `u32 count, u32 offset[count], u32 pool_size, pool`, offsets from the pool start, no NUL needed (a string ends at
  the next offset), section padded to 4.
  - `h[7]`: **messages** (dialogue). About 17,000 strings, 15,600 unique, 380k characters.
  - `h[8]`: flag names, `h[9]`: variable names (ASCII, not text).
- Line break `\n`, at most 3 lines, up to 38 characters a line.
- Variables: `@PLYER` (hero name), `@MYGROUP`, `@MYHOMENM`, `@HT`, `@20`..`@23` (guess: text colours; `@21%d@20` wraps
  numbers in EBOOT strings), `@BB`, `@BU` (button icons, guess). `◆` starts a choice.
- Entries 13, 46, 52, 65 use the exact same header/layout, with `h[7]` message count = 0 (only flag/var tables).

## EBOOT strings (ELF `work/re/EBOOT.ELF`; verified by reading them)
- NUL-terminated cp932 with `%s` / `%d`. Database block 0x17ED28-0x19D060: about 3,100 strings (59k characters):
  character names (in id order from 0x17ED28: 主人公, ミュラ, イリア, ...), bios, items, skills, places, quest log,
  battle and system messages.
- About 300 more from 0x2326E0 to the end: credits, menu help, notices.
- Reached through pointer tables in `.data` (seen near 0x258500-0x25C000); value = file offset - 0xC0 (vaddr), with
  `R_MIPS_32` relocations. RAM address = file offset + 0x8803F40.

## Line wrapper and drawer (verified by breakpoints on a dialogue line: `tools/debug/breakread.py`)
- Wrapper around RAM 0x8818240: single-byte characters count 1 unit, Shift-JIS pairs 2, `\n` breaks, then Japanese
  kinsoku rules. The unit limit per box is not measured yet (phase 5).
- Drawer: RAM 0x894EAE0; glyph lookup 0x894D75C (binary search over the sorted code table); single-byte characters
  (< 0x81) take their own branch at 0x894EC68.

## Fonts
| Font | Where | State |
|---|---|---|
| Full-width, 18 px cells, 2,180 glyphs | atlas: entry 5 at 0x168200 (512x1536, 4bpp, two glyphs per cell as 2-bit planes); code table: ELF 0x1A1FF8 (sorted cp932) | verified: rendered, pointer chain from the drawer |
| **Single-byte proportional Latin** (A-Z, a-z, digits, punctuation) | atlas: entry 5 at 0x6A700 (320x96); supported characters ELF 0x1A3108, widths ELF 0x1A3214, char-to-glyph ELF 0x1A3296 | **verified** live in the game's dialogue box via `tools/debug/msgview.py` |

So English can very likely be written as plain ASCII with the game's own variable-width font. Missing from its list:
`\`, `^`, backquote.

## Name entry
Grids at ELF 0x1A3445 (kana), 0x1A34F0 (full-width Latin and digits) and 0x1A359B (ASCII, with lowercase). The opening
screen offers 6 characters.
