"""Run short measurement routes from states made on this marker image."""
import argparse
import json
import struct
import string
from threading import Timer

import warp
import msgview
from paths import ROOT
from marker import IMAGE as BUILD
from widths import pixels

OUT = ROOT / "work/qa/marker"
TOUR = OUT / "tour"


def glyphs():
    # Check the three new glyphs beside literal '@', the original fallback.
    end = "W" * 28 + "i!!"
    assert pixels(end) == 380
    return [
        string.ascii_uppercase + "\n" + string.ascii_lowercase + "\n0123456789  0123456789",
        string.punctuation[:16] + "\n" + string.punctuation[16:],
        "\n".join(["0123456789" * 3 + "01234567", "i" * 60, end]),
        "A quick brown fox  jumps!\nMix IMil 11 00 [] .?!\nThe last line.",
    ]


def measure(scene, steps, name, tour=TOUR, session=None):
    state = tour / (scene + ".ppst")
    if state.stat().st_mtime < BUILD.stat().st_mtime:
        raise ValueError("regenerate the state on this build")
    out = OUT / name
    out.mkdir(exist_ok=True, parents=True)
    run = session or warp.start_psp(BUILD, out, state=str(state))
    print(f"{name}: emulator pid {run.p.pid}", flush=True)
    timer = Timer(600, run.p.kill)
    timer.start()
    try:
        if session:
            run.ws.call("game.state.load", path=str(state), wait=True)
            run.base = run.ws.call("cpu.status")["us"]
            run.keys = None
        cur = 10
        run.run_to(cur)
        for i, step in enumerate(steps):
            if step == "long-name":
                # Use the original speaker slot from the prologue, in this run only.
                rows = json.loads((ROOT / "script/eboot_database.json").read_text("utf8"))
                slot = 0x08803F40 + rows[137]["ptr"][0]
                address = warp.r32(run.ws, slot)
                name = b"Badamhatan\0"
                if not run.ws.mem(address, len(name)).startswith(b"[3T]") or 0 in run.ws.mem(address, len(name)-1):
                    raise ValueError("expected first speaker marker")
                warp.wbytes(run.ws, address, name)
                step = "45 -"
            if step == "battle":
                base = warp.r32(run.ws, warp.SCRIPTOBJ + 0x40C) - 117100
                if run.ws.mem(base + 0x55C, 16) != struct.pack("<4I", 7, 1, 142, 1):
                    raise ValueError("expected prologue")
                # Continue the opening event with its later speech replaced by one-frame waits.
                addr = base + 44 + 83 * 16
                commands = bytearray(run.ws.mem(addr, (179-83)*16))
                for offset in range(0, len(commands), 16):
                    if struct.unpack_from("<I", commands, offset)[0] == 7:
                        struct.pack_into("<4I", commands, offset, 24, 1, 0, 0)
                warp.wbytes(run.ws, addr, commands)
                step = "130 -;6 circle;120 -"
            if step == "unlock":
                warp.setup_warp_state(run.ws)
                warp.wbytes(run.ws, warp.SCRIPTOBJ + 0x14 + 60, b"\xc0\xff\xff" + b"\xff"*13)
                warp.w32(run.ws, warp.SCRIPTOBJ + 0x104, 700)
                warp.trigger_mode(run.ws, 3)
                step = "240 -;6 circle;80 -;6 triangle;60 -"
            if step.startswith("stick="):
                x, y, frames = step[6:].split(",")
                run.ws.call("input.analog.send", x=float(x), y=float(y), stick="left")
                cur += int(frames)
                run.run_to(cur)
                run.ws.call("input.analog.send", x=0, y=0, stick="left")
                step = "10 -"
            if step == "choice":
                base = warp.r32(run.ws, warp.SCRIPTOBJ + 0x40C) - 117100  # h[7]
                if run.ws.mem(base + 0x55C, 16) != struct.pack("<4I", 7, 1, 142, 1):
                    raise ValueError((hex(base), run.ws.mem(base, 48).hex()))
                # Replay script 54's first two-answer event in place of its second line.
                warp.wbytes(run.ws, base + 0x54C, run.ws.mem(base + 0x21BC, 48))
                step = "100 -;6 circle;120 -"
            if step.startswith("text="):
                raw = step[5:].encode("cp932")
                assert len(raw) <= msgview.DLG_BUF_MAX
                warp.wbytes(run.ws, msgview.DLG_BUF, raw + b"\0")
                warp.w16(run.ws, msgview.DLG_CHAR_POS, 0xFFFF)
                step = "30 -"
            if step.startswith("write="):
                addr, raw = step[6:].split(":")
                warp.wbytes(run.ws, int(addr, 0), bytes.fromhex(raw))
                step = "3 -"
            cur = warp.run_route(run, cur, step)
            run.shot(str(out / f"step{i:02}.png"))
            if scene == "prologue_dlg" and name != "fight":
                print(i, run.ws.mem(msgview.DLG_BUF, 128).split(b"\0")[0])
            if name == "fight" and i in (12, 14, 17, 23):
                run.save_state(str(tour / f"fight{i}.ppst"))
    finally:
        timer.cancel()
        if not session:
            run.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scene")
    ap.add_argument("name")
    ap.add_argument("steps", nargs="*")
    ap.add_argument("--glyphs", action="store_true")
    args = ap.parse_args()
    if args.glyphs:
        args.steps.extend("text=" + text for text in glyphs())
    measure(args.scene, args.steps, args.name)
