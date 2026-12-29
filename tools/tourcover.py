"""Which strings of the built ISO the tours drew: python -X utf8 tools/tourcover.py [--rom ISO]

Collects the logs of tools/debug/viewer.py (scene messages) and tools/debug/menutour.py (strings of the program) into
work/qa/cover/ and lists every string a player can see in build/strings.tsv, then runs the skill's textcover.py on them
with the waivers of docs/text_unshown.tsv. A run's log counts only while its done.txt holds the hash of the texts and the
code it was made with, so a string changed after its picture was taken is not covered. Exit code: textcover.py's.

textcover.py knows strings by hex address; ids stand in for them: e18ebb0 is itself, s59_0137 is 5590137.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from paths import BUILD, ROOT
from skill import SCRIPTS

sys.path.append(str(ROOT / "tools/debug"))
import menutour  # noqa: E402
import viewer  # noqa: E402

COVER, STRINGS, WAIVED = ROOT / "work/qa/cover", ROOT / "build/strings.tsv", ROOT / "docs/text_unshown.tsv"


def key(string_id):
    return string_id if string_id[0] == "e" else "5" + string_id[1:].replace("_", "")


def runs(iso):
    """({name: ids} of every run that is up to date, [names of the others])"""
    view, menus = ROOT / "work/qa/tour/view", ROOT / "work/qa/tour/menus"
    folders = [(folder, viewer.current(folder, stamp)) for folder, _, _, _, stamp in viewer.blocks(iso, view)]
    folders += [(menus / name, viewer.current(menus / name, menutour.stamp(name, iso))) for name in menutour.HOSTS]
    fresh = {f.name: [line.split()[1] for line in (f / "log.txt").read_text(encoding="utf-8").splitlines()]
             for f, ok in folders if ok}
    return fresh, [f.name for f, ok in folders if not ok]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", type=Path, default=BUILD)
    iso = ap.parse_args().rom
    fresh, stale = runs(iso)
    if COVER.exists():
        shutil.rmtree(COVER)
    for name, ids in fresh.items():
        (COVER / name).mkdir(parents=True)
        (COVER / name / "log.txt").write_text("".join(f"TEXT {key(i)}\n" for i in ids), encoding="utf-8")
    visible = [r["id"] for p in sorted((ROOT / "script").glob("*.json"))
               for r in json.loads(p.read_text(encoding="utf-8")) if r["status"] == "todo"]
    STRINGS.write_text("".join(f"{i}\t{key(i)}\n" for i in visible), encoding="utf-8", newline="\n")
    if stale:
        print(f"{len(stale)} runs are out of date and don't count: {' '.join(stale)}")
    COVER.mkdir(parents=True, exist_ok=True)
    sys.stdout.flush()
    return subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/textcover.py", str(COVER), str(STRINGS),
                           "--waive", str(WAIVED)], cwd=ROOT, stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    raise SystemExit(main())
