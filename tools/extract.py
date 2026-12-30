"""Extract the original script and EBOOT text. See docs/re/text.md.

    python -X utf8 tools/extract.py          # create missing banks only
    python -X utf8 tools/extract.py --check  # verify original bytes and checked-in sources
"""
import argparse
import hashlib
import json
import re
import struct
import sys
import tempfile
from collections import defaultdict
from functools import cache
from pathlib import Path

import archive
import check_rom
from paths import ROM, ROOT
from skill import SCRIPTS
from tbl import Table

sys.path.append(SCRIPTS)
import iso9660  # noqa: E402

ELF = ROOT / "work/re/EBOOT.ELF"
ELF_SHA256 = "c62c8b968c566b16d3208c5894e433dfcc5b3e462ec5be0d153ac6994bab2265"
SCRIPT = ROOT / "script"
EMPTY = {13, 46, 52, 65}
# File ranges are half-open. Counts include empty targets and all duplicate pointers.
# name, start, end, distinct targets, pointer words
POOLS = (
    ("database", 0x17ED28, 0x19D06C, 3304, 4123),
    ("grids", 0x1A339A, 0x1A35F4, 4, 4),
    ("kinsoku", 0x1A35F4, 0x1A36A0, 43, 44),
    ("prompts", 0x2326E0, 0x232944, 18, 18),
    ("credits", 0x235014, 0x2368F8, 438, 1194),
    ("help", 0x248A30, 0x249308, 119, 120),
)
CONTROL = re.compile(r"@(?:PLYER|MYGROUP|MYHOMENM|HT|2[0-4]|B[BEULS]|DE|CA|LL|RR|AP|TM|\+[+ALU])"
                     r"|%(?:s|d|3d|02d|%)")


@cache
def codec():
    """Build the skill's table in memory from the standard Windows-31J mapping."""
    # A literal '[' must roundtrip as [5B], even before two hex digits and ']'.
    # Four staff names use FA B1 for 﨑. Prefer it over the duplicate ED 95.
    lines = ["FAB1=﨑"]
    lines.extend(f"{c:02X}={chr(c)}" for c in range(32, 127) if c != ord("["))
    lines.extend(f"{c:02X}={bytes([c]).decode('cp932')}" for c in range(0xA1, 0xE0))
    for lead in (*range(0x81, 0xA0), *range(0xE0, 0xFD)):
        for trail in range(0x40, 0xFD):
            pair = bytes((lead, trail))
            try:
                lines.append(f"{pair.hex()}={pair.decode('cp932')}")
            except UnicodeDecodeError:
                continue
    table = Table(lines)
    # A .tbl line cannot contain a literal newline.
    table.dec[b"\n"] = "\n"
    table.enc["\n"] = b"\n"
    return table


def row(label, start, slots, raw, box, lang):
    table = codec()
    jp, used = table.decode(raw, length=len(raw))
    if used != len(raw) or table.encode(jp) != raw:
        raise ValueError(f"{label}: incomplete or lossy decoding at {start:#x}")
    if re.search(r"[@%]", CONTROL.sub("", jp)):
        raise ValueError(f"{label}: unclassified control in {jp!r}")
    status, notes = "todo", ""
    if box in ("grids", "kinsoku") or not jp.strip():
        status, notes = "data", "Input or layout data" if jp.strip() else "Blank target"
    elif box == "database" and (0x1951F4 <= start < 0x195328 or 0x19A1C8 <= start < 0x19A284):
        status, notes = "data", "Animation or sound identifier"
    elif (label.startswith("e") and raw.isascii()) or re.fullmatch("OP|S[0-9]{3}", jp):
        status, notes = "keep", "ASCII label or format"
    return dict(id=label, offset=start, ptr=slots, jp=jp, **{lang: ""}, max=None,
                box=box, status=status, notes=notes)


def section(blob, start, stop):
    """Validate a complete offset table including its size word and final padding."""
    count, = struct.unpack_from("<I", blob, start)
    if not count:
        if stop != start + 4:
            raise ValueError(f"unexpected bytes after empty table at {start:#x}")
        return
    base = start + 8 + 4 * count
    if base > stop:
        raise ValueError(f"offset table overruns section at {start:#x}")
    offsets = struct.unpack_from(f"<{count + 1}I", blob, start + 4)
    end = base + offsets[-1]
    if offsets[0] or ((end + 3) & ~3) != stop or any(blob[end:stop]):
        raise ValueError(f"unaccounted pool bytes at {start:#x}")
    for index, (a, b) in enumerate(zip(offsets, offsets[1:])):
        if b < a:
            raise ValueError(f"descending offsets at {start:#x} index {index}")
        yield base + a, start + 4 + 4 * index, blob[base + a:base + b]


def scene(sid, blob, lang):
    h = struct.unpack_from("<11I", blob)
    if h[1] != 44 or list(h[1:]) != sorted(h[1:]) or h[10] != len(blob):
        raise ValueError(f"entry {sid}: bad script header")
    for j in (8, 9):
        for _, _, name in section(blob, h[j], h[j + 1]):
            if not name.isascii():
                raise ValueError(f"entry {sid}: unexpected text in flag/variable names")
    rows = []
    for index, (pos, slot, raw) in enumerate(section(blob, h[7], h[8])):
        box = "choice" if raw.startswith("◆".encode("cp932")) else "dialogue"
        rows.append(row(f"s{sid:02d}_{index:04d}", pos, [slot], raw, box, lang))
    if (not rows) != (sid in EMPTY):
        raise ValueError(f"entry {sid}: unexpected message count {len(rows)}")
    return rows


