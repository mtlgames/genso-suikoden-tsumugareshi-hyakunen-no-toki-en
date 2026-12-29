"""An English keyboard for the name entry: capitals, small letters, digits and signs as single-byte text.

The game copies two bytes per key, so a key that holds "A\\0" types and draws one single-byte letter in the proportional
font. What counts two bytes per typed character is patched to count one (docs/re/text.md, Name entry). The three pages
take the places and tabs of hiragana, katakana and full-width Latin; the labels are redrawn in gfx/shop.tsv.
"""
import struct

from writes import Log

RAM = 0x08803F40  # RAM address of ELF offset 0
COLUMNS, ROWS = 17, 5
# A blank key types a space. No @ (control codes), % (names pass through format strings) or backslash.
DIGITS = ["                 ", "  0123456789     ", "  -'.,!?&        "]
PAGES = {
    0x1A339A: ["  ABCDEFGHIJKLMNO", "  PQRSTUVWXYZ    ", *DIGITS],
    0x1A3445: ["  abcdefghijklmno", "  pqrstuvwxyz    ", *DIGITS],
    0x1A34F0: ["  0123456789     ", "  .,!?'\"-_&/     ", "  ()[]<>{}+=     ", "  :;*#$~|        ",
               "                 "],
}
SPACE = 0x21F320  # the full-width space that a name may not start with and that is cut from its end
PATCHES = {  # RAM address: (original instruction, new one, what it does)
    0x08810230: (0x34040001, 0x34040000, "open on the first page"),
    0x08810234: (0x34050010, 0x34050002, "start on its first letter"),
    0x08810864: (0xA080FFFE, 0x00000000, "backspace removes one byte"),
    0x0881187C: (0x0016B043, 0x00000000, "one slot per byte of the longest name"),
    0x08811A10: (0x00139843, 0x00000000, "one slot per typed byte"),
    0x08811AD4: (0x34060002, 0x34060001, "a slot draws one byte"),
    0x08811B28: (0x26310002, 0x26310001, "the next slot is one byte on"),
    0x088100DC: (0xA3A00002, 0xA3A00001, "trailing spaces: one byte each"),
    0x08810104: (0x2651FFFE, 0x2651FFFF, "trailing spaces: one byte each"),
    0x0881011C: (0x34060002, 0x34060001, "trailing spaces: one byte each"),
    0x08810134: (0xA240FFFE, 0x00000000, "trailing spaces: one byte each"),
    0x0881013C: (0x2673FFFE, 0x2673FFFF, "trailing spaces: one byte each"),
    0x08810140: (0x2652FFFE, 0x2652FFFF, "trailing spaces: one byte each"),
    0x08810148: (0x2631FFFE, 0x2631FFFF, "trailing spaces: one byte each"),
    # The name and " Fortress" (e19cc84) share the 20 bytes that held eight full-width letters and the Japanese suffix.
    0x08815DFC: (0x34040010, 0x3404000A, "a headquarters name has 10 letters"),
}
LONGEST = {"hero": 12, "army": 16, "home": 10}
HOME_BYTES = 20


def keys(rows):
    text = "".join(rows)
    if len(text) != COLUMNS * ROWS or any(len(row) != COLUMNS for row in rows) or set(text) & set("@%\\"):
        raise ValueError("bad keyboard page")
    return "".join(c + "\0" for c in text).encode("ascii")


def patch(elf, suffix, log=None):
    """suffix: the stored English of the word the game adds to the headquarters name."""
    if LONGEST["home"] + len(suffix) + 1 > HOME_BYTES or not suffix.startswith(b" "):
        raise ValueError(f"the headquarters name cannot take {suffix!r}")
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    for at, rows in PAGES.items():
        if elf[at + COLUMNS * ROWS * 2]:
            raise ValueError(f"unexpected keyboard page at {at:#x}")
        log.put(result, at, keys(rows), "keyboard page")
    if elf[SPACE:SPACE + 3] != b"\x81\x40\0":
        raise ValueError("unexpected space constant")
    log.put(result, SPACE, b" \0", "keyboard space")
    for address, (old, new, _) in PATCHES.items():
        at = address - RAM
        if struct.unpack_from("<I", elf, at)[0] != old:
            raise ValueError(f"unexpected instruction at {address:#x}")
        log.put(result, at, struct.pack("<I", new), "keyboard")
    return bytes(result)
