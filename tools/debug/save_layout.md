# Save data layout (`DATA.BIN`, NPJH50535)

Verified from `EBOOT.ELF` (`saveGame` `0x0880c720..0x0880c834`, `loadSave` `0x0880706c..0x08807168`, `verifySave` `0x08806fe0..0x08807068`, `checksum` `0x088046e0..0x08804894`).

Save folder on memstick: `PSP/SAVEDATA/NPJH50535DATA00` (slots `00`..`19`).
For plain unencrypted `DATA.BIN`, run PPSSPPHeadless with `tools/debug/ppsspp_plain_save.ini` (`EncryptSave = False`).

## Top-level structure (total `0x801C`+ bytes)

| Offset | Size | Content |
|---|---|---|
| `0x0000` | `0x0004` | Header word 0 |
| `0x0004` | `0x0004` | Saved game mode (`1`=Field, `2`=World Map, `3`=Home Base, `4`=Town) |
| `0x0008` | `0x2670` | `gameState` (`RAM 0x08A69C90..0x08A6C300`) |
| `0x2678` | `0x040C` | `scriptObj` persistent block (`RAM 0x08A6C4E0..0x08A6C8EC`) |
| `0x2A84` | `0x5584` | Extra save payload / zero padding up to `0x8008` |
| `0x8008` | `0x0010` | 4-word checksum: `sum32`, `mix(sum32, 2)`, `mix(sum32, 3)`, `mix(sum32, 4)` |
| `0x8018` | `0x0004` | Format magic/version (`0x11080400`) |

## Key fields inside `gameState` (file offset = `0x0008 + ram_offset`)

| File off | RAM off | RAM addr | Size | Field |
|---|---|---|---|---|
| `0x0008` | `+0x0000` | `0x08A69C90` | `0x14` | Hero name (`@PLYER`, Shift-JIS, NUL-terminated) |
| `0x001C` | `+0x0014` | `0x08A69CA4` | `0x14` | Army name (`@MYGROUP`, Shift-JIS, NUL-terminated) |
| `0x0030` | `+0x0028` | `0x08A69CB8` | `0x14` | Home Base name (`@MYHOMENM`, Shift-JIS, NUL-terminated) |
| `0x0044` | `+0x003C` | `0x08A69CCC` | `0x04` | Options bitfield |
| `0x0048` | `+0x0040` | `0x08A69CD0` | `0x04` | Camera sensitivity float (must be in `[1.0, 80.0]` for `verifySave`) |
| `0x004C` | `+0x0044` | `0x08A69CD4` | `0x04` | Playtime (30 ticks/second) |
| `0x0074` | `+0x006C` | `0x08A69CFC` | `0x0C` | Consumable item acquired flags bitmask |
| `0x080C` | `+0x0804` | `0x08A6A494` | `18 * 0x6C` | Active roster character structs (`+0x00` u16 charId, `+0x3A` 18×u16 bonds, `+0x64` u32 bits 0..6 = Level) |
| `0x0FA4` | `+0x0F9C` | `0x08A6AC2C` | `6 * 0x08` | Active battle party slots (`0xFFFF` = empty) |
| `0x101C` | `+0x1014` | `0x08A6ACA4` | `0x04` | Potch (money, u32) |
| `0x1020` | `+0x1018` | `0x08A6ACA8` | `0xE10` | Weapons & armor inventory slots |
| `0x1E30` | `+0x1E28` | `0x08A6BAB8` | `0x78` | Consumable item quantities (u16 per item, max 999) |
| `0x1F00` | `+0x1EF8` | `0x08A6BB88` | `0x4E0` | Location struct: `+0x0C` (`0x1F0C`) bits 17..25 = Field `mapId`; `+0x4DC` (`0x23DC`) u8 = `townId` (0..9); `+0x4DD` (`0x23DD`) u8 = `townSubArea` |

## Key fields inside `scriptObj` (file offset = `0x2678 + obj_offset`)

| File off | Obj off | RAM addr | Size | Field |
|---|---|---|---|---|
| `0x268C` | `+0x0014` | `0x08A6C4F4` | `0xE0` | Story & debug flags bitfield (1,753 `FLG_*` bits, LE u32 words) |
| `0x276C` | `+0x00F4` | `0x08A6C5D4` | `0x100` | 45 scenario variables (`pm*`, u32 each): `+0x10` (`0x277C`) = `pmSRIO_CNTER`, `+0x14` (`0x2780`) = `pmWLD_MAP_STT`, `+0x18` (`0x2784`) = `pmWLD_MAP_PPS` |

## Checksum algorithm (`0x088046e0`, `0x08804728`, `0x088047f8`)

1. `s = sum(struct.unpack_from("<8194I", data, 0)) & 0xFFFFFFFF` (8,194 = `0x2002` uint32s = `0x0000..0x8008`).
2. `w1 = (((s & 0xAAAAAAAA) * 7) & 0xFFFFFFFF) | (((s & 0x55555555) * 13) & 0xFFFFFFFF)`
3. `w2 = (((s & 0x55AA55AA) * 17) & 0xFFFFFFFF) | (((s & 0xAA55AA55) * 19) & 0xFFFFFFFF)`
4. `w3 = (((s & 0xAA55AA55) * 23) & 0xFFFFFFFF) | (((s & 0x55AA55AA) * 29) & 0xFFFFFFFF)`
5. Store `(s, w1, w2, w3)` at `0x8008..0x8018`.
