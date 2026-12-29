"""Cold-boot measurement screens and run follow-up probes on those states."""
import shutil
import sys
from threading import Timer

import warp
from measure import BUILD, ROOT, TOUR, glyphs, measure

SCENES = ("prologue_dlg", "name_entry", "world_map", "home_facilities", "shop_item",
          "menu_main", "menu_status", "menu_plan", "menu_items", "menu_adventure",
          "menu_rulebook", "clear_data", "credits")

CIRCLE = "6 circle;120 -"
ROOM = "6 circle;60 -;6 up;25 -;6 circle;120 -"
ROSTER = "write=0x08a6c4f6:8200f8ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"


def routes():
    return {
        "font": ("prologue_dlg", ["140 -"] + ["text=" + line for line in glyphs()] + ["long-name"]),
        "options": ("prologue_dlg", ["choice", "6 circle;90 -", "6 circle;90 -"]),
        "detail": ("menu_status", ["6 right;60 -"] * 2),
        "purchase": ("shop_item", ["6 circle;60 -"] * 2),
        "system": ("menu_main", ["6 up;30 -;6 circle;60 -", "6 circle;100 -", "6 circle;100 -"]),
        "home": ("home_facilities", ["6 circle;90 -"] * 2),
        "hunt": ("name_entry", ["unlock", "6 down;30 -;" * 4 + ROOM] + [CIRCLE] * 10),
        "room0": ("home_facilities", ["6 down;30 -;" + ROOM, CIRCLE, CIRCLE]),
        "room2": ("home_facilities", ["6 down;30 -;6 down;30 -;" + ROOM, CIRCLE, CIRCLE]),
        "bio0": ("home_facilities", [ROSTER, "6 down;30 -;" + ROOM + ";" + CIRCLE, CIRCLE, CIRCLE]),
        "last": ("credits", ["write=0x8a69c44:ffffffffffffffffffffffffff0f0000", "80 -",
                             "write=0x8a69bd4:6a", "200 -", "400 -", "500 -", "600 -"]),
        "fight": ("prologue_dlg", ["battle"] + ["250 -"] * 6 + ["6 circle;100 -"] * 6
                  + ["6 circle;40 -"] * 5 + ["45 -"] * 6),
    }


def regenerate(run):
    flags = {n: (a, m, v) for n, a, m, v, _ in warp.read_scenes(ROOT / "tools/debug/scenes.tsv")}
    title = TOUR / "title.ppst"
    warp.run_route(run, 0, (ROOT / "tools/routes/boot.txt").read_text("utf8"))
    run.save_state(str(title))
    for name in SCENES:
        run.ws.call("game.state.load", path=str(title), wait=True)
        run.base = run.ws.call("cpu.status")["us"]
        run.keys = None
        folder = TOUR / "_run" / name
        error = warp.execute_scene(BUILD, name, folder, flag=flags[name],
                                   save_state=TOUR / f"{name}.ppst", at_title=run)
        if error:
            raise RuntimeError(error)
        shutil.copyfile(folder / "final.png", TOUR / f"{name}.png")
        print(name, "OK", flush=True)
    if warp.same_picture(TOUR, SCENES):
        raise RuntimeError("duplicate marker scene")


def tour(names):
    jobs = routes()
    TOUR.mkdir(parents=True, exist_ok=True)
    run = warp.start_psp(BUILD, TOUR)
    run.ws.s.settimeout(180)
    print(f"tour pid {run.p.pid}", flush=True)
    timer = Timer(1200, run.p.kill)
    timer.start()
    try:
        if not names:
            regenerate(run)
        for name in names or jobs:
            scene, steps = jobs[name]
            measure(scene, steps, name, session=run)
    finally:
        timer.cancel()
        run.close()


if __name__ == "__main__":
    tour(sys.argv[1:])
