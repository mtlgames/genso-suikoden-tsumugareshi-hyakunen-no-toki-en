"""Phase 8, QA in the emulator: exits 0 only when every part of it holds for the built ISO.

    python -X utf8 tools/phase8.py            the check, about a minute
    python -X utf8 tools/phase8.py tour       every tour on the built ISO, about 90 minutes; skips what is up to date
    python -X utf8 tools/phase8.py manifest   puts the sheets into the manifest and writes the chunks left to review
    python -X utf8 tools/phase8.py review [menus labels ..]   has the review agent (docs/decisions.md D8) judge those
                                              chunks, or only the sheets of these folders

smoke      the ISO cold-boots to the title menu
text       every string of the script was drawn by the game in an up-to-date run (tools/tourcover.py)
sheets     the manifest holds every scene block, menu host, screen tour, redrawn texture and subtitled movie
centred    text the game centres is centred: docs/centred.tsv, measured on the tours' own shots (inkbox.py)
verdicts   every sheet was made with this ISO and has an ok from the independent reviewer (qa_gate.py)
"""
import os
import re
import subprocess
import sys

import gfx
import subtitles
import tourcover
from paths import BUILD, ROOT
from skill import SCRIPTS

sys.path.append(str(ROOT / "tools/debug"))
import menutour  # noqa: E402
import screens  # noqa: E402
import viewer  # noqa: E402

PY = [sys.executable, "-X", "utf8"]
QA = "work/qa/"
MANIFEST, VERDICTS, CHUNKS = QA + "manifest.tsv", QA + "verdicts", QA + "chunks"
NOT_SHEETS = ["*/_run/*", "native.png", "*/memstick/*", "view/_boot/*", "movies/*/*"]


def command(*args, quiet=True):
    done = subprocess.run(PY + list(args), cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=quiet, text=True,
                          encoding="utf-8", errors="replace")
    print(f"== {' '.join(args)[:150]}: {'ok' if not done.returncode else 'FAIL'}", flush=True)
    if done.returncode and quiet:
        print("\n".join((done.stdout + done.stderr).strip().splitlines()[-25:]))
    return done.returncode == 0


def tour():
    states = f"warp.py regen tools/debug/scenes.tsv --out {QA}en --rom {BUILD.relative_to(ROOT).as_posix()} --jobs 4 --resume"
    steps = ["tools/gfx.py all", "tools/debug/labels.py", "tools/debug/" + states, "tools/debug/viewer.py --jobs 4",
             "tools/debug/menutour.py --jobs 4", "tools/debug/screens.py --jobs 4", "tools/debug/screens.py --jp --jobs 4",
             "tools/debug/movies.py --jobs 4"]
    good = True
    for step in steps:
        done = command(*step.split(), quiet=False)
        good &= done
        folder = next((f for tool, f in {"viewer": "view", "menutour": "menus"}.items() if f"/{tool}.py" in step), None)
        if done and folder:  # exit 0: what each sheet shows, and how, is in this ISO too (done.txt), so it holds for it
            for sheet in (ROOT / QA / "tour" / folder).rglob("*.png"):
                os.utime(sheet)
    return good


def manifest():
    return (command(f"{SCRIPTS}/qa_gate.py", "init", MANIFEST, QA + "tour", "--glob", "*.png", "--exclude", *NOT_SHEETS,
                    "--build", str(BUILD), quiet=False)
            and command(f"{SCRIPTS}/qa_gate.py", "todo", MANIFEST, VERDICTS, "--size", "80", "--out-dir", CHUNKS, quiet=False))


def review(*groups):
    chunks = sorted((ROOT / CHUNKS).glob("chunk_*.txt"), key=lambda p: (p.stat().st_mtime, p.name))
    chunks = [p for p in chunks if p.stem[:-4] == chunks[-1].stem[:-4]]  # chunk_<round>_NNN: the last round's
    for group in groups:  # their lines as a chunk of their own, named after the round: verdict files must not collide
        lines = [line for chunk in chunks for line in chunk.read_text(encoding="utf-8").splitlines(True)
                 if line.startswith(group + "/")]
        (ROOT / CHUNKS / f"{group}_{chunks[0].stem}.txt").write_text("".join(lines), encoding="utf-8", newline="\n")
    chunks = [(ROOT / CHUNKS / f"{group}_{chunks[0].stem}.txt") for group in groups] or chunks
    chunks = [chunk.relative_to(ROOT).as_posix() for chunk in chunks if chunk.stat().st_size]
    return not chunks or command(f"{SCRIPTS}/vqa.py", "codex", *chunks, "--verdicts", VERDICTS, "--brief",
                                 "docs/visual-qa-brief.md", "--glossary", "glossary.md", "--jp", QA + "tour_jp", "--batch", "7",
                                 "--jobs", "6", quiet=False)


def missing():
    """What the tours have to show and the manifest does not hold, and pictures of a tour that is not the current one."""
    held = [line.split("\t")[0] for line in (ROOT / MANIFEST).read_text(encoding="utf-8").splitlines() if "\t" in line]
    groups = {re.sub(r"_\d+$|/sheet_.*$", "", i) for i in held}
    wanted = [f"view/{folder.name}" for folder, *_ in viewer.blocks(BUILD, ROOT / QA / "tour/view")]
    wanted += [f"menus/{name}" for name in menutour.HOSTS]
    wanted += [f"screens/{name}" for name in screens.TOURS]
    wanted += [f"labels/{ref.replace(':', '_')}" for images in gfx.groups().values() for ref, _, _ in images]
    movies = [f"movies/{number}" for number in subtitles.cues()]
    problems = [f"no sheet of {name}" for name in wanted if name not in groups]
    return problems + [f"no sheet of {name}" for name in movies if name not in held]


def off_centre():
    problems = []
    for line in (ROOT / "docs/centred.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        shot, rect, options, what = line.split("\t")
        done = subprocess.run(PY + [f"{SCRIPTS}/inkbox.py", QA + "tour/" + shot, rect, *options.split()], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            problems.append(f"{what} ({shot} {rect}): {(done.stdout + done.stderr).strip()[-160:]}")
    return problems


def report(name, problems):
    print(f"== {name}: {'FAIL' if problems else 'ok'}", flush=True)
    print("\n".join(problems[:30]), end="\n" if problems else "")
    return not problems


def check():
    good = [command("tools/smoke.py"), command("tools/tourcover.py"), report("sheets", missing()),
            report("centred text", off_centre()),
            command(f"{SCRIPTS}/qa_gate.py", "check", MANIFEST, VERDICTS, "--polish", "docs/polish.md")]
    return all(good)


if __name__ == "__main__":
    parts = {"tour": tour, "manifest": manifest, "review": review}
    if sys.argv[1:] and (sys.argv[1] not in parts or sys.argv[2:] and sys.argv[1] != "review"):
        sys.exit(__doc__)
    sys.exit(0 if (parts[sys.argv[1]](*sys.argv[2:]) if sys.argv[1:] else check()) else 1)
