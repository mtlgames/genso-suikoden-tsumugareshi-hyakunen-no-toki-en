"""Independent reviews of the English by the review agent (docs/decisions.md D8), several at a time.

    python -X utf8 tools/review.py batch b040 b041 ..  [--jobs 4]   per-batch review (docs/reviewer-brief.md)
    python -X utf8 tools/review.py story 01 02 ..|all  [--jobs 4]   story pass (docs/story-reviewer-brief.md) over today's
                                                                    chapters; `all`: those whose text no review has passed
    python -X utf8 tools/review.py fixes LABEL ..                   the report's new lines as work/review/fix_<label>.tsv
    python -X utf8 tools/review.py apply LABEL ..                   write them into script/, record what became of each finding
    python -X utf8 tools/review.py verdicts                         qa_gate.py verdicts of the chapters whose text passed
    python -X utf8 tools/review.py check                            every review complete, every finding resolved

A label is a batch (b040) or a round of a chapter (play_01_r1, play_01_r2 ..; story_NN are the first pass over the old
chapters). The reviewer can't read files, so the prompt carries everything. A report counts only when it is whole: it
names its assessment and the number of entries read. work/review/<label>.md is the report, <label>.txt what was reviewed.

fix_<label>.tsv, to edit before `apply`: `id<TAB>English` writes a line, `= id<TAB>reason` declines a finding,
`# ..` is a comment. Every Critical and Important finding needs one of the first two. A Minor without either goes to
docs/polish.md. `apply` skips a line edited after the review read it and exits 1: that line needs a new review.
docs/reviews.tsv: one row per review. docs/review-issues.tsv: one row per Critical or Important finding; `check` compares
its flagged English with the reviewed text, and that text with the hash in docs/reviews.tsv. The texts of story_NN were
not kept: they were rebuilt with commit 317ddb9's own tool and script, and match every line quoted in their fix files.
"""
import argparse
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import batches
from paths import ROOT
from skill import SCRIPTS

