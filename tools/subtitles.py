"""English subtitles burned into the voiced movies (movies/subs.tsv) and re-encoded into the same packs (pmf.py).

    python -X utf8 tools/subtitles.py check                 cues fit their box, can be read, do not overlap
    python -X utf8 tools/subtitles.py sheet ID OUT.png      the middle frame of every cue of a movie, with its subtitle
    python -X utf8 tools/subtitles.py build [ID..]          re-encode (kept in work/movies/cache by content)

movies/subs.tsv: movie id, start, end (seconds), speaker, Japanese as heard, English. The video starts with the
audio. A cue's text is wrapped to at most two lines; `|` forces the break.
"""
import argparse
import hashlib
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import archive
import batches
import pmf
from paths import ROOT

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


def speech(path=None):
    """{movie: [(start, end, kind, heard or reason)]} of movies/speech.tsv."""
    result = {}
    for line in (path or SPEECH).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            movie, start, end, kind, note = line.split("\t")
            if kind not in ("line", "skip") or not note:
                raise ValueError(f"speech.tsv: {line!r}")
            result.setdefault(int(movie), []).append((float(start), float(end), kind, note))
    return result


def coverage(cue_map, inventory):
    """The cues against the voices: nothing spoken is missing, and no cue is early, late or over silence."""
    bad = []
    for movie in sorted(set(cue_map) | set(inventory)):
        rows, voices = cue_map.get(movie, []), inventory.get(movie, [])
        lines_ = [v for v in voices if v[2] == "line"]
        covered = {n: [] for n in range(len(rows))}
        for start, end, _, heard in lines_:
            hit = [n for n, row in enumerate(rows) if row[0] - SLACK <= start and end <= row[1] + SLACK]
            if hit:
                covered[hit[0]].append((start, end))
            else:
                bad.append(f"{movie} {start:.2f}: no subtitle for the voice {heard}")
        for n, (start, end, *_) in enumerate(rows):
            if not covered[n]:
                bad.append(f"{movie} {start:.2f}: a subtitle with no voice in movies/speech.tsv")
                continue
            first, last = covered[n][0][0], max(e for _, e in covered[n])
            if start < first - SLACK or start > first + SLACK or end > last + SLACK:
                bad.append(f"{movie} {start:.2f}: cue {start:.2f}-{end:.2f}, voice {first:.2f}-{last:.2f}")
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


def built(number, say=print):
    """The subtitled movie, the same size as the original."""
    movie, spans = archive.stored(number), shown(cues()[number])
    key =hashlib.sha256(movie + repr(spans).encode() + Path(__file__).read_bytes() +
                         Path(pmf.__file__).read_bytes() + FONT.read_bytes()).hexdigest()[:20]
    path = CACHE / f"{number}-{key}.pmf"
    if not path.exists():
        say(f"movie {number}: encoding")
        new = pmf.rebuild(movie, lambda a, b: painted(movie, spans, a, b),
                          lambda a, b: any(first < b and last > a for first, last, _ in spans), say=say)
        if bad := pmf.problems(movie, new):
            raise ValueError(f"movie {number}: {bad}")
        CACHE.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(new)
        temp.replace(path)
    return path.read_bytes()


def movies(say=print):
    """{movie id: subtitled bytes} for every movie with cues."""
    if bad := problems():
        raise ValueError("subtitles: " + "; ".join(bad[:10]))
    return {number: built(number, say) for number in cues()}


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
