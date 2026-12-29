"""Menu windows whose size is in code, resized for English (seen in the production tours of tools/debug/screens.py).

The list of products opens over the workshop's own list and ends where the description panel begins (x 219), so it can
only grow to the left. Its rows and frame are tiled from sprites and take any width.
"""
import struct

from writes import Log

RAM = 0x08803F40  # RAM address of ELF offset 0
PATCHES = {  # RAM address: (original instruction, new one, what it does)
    0x088FA528: (0x34050073, 0x34050049, "the product list starts at x 73, not 115"),
    0x088FA518: (0x34040068, 0x34040092, "the product list is 146 wide, not 104"),
}


def patch(elf, log=None):
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    for address, (old, new, _) in PATCHES.items():
        at = address - RAM
        if struct.unpack_from("<I", elf, at)[0] != old:
            raise ValueError(f"unexpected instruction at {address:#x}")
        log.put(result, at, struct.pack("<I", new), "popup")
    return bytes(result)
