"""Menu code changed for English (seen in the tours of tools/debug/screens.py).

PATCHES: the list of products opens over the workshop's own list and ends where the description panel begins (x 219), so
it can only grow to the left. Its rows and frame are tiled from sprites and take any width.

MEASURE: twelve places centre a string with the width that 0x0893D77C(text, size) gives. It counted two thirds of the
size for every single-byte letter, so English stood too far left ("Available Items" left its button). It now asks the
game's own measuring function, 0x0896FF20(-, text, columns, size, &width, &height), which adds up the letters' advances;
255 columns is its no-wrap mode. The call is relative to the program counter, as a new absolute one would need a
relocation entry.

CENTRED: 22 more places (name plates, prize and battle lines, battle pop-ups) take strlen and count half the size for
every byte. They call the measure instead, at an entry that sets the size, and their sum keeps only its halving. The
words that hold a relocation stay where they are.
"""
import struct

from writes import Log

RAM = 0x08803F40  # RAM address of ELF offset 0
PATCHES = {  # RAM address: (original instruction, new one, what it does)
    0x088FA528: (0x34050073, 0x34050049, "the product list starts at x 73, not 115"),
    0x088FA518: (0x34040068, 0x34040092, "the product list is 146 wide, not 104"),
    0x088EC8A8: (0x24A60001, 0x24A60002, "the epilogue types two letters a step, so 240 in the time it gives a page"),
    0x088EC8AC: (0x28A50078, 0x28A500F0, "the page's end moves from letter 120 to 240: the last page stopped there"),
    0x08816B8C: (0x34040075, 0x34040077, "the middle of the name plate is x 119; kanji had room on their right"),
}
MEASURE, EXACT = 0x0893D77C, 0x0896FF20
OLD_START = (0x00804825,0x81280000, 0x340B0000)  # the first instructions of the estimate
FAR = EXACT - (MEASURE + 0x24)  # from the return address of the bal
CODE = (
    0x27BDFFF0,  # addiu sp, sp, -16
    0xAFBF000C,  # sw ra, 12(sp)
    0xAFA00000,  # sw zero, 0(sp)
    0x00A03821,  # move a3, a1        size
    0x00802821,  # move a1, a0        text
    0x340600FF,  # li a2, 255         columns
    0x3C190000 | FAR >> 16,  # lui t9, FAR
    0x04110001,  # bal the addu
    0x37390000 | FAR & 0xFFFF,  # ori t9, t9, FAR
    0x033FC821,  # addu t9, t9, ra
    0x03A04021,  # move t0, sp        &width
    0x0320F809,  # jalr t9
    0x00004821,  # move t1, zero      no height
    0x97A20000,  # lhu v0, 0(sp)
    0x8FBF000C,  # lw ra, 12(sp)
    0x03E00008,  # jr ra
    0x27BD0010,  # addiu sp, sp, 16
    0x1000FFEE,  # b MEASURE          size 14
    0x3405000E,  # li a1, 14
    0x1000FFEC,  # b MEASURE          size 16
    0x34050010,  # li a1, 16
)
ENTRY = {14: MEASURE + 4 * 17, 16: MEASURE + 4 * 19}
LOAD = 0x08804000  # jump targets are stored relative to the load address
STRLEN = 0x0893FE18
SHIFT = {0x000220C0: 0x00022000, 0x00022100: 0x00022040}  # sll a0, v0, 3 -> 0 (7/2 a byte); 4 -> 1 (14/4, 14/2, 16/4)
SUBTRACT = 0x00822023  # subu a0, a0, v0: dropped
CENTRED = {  # address of jal strlen: (size, word of the sll, words of the subu)
    0x0880FBA8: (14, 2, (3,)), 0x0880FE6C: (14, 2, (3,)), 0x0880FF0C: (14, 4, (6,)),
    0x08840D58: (14, 2, (3,)), 0x08852A74: (14, 2, (3,)), 0x08852BC4: (14, 2, (3,)), 0x08853090: (14, 2, (3,)),
    0x0881E8B8: (14, 4, (6, 8)), 0x0881E914: (14, 2, (3, 5)), 0x0881E974: (14, 2, (3, 5)),
    0x08829A50: (14, 2, (3, 4)), 0x0884074C: (14, 2, (3, 4)), 0x088482A4: (14, 2, (3, 4)), 0x08848794: (14, 2, (3, 4)),
    0x08848CA8: (14, 2, (3, 4)), 0x0884E47C: (14, 2, (3, 4)), 0x0884FAF0: (14, 2, (3, 4)), 0x08850998: (14, 2, (3, 4)),
    0x088520D8: (14, 2, (3, 4)),
    0x0881659C: (16, 2, ()), 0x08816B68: (16, 2, ()), 0x088EDF64: (16, 6, ()),
}


def jal(target):
    return 0x0C000000 | (target - LOAD) >> 2


def patch(elf, log=None):
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    for address, (old, new, _) in PATCHES.items():
        at = address - RAM
        if struct.unpack_from("<I", elf, at)[0] != old:
            raise ValueError(f"unexpected instruction at {address:#x}")
        log.put(result, at, struct.pack("<I", new), "popup")
    if struct.unpack_from("<3I", elf, MEASURE - RAM) != OLD_START:
        raise ValueError(f"unexpected instructions at {MEASURE:#x}")
    log.put(result, MEASURE - RAM, struct.pack(f"<{len(CODE)}I", *CODE), "text measure")
    for site, (size, shift, subtractions) in CENTRED.items():
        for word, new in ((0, jal(ENTRY[size])), (shift, None), *((k, 0) for k in subtractions)):
            at = site - RAM + 4 * word
            old = struct.unpack_from("<I", elf, at)[0]
            if old != jal(STRLEN) if not word else old not in SHIFT if new is None else old != SUBTRACT:
                raise ValueError(f"unexpected instruction at {site + 4 * word:#x}")
            log.put(result, at, struct.pack("<I", SHIFT[old] if new is None else new), "centred text")
    return bytes(result)
