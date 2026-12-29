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

## Phase 7 re-review (2026-12-30): turns, speakers, spellings

`speech.tsv` now lists one row per turn with its speaker and its cue (or line of a shared cue), and the check holds
the cues to that. Rechecked against the frames, the Demucs voice stem and pitch:

- 3055 86.6 Gino's "Hey..." and the Hero's reply; 3056 19.5 split at the pause (Hero, Myra); 3059 23.8 two lines.
- 3057 49.45: "Teacher!" removed. The voice stem gives no words for the first call (laughter or "ah"; Myra smiles with
  her mouth open), so it reads "Wow!" before the Hero's "That's amazing...". A call to her father, as the reviewer
  heard it, could not be confirmed.
- Speakers: Myra in 3056 85.8, 3057 39.1, 67.7, 69.0 and 3058 3.8; Ilia in 3056 56.9; "Aaron-sama, look!" is a woman's
  voice, marked `Rochelle?`.
- Japanese fields respelled to the script's 頭領, 政, 森羅宮, 光葉騎士団 and トルギア; `heard.tsv` keeps the raw output.

## Phase 7 third review (2026-12-30): emptied turns

- The check compares each turn's Japanese with `speech.tsv` word for word and wants English for it, so a turn emptied
  behind its dash or its `／` fails.
- 3057 49.45: the cry before the Hero's すごい has no words, so it is a `skip` (D18). "Wow!" is gone and "That's
  amazing..." starts with his voice at 50.60.
- Seven Japanese fields now read as `heard.tsv` has them, and two stutters no transcript pass heard are gone
  (3055 28.49 "Even here...", 3056 56.86 "Yes...").

In game, before the third review: `tools/debug/movies.py` shot all 125 cues in PPSSPP on the built image, and the sheets show each cue's text.
