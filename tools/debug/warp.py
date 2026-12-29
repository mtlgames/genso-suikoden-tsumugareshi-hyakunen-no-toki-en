"""Cold-boot scene warp, savestate regenerator, and edited-save boot verifier for NPJH50535 (PSP).

PPSSPP has no Lua API, so this drives PPSSPPHeadless over psp.py's WebSocket debugger API (memory.write/read).

    python -X utf8 tools/debug/warp.py regen tools/debug/scenes.tsv --rom ISO --out work/states [--jobs 3] [--resume]
                                             [--only a,b] [--make-test-saves] [--sav-cases "work/saves/test_*"]
    python -X utf8 tools/debug/warp.py run SCENE --rom ISO --out DIR [--god] [--noenc] [--fast] [--shot-every N]
                                           [--save-state FILE]
    python -X utf8 tools/debug/warp.py make-base-save --rom ISO --out tests/saves/base
"""
import argparse
import base64
import glob
import os
import shutil
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import save as savemod  # noqa: E402
from paths import ROM, ROOT  # noqa: E402
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import psp  # noqa: E402

GAMESTATE = 0x08A69C90
CONFIG = 0x08A69BC4
SCRIPTOBJ = 0x08A6C4E0
PLAIN_SAVE_INI = Path(__file__).resolve().parent / "ppsspp_plain_save.ini"

# Scene recipes:
#   kind:
#     title      -> cold boot via boot.txt
#     name_entry -> cold boot -> Title -> New Game -> Name Entry
#     prologue   -> cold boot -> New Game -> first dialogue box (script 54)
#     warp       -> cold boot -> New Game (calls initNewGame, enters mode 1) -> poke RAM -> route
#   mode: target mode (0=Title/Credits, 1=Field, 2=World, 3=Home, 4=Town, 6=Movie/End)
#   map_id / town_id / subarea / movie_id / extra_c30 / credits_mode / clear_data / battle_result
#   route: button route played AFTER landing in destination mode
SCENES = {
    "title": {"kind": "title"},
    "name_entry": {"kind": "name_entry", "wait": 240},
    "prologue_dlg": {"kind": "prologue"},

    "world_map": {"kind": "warp", "mode": 2, "settle": 220},
    "home_base": {"kind": "warp", "mode": 3, "settle": 220, "route": "6 circle;60 -"},
    "home_facilities": {"kind": "warp", "mode": 3, "settle": 220, "route": "6 circle;60 -;6 triangle;60 -"},

    "town_terube": {"kind": "warp", "mode": 4, "town_id": 0, "settle": 220},
    "town_shraat": {"kind": "warp", "mode": 4, "town_id": 2, "settle": 220},
    "town_fairpeak": {"kind": "warp", "mode": 4, "town_id": 5, "settle": 220},
    "town_navale": {"kind": "warp", "mode": 4, "town_id": 11, "settle": 220},
    "shop_weapon": {
        "kind": "warp", "mode": 4, "town_id": 2, "settle": 220,
        # Shraat facility list: 0=S, 1=E, 2=W, 3=Inn, 4=Weapon Shop -> enter, greet, open shop menu
        "route": "6 triangle;60 -;6 down;25 -;6 down;25 -;6 down;25 -;6 down;25 -;6 circle;150 -;6 circle;60 -;6 circle;60 -",
    },
    "shop_item": {
        "kind": "warp", "mode": 4, "town_id": 2, "settle": 220,
        # Shraat facility list: 5=Item Shop -> enter, greet, open shop menu
        "route": "6 triangle;60 -;6 down;25 -;6 down;25 -;6 down;25 -;6 down;25 -;6 down;25 -;6 circle;150 -;6 circle;60 -;6 circle;60 -",
    },

    "field_present": {"kind": "warp", "mode": 1, "map_id": 0, "settle": 220, "route": "6 circle;60 -"},
    "field_100y": {"kind": "warp", "mode": 1, "map_id": 2, "settle": 220, "route": "6 circle;60 -"},
    "field_200y": {"kind": "warp", "mode": 1, "map_id": 98, "settle": 220, "route": "6 circle;60 -"},
    "field_zoe": {"kind": "warp", "mode": 1, "map_id": 199, "settle": 220, "route": "6 circle;60 -"},

    "battle_result": {"kind": "warp", "mode": 1, "map_id": 0, "settle": 220, "route": "6 circle;60 -", "battle_result": True},

    # Pause menu & every submenu (on World Map with full items/weapons/potch)
    "menu_main": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -"},
    "menu_status": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 circle;60 -;6 circle;60 -;6 circle;30 -;6 circle;30 -;6 circle;30 -;6 circle;30 -;6 circle;45 -"},
    "menu_equip": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 down;30 -;6 circle;60 -;6 circle;60 -;6 circle;30 -;6 circle;30 -;6 circle;30 -;6 circle;45 -"},
    "menu_plan": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 down;30 -;6 down;30 -;6 circle;60 -"},
    "menu_items": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 down;30 -;6 down;30 -;6 down;30 -;6 circle;60 -;6 circle;60 -"},
    "menu_adventure": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 up;30 -;6 up;30 -;6 circle;60 -;6 circle;60 -"},
    "menu_system": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 up;30 -;6 circle;60 -"},
    "menu_config": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 up;30 -;6 circle;60 -;6 up;30 -;6 up;30 -;6 circle;60 -"},
    "menu_rulebook": {"kind": "warp", "mode": 2, "settle": 220, "route": "6 start;60 -;6 up;30 -;6 circle;60 -;6 up;30 -;6 circle;60 -;6 circle;60 -"},

    # Movies, ending & credits
    "movie_op": {"kind": "warp", "mode": 6, "pre_wait": 200, "movie_id": 1, "movie_wait": True, "settle": 160},
    "clear_data": {"kind": "warp", "mode": 6, "pre_wait": 200, "movie_id": 0x0F, "clear_data": True, "settle": 320},
    "credits": {"kind": "warp", "mode": 0, "extra_c30": 0x00200000, "settle": 460},
}


