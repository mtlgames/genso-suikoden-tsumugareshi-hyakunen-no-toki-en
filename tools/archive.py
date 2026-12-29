"""PSP_GAME/USRDIR/data.dat: the game's only archive (format: docs/re/archive.md).

    python -X utf8 tools/archive.py list              # id, offset, size, unpacked size, magic (TSV)
    python -X utf8 tools/archive.py x ID... --out DIR # unpack entries to DIR/<id>.bin
"""
import argparse
import struct
import zlib
from functools import cache
from pathlib import Path

from paths import ROOT

DATA = ROOT / "work/iso/PSP_GAME/USRDIR/data.dat"
TABLE_END = 0x19800          # the table fills the file up to the first entry
UNUSED = 0xCDCDCDCD
CHUNK = 0x20000
SECTOR = 2048
FILL = b"\xcd"


def table(f, base=0):
    """[(offset, size), ...] indexed by file id."""
    f.seek(base)
    raw = f.read(TABLE_END)
    out = []
    for pos in range(0, len(raw), 8):
        off, size = struct.unpack_from("<II", raw, pos)
        if off == UNUSED:
            break
        out.append((off, size))
    return out


def read(f, entry, base=0):
    f.seek(base + entry[0])
    data = f.read(entry[1])
    if len(data) != entry[1]:
        raise ValueError(f"short read at {entry[0]:#x}")
    return data


def is_packed(blob):
    if len(blob) < 0x44:
        return False
    toc, chunk, _ = struct.unpack_from("<III", blob)
    return chunk == CHUNK and toc < len(blob) and blob[0x40:0x43] == b"\x1f\x8b\x08"


def _chunks(blob):
    """Yield decoded data and its original gzip member including alignment bytes."""
    toc, _, total = struct.unpack_from("<III", blob)
    count, = struct.unpack_from("<I", blob, toc)
    if count != (total + CHUNK - 1) // CHUNK or toc + 4 + count * 8 != len(blob):
        raise ValueError("bad chunk table")
    records = list(struct.iter_unpack("<II", blob[toc + 4:]))
    for i, (off, size) in enumerate(records):
        end = records[i + 1][0] if i + 1 < count else toc
        member = blob[off:end]
        part = zlib.decompress(member, 31)
        if len(part) != size or size != min(CHUNK, total - i * CHUNK):
            raise ValueError(f"bad size for chunk {i}")
        yield part, member


def unpack(blob):
    """A packed entry's plain bytes; any other entry unchanged."""
    if not is_packed(blob):
        return blob
    return b"".join(part for part, _ in _chunks(blob))


@cache
def unpacked(index):
    """Entry `index` of the original archive, unpacked."""
    return unpack(stored(index))


def stored(index):
    """Entry `index` of the original archive as stored: from work/iso, else from the disc image."""
    path, base = DATA, 0
    if not DATA.exists():
        import build  # imports this module

        path = build.ROM
        with open(path, "rb") as f:
            base = next(lba * SECTOR for name, lba, _, _ in build.iso9660.listing(f) if name == build.ARCHIVE)
    with open(path, "rb") as f:
        return read(f, table(f, base)[index], base)


def pack(plain, original=None):
    """Build a packed entry. Reuse unchanged members, including non-CD padding."""
    if not plain:
        raise ValueError("empty packed entry")
    old = _chunks(original) if original is not None else iter(())
    out = bytearray(FILL * 64)
    records = []
    for pos in range(0, len(plain), CHUNK):
        part = plain[pos:pos + CHUNK]
        records.append((len(out), len(part)))
        previous, member = next(old, (None, None))
        if previous != part:
            member = bytearray(zlib.compress(part, level=6, wbits=31))
            member[9] = 11  # gzip OS field used by the original packer
        out.extend(member)
        out.extend(FILL * (-len(out) % 64))
    struct.pack_into("<III", out, 0, len(out), CHUNK, len(plain))
    out.extend(struct.pack("<I", len(records)))
    for offset, size in records:
        out.extend(struct.pack("<II", offset, size))
    return bytes(out)


def rebuild(source, dest, changes=None, base=0):
    """Rebuild data.dat at file offset zero, taking plain replacements by entry id.

    Leave every other entry in its original slot. Append outgrown entries so that
    a size change never shifts the following movies, audio or other assets.
    """
    entries = table(source, base)
    changes = changes or {}
    unknown = changes.keys() - range(len(entries))
    if unknown:
        raise ValueError(f"unknown data.dat ids: {unknown}")
    last, size = entries[-1]
    tail = last + size + (-size % SECTOR)
    index = bytearray(FILL * TABLE_END)
    dest.seek(0)
    dest.truncate()
    dest.seek(TABLE_END)
    for i, entry in enumerate(entries):
        start, size = entry
        if start != dest.tell():
            raise ValueError(f"unexpected sector layout at entry {i}")
        blob = read(source, entry, base)
        plain = unpack(blob)
        edited = changes.get(i, plain)
        stored = pack(edited, blob) if is_packed(blob) else edited
        if i in changes and unpack(stored) != edited:
            raise ValueError(f"entry {i} did not roundtrip")
        slot = size + (-size % SECTOR)
        if len(stored) > slot:
            dest.write(FILL * slot)
            dest.seek(tail)
            struct.pack_into("<II", index, i * 8, tail, len(stored))
            dest.write(stored)
            dest.write(FILL * (-len(stored) % SECTOR))
            tail = dest.tell()
            dest.seek(start + slot)
        else:
            struct.pack_into("<II", index, i * 8, start, len(stored))
            dest.write(stored)
            dest.write(FILL * (slot - len(stored)))
    dest.seek(0)
    dest.write(index)
    dest.seek(0)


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
