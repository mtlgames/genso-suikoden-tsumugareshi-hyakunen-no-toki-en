"""English ISO for looking at menu labels: every long EBOOT text is a dash, so the rest fits the ELF's text pools.

    python -X utf8 tools/debug/pilot.py [--set ID=TEXT ..] [--out build/pilot.iso]
    python -X utf8 tools/debug/warp.py run home_facilities --rom build/pilot.iso --out work/qa/NAME

--set puts a text in a slot the warp scenes show, to measure how far that box really goes. script/ is not touched.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import batches
import build
import english
import extract
import insert
import latin
from paths import ROOT

LONG = {"bio", "ending", "skill_info", "item_info", "article", "track", "mission", "credits", "debug"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", default=[], metavar="ID=TEXT")
    ap.add_argument("--out", type=Path, default=ROOT / "build/pilot.iso")
    args = ap.parse_args()
    boxes = {i: e["box"] for i, e in batches.index().items()}
    edits = {i: b"-" if boxes[i] in LONG else raw for i, raw in english.edits().items() if i.startswith("e")}
    for pair in args.set:
        eid, text = pair.split("=", 1)
        edits[eid] = text.encode("cp932")
    banks = extract.extract()
    elf = insert.prewrapped(insert.latin_table(extract.ELF.read_bytes()))
    elf = insert.executable(latin.patch_elf(elf), banks, edits)
    atlas = {i: latin.patch_atlas(blob) for i, blob in insert.scenes(banks, {}) if i == 5}
    build.build(args.out.resolve(), changes=atlas, eboot=insert.signed(elf))


if __name__ == "__main__":
    main()
