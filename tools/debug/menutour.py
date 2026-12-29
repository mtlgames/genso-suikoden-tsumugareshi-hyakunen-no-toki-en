"""Every menu, database and system string of the program, drawn by the game on a screen that shows its kind of text.

    python -X utf8 tools/debug/menutour.py [HOST,..] [--rom ISO] [--states DIR] [--out DIR] [--jobs 3]

A host is a real screen (HOSTS). The strings it shows are found with menus.Host, then the pointers of those of one box
group are pointed at the group's other strings, a screenful at a time. `%s` and `%d` are filled with the longest name
and the largest number. <out>/<host>/ gets native.png, sheet_<group>_*.png (labelled with ids), log.txt (`TEXT <id>`
for textcover.py) and done.txt; a host is skipped while done.txt holds the hash of what it shows and how.
States: `warp.py regen tools/debug/scenes.tsv --out work/qa/en` on the same image.
"""
import argparse
import base64
import hashlib
import io
import re
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import warp  # noqa: E402
import widths  # noqa: E402
from menus import COUNT, RAM, STATES, TABLE, TEXTS, Host, last_words, rows  # noqa: E402
from paths import BUILD, ROM, ROOT  # noqa: E402


class Stage(Host):
    def load(self, state):
        self.ws.s.settimeout(180)  # a long step on a busy machine
        super().load(state)
        self.others = {p: warp.r32(self.ws, RAM + p) for row in self.rows.values() for p in row["ptr"]
                       if not TABLE <= p < TABLE + 4 * COUNT}

    def route(self, text):
        """Long waits in parts, so each answer comes well within the socket's time."""
        for part in filter(None, text.split(";")):
            frames, keys = part.split()
            for left in range(int(frames), 0, -20):
                super().route(f"{min(left, 20)} {keys}")

    def words(self, i):
        """The string's text in RAM."""
        row = self.rows[i]
        p = row["ptr"][0]
        at = self.number_table[(p - TABLE) // 4] if TABLE <= p < TABLE + 4 * COUNT else warp.r32(self.ws, RAM + p)
        return self.ws.mem(at, 0x400).split(b"\0")[0]

    def swap(self, pairs):
        """{id on screen: text}: point every pointer of that string at the text."""
        at = TEXTS
        for i, text in pairs.items():
            if b"%" in self.words(i):  # the screen runs this string through sprintf
                text = text.replace(b"%", b"%%")
            warp.wbytes(self.ws, at, text + b"\0")
            for p in self.rows[i]["ptr"]:
                warp.w32(self.ws, RAM + p, at)
            at += len(text) + 8 & ~3

    def restore(self):
        self.ws.call("memory.write", address=RAM + TABLE, base64=base64.b64encode(
            struct.pack(f"<{COUNT}I", *self.number_table)).decode())
        for p, word in self.others.items():
            warp.w32(self.ws, RAM + p, word)

    def frame(self):
        uri = self.ws.call("gpu.buffer.screenshot")["uri"]
        return Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).convert("RGB")


# ---- ways to screens that need more than buttons
def unlock(host):
    """Headquarters with every facility open."""
    warp.setup_warp_state(host.ws)
    warp.wbytes(host.ws, warp.SCRIPTOBJ + 0x14 + 60, b"\xc0\xff\xff" + b"\xff" * 13)
    warp.w32(host.ws, warp.SCRIPTOBJ + 0x104, 700)
    warp.trigger_mode(host.ws, 3)
    host.route("240 -;6 circle;80 -;6 triangle;60 -")


def battle(host):
    """The prologue's first fight: its event goes on with the talk replaced by one-frame waits."""
    at = warp.r32(host.ws, warp.SCRIPTOBJ + 0x420) + 83 * 16
    if host.ws.mem(at, 16) != struct.pack("<4I", 7, 1, 142, 1):
        raise ValueError("expected the prologue")
    commands = bytearray(host.ws.mem(at, (179 - 83) * 16))
    for offset in range(0, len(commands), 16):
        if struct.unpack_from("<I", commands, offset)[0] == 7:
            struct.pack_into("<4I", commands, offset, 24, 1, 0, 0)
    warp.wbytes(host.ws, at, commands)
    host.route("130 -;6 circle;120 -")


