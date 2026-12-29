"""Show every scene message through the game's own event interpreter: speech with its name plate, notices, prompts with
their answers.

    python -X utf8 tools/debug/viewer.py [SCENE..] [--rom ISO] [--out work/qa/tour/view] [--jobs 3]

One cold boot to the prologue's first line, saved as a state for that image; every block starts from it. The scene's
script is read from the image and put into the game's script buffer, with a command list that holds only the script's
speech (7), notice (9) and prompt (10) records (docs/re/text.md). The game formats and draws each one itself; the text
in its buffer is compared with the script's, and the frame is shot. A block is up to BLOCK records of one scene:
<out>/<scene>_<block>/ gets sheet_*.png (labelled with the message ids), log.txt (`TEXT <id>` per string shown, for
textcover.py) and done.txt. A block is skipped while done.txt holds the hash of what it shows and how.
"""
import argparse
import base64
import hashlib
import io
import json
import re
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import archive  # noqa: E402
import build  # noqa: E402
import msgview  # noqa: E402
import warp  # noqa: E402
from paths import BUILD, ROM, ROOT  # noqa: E402

SO = warp.SCRIPTOBJ
# where the script loader (0x08817478) puts each section: header word -> pointer
SECTIONS = {7: 0x40C, 8: 0x410, 9: 0x414, 2: 0x418, 3: 0x41C, 1: 0x420, 4: 0x424, 5: 0x428, 6: 0x42C}
EVENT, PC, STEP = SO + 0x8CC, SO + 0x8CE, SO + 0x8D0
BUFFER = 0x40000  # the loader refuses a larger script
EVENT_SIZE = 44
SILENT = 0xFFFF
NOTICE, SPEECH, PROMPT = 9, 7, 10
NAMES = {"@PLYER": (0, "Hero"), "@MYGROUP": (0x14, "Silver Dawn"), "@MYHOMENM": (0x28, "Lakeside Fortress")}
TYPING, READY = 0x0B, {SPEECH: 0x0C, NOTICE: 0x0C, PROMPT: 0x0E}  # steps inside a command
TEXT_AT = {SPEECH: (40, 204, 440, 264), NOTICE: (40, 85, 440, 190), PROMPT: (40, 204, 440, 264)}
INK = 20  # bright pixels per letter: 38 and more in a drawn box, 0-3 in a blank one
BLOCK = 300
ROWS, ZOOM, LABEL = 9, 2, 14
CROPS = {SPEECH: (0, 166, 480, 272), NOTICE: (0, 70, 480, 272), PROMPT: (0, 0, 480, 272)}


def scripts(iso, wanted=None):
    """{scene: unpacked entry of the image}"""
    with Path(iso).open("rb") as f:
        base = next(lba * archive.SECTOR for path, lba, _, _ in build.iso9660.listing(f) if path == build.ARCHIVE)
        table = archive.table(f, base)
        found = {int(p.stem[6:]) for p in (ROOT / "script").glob("scene_*.json")}
        return {i: archive.unpack(archive.read(f, table[i], base)) for i in sorted(wanted or found)}


def messages(blob):
    h = struct.unpack_from("<11I", blob)
    count, = struct.unpack_from("<I", blob, h[7])
    offsets = struct.unpack_from(f"<{count}I", blob, h[7] + 4)
    size, = struct.unpack_from("<I", blob, h[7] + 4 + 4 * count)
    pool = h[7] + 8 + 4 * count
    ends = (*offsets[1:], size)
    return [blob[pool + a:pool + b].split(b"\0")[0] for a, b in zip(offsets, ends)]


def answers(blob, number):
    h = struct.unpack_from("<11I", blob)
    result = []
    for n in struct.unpack_from("<4i", blob, h[3] + 32 * number):  # the last four words are not messages
        if n < 0:
            break
        result.append(n)
    return result


def records(blob):
    """[(opcode, message, argument, [answer messages])]: speech, notices, prompts, each in script order. Records that
    draw the same are shown once. Messages no command names come as speech."""
    h = struct.unpack_from("<11I", blob)
    texts, result, used = messages(blob), {}, set()
    for op, a, b, _ in struct.iter_unpack("<4I", blob[h[1]:h[2]]):
        if op not in (SPEECH, NOTICE, PROMPT):
            continue
        options = answers(blob, b) if op == PROMPT else []
        key = op, texts[a], b if op == SPEECH else 0, *(texts[n] for n in options)
        result.setdefault(key, (op, a, b, options))
        used |= {a, *options}
    for n, text in enumerate(texts):
        if n not in used:
            result.setdefault((SPEECH, text, 0), (SPEECH, n, 0, []))
    return sorted(result.values(), key=lambda r: (SPEECH, NOTICE, PROMPT).index(r[0]))


def formatted(raw):
    """What the game makes of a stored message: a doubled token is one name."""
    for token, (_, name) in NAMES.items():
        raw = raw.replace(2 * token.encode(), name.encode()).replace(token.encode(), name.encode())
    return raw


