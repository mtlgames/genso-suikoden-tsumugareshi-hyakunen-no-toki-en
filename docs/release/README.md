# Genso Suikoden: Tsumugareshi Hyakunen no Toki — English Patch v{VERSION}

Unofficial English fan translation patch for **Genso Suikoden: Tsumugareshi Hyakunen no Toki**
(幻想水滸伝 紡がれし百年の時; PSP, Konami Digital Entertainment, 2012, NPJH-50535).

This archive contains only the xdelta3 patch and this README. You must supply your own clean,
unmodified dump of the Japanese UMD ISO. Do not share pre-patched ROMs or ISOs.

## Translation status

| Part | Status |
|---|---|
| Dialogue and story scripts | Translated (all 65 scenes, 108 Stars epilogue, adventure log) |
| Menus, items, skills, battles, system messages | Translated (proportional condensed Latin font) |
| Title screen, logos, graphics with text | Translated (37 UI/menu/banner/card textures redrawn; original Japanese title logo kept — no official English logo exists) |
| Name entry | Translated (custom English ABC / abc / 123 keyboard; Hero 12, Army 16, HQ 10 letters) |
| Movies, songs, credits roll | Voiced anime cutscenes (13 movies) have burned-in English subtitles; full credits roll translated; sung opening/ending songs and PSP firmware save/load dialogs left as-is |

## Target ISO hashes

Apply the patch to an **unmodified** Japanese dump:

- **Base ISO (NPJH-50535):** {BASE} (MD5 `d7142d766a2bfbdf9ae27680bd237e7c`; Redump: `Genso Suikoden - Tsumugareshi Hyakunen no Toki (Japan)`)
- **Patched ISO (v{VERSION}):** {PATCHED}

## How to apply

Use **xdelta3** (or a GUI front-end such as Delta Patcher). Because this is a 1.37 GB disc image,
pass `-B 1367769088` on the command line so xdelta3 can seek across the entire source ISO:

```sh
xdelta3 -d -B 1367769088 -s "Genso Suikoden - Tsumugareshi Hyakunen no Toki.iso" Suikoden_Tsumugareshi_Hyakunen_no_Toki_EN_v{VERSION}.xdelta suikoden_tsumu_en.iso
```

## Running the patched ISO

- **Tested in:** PPSSPP v2.0.2 (Windows x64) and PPSSPPHeadless (qa-4) with clean default settings
  (no texture packs, no cheats, signed `~PSP` EBOOT). Tested in PPSSPP only; not yet verified on
  real PSP or PS Vita (Adrenaline) hardware.
- **Cold boot:** Always start from a fresh boot (do not load savestates taken on the Japanese ISO
  or an older patch version). In-game saves work normally.
- **Installed data:** If you previously used the game's optional Data Install (`NPJH50535`), delete
  the installed data before playing so the game reads the patched ISO.

## Known issues

- The sung opening movie (`3051`) and ending songs (`3066`, `3067`) have no subtitles (no spoken
  dialogue; sung lyrics are not subtitled).
- Spoken anime movie transcripts (`3052-3060`, `3062-3065`) were transcribed by ear.
- The original Japanese title logo is kept on the title screen and save icon (Konami never released
  an official English title or logo).
- Five single-event map names (`e197548`–`e197650`) extend slightly past the right edge of the map
  banner, as their Japanese names do in the original game.
- PSP firmware Save/Load/Delete/Install dialogs follow your emulator or console system language.

## Credits & disclaimer

- Original game: Konami Digital Entertainment / GAE Inc. (©2012 Konami Digital Entertainment).
  This is an unofficial fan project and is not affiliated with Konami.
- Name spellings reference Twisted Phoenix's 2021 English fan patch (*Suikoden: Woven Web of the
  Centuries*) where no official Konami English spelling existed; all translation text, graphics,
  subtitles, and tooling in this release are original to this project.
- Fonts: Fira Sans Condensed (Mozilla, SIL OFL 1.1) and Almendra (Ana Sanfelippo, SIL OFL 1.1).
- AI assistance: This translation was produced with extensive AI assistance (Claude by Anthropic,
  Codex by OpenAI, and Gemini by Google). Bug reports and corrections are welcome on GitHub.
