"""Dump PSP user RAM and VRAM from a savestate (boots headless, loads the state, reads over the debugger).

    python -X utf8 tools/debug/ramdump.py work/states/X.ppst --out work/re/X [--frames 30]
"""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from paths import ROM  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import psp  # noqa: E402

RAM = (0x08800000, 0x01800000)     # PSP user memory
VRAM = (0x04000000, 0x00200000)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("state")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--frames", type=int, default=30)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    run = psp.Run(psp.find_emu(None), str(ROM), str(args.out), state=args.state)
    try:
        run.run_to(args.frames)
        run.shot("shot.png")
        for name, (base, size) in (("ram", RAM), ("vram", VRAM)):
            data = b"".join(run.ws.mem(base + at, min(0x100000, size - at)) for at in range(0, size, 0x100000))
            (args.out / f"{name}.bin").write_bytes(data)
    finally:
        run.close()


if __name__ == "__main__":
    main()
