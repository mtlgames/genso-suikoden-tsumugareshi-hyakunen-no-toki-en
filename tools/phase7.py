"""Phase 7 is done: exits 0 only when every part of it holds.

    python -X utf8 tools/phase7.py

check      tools/check.py, what the pre-commit hook runs: tests, script lint, graphics, subtitles against the measured
           voices, review outcomes, and the final text (box export of every view, leftover-Japanese scans)
polish     docs/polish.md fully ticked
build      the English ISO (build/suikoden_tsumu_en.iso) is built afresh
audit      what differs from the original is held to ranges declared from the original and to the build's write log
           (tools/audit.py): the ISO's records, extents and padding, data.dat's slots, the program, every entry
text       the final-text gates again, on the program and message pools read out of the built image
smoke      that image cold-boots to the title menu (tools/smoke.py)
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import archive
import audit
import build
import english
import extract
import pmf
import subtitles
import textgate
from paths import BUILD, ROM, ROOT

PY = [sys.executable, "-X", "utf8"]


def command(*args):
    done = subprocess.run(PY + list(args), cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    print(f"== {' '.join(args)}: {'ok' if not done.returncode else 'FAIL'}", flush=True)
    if done.returncode:
        print("\n".join((done.stdout + done.stderr).strip().splitlines()[-25:]))
    return done.returncode == 0


def report(name, problems):
    print(f"== {name}: {'FAIL' if problems else 'ok'}", flush=True)
    if problems:
        print("\n".join(p[:200] for p in problems[:20]))
    return not problems


def decrypted(program):
    import pyeboot
    with tempfile.TemporaryDirectory() as folder:
        signed, elf = Path(folder) / "EBOOT.BIN", Path(folder) / "program.elf"
        signed.write_bytes(program)
        pyeboot.decrypt(str(signed), str(elf))
        return elf.read_bytes()


def check_build(entries, logs):
    """(audit problems, final-text problems) of the built image."""
    banks = extract.extract()
    texts = english.edits()
    problems, program = audit.image(ROM, BUILD, set(entries))
    if not program:
        return problems, ["no program to scan"]
    elf = decrypted(program)
    problems += audit.executable(extract.ELF.read_bytes(), elf, banks, texts, logs["eboot"])
    built = {}
    with BUILD.open("rb") as f:
        base = next(lba * archive.SECTOR for path, lba, _, _ in build.iso9660.listing(f) if path == build.ARCHIVE)
        table = archive.table(f, base)
        for index in sorted(entries):
            was, now = archive.stored(index), archive.read(f, table[index], base)
            built[index] = archive.unpack(now)
            problems += audit.resource(index, archive.unpack(was), built[index], banks, texts, logs.get(index))
            if built[index] != entries[index]:
                problems.append(f"data.dat entry {index} is not what the build made")
            if index in subtitles.MOVIES:
                problems += [f"movie {index}: {p}" for p in pmf.problems(was, now)]
    return problems, textgate.problems(texts, banks, built, elf)


def main():
    good = [command("tools/check.py")]
    open_items = re.findall(r"^- \[ \] (\S+)", (ROOT / "docs/polish.md").read_text(encoding="utf-8"), re.M)
    good.append(report("polish", [f"open: {i}" for i in open_items]))
    logs = {}
    entries, eboot = english.changes(logs)
    build.build(BUILD, changes=entries, eboot=eboot)
    problems, text = check_build(entries, logs)
    good.append(report(f"audit of {len(entries)} data.dat entries, the program and the image", problems))
    good.append(report("final text in the built image", text))
    good.append(command("tools/smoke.py"))
    return 0 if all(good) else 1


if __name__ == "__main__":
    sys.exit(main())
