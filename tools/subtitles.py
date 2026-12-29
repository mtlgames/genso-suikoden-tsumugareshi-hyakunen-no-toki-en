"""English subtitles burned into the voiced movies (movies/subs.tsv) and re-encoded into the same packs (pmf.py).

    python -X utf8 tools/subtitles.py check                 cues fit their box, can be read, do not overlap
    python -X utf8 tools/subtitles.py sheet ID OUT.png      the middle frame of every cue of a movie, with its subtitle
    python -X utf8 tools/subtitles.py build [ID..]          re-encode (kept in work/movies/cache by content)

movies/subs.tsv: movie id, start, end (seconds), speaker, Japanese as heard, English. The video starts with the
audio. A cue's text is wrapped to at most two lines; `|` forces the break.
"""
import argparse
import hashlib
import json
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import archive
import batches
import pmf
from paths import ROOT
from writes import Log

SUBS = ROOT / "movies/subs.tsv"
CACHE = ROOT / "work/movies/cache"
FONT = ROOT / "fonts/FiraSansCondensed/FiraSansCondensed-Medium.ttf"
FPS = 30000 / 1001
SIZE, LINE, WIDTH, BOTTOM, EDGE = 19, 21, 420, 10, 2  # px; BOTTOM is the margin under the last line
MOVIES = range(3051, 3068)
CPS_MAX, SHORTEST = 17, 1.0  # reading speed (aim: 15 characters/s) and seconds on screen
TAIL = 0.5  # a cue may stay this long after its voice to be read
SPEECH = ROOT / "movies/speech.tsv"  # the voiced stretches, measured apart from the cues
SPOKEN = range(3052, 3066)  # D17
SLACK = 0.3  # how far a cue may stand before its first voice or end after its last
SHOWN_MAX = 15 # mean luma error under the lettering up to which an encoded frame shows its subtitle


def speech(path=None):
    """{movie: [(start, end, kind, heard or reason, speaker, cue)]} of movies/speech.tsv. A `line` row is one turn of
    one speaker; cue is the start of its subtitle, with `:1` or `:2` for its line in a dashed cue of two speakers."""
    result = {}
    for line in (path or SPEECH).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            cells = line.split("\t")
            if len(cells) != (7 if cells[3:4] == ["line"] else 5) or cells[3] not in ("line", "skip") or not all(cells):
                raise ValueError(f"speech.tsv: {line!r}")
            movie, start, end, kind, note, *turn = cells
            result.setdefault(int(movie), []).append((float(start), float(end), kind, note, *(turn or ("", ""))))
    return result


def letters(text):
    """The text without spaces, dashes and punctuation."""
    return "".join(c for c in text if c.isalnum())