REVIEWS = ROOT / "work/review"
CHAPTERS = ROOT / "work/qa/story/chapters"
VERDICTS = ROOT / "work/qa/story/verdicts"
RECORD = ROOT / "docs/reviews.tsv"
ISSUES = ROOT / "docs/review-issues.tsv"
POLISH = ROOT / "docs/polish.md"
RECORD_HEAD = "# name\treviewer\tcritical\timportant\tminor\tedits\treviewed text\treport"
ISSUES_HEAD = "# review\tseverity\tid\toutcome\tflagged English\tnote"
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
## END - N entries
Write "None" under an empty heading. One line per issue, one id per line; `||` separates the four fields. The new English must keep every
@ code and % code and the same meaning-bearing details, use plain ASCII quotes and "...", and contain no line breaks (a literal \\n only if the
current English has one there). N is the number of entries you read: copy it from the last line of the text.
Everything you need is in this prompt: do not run commands or read files.
"""
AGAIN = """# This chapter was reviewed before
Its text has changed since. Read the whole chapter again: it must hold together with the new lines in it. The changed lines are listed below.
Critical and Important are for real defects a player would trip over (the brief's list). A line that is right and in voice but could be
phrased better is Minor at most. Do not repeat a finding listed as declined.

## Changed lines: id | before -> now
{changed}

## Declined findings: id | reason
{declined}"""


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def sha(body):
    return hashlib.sha1(body.encode("utf-8")).hexdigest()[:12]


def report(label):
    return REVIEWS / f"{label}.md"


def table(path):
    """Rows of a tab-separated record, without its heading."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return [line.split("\t") for line in lines if line and not line.startswith("#")]


def save(path, head, rows):
    path.write_text("\n".join([head, *("\t".join(r) for r in rows)]) + "\n", encoding="utf-8", newline="\n")


def rounds(chapter):
    """Labels of the chapter's recorded reviews, oldest first."""
    found = [r[0] for r in table(RECORD) if re.fullmatch(rf"play_{chapter}_r\d+", r[0])]
    return sorted(found, key=lambda label: int(label.rpartition("r")[2]))


def scene_notes(ids):
    """The notes of every script file the entries come from."""
    scenes = sorted({i[1:3] for i in ids if i.startswith("s")})
    return "\n\n".join(text(f"docs/story/scene_{s}.md") for s in scenes if (ROOT / f"docs/story/scene_{s}.md").exists())


def chapter_files():
    return {p.name[:2]: p for p in sorted(CHAPTERS.glob("*.txt"))}


def shown(path):
    """{id: English} of a reviewed text (a pairs file or a chapter)."""
    found, lines = {}, path.read_text(encoding="utf-8").splitlines()
    for line, after in zip(lines, lines[1:]):
        if m := re.match(r">> (\S+) \|", line):
            found[m[1]] = after[3:]
    return found


def again(chapter):
    """What a further round must know: the lines changed since the last one and the findings declined so far."""
    done = rounds(chapter)
    if not done:
        return []
    index = batches.index()
    old = shown(REVIEWS / f"{done[-1]}.txt")
    changed = [f"{i} | {en} -> {index[i]['en']}" for i, en in old.items() if index[i]["en"] != en]
    declined = [f"{r[2]} | {r[5]}" for r in table(ISSUES) if r[3] == "kept" and r[2] in old]
    return [AGAIN.format(changed="\n".join(changed) or "None", declined="\n".join(declined) or "None")]


def prompt(kind, name, source):
    index = batches.index()
    if kind == "batch":
        batches.pairs([name], source)
        brief, verdict, extra = text("docs/reviewer-brief.md"), "Approved | Needs fixes - one sentence why", []
    else:
        source.write_text(chapter_files()[name].read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
        brief, verdict = text("docs/story-reviewer-brief.md"), "ok (no Critical/Important) | issue - one sentence why"
        extra = again(name)
    ids = list(shown(source))
    parts = [brief.split("## Report")[0], FORMAT.format(verdict=verdict), *extra,
             "# docs/synopsis.md\n" + text("docs/synopsis.md"), "# docs/style-reference.md\n" + text("docs/style-reference.md"),
             "# glossary.md, rules\n## Fixed lines" + text("glossary.md").split("## Fixed lines")[1],
             "# Terms and voices of this text\n" + batches.briefing([index[i] for i in ids]),
             "# Scene notes\n" + scene_notes(ids), "# Text to review\n" + source.read_text(encoding="utf-8")]
    return "\n\n".join(parts), len(ids)


def run(kind, name):
    label = name if kind == "batch" else f"play_{name}_r{len(rounds(name)) + 1}"
    body, count = prompt(kind, name, REVIEWS / f"{label}.txt")
    part = REVIEWS / f"{label}.part"  # never leave half a report under the report's name
    report(label).unlink(missing_ok=True)
    result = subprocess.run([sys.executable, "-X", "utf8", f"{SCRIPTS}/review_agent.py", AGENT, "--out", str(part)],
                            input=body.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode:
        return f"{label}: FAILED {result.stderr.decode('utf-8', 'replace')[-300:]}"
    if bad := incomplete(part.read_text(encoding="utf-8"), count):
        return f"{label}: FAILED, {bad} ({part.name})"
    part.replace(report(label))
    found = issues(label)
    return f"{label}: {count} entries, " + ", ".join(f"{len(v)} {k}" for k, v in found.items()) + f" | {assessment(label)[:150]}"


def incomplete(body, count=None):
    """Why a report is not whole, or None. count: the entries it must say it read (reports from 2026-12-29 on)."""
    for heading in ("#### Critical", "#### Important", "#### Minor", "### Assessment"):
        if heading not in body:
            return f"no {heading!r}"
    if not re.search(r"### Assessment\s*\n+\s*\w", body):
        return "empty assessment"
    said = re.search(r"## END - (\d+) entries", body)
    if count is not None and (not said or int(said[1]) != count):
        return f"read {said[1] if said else 'an unknown number of'} entries of {count}"
    return None


def assessment(label):
    return re.search(r"### Assessment\s*\n+(.*)", report(label).read_text(encoding="utf-8"))[1].strip()


def issues(label):
    """{severity: [(id, problem, English)]}"""
    found, severity = {"Critical": [], "Important": [], "Minor": []}, None
    for line in report(label).read_text(encoding="utf-8").splitlines():
        if heading := re.match(r"#+\s*(\w+)", line):
            severity = heading[1] if heading[1] in found else None
        elif severity and "||" in line:
            cells = [c.strip() for c in line.lstrip("-* ").split("||")]
            if len(cells) >= 4:
                found[severity].append((cells[0].strip("`"), f"{cells[1]} - {cells[2]}", " || ".join(cells[3:]).strip("`")))
    return found


def fixes(label):
    """Every finding with a ready line, checked. One that fails the checks stays a comment: it still needs an answer."""
    index, terms = batches.index(), batches.glossary()
    out, seen, failed = [], set(), 0
    for severity, rows in issues(label).items():
        for eid, problem, english in rows:
            if eid not in index or eid in seen:
                out.append(f"# FAILS {severity} {eid}: not one known id, or twice: {problem} -> {english}")
                failed += 1
                continue
            seen.add(eid)
            out.append(f"# {severity} {eid} [{index[eid]['speaker']}]: {problem} | was: {index[eid]['en']}")
            if bad := batches.problems(index[eid], english, terms):
                out.append(f"# FAILS {severity} {eid}: {'; '.join(bad)} -> {english}")
                failed += 1
            else:
                out.append(f"{eid}\t{english}")
    path = REVIEWS / f"fix_{label}.tsv"
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"{path.name}: {len(seen)} findings, {failed} left out")
    print("\n".join(line for line in out if line.startswith("# FAILS")))


def apply(label):
    """Write the fix file through `batches.py fix`, then record each finding by what the saved script says."""
    source, was = REVIEWS / f"fix_{label}.tsv", shown(REVIEWS / f"{label}.txt")
    if bad := incomplete(report(label).read_text(encoding="utf-8"), len(was)):
        sys.exit(f"{label}: {bad}")
    if not source.exists() or source.stat().st_mtime < report(label).stat().st_mtime:
        sys.exit(f"{source.name} is older than its report: run `fixes {label}`")
    rows, declined = {}, {}
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            eid, _, rest = line.partition("\t")
            (declined if eid.startswith("= ") else rows)[eid.removeprefix("= ")] = rest
    found = issues(label)
    serious = [(s, *f) for s in ("Critical", "Important") for f in found[s]]
    if left := [f"{s} {eid}" for s, eid, _, _ in serious if eid not in rows and not declined.get(eid, "").strip()]:
        sys.exit(f"{label}: no new line and no reason for {left}")
    clean = REVIEWS / f"apply_{label}.tsv"
    skipped = edited_since(rows, was, applied(label) if clean.exists() and clean.stat().st_mtime >= report(label).stat().st_mtime else {})
    rows = {i: en for i, en in rows.items() if i not in skipped}
    if skipped:
        print(f"{label}: {len(skipped)} lines skipped, edited after this review read them; review them again: {' '.join(skipped)}")
    clean.write_text("".join(f"{i}\t{en}\n" for i, en in rows.items()), encoding="utf-8", newline="\n")
    # `--since none`: edited_since() has compared every line with the reviewed text, for chapters too
    if rows and subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "fix", str(clean), "--since", "none"], cwd=ROOT).returncode:
        return 1
    keep = [r for r in table(ISSUES) if r[0] != label]
    new = [[label, s, eid, *outcome(eid, en, rows, skipped, declined, batches.digest(was[eid]))] for s, eid, _, en in serious]
    save(ISSUES, ISSUES_HEAD, sorted(keep + new, key=lambda r: (r[0], r[1], r[2])))
    minors = [f for f in found["Minor"] if f[0] not in rows]
    file_minors(label, [(eid, problem, en, declined.get(eid)) for eid, problem, en in minors])
    record(label, [str(len(found[s])) for s in found], len(rows), sha((REVIEWS / f"{label}.txt").read_text(encoding="utf-8")))
    # a Minor no longer in the script as suggested: closed only when this very review rewrote its line, else open
    changed = {i for i, en in rows.items() if en != was.get(i)}
    for older, eid, problem, english in loose_minors():
        file_minors(older, [(eid, problem, english, f"reworded by {label}" if eid in changed else None)])
    return 1 if skipped else 0


