"""Native advances, expansion bounds and stored line limits for the English script."""
from functools import cache
import re

import extract
import insert
from paths import ROOT

BOXES = ROOT / "docs/boxes.tsv"
NAMES = ("@PLYER", "@MYGROUP", "@MYHOMENM")


@cache
def metrics():
    elf = insert.latin_table(extract.ELF.read_bytes())
    widths = elf[0x1A3214:0x1A3296]
    table = {chr(c): widths[g] for c, g in zip(elf[0x1A3108:0x1A318A], elf[0x1A318B:])}
    # 0x0894D8A0 returns index 79 for a miss. That's the actual @ bitmap.
    table["@"] = widths[79]
    return table


def limits():
    boxes = {}
    for line in BOXES.read_text(encoding="utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        group, wrap, width, shot, note = line.split("\t")
        size, rows, _ = note.split(" ", 2)
        if wrap != "px" or group in boxes:
            raise ValueError(line)
        boxes[group] = int(width), int(size), int(rows)
    return boxes


def visible(text):
    # formatScriptMessage consumes doubled name tags as one substitution.
    for tag in NAMES:
        text = text.replace(tag * 2, "Ｗ" * (6 if tag == "@PLYER" else 10))
    def expand(match):
        token = match[0]
        if token in NAMES:
            raise ValueError(f"unpaired {token}")
        if token.startswith("@2"):
            return ""
        if token == "%s":
            return "Ｗ" * 10
        if token.startswith("%"):
            return {"%d": "9999999", "%3d": "999", "%02d": "99", "%%": "%"}[token]
        return "●" * (2 if token in ("@BS", "@BE") else 1)
    return extract.CONTROL.sub(expand, text)


def pixels(line, size=16):
    widths = metrics()
    total = 0
    for c in line:
        if ord(c) >= 128:
            total += size
        elif c in widths:
            total += max(1, widths[c] * size // 18)
        else:
            raise ValueError(f"unsupported Latin glyph {c!r}")
    return total


def check(audit, boxes):
    seen = set()
    for tag, group, jp, en in audit:
        width, size, rows = boxes[group]
        seen.add(group)
        if extract.CONTROL.findall(jp) != extract.CONTROL.findall(en):
            raise ValueError(f"{tag}: control order changed")
        if re.search(r"[@]", extract.CONTROL.sub("", en)):
            raise ValueError(f"{tag}: unknown control")
        rendered = visible(en)
        if rendered.count("\n") >= min(rows, jp.count("\n")+1):
            raise ValueError(f"{tag}: extra line in {group}")
        for line in rendered.split("\n"):
            n = pixels(line, size)
            if n > width:
                raise ValueError(f"{tag}: {group} {n} > {width}px: {line}")
        if tag.startswith("s") and max(len(t.encode("cp932")) for t in (rendered, en)) > 331:
            raise ValueError(f"{tag}: dialogue buffer overflow")
    if seen != boxes.keys():
        raise ValueError(f"unused boxes {boxes.keys()-seen}")
