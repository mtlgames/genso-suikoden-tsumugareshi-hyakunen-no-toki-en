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
| D9 | 2026-12-27 | Publishing | publish, stop at the zip | Commit and push to main; never create a GitHub release or change the repo's visibility. The run ends at a built and verified release zip |
| D10 | 2026-12-29 | Latin font of the English build (default taken, D6) | original wide font, condensed font | Fira Sans Condensed: the original letters average 8 px, so skill names held ten of them and full names (D4) would not fit |
| D11 | 2026-12-29 | Line breaks in `script/*.json` (default taken) | store wrapped text, wrap in the build | English is stored unwrapped; `tools/layout.py` wraps it in the build, so an edited line never keeps old breaks |
| D12 | 2026-12-29 | Terms with no official English (defaults taken) | - | `glossary.md`; the main ones: Vermilion Axe, Steel Branch, Mountain Roots, Grubs, Featherfolk, Scalehorde, Tablet of Stars, Unite, HIY |
| D13 | 2026-12-29 | Star titles | translate the meaning, keep the romaji | Romaji ("Tenkai Star"), as every English Suikoden release does |