def roster(host):
    warp.wbytes(host.ws, 0x08A6C4F6, bytes.fromhex("8200f8" + "ff" * 32))


def ending(host):
    """All 108 joined and the names given; the last epilogue page, then the staff roll."""
    warp.wbytes(host.ws, 0x08A69C44, bytes.fromhex("ffffffffffffffffffffffffff0f0000"))
    for at, name in ((0, b"Hero"), (0x14, b"Silver Dawn"), (0x28, b"Lakeside Fortress")):
        warp.wbytes(host.ws, warp.GAMESTATE + at, name.ljust(20, b"\0"))
    host.route("80 -")
    warp.wbytes(host.ws, 0x08A69BD4, b"\x6a")


EPILOGUE = 0x08AEBB7C  # its state: +4 phase, +0x14 frames to wait before anything goes on


def hold(host):
    """Nothing on the epilogue or the staff roll moves for the next 255 frames."""
    warp.wbytes(host.ws, warp.r32(host.ws, EPILOGUE) + 0x14, b"\xff")


def written(host):
    """Until the last page has all its letters; it stays."""
    for _ in range(100):
        host.route("10 -")
        if warp.r32(host.ws, warp.r32(host.ws, EPILOGUE) + 4) & 0xFFFF == 20:
            return hold(host)
    raise ValueError("the last epilogue page never ended")


ROOM = "6 circle;60 -;6 up;25 -;6 circle;120 -"
NEXT_PAGE = "6 circle;120 -"
FIGHT = [battle] + ["250 -"] * 6 + ["6 circle;100 -"] * 6  # the first turn's command list
# name: (scene state, steps, groups whose strings are all shown there)
HOSTS = {
    "items": ("menu_items", [], ["item", "item_info", "button"]),
    "skills": ("menu_status", ["6 right;60 -"], ["skill_info", "stat"]),
    "friends": ("menu_status", ["6 right;60 -"] * 2, ["name"]),
    "places": ("world_map", [], ["place"]),
    "journal": ("menu_adventure", [], ["objective"]),
    "main": ("menu_main", [], ["label", "job", "star", "number", "total", "year"]),
    "system": ("menu_system", [], ["guide"]),
    "facilities": ("home_facilities", ["6 down;40 -;6 circle;150 -;6 cross;60 -;6 cross;200 -;6 triangle;90 -"], ["facility"]),
    "answers": ("home_facilities", ["6 circle;90 -"], ["answer"]),
    "message": ("clear_data", [], ["prompt", "save"]),
    "hunt": ("name_entry", [unlock, "6 down;30 -;" * 4 + ROOM, NEXT_PAGE, NEXT_PAGE], ["mission", "enemy", "record", "heading"]),
    "rulebook": ("menu_rulebook", [], ["chapter", "topic", "article"]),
    "shop": ("shop_item", [], ["shop"]),
    "music": ("home_facilities", ["6 down;30 -;" + ROOM, NEXT_PAGE, NEXT_PAGE], ["track"]),
    "tablet": ("home_facilities", [roster, "6 down;30 -;" + ROOM + ";" + NEXT_PAGE, NEXT_PAGE, NEXT_PAGE], ["bio", "legacy"]),
    "plates": ("prologue_dlg", [], ["plate"]),
    "log": ("prologue_dlg", [*FIGHT, *["6 circle;40 -"] * 4], ["battle"]),
    "commands": ("prologue_dlg", FIGHT, ["command"]),
    "bar": ("prologue_dlg", [*FIGHT, "6 down;30 -;6 circle;60 -"], ["skill_bar"]),
    "ending": ("credits", [ending, written], ["ending"]),
    "staff": ("credits", [ending, written, "255 -", "1000 -", hold], ["credits"]),
}
BORROWED = {"job": "label", "star": "label", "number": "label", "total": "label", "year": "label", "save": "prompt"}
# a screen laid out for the strings it opened with: the way out and in again after each change
REOPEN = {"objective": "6 cross;60 -;6 circle;80 -", "facility": "6 circle;150 -;6 cross;200 -;6 triangle;90 -"}
HELD = ("ending", "credits")  # screens that would go on by themselves
LASTS = {"battle": 25}  # pictures before the game closes the box; then the way there again
MAIN, TARGETS, SKILL = (0, 145, 145, 250), (260, 80, 480, 230), (200, 60, 480, 250)
CROPS = {  # what one picture on a sheet shows of the screen
    "item": (0, 70, 244, 236), "item_info": (250, 150, 470, 236), "button": (230, 250, 480, 272),
    "skill_info": SKILL, "stat": SKILL, "skill_bar": (0, 0, 480, 40), "name": (0, 70, 180, 122), "place": (120, 0, 440, 84), "objective": (0, 20, 250, 172),
    **{group: MAIN for group in ("label", "job", "star", "number", "total", "year")},
    "guide": (0, 22, 480, 48), "facility": (0, 40, 220, 145), "prompt": (0, 70, 480, 195), "mission": (0, 74, 270, 100),
    "enemy": TARGETS, "record": TARGETS, "heading": TARGETS, "chapter": (0, 20, 170, 80), "topic": (0, 20, 480, 80),
    "article": (175, 20, 480, 250), "shop": (0, 130, 230, 175), "track": (0, 20, 400, 148), "bio": (230, 50, 480, 260),
    "legacy": (230, 210, 480, 260), "plate": (0, 160, 240, 200), "battle": (0, 180, 480, 215),
    "command": (290, 60, 480, 180)}
