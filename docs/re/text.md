# Text and fonts

Encoding: **Shift-JIS (cp932)** everywhere, no custom table, no UTF-8 (verified: script strings decode and match the
screen).

## Extraction and verification

Run `python -X utf8 tools/extract.py --check` with the original ISO and the local
`work/re/EBOOT.ELF` from [archive.md](archive.md). It checks the ISO SHA-1 and the original ELF
SHA-256, reads data.dat directly from the ISO, and compares the extracted sources to all 67 JSON files.
Omit `--check` to create missing banks. Existing files are never overwritten. The target field defaults
to `en` and can be selected with `--lang`. The read-only check verifies the Japanese even after translation.

The 20,928 rows have 22,505 pointer slots. `offset` and each element of `ptr` are byte positions in
the original unpacked entry or ELF. An ID like `s14_0000` identifies an indexed slot (entry 14,
zero-based index 0), and `e2326e0` identifies an ELF target by hex offset. The viewer accepts both
directly, e.g. `python -X utf8 tools/debug/msgview.py --out work/qa/view --ids s14_0000,e2326e0 --sheet --crop`.
The viewer shows the Japanese source in a dialogue box. Check each native box separately for fit.

- `todo` covers 20,672 rows, including punctuation and choices. `max` stays null until measurement.
- `keep` covers 152 existing ASCII labels and format strings, including the debug movie picker.
- `data` protects 104 rows with blank targets, input grids, line-break rules and animation/sound identifiers.
  Exclude these from markers and translation. The grids still matter for the name-entry work.
- Equal strings in different slots keep distinct IDs. For shared ELF targets retain every pointer
  when relocating. The credits alone reference the empty string at `0x235020` 663 times.

The in-memory table in `tools/extract.py` uses the skill's `tbl.py` with cp932 mappings. Newlines,
full-width spaces, leading and trailing blanks are significant. Literal `[` is stored as `[5B]`
because `[15]` etc. in location names would otherwise become one byte. Four staff names spell
﨑 as `FA B1`. Prefer that pair over Python's `ED 95`, which the font lacks. Other unknown or
noncanonical bytes use the codec's `[XX]` escapes. Every row is decoded over its full original length
and encoded back before the JSON comparison.

## Script entries (data.dat 13-77, all 65 checked)
- Header: 11 little-endian u32 words. `h[0]` is the ID, `h[1..9]` are section offsets starting at
  `0x2C`, and `h[10]` is the file size.
- Section `h[1]`: event commands (guess: they name strings by index). `h[7]`, `h[8]`, `h[9]` are string tables:
  `u32 count, u32 offset[count], u32 pool_size, pool`, offsets from the pool start, no NUL needed (a string ends at
  the next offset), section padded to 4.
  - `h[7]`: **messages**. 17,002 strings, 15,598 distinct, 724,641 bytes. 440 begin with ◆.
  - `h[8]`: flag names, `h[9]`: variable names (ASCII, not text).
- Line break `\n`, at most 3 lines, up to 38 characters a line.
- Preserve all inline controls literally. Across scenes and ELF the complete observed set is
  `@PLYER @MYGROUP @MYHOMENM @HT @20 @21 @22 @23 @24 @BB @BE @BU @BL @BS @DE @CA @LL @RR @AP @TM @+L @+U @+A @++`
  and `%s %d %3d %02d %%`. The first three expand names. Colour and button meanings still need native
  box tests. Tokens can touch ordinary letters, e.g. `@RRx10`.
- Entries 13, 46, 52, 65 have exactly one zero count word in `h[7]`. No pool-size word follows it.

## EBOOT strings (ELF `work/re/EBOOT.ELF`; verified by reading them)
NUL-terminated cp932. End offsets below are exclusive. Each gap after a terminator is zero padding.

| Bank | ELF range | Targets | Pointers | Contents |
|---|---|---:|---:|---|
| database | 17ED28–19D06C | 3,304 | 4,123 | Names, bios, items, skills, places, quest log, battle, system and debug messages |
| grids | 1A339A–1A35F4 | 4 | 4 | Input data, including unaligned targets |
| kinsoku | 1A35F4–1A36A0 | 43 | 44 | Line-break data |
| prompts | 2326E0–232944 | 18 | 18 | Field and battle prompts |
| credits | 235014–2368F8 | 438 | 1,194 | Cast, roles, staff and blank cells |
| help | 248A30–249308 | 119 | 120 | Menu labels and instructions |

The third program header describes PSP relocations. For `R_MIPS_32` targets in the first load
segment the pointer word is the file offset minus `0xC0`. RAM address = file offset + `0x8803F40`.
The database pointer table occupies `0x2585D0..0x25C63C` (exclusive). No interior target in any
pool was found. A separate check of paired HI16/LO16 relocations found no direct target in the pools.

## Independent coverage sweep

