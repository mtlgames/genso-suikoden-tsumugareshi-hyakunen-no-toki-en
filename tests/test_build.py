"""Archive writer tests plus the full no-edit build, independent of work/iso."""
import io
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import archive  # noqa: E402
from paths import ROM, ROOT  # noqa: E402


@pytest.mark.skipif(not ROM.is_file(), reason="no dump in rom/")
def test_identity(tmp_path):
    import build

    # Exercise the same build path as the CLI without clobbering a translated ISO.
    digest = build.build(tmp_path / "identity.iso", identity=True)
    listing = (ROOT / "rom.sha1").read_text(encoding="utf-8")
    assert digest == next(line.split()[0] for line in listing.splitlines() if line and not line.startswith("#"))


def test_chunk_reuse_and_resize():
    first = b"A" * archive.CHUNK
    original = bytearray(archive.pack(first + b"old"))
    original[64 + 4] = 1  # nonzero gzip mtime to distinguish reuse from a fresh stream
    toc, = struct.unpack_from("<I", original)
    second, = struct.unpack_from("<I", original, toc + 12)
    assert archive.pack(archive.unpack(original), original) == original
    changed = first + b"B" * archive.CHUNK + b"tail"
    packed = archive.pack(changed, original)
    assert packed[64:second] == original[64:second]
    assert archive.unpack(packed) == changed
    assert archive.unpack(archive.pack(first, packed)) == first


def fixture_archive(*entries):
    data = bytearray(b"\xcd" * archive.TABLE_END)
    for i, blob in enumerate(entries):
        struct.pack_into("<II", data, i * 8, len(data), len(blob))
        data.extend(blob)
        data.extend(b"\xcd" * (-len(blob) % 2048))
    return bytes(data)


def test_rebuild_preserves_slots_and_appends_growth():
    original = fixture_archive(b"tiny", b"", archive.pack(b"old"), b"untouched")
    src = io.BytesIO(original)
    before = archive.table(src)
    dest = io.BytesIO()
    archive.rebuild(src, dest)
    assert dest.getvalue() == original

    changes = {0: b"x" * 2049, 1: b"new", 2: b"replacement" * 100}
    archive.rebuild(src, dest, changes)
    after = archive.table(dest)
    assert after[0] == (len(original), 2049)
    assert after[1] == (len(original) + 4096, 3)
    assert after[2][0] == before[2][0]
    assert archive.is_packed(archive.read(dest, after[2]))
    assert after[3] == before[3]
    assert archive.read(dest, after[3]) == b"untouched"
    assert len(dest.getvalue()) % 2048 == 0
    for i, plain in changes.items():
        assert archive.unpack(archive.read(dest, after[i])) == plain


def test_unknown_id_fails():
    with pytest.raises(ValueError, match="unknown"):
        archive.rebuild(io.BytesIO(fixture_archive(b"item")), io.BytesIO(), {1: b"bad"})
