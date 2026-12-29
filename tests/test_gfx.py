"""Texture encoder and the redraws' index (skipped when work/iso is absent)."""
import sys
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
    assert len(refs) == 34
    assert "6:60840" not in refs  # the logo stays Japanese (docs/decisions.md D14)
    assert "1805:b500" not in refs  # marks that imitate writing (docs/re/graphics.md, Not text)
    assert all(gfx.original(ref).width for ref in refs)


def test_a_group_without_rows_is_no_redraw(tmp_path, monkeypatch):
    monkeypatch.setattr(gfx, "target", lambda group, ref: tmp_path / "sign.png")
    gfx.draw("1805:b500", False, [], "dungeon").save(tmp_path / "sign.png")
    assert gfx.check_one("dungeon", "1805:b500", False, []) == ["dungeon 1805:b500: identical to the original, nothing is redrawn"]


def test_shared_terms(monkeypatch):
    assert gfx.shared_terms() == []
    entries = {"e19cd98": {"jp": "サブメンバー", "en": "Support Members"}}
    monkeypatch.setattr(gfx.batches, "index", lambda: entries)
    assert any(line.startswith("サブメンバー: Reserve Members | Support Members") for line in gfx.shared_terms())