`tools/textscan.py` scans every unpacked entry and the ELF at byte granularity before testing
coverage against the extracted spans. It looks for three consecutive kana and the 108 Japanese
names in the character glossary, including two-kana names. Adjacent dialogue lines can form
one continuous kana run. The glyph-code table is counted as font data.

The 15,445 overlapping binary hits outside those spans are reproducible on the pinned inputs.
There are 15,219 in .tx textures (often repeated `83 83` pixels), 140 in entry 5, 70 in maps,
one in GIM, five in repeated .ax/.bx numeric triples, three in RIFF, three in MPEG and three
in increasing numeric tables in the ELF. The only name hit is ニマ at entry 1306 offset
`0x34B25`, embedded in map bytes `7A AB BC 7A 83 6A 83 7D A8 86 78 48`. The check fails on
an unexpected class, count, name location or new ELF hit.

This establishes coverage of the indexed pools and probes for missed ranges. It cannot rule
out isolated kanji, text assembled by code, text drawn as images, movie speech or a separate
installed copy. Follow up with the marker build and the graphics survey.

## Line wrapper and drawer (verified by breakpoints on a dialogue line: `tools/debug/breakread.py`)
- The original wrapper at RAM 0x881824C advances the string cursor by 1 or 2 bytes but
  counts either as one displayed character towards the 24-character dialogue limit.
  See [markers.md](markers.md) and [boxes.tsv](../boxes.tsv) for the English stored-break path.
- Drawer: RAM 0x894EAE0; glyph lookup 0x894D75C (binary search over the sorted code table); single-byte characters
  (< 0x81) take their own branch at 0x894EC68.

## Fonts
| Font | Where | State |
|---|---|---|
| Full-width, 18 px cells, 2,180 glyphs | atlas: entry 5 at 0x168200 (512x1536, 4bpp, two glyphs per cell as 2-bit planes); code table: ELF 0x1A1FF8 (sorted cp932) | verified: rendered, pointer chain from the drawer |
| **Single-byte proportional Latin** (A-Z, a-z, digits, punctuation) | atlas: entry 5 at 0x6A700 (320x96); supported characters ELF 0x1A3108, widths ELF 0x1A3214, char-to-glyph ELF 0x1A318B, atlas X 0x1A3296 | **verified** live in the game's dialogue box via `tools/debug/msgview.py` |

So English can very likely be written as plain ASCII with the game's own variable-width font. Missing from its list:
`\`, `^`, backquote.

## Script buffer (verified: loader 0x08817478, constants in the code)
- The scene script is loaded at pool + 0x151000 (`[[0x08AEBB40]]`, 0x08C3E040 in the prologue), 256 KB. The loader
  returns 0 for a larger file but has already loaded it. The event pictures go to pool + 0x191000, right behind it.
- The English scene 15 (home base) was 281,996 bytes, so a picture would have overwritten its last lines.
  `insert.replace_scene` empties the two debug-name tables (h[8], h[9]) of a script that does not fit: the loader stores
  their addresses at scriptObj+0x410/0x414 and nothing reads them.

## Event interpreter (verified: `tools/debug/viewer.py` drives it)
- scriptObj+0x418: events, 44 bytes each, first word = its first command. +0x420: commands, 16 bytes each. +0x41C: answer
  sets, eight message numbers each, ended by -1. +0x40C: messages. u16 +0x8CC event, +0x8CE command counter, u8 +0x8D0
  step inside a command.
- Opcode 7 speech (message, speaker, voice), 9 notice (message), 10 prompt (message, answer set).
- Numbered strings: `0x0896ECE4(object, number)` returns the pointer from the table at ELF 0x2585D0. Nearly every menu
  asks through it.

## Name entry (verified in the game)
- Three key pages of 5 x 17 keys at ELF 0x1A339A, 0x1A3445, 0x1A34F0 (originally hiragana, katakana, full-width Latin). A
  fourth, ASCII page at 0x1A359B has a pointer but no tab. Handler 0x088101DC, drawing 0x08810A44; struct: name at 0,
  longest name +0x21, kind +0x22 (0 hero, 1 army, 2 headquarters), key +0x28, page +0x2A.
- `tools/names.py` turns the pages into ABC / abc / 123 with one byte per key and patches the counting. Longest names:
  hero 12, army 16, headquarters 10 letters. The game adds string e19cc84 (" Fortress") to the headquarters name and copies
  the result into 20 bytes (gameState+0x28); 16 letters plus the word would have overwritten what follows.

## Strings on screen (verified: `tools/debug/menus.py`)
- A screen asks for its numbered strings again on every frame, so changing a word of the pointer table in RAM changes the
  picture at once. Text drawer: 0x0894EA94 (a1 = text). Volatile memory (0x08400000-0x08800000) is unused by the game.
- Battle log builder 0x08856AB8 (line number, output buffer of 256 bytes). It appends 'A' + number to an enemy's name at six
  places; `tools/foes.py` puts a space before the letter.