def references(elf):
    """Collect R_MIPS_32 words in either segment that target the first load segment."""
    refs = defaultdict(list)
    # Third program header is PT_PSPREL1.
    _, start, _, _, size = struct.unpack_from("<5I", elf, 52 + 2 * 32)
    for offset, kind in struct.iter_unpack("<II", elf[start:start + size]):
        if kind in (2, 0x102):
            slot = offset + (0xC0 if kind == 2 else 0x264F00)
            target, = struct.unpack_from("<I", elf, slot)
            refs[target + 0xC0].append(slot)
    return refs


def bank(elf, refs, pool, lang):
    name, start, end, targets, slots = pool
    addresses = sorted(i for i in refs if start <= i < end)
    if len(addresses) != targets or sum(len(refs[i]) for i in addresses) != slots:
        raise ValueError(f"{name}: unexpected target or pointer count")
    rows = []
    cursor = start
    for pos in addresses:
        # Some targets have 4- or 8-byte alignment padding. Inspect every gap.
        if pos < cursor or any(elf[cursor:pos]):
            raise ValueError(f"{name}: interior pointer or missed text at {pos:#x}")
        zero = elf.index(0, pos, end)
        rows.append(row(f"e{pos:06x}", pos, sorted(refs[pos]), elf[pos:zero], name, lang))
        cursor = zero + 1
    if any(elf[cursor:end]):
        raise ValueError(f"{name}: missing text after {cursor:#x}")
    return rows


def ensure_elf():
    """Decrypt the original program to ELF when it is missing (fresh clone, or after clean.py)."""
    if ELF.is_file():
        return
    import pyeboot
    check_rom.check()
    with ROM.open("rb") as disc:
        lba, size = next((lba, n) for path, lba, n, _ in iso9660.listing(disc)
                         if path == "/PSP_GAME/SYSDIR/EBOOT.BIN")
        disc.seek(lba * archive.SECTOR)
        signed = disc.read(size)
    ELF.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ELF.parent) as folder:
        source, plain = Path(folder) / "EBOOT.BIN", Path(folder) / "EBOOT.ELF"
        source.write_bytes(signed)
        pyeboot.decrypt(str(source), str(plain))
        if hashlib.sha256(plain.read_bytes()).hexdigest() != ELF_SHA256:
            raise ValueError("the decrypted EBOOT.BIN is not the original NPJH50535 ELF")
        plain.replace(ELF)


def extract(lang="en", *, scan=False):
    check_rom.check()
    ensure_elf()
    elf = ELF.read_bytes()
    if hashlib.sha256(elf).hexdigest() != ELF_SHA256:
        raise ValueError(f"{ELF}: expected the original NPJH50535 ELF (docs/re/archive.md)")
    banks = {}
    with ROM.open("rb") as disc:
        base = next(lba * archive.SECTOR for path, lba, _, _ in iso9660.listing(disc)
                    if path == "/PSP_GAME/USRDIR/data.dat")
        entries = archive.table(disc, base)
        for sid in range(13, 78):
            blob = archive.unpack(archive.read(disc, entries[sid], base))
            rows = scene(sid, blob, lang)
            if rows:
                banks[f"scene_{sid:02d}"] = rows
    if sum(map(len, banks.values())) != 17002:
        raise ValueError("incomplete scene coverage")
    refs = references(elf)
    for pool in POOLS:
        banks["eboot_" + pool[0]] = bank(elf, refs, pool, lang)
    if scan:
        import textscan
        with ROM.open("rb") as disc:
            textscan.sweep(disc, base, entries, elf, banks, codec())
    return banks


def write_missing(banks, folder=SCRIPT):
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in banks.items():
        path = folder / (name + ".json")
        if not path.exists():
            with path.open("x", encoding="utf-8", newline="\n") as f:
                json.dump(rows, f, ensure_ascii=False, indent=1)
                f.write("\n")


def verify(banks, folder=SCRIPT, lang="en"):
    files = {path.stem for path in folder.glob("*.json")}
    if files != banks.keys():
        raise ValueError(f"missing or unexpected banks: {sorted(files ^ banks.keys())}")
    for name, originals in banks.items():
        rows = json.loads((folder / (name + ".json")).read_text("utf-8"))
        if len(rows) != len(originals):
            raise ValueError(f"{name}: expected {len(originals)} rows, found {len(rows)}")
        for actual, source in zip(rows, originals):
            for key in ("id", "offset", "ptr", "jp"):
                if actual.get(key) != source[key]:
                    raise ValueError(f"{name} {source['id']}: mismatch in {key}")
            if not isinstance(actual.get(lang), str):
                raise ValueError(f"{name} {source['id']}: missing {lang} text field")
            if source["status"] == "data" and (actual["status"] != "data" or actual[lang]):
                raise ValueError(f"{name} {source['id']}: protected data changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="read-only verification")
    parser.add_argument("--lang", default="en", help="target field (default en)")
    args = parser.parse_args()
    if not re.fullmatch("[a-z]{2}", args.lang) or args.lang in ("jp", "id"):
        parser.error("expected a two-letter target field other than jp or id")
    banks = extract(args.lang, scan=args.check)
    if not args.check:
        write_missing(banks)
    verify(banks, lang=args.lang)
    rows = [r for group in banks.values() for r in group]
    print(f"{len(banks)} banks, {len(rows):,} byte-exact rows, "
          f"{sum(len(r['ptr']) for r in rows):,} pointer slots verified")


if __name__ == "__main__":
    main()
