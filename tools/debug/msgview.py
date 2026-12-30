"""Dialogue string viewer for Genso Suikoden: Tsumugareshi Hyakunen no Toki (PSP).

Boots cold (or loads a dialogue savestate) and renders any script or EBOOT string IDs through the game's
own dialogue box (RAM 0x08A6CC68 = scriptObj+0x788), saving screenshots, a contact sheet, and TEXT <id>
coverage logs for textcover.py.

    python -X utf8 tools/debug/msgview.py --rom ISO --out work/qa/msgview --ids 14:0,15:0,54:0 --sheet
    python -X utf8 tools/debug/msgview.py --rom ISO --out work/qa/msgview --state work/states/prologue_dlg.ppst --ids 54:0-5 --sheet
    python -X utf8 tools/debug/msgview.py --rom ISO --out work/qa/msgview --ids 14:0,15:0,54:0 --verify-distinct
"""
import argparse
import base64
import hashlib
import json
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import archive  # noqa: E402
from paths import ROM, ROOT  # noqa: E402
from skill import SCRIPTS, SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import psp  # noqa: E402

GAMESTATE = 0x08A69C90
CONFIG = 0x08A69BC4
SCRIPTOBJ = 0x08A6C4E0
DLG_BUF = SCRIPTOBJ + 0x788          # 0x08A6CC68 (332 bytes, NUL-terminated cp932)
DLG_BUF_MAX = 0x14B
DLG_CHAR_POS = SCRIPTOBJ + 0x8D4     # 0x08A6CDB4 (u16; 0xFFFF = show full string immediately)
DLG_SPEAKER = SCRIPTOBJ + 0x438      # 0x08A6C918 (u16 character ID)
DLG_FLAGS = SCRIPTOBJ + 0x974        # 0x08A6CE54 (bit 5 = 0x20 active dialogue/event)
DLG_CROP = "0,164,480,108"           # dialogue box + speaker plate crop


def _w16(ws, addr, val):
    ws.call("memory.write", address=addr, base64=base64.b64encode(struct.pack("<H", val & 0xFFFF)).decode())


def _wbytes(ws, addr, data):
    ws.call("memory.write", address=addr, base64=base64.b64encode(data).decode())


def _r32(ws, addr):
    return struct.unpack("<I", ws.mem(addr, 4))[0]


def start_psp(iso, out, state=None, extra=(), retries=4):
    emu = psp.find_emu(None)
    last_err = None
    for attempt in range(retries):
        try:
            return psp.Run(emu, str(iso), str(out), state=state, extra=extra)
        except RuntimeError as e:
            last_err = e
            if attempt + 1 < retries:
                time.sleep(5)
    raise last_err


def run_route(run, cur, route_str):
    for n, keys in psp.parse_route(route_str):
        run.press(keys)
        cur += n
        run.run_to(cur)
    run.press(set())
    return cur


def boot_to_dialogue(run):
    """Cold-boot the ISO all the way to the first in-engine dialogue box (script 54, map 136)."""
    cur = run_route(run, 0, (ROOT / "tools/routes/newgame.txt").read_text(encoding="utf-8"))
    # Skip opening movies (hold start ~30 frames) and advance until dialogue buffer is populated and active
    for _ in range(18):
        flg = _r32(run.ws, DLG_FLAGS)
        buf0 = run.ws.mem(DLG_BUF, 2)
        if (flg & 0x20) and buf0[0] != 0:
            break
        cur = run_route(run, cur, "30 start;90 -;6 circle;90 -")
    else:
        raise RuntimeError("cold boot never reached an active dialogue box")
    # Ensure full text is shown so box is open and stable
    _w16(run.ws, DLG_CHAR_POS, 0xFFFF)
    cur += 10
    run.run_to(cur)
    return cur


def load_script_messages(script_id, data_dat=None):
    """Return list of cp932 strings from data.dat script entry h[7]."""
    if data_dat:
        with open(data_dat, "rb") as f:
            plain = archive.unpack(archive.read(f, archive.table(f)[script_id]))
    else:
        plain = archive.unpacked(script_id)
    h =struct.unpack_from("<11I", plain, 0)
    off = h[7]
    cnt, = struct.unpack_from("<I", plain, off)
    if cnt == 0:
        return []
    offs = struct.unpack_from(f"<{cnt}I", plain, off + 4)
    pool = off + 4 + cnt * 4 + 4
    psz, = struct.unpack_from("<I", plain, off + 4 + cnt * 4)
    out = []
    for i in range(cnt):
        a = pool + offs[i]
        b = pool + (offs[i + 1] if i + 1 < cnt else psz)
        out.append(plain[a:b].rstrip(b"\x00").decode("cp932", "replace"))
    return out


def load_eboot_string(idx, elf_path=None):
    elf = Path(elf_path or (ROOT / "work/re/EBOOT.ELF")).read_bytes()
    va, = struct.unpack_from("<I", elf, 0x2585D0 + idx * 4)
    off = va + 0xC0
    end = elf.find(b"\x00", off)
    return elf[off:end].decode("cp932", "replace")


