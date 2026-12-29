"""Every redrawn texture as a picture for the visual review, and its original as the twin.

    python -X utf8 tools/debug/labels.py    work/qa/tour/labels/<entry>_<offset>_<part>.png, work/qa/tour_jp/labels/ too

The tours of screens.py show the labels where the game draws them. These sheets are the check of each word against its
Japanese, also for the few labels no tour reaches. They hold the build's textures: `gfx.py --check` compares both.
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.append(str(Path(__file__).resolve().parents[1]))
import gfx  # noqa: E402
from paths import ROOT  # noqa: E402

GREY, ZOOM, MOST = (150, 150, 150, 255), 4, 288


def cuts(size, spans):
    """Where to divide a side of a texture: pieces of at most MOST pixels, cut between the labels (spans)."""
    edges = [0]
    while size - edges[-1] > MOST:
        free = [at for at in range(edges[-1] + 40, edges[-1] + MOST + 1) if not any(a < at < b for a, b in spans)]
        edges.append(free[-1] if free else edges[-1] + MOST)
    return list(zip(edges, edges[1:] + [size]))


def sheets(picture, rects, folder, name):
    picture = picture.convert("RGBA")
    page = Image.new("RGBA", picture.size, GREY)
    page.alpha_composite(picture)
    if name[:3] in ("816", "817"):  # one screenshot
        parts = [(0, 0, *page.size)]
    else:
        parts = [(x, y, right, bottom) for y, bottom in cuts(page.height, [(r[1], r[1] + r[3]) for r in rects])
                 for x, right in cuts(page.width, [(r[0], r[0] + r[2]) for r in rects])]
    for n, box in enumerate(parts, 1):
        part = page.crop(box).convert("RGB")
        part.resize((part.width * ZOOM, part.height * ZOOM), Image.NEAREST).save(folder / f"{name}_{n}.png")
    return len(parts)


def main():
    count = 0
    for folder in ("tour", "tour_jp"):
        (ROOT / "work/qa" / folder / "labels").mkdir(parents=True, exist_ok=True)
        for old in (ROOT / "work/qa" / folder / "labels").glob("*.png"):
            old.unlink()
    for group, images in gfx.groups().items():
        for ref, _, rows in images:
            rects, name = [row[0] for row in rows], ref.replace(":", "_")
            count += sheets(Image.open(gfx.target(group, ref)), rects, ROOT / "work/qa/tour/labels", name)
            sheets(gfx.original(ref), rects, ROOT / "work/qa/tour_jp/labels", name)
    print(f"{count} sheets")


if __name__ == "__main__":
    main()
