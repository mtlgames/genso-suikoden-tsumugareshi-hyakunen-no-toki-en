"""One-command check (the pre-commit hook runs it): every job below, five at a time; exit 1 when any fails."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import extract
from paths import ROM, ROOT

PY = [sys.executable, "-X", "utf8"]
JOBS = {t.stem: PY + ["-m", "pytest", "-q", str(t)] for t in sorted(ROOT.glob("tests/test_*.py"))}
JOBS.update({name: PY + args for name, args in {
    "lint": ["tools/batches.py", "lint"],
    "graphics": ["tools/gfx.py", "--check"],
    "subtitles": ["tools/subtitles.py", "check"],
    "reviews": ["tools/review.py", "check"],
    "text": ["tools/textgate.py"],  # box export of every view and the leftover-Japanese scans
}.items()})


def run(item):
    name, cmd = item
    p = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return name, p.returncode, (p.stdout + p.stderr).strip()


if __name__ == "__main__":
    failed = not JOBS  # an empty job list must not pass
    if ROM.is_file():
        extract.ensure_elf()  # once, before the jobs that read it start side by side
    with ThreadPoolExecutor(5) as ex:
        for name, code, out in ex.map(run, JOBS.items()):
            print(f"== {name}: {'ok' if code == 0 else f'FAIL ({code})'}\n{out}")
            failed |= code != 0
    sys.exit(int(failed))