def ink(op, raw, image):
    """Bright pixels in the text area per visible letter; None without letters. A blank or half-typed box is far lower."""
    letters = sum(c.isalnum() for c in re.sub("@(\\+?.|[A-Z]{2}|[0-9]{2})", "", raw.decode("cp932", "replace")))
    r, g, b = image.crop(TEXT_AT[op]).split()
    if op == NOTICE:  # its box is see-through and narrow: only the letters are pure white, not the bright ground beside it
        bright = 5 * ImageChops.darker(ImageChops.darker(r, g), b).point(lambda v: v > 235).histogram()[1]
    else:  # the brightest channel: @21 and @23 write whole lines in a colour
        bright = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: v > 170).histogram()[1]
    return bright / letters if letters else None


class Viewer:
    def __init__(self, iso, out, state=None):
        self.run = warp.start_psp(iso, out, state=state)
        self.ws = self.run.ws
        if state:
            self.cur = 5
            self.run.run_to(self.cur)
        else:
            self.cur = msgview.boot_to_dialogue(self.run)
        for at, name in NAMES.values():
            warp.wbytes(self.ws, warp.GAMESTATE + at, name.encode().ljust(20, b"\0"))

    def step(self, frames, keys=()):
        self.run.press(set(keys))
        self.cur += frames
        self.run.run_to(self.cur)

    def load(self, blob, shown):
        """Put the script into the game's buffer with only these records as its commands, and restart the event."""
        if len(blob) > BUFFER:
            raise ValueError(f"script of {len(blob):#x} bytes: the game's buffer holds {BUFFER:#x}")
        h = struct.unpack_from("<11I", blob)
        old = warp.r32(self.ws, SO + SECTIONS[1])
        base = old - warp.r32(self.ws, old - 44 + 4)  # the commands start right after the header
        number = warp.r16(self.ws, EVENT)
        event = self.ws.mem(warp.r32(self.ws, SO + SECTIONS[2]) + EVENT_SIZE * number, EVENT_SIZE)
        stream = [(SPEECH, shown[0][1], 0, SILENT)]
        stream += [(op, a, b, SILENT if op == SPEECH else 0) for op, a, b, _ in shown]
        stream += [stream[0]] * 2
        stream = b"".join(struct.pack("<4I", *r) for r in stream)
        if len(stream) > h[2] - h[1]:
            raise ValueError("more records than the script has commands")
        blob = bytearray(blob)
        blob[h[1]:h[1] + len(stream)] = stream
        blob[h[2]:h[2] + EVENT_SIZE] = struct.pack("<I", 0) + event[4:]
        for at in range(0, len(blob), 0x8000):
            warp.wbytes(self.ws, base + at, bytes(blob[at:at + 0x8000]))
        for word, pointer in SECTIONS.items():
            warp.w32(self.ws, SO + pointer, base + h[word])
        warp.wbytes(self.ws, EVENT, bytes(4))  # event 0, command 0
        self.open = None

    def frame(self):
        uri = self.ws.call("gpu.buffer.screenshot")["uri"]
        return Image.open(io.BytesIO(base64.b64decode(uri.split(",")[1]))).convert("RGB")

    def show(self, number, record):
        """Go on to command `number` (from 1); returns the text in the game's buffer and the frame."""
        op, _, _, options = record
        if op == self.open == SPEECH:  # the window is open: go straight to the next line, no closing and opening
            warp.wbytes(self.ws, PC, struct.pack("<HBB", number, 0, 0))
            self.step(2)
        self.open = op
        for tries in range(150):
            pc, step = warp.r16(self.ws, PC), self.ws.mem(STEP + (op == NOTICE), 1)[0]
            if pc == number and step == READY[op]:
                break
            if pc not in (number - 1, number):  # the answer to the last prompt led somewhere else
                warp.wbytes(self.ws, EVENT, struct.pack("<HHBB", 0, number, 0, 0))
            if pc == number and step == TYPING or tries % 9 == 0 and pc == number - 1:
                self.step(2, ["circle"])  # show the whole text at once; go on to the next command
            self.step(2)
        else:
            raise RuntimeError(f"command {number} {record} stopped at {pc}, step {step:#x}")
        text = self.ws.mem(msgview.DLG_BUF, 332).split(b"\0")[0]
        before = -1
        for wait in range(40 if op == NOTICE else 6):  # the text is drawn some frames after the step changes
            self.step(2)
            image = self.frame()
            drawn = ink(op, text, image)
            if drawn is None:  # only marks ("!?", "......"): too little ink to tell, so give it the full time
                if wait >= 5:
                    break
            elif drawn >= INK and (op != NOTICE or drawn == before):  # a notice types its letters out
                break
            before = drawn
        if op == PROMPT:  # take the first answer, then go on here whatever it leads to
            self.step(3, ["circle"])
            for _ in range(40):
                self.step(3)
                if warp.r16(self.ws, PC) != number:
                    break
            warp.wbytes(self.ws, EVENT, struct.pack("<HHBB", 0, number + 1, 0, 0))
        return text, image

    def close(self):
        self.run.close()


