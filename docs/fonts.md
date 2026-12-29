# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| Entry 5 Latin atlas | Original disc, 0x6A700 | Original game | Only as a delta against the dump | Dialogue, credits and UI | Original proportional metrics |
| `tools/insert.py` (`latin_atlas`) | Three strokes drawn for this project | Same as repo | Yes | Backslash, caret and grave accent | Blank slots 116–118, no external font |
