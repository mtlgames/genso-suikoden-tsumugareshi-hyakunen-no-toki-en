"""From a savestate, stop at reads (or writes) of a RAM address and print the code and registers.

    python -X utf8 tools/debug/breakread.py work/states/X.ppst --find テキスト            # RAM addresses of a string
    python -X utf8 tools/debug/breakread.py work/states/X.ppst --addr 0x08c00000 [--hits 4] [--write] [--press circle]
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from paths import ROM  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import psp  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("state")
    ap.add_argument("--find")
    ap.add_argument("--addr", type=lambda s: int(s, 0))
    ap.add_argument("--hits", type=int, default=4)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--press", default="")
    args = ap.parse_args()
    run = psp.Run(psp.find_emu(None), str(ROM), tempfile.mkdtemp(), state=args.state)
    try:
        run.run_to(10)
        ws = run.ws
        if args.find:
            want = args.find.encode("cp932")
            for base in range(0x08800000, 0x0A000000, 0x100000):
                data = ws.mem(base, 0x100000)
                at = data.find(want)
                while at >= 0:
                    print(hex(base + at))
                    at = data.find(want, at + 1)
            return
        ws.call("memory.breakpoint.add", address=args.addr, size=2, read=not args.write, write=args.write,
                enabled=True, log=False)
        if args.press:
            run.press({args.press})
        seen = set()
        for _ in range(400):
            ws._send(1, json.dumps({"event": "cpu.resume"}).encode())   # no reply of its own
            try:
                ws.wait("cpu.stepping")
            except TimeoutError:
                print("no more hits")
                break
            regs = ws.call("cpu.getAllRegs")["categories"][0]
            r = dict(zip(regs["registerNames"], regs["uintValues"]))
            pc = r["pc"]
            if pc in seen:
                continue
            seen.add(pc)
            print(f"--- pc={pc:#x} ra={r['ra']:#x}")
            print(" ".join(f"{k}={v:x}" for k, v in r.items() if k[0] in "avts" and v))
            for line in ws.call("memory.disasm", address=pc - 0x30, count=20)["lines"]:
                print(f"  {line['address']:08x}  {line['name']} {line['params']}")
            if len(seen) >= args.hits:
                break
    finally:
        run.close()


if __name__ == "__main__":
    main()
