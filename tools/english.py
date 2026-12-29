"""Edits for the English build: laid-out script text, condensed Latin font and the stored-break engine patch.

    python -X utf8 tools/english.py [--out build/NAME.iso]    build the English ISO (untranslated rows stay Japanese)
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import archive
import build
import extract
import foes
import gfx
import insert
import latin
import layout
import names
import popups
import sprites
import subtitles
import tex
from paths import BUILD, ROOT
from writes import Log

HOME_SUFFIX = "e19cc84"  # 砦, which the game adds to the headquarters name the player types


def edits():
    """{id: cp932 bytes with stored breaks} for every row that has English."""
    result = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["status"] != "data" and row["en"]:
                result[row["id"]] = layout.lay_out(row["id"], row["en"]).encode("cp932")
    return result


def drawn_labels():
    """[(ref, rows, English image)] of every redrawn texture (gfx/*.tsv, drawn afresh from the original art)."""
    jobs = [(group, *image) for group, images in gfx.groups().items() for image in images]
    with ProcessPoolExecutor(4) as pool:
        images = pool.map(gfx.draw, *zip(*((ref, rebuild, rows, group) for group, ref, rebuild, rows in jobs)))
        return [(ref, rows, image) for (_, ref, _, rows), image in zip(jobs, images)]


def textures(entries, labels, logs):
    """Put the drawn labels into {id: unpacked entry}, logging each run of bytes the encoder wrote."""
    for ref, _, image in labels:
        entry, offset = ref.split(":")
        entry, offset = int(entry), int(offset, 16)
        blob = entries.get(entry) or archive.unpacked(entry)
        written = set()
        new = tex.encode(blob[offset:], image, written)
        log = logs.setdefault(entry, Log(archive.unpacked(entry)))
        result = bytearray(blob)
        spans = []
        for at in sorted(written):
            if spans and spans[-1][1] == at:
                spans[-1][1] = at + 1
            else:
                spans.append([at, at + 1])
        for a, b in spans:
            log.put(result, offset + a, new[a:b], f"texture {ref}")
        entries[entry] = bytes(result)
    return entries


def program(banks, english, log=None):
    """The English program before the sprite widths, unsigned."""
    original = extract.ELF.read_bytes()
    log = Log(original) if log is None else log
    elf = insert.prewrapped(insert.latin_table(original, log), log)
    elf = insert.executable(latin.patch_elf(elf, log), banks, english, log)
    return popups.patch(foes.patch(names.patch(elf, english[HOME_SUFFIX], log), log), log)


def changes(logs=None):
    """(archive entries, signed executable). logs: a dict that receives the write logs, "eboot" and one per changed
    resource (tools/audit.py)."""
    logs = {} if logs is None else logs
    banks = extract.extract()
    extract.verify(banks)
    english = edits()
    logs["eboot"] = Log(extract.ELF.read_bytes())
    elf = program(banks, english, logs["eboot"])
    entries = {}
    for i, blob in insert.scenes(banks, english, logs):
        if i == 5:
            logs[5] = Log(archive.unpacked(5))
            blob = latin.patch_atlas(archive.unpacked(5), logs[5])
        entries[i] = blob
    labels = drawn_labels()
    entries = textures(entries, labels, logs)
    entries.update(subtitles.movies(logs=logs))
    return entries, insert.signed(sprites.patch(elf, labels, logs["eboot"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=BUILD)
    args = ap.parse_args()
    entries, eboot = changes()
    build.build(args.out, changes=entries, eboot=eboot)


if __name__ == "__main__":
    main()
