"""Phase 6 is done: exits 0 only when every part of it holds.

    python -X utf8 tools/phase6.py

lint     every row has English that passes the text checks (tools/batches.py lint)
reviews  every batch has a complete independent review, and every Critical and Important finding an outcome that the
         saved script bears out (docs/reviews.tsv, docs/review-issues.tsv; Minors in the script or docs/polish.md)
graphics every graphics-text row of docs/re/graphics.md is redrawn and current, and a label that stands in the art and
         in the menu text has one English (tools/gfx.py --check)
story    every chapter in play order (docs/story/order.tsv), made from today's script, was reviewed in exactly this
         text and that review left nothing to change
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
    "story": [["tools/batches.py", "chapters"],
              ["tools/skill.py", "qa_gate.py", "init", f"{STORY}/manifest.tsv", f"{STORY}/chapters", "--glob", "*.txt"],
              ["tools/review.py", "verdicts"],  # after init: a verdict older than the change it answers does not count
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
