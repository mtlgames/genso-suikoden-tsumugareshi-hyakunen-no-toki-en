"""The game's screens as a player meets them, on the English build and, with the same steps, on the original.

    python -X utf8 tools/debug/screens.py [NAME,..] [--jp] [--rom ISO] [--states DIR] [--out DIR] [--jobs 3]

TOURS: name -> (scene state, steps). A step is a route (`emu.py` syntax) or a function below; one picture is taken after
each step, and <out>/<name>.png is the sheet of a tour, its pictures at 960 px, numbered. --jp runs the original with
the states of work/states and writes to work/qa/tour_jp/screens, so every sheet has its twin. A sheet is skipped while
<out>/<name>.txt holds the hash of its steps and image.
"""
import argparse
import hashlib
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import warp  # noqa: E402
from menus import last_words  # noqa: E402
from menutour import FIGHT, NEXT_PAGE, ROOM, ending, roster  # noqa: E402
from paths import BUILD, ROM, ROOT  # noqa: E402

CHARS, EACH = warp.GAMESTATE + 0x804, 0x6C  # tools/debug/save_layout.md


def stock(screen):
    """Every weapon, piece of armour and item, at the largest counts, all the money and every production recipe."""
    ws = screen.ws
    recipes = warp.r32(ws, warp.GAMESTATE + 0x27D4)
    kinds = ws.mem(0x089B7ED8, 108 * 104)[0x10::104]
    for k in range(18):  # without its kind a workshop reads a null record (0x088F9BB8), on the original too
        warp.w16(ws, recipes + k * 0x12, kinds.index(k))
        warp.wbytes(ws, recipes + k * 0x12 + 6, struct.pack("<6H", *[99] * 6))  # its products; 0 = not known yet
    warp.w32(ws, warp.GAMESTATE + 0x1014, 9999999)
    warp.wbytes(ws, warp.GAMESTATE + 0x1018, struct.pack("<198I", *range(198)))
    warp.wbytes(ws, warp.GAMESTATE + 0x6C, struct.pack("<IIH", 0xFFFFFFC0, 0xFFFFFFFF, 3))
    warp.wbytes(ws, warp.GAMESTATE + 0x1E28, struct.pack("<60H", *[999] * 60))


def crowd(screen):
    """All 18 fighters in the party at level 99, friends with each other."""
    ws = screen.ws
    pattern = bytearray(ws.mem(CHARS + EACH, EACH))  # Myra's, which the new game filled in
    pattern[0x3A:0x3A + 36] = struct.pack("<18H", *[10000] * 18)
    pattern[0x64:0x68] = struct.pack("<I", 99)
    for k in range(18):
        struct.pack_into("<H", pattern, 0, k)
        warp.wbytes(ws, CHARS + k * EACH, pattern)
    for k, place in enumerate((0x10, 0x09, 0x00, 0x08, 0x01, 0x11)):
        warp.wbytes(ws, warp.GAMESTATE + 0xF9C + k * 8, struct.pack("<HHI", k, 0x4001, place))
    roster(screen)


def taught(screen):
    """Every tutorial counts as read: no page in front of the screens, all of them in the rulebook."""
    warp.wbytes(screen.ws, 0x08A6C2E8, b"\xff" * 8)


def flags(screen, *spans):
    """Set story flags (numbers: save.py)."""
    at = warp.SCRIPTOBJ + 0x14
    bits = int.from_bytes(screen.ws.mem(at, 0xE0), "little")
    for first, last in spans:
        bits |= (1 << last + 1) - (1 << first)
    warp.wbytes(screen.ws, at, bits.to_bytes(0xE0, "little"))


def evening(screen):
    """The kitchen is open while FLG_MORNING (1) is off, the Era Tree while it is on (events 166 and 167 of script 15)."""
    at = warp.SCRIPTOBJ + 0x14
    warp.wbytes(screen.ws, at, bytes([screen.ws.mem(at, 1)[0] & ~2]))


def new_places(screen):
    """The world map announces every place whose flag it finds newly set."""
    flags(screen, (440, 485))


def rich(screen):
    """All members, skills and places, everything in stock."""
    crowd(screen)
    stock(screen)
    taught(screen)
    flags(screen, (500, 607), (822, 893))


def fortress(screen):
    """The fortress with every facility open, its list on screen."""
    warp.setup_warp_state(screen.ws)
    rich(screen)
    flags(screen, (5, 5), (17, 17), (486, 499))
    warp.w32(screen.ws, warp.SCRIPTOBJ + 0x104, 700)
    warp.trigger_mode(screen.ws, 3)
    screen.route("320 -;6 triangle;60 -")


def long_names(screen):
    """Twelve of the widest letter in each name the player types."""
    for at in (0, 0x14, 0x28):
        warp.wbytes(screen.ws, warp.GAMESTATE + at, b"W" * 12 + b"\0")


