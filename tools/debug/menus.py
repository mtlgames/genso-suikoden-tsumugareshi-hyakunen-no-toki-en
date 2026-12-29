"""Menu strings on their own screens: which ones a screen draws, and every other string of a group drawn in its place.

    python -X utf8 tools/debug/menus.py explore SCENE ["ROUTE" ..] [--shot]   strings drawn after each route step

The game asks for a numbered string (0x0896ECE4) and draws it again on every frame, so a screen changes with the pointer
table. Two small stubs in the unused volatile-memory block note which numbers are asked for and which pointers are drawn.
Scene states come from `warp.py regen .. --out work/qa/en` on the same image.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import batches  # noqa: E402
import warp  # noqa: E402
from paths import BUILD, ROOT  # noqa: E402

RAM = 0x08803F40  # RAM address of ELF offset 0
STATES = ROOT / "work/qa/en"
GETTER, DRAWER = 0x0896ECE4, 0x0894EA94
TABLE, COUNT = 0x2585D0, 0x101A  # ELF offset of the numbered strings' pointers
AREA = 0x08700000  # volatile memory (0x08400000-0x08800000), which this game never locks
MAP, NEXT, RING, RING_SIZE, TEXTS = AREA + 0x1000, AREA + 0x3000, AREA + 0x4000, 0x4000, AREA + 0x10000


def last_words(folder):
    """The bad access a crashed game's log ends with, and the code that made it; none when the emulator itself went."""
    log = (folder / "ppsspp.log").read_text(encoding="utf-8", errors="replace").splitlines()
    at = [n for n, line in enumerate(log) if "SIGSEGV" in line or "Bad memory access" in line]
    return " | ".join(line[:120] for line in log[at[0]:at[0] + 5]) if at else f"no crash in the log, last: {log[-1][:160]}"


def jump(address):
    return 0x08000000 | address >> 2 & 0x03FFFFFF


ASKED = [  # at GETTER; a1 = string number
    0x30A91FFF,  # andi t1, a1, 0x1fff
    0x3C010870,  # lui at, 0x870
    0x00290821,  # addu at, at, t1
    0x340A0001,  # li t2, 1
    0xA02A1000,  # sb t2, 0x1000(at)
    0x340A0000,  # li t2, 0            (the getter's first instruction)
    jump(GETTER + 8),
    0x34090000,  # li t1, 0            (its second)
]
DRAWN = [  # at DRAWER; a1 = text
    0x3C010870,  # lui at, 0x870
    0x8C383000,  # lw t8, 0x3000(at)
    0x27190004,  # addiu t9, t8, 4
    0x33393FFC,  # andi t9, t9, 0x3ffc
    0xAC393000,  # sw t9, 0x3000(at)
    0x0038C021,  # addu t8, at, t8
    0xAF054000,  # sw a1, 0x4000(t8)
    0x27BDFFD0,  # addiu sp, sp, -0x30 (the drawer's first instruction)
    jump(DRAWER + 8),
    0xAFB00008,  # sw s0, 8(sp)        (its second)
]


def rows():
    """{id: row with its box group} of every EXE string a player can see."""
    index, result = batches.index(), {}
    for path in sorted((ROOT / "script").glob("eboot_*.json")):
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["status"] == "todo":
                result[row["id"]] = row | {"group": index[row["id"]]["box"]}
    return result


class Host:
    """One emulator on one image; `load` goes to a scene state, everything else works on what is on screen."""

    def __init__(self, out, iso=BUILD, states=STATES):
        self.run = warp.start_psp(iso, out)
        self.ws, self.states, self.rows = self.run.ws, Path(states), rows()
        self.by_number = {(p - TABLE) // 4: i for i, r in self.rows.items() for p in r["ptr"]
                          if TABLE <= p < TABLE + 4 * COUNT}
        self.swapped = {}

    def load(self, state):
        path = Path(state)
        path = path if path.is_absolute() else self.states / f"{state}.ppst"
        self.ws.call("game.state.load", path=str(path), wait=True)
        self.run.base = self.ws.call("cpu.status")["us"]
        self.run.keys = None
        self.cur = 5
        self.run.run_to(self.cur)
        self.swapped = {}
        if any(self.ws.mem(AREA, 0x40)):
            raise RuntimeError("volatile memory is in use")
        for at, code, hook in ((AREA, ASKED, GETTER), (AREA + 0x100, DRAWN, DRAWER)):
            warp.wbytes(self.ws, at, struct.pack(f"<{len(code)}I", *code))
            warp.w32(self.ws, hook, jump(at))
        # the hooks' delay slots: `li t1, 0` is harmless, the drawer's `sw s0, 8(sp)` must not run before its stack frame
        warp.w32(self.ws, DRAWER + 4, 0)
        self.number_table = struct.unpack(f"<{COUNT}I", self.ws.mem(RAM + TABLE, 4 * COUNT))
        self.pointers = {}
        for i, row in self.rows.items():
            for p in row["ptr"]:
                self.pointers.setdefault(warp.r32(self.ws, RAM + p) if not TABLE <= p < TABLE + 4 * COUNT
                                         else self.number_table[(p - TABLE) // 4], i)

    def route(self, text):
        self.cur = warp.run_route(self.run, self.cur, text)

    def drawn(self, frames=3):
        """[id] of the EXE strings on screen: asked for by number, or drawn from their own pointer."""
        warp.wbytes(self.ws, MAP, bytes(0x2000))
        warp.wbytes(self.ws, RING, bytes(RING_SIZE))
        warp.w32(self.ws, NEXT, 0)
        self.route(f"{frames} -")
        asked = [self.by_number.get(n) for n, hit in enumerate(self.ws.mem(MAP, COUNT)) if hit]
        ring = struct.unpack(f"<{RING_SIZE // 4}I", self.ws.mem(RING, RING_SIZE))
        direct = [self.pointers.get(p) for p in ring if p]
        return [i for i in dict.fromkeys(asked + direct) if i]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["explore"])
    ap.add_argument("scene")
    ap.add_argument("route", nargs="*")
    ap.add_argument("--shot", action="store_true")
    args = ap.parse_args()
    out = ROOT / "work/qa/_menus" / args.scene
    host = Host(out)
    try:
        host.load(args.scene)
        for n, step in enumerate(["5 -", *args.route]):
            host.route(step)
            groups = {}
            for i in host.drawn():
                groups.setdefault(host.rows[i]["group"], []).append(i)
            print(f"## step {n}: {step}")
            for group, ids in groups.items():
                print(f"  {group} {len(ids)}:", ", ".join(f"{i} {host.rows[i]['en'][:24]!r}" for i in ids[:12]))
            if args.shot:
                host.run.shot(f"step{n:02}.png")
    finally:
        host.run.close()


if __name__ == "__main__":
    main()
