"""Condensed Latin font for the English build: same atlas, code table and size, new shapes and advances.

The original letters average 8.1 px at size 14, so a shared skill name (82 px) held ten of them. Fira Sans Condensed
averages 5.5. The marker build keeps the original font (tools/insert.py).
"""
import struct
from functools import cache

from PIL import Image, ImageDraw, ImageFont

import extract
import insert
from paths import ROOT
from writes import Log

FONT = ROOT / "fonts/FiraSansCondensed/FiraSansCondensed-Medium.ttf"
ATLAS = 0x6A700
CODES, GLYPHS, WIDTHS, XS = 0x1A3108, 0x1A318B, 0x1A3214, 0x1A3296
COUNT = 130
CELL, BASELINE = 18, 13.75  # leaves room for the tail of "g"
SIZE = 16.8  # for the advances: capitals as tall as the original's
DRAWN = 16  # the engine truncates advance * size / 18, so letters drawn at SIZE would touch
# DOT keeps the dots of "..." apart. "i" at its own 4 gets 3 px in dialogue and fuses with its neighbours ("Vermilion");
# at 5 it gets 4 there and still 3 in the menus (size 14).
SPACE, WIDER = 5, {".": 6, "i": 5}
ROWS = (26, 52, 78, 104, 130)  # the drawer finds the atlas row from the glyph number


@cache
def cells():
    """{glyph: (char, x, y, width)}, one row of the atlas per 26 glyphs."""
    elf = insert.latin_table(extract.ELF.read_bytes())
    font = ImageFont.truetype(FONT, SIZE)
    chars = {g: chr(c) for c, g in zip(elf[CODES:CODES + COUNT], elf[GLYPHS:GLYPHS + COUNT])}
    result, x, row = {}, 0, 0
    for glyph in range(COUNT):
        if glyph == ROWS[row]:
            x, row = 0, row + 1
        char = chars.get(glyph, "@" if glyph == 79 else " ")
        if glyph == 79:  # drawn for any code the table lacks
            char = "@"
        width = {" ": SPACE, **WIDER}.get(char) or max(3, round(font.getlength(char)))
        if char == " ":
            result[glyph] = (char, 316, row * CELL, width)  # blank right edge, kept clear below
            continue
        result[glyph] = (char, x, row * CELL, width)
        x += width + 1  # bilinear filtering reads the next column
        if x > 316:
            raise ValueError(f"atlas row {row} full")
    return result


@cache
def metrics():
    elf = insert.latin_table(extract.ELF.read_bytes())
    table = {chr(c): cells()[g][3] for c, g in zip(elf[CODES:CODES + COUNT], elf[GLYPHS:GLYPHS + COUNT])}
    table["@"] = cells()[79][3]
    return table


def patch_elf(elf, log=None):
    """New advances and atlas positions; expects insert.latin_table's code table."""
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    glyphs = [cells()[g] for g in range(COUNT)]
    log.put(result, WIDTHS, bytes(width for _, _, _, width in glyphs), "latin advances")
    log.put(result, XS, struct.pack(f"<{COUNT}H", *(x for _, x, _, _ in glyphs)), "latin positions")
    return bytes(result)


@cache
def image():
    font = ImageFont.truetype(FONT, DRAWN)
    sheet =Image.new("L", (320, 96), 0)
    for char, x, y, width in cells().values():
        if char == " ":
            continue
        cell = Image.new("L", (width, CELL), 0)
        ImageDraw.Draw(cell).text((0.5 * (char == "i"), BASELINE), char, 255, font=font, anchor="ls")
        sheet.paste(cell, (x, y))
    return sheet


def patch_atlas(blob, log=None):
    """Entry 5 with its swizzled 4bpp Latin sheet redrawn; the palette is a 16-step alpha ramp."""
    if blob[ATLAS:ATLAS + 8] != b"xt.\x0000.1":
        raise ValueError("unexpected font")
    log = Log(blob) if log is None else log
    result = bytearray(blob)
    pixels = image().load()
    sheet = bytearray(320 * 96 // 2)
    for y in range(96):
        for x in range(0, 320, 2):
            pos = (y // 8 * 10 + x // 32) * 128 + y % 8 * 16 + x % 32 // 2
            low, high = (min(15, (pixels[x + i, y] + 8) // 17) for i in (0, 1))
            sheet[pos] = low | high << 4
    log.put(result, ATLAS + 0x30, sheet, "latin sheet")
    return bytes(result)
