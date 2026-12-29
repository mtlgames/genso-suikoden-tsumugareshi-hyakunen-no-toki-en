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


def palette(p):
    fmt, *_, clut = header(p)
    return [tuple(p[clut + i * 4:clut + i * 4 + 4].ljust(4, b"\0")) for i in range({4: 16, 5: 256}[fmt])]


def quantize(image, colours):
    """The image in at most `colours` RGBA colours, for a texture that gets a new palette."""
    return image.quantize(colours, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).convert("RGBA")


def encode(p, image, written=None):
    """The texture bytes `p` (header first, swizzled) showing `image`: pixels that did not change keep their index. The
    palette is replaced only when the image has a colour outside it. `written` (a set) receives every offset written."""
    fmt, _, _, width, height, data, clut = header(p)
    if image.size != (width, height):
        raise ValueError(f"{image.size} image for a {width}x{height} texture")
    colours, new, old = palette(p), list(image.getdata()), list(decode(p).getdata())
    used = sorted(set(new))
    keep = set(used) <= set(colours)
    if not keep:
        if len(used) > len(colours):
            raise ValueError(f"{len(used)} colours in a {len(colours)}-colour texture")
        colours = used + [(0, 0, 0, 0)] * (len(colours) - len(used))
    index = {c: i for i, c in reversed(list(enumerate(colours)))}
    bits = {4: 4, 5: 8}[fmt]
    pitch = (width * bits // 8 + 15) // 16 * 16
    result = bytearray(p)
    for n, (a, b) in enumerate(zip(old, new)):
        if a == b and keep:
            continue
        y, x = divmod(n, width)
        by = x * bits // 8
        pos = data + (y // 8 * (pitch // 16) + by // 16) * 128 + y % 8 * 16 + by % 16
        if written is not None:
            written.add(pos)
        if bits == 8:
            result[pos] = index[b]
        elif x % 2:
            result[pos] = result[pos] & 0x0F | index[b] << 4
        else:
            result[pos] = result[pos] & 0xF0 | index[b]
    if not keep:
        result[clut:clut + 4 * len(colours)] = b"".join(map(bytes, colours))
        if written is not None:
            written.update(range(clut, clut + 4 * len(colours)))
    return bytes(result)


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
