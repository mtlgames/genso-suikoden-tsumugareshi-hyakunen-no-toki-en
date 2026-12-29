"""Independent unaligned kana/name sweep of the original files for extract.py."""
import re
from bisect import bisect_right
from collections import Counter

import archive
from paths import ROOT

# Probe every possible start, including strings glued to binary data. A cheap
# lead-byte filter keeps the regex engine out of long runs of unrelated bytes.
LEADS = re.compile(rb"[\x82\x83](?=.[\x82\x83].[\x82\x83].)", re.S)
KANA = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x7e\x80-\x96]){3}")
KATA = re.compile(rb"\x83(?=.[\x81\x83])", re.S)

# Overlapping three-kana windows in binary assets of the verified dump.
# One two-kana name also occurs by chance in a map. See docs/re/text.md.
MAGIC = {
    b"xt.\x0000.1": "texture", b".MAP1.00": "map", b"MIG.00.1": "GIM",
    b"bx.\x0000.1": "bx", b"ax.\x0000.1": "ax", b"RIFF": "RIFF",
    b"\0\0\1\xba": "MPEG",
}
EXPECTED = Counter({"texture": 15219, "font/UI": 140, "map": 70, "GIM": 1,
                    "bx": 4, "ax": 1, "RIFF": 3, "MPEG": 3, "map name": 1,
                    "ELF numeric table": 3})


def name_patterns():
    text = (ROOT / "glossary.md").read_text(encoding="utf-8")
    section = text.split("## Characters\n")[1].split("## Places\n")[0]
    names = {s.encode("cp932") for s in re.findall(r"^\| ([^|]+?) \|", section, re.M) if s != "JP"}
    if len(names) < 108:
        raise ValueError("incomplete name list")
    kana = {s for s in names if len(s) >= 4 and s[0] == 0x83 and s[2] in (0x81, 0x83)}
    return re.compile(b"|".join(map(re.escape, sorted(kana, key=len, reverse=True)))), names - kana


def probes(blob, names):
    for m in LEADS.finditer(blob):
        if KANA.match(blob, m.start()):
            yield m.start(), 6, "kana"
    pattern, others = names
    for m in KATA.finditer(blob):
        hit = pattern.match(blob, m.start())
        if hit:
            yield hit.start(), len(hit[0]), "name"
    for other in others:
        for m in re.finditer(re.escape(other), blob):
            yield m.start(), len(other), "name"


def outside(blob, names, spans):
    # A probe can straddle two adjacent dialogue lines. Merge only touching spans.
    merged = []
    for a, b in sorted(spans):
        if merged and a == merged[-1][1]:
            merged[-1] = merged[-1][0], b
        else:
            merged.append((a, b))
    spans = merged
    starts = [a for a, b in spans]
    for pos, size, kind in probes(blob, names):
        index = bisect_right(starts, pos) - 1
        if index < 0 or pos + size > spans[index][1]:
            yield pos, kind


def sweep(disc, base, entries, elf, banks, table):
    names = name_patterns()
    counts = Counter()

    def spans(rows):
        return [(r["offset"], r["offset"] + len(table.encode(r["jp"]))) for r in rows]

    for sid, entry in enumerate(entries):
        blob = archive.unpack(archive.read(disc, entry, base))
        ranges = spans(banks.get(f"scene_{sid:02d}", []))
        for pos, kind in outside(blob, names, ranges):
            if kind == "name":
                if (sid, pos) != (1306, 0x34B25):
                    raise ValueError(f"name outside text in entry {sid} at {pos:#x}")
                counts["map name"] += 1
                continue
            asset = next((key for magic, key in MAGIC.items() if blob.startswith(magic)), None)
            if sid == 5:
                asset = "font/UI"
            if not asset:
                raise ValueError(f"kana outside text in entry {sid} at {pos:#x}")
            counts[asset] += 1
    ranges = spans(r for key, rows in banks.items() if key.startswith("eboot_") for r in rows)
    ranges.append((0x1A1FF8, 0x1A3100))  # full-width glyph codes
    for pos, kind in outside(elf, names, ranges):
        if kind != "kana" or pos not in (0x253537, 0x253D2B, 0x25441F):
            raise ValueError(f"{kind} outside EBOOT text at {pos:#x}")
        counts["ELF numeric table"] += 1
    if len(entries) != 13031 or counts != EXPECTED:
        raise ValueError(f"unexpected scan: {len(entries)} entries, extra {counts - EXPECTED}, "
                         f"missing {EXPECTED - counts}")
    print(f"Scanned {len(entries):,} entries and EBOOT for kana and glossary names. "
          f"{sum(counts.values()):,} known binary matches, no new hits.")
