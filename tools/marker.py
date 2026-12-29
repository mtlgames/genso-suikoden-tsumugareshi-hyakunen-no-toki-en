"""Build a disposable ID-labelled ISO and export its width audit."""
import argparse
import hashlib
import string
import struct
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path

import archive
import build
import extract
import insert
import widths
from paths import ROOT

OUT = ROOT / "work/qa/marker"
IMAGE = ROOT / "build/suikoden_tsumu_marker.iso"
# First row of each run in the sorted, source-verified executable banks.
DATABASE = {
    0: "name", 209: "bio", 332: "ending", 535: "enemy", 667: "bio", 777: "debug",
    905: "star", 1013: "item", 1314: "item_info", 1611: "item", 1613: "job",
    1630: "skill", 1887: "skill_info", 1941: "skill_bar", 1981: "stat", 2012: "skill_bar",
    2068: "objective", 2239: "year", 2242: "place", 2416: "facility", 2469: "place",
    2491: "skill", 2520: "track", 2610: "mission", 2660: "save", 2666: "button",
    2717: "guide", 2784: "prompt", 2819: "answer", 2821: "prompt", 2846: "label",
    2929: "heading", 2955: "chapter", 2966: "article", 3079: "shop", 3083: "battle",
    3176: "guide", 3188: "label", 3220: "heading", 3235: "record", 3238: "stat",
    3298: "total",
}
HELP = {0: "facility", 11: "legacy", 12: "facility", 14: "shop", 20: "label", 48: "prompt",
        63: "guide", 90: "button"}


@cache
def script_boxes():
    result = {}
    with build.ROM.open("rb") as disc:
        base = next(lba * archive.SECTOR for path, lba, _, _ in build.iso9660.listing(disc)
                    if path == build.ARCHIVE)
        entries = archive.table(disc, base)
        for sid in range(14, 78):
            blob = archive.unpack(archive.read(disc, entries[sid], base))
            h = struct.unpack_from("<11I", blob)
            for op, n, _, _ in struct.iter_unpack("<4I", blob[h[1]:h[2]]):
                if op in (7, 9, 10):
                    result[f"s{sid:02}_{n:04}"] = "notice" if op == 9 else "dialogue"
    return result


def group(row, index):
    box = row["box"]
    if box == "dialogue":
        return script_boxes().get(row["id"], "choice")
    if box == "prompts":
        return "answer" if 13 <= index < 17 else "prompt"
    if box not in ("database", "help"):
        return box
    table = DATABASE if box == "database" else HELP
    key = table[max(k for k in table if k <= index)]
    if key == "article" and "\n" not in row["jp"] and index not in (3030, 3032):
        return "topic"
    if key == "stat" and "%" in row["jp"]:
        return "number"
    if key == "heading" and "%" in row["jp"]:
        return "guide"
    return key


