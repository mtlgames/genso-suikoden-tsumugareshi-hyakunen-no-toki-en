"""Inspect and edit plain (EncryptSave = False) NPJH50535 save folders (tools/debug/save_layout.md).

    python -X utf8 tools/debug/save.py info SAVE_DIR
    python -X utf8 tools/debug/save.py edit BASE_DIR OUT_DIR [--hero NAME] [--army NAME] [--home NAME]
        [--potch N] [--level N] [--mode 1|2|3|4] [--map N] [--town N] [--subarea N]
        [--scenario N] [--world-state N] [--flag NAME_OR_BIT=0|1]... [--all-items] [--all-weapons] [--stress]
"""
import argparse
import shutil
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from paths import ROOT  # noqa: E402

GS_OFF = 0x0008        # gameState start in DATA.BIN
SCR_OFF = 0x2678       # scriptObj persistent block start in DATA.BIN
CSUM_OFF = 0x8008      # 4 checksum uint32s
MAGIC_OFF = 0x8018     # format version word
MAGIC_VAL = 0x11080400

OFF_MODE = 0x0004
OFF_HERO = GS_OFF + 0x0000
OFF_ARMY = GS_OFF + 0x0014
OFF_HOME = GS_OFF + 0x0028
OFF_CAM_SENS = GS_OFF + 0x0040
OFF_PLAYTIME = GS_OFF + 0x0044
OFF_ITEM_FLAGS = GS_OFF + 0x006C
OFF_CHARS = GS_OFF + 0x0804        # 18 * 0x6C
CHAR_STRIDE = 0x6C
OFF_PARTY = GS_OFF + 0x0F9C        # 6 * 8
OFF_POTCH = GS_OFF + 0x1014
OFF_WEAPONS = GS_OFF + 0x1018
OFF_ITEM_QTY = GS_OFF + 0x1E28
OFF_LOC = GS_OFF + 0x1EF8
OFF_MAP_BITS = OFF_LOC + 0x0C
OFF_TOWN_ID = OFF_LOC + 0x4DC
OFF_TOWN_SUB = OFF_LOC + 0x4DD
OFF_FLAGS = SCR_OFF + 0x0014       # 0xE0 bytes (1,753+ flag bits)
OFF_VARS = SCR_OFF + 0x00F4        # 64 u32s (45 pm* vars)

# Known common flags (from data.dat script entry 14 h[8])
KNOWN_FLAGS = {
    "FLG_DEAD": 0,
    "FLG_MORNING": 1,
    "FLG_SRIO_ENDING": 2,
    "FLG_HOME_OK": 5,
    "FLG_108_STAR": 16,
    "FLG_HOME_NAME": 17,
    "FLG_SEKIBAN": 23,
    "FLG_SUB_JOB": 24,
    "FLG_DB_LVMAX": 25,
    "FLG_DB_MAPOBJ_OFF": 26,
    "FLG_DB_SKIP_ENCT": 27,
    "FLG_DB_ENE_HP1": 28,
    "FLG_WPNT_HOME": 439,
    "FLG_NORMAL_CLEAR": 1421,
    "FLG_TRUE_CLEAR": 1422,
}


def mix_checksum(val, mode):
    v = val & 0xFFFFFFFF
    if mode == 2:
        a = ((v & 0xAAAAAAAA) * 7) & 0xFFFFFFFF
        b = ((v & 0x55555555) * 13) & 0xFFFFFFFF
        return a | b
    if mode == 3:
        a = ((v & 0x55AA55AA) * 17) & 0xFFFFFFFF
        b = ((v & 0xAA55AA55) * 19) & 0xFFFFFFFF
        return a | b
    if mode == 4:
        a = ((v & 0xAA55AA55) * 23) & 0xFFFFFFFF
        b = ((v & 0x55AA55AA) * 29) & 0xFFFFFFFF
        return a | b
    return v


def compute_checksum(data):
    """Return the 4 checksum uint32s stored at 0x8008..0x8018."""
    assert len(data) >= MAGIC_OFF + 4, f"save too short: {len(data)}"
    s = sum(struct.unpack_from("<8194I", data, 0)) & 0xFFFFFFFF
    return (s, mix_checksum(s, 2), mix_checksum(s, 3), mix_checksum(s, 4))


def verify_checksum(data):
    if len(data) < MAGIC_OFF + 4:
        return False
    got = struct.unpack_from("<4I", data, CSUM_OFF)
    magic, = struct.unpack_from("<I", data, MAGIC_OFF)
    return got == compute_checksum(data) and magic == MAGIC_VAL


