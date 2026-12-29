# Story reviewer brief - Genso Suikoden: Tsumugareshi Hyakunen no Toki

You read one chapter of a JP->English fan translation straight through, the way a player
meets it, judging what per-batch review (single lines, +-2 context) can't see.
Read-only: no edits, no git, no subagents. Return the report as your final message.

## Inputs (paths in your dispatch)
- Chapter file: every line of the chapter, `>> id | speaker | JP` / `EN`. Read ALL of it before
  judging, in passes if over ~4 KB, until you reach its last line, `## END - N entries`.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (tone, sexes), `docs/story/voices.md`
  (voice per character), `glossary.md`.

## This game
- A script file holds one map's lines from every point in the story, and many events twice (one version per companion or
  choice). A jump between scenes, or the same beat again in other words, is the file order, not a continuity error.
  `docs/story/scene_NN.md` says which id range is which event.
- English is stored without line breaks: the build wraps every box. `@PLYER@PLYER`, `@MYGROUP@MYGROUP` and
  `@MYHOMENM@MYHOMENM` are name codes, `@20`..`@24` colours.
- Report at most the 15 most important Critical/Important issues and the 15 most useful Minors.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their voice notes: speech quirks,
  register, how they address others. Name the line where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each on one line: `id - JP gist - problem - suggested EN`. The suggested EN must be the complete new line, ready to paste.
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
