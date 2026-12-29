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
- `references/pipeline.md` §Marker — English menu and database text can overflow the executable's own string pools even when every line fits its box (here 156 KB into 131 KB). Compare total bytes with the pool size at the end of phase 5, not in phase 7.
- `references/platform-psp.md` — This engine truncates `advance * size / cell`, so a font drawn at the size its advances assume has touching letters. Draw the glyphs slightly smaller than the advances.
- `references/translation.md` §Review — Asking the codex reviewer for a ready replacement line per finding makes fixing Minors as cheap as Importants: read them, drop the ones that break a ruling, apply the file with `batches.py fix`.
- `references/translation.md` §Review — Reviewers suggest new wording for terms and stage directions one batch at a time. Check each against the glossary, and grep for the old form elsewhere before applying it.
- `assets/batches.py` — `write_doc` should keep the extractor's JSON indent. A different indent turned 25,000 changed lines into 277,000 in the first diff.
- `references/graphics.md` §Parallel redraws — Give each graphics agent its own scratch folder; shared preview names overwrite each other.
- `assets/batches.py` — If rows with the same Japanese share one English through a leader, the writer must still keep an edit made to one of them, and read every line back after saving. Silent propagation threw away three context fixes that the review records called applied.
- `references/translation.md` §Review — Bind each story review to a hash of the text it read, and record an outcome per Important finding. Counts of "fixed" lines hid rejected fixes and a report that was recorded before it was complete.
- `references/translation.md` §Review — Compare a record of what a review flagged with the text it read. Five hashes taken after a later edit let rejected lines back in through a green gate. Keep every review's input, and test the gate by restoring each rejected line.
- `references/translation.md` §Review — Close an open Minor only from the edit record of the review that rewrote its line. A sweep after each review credited 38 rewrites to one that had changed nothing.
- `references/translation.md` §Story pass — Script files are not in play order. A table of event ranges in play order, with alternative branches marked, found sequence errors that file order had hidden.
- `references/graphics.md` §Edit and re-import — Compare the English of labels that are both art and menu text by script: reviewers of either half see only one of the two.
- `references/platform-psp.md`: ATRAC3plus voice in a movie can be taken straight from private stream 0xBD (skip 4 bytes per PES payload, strip each frame's 8-byte `0F D0` header, wrap in a WAVEFORMATEXTENSIBLE RIFF); ffmpeg decodes it, so no emulator recording is needed (`tools/movie_audio.py`).
- `references/translation.md` §Voiced FMV: faster-whisper 1.2.1 fails to open files with PyAV 19 (pass samples decoded by ffmpeg) and needs the `nvidia-cublas-cu12` / `nvidia-cudnn-cu12` wheels on PATH; a voice-filtered and an unfiltered pass together caught far more lines than either.
- `references/platform-psp.md`: art labels can be clipped by per-sprite rectangle tables in the EBOOT that keep the Japanese width; widen those records to the English ink (`tools/sprites.py`).
- `references/platform-psp.md`: a PRX can take more text in a third PT_LOAD inserted before the relocation header (phdr index 2, pointers' relocations retargeted to it); pyeboot signs it and PPSSPP loads it (`tools/insert.py`).
- `references/pipeline.md` §Checks: a gate that reads back only the entries the writer returned passes a build that dropped a whole scene, texture or movie. Derive the required entry list from the original (scene banks, graphics survey, voiced movies) and compare each one's content with the approved source.
- `references/translation.md` §Voiced FMV: two Whisper passes on the full mix still dropped spoken lines and timed others seconds early. Split the voice with Demucs first, transcribe each voiced interval on its own, keep that list as an inventory, and make the subtitle check hold every cue to it in both directions (`movies/speech.tsv`, `tools/subtitles.py`).
- `references/pipeline.md` §Checks: reading the build back against the writer's own buffers audits nothing. Declare the allowed ranges from the original alone and log each write (`tools/audit.py`, `tools/writes.py`).
- `references/platform-psp.md`: compare every grown resource with the size of the buffer it is loaded into (find the load address and the next one in the code). Here one English script was 20 KB over its 256 KB buffer, loaded fine, and would have been overwritten by the next event picture.
- `references/pipeline.md` §Checks: a suffix the game appends to a typed name can overrun the name's buffer in English. Look for strcat after the name entry and lower the letter limit.
- `references/emulator-qa.md` §Debug tool: the best string viewer is the event interpreter itself: replace a live event's command list with only the script's message records and let the game format, name and draw them.
- `references/graphics.md` §Survey: after the redraws, search every archive entry for the original pixels of each redrawn texture (64-byte pieces). Two whole sheets had a second copy in map entries, still Japanese in the game.
- `references/emulator-qa.md` §Hooks: PPSSPP's `cpu.breakpoint.add` with log=True and enabled=False sends no log events in the headless fork; a small stub in volatile memory (0x08700000) that sets a byte per string number works at full speed.
- `references/translation.md` §Checks: letters or numbers the code appends to names ("Soldier BoarA") need a space in English; look for `addiu rX, rX, 0x41`.
