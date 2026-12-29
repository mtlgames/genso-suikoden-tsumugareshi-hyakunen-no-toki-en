# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| Entry 5 Latin atlas | Original disc, 0x6A700 | Original game | Only as a delta against the dump | Dialogue, credits and UI | Original proportional metrics |
| `tools/insert.py` (`latin_atlas`) | Three strokes drawn for this project | Same as repo | Yes | Backslash, caret and grave accent | Blank slots 116–118, no external font |
| `fonts/FiraSansCondensed/*.ttf` (Condensed Medium, Bold, Bold Italic; Extra Condensed Bold) | github.com/mozilla/Fira | OFL 1.1 (`OFL.txt` beside it) | Yes | Medium: all game text (`tools/latin.py`); the others: menu labels (`gfx/`) | Rendered to the game's 18 px cells; font files unchanged |
| `fonts/Almendra/Almendra-Bold.ttf` | Google Fonts, Ana Sanfelippo | OFL 1.1 (`OFL.txt`) | Yes | Star titles and skill sheets (`gfx/sheets.tsv`) | None |
| `fonts/Cinzel/Cinzel-wght.ttf` | github.com/NDISCOVER/Cinzel | OFL 1.1 (`OFL.txt`) | Yes | Nothing now: it drew an English title logo that was dropped (D14) | None |
