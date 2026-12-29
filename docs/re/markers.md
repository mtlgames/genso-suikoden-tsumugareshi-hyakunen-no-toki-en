# Marker build and native width checks

Use `python -X utf8 tools/marker.py --tour` to rebuild `build/suikoden_tsumu_marker.iso` and take new proof shots.
Use `python -X utf8 tools/marker.py --verify` to check the existing ISO against newly generated
markers, validate the measured boxes and cold-boot that image in PPSSPPHeadless. The build
needs the pinned local ELF, the original disc, pyeboot and the shared skill. The regular
`build.py --identity` path is unchanged. Never distribute the marker disc.

The tour boots once, saves a fresh title state and forks native routes from that state.
For a single follow-up on the same build use `python -X utf8 tools/debug/box_tour.py options`
(or another route in `routes()`). Both the CLI check and follow-up probes reject old
proof. An unchanged ISO can reuse its successful smoke receipt, keyed to image, input
route and final screenshot. The original scenes in `work/states/` are separate.

## Insertion

- `tools/insert.py` reconstructs h[7], including the end offset, and moves h[8], h[9] and the
  file end by the same delta. The event commands and the variable and flag names stay intact.
  Empty banks stay on disc unchanged. The readback checks each changed script and the font
  against its unpacked bytes in the new disc.
- In the executable, only the slots being edited are available for allocation. The allocator
  packs the longest strings first, across all six banks. Protected and existing English
  strings keep their bytes and positions. Text consists of byte strings and can be unaligned.
  All pointers at a shared target are redirected together. Verify the full signed executable
  by reading it back through pyeboot. Pool space remains finite. A failure here is a request
  to extend storage, never a reason to truncate translated names.
- The 104 protected targets include the grids, kinsoku, blanks and sound or animation identifiers.
  Existing ASCII includes 17 script movie picker labels and 135 executable rows (e.g. NEW DATA,
  numeric formats and developer menus). These keep their original bytes. The marker only
  changes the 20,672 translation targets. The image may also show Japanese graphics, firmware
  text, the player's chosen name and the warp tool's placeholder name.
- `work/qa/marker/ids.tsv` maps tags back to source IDs. Scene markers omit the initial s.
  The exceptional compact tag [F37] is s15_0115 with both numbers in base 36, to leave room
  for two expanding names. ELF tags are zero-based base 36 row indices in the original bank.
  Prefixes H, P, C identify help, prompts and credits. Database tags have no prefix.
  Use the group and table to disambiguate. The drawn export expands controls for boxes.py.
  Rows ending in #2 test secondary uses. The translation JSON stays untouched.

## Drawing

The Latin font uses a sorted character table at ELF 0x1A3108, a parallel glyph index at
0x1A318B, byte widths at 0x1A3214 and halfword atlas x coordinates at 0x1A3296. The drawer
advances by max(1, floor(width * size / 18)) per ASCII byte (RAM 0x0894DE28). Dialogue
uses size 16 and most UI fields use 14. The original lacks three printable characters,
which came out as @ in the first torture shot. Three duplicate space entries now map them
to unused glyphs in the last row. The other Latin metrics are unchanged.

Original dialogue wraps at 24 glyphs, even when every character is narrow. A first-build
marker broke between “brow” and “n”. Item details wrapped at 12 and status skills at 10,
running into the footer. `insert.prewrapped` selects the existing 255 no-wrap case at both
script calls and takes the equivalent branches in the UI line count, draw and measurement
routines. Every change checks the original MIPS word first. Store explicit breaks and run
the pixel test on every translated string. Never rely on the game to break English words.
A 38-digit line and 28 Ws plus i!! both measure 380 px and fit beside the advance arrow.

## Phase 6 contract

Call `marker.group(row, index)` with the original zero-based index in each JSON file.
Use `widths.limits()` and `widths.check(audit, boxes)`, including the secondary cases in
`marker.generate`. A 94 px skill label fits the status view but touches the cost icon in
the command menu. Use 82 px for shared skills. The hunt record caption ends before the
time field, and the profile's legacy caption ends before its skill name. Full-width
Japanese uses one em. English should stick to the supported
printable ASCII, explicit newlines and original symbols and controls. Keep doubled name
tokens together. The estimator reserves six full cells for the hero, ten for group and home,
ten for %s and seven digits for an unpadded %d. Check the actual formats in context before
release. The visible player name alone does not give the maximum variable width.
Never exceed the original row count or the measured row count. The live dialogue copy
has 331 bytes plus NUL. Test any substantially longer translation in the native view.
The stress markers occupy 1,131,143 bytes across the scene banks before the unchanged
movie labels. The three-line dialogue test uses 136 visible characters plus two breaks.

The command stream is 16-byte records. Opcode 7 supplies speech, 9 a short centred notice,
10 the prompt before a choice. This separates 823 notices from speech. The choice group
includes 440 diamond strings plus 12 short unmarked options in scripts 59 and 60. To measure
the native choice list, replay the three records at script 54 offset 0x21BC in place of
the second speech in RAM. For the actual battle, wait one frame in place of subsequent
speech until the boars appear. Neither probe alters the disc.

Home-base tests use bit 23 for the stone tablet. The expanded home list uses HPNT
and MEMBER_IN bits before entry. The fifth destination [1VF] is hunting.
The shorter default list's last entry [1V7] is a workshop without staff. Trying to
use it with zero staff accesses address zero at PC 0x088F9BB8, reproduced on both
the original and first markers. This is a debug setup problem. Set up members
before warping rather than using the empty workshop as a test of hunting.

## Menu boxes measured with English text (phase 6)

`tools/debug/pilot.py` builds `build/pilot.iso`: the English menu text in the ELF, with the long groups (database,
help, credits) cut to "-" because they do not fit the pools yet. `--set ID=TEXT` tries other labels. Take shots with
`tools/debug/warp.py run SCENE --rom build/pilot.iso --out DIR`; the ones behind these widths are in `work/qa/labels/`.

- Facility ribbons and the header tabs grow with their longest label. The ribbons of the main menu and of the plan list
  are fixed: their points end at about x137 and x150. The banner on the world map holds about 144 px and does not clip.
- The game asks for menu strings by number, in one table of pointers at file address 0x258510, so a string's index tells
  who draws it. No code asks for 1957-1973, the job names: the screens draw the art of 5:15b140 instead.
- The settings page draws the art of 5:15b140 for its labels; the marker tour shows none of the strings e199ec0-e199f14 there.
- A label that stands both in the art and in the text must have one English: `tools/gfx.py --check` compares them, and
  the intended differences are in `docs/shared-terms.tsv`.

## Coverage limits

The gate checks the extracted targets and the measured views in docs/boxes.tsv.
One representative per layout cannot establish reachability or fit for every event, every
combination of footer hints, debug-only text or code-built string. Some short database
captions have identical art in the native UI (stars, jobs, stat captions and totals).
Check their graphics separately against docs/re/graphics.md. Re-tour the real English with
stress saves, including playback and text on install, before release.
