"""PSP_GAME/USRDIR/data.dat: the game's only archive (format: docs/re/archive.md).

    python -X utf8 tools/archive.py list              # id, offset, size, unpacked size, magic (TSV)
    python -X utf8 tools/archive.py x ID... --out DIR # unpack entries to DIR/<id>.bin
"""
import argparse
import struct
import zlib
from pathlib import Path

from paths import ROOT

DATA = ROOT / "work/iso/PSP_GAME/USRDIR/data.dat"
TABLE_END = 0x19800          # the table fills the file up to the first entry
UNUSED = 0xCDCDCDCD
CHUNK = 0x20000


def table(f):
    """[(offset, size), ...] indexed by file id."""
    f.seek(0)
    raw = f.read(TABLE_END)
    out = []
    for pos in range(0, len(raw), 8):
        off, size = struct.unpack_from("<II", raw, pos)
        if off == UNUSED:
            break
        out.append((off, size))
    return out


def read(f, entry):
    f.seek(entry[0])
    return f.read(entry[1])


def is_packed(blob):
    if len(blob) < 0x44:
        return False
    toc, chunk, _ = struct.unpack_from("<III", blob)
    return chunk == CHUNK and toc < len(blob) and blob[0x40:0x43] == b"\x1f\x8b\x08"


def unpack(blob):
    """A packed entry's plain bytes; any other entry unchanged."""
    if not is_packed(blob):
        return blob
    toc, _, total = struct.unpack_from("<III", blob)
    count, = struct.unpack_from("<I", blob, toc)
    out = bytearray()
    for i in range(count):
        off, size = struct.unpack_from("<II", blob, toc + 4 + i * 8)
        part = zlib.decompressobj(31).decompress(blob[off:])
        assert len(part) == size, (i, len(part), size)
        out += part
    assert len(out) == total, (len(out), total)
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["list", "x"])
    ap.add_argument("ids", nargs="*", type=int)
    ap.add_argument("--out", type=Path, default=ROOT / "work/unpacked")
    args = ap.parse_args()
    with open(DATA, "rb") as f:
        entries = table(f)
        if args.cmd == "list":
            print("id\toffset\tsize\tpacked\tplain\tmagic")
            for i, entry in enumerate(entries):
                blob = read(f, entry)
                plain = unpack(blob)
                print(f"{i}\t{entry[0]:#x}\t{entry[1]}\t{int(is_packed(blob))}\t{len(plain)}\t{plain[:8].hex()}")
        else:
            args.out.mkdir(parents=True, exist_ok=True)
            for i in args.ids:
                (args.out / f"{i:05d}.bin").write_bytes(unpack(read(f, entries[i])))


if __name__ == "__main__":
    main()
