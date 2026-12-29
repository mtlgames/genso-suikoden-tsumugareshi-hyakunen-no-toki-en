"""Independent regressions for marker relocation and text metrics."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import extract
import archive
import build
import insert
import marker
import widths

pytestmark = pytest.mark.skipif(not extract.ELF.is_file() or not build.ROM.is_file(),
                                reason="needs original disc and ELF")


def test_grown_archive_preserves_suffix(tmp_path, monkeypatch):
    source = tmp_path / "input.iso"
    image = tmp_path / "expanded.iso"
    sector = archive.SECTOR
    source.write_bytes(bytes(20*sector) + b"A"*sector + b"G"*sector + b"I"*sector)
    def listing(f):
        f.seek(2048)
        return [(build.ARCHIVE, 20, sector, 512), (build.INSTALL, 22, sector, 600)]
    monkeypatch.setattr(build.iso9660, "listing", listing)
    build.insert_archive(source, image, b"B" * (2*sector), {})
    result = image.read_bytes()
    assert len(result) == 24 * sector
    assert result[20*sector:] == b"B"*(2*sector) + b"G"*sector + b"I"*sector
    assert result[522:530] == build.iso9660.both(2*sector)
    assert result[602:610] == build.iso9660.both(23)
    assert result[16*sector+80:16*sector+88] == build.iso9660.both(24)


def test_script_growth_and_empty_strings():
    blob = struct.pack("<11I", 1, *([44]*7), 56, 60, 64) + bytes(12) + b"trailer!"
    strings = [b"abc", b"", b"d\nline", b"longer than a sector" * 200]
    result = insert.replace_scene(blob, strings)
    h = struct.unpack_from("<11I", result)
    assert h[10] == len(result)
    assert result[h[8]:] == b"trailer!"
    assert h[9] == len(result) - 4
    assert [raw for _, _, raw in extract.section(result, 44, h[8])] == strings


def test_font():
    assert set(widths.metrics()) == {chr(i) for i in range(32, 127)}
    # Space occurs more than once. The binary search must still find a blank.
    assert widths.pixels(" ") == 8
    assert widths.pixels("W"*28 + "i!!") == 380
    assert widths.pixels("0"*38) == 380
    assert widths.pixels("A  B") == 37
    for c in "\\^" + chr(96):
        assert widths.pixels(c) == 8
    for c in ("\t", "\0"):
        with pytest.raises(ValueError):
            widths.pixels(c)
    assert widths.visible("@21@PLYER@PLYER@20") == "Ｗ"*6
    with pytest.raises(ValueError):
        widths.visible("@PLYER")


def test_width_errors():
    limits = {"line": (20, 16, 1)}
    widths.check([("a", "line", "例", "00")], limits)
    for bad in ("001", "0\n0", "@DE", "%s", "@00"):
        with pytest.raises(ValueError):
            widths.check([("a", "line", "例", bad)], limits)


def test_relocations_and_opcodes():
    elf = extract.ELF.read_bytes()
    patched = insert.prewrapped(elf)
    assert len(patched) == len(elf)
    with pytest.raises(ValueError):
        insert.prewrapped(patched)
    refs = extract.references(elf)
    banks = {"eboot_"+p[0]: extract.bank(elf, refs, p, "en") for p in extract.POOLS}
    row = next(r for r in banks["eboot_database"] if len(r["ptr"]) > 1 and r["status"] == "todo")
    result = insert.executable(patched, banks, {row["id"]: b"XX"})
    for slot in row["ptr"]:
        dest = struct.unpack_from("<I", result, slot)[0]+0xC0
        assert result[dest:dest+3] == b"XX\0"
    assert marker.script_boxes()["s15_0846"] == "notice"
    assert marker.script_boxes()["s54_0000"] == "dialogue"


def test_marker_limits_and_repeated_names():
    boxes = widths.limits()
    row = {"id": "s15_0115", "box": "dialogue",
           "jp": "@MYGROUP@MYGROUPの@MYHOMENM@MYHOMENM"}
    text = marker.marker(row, 115, "dialogue", boxes)
    assert text.startswith("[F37]")
    assert widths.pixels(widths.visible(text)) <= 380
    assert extract.CONTROL.findall(text) == extract.CONTROL.findall(row["jp"])
    skill = {"id": "e1934a0", "box": "database", "jp": "攻撃"}
    text = marker.marker(skill, 1636, "skill", boxes)
    assert widths.pixels(text, 14) <= boxes["command"][0] < boxes["skill"][0]
