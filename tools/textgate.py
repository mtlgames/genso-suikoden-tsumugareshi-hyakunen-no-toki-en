"""The final text, as the build stores it: box export and leftover-Japanese scans (tools/check.py, tools/phase7.py).

    python -X utf8 tools/textgate.py

boxes    every English row, wrapped and with its variables at their widest, once per view it is drawn in
         (work/qa/boxes/text.tsv), through the skill's boxes.py and docs/boxes.tsv, and measured in pixels
scenes   no Japanese at all in any rebuilt message pool (kanji-only runs included)
program  no kana run anywhere in the program (the scan for readers nothing extracted), and none of any kind, kanji-only
         included, where a relocated address points: data words and the HI16/LO16 pairs in code
Every hit that may stay is one line of docs/jp_left.tsv (offset, length, what it is) and must hold the original bytes.
"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import english
import extract
import insert
import layout
import widths
from paths import ROOT
from skill import SCRIPTS

sys.path.append(SCRIPTS)
import boxes  # noqa: E402

KNOWN = ROOT / "docs/jp_left.tsv"
EXPORT = ROOT / "work/qa/boxes/text.tsv"


def export(texts):
    """[(id, group, Japanese, English)] as drawn."""
    result = []
    for eid, text in texts.items():
        groups, _, _, jp = layout.meta()[eid]
        shown = [widths.visible(t.replace("\r", "")).replace("\n", r"\n") for t in (jp, text)]
        result += [(eid + (f"#{n + 1}" if n else ""), group, *shown) for n, group in enumerate(groups)]
    return result


def box_problems(texts):
    rows = export(texts)
    EXPORT.parent.mkdir(parents=True, exist_ok=True)
    EXPORT.write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    problems = boxes.problems(rows, boxes.read_tsv(str(widths.BOXES), 4), str(ROOT))
    for eid, text in texts.items():
        problems += [f"{eid}: {p}" for p in layout.problems(eid, text)]
    return problems


def references(elf):
    """File offsets every relocated address of the program points at."""
    phoff, = struct.unpack_from("<I", elf, 28)
    count, = struct.unpack_from("<H", elf, 44)
    heads = [struct.unpack_from("<8I", elf, phoff + 32 * i) for i in range(count)]
    bases = [(h[2], h[1] - h[2]) for h in heads[:-1]]  # (address, file offset - address) of each loaded segment
    result, high = set(), None
    for at in range(heads[-1][1], heads[-1][1] + heads[-1][4], 8):
        where, info = struct.unpack_from("<II", elf, at)
        kind, base, target = info & 0xFF, bases[info >> 8 & 0xFF][0], bases[info >> 16 & 0xFF][0]
        slot = where + base + bases[info >> 8 & 0xFF][1]
        word, = struct.unpack_from("<I", elf, slot)
        address = None
        if kind == 2:  # R_MIPS_32
            address = word + target
        elif kind == 5:  # HI16: the address is complete at the next LO16
            high = (word & 0xFFFF) << 16
        elif kind == 6 and high is not None:
            address = high + ((word & 0xFFFF ^ 0x8000) - 0x8000) + target
        if address is not None:
            for vaddr, delta in bases:
                if vaddr <= address and 0 <= address + delta < len(elf):
                    offset = address + delta
            result.add(offset)
    return sorted(result)


def known():
    """[(offset, length, reason)]"""
    result = []
    for line in KNOWN.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            offset, length, reason = line.split("\t")
            result.append((int(offset, 16), int(length), reason))
    return result


def jp_left(path, *args):
    done = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "jp_left.py"), str(path), "--sjis", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode not in (0, 1) or done.returncode and not done.stdout.strip():
        raise ValueError(f"jp_left.py failed: {done.stderr[-500:]}")
    return done.stdout.strip().splitlines() if done.returncode else []


def program_problems(elf):
    original = extract.ELF.read_bytes()
    problems = [f"docs/jp_left.tsv {offset:#x}: the bytes there are not the original's ({reason})"
                for offset, length, reason in known() if elf[offset:offset + length] != original[offset:offset + length]]
    with tempfile.TemporaryDirectory() as folder:
        program, listed, slots = (Path(folder) / n for n in ("program.bin", "known.txt", "slots.txt"))
        program.write_bytes(elf)
        listed.write_text("".join(f"{offset:x}\n" for offset, _, _ in known()), encoding="utf-8")
        slots.write_text("".join(f"0 {t:x}\n" for t in references(elf)), encoding="utf-8")
        for name, args in (("whole program", ["--min", "4"]),
                           ("referenced text", ["--kanji-runs", "--min", "2", "--slots", str(slots)])):
            problems += [f"Japanese, {name}: {line}" for line in jp_left(program, "--known", str(listed), *args)
                         if not line.startswith(("0 Japanese", "0 spaced"))]
    return problems


def scene_problems(entries, banks):
    """Every scene of the banks is scanned: one that entries lacks is a problem."""
    scenes = sorted(int(name[6:]) for name in banks if name.startswith("scene_"))
    if not scenes:
        return ["no message pool to scan"]
    if missed := [i for i in scenes if i not in entries]:
        return [f"no message pool to scan for scenes {missed}"]
    pool = bytearray()
    for index in scenes:
        head = struct.unpack_from("<11I", entries[index])
        pool += entries[index][head[7]:head[8]]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "pools.bin"
        path.write_bytes(pool)
        return [f"Japanese in a message pool: {line}" for line in jp_left(path, "--kanji-runs", "--min", "2")]


def problems(texts, banks, entries, elf):
    """texts: english.edits(), the stored bytes."""
    shown = {eid: raw.decode("cp932") for eid, raw in texts.items()}
    return box_problems(shown) + scene_problems(entries, banks) + program_problems(elf)


def main():
    banks = extract.extract()
    texts = english.edits()
    entries = {i: blob for i, blob in insert.scenes(banks, texts) if i != 5}
    found = problems(texts, banks, entries, english.program(banks, texts))
    print("\n".join(found[:40]) or f"final text ok: {len(texts)} rows, boxes and Japanese scans")
    return int(bool(found))


if __name__ == "__main__":
    raise SystemExit(main())
