# Translation reviewer brief - Genso Suikoden: Tsumugareshi Hyakunen no Toki

You review one batch of a JP->English fan translation. Read-only: no edits, no git, no subagents.
The check tool already enforced ids, control codes, encoding, width, glossary spellings and stub lines: judge
translation quality. Return the report as your final message; the controller saves it.

## Inputs (paths in your dispatch)
- Pairs file: every translated entry as `>> id | speaker or box | JP` / `EN`, with +-2 context lines. Read ALL of it, in passes
  if over ~4 KB, until you reach its last line, `## END - N entries`; state N in your report.
- `glossary.md`, `docs/style-reference.md` (tone, sexes), `docs/story/voices.md` (voice per character), and
  `docs/story/scene_NN.md` for what happens in the scene.

## This game
- English is stored without line breaks: the build wraps every box evenly. Don't report line breaks, line length or missing breaks.
  A literal backslash-n in the English is a deliberate break.
- `@PLYER@PLYER` (hero), `@MYGROUP@MYGROUP` (army) and `@MYHOMENM@MYHOMENM` (fortress) are name codes; `@21`..`@24` start a
  colour and `@20` ends it. Honorifics (-san, -kun, -sama, -dono) are kept on names by ruling.
- Many scenes exist twice, once per companion the player brings: near-identical English in both is right.

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker or addressee, reversed meaning, wrong sex. Quote the JP and say
  what it means.
- Consistency: glossary names exactly (search `glossary.md` for a name before calling it unlisted);
  honorific relationships stable within a scene.
- Jokes and wordplay that lost their punch; abbreviated names or terms.
- Voice, against the speaker's voice notes: quirks, register (a king's formality, a thug's swagger, a child's cuteness) and
  emotional intensity must come through, not be normalised into neutral prose.
- Naturalness: calques and stock phrases that read awkwardly in English.

## Report
### Issues
#### Critical (meaning reversed, broken placeholder grammar, wrong speaker)
#### Important (clear mistranslation, glossary inconsistency, abbreviation, a character's voice flattened, joke dead)
#### Minor (style - these are deferred to one polish pass)
Each on one line: `id - JP gist - problem - suggested EN`. The suggested EN must be the complete new line, ready to paste.
### Assessment
Approved | Needs fixes - one sentence why.