def applied(label):
    """{id: English} that `apply` wrote for this review."""
    path = REVIEWS / f"apply_{label}.tsv"
    return {r[0]: "\t".join(r[1:]) for r in batches.read_tsv(path)} if path.exists() else {}


def edited_since(rows, was, ours):
    """Ids whose saved English is neither what the review read, nor the new line, nor what this review wrote before."""
    index = batches.index()
    return [i for i, en in rows.items() if i in was and i in index and index[i]["en"] not in (was[i], en, ours.get(i))]


def outcome(eid, suggested, rows, skipped, declined, flagged):
    """The last three cells of a finding's row in docs/review-issues.tsv."""
    if eid in skipped:
        return ["skipped", flagged, "edited after the review read it"]
    if eid in rows:
        return ["changed", flagged, "as suggested" if rows[eid] == suggested else "own wording"]
    return ["kept", flagged, declined[eid]]


def record(label, counts, edits, reviewed):
    rows = {r[0]: r for r in table(RECORD)}
    rows[label] = [label, AGENT, *counts, str(edits), reviewed, sha(report(label).read_text(encoding="utf-8"))]
    save(RECORD, RECORD_HEAD, [rows[k] for k in sorted(rows)])


def file_minors(label, rows):
    """`- [ ] id (label) - problem -> suggestion` per unapplied Minor; a declined one is ticked with its reason."""
    lines = POLISH.read_text(encoding="utf-8").splitlines()
    have = {m[1] for line in lines if (m := re.match(r"- \[.\] (\S+ \(\S+\))", line))}
    for eid, problem, english, reason in rows:
        if f"{eid} ({label})" not in have:
            lines.append(f"- [{'x' if reason else ' '}] {eid} ({label}) - {problem} -> {english}" + (f" | waived: {reason}" if reason else ""))
    POLISH.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def passed(chapter, path):
    """(verdict, note) when the chapter's last review read exactly today's text and nothing in it is left to change."""
    done = rounds(chapter)
    row = next((r for r in table(RECORD) if done and r[0] == done[-1]), None)
    if not row:
        return None, "not reviewed"
    if row[6] != sha(path.read_text(encoding="utf-8")):
        return None, f"changed since {row[0]}"
    changed = [r[2] for r in table(ISSUES) if r[0] == row[0] and r[3] != "kept"]
    if changed:
        return None, f"{row[0]} asked for changes: {changed}"
    declined = int(row[2]) + int(row[3])
    return "ok", f"{row[0]} read this text" + (f"; {declined} findings declined, reasons in docs/review-issues.tsv" if declined else "")


