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
import gfx
import insert
import latin
import layout
import sprites
import subtitles
import tex
from paths import BUILD, ROOT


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


def textures(entries, labels):
    """Put the drawn labels into {id: unpacked entry}."""
    for ref, _, image in labels:
        entry, offset = ref.split(":")
        entry, offset = int(entry), int(offset, 16)
        blob = entries.get(entry) or archive.unpacked(entry)
        entries[entry] = blob[:offset] + tex.encode(blob[offset:], image)
    return entries


def changes():
    """(archive entries, signed executable)"""
    banks = extract.extract()
    extract.verify(banks)
    english = edits()
    elf = insert.prewrapped(insert.latin_table(extract.ELF.read_bytes()))
    elf = insert.executable(latin.patch_elf(elf), banks, english)
    entries = {i: latin.patch_atlas(blob) if i == 5 else blob for i, blob in insert.scenes(banks, english)}
    labels = drawn_labels()
    entries = textures(entries, labels)
    entries.update(subtitles.movies())
    return entries, insert.signed(sprites.patch(elf, labels))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=BUILD)
    args = ap.parse_args()
    entries, eboot = changes()
    build.build(args.out, changes=entries, eboot=eboot)


if __name__ == "__main__":
    main()
