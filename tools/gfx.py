"""Redraw the Japanese text drawn as graphics, from gfx/<group>.tsv.

    python -X utf8 tools/gfx.py GROUP..  [--view]    draw gfx/out/<group>/<id>_<offset>.png from gfx/<group>.tsv; `all` = every
                                                     group (gfx/out is not in git: it holds original art)
    python -X utf8 tools/gfx.py --check              every image drawn, current, and changed only inside its rects
    python -X utf8 tools/gfx.py --boxes 5:156a40     ink bounds of the labels in a texture, to fill x,y,w,h
    python -X utf8 tools/gfx.py --colours 5:156a40@90,177,50,15   bright and dark colour per row of a label

--view also writes work/gfx/<group>_<id>_<offset>.png: original above, English below, 3x, on a mid grey.

gfx/<group>.tsv, tab-separated; `#` starts a comment:
    @image  5:156a40                  the texture (data.dat entry : hex offset) the following rows belong to
    @image  1784:127ca0  =7:3ab80     a second copy of a texture above, same rows (its original pixels must be the same)
    @style  NAME font=.. size=..     a lettering style (keys below); known to the rest of the file
    x,y,w,h  JP  EN  STYLE  [clear=..] [align=..] [valign=..]
A row clears its rect, then draws EN inside it. `|` in EN starts a new line. An empty EN only clears. EN narrower than
the rect keeps its natural width; wider EN is condensed to fit and fails below min (default 0.72).
clear   none (keep the pixels) | alpha (default: transparent) | lerp (blend each row from the pixels left and right of
        the rect) | vlerp (each column, from above and below) | #rrggbb[aa] (flat) | x,y (copy the same-size block at x,y)
align   left (default) | center | right;  valign  middle (default) | top | bottom
Style keys: font (file stem under fonts/), size (px), fill (#rrggbb or #top:#bottom, or more stops), edge (#rrggbb:width,
repeatable as edge2 outside edge), shadow (#rrggbbaa:dx,dy), shear (0.2 leans right), track (px between letters), pad (px kept free
left and right, default 1), lead (line pitch px), aa (0 = no smoothing).
Colours snap to the texture's own palette; `@image ID palette` rebuilds the palette instead, for art that needs new colours.
"""
import argparse
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import archive
import batches
import tex
from paths import ROOT

GFX = ROOT / "gfx"
OUT = GFX / "out"
SCALE = 8


def original(ref):
    entry, offset = ref.split(":")
    return tex.decode(archive.unpacked(int(entry))[int(offset, 16):])


def palette(ref):
    entry, offset = ref.split(":")
    return tex.palette(archive.unpacked(int(entry))[int(offset, 16):])


def colour(text):
    text = text.lstrip("#")
    return tuple(bytes.fromhex(text if len(text) == 8 else text + "ff"))