def parse_id_specs(specs, data_dat=None):
    """Accept JSON row ids alongside the original bank:index syntax."""
    cache = {}
    sources = {}
    items = []
    for chunk in specs:
        for tok in chunk.split(","):
            tok = tok.strip()
            if not tok:
                continue
            head, sep, rest = tok.partition(":")
            if not sep:
                if not sources:
                    for path in (ROOT / "script").glob("*.json"):
                        for row in json.loads(path.read_text("utf-8")):
                            sources[row["id"]] = row["jp"]
                if tok not in sources:
                    raise ValueError(f"unknown script id {tok!r}")
                from extract import codec
                items.append((tok, codec().encode(sources[tok]).decode("cp932")))
                continue
            if "-" in rest:
                lo_s, hi_s = rest.split("-", 1)
                indices = range(int(lo_s, 0), int(hi_s, 0) + 1)
            else:
                indices = [int(rest, 0)]
            if head.lower() == "eboot":
                for idx in indices:
                    items.append((f"eboot_{idx:04d}", load_eboot_string(idx)))
            else:
                sid = int(head, 0)
                if sid not in cache:
                    cache[sid] = load_script_messages(sid, data_dat=data_dat)
                msgs = cache[sid]
                for idx in indices:
                    items.append((f"s{sid:02d}_{idx:04d}", msgs[idx]))
    return items


def expand_vars(text, hero="主人公", army="解放軍", home="湖の砦"):
    return (text.replace("@PLYER", hero)
                .replace("@MYGROUP", army)
                .replace("@MYHOMENM", home))


def viewer_bytes(text):
    # Python's cp932 emits ED 95 for 﨑. The game only draws the FA B1 form.
    return b"\xfa\xb1".join(part.encode("cp932", errors="replace") for part in text.split("﨑"))


def show_strings(iso, out_dir, items, *, state=None, speaker=None, hero="主人公", army="解放軍", home="湖の砦",
                 frames_per=6, sheet=False, crop=False, verify_distinct=False):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    run = start_psp(iso, out, state=state)
    shots = []
    log_lines = []
    try:
        if state:
            cur = 10
            run.run_to(cur)
        else:
            cur = boot_to_dialogue(run)
        if speaker is not None:
            _w16(run.ws, DLG_SPEAKER, speaker)
        for label, text in items:
            rendered = expand_vars(text, hero=hero, army=army, home=home)
            raw = viewer_bytes(rendered)[:DLG_BUF_MAX] + b"\x00"
            _wbytes(run.ws, DLG_BUF, raw)
            _w16(run.ws, DLG_CHAR_POS, 0xFFFF)
            cur += frames_per
            run.run_to(cur)
            shot_name = f"m_{label}.png"
            shot_path = Path(run.shot(shot_name))
            if psp.blank(str(shot_path)):
                raise RuntimeError(f"blank shot for {label}")
            shots.append((label, shot_path))
            log_lines.append(f"TEXT {label}")
    finally:
        run.close()

    (out / "log.txt").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    if verify_distinct:
        hashes = {}
        for label, p in shots:
            h = hashlib.sha1(p.read_bytes()).hexdigest()
            if h in hashes:
                raise RuntimeError(f"duplicate frame: {label} matches {hashes[h]} (string viewer did not update box)")
            hashes[h] = label

    if sheet and shots:
        cmd = [sys.executable, "-X", "utf8", f"{SCRIPTS}/sheet.py",
               *(str(p) for _, p in shots), "--out", str(out / "sheet.png"), "--cols", "2"]
        if crop:
            cmd += ["--crop", DLG_CROP, "--zoom", "2"]
        else:
            cmd += ["--div", "1"]
        r = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            raise RuntimeError(f"sheet.py failed ({r.returncode})")
    return shots


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", default=str(ROM), help="ISO to boot (default: original ROM)")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--state", help="optional dialogue savestate (omit for cold boot)")
    ap.add_argument("--ids", action="append", default=[], help="JSON id, SCRIPT:IDX, SCRIPT:LO-HI or eboot:IDX, comma-separated")
    ap.add_argument("--english", action="store_true", help="show the laid-out English of the JSON ids, colours dropped")
    ap.add_argument("--text", action="append", default=[], help="literal text string(s) to display")
    ap.add_argument("--speaker", type=int, help="override speaker character ID (u16)")
    ap.add_argument("--hero", default="主人公")
    ap.add_argument("--army", default="解放軍")
    ap.add_argument("--home", default="湖の砦")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--crop", action="store_true", help="crop contact sheet to the dialogue box at 2x")
    ap.add_argument("--verify-distinct", action="store_true", help="fail if any two rendered strings look identical")
    a = ap.parse_args(argv)

    if a.english:
        import english
        edits = english.edits()
        items = [(i, re.sub(r"@2[0-4]", "", edits[i].decode("cp932")).replace("@PLYER@PLYER", "@PLYER"))
                 for spec in a.ids for i in spec.split(",")]
    else:
        items = parse_id_specs(a.ids)
    for i, t in enumerate(a.text):
        items.append((f"lit_{i:02d}", t))
    if not items:
        sys.exit("pass at least one --ids or --text")

    shots = show_strings(
        a.rom, a.out, items, state=a.state, speaker=a.speaker, hero=a.hero, army=a.army, home=a.home,
        sheet=a.sheet, crop=a.crop, verify_distinct=a.verify_distinct,
    )
    print(f"msgview ok: {len(shots)} strings -> {a.out}")


if __name__ == "__main__":
    main()
