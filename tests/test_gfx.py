"""Texture encoder and the redraws' index (skipped when work/iso is absent)."""
import hashlib
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest
from PIL import Image

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import archive  # noqa: E402
import gfx  # noqa: E402
import tex  # noqa: E402

pytestmark = pytest.mark.skipif(not archive.DATA.exists(), reason="disc not extracted to work/iso")


@pytest.mark.parametrize("ref", ["5:156a40", "6:60840", "6:0", "1815:1780"])
def test_encode_roundtrip(ref):
    entry, offset = ref.split(":")
    blob = archive.unpacked(int(entry))[int(offset, 16):]
    image = tex.decode(blob)
    assert tex.encode(blob, image) == blob
    changed = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    assert tex.decode(tex.encode(blob, changed)).tobytes() == changed.tobytes()
    recoloured = Image.new("RGBA", image.size, (1, 2, 3, 4))
    assert tex.decode(tex.encode(blob, recoloured)).tobytes() == recoloured.tobytes()


def test_survey_rows_are_textures():
    refs = gfx.survey()
    assert len(refs) == 37
    assert "6:60840" not in refs  # the logo stays Japanese (docs/decisions.md D14)
    assert "1805:b500" not in refs  # marks that imitate writing (docs/re/graphics.md, Not text)
    assert all(gfx.original(ref).width for ref in refs)


def textures(entries):
    """[(ref, hash of size and pixels)] of the textures in some archive entries."""
    found = []
    for entry in entries:
        blob = archive.unpack(archive.stored(entry))  # not archive.unpacked: that keeps every entry in memory
        at = blob.find(b"xt.\0" b"00.1")
        while at >= 0:
            fmt, = struct.unpack_from("<H", blob, at + 8)
            w, h = struct.unpack_from("<HH", blob, at + 22)
            data = at + struct.unpack_from("<I", blob, at + 28)[0]
            pixels = blob[data:data + w * h // (2 if fmt == 4 else 1)]
            found.append((f"{entry}:{at:x}", hashlib.sha1(struct.pack("<HH", w, h) + pixels).digest()))
            at = blob.find(b"xt.\0" b"00.1", at + 8)
    return found


def test_no_copy_of_a_redrawn_texture_stays_japanese():
    with archive.DATA.open("rb") as f:
        count = len(archive.table(f))
    with ProcessPoolExecutor(4) as pool:
        parts = pool.map(textures, [range(n, min(n + 40, count)) for n in range(0, count, 40)])
        found = dict(pair for part in parts for pair in part)
    refs = set(gfx.survey())
    assert refs <= found.keys()
    drawn = {found[ref] for ref in refs}
    assert {ref for ref, digest in found.items() if digest in drawn} == refs


def test_a_group_without_rows_is_no_redraw(tmp_path, monkeypatch):
    monkeypatch.setattr(gfx, "target", lambda group, ref: tmp_path / "sign.png")
    gfx.draw("1805:b500", False, [], "dungeon").save(tmp_path / "sign.png")
    assert gfx.check_one("dungeon", "1805:b500", False, []) == ["dungeon 1805:b500: identical to the original, nothing is redrawn"]


def test_shared_terms(monkeypatch):
    assert gfx.shared_terms() == []
    entries = {"e19cd98": {"jp": "サブメンバー", "en": "Support Members"}}
    monkeypatch.setattr(gfx.batches, "index", lambda: entries)
    assert any(line.startswith("サブメンバー: Reserve Members | Support Members") for line in gfx.shared_terms())