def parse(path):
    """[(ref, rebuild palette, [(rect, jp, en, style, options)])]"""
    images, styles = [], {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = (line + "\t\t").split("\t")  # an editor may drop the empty EN of a clear-only row
        try:
            if cells[0].startswith("@image"):
                words = line.split()
                same = [w[1:] for w in words[2:] if w[0] == "="]
                rows = next(r for ref, _, r in images if ref == same[0]) if same else []
                if same and original(words[1]).tobytes() != original(same[0]).tobytes():
                    raise ValueError("not a copy of that texture")
                images.append((words[1], "palette" in words[2:], list(rows)))
            elif cells[0].startswith("@style"):
                _, name, *keys = line.split()
                styles[name] = dict(k.split("=", 1) for k in keys)
            else:
                rect = tuple(map(int, cells[0].split(",")))
                assert len(rect) == 4, "rect is x,y,w,h"
                options = dict(k.split("=", 1) for k in " ".join(cells[4:]).split())
                images[-1][2].append((rect, cells[1], cells[2], styles[cells[3]] if len(cells) > 3 and cells[3] else {}, options))
        except (AssertionError, ValueError, KeyError, IndexError, StopIteration) as error:
            sys.exit(f"{path.name}:{number}: {error!r}: {line!r}")
    return images


def font(name, size):
    files = [p for p in (ROOT / "fonts").rglob("*.ttf") if p.stem == name]
    if len(files) != 1:
        sys.exit(f"font {name!r}: {len(files)} files under fonts/")
    return ImageFont.truetype(files[0], size)


def ink(text, style, size):
    """The line as a hi-res mask cropped sideways to its ink, full line height; baseline at a fixed row."""
    face = font(style["font"], round(size * SCALE))
    track = float(style.get("track", 0)) * SCALE
    ascent, descent = face.getmetrics()
    width = int(sum(face.getlength(c) + track for c in text)) + 8 * SCALE
    mask = Image.new("L", (width + 4 * SCALE, ascent + descent), 0)
    draw = ImageDraw.Draw(mask)
    if track:
        x = 4 * SCALE
        for n, c in enumerate(text):
            draw.text((x, 0), c, font=face, fill=255)
            x += face.getlength(text[n:n + 2]) - (face.getlength(text[n + 1]) if n + 1 < len(text) else 0) + track
    else:
        draw.text((4 * SCALE, 0), text, font=face, fill=255)
    shear = float(style.get("shear", 0))
    if shear:
        extra = int(shear * mask.height) + 1
        mask = mask.transform((mask.width + extra, mask.height), Image.AFFINE,
                              (1, shear, -shear * mask.height, 0, 1, 0), Image.BICUBIC)
    box = mask.getbbox()
    return mask.crop((box[0], 0, box[2], mask.height)) if box else mask, ascent


def gradient(stops, height, top, bottom):
    """height x 1 RGB rows, the stops spread from row top to row bottom."""
    colours = np.array([colour(s) for s in stops.split(":")], float)
    at = np.clip((np.arange(height) - top) / max(1, bottom - top), 0, 1) * (len(colours) - 1)
    low = np.minimum(at.astype(int), len(colours) - 1)
    high = np.minimum(low + 1, len(colours) - 1)
    return colours[low] + (colours[high] - colours[low]) * (at - low)[:, None]


def grow(mask, radius):
    for _ in range(round(radius * SCALE)):
        mask = mask.filter(ImageFilter.MaxFilter(3)) if _ % 2 else ImageChops.lighter(
            mask, ImageChops.lighter(ImageChops.lighter(ImageChops.offset(mask, 1, 0), ImageChops.offset(mask, -1, 0)),
                                     ImageChops.lighter(ImageChops.offset(mask, 0, 1), ImageChops.offset(mask, 0, -1))))
    return mask


def lettering(size, text, style, options, where):
    """RGBA image of the rect's size with the text in it."""
    width, height = size
    edges = [style[k].split(":") for k in ("edge", "edge2") if k in style]
    rim = sum(float(w) for _, w in edges)
    pad = float(style.get("pad", 1)) + rim
    points = float(options.get("size", style["size"]))
    rows = text.split("|")
    lead = float(options.get("lead", style.get("lead", points * 1.1))) * SCALE
    canvas = Image.new("L", (width * SCALE, height * SCALE), 0)
    face_height = font(style["font"], round(points * SCALE))
    cap = -face_height.getbbox("H", anchor="ls")[1]
    block = cap + lead * (len(rows) - 1)
    valign = options.get("valign", "middle")
    base = {"middle": (canvas.height + block) / 2 - lead * (len(rows) - 1), "top": cap + (rim + 1) * SCALE,
            "bottom": canvas.height - (rim + 1) * SCALE - lead * (len(rows) - 1)}[valign] + float(options.get("dy", 0)) * SCALE
    for n, row in enumerate(rows):
        line, ascent = ink(row, style, points)
        room = (width - 2 * pad) * SCALE
        if line.width > room:
            ratio = room / line.width
            least = float(options.get("min", style.get("min", 0.72)))
            if ratio < least:
                sys.exit(f"{where}: {row!r} needs {ratio:.2f} of its width (least {least}): shorten it or use a smaller size")
            line = line.resize((round(room), line.height), Image.LANCZOS)
        align = options.get("align", style.get("align", "left"))
        x = {"left": pad * SCALE, "center": (canvas.width - line.width) / 2, "right": canvas.width - pad * SCALE - line.width}[align]
        layer = Image.new("L", canvas.size, 0)
        layer.paste(line, (round(x), round(base + n * lead - ascent)))
        canvas = ImageChops.lighter(canvas, layer)
    result = Image.new("RGBA", size, (0, 0, 0, 0))

    def add(mask, rgb):
        nonlocal result
        small = mask.resize(size, Image.BOX)
        if style.get("aa") == "0":
            small = small.point(lambda v: 255 if v >= 110 else 0)
        rgba = np.zeros((height, width, 4), float)
        rgba[..., :3] = rgb[:, None, :3]
        rgba[..., 3] = np.asarray(small, float) * rgb[:, None, 3] / 255
        result = Image.alpha_composite(result, Image.fromarray(rgba.round().astype("uint8"), "RGBA"))

    outer = grow(canvas, rim)
    if "shadow" in style:
        tone, offset = style["shadow"].split(":")
        dx, dy = map(float, offset.split(","))
        shifted = Image.new("L", canvas.size, 0)
        shifted.paste(outer, (round(dx * SCALE), round(dy * SCALE)))
        add(shifted, gradient(tone, height, 0, 1))
    left = rim
    for tone, w in reversed(edges):
        add(grow(canvas, left), gradient(tone, height, 0, 1))
        left -= float(w)
    top = (base - cap) / SCALE
    fill = gradient(style["fill"], height, top, top + block / SCALE)
    if len(rows) > 1:  # every line gets the whole gradient
        fill = np.concatenate([gradient(style["fill"], height, top + n * lead / SCALE, (base + n * lead) / SCALE)[
            (0 if not n else round(top + n * lead / SCALE)):(height if n + 1 == len(rows) else round(top + (n + 1) * lead / SCALE))]
            for n in range(len(rows))])
    add(canvas, fill)
    return result


def cleared(pixels, rect, how):
    x, y, w, h = rect
    if how == "none":
        return
    if how == "alpha":
        pixels[y:y + h, x:x + w] = 0
    elif how in ("lerp", "vlerp"):
        view = pixels.astype(float)
        if how == "lerp":
            a = view[y:y + h, max(0, x - 1)][:, None]
            b = view[y:y + h, min(pixels.shape[1] - 1, x + w)][:, None]
            t = ((np.arange(w) + 1) / (w + 1))[None, :, None]
        else:
            a = view[max(0, y - 1), x:x + w][None]
            b = view[min(pixels.shape[0] - 1, y + h), x:x + w][None]
            t = ((np.arange(h) + 1) / (h + 1))[:, None, None]
        pixels[y:y + h, x:x + w] = (a + (b - a) * t).round()
    elif how.startswith("#"):
        pixels[y:y + h, x:x + w] = colour(how)
    else:
        sx, sy = map(int, how.split(","))
        pixels[y:y + h, x:x + w] = pixels[sy:sy + h, sx:sx + w].copy()


def snap(image, colours):
    """Nearest palette colour per pixel; colour differences count less the more transparent the pixel is."""
    pixels = np.asarray(image, float).reshape(-1, 4)
    unique, inverse = np.unique(pixels, axis=0, return_inverse=True)
    table = np.array(colours, float)
    weigh = lambda c: np.concatenate([c[:, :3] * c[:, 3:] / 255, c[:, 3:]], axis=1)  # noqa: E731
    a, b = weigh(unique), weigh(table)
    best = np.concatenate([((part[:, None] - b[None]) ** 2).sum(2).argmin(1) for part in np.array_split(a, max(1, len(a) // 2000))])
    exact = {tuple(c): i for i, c in reversed(list(enumerate(map(tuple, table))))}
    best = np.array([exact.get(tuple(c), n) for c, n in zip(unique, best)])
    return Image.fromarray(table[best][inverse.ravel()].reshape(*image.size[::-1], 4).astype("uint8"), "RGBA")


def draw(ref, rebuild, rows, where):
    image = original(ref)
    for rect, _, english, style, options in rows:
        pixels = np.array(image)
        x, y, w, h = rect
        if x + w > image.width or y + h > image.height:
            sys.exit(f"{where} {ref}: rect {rect} leaves the {image.size} texture")
        cleared(pixels, rect, options.get("clear", style.get("clear", "alpha")))
        image = Image.fromarray(pixels, "RGBA")
        if english:
            image.alpha_composite(lettering((w, h), english, style, options, f"{where} {ref} {rect}"), (x, y))
    if rebuild:
        return tex.quantize(image, len(palette(ref)))
    return snap(image, palette(ref))


def target(group, ref):
    entry, offset = ref.split(":")
    return OUT / group / f"{int(entry):05d}_{offset}.png"


def view(group, ref, image, path):
    old = original(ref)
    sheet = Image.new("RGBA", (old.width, old.height * 2 + 4), (112, 112, 128, 255))
    for n, one in enumerate((old, image)):
        sheet.alpha_composite(one, (0, n * (old.height + 4)))
    if old.width <= old.height * 1.3:  # side by side when that is the better shape
        sheet = Image.new("RGBA", (old.width * 2 + 4, old.height), (112, 112, 128, 255))
        for n, one in enumerate((old, image)):
            sheet.alpha_composite(one, (n * (old.width + 4), 0))
    path.parent.mkdir(parents=True, exist_ok=True)
    zoom = 3 if max(sheet.size) <= 520 else 2
    sheet.convert("RGB").resize((sheet.width * zoom, sheet.height * zoom), Image.NEAREST).save(path)
    print(path)


def boxes(ref):
    alpha = np.asarray(original(ref))[..., 3] > 16
    rows = np.flatnonzero(alpha.any(1))
    for band in np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1):
        y, h = band[0], len(band)
        cols = np.flatnonzero(alpha[y:y + h].any(0))
        for run in np.split(cols, np.flatnonzero(np.diff(cols) > 5) + 1):
            print(f"{run[0]},{y},{run[-1] - run[0] + 1},{h}")


def colours(spec):
    """Brightest and darkest fifth of the solid pixels per row of `ref@x,y,w,h`: stops for fill and edge."""
    ref, rect = spec.split("@")
    x, y, w, h = map(int, rect.split(","))
    for n, row in enumerate(np.asarray(original(ref)).astype(int)[y:y + h, x:x + w]):
        solid = row[row[:, 3] > 200][:, :3]
        if len(solid) > 1:
            solid = solid[solid.sum(1).argsort()]
            some = max(1, len(solid) // 5)
            print(n, *("#%02x%02x%02x" % tuple(part.mean(0).astype(int)) for part in (solid[-some:], solid[:some])))


def groups():
    return {path.stem: parse(path) for path in sorted(GFX.glob("*.tsv"))}


def redrawn():
    """{entry: {offset: image}} of every finished texture, for the build."""
    result = {}
    for group, images in groups().items():
        for ref, _, _ in images:
            entry, offset = ref.split(":")
            result.setdefault(int(entry), {})[int(offset, 16)] = Image.open(target(group, ref)).convert("RGBA")
    return result


def survey():
    """References of the graphics-text rows in docs/re/graphics.md."""
    text = (ROOT / "docs/re/graphics.md").read_text(encoding="utf-8").split("English only, leave")[0]
    return [ref for line in text.splitlines() if (m := re.match(r"\| ([0-9a-f:, ]+:[0-9a-f, :]+) \|", line))
            for ref in m[1].split(", ")]


def slivers(ref, rows):
    """x,y,w,h runs of original ink that touches a cleared label but lies outside every rect: Japanese left behind.
    Ink that goes on for more than 8 pixels is another part of the picture, not a sliver."""
    alpha = np.asarray(original(ref))[..., 3] > 0
    covered = np.zeros_like(alpha)
    for (x, y, w, h), *_ in rows:
        covered[y:y + h, x:x + w] = True
    found = np.zeros_like(alpha)
    for (x, y, w, h), _, _, style, options in rows:
        if options.get("clear", style.get("clear", "alpha")) != "alpha":
            continue
        reach = np.zeros_like(alpha)
        reach[y:y + h, x:x + w] = alpha[y:y + h, x:x + w]
        for _ in range(8):
            before = reach.copy()
            wide = np.pad(reach, 1)
            wide = sum(np.roll(wide, (dy, dx), (0, 1)) for dy in (-1, 0, 1) for dx in (-1, 0, 1))[1:-1, 1:-1] > 0
            reach |= wide & alpha & ~covered
        if (reach == before).all():
            found |= reach & ~covered
    runs = []
    for y in np.flatnonzero(found.any(1)):
        cols = np.flatnonzero(found[y])
        runs += [(int(r[0]), int(y), len(r), 1) for r in np.split(cols, np.flatnonzero(np.diff(cols) > 1) + 1)]
    return runs


def check_one(group, ref, rebuild, rows):
    path = target(group, ref)
    if not path.exists():
        return [f"{group} {ref}: not drawn"]
    bad, image = [], Image.open(path).convert("RGBA")
    if image.tobytes() != draw(ref, rebuild, rows, group).tobytes():
        bad.append(f"{group} {ref}: gfx/out is older than the tsv")
    changed = (np.asarray(image) != np.asarray(original(ref))).any(2)
    if not changed.any():  # an @image without rows, or rows that draw nothing: not a redraw
        bad.append(f"{group} {ref}: identical to the original, nothing is redrawn")
    for (x, y, w, h), *_ in rows:
        changed[y:y + h, x:x + w] = False
    if changed.any() and not rebuild:
        bad.append(f"{group} {ref}: {changed.sum()} pixels changed outside the rects")
    if left := slivers(ref, rows):
        bad.append(f"{group} {ref}: Japanese ink left beside a label (clear it with rows without English): "
                   + " ".join(",".join(map(str, run)) for run in left))
    return bad


def shared_terms():
    """A label that stands both in the art and in the menu text (or in the glossary's Menu terms) needs one English.
    docs/shared-terms.tsv lists the labels that differ on purpose."""
    glossary = (ROOT / "glossary.md").read_text(encoding="utf-8").split("## Menu terms")[1].split("\n## ")[0]
    uses = {jp: {en.strip().lower(): en.strip()} for jp, en in re.findall(r"(?<![/぀-ヿ一-鿿])([぀-ヿ一-鿿]+) ([A-Z][A-Za-z ]+)(?![/A-Za-z ])", glossary)}

    def use(jp, en):
        plain = [batches.TOKEN.sub("", text).replace("|", " ").strip("・：　 -:") for text in (jp, en)]
        if plain[1]:
            uses.setdefault(plain[0], {}).setdefault(plain[1].lower(), plain[1])

    for eid, entry in batches.index().items():
        if eid.startswith("e") and "\n" not in entry["jp"]:
            use(entry["jp"], entry["en"])
    for images in groups().values():
        for _, _, rows in images:
            for _, jp, en, *_ in rows:
                if batches.JAPANESE.search(jp):
                    use(jp, en)
    lines = (ROOT / "docs/shared-terms.tsv").read_text(encoding="utf-8").splitlines()
    meant = {jp: ens for jp, ens, _ in (line.split("\t") for line in lines if line and not line.startswith("#"))}
    differ = {jp: " | ".join(ens.values()) for jp, ens in uses.items() if len(ens) > 1}
    same = {jp for jp in differ if jp in meant and sorted(differ[jp].split(" | ")) == sorted(meant[jp].split(" | "))}
    return [f"{jp}: {differ[jp]}: one Japanese label, several Englishes" for jp in differ if jp not in same] + [
        f"docs/shared-terms.tsv: {jp} no longer differs that way" for jp in meant if jp not in same]


def check():
    jobs = [(group, *image) for group, images in groups().items() for image in images]
    done = {ref for _, ref, *_ in jobs}
    bad = [] if len(done) == len(jobs) else ["a texture is drawn twice"]
    bad += shared_terms()
    with ProcessPoolExecutor(4) as pool:
        for found in pool.map(check_one, *zip(*jobs)):
            bad += found
    bad += [f"{ref}: in docs/re/graphics.md but not redrawn" for ref in survey() if ref not in done]
    print("\n".join(bad) or f"gfx ok: {len(done)} textures")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*")
    ap.add_argument("--view", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--boxes", metavar="REF")
    ap.add_argument("--colours", metavar="REF@x,y,w,h")
    args = ap.parse_args()
    if args.boxes:
        return boxes(args.boxes)
    if args.colours:
        return colours(args.colours)
    if args.check:
        return check()
    for group in groups() if args.groups == ["all"] else args.groups:
        for ref, rebuild, rows in parse(GFX / f"{group}.tsv"):
            image = draw(ref, rebuild, rows, group)
            path = target(group, ref)
            path.parent.mkdir(parents=True, exist_ok=True)
            image.save(path)
            if args.view:
                view(group, ref, image, ROOT / f"work/gfx/{group}_{path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