ZOOM, LINE, WIDTH, HEIGHT = 2, 11, 1928, 1900


def sample(text, group, longest):
    """The longest thing each conversion can stand for."""
    first = iter([longest["enemy"] + b" A", longest["command"]] if group == "battle" else [longest["item"]] * 9)
    return re.sub(rb"%(\d*)([ds%])", lambda m: b"%" if m[2] == b"%" else next(first) if m[2] == b"s"
                  else {b"02": b"59", b"3": b"999"}.get(m[1], b"9999"), text)


def paste(out, group, shown):
    """Labelled sheets of the part of the screen that shows the group."""
    box = CROPS.get(group, (0, 0, 480, 272))
    w, h = (box[2] - box[0]) * ZOOM, (box[3] - box[1]) * ZOOM
    per = max(1, w // 48)  # ids on a label line
    head = LINE * max(-(-len(ids) // per) for ids, _ in shown) + 2
    cols = max(1, WIDTH // (w + 8))
    count = cols * max(1, HEIGHT // (h + head))
    for n in range(0, len(shown), count):
        page = shown[n:n + count]
        sheet = Image.new("RGB", (cols * (w + 8), -(-len(page) // cols) * (h + head)), "purple")
        draw = ImageDraw.Draw(sheet)
        for k, (ids, image) in enumerate(page):
            x, y = k % cols * (w + 8), k // cols * (h + head)
            for line in range(0, len(ids), per):
                draw.text((x + 2, y + line // per * LINE), " ".join(ids[line:line + per]), "yellow")
            sheet.paste(image.crop(box).resize((w, h), Image.NEAREST), (x, y + head))
        sheet.save(out / f"sheet_{group}_{n // count:02}.png")


class Lost(Exception):
    pass


def patient(name, *args):
    """In the prologue's battle the emulator goes away now and then, at no fixed frame, on the original game too (cause
    unknown): start again, twice at most, and say so."""
    for left in (2, 1, 0):
        try:
            return tour(name, *args)
        except Lost as error:
            print(f"{name}: {error}; {left} tries left", flush=True)
            if not left:
                raise


def tour(name, iso, states, root):
    """Every string of a host's groups in place of the ones its screen shows."""
    scene, steps, groups = HOSTS[name]
    out = root / name
    for stale in out.glob("sheet_*.png"):
        stale.unlink()
    host, log, problems = Stage(out, iso, states), [], []
    try:
        host.load(scene)
        for step in steps:
            host.route(step) if isinstance(step, str) else step(host)
        native = host.drawn()
        host.frame().save(out / "native.png")
        texts = {i: host.words(i) for i in host.rows}
        longest = {g: max((t for i, t in texts.items() if host.rows[i]["group"] == g and b"%" not in t),
                          key=lambda t: widths.pixels(t.decode("cp932"))) for g in ("enemy", "command", "item")}
        log += native
        for group in groups:
            slots = [i for i in native if host.rows[i]["group"] == BORROWED.get(group, group)]
            if group == "credits":
                slots = slots[2:-2]  # the rows that enter and leave are cut by the edge of the screen
            wanted = [i for i, row in host.rows.items() if row["group"] == group]
            if not slots:
                problems.append(f"{name}: no {group} string on the screen")
                continue
            shown = []
            host.swap(dict.fromkeys(slots, b" "))
            host.route("10 -")
            blank = host.frame().crop(CROPS.get(group, (0, 0, 480, 272)))
            for n in range(0, len(wanted), len(slots)):
                part = wanted[n:n + len(slots)]
                if len(shown) % LASTS.get(group, 9999) == 0 and shown:
                    host.load(scene)
                    for step in steps:
                        host.route(step) if isinstance(step, str) else step(host)
                if group in HELD:
                    hold(host)
                # the picture comes some frames after the swap; from a blank screen a late one shows nothing and is
                # reported, never the strings of the label before
                host.swap(dict.fromkeys(slots, b" "))
                host.route("6 -")
                host.swap(dict(zip(slots, [sample(texts[i], group, longest) for i in part] + [b" "] * len(slots))))
                host.route(REOPEN.get(group, "8 -"))
                shown.append((part, host.frame()))
                seen = shown[-1][1].crop(CROPS.get(group, (0, 0, 480, 272)))
                if group == "battle":  # the scene behind it moves: count the letters' white
                    r, g, b = seen.split()
                    change = ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: 255 * (v > 235))
                else:
                    change = ImageChops.difference(blank, seen)
                if sum(change.convert("L").point(lambda v: v > 24).histogram()[1:2]) < 8:
                    problems.append(f"{name}: {group} {part} changes nothing on the screen")
                    continue
                log += part
            host.restore()
            paste(out, group, shown)
    except OSError as error:
        time.sleep(1)
        raise Lost(f"emulator lost at frame {host.cur}, {last_words(out)}: {error!r}") from error
    finally:
        host.run.close()
    (out / "log.txt").write_text("".join(f"TEXT {i}\n" for i in dict.fromkeys(log)), encoding="utf-8", newline="\n")
    return problems


def stamp(name, iso):
    """What a host's pictures depend on."""
    seen = hashlib.sha1(repr((name, str(iso == ROM), HOSTS[name][0], HOSTS[name][2])).encode())
    for path in ("tools/debug/menutour.py", "tools/debug/menus.py",
                 *(f"tools/{m}.py" for m in ("latin", "insert", "layout", "names", "foes", "popups", "sprites"))):
        seen.update((ROOT / path).read_bytes())
    seen.update(repr([(i, r["en"]) for i, r in rows().items()
                      if r["group"] in (*HOSTS[name][2], "enemy", "command", "item")]).encode())
    return seen.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hosts", nargs="?", help="comma-separated (default all)")
    ap.add_argument("--rom", type=Path, default=BUILD)
    ap.add_argument("--states", type=Path, default=STATES)
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/tour/menus")
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    names = args.hosts.split(",") if args.hosts else list(HOSTS)
    todo = [n for n in names if not (args.out / n / "done.txt").exists()
            or (args.out / n / "done.txt").read_text() != stamp(n, args.rom)]
    failed = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        jobs = {n: pool.submit(patient, n, args.rom.resolve(), args.states.resolve(), args.out) for n in todo}
        for name, job in jobs.items():
            try:
                problems = job.result()
            except Exception as error:  # the other hosts go on; this one is run again next time
                problems = [f"{name}: {error!r}"]
            print(f"{name}: {'ok' if not problems else ''}", *problems, sep="\n  " if problems else "", flush=True)
            if problems:
                failed += 1
            else:
                (args.out / name / "done.txt").write_text(stamp(name, args.rom), encoding="utf-8")
    print(f"{len(todo)} hosts shown, {failed} with problems")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
