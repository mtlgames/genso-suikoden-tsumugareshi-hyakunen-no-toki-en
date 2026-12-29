"""Build from the checked original ISO, without relying on work/iso.

    python -X utf8 tools/build.py [--identity] [--smoke]

The default build currently has no edits. --identity always bypasses edits and
checks both the archive and the entire image against the original.
"""
import argparse
import hashlib
import mmap
import subprocess
import sys
import tempfile
from pathlib import Path

import archive
import check_rom
from paths import BUILD, ROM, ROOT
from skill import SCRIPTS

sys.path.append(SCRIPTS)
import iso9660  # noqa: E402

ARCHIVE = "/PSP_GAME/USRDIR/data.dat"


def compare(original, rebuilt, size, label):
    """Compare from the streams' current positions through the end of rebuilt."""
    offset = 0
    while offset < size:
        n = min(size - offset, 1024 * 1024)
        block = rebuilt.read(n)
        if len(block) != n or block != original.read(n):
            raise ValueError(f"{label} differs in block starting at {offset:#x}")
        offset += n
    if rebuilt.read(1):
        raise ValueError(f"{label} grew beyond {size} bytes")
    print(f"{label}: {size:,} bytes identical", flush=True)


def build(destination=BUILD, *, identity=False, changes=None):
    check_rom.check()
    if identity and changes:
        raise ValueError("identity builds cannot include edits")
    destination = Path(destination)
    if destination.exists() and destination.samefile(ROM):
        raise ValueError("refusing to overwrite the original dump")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        image = Path(tmp) / destination.name
        # Map the rebuilt file for iso9660.patch instead of holding 842 MB in RAM.
        with tempfile.TemporaryFile(dir=tmp) as data:
            with ROM.open("rb") as disc:
                lba, size = next((lba, n) for path, lba, n, _ in iso9660.listing(disc) if path == ARCHIVE)
                base = lba * archive.SECTOR
                archive.rebuild(disc, data, changes, base)
                if identity:
                    disc.seek(base)
                    compare(disc, data, size, ARCHIVE)
            with mmap.mmap(data.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
                iso9660.patch(ROM, image, {ARCHIVE: mapped})
        if identity:
            with ROM.open("rb") as original, image.open("rb") as rebuilt:
                compare(original, rebuilt, ROM.stat().st_size, "ISO")
        with image.open("rb") as f:
            digest = hashlib.file_digest(f, "sha1").hexdigest()
        image.replace(destination)
    print(f"{destination}  SHA-1 {digest}", flush=True)
    return digest


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--identity", action="store_true", help="rebuild without edits and compare every byte")
    ap.add_argument("--smoke", action="store_true", help="cold boot the result in PPSSPP")
    args = ap.parse_args()
    build(identity=args.identity)
    if args.smoke:
        return subprocess.run([sys.executable, "-X", "utf8", "tools/smoke.py"], cwd=ROOT).returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
