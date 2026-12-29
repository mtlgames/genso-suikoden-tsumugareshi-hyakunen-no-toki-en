"""Decode the game's ".tx 1.00" textures (format: docs/re/graphics.md).

    python -X utf8 tools/tex.py ID... [--out work/tex]   # data.dat entries -> <id>.png
"""
import argparse
import struct
from pathlib import Path

from PIL import Image

import archive
from paths import ROOT

MAGIC = b"xt.\x0000.1"     # ".tx 1.00" stored byte-swapped, like GIM's "MIG.00.1PSP"


def header(p):
    fmt, _, tw, th = struct.unpack_from("<4H", p, 8)
    width, height = struct.unpack_from("<2H", p, 22)
    data, clut = struct.unpack_from("<2I", p, 28)
    return fmt, tw, th, width, height, data, clut


def decode(p, swizzled=True):
    """RGBA image of a whole texture file."""
    fmt, _, _, width, height, data, clut = header(p)
    bits = {4: 4, 5: 8}[fmt]
    pitch = width * bits // 8
    if swizzled:
        pitch = (pitch + 15) // 16 * 16
        rows = (height + 7) // 8 * 8
        src = p[data:data + pitch * rows].ljust(pitch * rows, b"\0")
        raw = bytearray(pitch * rows)
        pos = 0
        for by in range(0, rows, 8):
            for bx in range(0, pitch, 16):
                for y in range(8):
                    at = (by + y) * pitch + bx
                    raw[at:at + 16] = src[pos:pos + 16]
                    pos += 16
    else:
        raw = p[data:data + pitch * height].ljust(pitch * height, b"\0")
    colours = 16 if bits == 4 else 256
    palette = [tuple(p[clut + i * 4:clut + i * 4 + 4].ljust(4, b"\0")) for i in range(colours)]
    if bits == 4:
        index = [n for b in raw for n in (b & 15, b >> 4)]
    else:
        index = list(raw)
    stride = pitch * 8 // bits
    image = Image.new("RGBA", (stride, height))
    image.putdata([palette[i] for i in index[:stride * height]])
    return image.crop((0, 0, width, height))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="+", type=int)
    ap.add_argument("--out", type=Path, default=ROOT / "work/tex")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with open(archive.DATA, "rb") as f:
        entries = archive.table(f)
        for i in args.ids:
            decode(archive.unpack(archive.read(f, entries[i]))).save(args.out / f"{i:05d}.png")


if __name__ == "__main__":
    main()
