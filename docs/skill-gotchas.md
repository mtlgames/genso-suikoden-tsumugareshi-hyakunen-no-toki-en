# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- `references/emulator-qa.md` §PPSSPP: some PSP games skip the opening movie only on a held Start (30 frames worked, 6 did not); try a long press before waiting the movie out.
- `references/emulator-qa.md` §PPSSPP: the debugger's `cpu.resume` sends no reply, so `psp.py`'s `WS.call("cpu.resume")` times out; send it with `_send` and wait for `cpu.stepping`.
- `references/platform-psp.md`: `gim.py` (`to_rgba`) fails with `bpp None` on one GIM of this game, and `showgim.py` then stops on it.
- `references/emulator-qa.md` §PPSSPP: under heavy multi-repo host load, `PPSSPPHeadless` can fail at startup with `Memory init failed` before opening the debugger port; wrap `psp.Run(...)` in a short retry loop (3-4 attempts, 5 s sleep).