def coverage(cue_map, inventory):
    """The cues against the voices: every turn has its cue, or its own line in a shared one, with its words in Japanese
    (as movies/speech.tsv has them) and in English, and no cue is early, late or over silence."""
    bad = []
    for movie in sorted(set(cue_map) | set(inventory)):
        rows, voices = cue_map.get(movie, []), inventory.get(movie, [])
        turns = {n: [] for n in range(len(rows))}  # [(start, end, speaker, line, heard)]
        for start, end, kind, heard, speaker, target in voices:
            if kind != "line":
                continue
            at, _, part = target.partition(":")
            hit = [n for n, row in enumerate(rows) if abs(row[0] - float(at)) < 0.005]
            if not hit or not (rows[hit[0]][0] - SLACK <= start and end <= rows[hit[0]][1] + SLACK):
                bad.append(f"{movie} {start:.2f}: no subtitle for the voice {heard}")
                continue
            turns[hit[0]].append((start, end, speaker, int(part) if part else 0, heard))
        for n, (start, end, who, jp, en) in enumerate(rows):
            where = f"{movie} {start:.2f}"
            if not turns[n]:
                bad.append(f"{where}: a subtitle with no voice in movies/speech.tsv")
                continue
            first, last = min(t[0] for t in turns[n]), max(t[1] for t in turns[n])
            if start < first - SLACK or start > first + SLACK or end > last + SLACK:
                bad.append(f"{where}: cue {start:.2f}-{end:.2f}, voice {first:.2f}-{last:.2f}")
            parts = en.split("|")
            shared = len(parts) > 1 and all(p.startswith("- ") for p in parts)
            wanted = set(range(1, len(parts) + 1)) if shared else {0}
            if {t[3] for t in turns[n]} != wanted:
                bad.append(f"{where}: the turns of movies/speech.tsv name lines "
                           f"{sorted({t[3] for t in turns[n]})}, the subtitle has {sorted(wanted)}: {en!r}")
                continue
            speakers = [{t[2] for t in turns[n] if t[3] == line} for line in sorted(wanted)]
            if any(len(s) != 1 for s in speakers) or "/".join(s.pop() for s in speakers) != who:
                bad.append(f"{where}: speaker {who!r} is not what movies/speech.tsv gives for these turns")
            japanese = jp.split("／") if shared else [jp]
            if len(japanese) != len(parts if shared else [en]):
                bad.append(f"{where}: {len(japanese)} Japanese turns for {len(parts)} English ones: {jp!r}, {en!r}")
                continue
            for line, said, english in zip(sorted(wanted), japanese, parts if shared else [en]):
                heard = "".join(t[4] for t in sorted(turns[n]) if t[3] == line)
                if not letters(said) or letters(said) != letters(heard):
                    bad.append(f"{where}: the Japanese {said!r} is not the voice {heard!r} of movies/speech.tsv")
                if not letters(english):
                    bad.append(f"{where}: no English for the turn {heard!r}: {en!r}")
    return bad


def cues():
    """{movie: [(start, end, speaker, jp, en)]} in time order."""
    result = {}
    for line in SUBS.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        movie, start, end, speaker, jp, en = line.split("\t")
        result.setdefault(int(movie), []).append((float(start), float(end), speaker, jp, en))
    return {movie: sorted(rows) for movie, rows in sorted(result.items())}


@cache
def font():
    return ImageFont.truetype(FONT, SIZE, layout_engine=ImageFont.Layout.BASIC)


