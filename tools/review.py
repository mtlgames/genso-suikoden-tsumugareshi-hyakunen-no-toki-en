"""Independent reviews of the English by the review agent (docs/decisions.md D8), several at a time.

    python -X utf8 tools/review.py batch b040 b041 ..  [--jobs 4]   per-batch review (docs/reviewer-brief.md)
    python -X utf8 tools/review.py story 01 02 ..      [--jobs 4]   story pass (docs/story-reviewer-brief.md)
    python -X utf8 tools/review.py fixes NAME ..                    the reports' new lines as fix files (all severities)
    python -X utf8 tools/review.py apply NAME ..                    write those fixes into script/ and record the review
    python -X utf8 tools/review.py verdicts                         story verdicts for qa_gate.py; after `batches.py chapters`
                                                                    and `qa_gate.py init`, once the fixes are applied
    python -X utf8 tools/review.py check                          every batch and chapter has a finished, applied review

The reviewer can't read files, so the prompt carries everything: brief, tone, terms, voices, scene notes, text.
Reports: work/review/<name>.md. Records that count for `check`: docs/reviews.tsv (name, model, entries, issues, minors).
`fixes` writes work/review/fix_<name>.tsv (`id<TAB>English`, with `# problem` lines); edit or delete rows before `apply`.
"""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import batches
from paths import ROOT
from skill import SCRIPTS

REVIEWS = ROOT / "work/review"
CHAPTERS = ROOT / "work/qa/story/chapters"
RECORD = ROOT / "docs/reviews.tsv"
AGENT = "codex"
FORMAT = """
# Output format (exact; the report is read by a program)
### Issues
#### Critical
- id || Japanese in a few words || problem || complete new English line, ready to paste
#### Important
- id || .. || .. || ..
#### Minor
- id || .. || .. || ..
### Assessment
{verdict}
Write "None" under an empty heading. One line per issue; `||` separates the four fields. The new English must keep every @ code and % code and
the same meaning-bearing details, use plain ASCII quotes and "...", and contain no line breaks (a literal \\n only if the current English has one there).
Everything you need is in this prompt: do not run commands or read files.
"""


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def scene_notes(ids):
    """The notes of every script file the entries come from."""
    scenes = sorted({i[1:3] for i in ids if i.startswith("s")})
    return "\n\n".join(text(f"docs/story/scene_{s}.md") for s in scenes if (ROOT / f"docs/story/scene_{s}.md").exists())


def chapter_file(name):
    found = sorted(CHAPTERS.glob(f"{name}_*.txt"))
    if len(found) != 1:
        sys.exit(f"{name}: {len(found)} chapter files in {CHAPTERS}")
    return found[0]


def prompt(kind, name):
    index = batches.index()
    if kind == "batch":
        source = REVIEWS / f"{name}.txt"
        batches.pairs([name], source)
        ids = [r[0] for r in batches.read_tsv(batches.TL / f"{name}.tsv")]
        brief, verdict = text("docs/reviewer-brief.md"), "Approved | Needs fixes - one sentence why"
    else:
        source = chapter_file(name)
        ids = re.findall(r"^>> (\S+) \|", source.read_text(encoding="utf-8"), re.M)
        brief, verdict = text("docs/story-reviewer-brief.md"), "ok (no Critical/Important) | issue - one sentence why"
    parts = [brief.split("## Report")[0], FORMAT.format(verdict=verdict),
             "# docs/synopsis.md\n" + text("docs/synopsis.md").split("\n## 01 ")[0], "# docs/style-reference.md\n" + text("docs/style-reference.md"),
             "# glossary.md, rules\n## Fixed lines" + text("glossary.md").split("## Fixed lines")[1],
             "# Terms and voices of this text\n" + batches.briefing([index[i] for i in ids]),
             "# Scene notes\n" + scene_notes(ids), "# Text to review\n" + source.read_text(encoding="utf-8")]
    return "\n\n".join(parts), len(ids)


def run(kind, name):
    body, count = prompt(kind, name)
    label = name if kind == "batch" else f"story_{name}"
    out = REVIEWS / f"{label}.md"
    result = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/review_agent.py", AGENT, "--out", str(out)],
                            input=body.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode:
        return f"{label}: FAILED {result.stderr.decode('utf-8', 'replace')[-300:]}"
    found = issues(label)
    said = re.search(r"### Assessment\s*\n+(.*)", out.read_text(encoding="utf-8"))
    return f"{label}: {count} entries, " + ", ".join(f"{len(v)} {k}" for k, v in found.items()) + f" | {said[1][:150] if said else 'NO ASSESSMENT'}"


