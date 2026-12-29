"""A space before the letter that tells several enemies of one kind apart in the battle log: "Soldier Boar A".

The log's text builder (0x08856AB8) copies the name to a 256-byte buffer at sp, measures it and stores 'A' + number and a
NUL behind it: right in Japanese, "Soldier BoarA" in English. The six calls that measure it go to a helper that also
stores a space and counts it. The helper sits in the ASCII key page no tab of the name entry opens.
"""
import struct

from writes import Log

SEGMENT = 0xC0  # file offset of address 0 of the first segment
HELPER, FREE_END = 0x1A35A0, 0x1A35F0
CALLS = (0x52CAC, 0x52D28, 0x52E00, 0x53178, 0x5333C, 0x53698)
MEASURE = 0x0C000000 | (0x893FE18 - 0x8804000) >> 2  # jal strlen, as stored; its relocation adds the load address
CODE = (  # a0 = name; returns its length + 1
    0x2402FFFF,  # addiu v0, zero, -1
    0x90860000,  # lbu a2, 0(a0)
    0x24420001,  # addiu v0, v0, 1
    0x14C0FFFD,  # bnez a2, the lbu
    0x24840001,  # addiu a0, a0, 1
    0x03A23021,  # addu a2, sp, v0
    0x34070020,  # li a3, ' '
    0xA0C70000,  # sb a3, 0(a2)
    0x03E00008,  # jr ra
    0x24420001,  # addiu v0, v0, 1
)


def patch(elf, log=None):
    log = Log(elf) if log is None else log
    result = bytearray(elf)
    if not elf[HELPER - 4:FREE_END].isascii() or elf[HELPER - 5:HELPER] != b"!?ABC":
        raise ValueError("the unused key page moved")
    log.put(result, HELPER, struct.pack(f"<{len(CODE)}I", *CODE), "enemy letter helper")
    for at in CALLS:
        if struct.unpack_from("<I", elf, at)[0] != MEASURE:
            raise ValueError(f"unexpected call at {at:#x}")
        log.put(result, at, struct.pack("<I", 0x0C000000 | (HELPER - SEGMENT) >> 2), "enemy letter call")
    return bytes(result)