def menu(number, *steps):
    """A tour of one entry of the main menu, with everything unlocked."""
    return "world_map", [rich, ";".join(["6 start;60 -"] + [DOWN] * number + [OK]), *steps]


def facility(number, *steps, list_entry=None):
    """A tour of one entry of the fortress list; a hub's own list has list_entry chosen in it."""
    way = [DOWN] * number + ([ROOM] if list_entry is None else ["6 circle;60 -"] + [DOWN] * list_entry + ["6 circle;120 -"])
    return "name_entry", [fortress, ";".join(way), *steps]


OK, BACK, DOWN, RIGHT = "6 circle;60 -", "6 cross;60 -", "6 down;30 -", "6 right;60 -"
NEXT_TAB, TRIANGLE, SQUARE = "6 rtrigger;60 -", "6 triangle;60 -", "6 square;60 -"
YES = "6 up;25 -;6 circle;100 -"  # a prompt opens on No
TOURS = {
    "status": menu(0, OK, RIGHT, RIGHT, NEXT_TAB, NEXT_TAB, NEXT_TAB, NEXT_TAB, NEXT_TAB),
    "skills": menu(0, OK + ";" + RIGHT, *[NEXT_TAB] * 5),
    "equip": menu(1, OK, OK, DOWN, BACK + ";" + DOWN, OK, BACK + ";" + DOWN, OK, BACK + ";" + DOWN, OK),
    "party": menu(2, OK, DOWN, OK, TRIANGLE, RIGHT, OK, "6 start;60 -"),
    "unite": menu(2, DOWN + ";" + OK, OK, DOWN, OK, OK, DOWN, OK, OK),
    "items": menu(3, OK, *[NEXT_TAB] * 9),
    "materials": menu(3, DOWN + ";" + DOWN, OK, DOWN, NEXT_TAB, NEXT_TAB),
    "consumables": menu(3, DOWN, OK, DOWN, OK, SQUARE, OK),
    "journal": menu(4),
    "system": menu(5, DOWN, DOWN, DOWN, DOWN, OK, DOWN, DOWN, DOWN, DOWN, DOWN, DOWN),
    "rulebook": menu(5, ";".join([DOWN] * 5) + ";" + OK, OK, DOWN, DOWN, BACK, DOWN, DOWN, DOWN, DOWN, DOWN),
    "long_names": ("world_map", [rich, long_names, "6 start;60 -", OK, OK, RIGHT, RIGHT]),
    "new_places": ("world_map", [new_places, "240 -", *["6 circle;200 -"] * 11]),
    "world": ("world_map", [new_places, TRIANGLE + ";" + "6 circle;200 -;" * 24 + "60 -", TRIANGLE, RIGHT, RIGHT, OK]),
    "headquarters": ("name_entry", [fortress]),
    "tablet": facility(1, roster, NEXT_PAGE, NEXT_PAGE, RIGHT, RIGHT, BACK, *[DOWN + ";" + DOWN + ";" + DOWN] * 11),
    "music": facility(1, DOWN, OK, DOWN, OK, NEXT_TAB),
    "movies": facility(1, DOWN + ";" + DOWN, OK, DOWN, OK),
    "trade": facility(2, "6 circle;300 -", NEXT_PAGE, NEXT_PAGE, NEXT_TAB, NEXT_PAGE, NEXT_PAGE, NEXT_PAGE),
    "dungeon": facility(3, ";".join(["6 circle;100 -"] * 12), OK, RIGHT, OK, "6 up;30 -;6 circle;200 -", NEXT_PAGE, NEXT_PAGE),
    "dungeon_lists": facility(3, ";".join(["6 circle;100 -"] * 12 + [DOWN]), OK, NEXT_TAB, BACK + ";" + DOWN, OK,
                              NEXT_TAB, BACK + ";" + DOWN, OK),
    "hunting": facility(4, NEXT_PAGE, NEXT_TAB, OK, "6 start;60 -", "6 cross;60 -", OK, NEXT_PAGE, NEXT_PAGE),
    "kitchen": ("name_entry", [fortress, evening, ";".join([DOWN] * 5) + ";6 circle;120 -", *[RIGHT] * 11, OK, DOWN, DOWN,
                               ";".join([DOWN] * 2) + ";" + OK, OK, BACK + ";" + BACK, OK, OK, YES, NEXT_PAGE, NEXT_PAGE,
                               NEXT_PAGE]),
    "era_tree": facility(6, NEXT_PAGE, OK, OK, "60 up;30 -;6 circle;60 -", OK, OK),
    **{f"smith_{n}": facility(7, OK, OK, DOWN, NEXT_TAB, NEXT_TAB, OK, list_entry=n) for n in range(3)},
    **{f"make_{n}": facility(8, OK, OK, OK, DOWN, ";".join([DOWN] * 5), OK, "6 up;25 -;6 circle;100 -",
                             DOWN + ";" + OK + ";" + ";".join([DOWN] * 3) + ";" + OK + ";6 up;25 -;6 circle;100 -",
                             list_entry=n) for n in range(4)},
    "shop": ("shop_item", [OK, OK, OK, TRIANGLE, YES, BACK, DOWN, OK, NEXT_TAB, OK, OK, TRIANGLE, YES]),
    "armory": ("shop_weapon", [stock, OK, NEXT_TAB, NEXT_TAB, OK, OK, TRIANGLE, YES, BACK, DOWN, OK, NEXT_TAB, OK, OK, TRIANGLE, YES]),
    "fight": ("prologue_dlg", [*FIGHT, *["6 circle;60 -"] * 8]),
    "win": ("battle_result", ["60 -"]),
    "credits": ("credits", [ending, "200 -", "300 -", "600 -", "600 -", "600 -"]),
}