def verdicts():
    """A verdict only for a chapter whose very text was reviewed and passed; any other loses the one it had."""
    VERDICTS.mkdir(parents=True, exist_ok=True)
    left = 0
    names = {path.stem for path in chapter_files().values()}
    for old in VERDICTS.glob("*.tsv"):
        if old.stem not in names:
            old.unlink()
    manifest = VERDICTS.parent / "manifest.tsv"
    changed = {row[0]: float(row[3]) for row in table(manifest)} if manifest.exists() else {}
    for chapter, path in chapter_files().items():
        word, note = passed(chapter, path)
        out = VERDICTS / f"{path.stem}.tsv"
        if word:
            line = f"{path.stem}\t{word}\t{note} | "
            if (not out.exists() or not out.read_text(encoding="utf-8").startswith(line)  # qa_gate dates a file by its content
                    or out.stat().st_mtime < changed.get(path.stem, 0)):  # written before qa_gate saw the new text
                out.write_text(f"{line}{datetime.now():%Y-%m-%d %H:%M:%S}\n", encoding="utf-8", newline="\n")
        else:
            out.unlink(missing_ok=True)
            print(f"{path.stem}: {note}")
            left += 1
    print(f"{len(names) - left} of {len(names)} chapters passed on today's text")
    return 1 if left or not names else 0


