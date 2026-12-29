"""Translation batches (docs/translator-brief.md): split untranslated text, check translator output, merge it back.

    python -X utf8 tools/batches.py split [--size 3500] [--bank scene_15] [--boxes item,skill]   work/tl/bNNN.tsv and build/terms_bNNN.txt for untranslated JP
    python -X utf8 tools/batches.py check [bNNN ...] [--overflow-out FILE]   a batch's output; with no batch, all
                                                          shipped English; FILE: only the lines over their box, for
                                                          a fit agent to shorten and `fix` to apply
    python -X utf8 tools/batches.py merge bNNN ... [--overwrite]   check, then write the English into script/
    python -X utf8 tools/batches.py fix FILE [--dry] [--since PAIRS]   review fixes, id<TAB>English rows from any
                                                          batches: check, then overwrite (--dry: check only); --since:
                                                          skip and list rows whose English changed after that pairs file
                                                          (default: the work/review/ one FILE is named after, as
                                                          fix_b012.tsv for b012.txt; `--since none` turns it off)
    python -X utf8 tools/batches.py lint                  whole script: check, and every JP line has English or a
                                                          script/keep_jp.txt line "id reason" (the one-command check)
    python -X utf8 tools/batches.py pairs bNNN ... --out FILE [--lang2 FIELD]   reviewer pairs file, +-2 context lines;
                                                          --lang2 also lists each entry's FIELD (the existing translation)
    python -X utf8 tools/batches.py chapters [--order docs/story/order.tsv] [--out work/qa/story/chapters]
                                                          one story-pass file per chapter, in play order, with a
                                                          heading over each event, optional scene and alternative
    python -X utf8 tools/batches.py fit "text" [--box GROUP | --id ID]   width per line against that box's limit;
                                                          --id: that entry's limit and every check, as check runs them
    python -X utf8 tools/batches.py terms                 names and term families in 2+ batches missing from glossary.md

Copied from the skill's assets/batches.py; the ADAPTER section and split, merge, pairs, fit are fitted to this game.
Box limits, line breaks and widths come from tools/layout.py, speakers from tools/speakers.py.
Batch TSV: id, speaker, form, limit, JP. Output: work/tl/bNNN.out.tsv, id<TAB>English, every id once, same order
(or bNNN.out.json, one {"id": "English"} object in the same order).
"""
import hashlib
import json
import re
import sys
from collections import Counter
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / "work/tl"
SCRIPT = ROOT / "script"
GLOSSARY = ROOT / "glossary.md"
MAX_ENTRIES = 200
STUB = 6  # a multi-line entry's last line shorter than this is an orphaned word
JAPANESE = re.compile(r"[぀-ヿ一-鿿]")
BLANK = " 　"

# ---- ADAPTER: this game's text format ----
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

TOKEN = re.compile(r"@(?:PLYER|MYGROUP|MYHOMENM|HT|2[0-4]|B[BEULS]|DE|CA|LL|RR|AP|TM|\+[+ALU])")
FREE = set()
VARIABLE = r"%\d*d"  # a number the game draws: "1st" comes out as "1th"
PRINTF = re.compile(r"%\d*[ds%]")  # sprintf'd text: EN keeps JP's conversions in order
HONORIFICS = {"さん": "-san", "様": "-sama", "さま": "-sama", "ちゃん": "-chan", "くん": "-kun", "君": "-kun", "殿": "-dono",
              "どの": "-dono", "先生": "-sensei"}
NEWLINE = "\\n"  # in the TSVs and in this tool; script/*.json holds a real newline
PADS = set()
LISTS = {"save"}
VOICES = ROOT / "docs/story/voices.md"
SYMBOLS = set("♪◆★☆●○◎×△▲▼□■→←↑↓♥※")


def docs():
    """(path, (rows, entries), entries) per bank; entries are copies with \\n escaped, speaker and dup leader added."""
    for path in sorted(SCRIPT.glob("*.json")):
        rows = json.loads(path.read_text(encoding="utf-8"))
        entries, first = [], {}
        for row in rows:
            if row["status"] == "data":
                continue
            groups, _, who, _ = layout.meta()[row["id"]]
            key = (row["jp"], who, groups) if row["id"].startswith("s") else row["id"]
            leader = first.setdefault(key, row["id"])
            entries.append({"id": row["id"], "jp": row["jp"].replace("\n", NEWLINE), "speaker": who, "box": groups[0],
                            "en": row["en"].replace("\n", NEWLINE), "todo": row["status"] == "todo", "leader": leader})
        yield path, (rows, entries), entries


