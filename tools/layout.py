"""Line breaks and box limits for the English script (docs/boxes.tsv, condensed font of tools/latin.py).

script/*.json holds the English as written, with a newline only where a break must fall. lay_out() adds the stored
breaks the engine needs (it never wraps by itself: docs/re/markers.md), so an edit never leaves stale ones behind.
"""
import json
import re
from functools import cache

import extract
import latin
import marker
import speakers
import widths
from paths import ROOT

# Views that share a string: every one must hold it. The first is the box it is wrapped for.
SHARED = {"name": ("name", "plate"), "item": ("item", "equipment"), "item_info": ("item_info", "inventory"),
          "skill": ("command", "skill")}
# These boxes have a fixed area of the measured height, so the English may use every row. Elsewhere it keeps
# the Japanese line count.
FULL = {"dialogue", "notice", "bio", "item_info", "skill_info", "objective", "ending", "article", "prompt"}
STARS = 108  # only these names are listed; the rest of the name bank is drawn on the speaker plate
BUFFER = 331  # bytes in the live dialogue copy


@cache
def boxes():
    return widths.limits()


@cache
def meta():
    """{id: (groups, rows, speaker, Japanese)}; read-only"""
    result = {}
    for path in sorted((ROOT / "script").glob("*.json")):
        for i, row in enumerate(json.loads(path.read_text(encoding="utf-8"))):
            if row["status"] == "data":
                continue
            group = marker.group(row, i)
            groups = SHARED.get(group, (group,))
            if group == "name" and i >= STARS:
                groups = ("plate",)
            if row["box"] == "database" and 1986 <= i <= 2011:
                groups = ("skill_bar",)
            rows = min(boxes()[g][2] for g in groups)
            if group not in FULL:
                rows = min(rows, row["jp"].count("\n") + 1)
            who = speakers.speakers()[row["id"]][0] if row["id"].startswith("s") else ""
            result[row["id"]] = groups, rows, who, row["jp"]
    return result


def pixels(text, size):
    total = 0
    for c in widths.visible(text):
        if ord(c) >= 128:
            total += size
        elif c in latin.metrics():
            total += max(1, latin.metrics()[c] * size // 18)
        else:
            raise ValueError(f"unsupported character {c!r}")
    return total


def limits(eid):
    """[(group, pixels, size)] and the row count."""
    groups, rows, _, _ = meta()[eid]
    return [(g, *boxes()[g][:2]) for g in groups], rows


def label(eid):
    """The translator's soft target: rows x characters."""
    views, rows = limits(eid)
    chars = min(int(px / (5.7 if size == 14 else 6.3)) for _, px, size in views)
    return f"{rows}x{chars}" if rows > 1 else f"{chars}"


def wrap(paragraph, width, size):
    """Fewest lines, then the most even ones: no orphaned last word."""
    words = paragraph.split(" ")
    size_of = cache(lambda a, b: pixels(" ".join(words[a:b]), size))
    best = {0: (0, 0, None)}  # words used -> lines, raggedness, previous break
    for end in range(1, len(words) + 1):
        for start in range(end - 1, -1, -1):
            n = size_of(start, end)
            if n > width and start < end - 1:
                break
            if start in best:
                lines, cost, _ = best[start]
                key = lines + 1, cost + (width - n) ** 2, start
                if end not in best or key < best[end]:
                    best[end] = key
    breaks, at = [], len(words)
    while at:
        breaks.append(at)
        at = best[at][2]
    breaks = [0, *reversed(breaks)]
    return [" ".join(words[a:b]) for a, b in zip(breaks, breaks[1:])]


def lay_out(eid, text):
    """The text with its stored breaks. Raises ValueError on a character the font lacks."""
    views, rows = limits(eid)
    text = re.sub(r"^([◆●★☆]) ?(?=\S)", r"\1 ", text, flags=re.M)  # the symbol's cell ends at its ink
    if rows == 1 and "\n" not in text:
        return text
    _, width, size = min(views, key=lambda v: v[1] / v[2])
    return "\n".join(line for part in text.split("\n") for line in wrap(part, width, size))


def problems(eid, text):
    try:
        laid = lay_out(eid, text)
        views, rows = limits(eid)
        out = []
        lines = laid.split("\n")
        if len(lines) > rows:
            out.append(f"{len(lines)} lines, the {views[0][0]} box holds {rows}")
        for group, width, size in views:
            if group in ("credits", "debug", "place"):  # no frame clips these: a line may be as wide as its Japanese
                width = max(width, *(widths.pixels(line, size) for line in meta()[eid][3].split("\n")))
            for line in lines:
                if (n := pixels(line, size)) > width:
                    out.append(f"{n} > {width} px in the {group} box: {line!r}")
        if eid.startswith("s") and max(len(t.encode("cp932")) for t in (laid, widths.visible(laid))) > BUFFER:
            out.append(f"over the {BUFFER}-byte dialogue buffer")
        if re.search("[@]", extract.CONTROL.sub("", text)):
            out.append("unknown @ code")
        return out
    except ValueError as error:
        return [str(error)]
