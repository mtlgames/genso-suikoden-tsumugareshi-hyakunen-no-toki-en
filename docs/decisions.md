# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D9 come from the owner's standing answers for unattended runs (2026-12-27).

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-27 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western name order (given name first) |
| D2 | 2026-12-27 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-27 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-27 | Abbreviations | engine work first (default), abbreviate | Skill default: full names and terms, engine work first; abbreviate only as a flagged last resort |
| D5 | 2026-12-27 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); keep the original Japanese logo only if it has no official English version |
| D6 | 2026-12-27 | Specs and plans | need approval, pre-approved | Pre-approved: go through every checkpoint without asking |
| D7 | 2026-12-27 | Existing saves | user's saves, none | None provided: build the debug tool as usual |
| D8 | 2026-12-27 | Review agent | claude, codex, opencode, antigravity | codex, through `review_agent.py` / `vqa.py` |
| D9 | 2026-12-27 | Publishing | publish, stop at the zip | Commit and push to main; never create a GitHub release or change the repo's visibility. The run ends at a built and verified release zip (replaced by D26) |
| D10 | 2026-12-29 | Latin font of the English build (default taken, D6) | original wide font, condensed font | Fira Sans Condensed: the original letters average 8 px, so skill names held ten of them and full names (D4) would not fit |
| D11 | 2026-12-29 | Line breaks in `script/*.json` (default taken) | store wrapped text, wrap in the build | English is stored unwrapped; `tools/layout.py` wraps it in the build, so an edited line never keeps old breaks |
| D12 | 2026-12-29 | Terms with no official English (defaults taken) | - | `glossary.md`; the main ones: Vermilion Axe, Steel Branch, Mountain Roots, Grubs, Featherfolk, Scalehorde, Tablet of Stars, Unite, HIY |
| D13 | 2026-12-29 | Star titles | translate the meaning, keep the romaji | Romaji ("Tenkai Star"), as every English Suikoden release does |
| D14 | 2026-12-29 | Title logo (D5 asks whether an official English one exists) | redraw in English, keep Japanese | Keep the original logo (texture 6:60840). Konami never released the game in English and there is no official English title or logo; "Woven Web of the Centuries" is the name of a 2021 fan patch. Text titles say "Suikoden: Tsumugareshi Hyakunen no Toki" |
| D15 | 2026-12-29 | One Japanese menu term in text and art (default taken) | per screen, shared | One English everywhere, from the glossary's Menu terms: Reserve Members, Party Setup, Headquarters, Production, Smithing, Instrument, Ringed Staff. `tools/gfx.py --check` enforces it; the few intended differences and their reasons are in `docs/shared-terms.tsv` |
| D16 | 2026-12-29 | When a review counts as done (default taken) | when its fixes are applied, when the text it read is final | A story chapter passes only if its last review read exactly today's text and left nothing to change. Every Critical and Important finding has an outcome in `docs/review-issues.tsv`, checked against the text the review read; Minors go to `docs/polish.md` |
| D17 | 2026-12-30 | What the movie subtitles cover (default taken) | spoken lines only, plus sung lyrics | Every spoken line (3052-3065) is subtitled. The sung opening (3051) and the ending music (3066, 3067) are not: they hold no spoken lines, and a lyric transcription by ear could not be checked. List this under known issues in the release README |
| D18 | 2026-12-30 | What counts as a spoken line in a movie (default taken) | every sound, words only | Words only. Cries, grunts, breathing and sounds no transcript pass resolves into words are listed as `skip` with a reason in `movies/speech.tsv`; movie 3061 has no voice. A speaker marked `?` in `movies/subs.tsv` is a proposal from face, voice and scene |
| D19 | 2026-12-30 | Name entry (default taken) | kana pages first, full-width Latin, an English keyboard | An English keyboard in place of the three Japanese pages: ABC, abc, 123, opening on ABC, single-byte letters in the proportional font. Hero 12 letters, army 16, headquarters 10 (the game adds " Fortress") |
| D20 | 2026-12-30 | Names longer than a menu gives (default taken) | abbreviate, clip, widen, reword | Widen the window or the sprite record first (`tools/popups.py`, `tools/sprites.py`, product window); where the frame can't grow, a shorter full wording, never an abbreviation with a dot. Shortened in phase 8: two stone names. Five map names of single events (e197548-e197650) stay longer than the banner: their Japanese is wider still |
| D21 | 2026-12-30 | Centred text (default taken) | keep the game's letter count, measure | The game centred some texts by the number of letters. All 34 places now use the real width, so English is centred; `docs/centred.tsv` holds the places measured |
| D22 | 2026-12-30 | Epilogue page time (default taken) | shorten the English, longer page, faster typing | The game turned an epilogue page after 120 letters and the English goes to 178. It now types two letters a step and turns at 240: every text is whole and a page lasts as long as before |
| D23 | 2026-12-30 | Button icons against their words (default taken) | add a space, keep | Kept tight ("R" icon then "Members"), as the Japanese sets them: a space would overfill footers of four hints |
| D24 | 2026-12-30 | Dialogue "i", names of the dead, battle bar (default taken) | leave, change | "i" is one pixel wider in dialogue ("Muiiii" ran together). （故人） after a name is "The Late X". Skill descriptions in the battle bar stay on one line |
| D25 | 2026-12-30 | Release patch carry limit for subtitled movies (default taken, D6) | runtime subtitles, raise `MAX_CARRY_MB` | Set `MAX_CARRY_MB = 50` in `tools/release.py`: `patchaudit.py` measures 45.0 MB carried (42.1 MB `data.dat` from GOP-only re-encoded subtitled video across the 13 voiced anime movies `3052-3060`, `3062-3065` plus text/font/37 textures, and 2.9 MB signed `EBOOT.BIN`; 0 bytes of original data carried verbatim; unchanged GOPs, audio packs, and the 4 unsubtitled movies stay byte-identical). Confirmed by the owner on 2026-12-30 before publishing |
| D26 | 2026-12-30 | Publishing v1.0 | - | The owner asked to publish: repo public, GitHub release v1.0 with the verified zip. Later versions still need the owner's word |
| D27 | 2026-12-30 | Test save in the public git history (`tests/saves/base/NPJH50535DATA00`) | keep it, purge it from history | Keep: a default-name save made by `warp.py make-base-save` with nothing personal in it, and the tests use it. The only exception to "no saves in git" |
| D28 | 2026-12-30 | Four text corrections after v1.0 (`e235f18`, `e1829d0`, `e18fd9c`, `e18fcdc`) | release now, wait | Approved by the owner; on main now, released with the next update. "Anime Sound Effects Production" is too wide (167 of 148 px), so the credit is "Anime Sound FX Production" |
