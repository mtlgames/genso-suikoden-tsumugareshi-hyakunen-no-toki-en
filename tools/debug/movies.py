"""Watch the subtitled movies in the built game: one shot at the middle of every cue.

    python -X utf8 tools/debug/movies.py [ID..] [--rom ISO] [--out work/qa/tour/movies] [--jobs 3]

Cold-boots into each movie (mode 6, movie index = data.dat id - 3051) and writes <out>/<id>/<n>.png per cue and the
sheet <out>/<id>.png. Each tile is labelled with the cue's number and start time: read its subtitle against movies/subs.tsv.
"""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import subtitles  # noqa: E402
import warp  # noqa: E402
from paths import BUILD, ROOT  # noqa: E402

RATE = 60000 / 1001  # emulator frames per second


def watch(iso, number, out):
    folder = out / str(number)
    folder.mkdir(parents=True, exist_ok=True)
    spans = subtitles.shown(subtitles.cues()[number])
    run = warp.start_psp(iso, folder)
    try:
        boot = (ROOT / "tools/routes/boot.txt").read_text(encoding="utf-8")
        cur = warp.run_route(run, 0, boot)
        cur = warp.run_route(run, cur, "6 up;60 -;6 circle;20 -")
        cur, ok = warp.wait_ram(run, cur, warp.GAMESTATE + 0x2790, 0xFFFFFFFF, 1, max_frames=300)
        if not ok:
            raise ValueError("New Game did not enter mode 1")
        cur += 200
        run.run_to(cur)
        warp.setup_warp_state(run.ws)
        warp.w8(run.ws, warp.CONFIG + 0x7D, number - 3051)
        warp.w8(run.ws, warp.SCRIPTOBJ + 0x688 + 1, number - 3051)
        warp.trigger_mode(run.ws, 6)
        for _ in range(600):
            cur += 2
            run.run_to(cur)
            if warp.r16(run.ws, warp.CONFIG + 4) >= 0x20:
                break
        else:
            raise ValueError("the movie never started")
        start, tiles = cur, []
        for n, (first, last, _) in enumerate(spans):
            run.run_to(start + round((first + last) / 2 / subtitles.FPS * RATE))
            run.shot(str((folder / f"{n:02}.png").resolve()))
            tile = Image.open(folder / f"{n:02}.png").convert("RGB")
            ImageDraw.Draw(tile).text((4, 4), f"{n} {first / subtitles.FPS:.1f}", "yellow", font=subtitles.font())
            tiles.append(tile)
    finally:
        run.close()
    cols = 3
    w, h = tiles[0].size
    sheet = Image.new("RGB", (w * cols, h * -(-len(tiles) // cols)), "purple")
    for n, tile in enumerate(tiles):
        sheet.paste(tile, (n % cols * w, n // cols * h))
    sheet.save(out / f"{number}.png")
    return f"{number}: {len(tiles)} cues shot"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", type=int, default=list(subtitles.cues()))
    ap.add_argument("--rom", type=Path, default=BUILD)
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/tour/movies")
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    with ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda n: watch(args.rom, n, args.out), args.ids or subtitles.cues()):
            print(line, flush=True)


if __name__ == "__main__":
    main()
