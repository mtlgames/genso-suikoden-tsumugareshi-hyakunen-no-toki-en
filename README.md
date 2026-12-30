# Genso Suikoden: Tsumugareshi Hyakunen no Toki English translation

Unofficial English fan translation of **Genso Suikoden: Tsumugareshi Hyakunen no Toki** (幻想水滸伝 紡がれし百年の時; PSP,
Konami, 2012): the source text, graphics, subtitles, and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue and story scripts | Translated (all 65 scenes, 108 Stars epilogue, adventure log) |
| Menus, items, skills, system messages | Translated (proportional condensed Latin font) |
| Title screen, logos, graphics with text | Translated (37 UI/menu/banner/card textures redrawn; original Japanese title logo kept, D14) |
| Name entry | Translated (English ABC / abc / 123 keyboard; Hero 12, Army 16, HQ 10 letters) |
| Movies, songs, credits roll | 13 voiced anime movies subtitled in English; full credits roll translated; sung opening (`3051`) and ending songs (`3066`, `3067`) not subtitled (D17) |

**Tested in:** PPSSPP v2.0.2 and PPSSPPHeadless (qa-4) with default settings and signed `~PSP` EBOOT (tested in PPSSPP only; not yet verified on real PSP/Vita hardware). Always cold-boot a new build (do not load savestates from the original ISO or an older version) and delete any previously installed game data.

**Known issues:**
- Sung opening (`3051`) and ending (`3066`, `3067`) songs are not subtitled (D17).
- Spoken lines in the 13 voiced anime movies (`3052-3060`, `3062-3065`) were transcribed by ear.
- Five single-event map names (`e197548`–`e197650`) extend slightly past the banner edge, as their Japanese names do (D20).
- PSP firmware Save/Load/Install dialogs follow the emulator or console language.
- See [Issues](../../issues) for any newly reported bugs.

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `gfx/` | Specifications for all 37 redrawn UI/menu/banner textures. |
| `movies/` | Measured voice spans (`speech.tsv`) and English subtitles (`subs.tsv`) for the 13 voiced movies. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, QA tours, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+, `ffmpeg` with `libx264`, `pyeboot`, and your own clean dump of the Japanese game (Redump `Genso Suikoden - Tsumugareshi Hyakunen no Toki (Japan)`, NPJH-50535):

- **Size:** 1,367,769,088 bytes
- **CRC32:** `D746B3AB`
- **MD5:** `d7142d766a2bfbdf9ae27680bd237e7c`
- **SHA-1:** `0fabef0bd8ad9fa5782f9fc9c25dd61728bc6e2c` (pinned in `rom.sha1`)

```sh
git clone https://github.com/mtlgames/genso-suikoden-tsumugareshi-hyakunen-no-toki-en
cd genso-suikoden-tsumugareshi-hyakunen-no-toki-en
# copy your dump to: rom/Genso Suikoden - Tsumugareshi Hyakunen no Toki.iso
python -X utf8 tools/build.py                          # -> build/suikoden_tsumu_en.iso
python -X utf8 tools/check.py                          # tests + text lint
```

## Credits

- Original game: Konami Digital Entertainment / GAE Inc.
- Character and place name spellings reference Twisted Phoenix's 2021 English fan patch (*Suikoden: Woven Web of the Centuries*) where no official Konami English spelling existed (D2); all translation text, graphics, subtitles, and tools here are independent.
- Fonts: Fira Sans Condensed (Mozilla, OFL 1.1) and Almendra (Ana Sanfelippo, OFL 1.1); see `docs/fonts.md`.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Konami's and is included only so
the translation can be checked against it. Genso Suikoden is (c) Konami Digital Entertainment; this project is not affiliated with them.
Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic, Codex by OpenAI, and Gemini by Google). Corrections are very welcome.
