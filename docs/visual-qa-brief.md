# Visual-QA reviewer brief - Genso Suikoden: Tsumugareshi Hyakunen no Toki (PSP)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs
- `view/`: scene messages in the game's own box, two columns, labelled with the message id (doubled pixels).
- `menus/`: every numbered menu string put in its place on a real menu screen, one crop per string.
- `screens/`: whole screens of a played tour, two per sheet. Beside it, right, is the original game at the same step.
- `labels/`: every texture whose Japanese was redrawn, on grey, beside its original.
- `movies/`: one picture per subtitle cue.

## Judge
An `issue` is any of:
- Japanese still visible in the English build (left side of a pair; not the title logo);
- text overflowing a box, clipped by a frame, running off screen, or touching a number or label beside it;
- text off-centre where the original centres it: an option in its selection box, a label, a name plate;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence with nothing after it, a one-word last line that
  a better break would avoid;
- an empty box where text belongs;
- a cursor or icon covering a letter; two choices joined on one line or under one cursor; a first row left blank; text
  left over from the previous entry or screen; Japanese pixels left beside English;
- a name that differs from the glossary; an English mistake (spelling, grammar, a wrong word for what the screen shows).

For an id that starts with `labels/` (a texture, not a screen) judge the words: read each Japanese label and check that the
English in the same cell says the same. A wrong meaning, a skipped label or a clipped word is an `issue`. Ignore where a
label sits in its cell and how close two cells are. A long label may stand in another free cell of the texture, its old
cell then empty. A sheet may be one part of a texture. `labels/817_0` is a screenshot from an early version of the game: its
skill names (薬効発揮, 博愛, 福音 ...) were renamed before release, and the English gives the final names on purpose. "D" stands for 日 behind a number of days. Short forms the glossary or the small cell calls for are fine.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor" or
"nit" is never a reason for `ok`.

Standing non-bugs, `ok`:
- text still typing out or fading in letter by letter, a box mid-fade, a cursor mid-blink, a half-loaded scene after a warp, a dark
  screen between two scenes;
- anything the original shows too: the same empty list, the same icon over a frame, the same layout;
- the wide gap after a full stop and between the dots of "...": the game spaces them so on purpose;
- `view/`: the background is the same prologue scene for every message, and "Hero", "Silver Dawn" and "Lakeside Fortress"
  stand for the names the player types. A plate name with a letter or a place ("Militia Woman A") is a minor character;
- `view/`: people talk in their own voices: dialect and loose grammar ("ain't", "us Scalehorde", "me and her", two short
  sentences joined by a comma) are on purpose. Typos, wrong words and lines that make no sense are still issues;
- a missing or wrong punctuation mark is an issue only when you have zoomed in on that line and read it again: the font's
  "?" and "!" are small, and a sentence may end in the middle of a row;
- `view/`: a line of only dots or marks has as many as the Japanese;
- `view/`: neighbouring messages on a sheet often come from different events and are not in play order, so a line that does
  not answer the one before it is no issue;
- `view/`: a message that starts or ends mid-sentence with "..." continues in the next event;
- `menus/`: a string stands where another one belongs, so what is around it need not fit its meaning (a sword's text
  beside a staff's picture, a duplicate row). Judge only the string named on the label: its fit, its glyphs, its English;
- `menus/places`: e197548, e1975a8, e1975e8, e197630 and e197650 name maps of single events and reach over the right end of
  the banner; their Japanese is wider still;
- `menus/`: the pointer of the hunting list swings and touches the first letter in the original too; the staff roll is
  stopped mid-scroll, so its lowest row is cut by the edge of the screen, and names stand beside other roles; the short class
  names in `main` ("Smith", "Chemist") are for a narrow cell; the coloured "r" there is a sample letter; 湖畔の砦 is
  "Lakeside Fortress" in the music list, and only 湖の砦 is "Lake Fortress"; 足防具 is "Footwear", 靴 is "Boots"; the
  epilogue text runs over a wide portrait in the original too;
- `menus/`: a name or number inside a message ("Azure Dragon Eye Staff Standby Members") is the longest one the game has,
  put there to test the width; the game itself puts a fitting one;
- `screens/smith_*`: the window to choose an effect opens over the equipment list, and hides the end of names in it; the
  full name of the chosen piece stands in the panel at the lower right. The pointer lies on the first letter of "Bonus" there
  as it does on the first letter of 付加 in the original;
- `screens/make_*`: the window to choose a product opens over the workshop's greyed list, and its pointer lies on that
  list's text: the original's window covers long names there as well;
- `screens/`: the tour's save has every item at 999 (or 99), 9999999 potch, all fighters at level 99 with the same numbers,
  and lists that repeat an item. In `long_names` the player's names are rows of W: letters that run on there are an
  issue only if they cover something else;
- the PSP's own dialogs (save, load, install) and the emulator's messages;
- credits: Japanese staff names in romaji.

## Verdicts
One line per id: `id<TAB>ok|issue<TAB>what and where` (for an issue: which picture, which text, what is wrong).
