"""The write audit (tools/audit.py) refuses what the build must never do."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import archive  # noqa: E402
import audit  # noqa: E402
import extract  # noqa: E402
import insert  # noqa: E402
from writes import Log  # noqa: E402

CODE = 0x1000  # a byte of the program's code that no writer may touch


def build(edit_id="e17ed28"):
    """The program with one translated name, its log, and what the audit needs."""
    old = extract.ELF.read_bytes()
    banks = extract.extract()
    edits = {edit_id: b"Xy"}
    log = Log(old)
    new = insert.executable(insert.latin_table(old, log), banks, edits, log)
    return old, new, banks, edits, log


def test_a_clean_build_passes_and_stray_writes_fail():
    old, new, banks, edits, log = build(extract.extract()["eboot_database"][0]["id"])
    assert audit.executable(old, new, banks, edits, log) == []

    stray = bytearray(new)  # a byte changed outside every declared range, with no write logged
    stray[CODE] ^= 1
    found = audit.executable(old, bytes(stray), banks, edits, log)
    assert any("outside the declared ranges" in p for p in found)
    assert any("write log" in p for p in found)

    logged = Log(old)  # the same byte written through the log is still out of range
    logged.extend(log)
    logged.put(bytearray(new), CODE, bytes([stray[CODE]]), "stray")
    found = audit.executable(old, bytes(stray), banks, edits, logged)
    assert any("leaves the declared ranges" in p for p in found)


def test_overlapping_and_overwritten_writes_fail():
    old, new, banks, edits, log = build(extract.extract()["eboot_database"][0]["id"])
    offset, _, data, _ = log[-1]
    twice = Log(old)
    twice.extend(log)
    twice.append((offset, old[offset:offset + 1], data[:1], "again"))
    assert any("overlaps" in p for p in audit.executable(old, new, banks, edits, twice))
    lost = Log(old)
    lost.extend(w for w in log if w[3] != "text pool")  # the string's bytes now have no write
    assert any("write log" in p for p in audit.executable(old, new, banks, edits, lost))


def archive_of(entries):
    table = bytearray(archive.FILL * archive.TABLE_END)
    body = bytearray()
    for i, blob in enumerate(entries):
        struct.pack_into("<II", table, 8 * i, archive.TABLE_END + len(body), len(blob))
        body += blob + archive.FILL * (-len(blob) % archive.SECTOR)
    return bytes(table + body)


def test_archive_slots():
    old = archive_of([b"a" * 10, b"b" * 10])
    new = bytearray(archive_of([b"a" * 10, b"c" * 8]))
    assert audit.data_archive(old, bytes(new), {1}) == []
    assert audit.data_archive(old, bytes(new), set())  # changed without a reason
    for at in (archive.TABLE_END + 100, archive.TABLE_END + archive.SECTOR + 100, 100):  # padding, fill, table
        stray = bytearray(new)
        stray[at] = 0
        assert audit.data_archive(old, bytes(stray), {1}), hex(at)
