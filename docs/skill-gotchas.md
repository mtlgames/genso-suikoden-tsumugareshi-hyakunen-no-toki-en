# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- `references/emulator-qa.md` §PPSSPP: some PSP games skip the opening movie only on a held Start (30 frames worked, 6 did not); try a long press before waiting the movie out.
- `references/emulator-qa.md` §PPSSPP: the debugger's `cpu.resume` sends no reply, so `psp.py`'s `WS.call("cpu.resume")` times out; send it with `_send` and wait for `cpu.stepping`.
- `references/platform-psp.md`: `gim.py` (`to_rgba`) fails with `bpp None` on one GIM of this game, and `showgim.py` then stops on it.
- `references/emulator-qa.md` §PPSSPP: under heavy multi-repo host load, `PPSSPPHeadless` can fail at startup with `Memory init failed` before opening the debugger port; wrap `psp.Run(...)` in a short retry loop (3-4 attempts, 5 s sleep).
- `references/platform-psp.md` — `iso9660.patch` appends an entire grown file. Moving a single asset in an 842 MB archive pushed this test image over 2 GB.
- `references/pipeline.md` §Identity — gzip member padding can contain arbitrary bytes. Here 49 of 2,328 chunks had non-CD padding, so preserve it with unchanged streams.
- `references/pipeline.md` §Extract — `tbl.py` interprets literal place suffixes like [15] as bytes. Leave the opening bracket unmapped so it decodes as [5B].
- `references/platform-psp.md` — The PSP font here has FA B1 for 﨑 and lacks Python cp932's ED 95. Prefer the game's mapping in both the table and viewer.
- `references/pipeline.md` §Marker — In Suikoden the 24-character wrap counts a single-byte letter just like a kanji. Generic text has separate measurement, pre-pass and draw branches, all three need the same stored-break policy.
- `references/emulator-qa.md` §PPSSPP — A native null access can generate a continuous stream of debugger events. A socket timeout alone may never fire, so use a wall-clock watchdog on the exact Run subprocess.
- `references/platform-psp.md` — The script object's +0x40C points at the message count, not the start of the script. Subtract h[7] before inspecting command offsets.
