"""Widen the game's sprite rectangles to the English drawn into its label textures.

The executable holds tables of records (x, y, width, height, page: u16) drawn by index: 1,145 of them at ELF
0x19e920, 143 at 0x234716. A label's record is as wide as its Japanese, so wider English in the same cell is cut off.
RANGES lists the records of each redrawn texture that serve less than the whole cell (found by matching record origins
to the label rects of gfx/*.tsv); a record only ever grows, and never past its label's rect.
"""
import struct

import numpy as np

from writes import Log

MENU, BATTLE, SIZE = 0x19E920, 0x234716, 10
# texture: (table, first record, last record)
RANGES = {"5:156a40": (MENU, 902, 947), "5:15b140": (MENU, 951, 998), "5:13d300": (MENU, 720, 741),
          "5:12c6c0": (MENU, 1054, 1057), "8:1a5c40": (BATTLE, 0, 3)}


def widened(elf, ref, rows, image):
    """{file offset of a record: new width} for one texture; rows are its gfx rows, image the drawn English."""
    ink = np.asarray(image)[..., 3] > 16
    table, first, last = RANGES[ref]
    result = {}
    for at in range(table + SIZE * first, table + SIZE * (last + 1), SIZE):
        x, y, w, _, _ = struct.unpack_from("<5H", elf, at)
        for (rx, ry, rw, rh), *_ in rows:
            if (x, y) != (rx, ry):
                continue
            columns = np.flatnonzero(ink[ry:ry + rh, rx:rx + rw].any(0))
            if len(columns) and columns[-1] + 1 > w:
                result[at] = int(columns[-1]) + 1
            break
    return result


def patch(elf, labels, log=None):
    """labels: [(ref, rows, drawn image)] of every redrawn texture."""
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    done = set()
    for ref, rows, image in labels:
        if ref in RANGES:
            widths = widened(elf, ref, rows, image)
            if not widths:
                raise ValueError(f"no sprite record of {ref} needs the English width: the table moved?")
            for at, width in widths.items():
                log.put(result, at + 4, struct.pack("<H", width), f"sprite width {ref}")
            done.add(ref)
    if done != RANGES.keys():
        raise ValueError(f"sprite ranges without a texture: {RANGES.keys() - done}")
    return bytes(result)