def write_doc(path, doc):
    """Every row keeps its own English. A row without any takes that of its leader, the first time the same speaker
    says the same words in the bank: the same Japanese answers different questions, so an edit is never replaced."""
    rows, entries = doc
    english = {e["id"]: e["en"] for e in entries}
    leader = {e["id"]: e["leader"] for e in entries}
    for row in rows:
        if row["id"] in english:
            row["en"] = (english[row["id"]] or english[leader[row["id"]]]).replace(NEWLINE, "\n")
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")  # as extract.py


def needs_english(entry):
    return entry["todo"] and not entry["en"] and entry["leader"] == entry["id"]


def group_of(entry):
    return entry["id"]


def entry_key(entry):
    return entry["id"]


def limit_label(entry):
    return layout.label(entry["id"])


def lines(en, entry=None):
    """The English as the box shows it, one string per line."""
    return TOKEN.sub("", en.replace(NEWLINE, "\n")).split("\n")


def width_problems(entry, en):
    return layout.problems(entry["id"], en.replace(NEWLINE, "\n"))


STUB_EVENT = re.compile(r"^start event!!|ダミー\d+!!")  # an event slot the game never uses


def story(order):
    """[(chapter, [(range, branch, event, [entries])])] in play order, from docs/story/order.tsv. Every scene line must
    be in exactly one row; the `rest` row takes the unused stubs, and only those."""
    left = {e["id"]: e for path, _, entries in docs() if path.stem.startswith("scene_") for e in entries}
    out, bad = [], []
    for line in order.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            out.append((line[3:].strip(), []))
        elif line.strip() and not line.startswith("#"):
            span, branch, event = line.split("\t")
            if span == "rest":
                part = [left.pop(i) for i in list(left)]
                bad += [f"{e['id']}: in no row of {order.name}: {e['jp'][:40]}" for e in part if not STUB_EVENT.search(e["jp"])]
            else:
                scene, _, ids = span.partition(":")
                a, b = map(int, ids.split("-"))
                want = [f"s{scene}_{n:04d}" for n in range(a, b + 1)]
                bad += [f"{i}: no such line, or in two rows ({span})" for i in want if i not in left]
                part = [left.pop(i) for i in want if i in left]
            out[-1][1].append((span, branch, event, part))
    if bad:
        sys.exit("\n".join(bad[:60]) + f"\n{len(bad)} problems in {order}")
    return out


def marker(span, branch, event):
    """The heading of one event in a chapter file: what the reviewer must know before judging the lines as a sequence."""
    kind, _, name = branch.partition(" ")
    if kind == "alt":
        group, _, version = name.partition("/")
        return f"## ALTERNATIVE [{group}: {version}] {event} ({span}) - a player sees only one version of [{group}]"
    notes = {"": "", "side": " - optional event", "unused": " - never shown to the player",
             "chatter": " - separate remarks from several stages of the story, in stage order: not a conversation"}
    return f"## EVENT {event} ({span}){notes[kind]}"


def encodable(char):
    return " " <= char <= "~" or char in SYMBOLS


@cache
def people():
    """Japanese names of the glossary's character tables: titles take no honorific in English."""
    text = GLOSSARY.read_text(encoding="utf-8").split("## Characters")[1].split("## Places")[0]
    names = [n.strip() for line in text.splitlines() if line.startswith("| ") for n in line.split("|")[1].split("/")]
    return [n for n in names if n and n != "JP"] + ["@PLYER"]


def cast():
    """{English name: voice notes} from docs/story/voices.md."""
    result = {}
    for part in VOICES.read_text(encoding="utf-8").split("\n## ")[1:]:
        name, _, body = part.partition("\n")
        result[name.strip()] = body.strip()
    return result


