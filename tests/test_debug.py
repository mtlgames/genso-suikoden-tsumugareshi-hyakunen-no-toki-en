"""Unit tests for Phase 2 debug tools: save.py, warp.py, and msgview.py (no emulator needed)."""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
sys.path.append(str(ROOT / "tools/debug"))

import msgview  # noqa: E402
import save as savemod  # noqa: E402
import warp  # noqa: E402

BASE_SAVE = ROOT / "tests/saves/base/NPJH50535DATA00/DATA.BIN"


def test_base_save_checksum_and_fields():
    data = BASE_SAVE.read_bytes()
    assert len(data) == 0x8020
    assert savemod.verify_checksum(data)
    mode, = struct.unpack_from("<I", data, savemod.OFF_MODE)
    potch, = struct.unpack_from("<I", data, savemod.OFF_POTCH)
    assert mode == 2
    assert potch == 5000
    assert savemod.get_name(data, savemod.OFF_HERO) == "主人公"


def test_save_edit_roundtrip_and_stress():
    raw = BASE_SAVE.read_bytes()
    edited = savemod.edit_data(
        raw, hero="Hero1", army="Army1", home="Castle", potch=777777, level=42,
        mode=3, map_id=12, town=5, subarea=1, scenario=250, world_state=3,
        flags=["FLG_HOME_OK=1", "FLG_DB_SKIP_ENCT=1", "FLG_DEAD=0"],
        all_items=True, all_weapons=True,
    )
    assert savemod.verify_checksum(edited)
    assert savemod.get_name(edited, savemod.OFF_HERO) == "Hero1"
    assert savemod.get_name(edited, savemod.OFF_ARMY) == "Army1"
    assert savemod.get_name(edited, savemod.OFF_HOME) == "Castle"
    assert struct.unpack_from("<I", edited, savemod.OFF_POTCH)[0] == 777777
    assert (struct.unpack_from("<I", edited, savemod.OFF_CHARS + 0x64)[0] & 0x7F) == 42
    assert struct.unpack_from("<I", edited, savemod.OFF_MODE)[0] == 3
    assert ((struct.unpack_from("<I", edited, savemod.OFF_MAP_BITS)[0] & 0x03FE0000) >> 17) == 12
    assert edited[savemod.OFF_TOWN_ID] == 5
    assert edited[savemod.OFF_TOWN_SUB] == 1
    assert savemod.get_flag(edited, 5) == 1
    assert savemod.get_flag(edited, 27) == 1
    assert savemod.get_flag(edited, 0) == 0

    # Corrupting a single byte invalidates the checksum
    bad = bytearray(edited)
    bad[savemod.OFF_POTCH] ^= 1
    assert not savemod.verify_checksum(bytes(bad))

    stress = savemod.edit_data(raw, stress=True)
    assert savemod.verify_checksum(stress)
    assert savemod.get_name(stress, savemod.OFF_HERO) == "WWWWWW"
    assert struct.unpack_from("<I", stress, savemod.OFF_POTCH)[0] == 9999999


def test_scenes_tsv_matches_warp_recipes():
    rows = warp.read_scenes(ROOT / "tools/debug/scenes.tsv")
    assert len(rows) >= 20
    names = [r[0] for r in rows]
    assert len(names) == len(set(names)), "duplicate scene names in scenes.tsv"
    for name in names:
        assert name in warp.SCENES


def test_msgview_parse_and_expand():
    assert msgview.expand_vars("@PLYER/@MYGROUP/@MYHOMENM", hero="A", army="B", home="C") == "A/B/C"
    items = msgview.parse_id_specs(["14:0,54:0-1"])
    assert [k for k, _ in items] == ["s14_0000", "s54_0000", "s54_0001"]
    assert all(isinstance(v, str) and len(v) > 0 for _, v in items)
    assert msgview.parse_id_specs(["s14_0000,e19737c"]) == [items[0], ("e19737c", "森羅宮[15]")]
    assert msgview.viewer_bytes("﨑[15]") == b"\xfa\xb1[15]"
