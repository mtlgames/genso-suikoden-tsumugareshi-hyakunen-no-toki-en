"""Relocate cp932 strings using the validated extraction, preserving non-text bytes."""
import struct
import tempfile
from pathlib import Path

import archive
import build
import extract
from paths import ROM
from writes import Log


def latin_table(elf, log=None):
    """Replace three redundant space aliases with ASCII punctuation."""
    log = Log(elf) if log is None else log
    table = list(zip(elf[0x1a3108:0x1a318a], elf[0x1a318b:]))
    for i, code in enumerate((92, 94, 96)):
        if table[26+i] != (32, 116+i):
            raise ValueError("unexpected Latin table")
        table[26+i] = (code, 116+i)
    table.sort(key=lambda pair: pair[0])
    data = bytearray(elf)
    log.put(data, 0x1a3108, bytes(char for char, glyph in table), "latin codes")
    log.put(data, 0x1a318b, bytes(glyph for char, glyph in table), "latin glyphs")
    return bytes(data)


def latin_atlas(blob):
    """Original 9x18 glyphs in unused cells of entry 5's swizzled T4 font."""
    start = 0x6A700
    if blob[start:start+8] != b"xt.\x0000.1":
        raise ValueError("unexpected font")
    result = bytearray(blob)
    for i, x0 in enumerate((144, 156, 168)):
        for y in range(18):
            for x in range(9):
                xx, yy = x0+x, 72+y
                pos = start + 0x30 + (yy//8*10 + xx//32)*128 + yy%8*16 + xx%32//2
                shift = xx%2*4
                if blob[pos] >> shift & 15:
                    raise ValueError("occupied glyph")
                if i == 0:  # backslash
                    distance = abs(x - (1 + (y-2)*0.48)) if 2 <= y <= 15 else 9
                elif i == 1:  # caret
                    distance = abs(abs(x-4) - (y-2)*0.57) if 2 <= y <= 8 else 9
                else:  # grave
                    distance = abs(x - (2 + (y-2)*0.82)) if 2 <= y <= 5 else 9
                result[pos] |= min(15, max(0, round(25 - 16*distance))) << shift
    return bytes(result)


def prewrapped(elf, log=None):
    """Use the native no-auto-wrap path in both measurement and drawing.

    Preserve explicit LF resets, glyph advances, variable expansion and paging.
    The script wrapper has two callers. Generic text also has a line-count
    pass and a separate size calculator, both of which must agree with draw.
    """
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    for addr, old, new in (
        (0x08816C6C, 0x340B0018, 0x340B00FF),  # ori t3,zero,255
        (0x08816E04, 0x340B0018, 0x340B00FF),
        (0x0894F034, 0x1085001F, 0x1000001F),  # beq zero,zero,same target
        (0x0894F20C, 0x5085002E, 0x5000002E),  # beql, preserve delay slot
        (0x0896FFF4, 0x10A6002E, 0x1000002E),
    ):
        offset = addr - 0x08803F40
        if struct.unpack_from("<I", elf, offset)[0] != old:
            raise ValueError(f"unexpected wrapper at {addr:#x}")
        log.put(result, offset, struct.pack("<I", new), "wrapper")
    return bytes(result)


SCRIPT_MAX = 0x40000  # the script buffer; the event pictures are loaded right behind it (docs/re/text.md)


def replace_scene(blob, strings, log=None, room=SCRIPT_MAX):
    log = Log(blob) if log is None else log
    h = list(struct.unpack_from("<11I", blob))
    if not strings:
        return blob
    offsets = [0]
    for raw in strings:
        offsets.append(offsets[-1] + len(raw))
    table = struct.pack(f"<{len(offsets)+1}I", len(strings), *offsets) + b"".join(strings)
    table += bytes(-len(table) % 4)
    result = bytearray(blob)
    grown = len(table) - (h[8] - h[7])
    h[8:] = [end + grown for end in h[8:]]
    if h[10] > SCRIPT_MAX:
        # The debug names of the flags and variables: the loader stores their addresses, nothing reads them.
        log.splice(result, h[8] - grown, h[10] - h[8], bytes(16), "debug names")
        h[9:] = [h[8] + 8, h[8] + 16]
        if h[10] > room:
            raise ValueError(f"script of {h[10]:#x} bytes: the game's buffer holds {SCRIPT_MAX:#x}")
    log.splice(result, h[7], h[8] - grown - h[7], table, "message table")
    log.put(result, 0, struct.pack("<11I", *h), "scene header")
    if [r for _, _, r in extract.section(result, h[7], h[8])] != strings:
        raise ValueError("bad script relocation")
    return bytes(result)


def scenes(banks, edits, logs=None, room=SCRIPT_MAX):
    """(id, unpacked entry) of the font and every scene; logs: a dict that receives each scene's write log."""
    with ROM.open("rb") as disc:
        base = next(lba * archive.SECTOR for path, lba, _, _ in build.iso9660.listing(disc)
                    if path == build.ARCHIVE)
        table = archive.table(disc, base)
        yield 5, latin_atlas(archive.unpack(archive.read(disc, table[5], base)))
        for name, rows in banks.items():
            if name.startswith("scene_"):
                sid = int(name[6:])
                original = archive.unpack(archive.read(disc, table[sid], base))
                strings = [edits[r["id"]] if r["id"] in edits else extract.codec().encode(r["jp"])
                           for r in rows]
                log = Log(original)
                if logs is not None:
                    logs[sid] = log
                yield sid, replace_scene(original, strings, log, room)


PHDR = struct.Struct("<8I")  # type, offset, vaddr, paddr, filesz, memsz, flags, align
PT_LOAD, PSP_REL = 1, 0x700000A0
R_MIPS_32 = 2


def add_segment(elf, data, moved, log=None):
    """Append `data` as a third loaded segment and point the words in `moved` at it.

    moved: {file offset of a pointer word: offset in data}. A PSP relocation entry is (vaddr, type | base << 8 |
    target << 16); base and target are program header indexes. The new segment takes index 2 and the relocation
    header moves to 3 (its entries are also found through the section table, which is untouched).
    """
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    phoff, = struct.unpack_from("<I", elf, 28)
    phnum, = struct.unpack_from("<H", elf, 44)
    heads = [PHDR.unpack_from(elf, phoff + 32 * i) for i in range(phnum)]
    if ([h[0] for h in heads] != [PT_LOAD, PT_LOAD, PSP_REL] or heads[0][2]
            or phoff + 32 * 4 > heads[0][1]):
        raise ValueError("unexpected program headers")
    (_, first, _, _, size, _, _, _), (_, _, vaddr, _, _, memsz, _, _), rel = heads
    found = {}
    for pos in range(rel[1], rel[1] + rel[4], 8):
        where, info = struct.unpack_from("<II", elf, pos)
        if info & 0xFFFF == R_MIPS_32 and where + first in moved:  # base segment 0
            if info >> 16 or where >= size or where + first in found:
                raise ValueError(f"unexpected relocation at {where + first:#x}")
            found[where + first] = pos
    if found.keys() != moved.keys():
        raise ValueError(f"no relocation for pointers {[hex(p) for p in moved.keys() - found.keys()][:5]}")
    for ptr, offset in moved.items():
        log.put(result, ptr, struct.pack("<I", offset), "moved pointer")
        log.put(result, found[ptr] + 4, struct.pack("<I", R_MIPS_32 | 2 << 16), "relocation base")
    pad = bytes(-len(result) % 64)
    start = len(result) + len(pad)
    log.put(result, len(result), pad + bytes(data), "added segment")
    base = (vaddr + memsz + 63) & ~63
    log.put(result, phoff + 64, PHDR.pack(PT_LOAD, start, base, 0, len(data), len(data), 4, 64)
            + PHDR.pack(*rel), "program headers")
    log.put(result, 44, struct.pack("<H", 4), "header count")
    return bytes(result)


def executable(elf, banks, edits, log=None):
    """Pool only edited slots. Pack longest first into contiguous spans between protected rows.

    What does not fit the pools goes into an added segment (add_segment).
    """
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    spans = []
    targets = []
    for name, _, end, _, _ in extract.POOLS:
        rows = banks["eboot_" + name]
        for i, row in enumerate(rows):
            if row["id"] not in edits:
                continue
            if row["status"] == "data":
                raise ValueError("protected target")
            start = row["offset"]
            stop = rows[i+1]["offset"] if i+1 < len(rows) else end
            if spans and spans[-1][1] == start:
                spans[-1][1] = stop
            else:
                spans.append([start, stop])
            targets.append(row)
    pools = [(start, bytearray(stop-start)) for start, stop in spans]  # each written once, when full
    extra, moved, pointers = bytearray(), {}, []
    for row in sorted(targets, key=lambda r: -len(edits[r["id"]])):
        raw = edits[row["id"]] + b"\0"
        for span, (start, pool) in zip(spans, pools):
            pos = span[0]
            if span[1] - pos >= len(raw):
                pool[pos-start:pos-start+len(raw)] = raw
                span[0] += len(raw)
                pointers += [(ptr, pos - 0xC0) for ptr in row["ptr"]]
                break
        else:
            for ptr in row["ptr"]:
                moved[ptr] = len(extra)
            extra += raw
    for start, pool in pools:
        log.put(result, start, pool, "text pool")
    for ptr, value in pointers:
        log.put(result, ptr, struct.pack("<I", value), "pointer")
    built = add_segment(result, extra, moved, log) if extra else bytes(result)
    check_pointers(built, banks, edits, moved)
    return built


def check_pointers(elf, banks, edits, moved):
    """Every extracted pointer of the built executable reaches its row's string."""
    new = struct.unpack_from("<I", elf, struct.unpack_from("<I", elf, 28)[0] + 64 + 4)[0] if moved else 0
    for name, rows in banks.items():
        if not name.startswith("eboot_"):
            continue
        for row in rows:
            raw = edits.get(row["id"])
            if raw is None:
                raw = extract.codec().encode(row["jp"])
            for ptr in row["ptr"]:
                value, = struct.unpack_from("<I", elf, ptr)
                pos = value + (new if ptr in moved else 0xC0)
                if elf[pos:pos+len(raw)+1] != raw + b"\0":
                    raise ValueError(f"bad relocation {row['id']} at {ptr:#x}")


def signed(elf):
    import pyeboot
    with tempfile.TemporaryDirectory() as folder:
        src, dest, check = (Path(folder) / n for n in ("input.elf", "EBOOT.BIN", "check.elf"))
        src.write_bytes(elf)
        pyeboot.sign(str(src), str(dest), "1")
        pyeboot.decrypt(str(dest), str(check))
        if check.read_bytes() != elf or dest.read_bytes()[:4] != b"~PSP":
            raise ValueError("EBOOT failed signed roundtrip")
        return dest.read_bytes()