UNSEEN = [rich, stock, crowd, roster, long_names, new_places, evening]  # steps that change no picture


class Screen:
    """An emulator at a scene state, with what the step functions use of menus.Host."""

    def __init__(self, iso, out, state):
        self.run = warp.start_psp(iso, out, state=str(state))
        self.ws, self.cur = self.run.ws, 5
        self.ws.s.settimeout(180)
        self.run.run_to(5)

    def route(self, text):
        for part in filter(None, text.split(";")):
            frames, keys = part.split()
            for left in range(int(frames), 0, -20):
                self.cur = warp.run_route(self.run, self.cur, f"{min(left, 20)} {keys}")


def film(name, iso, states, out):
    """The pictures of one tour; the emulator is started again when it goes away (menutour.patient)."""
    scene, steps = TOURS[name]
    for left in (2, 1, 0):
        screen, pictures = Screen(iso, out / "_run" / name, states / f"{scene}.ppst"), []
        try:
            for n, step in enumerate(steps):
                screen.route(step) if isinstance(step, str) else step(screen)
                if step in UNSEEN:
                    continue
                path = Path(screen.run.shot(f"{n:02}.png") or out / "_run" / name / f"{n:02}.png")
                pictures.append(Image.open(path).convert("RGB"))
            return pictures
        except OSError as error:
            time.sleep(1)
            print(f"{name}: emulator lost at frame {screen.cur}, {last_words(out / '_run' / name)}; "
                  f"{left} tries left", flush=True)
            if not left:
                raise
        finally:
            screen.run.close()


def sheet(pictures, path, cols=2, zoom=2):
    w, h, head = 480 * zoom, 272 * zoom, 12
    page = Image.new("RGB", (cols * (w + 4), -(-len(pictures) // cols) * (h + head)), "purple")
    draw = ImageDraw.Draw(page)
    for n, picture in enumerate(pictures):
        x, y = n % cols * (w + 4), n // cols * (h + head)
        draw.text((x + 2, y), str(n), "yellow")
        page.paste(picture.resize((w, h), Image.NEAREST), (x, y + head))
    page.save(path)


def stamp(name, iso):
    scene, steps = TOURS[name]
    seen = hashlib.sha1(repr((scene, [s if isinstance(s, str) else s.__name__ for s in steps])).encode())
    seen.update(hashlib.file_digest(open(iso, "rb"), "sha1").digest() if iso not in HASHES else HASHES[iso])
    return seen.hexdigest()


HASHES = {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="?")
    ap.add_argument("--jp", action="store_true")
    ap.add_argument("--rom", type=Path)
    ap.add_argument("--states", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    iso = (args.rom or (ROM if args.jp else BUILD)).resolve()
    states = (args.states or ROOT / ("work/states" if args.jp else "work/qa/en")).resolve()
    out = (args.out or ROOT / ("work/qa/tour_jp/screens" if args.jp else "work/qa/tour/screens")).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with open(iso, "rb") as f:
        HASHES[iso] = hashlib.file_digest(f, "sha1").digest()
    names = args.names.split(",") if args.names else list(TOURS)
    todo = [n for n in names if not (out / f"{n}.png").exists() or not (out / f"{n}.txt").exists()
            or (out / f"{n}.txt").read_text() != stamp(n, iso)]
    failed = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for name, job in {n: pool.submit(film, n, iso, states, out) for n in todo}.items():
            try:
                sheet(job.result(), out / f"{name}.png")
                (out / f"{name}.txt").write_text(stamp(name, iso), encoding="utf-8")
                print(f"{name}: ok", flush=True)
            except Exception as error:  # the other tours go on; this one is run again next time
                failed += 1
                print(f"{name}: {error!r}", flush=True)
    print(f"{len(todo)} tours filmed, {failed} failed")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