def fix_checksum(buf):
    struct.pack_into("<4I", buf, CSUM_OFF, *compute_checksum(buf))
    struct.pack_into("<I", buf, MAGIC_OFF, MAGIC_VAL)


def _flag_names():
    """Load full FLG_* name->index map from data.dat entry 14 if unpacked/extracted ISO exists."""
    names = dict(KNOWN_FLAGS)
    data_dat = ROOT / "work/iso/PSP_GAME/USRDIR/data.dat"
    if not data_dat.is_file():
        return names
    import archive
    with open(data_dat, "rb") as f:
        ents = archive.table(f)
        plain = archive.unpack(archive.read(f, ents[14]))
    h = struct.unpack_from("<11I", plain, 0)
    off = h[8]
    cnt, = struct.unpack_from("<I", plain, off)
    offs = struct.unpack_from(f"<{cnt}I", plain, off + 4)
    pool = off + 4 + cnt * 4 + 4
    psz, = struct.unpack_from("<I", plain, off + 4 + cnt * 4)
    for i in range(cnt):
        a = pool + offs[i]
        b = pool + (offs[i + 1] if i + 1 < cnt else psz)
        names[plain[a:b].rstrip(b"\x00").decode("ascii", "replace")] = i
    return names


def set_name(buf, off, text, max_bytes=0x14):
    raw = text.encode("cp932")[:max_bytes - 1]
    buf[off:off + max_bytes] = raw + b"\x00" * (max_bytes - len(raw))


def get_name(data, off, max_bytes=0x14):
    raw = data[off:off + max_bytes]
    end = raw.find(b"\x00")
    if end >= 0:
        raw = raw[:end]
    return raw.decode("cp932", "replace")


def set_flag(buf, bit, val):
    word_off = OFF_FLAGS + (bit >> 5) * 4
    w, = struct.unpack_from("<I", buf, word_off)
    if val:
        w |= 1 << (bit & 31)
    else:
        w &= ~(1 << (bit & 31))
    struct.pack_into("<I", buf, word_off, w)


def get_flag(data, bit):
    word_off = OFF_FLAGS + (bit >> 5) * 4
    w, = struct.unpack_from("<I", data, word_off)
    return (w >> (bit & 31)) & 1


def set_level(buf, slot, level):
    off = OFF_CHARS + slot * CHAR_STRIDE + 0x64
    w, = struct.unpack_from("<I", buf, off)
    w = (w & ~0x7F) | (max(1, min(99, level)) & 0x7F)
    struct.pack_into("<I", buf, off, w)


def set_map(buf, map_id):
    w, = struct.unpack_from("<I", buf, OFF_MAP_BITS)
    w = (w & ~0x03FE0000) | ((map_id & 0x1FF) << 17)
    struct.pack_into("<I", buf, OFF_MAP_BITS, w)


def set_all_items(buf, qty=99):
    struct.pack_into("<I", buf, OFF_ITEM_FLAGS, 0xFFFFFFC0)
    struct.pack_into("<I", buf, OFF_ITEM_FLAGS + 4, 0xFFFFFFFF)
    struct.pack_into("<H", buf, OFF_ITEM_FLAGS + 8, 0x0003)
    for i in range(60):
        struct.pack_into("<H", buf, OFF_ITEM_QTY + i * 2, qty)


def set_all_weapons(buf):
    for i in range(0xC6):
        struct.pack_into("<I", buf, OFF_WEAPONS + i * 4, i)