def issues(label):
    """{severity: [(id, problem, English)]}"""
    found, severity = {"Critical": [], "Important": [], "Minor": []}, None
    for line in (REVIEWS / f"{label}.md").read_text(encoding="utf-8").splitlines():
        if heading := re.match(r"#+\s*(\w+)", line):
            severity = heading[1] if heading[1] in found else None
        elif severity and "||" in line:
            cells = [c.strip() for c in line.lstrip("-* ").split("||")]
            if len(cells) >= 4:
                found[severity].append((cells[0].strip("`"), f"{cells[1]} - {cells[2]}", " || ".join(cells[3:]).strip("`")))
    return found


def fixes(label):
    """Every finding with a ready line, checked; the ones that fail are printed and left out (`# FAILS`)."""
    index, terms = batches.index(), batches.glossary()
    out, seen, failed = [], set(), []
    for severity, rows in issues(label).items():
        for eid, problem, english in rows:
            if eid not in index or eid in seen:
                failed.append(f"# FAILS {severity} {eid}: not one known id, or twice: {problem} -> {english}")
                continue
            seen.add(eid)
            was = index[eid]["en"].replace("\n", batches.NEWLINE)
            if bad := batches.problems(index[eid], english, terms):
                failed.append(f"# FAILS {severity} {eid}: {'; '.join(bad)} | {problem} | was: {was} -> {english}")
            else:
                out += [f"# {severity}: {problem} | was: {was}", f"{eid}\t{english}"]
    path = REVIEWS / f"fix_{label}.tsv"
    path.write_text("\n".join(out + failed) + "\n", encoding="utf-8", newline="\n")
    print(f"{path.name}: {len(out) // 2} fixes, {len(failed)} left out")
    print("\n".join(failed))


def apply(label):
    """Through `batches.py fix`, so every line passes the same checks; a failing line stops the file."""
    source = REVIEWS / f"fix_{label}.tsv"
    rows = [line for line in source.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    if rows:
        clean = REVIEWS / f"apply_{label}.tsv"
        clean.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        if subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "fix", str(clean), "--since", "none"], cwd=ROOT).returncode:
            return 1
    found = issues(label)
    record = {r.split("\t")[0]: r for r in RECORD.read_text(encoding="utf-8").splitlines()} if RECORD.exists() else {}
    record[label] = "\t".join([label, AGENT, str(len(found["Critical"]) + len(found["Important"])), str(len(rows)), str(len(found["Minor"]))])
    record.pop("# name", None)
    RECORD.write_text("# name\treviewer\tissues\tfixed\tminors\n" + "\n".join(record[k] for k in sorted(record)) + "\n",
                      encoding="utf-8", newline="\n")
    return 0


def verdicts():
    """A story-pass verdict per chapter whose report is applied: ok when it had no Critical/Important, else fixed."""
    done = {r.split("\t")[0]: r.split("\t") for r in RECORD.read_text(encoding="utf-8").splitlines()}
    folder = ROOT / "work/qa/story/verdicts"
    folder.mkdir(parents=True, exist_ok=True)
    left = []
    for path in sorted(CHAPTERS.glob("*.txt")):
        row = done.get(f"story_{path.name[:2]}")
        if not row:
            left.append(path.stem)
            continue
        word, note = ("ok", "no Critical or Important") if row[2] == "0" else ("fixed", f"{row[2]} Critical/Important, {row[3]} lines changed")
        (folder / f"{path.stem}.tsv").write_text(f"{path.stem}\t{word}\t{note}\n", encoding="utf-8", newline="\n")
    print("\n".join(f"{name}: no applied story review" for name in left) or "verdicts written for every chapter")
    return 1 if left else 0


def check():
    done = {r.split("\t")[0] for r in RECORD.read_text(encoding="utf-8").splitlines()} if RECORD.exists() else set()
    missing = [p.stem for p in batches.existing() if p.stem not in done]
    print("\n".join(f"{m}: not reviewed" for m in missing) or f"reviews ok: {len(done) - 1} records")
    return 1 if missing or not done else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["batch", "story", "fixes", "apply", "verdicts", "check"])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    REVIEWS.mkdir(parents=True, exist_ok=True)
    if args.command == "check":
        return check()
    if args.command == "verdicts":
        return verdicts()
    if args.command in ("fixes", "apply"):
        return max([(fixes if args.command == "fixes" else apply)(name) or 0 for name in args.names], default=0)
    batches.index()  # fill the caches before the threads start
    failed = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda name: run(args.command, name), args.names):
            print(line, flush=True)
            failed |= "FAILED" in line or "NO ASSESSMENT" in line
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
