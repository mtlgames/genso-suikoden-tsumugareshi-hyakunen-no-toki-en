"""Write audit of the English build: what differs from the original, held to ranges declared here from the original
data alone (no constant or buffer of the writers), and to the build's write log (tools/writes.py).

tools/phase7.py runs it on the built image. Each function returns a list of problems:
  image()        the ISO outside data.dat's content: directory records, moved extents, padding, every other byte
  data_archive() data.dat: the table, the slots, packed members and fill
  executable()   the decrypted program
  resource()     one changed data.dat entry, unpacked
"""
import mmap
import struct
import zlib

from PIL import Image

import archive
import build
import extract
import gfx
import pmf
import romdiff
import subtitles
import tex

SECTOR = archive.SECTOR
FILL = archive.FILL

# ---- the program: offsets in the decrypted ELF of the checked dump
FIXED = (
    (0x1A3108, 0x1A320D),  # Latin code and glyph tables
    (0x1A3214, 0x1A339A),  # Latin advances and atlas positions
    *((a - 0x08803F40, a - 0x08803F40 + 4)  # no-auto-wrap patch
      for a in (0x08816C6C, 0x08816E04, 0x0894F034, 0x0894F20C, 0x0896FFF4)),
    *((a, a + 170) for a in (0x1A339A, 0x1A3445, 0x1A34F0)),  # the three keyboard pages of the name entry
    (0x21F320, 0x21F322),  # its space constant
    *((a - 0x08803F40, a - 0x08803F40 + 4)  # its single-byte patches
      for a in (0x088100DC, 0x08810104, 0x0881011C, 0x08810134, 0x0881013C, 0x08810140, 0x08810148, 0x08810230,
                0x08810234, 0x08810864, 0x0881187C, 0x08811A10, 0x08811AD4, 0x08811B28, 0x08815DFC)),
    *((0x19E920 + 10 * i, 0x19E920 + 10 * i + 4) for i in (928, 953, 957, 958)),  # labels moved by sprites.MOVED
    *((a - 0x08803F40, a - 0x08803F40 + 4) for a in (0x088FA518, 0x088FA528,  # x and width of the product list
                                                              0x088EC8A8, 0x088EC8AC)),  # typing speed of the epilogue
    (0x0893D77C - 0x08803F40, 0x0893D77C - 0x08803F40 + 84),  # the width of a centred string
    # the calls that centre a string by its length: the call, the shift and the subtractions after it, by word
    *((a - 0x08803F40 + 4 * k, a - 0x08803F40 + 4 * k + 4) for words, calls in (
        ((0, 2, 3), (0x0880FBA8, 0x0880FE6C, 0x08840D58, 0x08852A74, 0x08852BC4, 0x08853090)),
        ((0, 4, 6), (0x0880FF0C,)), ((0, 4, 6, 8), (0x0881E8B8,)), ((0, 2, 3, 5), (0x0881E914, 0x0881E974)),
        ((0, 2, 3, 4), (0x08829A50, 0x0884074C, 0x088482A4, 0x08848794, 0x08848CA8, 0x0884E47C, 0x0884FAF0, 0x08850998,
                        0x088520D8)),
        ((0, 2), (0x0881659C,)), ((0, 2, 9), (0x08816B68,)), ((0, 6), (0x088EDF64,))) for a in calls for k in words),
    (0x1A35A0, 0x1A35C8),  # the enemy-letter helper, in the unused fourth key page
    *((a, a + 4) for a in (0x52CAC, 0x52D28, 0x52E00, 0x53178, 0x5333C, 0x53698)),  # its calls
)
# text pools that may hold English, with their ends; the input grids and the line-break table stay
POOLS = {"database": 0x19D06C, "prompts": 0x232944, "credits": 0x2368F8, "help": 0x249308}
# sprite records (x, y, w, h, page: u16) of the redrawn textures: the width may only grow; two cells moved (FIXED)
SPRITES = ((0x19E920, 720, 741), (0x19E920, 902, 947), (0x19E920, 951, 998), (0x19E920, 1054, 1057),
           (0x234716, 0, 3))