def code(n):
    chars = string.digits + string.ascii_uppercase
    return (code(n//36) if n >= 36 else "") + chars[n % 36]


def marker(row, i, box, boxes):
    prefix = {"database": "", "help": "H", "prompts": "P", "credits": "C"}
    if row["id"].startswith("s"):
        tag = row["id"][1:]
    else:
        tag = prefix[row["box"]] + code(i)
    label = f"[{tag}]"
    if row["id"] == "s15_0115":
        label = "[F37]"  # bank 15 and index 115, both base 36, between two long variables
    width, size, _ = boxes[box]
    if box == "skill":
        width = min(width, boxes["command"][0])
    lines = []
    for line in row["jp"].split("\n"):
        tokens = "".join(extract.CONTROL.findall(line))
        text = label + tokens
        if box == "button":
            text = tokens + label
        if line.startswith("◆"):
            text = "◆" + text
        if box in ("dialogue", "choice", "notice", "article", "ending", "guide", "bio", "objective",
                   "item_info", "skill_info", "skill_bar", "prompt", "credits", "item", "skill", "name",
                   "place", "shop", "label", "facility", "topic", "chapter", "answer",
                   "enemy", "mission", "track", "heading", "record"):
            # Keep the wait icon last. Fill each line with complete words and a narrow tail.
            tail = "@BB" if tokens.endswith("@BB") else ""
            if tail:
                text = text[:-3]
            words = "The quick brown fox jumps over a lazy dog again"
            if box in ("bio", "ending", "item_info", "skill_info", "objective", "article"):
                words = "Wide"
            for word in words.split():
                if widths.pixels(widths.visible(text + " " + word + tail), size) > width:
                    break
                text += " " + word
            for glyph in ("W", "i"):
                while widths.pixels(widths.visible(text + glyph + tail), size) <= width:
                    text += glyph
            text += tail
        lines.append(text)
    return "\n".join(lines)


def generate(banks):
    boxes = widths.limits()
    audit = []
    edits = {}
    for rows in banks.values():
        for i, row in enumerate(rows):
            if row["status"] != "todo":
                continue
            box = group(row, i)
            en = marker(row, i, box, boxes)
            if extract.CONTROL.findall(row["jp"]) != extract.CONTROL.findall(en):
                raise ValueError(f"control mismatch {row['id']}")
            edits[row["id"]] = en.encode("cp932")
            audit.append((row["id"], box, row["jp"], en))
            other = {"name": "plate", "item": "equipment", "item_info": "inventory",
                     "skill": "command"}.get(box)
            if other:
                audit.append((row["id"] + "#2", other, row["jp"], en))
    if len(edits) != 20672:
        raise ValueError("marker count changed")
    widths.check(audit, boxes)
    return audit, edits


def export(audit):
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "ids.tsv").open("w", encoding="utf8") as f:
        for fields in audit:
            print(*(s.replace("\n", r"\n") for s in fields), sep="\t", file=f)
    with (OUT / "drawn.tsv").open("w", encoding="utf8") as f:
        for tag, group_name, jp, en in audit:
            print(tag, group_name, *(widths.visible(t).replace("\n", r"\n") for t in (jp, en)),
                  sep="\t", file=f)


def readback(changes, elf):
    import pyeboot
    with IMAGE.open("rb") as f, tempfile.TemporaryDirectory() as tmp:
        index = {p: (i * archive.SECTOR, n) for p, i, n, _ in build.iso9660.listing(f)}
        base, _ = index[build.ARCHIVE]
        entries = archive.table(f, base)
        for sid, blob in changes.items():
            if archive.unpack(archive.read(f, entries[sid], base)) != blob:
                raise ValueError(f"marker ISO mismatch at script {sid}")
        off, size = index[build.EBOOT]
        f.seek(off)
        src, check = Path(tmp) / "EBOOT.BIN", Path(tmp) / "check.elf"
        src.write_bytes(f.read(size))
        if src.read_bytes()[:4] != b"~PSP":
            raise ValueError("expected signed executable")
        pyeboot.decrypt(str(src), str(check))
        if check.read_bytes() != elf:
            raise ValueError("marker executable differs")
        f.seek(0)
        digest = hashlib.file_digest(f, "sha1").hexdigest()
        print(f"Read back {len(changes)} archive edits and signed ELF. ISO SHA-1", digest, flush=True)
        return digest


def verify(digest):
    python = [sys.executable, "-X", "utf8"]
    subprocess.run(python + ["tools/skill.py", "boxes.py", OUT / "drawn.tsv", widths.BOXES],
                   cwd=ROOT, check=True)
    shots = {ROOT / line.split("\t")[3] for line in widths.BOXES.read_text("utf8").splitlines()
             if line and not line.startswith("#")}
    shots.update(OUT / "font" / f"step{i:02}.png" for i in range(1, 6))
    for path in shots:
        if path.stat().st_mtime < IMAGE.stat().st_mtime:
            raise ValueError(f"retake stale shot {path}")
        if path.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"invalid screenshot {path}")
    smoke_image(digest)


def smoke_image(digest):
    python = [sys.executable, "-X", "utf8"]
    # A harness recheck of identical bytes can reuse a successful cold boot.
    smoke = OUT / "smoke"
    receipt = smoke / "passed.txt"
    final = smoke / "final.png"
    route = ROOT / "tools/routes/boot.txt"
    key = digest + " " + hashlib.sha256(route.read_bytes()).hexdigest()
    if (receipt.exists() and final.exists() and receipt.stat().st_mtime >= IMAGE.stat().st_mtime
            and receipt.read_text("ascii") == key + " " + hashlib.sha256(final.read_bytes()).hexdigest()):
        print("Cold boot verified for unchanged ISO, route and title shot")
        return
    subprocess.run(python + ["tools/skill.py", "emu.py", IMAGE, "--out", smoke,
                             "--route", route, "--smoke"], cwd=ROOT, check=True)
    receipt.write_text(key + " " + hashlib.sha256(final.read_bytes()).hexdigest(), encoding="ascii")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="check existing marker ISO and fresh tour evidence")
    mode.add_argument("--smoke", action="store_true", help="read back and smoke-test existing markers")
    ap.add_argument("--tour", action="store_true", help="regenerate proof on the marker ISO")
    args = ap.parse_args()
    banks = extract.extract()
    extract.verify(banks)
    audit, edits = generate(banks)
    export(audit)
    elf = insert.executable(insert.prewrapped(insert.latin_table(extract.ELF.read_bytes())), banks, edits)
    changes = dict(insert.scenes(banks, edits, room=0x50000))  # filler text: over the buffer the real text must fit
    if not (args.verify or args.smoke):
        build.build(IMAGE, changes=changes, eboot=insert.signed(elf))
    digest = readback(changes, elf)
    if args.tour:
        subprocess.run([sys.executable, "-X", "utf8", "tools/debug/box_tour.py"], cwd=ROOT, check=True)
    if args.verify:
        verify(digest)
    elif args.smoke:
        smoke_image(digest)


if __name__ == "__main__":
    main()
