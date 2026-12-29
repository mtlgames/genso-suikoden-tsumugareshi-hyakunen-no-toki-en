# Graphics

## Texture format `.tx 1.00` (bytes `xt.\0 00.1`; verified: `tools/tex.py` decodes to the on-screen art)
`u16 format` at 8 (4 = 4bpp, 5 = 8bpp, both with an RGBA8888 palette), `u16 pow2_w, pow2_h` at 12, `u16 width, height`
at 22, `u32 data_offset, palette_offset` at 28. Pixels are PSP-swizzled (16 bytes x 8 rows). Several textures may sit
back to back or at offsets inside one entry. GIM files (68) are standard (`$SKILL/scripts/gim.py`); none carries words.

## Graphics-text survey (2026-12-29)
`id:offset` = data.dat entry and offset in its unpacked bytes. All are redrawn in English (D5), except what stands below the table.

| id:offset | What |
|---|---|
| 6:0 | anti-piracy notice (boot) |
| 7:3ab80, 1784:127ca0, 12:0 | 108 star titles (天魁星 ...), 技, 伝承 |
| 8:1a5c40 | battle result labels (習得中の技で倒す, ノーダメージ, 入手金, ...) |
| 8:1aa580 | banner 習得度UP! |
| 8:1ab940 | banner 全滅 |
| 8:1b0000 | battle bonus conditions (sentences) |
| 8:1ca0c0 | badge 習得 |
| 8:1d6980 | battle digits with 連携, ダメージ |
| 11:0 | name-entry buttons ひらがな, カタカナ, 英数記号, 決定 |
| 12:15700 | skill names by school (剣術 ... 音楽) |
| 12:29c00 | production list (magic stones, arrows, medicines) |
| 12:32d00 | smithing list |
| 12:39a00 | cooking dish names |
| 5:6e400 | 冒険状況, 同行者 |
| 5:b26c0 | era filter icons 現代, 100年前, 200年前 |
| 5:cd7c0 | hunting UI: クリア済, 未クリア, ハンティング成功! (ALL, clear, new, start, TIME UP are English) |
| 5:114a40, 1780:a8c0 | production and smithing UI: 生産中, 生産停止中, 生産予約中, 使用ライン数0-4, 素材が不足しています, column headers, 付加 持続回数, smithing names |
| 5:12c6c0 | party UI: 連携, 師弟, 師匠, 弟子, 覚, 伝, stat labels, HP自動回復, 気力回復量 |
| 5:135400 | team (連携) names, 28 of them (two columns of 14) |
| 5:13d300 | shop UI: 装備数, buy/sell headers, 鍛冶上限, column headers |
| 5:14a780 | 習得済, 生産中, 生産予約中, 生産停止中 |
| 5:161e40 | リーダー, under the party grid |
| 5:156a40 | equipment and category headers, パーティ編成, サブメンバー, ... |
| 5:15b140 | stats, job names, options labels, battle result labels |
| 5:1c8300 | title menu はじめから, 続きから, ゲームデータ, データ整理, データインストール |
| 816:0, 817:0 | tutorial screenshots with Japanese UI and names drawn in |
| 818:0 | friendship icon help panel |
| 1780:31500 | meal menu |
| 1780:70bc0 | labyrinth titles and record/crafting column labels |
| 1780:80080 | labyrinth result labels |
| 1780:84d40 | 終了 button |
| 1780:98c0 | digit font with 日 |
| 1815:1780 | place labels 里への道, 里への道（百）, 焼けた農地 |

English only, leave: 5:ff640 NowLoading, 6:202c0 KONAMI, 7:0 (THE END), 7:1a8c0, 8:1a91c0 LEVEL UP!, 8:1b9400, 8:1bd340.

**Kept in Japanese:** 6:60840, the title logo 幻想水滸伝 紡がれし百年の時. The game has no official English logo (D5, D14).

**Not text:** 1805:b500, a 64x32 wooden signboard among the walls, doors and rocks of a map's texture set. Seen at 14x,
with contrast stretched and as black and white (2026-12-29), its four or five brush marks imitate writing: none is a kana
or kanji that can be read, and the third is a solid block. It stays as it is, so it is not in the table.

**Movies** (3051-3067, MPEG-PS packs without a PSMF header, H.264 480x272 and ATRAC3plus): voiced anime scenes, no
on-screen Japanese in the frames viewed (12 per movie). Subtitles: `movies/subs.tsv`, burned in by
`tools/subtitles.py` in the same packs (`tools/pmf.py`); transcripts with `tools/movie_audio.py --whisper`
(one movie per process: the unfiltered pass can crash). They are ear transcriptions by faster-whisper large-v3.

**Sprite rectangles:** the game draws a label at the width its record lists, not the cell's (`tools/sprites.py`).

**Copies (2026-12-30, phase 8):** 1784:127ca0 and 1780:a8c0 are byte-for-byte copies the first survey missed; every
redrawn texture was then searched for in all 13,031 entries, and all 1,189 unique textures with a side that is no power
of two (user-interface art, not model skins) were viewed. That also found 5:161e40.

**Skins (2026-12-30, phase 8):** all 8,313 unique power-of-two textures of 64x32 and up (map and model skins, any entry)
were viewed by codex on contact sheets. Only the signboard 1805:b500 above was flagged. 511 of 32x32 were left out as too
small for writing.
