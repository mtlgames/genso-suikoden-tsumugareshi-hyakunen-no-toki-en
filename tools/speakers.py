"""Speaker, box group and event order of every scene message, read from the event commands (docs/re/text.md).

    python -X utf8 tools/speakers.py          write work/speakers.json {id: [speaker name, group]} and the readable
                                              script work/read/scene_NN.txt (id | speaker | Japanese)

Opcode 7 is (message, speaker index, voice): the index is a slot of the name pointer table at ELF 0x2585D0.
"""
import json
import struct
from functools import cache

import archive
import build
from paths import ROOT

NAMES = 0x2585D0
CACHE = ROOT / "work/speakers.json"
READ = ROOT / "work/read"


def rows(name):
    return json.loads((ROOT / f"script/{name}.json").read_text(encoding="utf-8"))


def commands(sid):
    """(opcode, a, b, c) records of one scene script."""
    with build.ROM.open("rb") as disc:
        base = next(lba * archive.SECTOR for path, lba, _, _ in build.iso9660.listing(disc) if path == build.ARCHIVE)
        blob = archive.unpack(archive.read(disc, archive.table(disc, base)[sid], base))
    h = struct.unpack_from("<11I", blob)
    return list(struct.iter_unpack("<4I", blob[h[1]:h[2]]))


def generate():
    # Through the pointer table: later slots share strings (six different ？？？), so row numbers drift from 128 on.
    slots = {(ptr - NAMES) // 4: r["jp"] for r in rows("eboot_database") for ptr in r["ptr"]}
    names = {i: slots[i] for i in range(266)} | {271: "[no name]"}
    result = {}
    READ.mkdir(parents=True, exist_ok=True)
    for path in sorted((ROOT / "script").glob("scene_*.json")):
        sid = int(path.stem[6:])
        entries = rows(path.stem)
        found = {}
        for op, n, who, _ in commands(sid):
            if op in (7, 9, 10) and n < len(entries):
                name = {9: "[notice]", 10: "[prompt]"}.get(op) or names.get(who, f"#{who}").replace("\n", " ")
                found.setdefault(n, {})[name] = {9: "notice"}.get(op, "dialogue")
        with (READ / f"{path.stem}.txt").open("w", encoding="utf-8", newline="\n") as f:
            for n, e in enumerate(entries):
                who = "/".join(found.get(n, {})) or ("[choice]" if e["jp"].startswith("◆") else "[choice?]")
                box = next(iter(found.get(n, {}).values()), "choice")
                result[e["id"]] = [who, box]
                print(e["id"], who, e["jp"].replace("\n", " / "), sep=" | ", file=f)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(result, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")
    return result


@cache
def speakers():
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else generate()


if __name__ == "__main__":
    print(len(generate()), "messages")