def sheets(out, shown):
    """Two columns of labelled crops, speech apart from the taller notices and prompts."""
    for stale in out.glob("sheet_*.png"):
        stale.unlink()
    for op in CROPS:
        tiles = [(label, image.crop(CROPS[op])) for kind, label, image in shown if kind == op]
        rows = ROWS if op == SPEECH else 5 if op == NOTICE else 4
        for n in range(0, len(tiles), 2 * rows):
            part = tiles[n:n + 2 * rows]
            w, h = part[0][1].size
            sheet = Image.new("RGB", (2 * w * ZOOM + 8, -(-len(part) // 2) * (h * ZOOM + LABEL)), "purple")
            draw = ImageDraw.Draw(sheet)
            for i, (label, tile) in enumerate(part):
                x, y = i % 2 * (w * ZOOM + 8), i // 2 * (h * ZOOM + LABEL)
                draw.text((x + 4, y + 1), label, "yellow")
                sheet.paste(tile.resize((w * ZOOM, h * ZOOM), Image.NEAREST), (x, y + LABEL))
            sheet.save(out / f"sheet_{ {SPEECH: 'speech', NOTICE: 'notice', PROMPT: 'prompt'}[op]}_{n // (2 * rows):02}.png")


def show_block(iso, state, folder, sid, blob, part, stamp):
    folder.mkdir(parents=True, exist_ok=True)
    texts = messages(blob)
    same = {}  # an id whose stored text equals one shown here is shown too
    for n, raw in enumerate(texts):
        same.setdefault(raw, []).append(f"s{sid}_{n:04d}")
    began, problems, log, shown = time.time(), [], [], []
    view = Viewer(iso, folder, state)
    try:
        view.load(blob, part)
        for number, record in enumerate(part, 1):
            op, message, _, options = record
            text, image = view.show(number, record)
            ids = [f"s{sid}_{n:04d}" for n in (message, *options)]
            if text != formatted(texts[message]):
                problems.append(f"{ids[0]}: the game has {text.decode('cp932', 'replace')!r}")
            drawn = ink(op, texts[message], image)
            if drawn is not None and drawn < INK:
                problems.append(f"{ids[0]}: only {drawn:.1f} bright pixels a letter drawn")
            log += [f"TEXT {i}" for n in (message, *options) for i in same[texts[n]]]
            shown.append((op, " ".join(ids), image))
    finally:
        view.close()
    sheets(folder, shown)
    (folder / "log.txt").write_text("\n".join(log) + "\n", encoding="utf-8", newline="\n")
    if not problems:
        (folder / "done.txt").write_text(stamp, encoding="utf-8")
    return problems, f"{folder.name}: {len(part)} records, {time.time() - began:.0f} s"


def blocks(iso, out, scenes=None):
    """[(folder, scene id, script, records, hash of what the block shows and how)] of an image"""
    how = hashlib.sha1(str(iso == ROM).encode())
    for path in (Path(__file__), *(ROOT / "tools" / f"{m}.py" for m in ("latin", "insert", "popups"))):  # font, drawing
        how.update(path.read_bytes())
    rows = json.loads((ROOT / "script/eboot_database.json").read_text(encoding="utf-8"))
    how.update(repr([r["en"] for r in rows if r["box"] == "name" or r["offset"] < rows[300]["offset"]]).encode())
    result = []
    for sid, blob in scripts(iso, scenes).items():
        shown, texts = records(blob), messages(blob)
        for n in range(0, len(shown), BLOCK):
            part, stamp = shown[n:n + BLOCK], how.copy()
            stamp.update(repr([(r, [texts[i] for i in (r[1], *r[3])]) for r in part]).encode())
            result.append((out / f"{sid}_{n // BLOCK:02}", sid, blob, part, stamp.hexdigest()))
    return result


def current(folder, stamp):
    done = folder / "done.txt"
    return done.exists() and done.read_text() == stamp


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenes", nargs="*", type=int)
    ap.add_argument("--rom", type=Path, default=BUILD)
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/tour/view")
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    state = args.out / "prologue.ppst"
    if not state.exists() or state.stat().st_mtime < args.rom.stat().st_mtime:
        view = Viewer(args.rom, args.out / "_boot")
        view.run.save_state(str(state))
        view.close()
    jobs = [(args.rom, state, folder, *rest) for folder, *rest in blocks(args.rom, args.out, args.scenes)
            if not current(folder, rest[-1])]
    failed = 0
    with ThreadPoolExecutor(args.jobs) as pool:
        for future in [pool.submit(show_block, *job) for job in jobs]:
            try:
                problems, line = future.result()
            except Exception as error:  # one lost emulator must not stop the other blocks; it is run again next time
                problems, line = [repr(error)], "block failed"
            print(line, *problems[:10], sep="\n  ", flush=True)
            failed += bool(problems)
    print(f"{len(jobs)} blocks shown, {failed} with problems")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