def edit_data(data, *, hero=None, army=None, home=None, potch=None, level=None, playtime=None,
              mode=None, map_id=None, town=None, subarea=None, scenario=None, world_state=None,
              flags=(), all_items=False, all_weapons=False, stress=False):
    buf = bytearray(data)
    if stress:
        hero = hero or "WWWWWW"
        army = army or "WWWWWW"
        home = home or "WWWWWW"
        potch = 9999999 if potch is None else potch
        level = 99 if level is None else level
        playtime = (99 * 3600 + 59 * 60) * 30 if playtime is None else playtime
        all_items = True
        all_weapons = True
    if hero is not None:
        set_name(buf, OFF_HERO, hero)
    if army is not None:
        set_name(buf, OFF_ARMY, army)
    if home is not None:
        set_name(buf, OFF_HOME, home)
    if potch is not None:
        struct.pack_into("<I", buf, OFF_POTCH, potch & 0xFFFFFFFF)
    if level is not None:
        set_level(buf, 0, level)
    if playtime is not None:
        struct.pack_into("<I", buf, OFF_PLAYTIME, playtime & 0xFFFFFFFF)
    if mode is not None:
        struct.pack_into("<I", buf, OFF_MODE, mode)
    if map_id is not None:
        set_map(buf, map_id)
    if town is not None:
        buf[OFF_TOWN_ID] = town & 0xFF
    if subarea is not None:
        buf[OFF_TOWN_SUB] = subarea & 0xFF
    if scenario is not None:
        struct.pack_into("<I", buf, OFF_VARS + 4 * 4, scenario)
    if world_state is not None:
        struct.pack_into("<I", buf, OFF_VARS + 5 * 4, world_state)
    if all_items:
        set_all_items(buf, qty=999 if stress else 99)
    if all_weapons:
        set_all_weapons(buf)
    if flags:
        fmap = _flag_names()
        for spec in flags:
            k, _, v = spec.partition("=")
            bit = int(k, 0) if k.isdigit() or k.startswith("0x") else fmap[k]
            set_flag(buf, bit, int(v, 0) if v else 1)
    # Keep camera sensitivity inside [1.0, 80.0] so verifySave (0x08809fdc) accepts it
    cam, = struct.unpack_from("<f", buf, OFF_CAM_SENS)
    if not (1.0 <= cam <= 80.0):
        struct.pack_into("<f", buf, OFF_CAM_SENS, 20.0)
    fix_checksum(buf)
    return bytes(buf)


def cmd_info(path):
    p = Path(path)
    bin_path = p / "DATA.BIN" if p.is_dir() else p
    data = bin_path.read_bytes()
    mode, = struct.unpack_from("<I", data, OFF_MODE)
    potch, = struct.unpack_from("<I", data, OFF_POTCH)
    lvl = struct.unpack_from("<I", data, OFF_CHARS + 0x64)[0] & 0x7F
    loc, = struct.unpack_from("<I", data, OFF_MAP_BITS)
    map_id = (loc & 0x03FE0000) >> 17
    town = data[OFF_TOWN_ID]
    sub = data[OFF_TOWN_SUB]
    srio, wld = struct.unpack_from("<2I", data, OFF_VARS + 4 * 4)
    cam, = struct.unpack_from("<f", data, OFF_CAM_SENS)
    ok = verify_checksum(data)
    print(f"file={bin_path} size={len(data):#x} checksum={'OK' if ok else 'BAD'}")
    print(f"  mode={mode} map={map_id} town={town}:{sub} scenario={srio} world_state={wld} cam={cam:.1f}")
    print(f"  hero={get_name(data, OFF_HERO)!r} army={get_name(data, OFF_ARMY)!r} home={get_name(data, OFF_HOME)!r}")
    print(f"  level={lvl} potch={potch}")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_info = sub.add_parser("info")
    p_info.add_argument("path")

    p_edit = sub.add_parser("edit")
    p_edit.add_argument("base", type=Path)
    p_edit.add_argument("out", type=Path)
    p_edit.add_argument("--hero")
    p_edit.add_argument("--army")
    p_edit.add_argument("--home")
    p_edit.add_argument("--potch", type=int)
    p_edit.add_argument("--level", type=int)
    p_edit.add_argument("--playtime", type=int)
    p_edit.add_argument("--mode", type=int)
    p_edit.add_argument("--map", dest="map_id", type=int)
    p_edit.add_argument("--town", type=int)
    p_edit.add_argument("--subarea", type=int)
    p_edit.add_argument("--scenario", type=int)
    p_edit.add_argument("--world-state", type=int)
    p_edit.add_argument("--flag", action="append", default=[])
    p_edit.add_argument("--all-items", action="store_true")
    p_edit.add_argument("--all-weapons", action="store_true")
    p_edit.add_argument("--stress", action="store_true")

    a = ap.parse_args(argv)
    if a.cmd == "info":
        sys.exit(cmd_info(a.path))
    if a.base.is_dir():
        if a.out.exists():
            shutil.rmtree(a.out)
        shutil.copytree(a.base, a.out)
        bin_in = a.base / "DATA.BIN"
        bin_out = a.out / "DATA.BIN"
    else:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        bin_in, bin_out = a.base, a.out
    edited = edit_data(
        bin_in.read_bytes(),
        hero=a.hero, army=a.army, home=a.home, potch=a.potch, level=a.level, playtime=a.playtime,
        mode=a.mode, map_id=a.map_id, town=a.town, subarea=a.subarea,
        scenario=a.scenario, world_state=a.world_state, flags=a.flag,
        all_items=a.all_items, all_weapons=a.all_weapons, stress=a.stress,
    )
    bin_out.write_bytes(edited)
    assert verify_checksum(edited), "checksum self-check failed"
    cmd_info(a.out)


if __name__ == "__main__":
    main()