def briefing(batch):
    """Glossary rows with their notes, and the voices of the batch's speakers: all a translator needs beside the TSV."""
    text = " ".join(TOKEN.sub("", e["jp"]) for e in batch)
    speakers = {e["speaker"] for e in batch}
    out, english = ["# Terms: Japanese | English (any of the / forms) | notes"], {}
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.startswith("|") or len(cells) < 5 or cells[0] == "JP" or set(cells[0]) <= set("-: "):
            continue
        forms = [j.strip() for j in cells[0].split("/")]
        english.update((j, cells[1].split("/")[0].strip()) for j in forms)
        if any(has_term(text, j) for j in forms) or set(forms) & {n for s in speakers for n in s.split("/")}:
            out.append(" | ".join(c for c in (cells[0], cells[1], cells[3]) if c))
    named = {e["jp"]: e["en"] for path, _, entries in docs() if path.stem == "eboot_database" for e in entries
             if e["box"] in ("item", "command", "enemy", "place", "chapter") and e["en"] and len(e["jp"]) > 2 and e["jp"] not in english}
    named = {j: e for j, e in named.items() if has_term(text, j)}
    if named:
        out += ["", "# Menu names (items, skills, enemies, places): use the same words"] + [f"{j} | {e}" for j, e in named.items()]
    out += ["", "# Voices of the speakers in this batch"]
    voices = cast()
    for name in sorted({english.get(n, "Hero" if n == "主人公" else n) for s in speakers for n in s.split("/")}):
        if name in voices:
            out += [f"## {name}", voices[name]]
    return "\n".join(out) + "\n"
# ---- end of ADAPTER ----


def kind(char):
    if "぀" <= char <= "ゟ":
        return "hiragana"
    if "゠" <= char <= "ヿ":
        return "katakana"
    if "一" <= char <= "鿿" or char == "々":
        return "kanji"
    return "other"


def has_term(jp, term):
    """term occurs as a whole kana or kanji run: ミン isn't in タイミング, くも isn't in ぼくも."""
    jp = jp.replace(" / ", "")
    if term not in jp:  # past 512 terms re's cache overflows and every call compiles: lint took minutes
        return False
    for m in re.finditer(re.escape(term), jp):
        a, b = m.start(), m.end()
        if (a == 0 or kind(jp[a - 1]) != kind(term[0])) and (b == len(jp) or kind(jp[b]) != kind(term[-1])):
            return True
    return False


def glossary():
    """[(JP forms, EN forms, avoid forms)] from glossary.md's | JP | EN | max | notes | Avoid | tables. The
    "## Phrasing (from play)" table (| Avoid | Prefer | why | from |, humanqa.py rule) gives ([], [prefer], avoid):
    no JP form, so its Avoid applies to every line."""
    rows = []
    if not GLOSSARY.exists():
        return rows
    phrasing = False
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            phrasing = line.strip() == "## Phrasing (from play)"
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if phrasing:
            if line.startswith("|") and cells[0] not in ("Avoid", "") and not set(cells[0]) <= set("-: "):
                rows.append(([], [cells[1]] if len(cells) > 1 and cells[1] else [],
                             [x.strip() for x in cells[0].split("/") if x.strip()]))
            continue
        if line.startswith("|") and len(cells) >= 2 and cells[0] not in ("JP", "") and not set(cells[0]) <= set("-: "):
            # commas too: "Bran, Plann" read as one form never matched, so the Avoid check passed silently
            avoid = [x.strip() for x in re.split(r"[/,]", cells[4]) if x.strip()] if len(cells) > 4 else []
            rows.append(([x.strip() for x in cells[0].split("/")], [x.strip() for x in cells[1].split("/")], avoid))
    return rows


