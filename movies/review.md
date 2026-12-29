# Independent review of the movie inventory and subtitles

Reviewer: codex (read-only), 2026-12-30, over `speech.tsv`, `subs.tsv` and the raw transcripts in `heard.tsv`.
17 findings: 0 Critical, 4 Important, 13 Minor. Nobody re-reviewed the edits made from them.

| Movie, time | Severity | Outcome |
|---|---|---|
| 3055 68.6-75.8 | Important | fixed: both lines are Myra's, "I can fight" |
| 3055 86.6 | Important | fixed: speaker is the Hero |
| 3055 94.3 | Important | fixed: speaker is the Hero |
| 3056 66.8 | Important | fixed: ルガト・ルガム, "Lugat Lugam" |
| 3053 27.1 | Minor | fixed: reworded |
| 3054 24.4 | Minor | fixed: starts 24.97 |
| 3055 7.8 | Minor | kept unsubtitled: a gasp, listed as a skip |
| 3055 46.6 | Minor | fixed: "Enough, Gino!" |
| 3055 97.4 | Minor | fixed: "That's right!" |
| 3057 51.1 | Minor | fixed: starts 51.80 |
| 3057 96.2 | Minor | skip: effects over the closing shot, word probability near zero |
| 3060 17.7 | Minor | fixed: chant follows the inventory reading |
| 3060 26.7 | Minor | skip: a cry; a re-run heard no words |
| 3060 33.4 | Minor | skip: panting over effects; a re-run heard no words |
| 3060 53.1 | Minor | skip: word probability near zero, the shot shows monsters only |
| 3063 11.0 | Minor | fixed: レイロ, "reiro" |
| 3064 6.9 | Minor | fixed: "won't come out unscathed" |

In game: `tools/debug/movies.py` shot all 124 cues in PPSSPP on the built image, and the sheets show each cue's text.
