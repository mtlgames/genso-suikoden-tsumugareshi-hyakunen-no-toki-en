"""The English name keyboard and the limits of the buffers the English is loaded into."""
import string
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import audit  # noqa: E402
import extract  # noqa: E402
import foes  # noqa: E402
import insert  # noqa: E402
import names  # noqa: E402
import popups  # noqa: E402


def test_keyboard_pages():
    typed = set()
    for at, rows in names.PAGES.items():
        cells = names.keys(rows)
        assert len(cells) == len(extract.ELF.read_bytes()[at:].split(b"\0")[0]) == 170
        assert not any(cells[1::2])
        typed |= set(cells[::2].decode("ascii"))
    assert typed >= set(string.ascii_letters + string.digits + " ")


def test_only_the_checked_instructions_change():
    elf = extract.ELF.read_bytes()
    built = names.patch(elf, b" Fortress")
    changed = {i for i, (a, b) in enumerate(zip(elf, built)) if a != b}
    assert all(any(a <= i < b for a, b in audit.FIXED) for i in changed)
    with pytest.raises(ValueError):
        names.patch(built, b" Fortress")
    for suffix in (b"Fortress", b" Stronghold"):  # joined to the name; 21 bytes with the longest name
        with pytest.raises(ValueError):
            names.patch(elf, suffix)


def test_enemy_letters_get_a_space_only_through_the_checked_words():
    elf = extract.ELF.read_bytes()
    built = foes.patch(elf)
    changed = {i for i, (a, b) in enumerate(zip(elf, built)) if a != b}
    assert changed and all(any(a <= i < b for a, b in audit.FIXED) for i in changed)
    # no numbered string or other pointer leads into the helper's bytes
    words = struct.unpack(f"<{len(elf) // 4}I", elf[:len(elf) // 4 * 4])
    inside = range(foes.HELPER - foes.SEGMENT, foes.FREE_END - foes.SEGMENT)
    assert not [w for w in words if w in inside]
    with pytest.raises(ValueError):
        foes.patch(built)


def test_the_product_list_grows_to_the_left_and_keeps_its_right_edge():
    elf = extract.ELF.read_bytes()
    built = popups.patch(elf)
    changed = {i for i, (a, b) in enumerate(zip(elf, built)) if a != b}
    assert changed and all(any(a <= i < b for a, b in audit.FIXED) for i in changed)
    x, w = (popups.PATCHES[a] for a in (0x088FA528, 0x088FA518))
    assert (x[0] & 0xFFFF) + (w[0] & 0xFFFF) == (x[1] & 0xFFFF) + (w[1] & 0xFFFF)
    with pytest.raises(ValueError):
        popups.patch(built)


def test_a_script_past_the_game_s_buffer_drops_its_debug_names():
    blob = struct.pack("<11I", 1, *([44] * 7), 56, 56 + 3000, 56 + 3400) + bytes(12 + 3400)
    fits = insert.replace_scene(blob, [b"x" * 1000])
    assert struct.unpack_from("<11I", fits)[10] == len(fits) == 44 + 1012 + 3400
    big = insert.replace_scene(blob, [b"x" * (insert.SCRIPT_MAX - 1000)])
    h = struct.unpack_from("<11I", big)
    assert h[10] == len(big) == h[8] + 16 <= insert.SCRIPT_MAX
    with pytest.raises(ValueError):
        insert.replace_scene(blob, [b"x" * insert.SCRIPT_MAX])
