"""The archive and texture readers against the extracted disc (skipped when work/iso is absent)."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import archive  # noqa: E402
import tex  # noqa: E402

pytestmark = pytest.mark.skipif(not archive.DATA.exists(), reason="disc not extracted to work/iso")


def entry(i):
    with open(archive.DATA, "rb") as f:
        return archive.unpack(archive.read(f, archive.table(f)[i]))


def test_table():
    with open(archive.DATA, "rb") as f:
        entries = archive.table(f)
    assert len(entries) == 13031 and entries[0] == (0x19800, 30932)


def test_script_messages_are_shift_jis():
    p = entry(16)
    header = struct.unpack_from("<11I", p)
    assert header[1] == 0x2C and header[10] == len(p)
    at = header[7]
    count, = struct.unpack_from("<I", p, at)
    offsets = struct.unpack_from(f"<{count}I", p, at + 4)
    pool = at + 8 + 4 * count
    size, = struct.unpack_from("<I", p, pool - 4)
    assert offsets[0] == 0 and 0 <= header[8] - pool - size < 4
    assert "湖の遺跡" in p[pool:pool + size].decode("cp932")


def test_movies_read_from_the_disc_image_without_the_extracted_archive(monkeypatch, tmp_path):
    extracted = archive.stored(3052)
    monkeypatch.setattr(archive, "DATA", tmp_path / "data.dat")
    assert archive.stored(3052) == extracted


def test_texture_size():
    assert tex.decode(entry(6)).size == (480, 272)      # the boot notice is one screen