def w32(ws, addr, val):
    ws.call("memory.write", address=addr, base64=base64.b64encode(struct.pack("<I", val & 0xFFFFFFFF)).decode())


def w16(ws, addr, val):
    ws.call("memory.write", address=addr, base64=base64.b64encode(struct.pack("<H", val & 0xFFFF)).decode())


def w8(ws, addr, val):
    ws.call("memory.write", address=addr, base64=base64.b64encode(bytes([val & 0xFF])).decode())


def wbytes(ws, addr, data):
    ws.call("memory.write", address=addr, base64=base64.b64encode(data).decode())


def r32(ws, addr):
    return struct.unpack("<I", ws.mem(addr, 4))[0]


def r16(ws, addr):
    return struct.unpack("<H", ws.mem(addr, 2))[0]


def start_psp(iso, out, *, state=None, memstick=None, extra=(), retries=4):
    emu = psp.find_emu(None)
    last_err = None
    for attempt in range(retries):
        try:
            return psp.Run(emu, str(iso), str(out), state=state, memstick=memstick, extra=extra)
        except (RuntimeError, TimeoutError) as e:
            last_err = e
            if attempt + 1 < retries:
                time.sleep(5)
    raise last_err


def run_route(run, cur, route_str, shot_every=0):
    for n, keys in psp.parse_route(route_str):
        run.press(keys)
        target = cur + n
        if shot_every > 0:
            nxt = ((cur // shot_every) + 1) * shot_every
            while nxt <= target:
                run.run_to(nxt)
                run.shot(f"f{nxt:06d}.png")
                nxt += shot_every
        run.run_to(target)
        cur = target
    run.press(set())
    return cur


def wait_ram(run, cur, addr, mask, want, max_frames=360, step=15):
    for _ in range(max_frames // step):
        val = r32(run.ws, addr) & mask
        if val == want:
            return cur, True
        cur += step
        run.run_to(cur)
    return cur, (r32(run.ws, addr) & mask) == want


def parse_flag(expr):
    lhs, val_s = expr.split("=")
    if "&" in lhs:
        addr_s, mask_s = lhs.split("&")
        return int(addr_s, 0), int(mask_s, 0), int(val_s, 0)
    return int(lhs, 0), 0xFFFFFFFF, int(val_s, 0)


def read_scenes(path):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) not in (2, 3):
            sys.exit(f"{path}: bad line {line!r}: want scene<TAB>addr[&mask]=val[<TAB>frames]")
        name, fexpr = parts[0], parts[1]
        if name not in SCENES:
            sys.exit(f"{path}: unknown scene {name!r} (add recipe to SCENES in warp.py)")
        addr, mask, val = parse_flag(fexpr)
        frames = int(parts[2]) if len(parts) == 3 else 3000
        rows.append((name, addr, mask, val, frames))
    return rows


def setup_warp_state(ws, *, god=False, noenc=False, fast=False):
    """Populate clean hero name, mid-game scenario counter, flags, items, weapons, and potch."""
    wbytes(ws, GAMESTATE, "主人公".encode("cp932") + b"\x00")
    w32(ws, SCRIPTOBJ + 0x104, 100)  # pmSRIO_CNTER
    w32(ws, SCRIPTOBJ + 0x108, 2)    # pmWLD_MAP_STT
    f0 = r32(ws, SCRIPTOBJ + 0x14)
    f0 |= (1 << 5) | (1 << 17)       # FLG_HOME_OK | FLG_HOME_NAME
    if god:
        f0 |= 1 << 28                # FLG_DB_ENE_HP1
    if noenc:
        f0 |= 1 << 27                # FLG_DB_SKIP_ENCT
    if fast:
        f0 |= 1 << 25                # FLG_DB_LVMAX
    w32(ws, SCRIPTOBJ + 0x14, f0)
    w32(ws, GAMESTATE + 0x1014, 999999 if fast else 50000)
    # Populate items and weapons so Item/Equip/Shop menus are rich and testable
    w32(ws, GAMESTATE + 0x006C, 0xFFFFFFC0)
    w32(ws, GAMESTATE + 0x0070, 0xFFFFFFFF)
    w16(ws, GAMESTATE + 0x0074, 0x0003)
    for i in range(60):
        w16(ws, GAMESTATE + 0x1E28 + i * 2, 99 if fast else 20)
    for i in range(40):
        w32(ws, GAMESTATE + 0x1018 + i * 4, i)


def trigger_mode(ws, mode, extra_c30=0):
    f = r32(ws, SCRIPTOBJ + 0x974)
    w32(ws, SCRIPTOBJ + 0x974, f & ~0x20)
    w8(ws, CONFIG + 0x14, 0)
    w32(ws, GAMESTATE + 0x2790, mode)
    c30 = r32(ws, CONFIG + 0x30)
    w32(ws, CONFIG + 0x30, c30 | 0x00080000 | extra_c30)


def execute_scene(iso, scene_name, out_dir, *, flag=None, save_state=None,
                  god=False, noenc=False, fast=False, shot_every=0, at_title=None):
    spec = SCENES[scene_name]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    boot_txt = (ROOT / "tools/routes/boot.txt").read_text(encoding="utf-8")
    # A marker tour can fork from its own freshly booted title screen.
    run = at_title or start_psp(iso, out)
    try:
        ws = run.ws
        kind = spec["kind"]
        if kind == "title":
            cur = 0 if at_title else run_route(run, 0, boot_txt, shot_every=shot_every)
        elif kind == "name_entry":
            cur = 0 if at_title else run_route(run, 0, boot_txt, shot_every=shot_every)
            cur = run_route(run, cur, "6 up;60 -;6 circle;20 -", shot_every=shot_every)
            cur, ok = wait_ram(run, cur, GAMESTATE + 0x2790, 0xFFFFFFFF, 1, max_frames=300)
            if not ok:
                return f"{scene_name}: New Game did not enter mode 1"
            cur = run_route(run, cur, f"{spec.get('wait', 240)} -", shot_every=shot_every)
        elif kind == "prologue":
            route = (ROOT / "tools/routes/newgame.txt").read_text(encoding="utf-8")
            if at_title:
                route = route[route.index("6 up"):]
            cur = run_route(run, 0, route, shot_every=shot_every)
            for _ in range(18):
                flg = r32(ws, SCRIPTOBJ + 0x974)
                buf0 = ws.mem(SCRIPTOBJ + 0x788, 2)
                if (flg & 0x20) and buf0[0] != 0:
                    break
                cur = run_route(run, cur, "30 start;90 -;6 circle;90 -", shot_every=shot_every)
            w16(ws, SCRIPTOBJ + 0x8D4, 0xFFFF)
            cur += 10
            run.run_to(cur)
        elif kind == "warp":
            cur = 0 if at_title else run_route(run, 0, boot_txt, shot_every=shot_every)
            cur = run_route(run, cur, "6 up;60 -;6 circle;20 -", shot_every=shot_every)
            cur, ok = wait_ram(run, cur, GAMESTATE + 0x2790, 0xFFFFFFFF, 1, max_frames=300)
            if not ok:
                return f"{scene_name}: New Game did not enter mode 1"
            cur += spec.get("pre_wait", 40)
            run.run_to(cur)
            setup_warp_state(ws, god=god, noenc=noenc, fast=fast)
            if "map_id" in spec:
                loc = r32(ws, GAMESTATE + 0x1EF8 + 0xC)
                w32(ws, GAMESTATE + 0x1EF8 + 0xC, (loc & ~0x03FE0000) | ((spec["map_id"] & 0x1FF) << 17))
            if "town_id" in spec:
                w8(ws, GAMESTATE + 0x1EF8 + 0x4DC, spec["town_id"])
                w8(ws, GAMESTATE + 0x1EF8 + 0x4DD, spec.get("subarea", 0))
            if "movie_id" in spec:
                w8(ws, CONFIG + 0x7D, 0xFF if spec.get("clear_data") else spec["movie_id"])
                w8(ws, SCRIPTOBJ + 0x688 + 1, spec["movie_id"])
            trigger_mode(ws, spec["mode"], extra_c30=spec.get("extra_c30", 0))
            if spec.get("clear_data"):
                # Wait until Mode 6 enters its active loop (sub >= 0x14), then jump to state 0x50 (Clear Data)
                for _ in range(40):
                    cur += 15
                    run.run_to(cur)
                    if r16(ws, CONFIG + 4) >= 0x14:
                        break
                w16(ws, CONFIG + 4, 0x50)
            elif spec.get("movie_wait"):
                # Wait until Mode 6 reaches movie playback (sub >= 0x20)
                for _ in range(60):
                    cur += 15
                    run.run_to(cur)
                    if r16(ws, CONFIG + 4) >= 0x20:
                        break
            settle = spec.get("settle", 240)
            cur = run_route(run, cur, f"{settle} -", shot_every=shot_every)
            if spec.get("route"):
                cur = run_route(run, cur, spec["route"], shot_every=shot_every)
            if spec.get("battle_result"):
                field_obj = r32(ws, 0x08AEBBE0)
                w32(ws, field_obj + 0x40000 - 0x7064, 1)
                w16(ws, CONFIG + 4, 0x46)
                cur = run_route(run, cur, "260 -", shot_every=shot_every)
        else:
            return f"{scene_name}: unknown kind {kind!r}"

        fin = run.shot(str(out.resolve() / "final.png"))
        if psp.blank(fin):
            return f"{scene_name}: blank final frame ({out})"
        if flag is not None:
            addr, mask, want = flag
            got = r32(ws, addr) & mask
            if got != want:
                return f"{scene_name}: RAM flag {addr:#x}&{mask:#x} = {got:#x}, want {want:#x} ({out})"
        if save_state:
            run.save_state(str(save_state))
        return None
    except Exception as e:
        return f"{scene_name}: {e} ({out})"
    finally:
        if not at_title:
            run.close()


def same_picture(out_dir, names):
    by = {}
    for name in names:
        p = Path(out_dir) / f"{name}.png"
        if p.is_file():
            by.setdefault(p.read_bytes(), []).append(name)
    return [g for g in by.values() if len(g) > 1]


def verify_save_case(iso, sav_dir, out_dir):
    """Cold-boot an edited save folder with EncryptSave=False and prove Continue loads it cleanly."""
    sav = Path(sav_dir)
    if not (sav / "DATA.BIN").is_file():
        # allow passing parent dir containing NPJH50535DATA00
        subs = [d for d in sav.iterdir() if d.is_dir() and (d / "DATA.BIN").is_file()]
        if not subs:
            return f"save {sav}: no DATA.BIN found"
        sav = subs[0]
    data = (sav / "DATA.BIN").read_bytes()
    if not savemod.verify_checksum(data):
        return f"save {sav}: DATA.BIN checksum BAD before boot"
    want_mode, = struct.unpack_from("<I", data, savemod.OFF_MODE)
    want_potch, = struct.unpack_from("<I", data, savemod.OFF_POTCH)
    want_hero = savemod.get_name(data, savemod.OFF_HERO)

    out = Path(out_dir)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    ms = out / "memstick"
    psp.seed_saves(str(ms), str(sav))
    boot_txt = (ROOT / "tools/routes/boot.txt").read_text(encoding="utf-8")
    run = start_psp(iso, out, memstick=str(ms), extra=[f"--appendconfig={PLAIN_SAVE_INI}"])
    try:
        ws = run.ws
        cur = run_route(run, 0, boot_txt)
        # Title defaults to Continue (続きから) when a save exists: circle -> open Load dialog -> circle -> load -> circle
        cur = run_route(run, cur, "6 circle;120 -;6 circle;120 -;6 circle;260 -")
        # Dismiss tutorial popup if Home Base/Field shows one
        cur = run_route(run, cur, "6 circle;60 -")
        fin = run.shot("final.png")
        if psp.blank(fin):
            return f"save {sav.parent.name}: blank final frame ({out})"
        got_mode = r32(ws, GAMESTATE + 0x2790)
        got_potch = r32(ws, GAMESTATE + 0x1014)
        got_hero = ws.mem(GAMESTATE, 0x14).split(b"\x00")[0].decode("cp932", "replace")
        if got_mode != want_mode or got_potch != want_potch or got_hero != want_hero:
            return (f"save {sav.parent.name}: loaded state mismatch "
                    f"mode={got_mode}/{want_mode} potch={got_potch}/{want_potch} hero={got_hero!r}/{want_hero!r}")
        return None
    except Exception as e:
        return f"save {sav.parent.name}: {e} ({out})"
    finally:
        run.close()


def make_test_saves(base_dir, out_root):
    """Build 3 edited save cases from the game-written base save for --sav-cases."""
    base = Path(base_dir)
    if (base / "NPJH50535DATA00").is_dir():
        base = base / "NPJH50535DATA00"
    root = Path(out_root)
    cases = [
        ("test_world", ["--mode", "2", "--potch", "123456", "--level", "25", "--hero", "Hero"]),
        ("test_home", ["--mode", "3", "--potch", "654321", "--level", "50", "--hero", "BaseTest", "--all-items"]),
        ("test_stress", ["--mode", "2", "--stress"]),
    ]
    out_dirs = []
    for name, flags in cases:
        dest = root / name / "NPJH50535DATA00"
        if dest.parent.exists():
            shutil.rmtree(dest.parent)
        dest.parent.mkdir(parents=True, exist_ok=True)
        savemod.main(["edit", str(base), str(dest), *flags])
        out_dirs.append(str(dest.parent))
    return out_dirs


def cmd_make_base_save(iso, out_dir):
    """Cold-boot to World Map and save Slot 0 in-game under EncryptSave=False."""
    tmp = ROOT / "work/qa/_make_base_save"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    boot_txt = (ROOT / "tools/routes/boot.txt").read_text(encoding="utf-8")
    run = start_psp(iso, tmp, extra=[f"--appendconfig={PLAIN_SAVE_INI}"])
    try:
        ws = run.ws
        cur = run_route(run, 0, boot_txt)
        cur = run_route(run, cur, "6 up;60 -;6 circle;20 -")
        cur, ok = wait_ram(run, cur, GAMESTATE + 0x2790, 0xFFFFFFFF, 1, max_frames=300)
        if not ok:
            sys.exit("make-base-save: New Game did not enter mode 1")
        cur += 40
        run.run_to(cur)
        setup_warp_state(ws)
        w32(ws, GAMESTATE + 0x1014, 5000)
        trigger_mode(ws, 2)
        cur += 260
        run.run_to(cur)
        # START -> System -> Data Save -> Slot 0 -> confirm
        cur = run_route(run, cur, "6 start;60 -;6 up;45 -;6 circle;60 -;6 circle;120 -;6 circle;120 -")
    finally:
        run.close()
    src = tmp / "memstick/PSP/SAVEDATA/NPJH50535DATA00"
    if not (src / "DATA.BIN").is_file():
        sys.exit(f"make-base-save: save not written at {src}")
    assert savemod.verify_checksum((src / "DATA.BIN").read_bytes()), "game-written save checksum mismatch"
    dest = Path(out_dir) / "NPJH50535DATA00"
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest)
    print(f"base save written -> {dest}")
    savemod.cmd_info(dest)


def cmd_regen(a):
    rows = read_scenes(a.scenes)
    if a.only:
        want = set(a.only.split(","))
        rows = [r for r in rows if r[0] in want]
        if not rows:
            sys.exit(f"no scenes matched --only {a.only!r}")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    iso = Path(a.rom)
    script_mtime = max(os.path.getmtime(iso), os.path.getmtime(__file__), os.path.getmtime(a.scenes))

    def job(row):
        name, addr, mask, val, frames = row
        done_state = out / f"{name}.ppst"
        done_png = out / f"{name}.png"
        run_dir = out / "_run" / name
        stamp = run_dir / "scene.txt"
        if (a.resume and done_state.is_file() and done_png.is_file()
                and os.path.getmtime(done_state) >= script_mtime
                and stamp.is_file() and stamp.read_text(encoding="utf-8") == repr(row)):
            return None
        tmp_state = run_dir / f"{name}.ppst"
        miss = execute_scene(iso, name, run_dir, flag=(addr, mask, val), save_state=tmp_state,
                             god=a.god, noenc=a.noenc, fast=a.fast)
        if miss:
            return miss
        if not tmp_state.is_file():
            return f"{name}: no savestate written"
        shutil.move(str(tmp_state), str(done_state))
        shutil.copy2(str(run_dir / "final.png"), str(done_png))
        stamp.write_text(repr(row), encoding="utf-8")
        return None

    jobs = max(1, min(a.jobs, 4))  # PPSSPPHeadless cap: 4 (emulator-qa.md)
    misses = []
    with ThreadPoolExecutor(jobs) as ex:
        futs = {ex.submit(job, r): r[0] for r in rows}
        for idx, fut in enumerate(as_completed(futs), 1):
            name = futs[fut]
            res = fut.result()
            print(f"[{idx}/{len(rows)}] {name}: {'ok' if res is None else res}", flush=True)
            if res is not None:
                misses.append(res)

    dups = same_picture(out, [r[0] for r in rows])
    for g in dups:
        misses.append(f"identical proof shots: {', '.join(g)}")

    sav_dirs = []
    if a.make_test_saves:
        sav_dirs.extend(make_test_saves(ROOT / "tests/saves/base", ROOT / "work/saves"))
    if a.sav_cases:
        for pat in a.sav_cases:
            found = sorted(glob.glob(pat))
            if not found:
                misses.append(f"--sav-cases matched nothing: {pat}")
            sav_dirs.extend(found)
    if sav_dirs:
        # Deduplicate while preserving order
        seen = set()
        sav_dirs = [d for d in sav_dirs if not (d in seen or seen.add(d))]
        with ThreadPoolExecutor(min(jobs, len(sav_dirs))) as ex:
            futs = {ex.submit(verify_save_case, iso, d, out / "_sav" / Path(d).name): d for d in sav_dirs}
            for idx, fut in enumerate(as_completed(futs), 1):
                d = futs[fut]
                res = fut.result()
                print(f"[sav {idx}/{len(sav_dirs)}] {Path(d).name}: {'ok' if res is None else res}", flush=True)
                if res is not None:
                    misses.append(res)

    if misses:
        print("\nFAILED:", file=sys.stderr)
        for m in misses:
            print(f"  - {m}", file=sys.stderr)
        sys.exit(1)
    print(f"ALL OK: {len(rows)} scenes" + (f" + {len(sav_dirs)} save cases" if sav_dirs else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_reg = sub.add_parser("regen")
    p_reg.add_argument("scenes", type=Path)
    p_reg.add_argument("--rom", default=str(ROM))
    p_reg.add_argument("--out", default=str(ROOT / "work/states"))
    p_reg.add_argument("--jobs", type=int, default=3)
    p_reg.add_argument("--resume", action="store_true")
    p_reg.add_argument("--only", help="comma-separated subset of scenes to run")
    p_reg.add_argument("--god", action="store_true")
    p_reg.add_argument("--noenc", action="store_true")
    p_reg.add_argument("--fast", action="store_true")
    p_reg.add_argument("--make-test-saves", action="store_true", help="build 3 edited saves from tests/saves/base and boot-check them")
    p_reg.add_argument("--sav-cases", action="append", default=[], help="glob of edited save folders to cold-boot and verify")

    p_run = sub.add_parser("run")
    p_run.add_argument("scene", choices=sorted(SCENES))
    p_run.add_argument("--rom", default=str(ROM))
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--god", action="store_true")
    p_run.add_argument("--noenc", action="store_true")
    p_run.add_argument("--fast", action="store_true")
    p_run.add_argument("--shot-every", type=int, default=0)
    p_run.add_argument("--save-state")

    p_base = sub.add_parser("make-base-save")
    p_base.add_argument("--rom", default=str(ROM))
    p_base.add_argument("--out", default=str(ROOT / "tests/saves/base"))

    a = ap.parse_args(argv)
    if a.cmd == "regen":
        cmd_regen(a)
    elif a.cmd == "run":
        miss = execute_scene(a.rom, a.scene, a.out, save_state=a.save_state,
                             god=a.god, noenc=a.noenc, fast=a.fast, shot_every=a.shot_every)
        if miss:
            sys.exit(miss)
        print(f"ok: {a.scene} -> {a.out}")
    elif a.cmd == "make-base-save":
        cmd_make_base_save(a.rom, a.out)


if __name__ == "__main__":
    main()
