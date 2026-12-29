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
    assert len(refs) == 36
    assert all(gfx.original(ref).width for ref in refs)