FONT_SHEET = (0x6A700 + 0x30, 0x6A700 + 0x30 + 320 * 96 // 2)  # entry 5: the 4bpp Latin sheet


def held(old, new, ranges, log=None):
    """Both directions: every changed byte lies in a declared range; with a log, every changed byte has a write, no
    two writes overlap, each replaced what it says, is in the result and stays inside the ranges."""
    spans = [range(a, b) for a, b in ranges]
    problems = [f"outside the declared ranges: {e}" for e in romdiff.check(old, new, spans, [])[0]]
    if log is not None:
        problems += [f"write log: {e}" for e in romdiff.check(old, new, [], list(log))[0]]
        for offset, _, data, by in log:
            at = offset
            while at < offset + len(data):
                end = max((b for a, b in ranges if a <= at < b), default=None)
                if end is None:
                    problems.append(f"write log: {by} at {offset:#x} leaves the declared ranges at {at:#x}")
                    break
                at = end
    return problems


def program_ranges(old, new_size, banks, english):
    """[(start, end)] the English build may change in the program."""
    phoff, = struct.unpack_from("<I", old, 28)
    rel, = struct.unpack_from("<I", old, phoff + 64 + 4)
    rel_size, = struct.unpack_from("<I", old, phoff + 64 + 16)
    first, = struct.unpack_from("<I", old, phoff + 4)
    ranges = list(FIXED)
    pointers = set()
    for pool, end in POOLS.items():
        rows = banks["eboot_" + pool]
        for row, after in zip(rows, [r["offset"] for r in rows[1:]] + [end]):
            if row["id"] in english and row["status"] != "data":
                ranges.append((row["offset"], after))
                pointers.update(row["ptr"])
    ranges += [(p, p + 4) for p in pointers]
    for at in range(rel, rel + rel_size, 8):  # the type and base word of a translated pointer's relocation
        if struct.unpack_from("<I", old, at)[0] + first in pointers:
            ranges.append((at + 4, at + 8))
    ranges += [(table + 10 * i + 4, table + 10 * i + 6) for table, a, b in SPRITES for i in range(a, b + 1)]
    ranges += [(44, 46), (phoff + 64, phoff + 128)]  # header count; one segment header added, one moved
    if new_size > len(old):
        ranges.append((len(old), new_size))
    return ranges


def appended(old, new, banks, english):
    """The added segment holds exactly the moved strings, and every translated pointer reaches its English."""
    phoff, = struct.unpack_from("<I", old, 28)
    rel, = struct.unpack_from("<I", old, phoff + 64 + 4)
    rel_size, = struct.unpack_from("<I", old, phoff + 64 + 16)
    first, = struct.unpack_from("<I", old, phoff + 4)
    start = (len(old) + 63) & ~63
    grown = len(new) > len(old)
    if grown:
        kind, offset, _, _, size = struct.unpack_from("<5I", new, phoff + 64)
        if any(new[len(old):start]) or (kind, offset, size) != (1, start, len(new) - start):
            return ["the added segment's header or padding is wrong"]
    info = {struct.unpack_from("<I", old, at)[0] + first: struct.unpack_from("<I", new, at + 4)[0]
            for at in range(rel, rel + rel_size, 8)}  # the moved relocation table keeps its file offset
    problems, used = [], {}
    for name, rows in banks.items():
        for row in rows if name.startswith("eboot_") else ():
            if row["id"] not in english:
                continue
            raw = english[row["id"]] + b"\0"
            for ptr in row["ptr"]:
                value, = struct.unpack_from("<I", new, ptr)
                moved = info.get(ptr) == 0x20002  # R_MIPS_32 against the third segment
                at = value + (start if moved else first)
                if new[at:at + len(raw)] != raw:
                    problems.append(f"{row['id']}: the pointer at {ptr:#x} does not reach its English")
                elif moved:
                    used[at] = len(raw)
    at = start
    for offset, size in sorted(used.items()):
        if offset != at:
            break
        at += size
    if grown and at != len(new):
        problems.append(f"the added segment holds bytes no pointer reaches, from {at:#x}")
    return problems


def executable(old, new, banks, english, log):
    if len(new) < len(old):
        return ["the program shrank"]
    problems = held(old, new, program_ranges(old, len(new), banks, english), log)
    for table, a, b in SPRITES:
        for i in range(a, b + 1):
            at = table + 10 * i + 4
            if new[at:at + 2] != old[at:at + 2] and struct.unpack_from("<H", new, at) < struct.unpack_from("<H", old, at):
                problems.append(f"sprite record {i} of {table:#x} narrowed")
    return problems + appended(old, new, banks, english)


# ---- unpacked resources
def texture_ranges(old, offset, rects, palette):
    """[(start, end)] of the pixel bytes under the label rects (the whole picture and palette when it is rebuilt)."""
    fmt, _, _, width = struct.unpack_from("<4H", old, offset + 8)
    w, h = struct.unpack_from("<2H", old, offset + 22)
    data, clut = struct.unpack_from("<2I", old, offset + 28)
    bits = {4: 4, 5: 8}[fmt]
    pitch = (w * bits // 8 + 15) // 16 * 16
    if palette:
        return [(offset + data, offset + data + pitch * ((h + 7) // 8 * 8)),
                (offset + clut, offset + clut + 4 * (1 << bits))]
    used = set()
    for x, y, rw, rh in rects:
        for row in range(y, y + rh):
            for byte in range(x * bits // 8, ((x + rw) * bits + 7) // 8):
                used.add(offset + data + (row // 8 * (pitch // 16) + byte // 16) * 128 + row % 8 * 16 + byte % 16)
    spans = []
    for at in sorted(used):
        if spans and spans[-1][1] == at:
            spans[-1][1] = at + 1
        else:
            spans.append([at, at + 1])
    return [tuple(s) for s in spans]


def outside_rects(old, new, offset, rects):
    """Whether the built texture shows another pixel outside the label rects."""
    a, b = tex.decode(old[offset:]), tex.decode(new[offset:])
    for x, y, w, h in rects:
        a.paste((0, 0, 0, 0), (x, y, x + w, y + h))
        b.paste((0, 0, 0, 0), (x, y, x + w, y + h))
    return a.tobytes() != b.tobytes()


def scene(old, new, rows, english):
    """The message table rebuilt from the script's rows; the header's later section offsets moved by its growth;
    every other byte the original's. A script past the game's 256 KB buffer has empty debug-name tables instead."""
    h = struct.unpack_from("<11I", old)
    strings = [english[r["id"]] if r["id"] in english else extract.codec().encode(r["jp"]) for r in rows]
    offsets = [0]
    for raw in strings:
        offsets.append(offsets[-1] + len(raw))
    table = struct.pack(f"<{len(offsets) + 1}I", len(strings), *offsets) + b"".join(strings)
    table += bytes(-len(table) % 4)
    delta = len(table) - (h[8] - h[7])
    ends, names = [v + delta for v in h[8:]], old[h[8]:]
    if len(old) + delta > 256 * 1024:
        ends, names = [ends[0], ends[0] + 8, ends[0] + 16], bytes(16)
    header = struct.pack("<11I", *h[:8], *ends)
    if new != header + old[44:h[7]] + table + names:
        return ["differs from the original outside its message table, or the table is not the script's"]
    return [] if len(new) <= 256 * 1024 else ["larger than the game's script buffer"]


def scene_log(old, new, log):
    """The scene's writes (the header, the message table and, where they do not fit, the debug names) give the built
    entry from the original."""
    h = struct.unpack_from("<11I", old)
    writes = sorted(log or ())
    spans = [(offset, len(was)) for offset, was, _, _ in writes]
    if spans not in ([(0, 44), (h[7], h[8] - h[7])], [(0, 44), (h[7], h[8] - h[7]), (h[8], h[10] - h[8])]):
        return ["write log: not one write of the header and one of the message table"]
    result = bytearray(old)
    for offset, was, data, by in reversed(writes):
        if old[offset:offset + len(was)] != was:
            return [f"write log: {by} at {offset:#x} did not replace what it says"]
        result[offset:offset + len(was)] = data
    return [] if result == new else ["write log: the writes do not give the built entry"]


def required(banks):
    """The data.dat entries the English build must change, from the original's scene banks, the Latin font, the
    graphics-text survey (docs/re/graphics.md) and the voiced movies (movies/speech.tsv): nothing a writer made."""
    return ({int(name[6:]) for name in banks if name.startswith("scene_")} | {5}
            | {int(ref.split(":")[0]) for ref in gfx.survey()} | set(subtitles.voiced()))


def required_problems(entries, banks):
    wanted = required(banks)
    return ([f"data.dat entry {i}: the build does not make it" for i in sorted(wanted - set(entries))]
            + [f"data.dat entry {i}: the build changes it, and nothing requires it" for i in sorted(set(entries) - wanted)])


def redraws():
    """{entry: [(ref, offset, approved redraw)]} of every surveyed texture (tools/check.py holds gfx/out current)."""
    groups = {ref: group for group, images in gfx.groups().items() for ref, _, _ in images}
    result = {}
    for ref in gfx.survey():
        entry, offset = ref.split(":")
        path = gfx.target(groups[ref], ref) if ref in groups else None
        result.setdefault(int(entry), []).append((ref, int(offset, 16), path))
    return result


def content(index, old, new):
    """What a required entry, unpacked, must hold in the built image: a change, its approved redraws, its subtitles."""
    if new == old:
        return [f"data.dat entry {index}: still the original"]
    problems = []
    for ref, offset, path in redraws().get(index, []):
        if path is None or not path.exists():
            problems.append(f"texture {ref}: no redraw")
        elif tex.decode(new[offset:]).tobytes() != Image.open(path).convert("RGBA").tobytes():
            problems.append(f"texture {ref}: does not show its redraw {path.name}")
    if index in subtitles.voiced():
        problems += ([f"movie {p}" for p in subtitles.missing(index, new)] if index in subtitles.cues()
                     else [f"movie {index}: voiced, and it has no subtitles"])
    return problems


def movie_ranges(old, cues):
    """The packs of the groups of pictures that show a subtitle."""
    spans, ranges, frame = subtitles.shown(cues), [], 0
    for a, b, count in pmf.gops(pmf.packs(old)):
        if any(first < frame + count and last > frame for first, last, _ in spans):
            ranges.append((pmf.HDR + a * pmf.PACK, pmf.HDR + b * pmf.PACK))
        frame += count
    return ranges


def resource(index, old, new, banks, english, log):
    """Problems of data.dat entry `index`, unpacked."""
    images = [(int(ref.split(":")[1], 16), [r[0] for r in rows], palette)
              for path in sorted(gfx.GFX.glob("*.tsv")) for ref, palette, rows in gfx.parse(path)
              if int(ref.split(":")[0]) == index]
    rows = banks.get(f"scene_{index:02d}")
    if index in subtitles.MOVIES and index in subtitles.cues():
        if len(old) != len(new):
            return [f"data.dat entry {index}: resized"]
        ranges = movie_ranges(old, subtitles.cues()[index])
        found = held(old, new, ranges, log or [])
        if sorted((offset, offset + len(data)) for offset, _, data, _ in log or ()) != ranges:
            found.append("write log: not one write per subtitled group of pictures")
    elif rows is not None and not images:
        found = scene(old, new, rows, english) + scene_log(old, new, log)
    elif images or index == 5:
        if len(old) != len(new):
            return [f"data.dat entry {index}: resized"]
        ranges = [FONT_SHEET] if index == 5 else []
        for offset, rects, palette in images:
            ranges += texture_ranges(old, offset, rects, palette)
        found = held(old, new, ranges, log)
        found += [f"texture {index}:{offset:x} shows changes outside its labels"
                  for offset, rects, _ in images if outside_rects(old, new, offset, rects)]
    else:
        found = ["changed, and nothing declares it may"]
    return [f"data.dat entry {index}: {p}" for p in found]


# ---- the archive and the image
def members(blob):
    """The gzip members of a packed entry; raises when its padding is not fill."""
    toc, _, total = struct.unpack_from("<III", blob)
    count, = struct.unpack_from("<I", blob, toc)
    offsets = [o for o, _ in struct.iter_unpack("<II", blob[toc + 4:toc + 4 + 8 * count])]
    if blob[12:64] != FILL * 52 or offsets[0] != 64 or len(blob) != toc + 4 + 8 * count:
        raise ValueError("packed header")
    result = []
    for start, end in zip(offsets, offsets[1:] + [toc]):
        stream = zlib.decompressobj(31)
        stream.decompress(blob[start:end])
        pad = stream.unused_data
        if not stream.eof or pad != FILL * len(pad) or len(pad) >= 64:
            raise ValueError("member padding")
        result.append(blob[start:end])
    return result


def data_archive(old, new, changed):
    """old, new: the two data.dat images (bytes or mmap slices); changed: the entry ids the build edits."""
    class Reader:
        def __init__(self, blob):
            self.blob, self.at = blob, 0

        def seek(self, at):
            self.at = at

        def read(self, n):
            return bytes(self.blob[self.at:self.at + n])

    a, b = archive.table(Reader(old)), archive.table(Reader(new))
    if len(a) != len(b):
        return ["data.dat has another number of entries"]
    problems = []
    end_of = lambda offset, size: offset + size + (-size % SECTOR)
    tail = end_of(*a[-1])
    index = bytearray(FILL * archive.TABLE_END)
    for i, ((offset, size), (at, length)) in enumerate(zip(a, b)):
        slot = end_of(offset, size) - offset
        was, now = old[offset:offset + size], new[at:at + length]
        if i not in changed:
            if (at, length) != (offset, size) or new[offset:offset + slot] != old[offset:offset + slot]:
                problems.append(f"data.dat entry {i}: its slot changed without a reason")
        elif length <= slot:
            if at != offset or new[offset + length:offset + slot] != FILL * (slot - length):
                problems.append(f"data.dat entry {i}: moved, or its slot is not filled")
        else:
            space = end_of(at, length) - at
            if at != tail or new[offset:offset + slot] != FILL * slot or new[at + length:at + space] != FILL * (space - length):
                problems.append(f"data.dat entry {i}: not appended in order with fill around it")
            tail = at + space
        struct.pack_into("<II", index, i * 8, at, length)
        if i in changed and archive.is_packed(was):
            try:
                before, after = members(was), members(now)
            except (ValueError, zlib.error, struct.error) as error:
                problems.append(f"data.dat entry {i}: {error}")
                continue
            plain = archive.unpack(was), archive.unpack(now)
            for n, (x, y) in enumerate(zip(before, after)):
                chunk = slice(n * archive.CHUNK, (n + 1) * archive.CHUNK)
                if plain[0][chunk] == plain[1][chunk] and x != y:
                    problems.append(f"data.dat entry {i}: unchanged chunk {n} was repacked")
    if new[:archive.TABLE_END] != index:
        problems.append("data.dat's table has bytes no entry accounts for")
    if len(new) != tail:
        problems.append(f"data.dat is {len(new)} bytes, its entries end at {tail}")
    return problems


def image(old_path, new_path, changed):
    """The whole built ISO against the original: (problems, built program bytes)."""
    problems = []
    with old_path.open("rb") as f, new_path.open("rb") as g, \
            mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as old, \
            mmap.mmap(g.fileno(), 0, access=mmap.ACCESS_READ) as new:
        a = {p: (lba, size, pos) for p, lba, size, pos in build.iso9660.listing(f)}
        b = {p: (lba, size, pos) for p, lba, size, pos in build.iso9660.listing(g)}
        if a.keys() != b.keys():
            return ["the file list differs"], b""
        start = a[build.ARCHIVE][0] * SECTOR
        size, grown = a[build.ARCHIVE][1], b[build.ARCHIVE][1]
        delta = (grown - size) // SECTOR
        lba, length, record = a[build.EBOOT]
        built_lba, built = b[build.EBOOT][:2]
        sectors = -(-length // SECTOR) * SECTOR
        needed = -(-built // SECTOR) * SECTOR
        appended_ = needed if needed > sectors else 0  # a program that outgrew its extent goes after everything else
        if len(new) - len(old) != grown - size + appended_:
            problems.append("the image grew by another amount than data.dat and a moved program")
        for path, (at, old_length, pos) in a.items():
            expected = at + delta if path == build.INSTALL else at
            if path == build.EBOOT and appended_:
                expected = (len(new) - appended_) // SECTOR
            if b[path][0] != expected or b[path][2] != pos:
                problems.append(f"{path}: moved")
            if path not in (build.ARCHIVE, build.EBOOT) and b[path][1] != old_length:
                problems.append(f"{path}: resized")
        if lba * SECTOR + sectors > start:
            return problems + ["the program's extent is not before data.dat"], b""
        extent = max(needed, sectors) if not appended_ else needed
        if any(new[built_lba * SECTOR + built:built_lba * SECTOR + extent]):
            problems.append("the program's padding is not zero")
        # the volume size, the directory records and, if the program stayed, its extent may differ before data.dat
        records = ((16 * SECTOR + 80, len(new) // SECTOR),
                   (a[build.ARCHIVE][2] + 10, grown), (a[build.INSTALL][2] + 2, b[build.INSTALL][0]),
                   (record + 2, built_lba), (record + 10, built))
        allowed = [] if appended_ else [(lba * SECTOR, lba * SECTOR + sectors)]
        for at, value in records:
            allowed.append((at, at + 8))
            if at + 8 > start or new[at:at + 8] != build.iso9660.both(value):
                problems.append(f"directory or volume field at {at:#x} is wrong")
        problems += held(old[:start], new[:start], allowed)
        problems += data_archive(old[start:start + size], new[start:start + grown], changed)
        for at in range(start + size, len(old), 1 << 22):
            end = min(at + (1 << 22), len(old))
            if old[at:end] != new[at + grown - size:end + grown - size]:
                problems.append(f"bytes after data.dat differ from {at:#x}")
                break
        program = bytes(new[built_lba * SECTOR:built_lba * SECTOR + built])
    return problems, program


def check_debug_off():
    """Verify the built ISO contains only declared production edits and no debug tool hooks."""
    import english, phase7
    from paths import BUILD, ROM
    banks = extract.extract()
    texts = english.edits()
    problems, program = image(ROM, BUILD, required(banks))
    if program:
        elf = phase7.decrypted(program)
        orig = extract.ELF.read_bytes()
        problems += held(orig, elf, program_ranges(orig, len(elf), banks, texts))
    return problems


if __name__ == "__main__":
    import sys
    bad = check_debug_off()
    print("\n".join(bad[:30]) or "debug_off ok: built ISO matches declared production ranges only")
    sys.exit(int(bool(bad)))