def problems(entry, en, terms):
    """Every rule, on one line of English."""
    jp = entry["jp"]
    if not en.strip():
        return ["empty English"] if TOKEN.sub("", jp).strip(BLANK) else []  # blank padding stays blank
    out = []
    plain = TOKEN.sub("", en)
    if JAPANESE.search(plain):
        out.append("Japanese left in the English")
    if bad := sorted({c for c in plain if not encodable(c) and c != "\n" and not JAPANESE.match(c)}):
        out.append(f"unencodable characters {bad}")
    padded = [TOKEN.sub(lambda m: " " if m[0] in PADS else m[0], t) for t in (jp, en)]
    # PADS count only as leading: a centring pad code; trailing pads of a fixed-width field are the build's job
    for side, cut, (j, e) in (("leading", str.lstrip, padded), ("trailing", str.rstrip, (jp, en))):
        if cut(j, BLANK) != j and cut(e, BLANK) == e:  # a pad the layout needs was lost; an added one centres
            out.append(f"{side} blank differs from the JP")
    if re.search(r"\\u[0-9a-fA-F]{4}", en) or "\t" in en:
        out.append("escape sequence or tab in the English")
    # beet: descs padded with spaces to a measured wrap of 36 split words in a box that wraps at 38
    if re.search(r" {3,}", plain.strip(BLANK)) and not re.search(f"[{BLANK}]{{2,}}", jp):
        out.append("run of spaces inside the English (padding to force a wrap? use the line-break code)")
    want = Counter(t.lower() for t in TOKEN.findall(jp) if not free(t))  # [color 0f] == [color 0F]
    have = Counter(t.lower() for t in TOKEN.findall(en) if not free(t))
    if want != have:
        out.append(f"control codes differ: JP {dict(want)} EN {dict(have)}")
    # only where the JP has conversions: elsewhere an English "100%" is plain text (guardian, printed by shot)
    if (fmt := [c[-1] for c in PRINTF.findall(jp)]) and fmt != [c[-1] for c in PRINTF.findall(en)]:
        out.append(f"printf conversions differ: JP {fmt} EN {[c[-1] for c in PRINTF.findall(en)]}")
    if re.search(VARIABLE + r"(st|nd|rd|th)\b", en):
        out.append('ordinal suffix after a variable (write "No. [var]")')
    jp_plain = TOKEN.sub("", jp)
    en_terms = " ".join(TOKEN.sub(lambda m: " " if free(m[0]) else m[0], en).replace(NEWLINE, " ").split()).lower()
    for jps, ens, avoid in terms:
        hit = any(has_term(jp_plain, j) for j in jps)
        if hit and not any(" ".join(e.split()).lower() in en_terms for e in ens):
            out.append(f"glossary: {jps[0]} -> {ens[0]}")
        # only where the JP names the term: "Gang" the English word is no misspelt Gangr (gloria-union-en)
        if not jps:  # a Phrasing rule from play: any case, phrases that start or end in punctuation too
            out += [f"phrasing Avoid: {a}" + (f" (prefer {ens[0]})" if ens else "") for a in avoid
                    if re.search(rf"(?<!\w){re.escape(a)}(?!\w)", en, re.I)]
            continue
        out += [f"glossary Avoid: {a}" for a in avoid if (hit or not any(jps)) and re.search(rf"\b{re.escape(a)}\b", en)]
    # only right after a glossary name: お疲れさん, みなさん, 許さん are no honorifics (52 false hits on guardian);
    # a glossary row for name + honorific (a title: 海賊王様 | Pirate King) rules that pair itself
    out += honorific_problems(jp_plain, en)
    if entry.get("box") in LISTS and len(lines(en)) != len(lines(jp)):  # a reflow joined records: blank rows in game
        out.append(f"list has {len(lines(en))} lines, JP {len(lines(jp))}")
        return out + width_problems(entry, en)
    return out + width_problems(entry, en) + stub(en, jp)


def honorific_problems(jp, en):
    """A glossary name followed by an honorific keeps it in English (D1). Also used for the movie subtitles."""
    return [f"honorific {jp_form} needs {en_form}" for jp_form, en_form in HONORIFICS.items()
            if any(n + jp_form in jp.replace("殿下", "") for n in people()) and en_form.lower() not in en.lower()]


def free(token):
    return token == NEWLINE or token in FREE or token in PADS or any(f.endswith(":") and token.startswith(f) for f in FREE)


