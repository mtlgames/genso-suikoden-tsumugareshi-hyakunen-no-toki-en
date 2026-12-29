"""Exercise the extraction gate on the dump and on deliberately broken inputs."""
import json
import struct
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import extract  # noqa: E402
import textscan  # noqa: E402


@pytest.mark.skipif(not extract.ROM.is_file() or not extract.ELF.is_file(), reason="needs original ISO and ELF")
def test_all_sources():
    banks = extract.extract()
    extract.verify(banks)
    rows = [r for group in banks.values() for r in group]
    assert len({r["id"] for r in rows}) == len(rows) == 20928
    assert Counter(r["box"] for r in rows)["choice"] == 440
    assert sum(len(r["ptr"]) for r in rows) == 22505
    assert max(len(r["ptr"]) for r in banks["eboot_credits"]) == 663


@pytest.mark.skipif(not extract.ELF.is_file(), reason="needs the original ELF")
def test_a_credit_in_latin_letters_can_be_corrected():
    """Rows that stay as they are ("keep") still take English, reach the build and are linted."""
    import batches
    import english
    assert english.edits()["e235e3c"] == b"Opening Music"
    entry = batches.index()["e235e3c"]
    assert entry["jp"] == "Openning Music" and batches.problems(entry, entry["en"], batches.glossary()) == []


def test_codec_escapes_and_controls():
    codec = extract.codec()
    raw = b"  @PLYER\n@21%02d@20 [15]\x01\xfa\xb1 " + "　……".encode("cp932")
    jp, used = codec.decode(raw, length=len(raw))
    assert jp == "  @PLYER\n@21%02d@20 [5B]15][01]﨑 　……"
    assert used == len(raw)
    assert codec.encode(jp) == raw
    assert extract.CONTROL.findall("@RRx10@++move@MYHOMENM%d%%") == [
        "@RR", "@++", "@MYHOMENM", "%d", "%%"]


def test_indexed_pool():
    raw = struct.pack("<4I", 2, 0, 3, 6) + b"abcabc\0\0"
    assert list(extract.section(raw, 0, len(raw))) == [(16, 4, b"abc"), (19, 8, b"abc")]
    assert not list(extract.section(bytes(4), 0, 4))
    for broken in (raw[:-1] + b"x", raw[:4] + b"\1" + raw[5:], raw[:8] + b"\7" + raw[9:]):
        with pytest.raises(ValueError):
            list(extract.section(broken, 0, len(broken)))


def test_relocation_aliases_and_gaps():
    blob = b"abc\0\0\0x\0"
    pool = ("help", 0, len(blob), 2, 3)
    rows = extract.bank(blob, {0: [24, 16], 6: [20]}, pool, "en")
    assert rows[0]["ptr"] == [16, 24]
    for bad in (1, 4):
        with pytest.raises(ValueError):
            extract.bank(blob, {0: [24, 16], bad: [20]}, pool, "en")


def test_probe_coverage():
    raw = b"\x01" + "ミュラ".encode("cp932") + b"\xff"
    names = textscan.name_patterns()
    assert set(textscan.outside(raw, names, [])) == {(1, "name"), (1, "kana")}
    assert not list(textscan.outside(raw, names, [(1, 3), (3, 7)]))
    assert list(textscan.outside(raw, names, [(1, 3), (4, 7)]))


def test_dump_preserves_target_and_check_rejects_drift(tmp_path):
    banks = {"test": [extract.row("s14_0000", 15, [7], b"!?", "dialogue", "en")]}
    extract.write_missing(banks, tmp_path)
    path = tmp_path / "test.json"
    rows = json.loads(path.read_text("utf-8"))
    rows[0]["en"] = "What?!"
    path.write_text(json.dumps(rows), "utf-8")
    extract.write_missing(banks, tmp_path)
    extract.verify(banks, tmp_path)
    assert json.loads(path.read_text("utf-8")) == rows
    rows[0]["ptr"] = []
    path.write_text(json.dumps(rows), "utf-8")
    with pytest.raises(ValueError, match="ptr"):
        extract.verify(banks, tmp_path)