def lines(text):
    """The cue's one or two lines, the most even split."""
    if "|" in text:
        return text.split("|")
    if font().getlength(text) <= WIDTH:
        return [text]
    words = text.split(" ")
    splits = [(" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words))]
    return list(min(splits, key=lambda pair: max(map(font().getlength, pair))))


def shown(rows):
    """[(first frame, end frame, text)]: each cue stays TAIL longer when the next one leaves room."""
    out = []
    for n, (start, end, _, _, en) in enumerate(rows):
        limit = rows[n + 1][0] if n + 1 < len(rows) else max(end + TAIL, start + SHORTEST)
        end = max(end, min(max(end + TAIL, start + SHORTEST), limit))
        out.append((round(start * FPS), round(end * FPS), en))
    return out


def problems():
    bad = []
    for movie, rows in cues().items():
        for (first, last, en), row in zip(shown(rows), rows):
            where = f"{movie} {row[0]:.2f}"
            text = lines(en)
            if len(text) > 2 or max(map(font().getlength, text)) > WIDTH:
                bad.append(f"{where}: does not fit two lines: {en!r}")
            seconds = (last - first) / FPS
            if seconds < SHORTEST - 1 / FPS or len(en.replace("|", " ")) / seconds > CPS_MAX:
                bad.append(f"{where}: {len(en)} characters in {seconds:.1f} s: {en!r}")
        for a, b in zip(rows, rows[1:]):
            if b[0] < a[1] - 0.01:
                bad.append(f"{movie} {b[0]:.2f}: overlaps the cue before")
    terms = batches.glossary()
    for movie, rows in cues().items():
        for n, (start, _, _, jp, en) in enumerate(rows):
            # a short reply may leave out a name the cue just before has said
            before = rows[n - 1][4] if n and start - rows[n - 1][1] < 3 else ""
            for jps, ens, _ in terms:  # batches.problems also measures a text box, which a subtitle has not
                if any(batches.has_term(jp, j) for j in jps) and not any(
                        e.lower() in f"{before} {en}".lower() for e in ens):
                    bad.append(f"{movie} {start:.2f}: glossary: {jps[0]} -> {ens[0]}")
            bad += [f"{movie} {start:.2f}: {found}" for found in batches.honorific_problems(jp, en)]
    if missing := set(SPOKEN) - set(speech()) - {3061}:  # 3061 has no voice
        bad.append(f"movies/speech.tsv lacks {sorted(missing)}")
    return bad + coverage(cues(), speech())


@cache
def overlay(text):
    """(y, alpha, value): the subtitle's rows from y down as coverage and luma, both float."""
    text = lines(text)
    height = LINE * len(text) + 2 * EDGE + 2
    top = pmf.H - BOTTOM - height
    ink = Image.new("L", (pmf.W, height), 0)
    draw = ImageDraw.Draw(ink)
    for n, line in enumerate(text):
        draw.text((pmf.W / 2, EDGE + n * LINE), line, 255, font=font(), anchor="ma")
    edge = ink.filter(ImageFilter.MaxFilter(2 * EDGE + 1))
    shadow = Image.new("L", ink.size, 0)
    shadow.paste(edge, (1, 2))
    shadow = shadow.filter(ImageFilter.GaussianBlur(1))
    ink, edge, shadow = (np.asarray(i, np.float32) / 255 for i in (ink, edge, shadow))
    alpha = np.maximum(edge * 0.92, shadow * 0.6)
    alpha = np.maximum(alpha, ink)
    value = np.where(alpha > 0, 16 + 219 * ink / np.maximum(alpha, 1e-6), 16)  # video range: black 16, white 235
    return top, alpha, value


def paint(frame, text):
    """Draw on one I420 picture (408 x 480 bytes) in place: black edge and white letters, chroma pulled to grey."""
    top, alpha, value = overlay(text)
    h = alpha.shape[0]
    luma = frame[top:top + h]
    luma[:] = np.clip(luma * (1 - alpha) + value * alpha + 0.5, 0, 255).astype(np.uint8)
    pad = top % 2
    full = np.pad(alpha, ((pad, (h + pad) % 2), (0, 0)))
    small = (full[0::2, 0::2] + full[1::2, 0::2] + full[0::2, 1::2] + full[1::2, 1::2]) / 4
    y = top // 2
    for plane in (0, 1):
        chroma = frame[pmf.H:].reshape(2, pmf.H // 2, pmf.W // 2)[plane, y:y + small.shape[0]]
        chroma[:] = np.clip(chroma * (1 - small) + 128 * small + 0.5, 0, 255).astype(np.uint8)


def painted(movie, spans, a, b):
    frames = pmf.decode(movie, a, b).copy()
    for first, last, en in spans:
        for n in range(max(a, first), min(b, last)):
            paint(frames[n - a], en)
    return frames


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replayed(original, cached, recorded):
    """The write log of a cached movie, once the cache is exactly the original with the recorded writes applied:
    recorded is [(offset, length, hash of the original bytes, hash of the new bytes)]."""
    log, result = Log(original), bytearray(original)
    for offset, length, was, now in recorded:
        data = cached[offset:offset + length]
        if digest(original[offset:offset + length]) != was or digest(data) != now or was == now:
            raise ValueError(f"cached movie does not hold the recorded write at {offset:#x}")
        log.put(result, offset, data, "movie pictures")
    if result != cached:
        raise ValueError("cached movie has bytes no recorded write made")
    return log


def built(number, say=print, logs=None):
    """The subtitled movie, the same size as the original. logs[number] receives its write log."""
    movie, spans = archive.stored(number), shown(cues()[number])
    key = digest(movie + repr(spans).encode() + Path(__file__).read_bytes() +
                 Path(pmf.__file__).read_bytes() + FONT.read_bytes())[:20]
    path, record = CACHE / f"{number}-{key}.pmf", CACHE / f"{number}-{key}.json"
    if not (path.exists() and record.exists()):
        say(f"movie {number}: encoding")
        log = Log(movie)
        new = pmf.rebuild(movie, lambda a, b: painted(movie, spans, a, b),
                          lambda a, b: any(first < b and last > a for first, last, _ in spans), say=say, log=log)
        if bad := pmf.problems(movie, new) + missing(number, new):
            raise ValueError(f"movie {number}: {bad}")
        CACHE.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(new)
        temp.replace(path)
        record.write_text(json.dumps([(at, len(data), digest(was), digest(data)) for at, was, data, _ in log]),
                          encoding="utf-8")
    new = path.read_bytes()
    log = replayed(movie, new, json.loads(record.read_text(encoding="utf-8")))
    if logs is not None:
        logs[number] = log
    return new


def missing(number, movie, rows=None):
    """The cues whose subtitle the encoded movie does not show: its first, middle and last frame are decoded and held
    to the original picture with the cue painted on it, where the lettering lies."""
    original = archive.stored(number)
    bad, decoded = [], {}
    for first, last, en in shown(cues()[number] if rows is None else rows):
        top, alpha, _ = overlay(en)
        mask = alpha > 0.9
        for n in (first, (first + last) // 2, last - 1):
            if n not in decoded:
                decoded[n] = [pmf.decode(m, n, n + 1)[0].copy() for m in (original, movie)]
            clean, got = decoded[n]
            want = clean.copy()
            paint(want, en)
            region = [f[top:top + alpha.shape[0]].astype(np.float32)[mask] for f in (clean, got, want)]
            plain, error = (float(np.abs(f - region[2]).mean()) for f in region[:2])
            if error > SHOWN_MAX or error > plain / 4:
                bad.append(f"{number} {first / FPS:.2f}: frame {n} does not show {en!r} (off by {error:.0f} of "
                           f"{plain:.0f})")
                break
    return bad


def voiced():
    """The movies with a spoken line in movies/speech.tsv."""
    return sorted(movie for movie, rows in speech().items() if any(r[2] == "line" for r in rows))


def movies(say=print, logs=None):
    """{movie id: subtitled bytes} for every movie with cues."""
    if bad := problems():
        raise ValueError("subtitles: " + "; ".join(bad[:10]))
    return {number: built(number, say, logs) for number in cues()}


def sheet(number, out):
    movie, spans = archive.stored(number), shown(cues()[number])
    tiles = []
    for first, last, en in spans:
        middle = (first + last) // 2
        frame = painted(movie, spans, middle, middle + 1)[0]
        rgb = Image.merge("YCbCr", [
            Image.fromarray(frame[:pmf.H]),
            *(Image.fromarray(plane).resize((pmf.W, pmf.H))
              for plane in frame[pmf.H:].reshape(2, pmf.H // 2, pmf.W // 2))]).convert("RGB")
        ImageDraw.Draw(rgb).text((4, 4), f"{first / FPS:.1f}", "yellow", font=font())
        tiles.append(rgb)
    cols = 3
    board = Image.new("RGB", (pmf.W * cols, pmf.H * ((len(tiles) + cols - 1) // cols)), "purple")
    for n, tile in enumerate(tiles):
        board.paste(tile, (n % cols * pmf.W, n // cols * pmf.H))
    board.save(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["check", "sheet", "build"])
    ap.add_argument("args", nargs="*")
    args = ap.parse_args()
    if args.command == "check":
        bad = problems()
        print("\n".join(bad) or f"subtitles ok: {sum(map(len, cues().values()))} cues in {len(cues())} movies")
        return int(bool(bad))
    if args.command == "sheet":
        sheet(int(args.args[0]), args.args[1])
        return 0
    for number in map(int, args.args or cues()):
        built(number)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
