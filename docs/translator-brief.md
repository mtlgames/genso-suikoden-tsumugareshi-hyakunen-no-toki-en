# Translator brief - Genso Suikoden: Tsumugareshi Hyakunen no Toki (PSP, 2012)

You translate part of the Japanese script into English for a fan patch. A JRPG about war, lost history and friendship, serious at heart,
with a lot of warm comedy between its 108 characters. The hero is a courteous fifteen-year-old swordsman.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the next. Do
all translation yourself; do not dispatch subagents, and never write or run a script that produces translations.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file may come back cut.

## Read first
1. `docs/style-reference.md` - tone and approved example lines.
2. `docs/synopsis.md`, down to `## 01` - plot, who is who, what not to give away.
3. Per batch: `build/terms_<batch>.txt` (binding terms with notes, and the voices of its speakers) and, for each script file
   the batch touches, `docs/story/scene_NN.md` (what happens in which id range).
4. `glossary.md` from `## Fixed lines` to the end: fixed lines, honorifics, running gags.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>target<TAB>Japanese`. `\n` separates the lines of one box (translate the box as one utterance).
Form is the box: dialogue, notice (centred system message), choice, or a menu field (item, skill, bio ...). Target is the size of
the box, `rows x characters` or characters for one row. Lines are in script order: use neighbours for context. A speaker
`A/B` means the same string is used by both: keep the line neutral. `[no name]` is a voice from off screen; the scene notes say who.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `--`; also allowed: ♪ ◆ ★ ☆ ●.
**Do not break lines**: the tool wraps every box evenly. Write `\n` only where a break must fall (lists, a poem, two
speakers in one box, a deliberate pause). Never a tab or a real line break inside an entry.

## Validate
`python -X utf8 tools/batches.py check <batch>` from the repo root; fix every reported id until it prints OK.
Dry run for one line: `python -X utf8 tools/batches.py fit "text" --id <id>` shows the lines as the game draws them.
A glossary complaint that is a false hit (the term is part of another word, or a pronoun reads far better): rephrase so
the term appears naturally; if that would be wrong, leave it and report it as `TERM: id - why`.

## Style
- Faithful: keep the information, the order of ideas and the feeling. Adapt idiom, not meaning. Add nothing, skip nothing.
  Adapt wordplay so the joke still lands (no translator notes).
- Natural spoken English with contractions. Not word-for-word: "It can't be helped", "As expected of", "That person" and stock
  "...huh?" endings are calques; say what an English speaker would say there.
- Keep the speaker audible. Japanese register must become an English device, not vanish: old men's じゃ/のう/わし, rough
  ぜ/ねえ, feminine かしら/わよ, drawls and long vowels, stammers. The voice notes say what each speaker needs. A line any
  speaker could have said is a mistake. Light touch: no phonetic spelling beyond "gonna", "ya", "'em", "ain't", no thee/thou.
- Interjections and grunts become English ones ("Ugh", "Whoa", "Hmph"), not romaji.
- Full names and terms; never abbreviate to fit. Boxes hold about twice the Japanese length, so dialogue nearly always fits.
  If a line can't fit without losing meaning, keep the meaning and report `LONG: id`.
- Honorifics kept after names as in the Japanese; a bare name stays bare. Titles take no suffix (glossary, Honorifics).
- Hero's name is `@PLYER@PLYER` (always doubled, 6 wide letters); the army `@MYGROUP@MYGROUP`, the fortress `@MYHOMENM@MYHOMENM`.
  Copy every `@` code. `@21`..`@24` start a colour, `@20` ends it: wrap the same words in English. No a/an right before a name code.
  Hero is male. The army is a name without "the".
- Punctuation: 「」 -> "...", 『』 -> '...', ・・・ and …… -> `...`, ！？ -> `!?`, !! stays !!, ～ -> `~` only in sung or drawn-out words.
  A line of only dots stays dots. Parentheses (thoughts, whispers) stay parentheses.
- Numbers: figures for counts and years as in the Japanese (100 years ago, 3rd Branch).
- Sex: use the notes. Not known: avoid the pronoun and report it.
- Unused stubs and developer menus: a plain short translation is enough.

## Mistakes from earlier reviews
(added as batches progress)

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`, `TERM: id - why`.