def loose_minors():
    """[(label, id, problem, English)] of Minors that are neither in the script as suggested nor in docs/polish.md."""
    index = batches.index()
    filed = {m[1] for line in POLISH.read_text(encoding="utf-8").splitlines() if (m := re.match(r"- \[.\] (\S+ \(\S+\))", line))}
    return [(r[0], *f) for r in table(RECORD) if report(r[0]).exists() for f in issues(r[0])["Minor"]
            if index[f[0]]["en"] != f[2] and f"{f[0]} ({r[0]})" not in filed]


def reviewed_text(label, digest):
    """({id: English} the review read, None), or ({}, why that text can't be trusted)."""
    path = REVIEWS / f"{label}.txt"
    if not path.exists():
        return {}, "the text it read is missing"
    if sha(path.read_text(encoding="utf-8")) != digest:
        return {}, "the text it read is not the one recorded"
    return shown(path), None


def wrong_outcome(eid, done, was, current, read):
    """Why a finding's row in docs/review-issues.tsv does not settle it, or None. was: the English the review read,
    current: today's, read: the English every review read for this line."""
    if not done or done[3] not in ("changed", "kept", "skipped") or not done[5].strip():
        return "has no outcome"
    if was is None:
        return "is not in the text that was reviewed"
    if done[4] != batches.digest(was):
        return f"is recorded with other flagged English than the review read: {was!r}"
    if done[3] != "kept" and current == was:
        return f"still says {current!r}"
    if done[3] == "skipped" and current not in read:
        return "was edited after its review and no review has read the new line"
    return None


def wrong_credits(index, texts):
    """Ticked Minors said to be reworded by a review that did not write the line, or whose line is as it was."""
    out = []
    for line in POLISH.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"- \[x\] (\S+) \((\S+)\) .*\| waived: reworded by (\S+)$", line):
            eid, label, by = m.groups()
            if eid not in applied(by):
                out.append(f"{POLISH.name}: {eid} ({label}): {by} did not reword it")
            elif index[eid]["en"] == texts.get(label, {}).get(eid):
                out.append(f"{POLISH.name}: {eid} ({label}): ticked as reworded, still says {index[eid]['en']!r}")
    return out


def problems():
    """What is wrong with the records, against the reports, the texts they read and the saved script."""
    index, records = batches.index(), {r[0]: r for r in table(RECORD)}
    outcomes = {(r[0], r[2]): r for r in table(ISSUES)}
    out = [f"{p.stem}: not reviewed" for p in batches.existing() if p.stem not in records]
    texts, read = {}, {}
    for label, row in records.items():
        texts[label], bad = reviewed_text(label, row[6])
        if bad:
            out.append(f"{label}: {bad}")
        for eid, english in texts[label].items():
            read.setdefault(eid, set()).add(english)
    for label, row in records.items():
        if not report(label).exists():
            out.append(f"{label}: no report")
            continue
        body = report(label).read_text(encoding="utf-8")
        if bad := incomplete(body):
            out.append(f"{label}: {bad}")
        if row[7] != sha(body):
            out.append(f"{label}: the report is not the one recorded")
        found = issues(label)
        if row[2:5] != [str(len(v)) for v in found.values()]:
            out.append(f"{label}: records {row[2:5]} findings, the report has {[len(v) for v in found.values()]}")
        for severity in ("Critical", "Important"):
            for eid, problem, _ in found[severity]:
                if bad := wrong_outcome(eid, outcomes.get((label, eid)), texts[label].get(eid), index[eid]["en"], read.get(eid, ())):
                    out.append(f"{label}: {severity} {eid} {bad} | {problem}")
    out += wrong_credits(index, texts)
    out +=[f"{label}: Minor {eid} is neither applied nor in {POLISH.name}" for label, eid, *_ in loose_minors()]
    return out, len(records)


def check():
    out, count = problems()
    print("\n".join(out[:100]) + f"\n{len(out)} problems" if out else f"reviews ok: {count} records, {len(table(ISSUES))} Critical and Important findings resolved")
    return 1 if out or not count else 0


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
    if args.command == "story" and args.names == ["all"]:
        args.names = [n for n, path in chapter_files().items() if not passed(n, path)[0]]
    batches.index()  # fill the caches before the threads start
    failed = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda name: run(args.command, name), args.names):
            print(line, flush=True)
            failed |= "FAILED" in line
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
