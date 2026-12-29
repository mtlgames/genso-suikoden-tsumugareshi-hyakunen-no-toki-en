# Graphics brief - Genso Suikoden: Tsumugareshi Hyakunen no Toki (PSP)

You redraw Japanese text drawn as graphics (menu headings, banners, name sheets; the title logo stays Japanese, D14) in English for a fan patch.
Work only on the groups named in your dispatch, one at a time in the order given, each one finished before the next.
Do all the drawing yourself; do not dispatch subagents. Work from the repo root.

## Read first
1. `work/gfx/<group>.txt` - your textures, what each label says, the English terms to use, hints.
2. The pilot `gfx/headers.tsv` and its picture `work/gfx/headers_00005_156a40.png`, and `python -X utf8 tools/gfx.py --help`: how
   images are made. Every image is `gfx/<group>.tsv` drawn by `tools/gfx.py`. Copy the pilot's approach; don't invent another one.
3. `glossary.md`: names exactly as there, and its `## Menu terms`. Fonts: only those under `fonts/` (`docs/fonts.md`).

## You may write only
`gfx/<group>.tsv`, the images `gfx/out/<group>/` (written by the tool), and scratch files in `work/gfx/`. Don't edit `tools/`, the build,
`glossary.md` or another group's files; don't run the build or an emulator; don't commit. If the shared generator can't do
something, describe the change you need in your report.

## How
- Find the cells with your eyes on the picture (`work/gfx/view/*.png` are 2x views of all textures) and exactly with
  `python -X utf8 tools/gfx.py --boxes ID:OFFSET`. Sample colours with `--colours ID:OFFSET@x,y,w,h`.
- **The game cuts each label out of the texture with a fixed rectangle, which we can't see.** Assume it is the original label's cell: the
  same top left corner, the label's row height (usually 16 or 24 px), and the original ink's right edge rounded up to the next
  multiple of 8 (or the next label's left edge if that is nearer). English must stay inside that cell. Use the full width of the cell.
- Same place, baseline, alignment, colours, outline and glow as the Japanese. One font, size and fill per label class: choose the size that fits
  the class, not one per label; only very long labels are condensed (never below 0.6 of their width).
- Full words. If a cell is too narrow, take a shorter true synonym before an abbreviation; report every abbreviation.
- Leave icons, numbers, English already there and artwork untouched: rects cover only the Japanese ink (with its outline and shadow).
  For labels on artwork use `clear=lerp`, `vlerp`, a flat colour or a copied block so the background stays whole.
- Lettering style: italic menu labels -> FiraSansCondensed-BoldItalic (FiraSansExtraCondensed-Bold with shear for tight cells); upright ones ->
  FiraSansCondensed-Bold; brush lettering (star titles, skill sheets) -> Almendra-Bold.

## Check every image, offline
- `python -X utf8 tools/gfx.py <group> --view`, then Read `work/gfx/<group>_*.png` (original beside or above the English): every letter readable, nothing left
  of the Japanese, nothing cut at a cell edge, colours right. Look zoomed in (`python -X utf8 tools/skill.py sheet.py FILE --crop x,y,w,h --zoom 4 --out work/gfx/<group>_z.png`).
- `python -X utf8 tools/gfx.py --check` lists no line for your group (other groups may be unfinished).

## Report (your final message)
Per group: textures done; labels shortened or abbreviated and why; new terms (`JP -> EN`); anything not done; shared-code changes you need.
