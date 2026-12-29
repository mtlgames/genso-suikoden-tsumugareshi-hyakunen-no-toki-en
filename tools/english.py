"""Edits for the English build: laid-out script text, condensed Latin font and the stored-break engine patch.

    python -X utf8 tools/english.py [--out build/NAME.iso]    build the English ISO (untranslated rows stay Japanese)
"""
import argparse
import json
from pathlib import Path

import build
import extract
import insert
import latin
import layout
from paths import BUILD, ROOT


def edits():
    """{id: cp932 bytes with stored breaks} for every row that has English."""
    result = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["status"] != "data" and row["en"]:
                result[row["id"]] = layout.lay_out(row["id"], row["en"]).encode("cp932")
    return result


def changes():
    """(archive entries, signed executable)"""
    banks = extract.extract()
    extract.verify(banks)
    english = edits()
    elf = insert.prewrapped(insert.latin_table(extract.ELF.read_bytes()))
    elf = insert.executable(latin.patch_elf(elf), banks, english)
    archive = {i: latin.patch_atlas(blob) if i == 5 else blob for i, blob in insert.scenes(banks, english)}
    return archive, insert.signed(elf)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=BUILD)
    args = ap.parse_args()
    archive, eboot = changes()
    build.build(args.out, changes=archive, eboot=eboot)


if __name__ == "__main__":
    main()
