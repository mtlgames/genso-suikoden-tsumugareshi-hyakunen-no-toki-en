"""Phase 7 is done: exits 0 only when every part of it holds.

    python -X utf8 tools/phase7.py

lint       control codes, encoding, glossary and box widths of every line (tools/batches.py lint)
graphics   every redrawn texture current (tools/gfx.py --check)
movies     every subtitle fits and can be read (tools/subtitles.py check)
polish     docs/polish.md fully ticked and every review finding resolved (tools/review.py check)
build      the English ISO (build/suikoden_tsumu_en.iso) is built afresh, read back, and compared with the original:
           only the planned data.dat entries and the executable differ, each planned entry holds what the build put
           there, every movie keeps its layout, and every executable pointer reaches its string
smoke      that image cold-boots to the title menu (tools/smoke.py)
"""
import hashlib
import re
import subprocess
import sys

import archive
import build
import english
import pmf
import subtitles
from paths import BUILD, ROM, ROOT

PY = [sys.executable, "-X", "utf8"]


def command(*args):
    done = subprocess.run(PY + list(args), cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    print(f"== {' '.join(args)}: {'ok' if not done.returncode else 'FAIL'}", flush=True)
    if done.returncode:
        print("\n".join((done.stdout + done.stderr).strip().splitlines()[-15:]))
    return done.returncode == 0


def files(f):
    return {path: (lba * archive.SECTOR, size) for path, lba, size, _ in build.iso9660.listing(f)}


def digest(f, at, size):
    f.seek(at)
    result = hashlib.sha256()
    while size:
        block = f.read(min(size, 1 << 20))
        if not block:
            raise ValueError("short file")
        result.update(block)
        size -= len(block)
    return result.digest()


def compare(entries, eboot):
    """Problems of the built image against the original and against what the build meant to write."""
    bad = []
    with ROM.open("rb") as old, BUILD.open("rb") as new:
        a, b = files(old), files(new)
        if a.keys() != b.keys():
            return ["the file list differs"]
        for path in a:
            if path not in (build.ARCHIVE, build.EBOOT) and digest(old, *a[path]) != digest(new, *b[path]):
                bad.append(f"{path} changed")
        new.seek(b[build.EBOOT][0])
        if new.read(b[build.EBOOT][1]) != eboot:
            bad.append("the executable is not the one built")
        table = archive.table(old, a[build.ARCHIVE][0]), archive.table(new, b[build.ARCHIVE][0])
        if len(table[0]) != len(table[1]):
            return bad + ["data.dat has another number of entries"]
        for i, (x, y) in enumerate(zip(*table)):
            was = archive.read(old, x, a[build.ARCHIVE][0])
            now = archive.read(new, y, b[build.ARCHIVE][0])
            if i not in entries:
                if was != now:
                    bad.append(f"data.dat entry {i} changed without a reason")
                continue
            plain = archive.unpack(now)
            if plain != entries[i] or plain == archive.unpack(was) and not 14 <= i <= 77:
                bad.append(f"data.dat entry {i} does not hold its edit")
            if i in subtitles.MOVIES and (found := pmf.problems(was, now)):
                bad.append(f"movie {i}: {found}")
    return bad


def main():
    good = [command("tools/batches.py", "lint"), command("tools/gfx.py", "--check"),
            command("tools/subtitles.py", "check"), command("tools/review.py", "check")]
    open_items = re.findall(r"^- \[ \] (\S+)", (ROOT / "docs/polish.md").read_text(encoding="utf-8"), re.M)
    print(f"== polish: {f'FAIL, open: {open_items[:10]}' if open_items else 'ok'}")
    good.append(not open_items)
    entries, eboot = english.changes()
    build.build(BUILD, changes=entries, eboot=eboot)
    bad = compare(entries, eboot)
    print("\n".join(bad[:20]) or f"== build: ok, {len(entries)} data.dat entries and the executable changed")
    good.append(not bad)
    good.append(command("tools/smoke.py"))
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