def stub(en, jp=""):
    """An orphaned last word of a wrapped paragraph ("vũ / trụ."). Not one: a line holding a variable (it draws a
    name or number), punctuation only ("...."), a line after a finished sentence, one not starting lowercase (a cry
    "Huh?", a name, a line under a speaker label), or a fixed layout whose JP last line is as short ("Attack / up")."""
    shown = [line.strip() for line in lines(re.sub(VARIABLE, "\0", en)) if line.strip()]
    if len(shown) < 2 or len(shown[-1]) >= STUB:
        return []
    jp_shown = [line.strip(BLANK) for line in lines(jp) if line.strip(BLANK)]
    if len(jp_shown) > 1 and len(jp_shown[-1]) <= STUB:
        return []
    last, prev = shown[-1], shown[-2]
    if "\0" in last or not re.search(r"\w", last) or prev[-1] in ".!?…‼:" or not last[0].islower():
        return []
    return [f"stub last line {last!r}"]


def index():
    result = {}
    for _, _, entries in docs():
        for e in entries:
            key = entry_key(e)
            if key in result:
                raise ValueError(f"duplicate batch key {key!r}: repeated within one file: supply a unique addr or adapt entry_key")
            result[key] = e
    return result


def read_tsv(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def existing():
    return sorted(TL.glob("b[0-9][0-9][0-9].tsv"))


def split(size, bank="", boxes=()):
    """Numbers on from the last batch and leaves out ids already batched, so a repeat run can't duplicate work.
    bank: only script files starting with it; boxes: only these box groups."""
    index()  # reject ambiguous ids before writing any batches
    TL.mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    taken = {r[0] for p in existing() for r in read_tsv(p)}
    n = max((int(p.stem[1:]) for p in existing()), default=0)
    groups = {}
    for path, _, entries in docs():
        for e in entries:
            if (needs_english(e) and entry_key(e) not in taken and path.stem.startswith(bank)
                    and (not boxes or e["box"] in boxes)):
                groups.setdefault(group_of(e), []).append(e)
    batches, cur, chars = [], [], 0
    for group in groups.values():
        c = sum(len(TOKEN.sub("", e["jp"])) for e in group)
        if cur and (chars + c > size or len(cur) + len(group) > MAX_ENTRIES):
            batches.append(cur)
            cur, chars = [], 0
        cur += group
        chars += c
    if cur:
        batches.append(cur)
    terms = glossary()
    for batch in batches:
        n += 1
        name = f"b{n:03d}"
        path = TL / f"{name}.tsv"
        if path.exists():
            sys.exit(f"{path} already exists")
        rows = [f"{entry_key(e)}\t{e.get('speaker', '')}\t{e.get('box', '')}\t{limit_label(e)}\t{e['jp']}" for e in batch]
        path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        # the user's phrasing rulings (glossary Phrasing table): every batch, checked by check
        never = [f"never write: {a}" + (f"  (write: {ens[0]})" if ens else "") for jpl, ens, av in terms if not jpl
                 for a in av]
        (ROOT / f"build/terms_{name}.txt").write_text(briefing(batch) + "".join(f"{x}\n" for x in never),
                                                      encoding="utf-8", newline="\n")
    print(f"{len(batches)} new batches in {TL}, {len(taken)} ids already batched")


def read_out(batch):
    """[(id, English)] from bNNN.out.tsv, else bNNN.out.json ({"id": "English"}); [] when neither exists."""
    tsv, js = TL / f"{batch}.out.tsv", TL / f"{batch}.out.json"
    if tsv.exists():
        return [(r[0], "\t".join(r[1:])) for r in read_tsv(tsv)]
    if not js.exists():
        return []
    rows = list(json.loads(js.read_text(encoding="utf-8")).items())
    if bad := [k for k, v in rows if not isinstance(v, str)]:
        sys.exit(f"{js}: values must be strings: {bad[:8]}")
    return rows


def check_batch(batch, entries, terms):
    want = [r[0] for r in read_tsv(TL / f"{batch}.tsv")]
    rows = read_out(batch)
    bad = []
    if [r[0] for r in rows] != want:
        got = [r[0] for r in rows]
        dup = sorted(i for i, c in Counter(got).items() if c > 1)
        bad.append(f"ids differ: missing {sorted(set(want) - set(got))[:8]} extra {sorted(set(got) - set(want))[:8]} "
                   f"duplicate {dup[:8]} (order must match too)")
    for eid, en in rows:
        if eid in entries:
            bad += [f"{eid}: {p}: {en!r}" for p in problems(entries[eid], en, terms)]
    return bad, dict(rows)


def merge(new, overwrite):
    """Refuses to replace different English unless told to, before anything is written."""
    if not overwrite:
        for _, _, entries in docs():
            for e in entries:
                if entry_key(e) in new and e.get("en") and e["en"] != new[entry_key(e)]:
                    sys.exit(f"{e['id']} would lose {e['en']!r}: pass --overwrite if that is meant")
    changed, echoes = 0, []
    for path, doc, entries in docs():
        old = {}
        for e in entries:
            if entry_key(e) in new and e.get("en") != new[entry_key(e)]:
                old[e["id"]] = e["en"]
                e["en"] = new[entry_key(e)]
        if old:
            changed += len(old)
            write_doc(path, doc)
            family = {e["id"]: e["leader"] for e in entries}
            echoes += [f"{e['id']} says the same Japanese as {i} and keeps {e['en']!r}" for i in old for e in entries
                       if e["leader"] == family[i] and e["id"] not in new and e["en"] and e["en"] == old[i]]
    saved = {k: e["en"] for k, e in index().items() if k in new}
    if lost := [k for k, en in new.items() if saved.get(k) != en]:
        sys.exit(f"NOT SAVED: {lost[:20]}")
    print(f"merged: {changed} entries changed, {len(new)} read back")
    print("".join(f"  {line}\n" for line in echoes), end="")


def check_all(entries, terms, strict):
    """All shipped English; strict (lint) also fails JP with no English unless script/keep_jp.txt lists it."""
    bad = [f"{i}: {p}: {e['en']!r}" for i, e in entries.items() if e.get("en") for p in problems(e, e["en"], terms)]
    if strict:
        path = SCRIPT / "keep_jp.txt"
        rows = [line.split(None, 1) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        keep = {r[0] for r in rows if r and not r[0].startswith("#")}
        bad += [f"keep_jp.txt: {r[0]}: no reason" for r in rows if len(r) == 1 and not r[0].startswith("#")]
        bad += [f"{i}: no English (if meant, add `{i} <reason>` to script/keep_jp.txt)" for i, e in entries.items()
                if needs_english(e) and i not in keep and e["id"] not in keep]
    print(f"{len(entries)} entries, {len(bad)} problems")
    print("\n".join(bad[:200]))
    return 1 if bad else 0


def overflow(path, rows, entries):
    """id, limit, problem, JP, English for each line over its box: the fit agent's whole input, nothing that fits."""
    out = [f"{i}\t{limit_label(entries[i])}\t{'; '.join(w)}\t{entries[i]['jp']}\t{en}" for i, en in rows
           if i in entries and en and (w := width_problems(entries[i], en))]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(r + "\n" for r in out), encoding="utf-8", newline="\n")
    print(f"{len(out)} lines over their box to {path}")


def digest(en):
    return hashlib.sha1(en.encode("utf-8")).hexdigest()[:10]


def stale(rows, since):
    """Rows whose English changed after the pairs file `since` was written (script first, else the batch output it
    showed), and the fresh rest; a row the pairs file didn't cover counts as fresh."""
    seen = dict(r[:2] for r in read_tsv(ROOT / f"{since}.hashes"))
    now = {k: v for p in existing() for k, v in read_out(p.stem)}
    now.update((k, e["en"]) for k, e in index().items() if e.get("en"))
    old = [r for r in rows if r[0] in seen and now.get(r[0], "") != r[1] and digest(now.get(r[0], "")) != seen[r[0]]]
    return old, [r for r in rows if r not in old]


def reviewed(name):
    """The pairs file a fix file's name points to (fix_b012.tsv -> work/review/b012.txt), or None: story, polish and
    term fixes come from no pairs file and are never held back."""
    stems = [p.name[:-len(".txt.hashes")] for p in (ROOT / "work/review").glob("*.txt.hashes")]
    hits = [s for s in stems if re.search(rf"(?<![A-Za-z0-9]){re.escape(s)}(?![A-Za-z0-9-])", Path(name).stem)]
    return f"work/review/{max(hits, key=len)}.txt" if hits else None


def pairs(names, out, lang2=None):
    """Reviewer pairs file: `>> id | JP` / EN for each batch entry, neighbours within 2 lines as context.
    EN is the batch output until the script holds something newer: after a merge and fixes the output is old text."""
    want, new = set(), {}
    for b in names:
        want |= {r[0] for r in read_tsv(TL / f"{b}.tsv")}
        made = max((f.stat().st_mtime for f in TL.glob(f"{b}.out.*")), default=0)
        new.update((k, (v, made)) for k, v in read_out(b))
    text, english = [], {}
    for path, _, entries in docs():
        keys, edited = [entry_key(e) for e in entries], path.stat().st_mtime
        for k, e in zip(keys, entries):
            v, made = new.get(k, ("", 0))
            english[k] = v if v and (made >= edited or not e.get("en")) else e.get("en") or ""
        show = sorted({j for n, k in enumerate(keys) if k in want for j in range(max(0, n - 2), min(len(keys), n + 3))})
        if show:
            text.append(f"## {path.relative_to(SCRIPT).as_posix()}")
        for j, n in enumerate(show):
            if j and n != show[j - 1] + 1:
                text.append("   ...")
            e, k = entries[n], keys[n]
            text.append(f"{'>>' if k in want else '  '} {k} | {e['speaker'] or e['box']} | {e['jp']}")
            text.append(f"   {english[k]}")
            if lang2:
                text.append(f"   [{lang2}] {e.get(lang2, '')}")
    text.append(f"## END - {len(want)} entries")  # reviewers stop after one Read pass; this tells them they did
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    # the English each reviewed line had, so `fix --since` won't put a fix over a line edited after the review
    shown = {k: english.get(k, "") for k in want}
    (out.parent / f"{out.name}.hashes").write_text("".join(f"{k}\t{digest(v)}\n" for k, v in sorted(shown.items())),
                                                   encoding="utf-8", newline="\n")
    print(f"{len(want)} entries to {out}")
    return 0


def chapters(order, out):
    """One file per chapter for the story pass, `>> id | speaker | JP` / EN in play order, a heading over each event."""
    out.mkdir(parents=True, exist_ok=True)
    written = set()
    for n, (name, events) in enumerate(story(order), 1):
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "chapter"
        path = out / f"{n:02d}_{slug}.txt"
        text, count = [f"# {name}\n"], 0
        for span, branch, event, entries in events:
            text.append(f"\n{marker(span, branch, event)}\n")
            text += [f">> {entry_key(e)} | {e.get('speaker', '')} | {e['jp']}\n   {e.get('en', '')}\n" for e in entries if e.get("jp")]
            count += len(entries)
        text = "".join(text) + f"\n## END - {count} entries\n"
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
        written.add(path.name)
    for old in [p for p in out.glob("*.txt") if p.name not in written]:  # a chapter that was renamed or merged
        old.unlink()
    print(f"{len(written)} chapters in {out}")
    return 0 if written else 1


def fit(text, box=None, key=None):
    """Dry run for translators: width per line against the limit of an entry in that box; with key, that entry's
    own limit and every check problems() runs (codes, glossary, stub against its JP), as check would see it."""
    entry = index().get(key) if key else next((e for e in index().values() if e.get("box") == box), None) if box else {}
    if entry is None:
        sys.exit(f"no entry {key!r}" if key else f"no entry has box {box!r}")
    if not entry:
        sys.exit("fit needs --id ID or --box GROUP")
    print(layout.lay_out(entry["id"], text.replace(NEWLINE, "\n")))  # the lines as the game will show them
    bad = problems(entry, text, glossary()) if key else width_problems(entry, text) + stub(text)
    print(f"target {limit_label(entry)}: " + ("; ".join(bad) or "OK"))
    return 1 if bad else 0


def terms():
    """Katakana runs, 『』/「」 names and 弱/中/強, 小/中/大 families in 2+ batches that glossary.md lacks."""
    known = {j for jps, _, _ in glossary() for j in jps}
    seen, tiers = {}, {}
    for p in existing():
        jp = "\n".join(r[-1] for r in read_tsv(p))
        found = {t.strip("・") for t in re.findall(r"[ァ-ヺ][ァ-ヺー・]{2,}", jp)}
        found |= {a or b for a, b in re.findall(r"『([^』\n]{1,12})』|「([^」。、！？…\n]{1,12})」", jp)}
        for t in found - known:
            seen.setdefault(t, set()).add(p.stem)
        for stem, tier in re.findall(r"([ァ-ヺー]{2,}|[一-鿿]{2,})([弱中強小大])", jp):
            tiers.setdefault(stem, {}).setdefault(tier, set()).add(p.stem)
    for stem, by in tiers.items():
        for family in ("弱中強", "小中大"):
            got = [t for t in family if t in by]
            if len(got) > 1 and not any(stem in j for j in known):
                seen[f"{stem}{'/'.join(got)}"] = set().union(*(by[t] for t in got))
    rows = sorted(((len(b), t, sorted(b)) for t, b in seen.items() if len(b) > 1), key=lambda r: (-r[0], r[1]))
    for n, t, b in rows:
        print(f"{t}\t{n} batches\t{' '.join(b[:6])}")
    print(f"{len(rows)} terms in 2+ batches missing from {GLOSSARY.name}")
    return 0


def opt(args, flag, default=None):
    """The value after flag; both leave args."""
    if flag not in args:
        return default
    i = args.index(flag)
    value = args[i + 1]
    del args[i:i + 2]
    return value


def main(argv):
    if "-h" in argv or "--help" in argv:  # also `batches.py split --help`: never run a subcommand by accident
        print(__doc__)
        return 0
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], list(argv[1:])
    if cmd == "split":
        boxes = opt(args, "--boxes")
        return split(int(opt(args, "--size", 3500)), opt(args, "--bank", ""), boxes.split(",") if boxes else ())
    if cmd == "terms":
        return terms()
    if cmd == "fit":
        box, key = opt(args, "--box"), opt(args, "--id")
        return fit(" ".join(args), box, key)
    if cmd == "chapters":
        return chapters(ROOT / opt(args, "--order", "docs/story/order.tsv"), ROOT / opt(args, "--out", "work/qa/story/chapters"))
    if cmd == "pairs":
        out, lang2 = opt(args, "--out"), opt(args, "--lang2")
        if not out or not args:
            sys.exit(__doc__)
        return pairs(args, ROOT / out, lang2)
    if cmd == "fix":  # a reviewer's corrections across batches: merge takes only whole batches
        dry, since = "--dry" in args, opt(args, "--since")
        names = [a for a in args if a != "--dry"]
        if len(names) != 1:
            sys.exit(__doc__)
        rows = [(r[0], "\t".join(r[1:])) for r in read_tsv(ROOT / names[0])]
        since = since or reviewed(names[0])
        if since and since != "none":
            old, rows = stale(rows, since)
            if old:
                print(f"{len(old)} rows skipped, English changed since {since} was reviewed (review them again; "
                      "--since none writes them anyway):")
                print("\n".join(f"  {i}" for i, _ in old))
        entries, terms_ = index(), glossary()
        bad = [f"{i}: {p}: {en!r}" for i, en in rows
               for p in (problems(entries[i], en, terms_) if i in entries else ["unknown id"])]
        print(f"{names[0]}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if not bad and not dry:
            merge(dict(rows), True)
        return 1 if bad else 0
    overwrite = "--overwrite" in args
    over = opt(args, "--overflow-out")
    names = [a for a in args if a != "--overwrite"]
    entries, terms_ = index(), glossary()
    if over:
        overflow(ROOT / over, [r for b in names for r in read_out(b)] if names else
                 [(i, e.get("en", "")) for i, e in entries.items()], entries)
    if cmd == "lint" or cmd == "check" and not names:
        return check_all(entries, terms_, cmd == "lint")
    if cmd not in ("check", "merge") or not names:
        sys.exit(__doc__)
    failed = 0
    for batch in names:
        bad, rows = check_batch(batch, entries, terms_)
        failed += bool(bad)
        print(f"{batch}: " + ("OK" if not bad else f"{len(bad)} problems"))
        for line in bad:
            print("  " + line)
        if cmd == "merge" and not bad:
            merge(rows, overwrite)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
