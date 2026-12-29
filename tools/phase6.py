"""Phase 6 is done: exits 0 only when every part of it holds.

    python -X utf8 tools/phase6.py

lint     every row has English that passes the text checks (tools/batches.py lint)
reviews  every batch has an independent review whose fixes are applied (docs/reviews.tsv)
graphics every graphics-text row of docs/re/graphics.md is redrawn and current (tools/gfx.py --check)
story    every chapter, regenerated from today's script, has a current ok/fixed verdict
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from paths import ROOT

PY = [sys.executable, "-X", "utf8"]
STORY = "work/qa/story"
JOBS = {
    "lint": [["tools/batches.py", "lint"]],
    "reviews": [["tools/review.py", "check"]],
    "graphics": [["tools/gfx.py", "--check"]],
    "story": [["tools/batches.py", "chapters", "docs/synopsis.md", f"{STORY}/chapters"],
              ["tools/skill.py", "qa_gate.py", "init", f"{STORY}/manifest.tsv", f"{STORY}/chapters", "--glob", "*.txt"],
              ["tools/skill.py", "qa_gate.py", "check", f"{STORY}/manifest.tsv", f"{STORY}/verdicts"]],
}


def run(name):
    out = ""
    for command in JOBS[name]:
        done = subprocess.run(PY + command, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        out = (done.stdout + done.stderr).strip()
        if done.returncode:
            return name, False, "\n".join(out.splitlines()[-15:])
    return name, True, out.splitlines()[-1] if out else ""


if __name__ == "__main__":
    with ThreadPoolExecutor(len(JOBS)) as pool:
        results = list(pool.map(run, JOBS))
    for name, good, out in results:
        print(f"== {name}: {'ok' if good else 'FAIL'}\n{out}")
    sys.exit(0 if all(good for _, good, _ in results) else 1)
