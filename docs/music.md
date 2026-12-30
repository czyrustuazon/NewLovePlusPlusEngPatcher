# NLPP music and sound archives

New Love Plus+ BGM is **NintendoWare CTR sound** under `romfs/Plus/Sound/`.
It is not Siren, not `img.bin`, and not TRB / DrawText.

Verified against the vanilla RomFS extract (`cache/vanilla_from_rom/romfs`)
and vanilla `code.bin`, 2026-12-29. Title ID `00040000000F4E00`.

Related: heroine TTS is Siren (`docs/sayable-names.md`). The unused
title-Konami plan (`docs/title-konami-bgm.md`) assumed a Siren stream; that
container guess is wrong. See **§8**.

## 1. Where the files are

`Plus/Sound/` holds **509** files, about **883 MB**. Drop / from-scratch
bake must keep `Plus/` (`tools/rebuild_bake_img.py` refuses a slim cache).

| Path | Role |
|------|------|
| `LP2_CTR.bcsar` (26,985,040 bytes) | Main CSAR: names, 1745 sounds, SE, sequenced BGM, banks, wave archives |
| `LP2_CTR.csidbin` | `SDNM` companion name table (size field is big-endian `u16` = file size) |
| `stream/*.bcstm` (**492**) | Streamed CSTM: BGM, event TV, mini-game voices, heroine SYS clips |
| `LP2_CTR_MG1_PUZZLE.bcsar` + `.csidbin` | Puzzle-dama SE |
| `LP2_CTR_MG2_Twinbee.bcsar` + `.csidbin` | TwinBee+ SE / VX |
| `LP2_CTR_MG3_YieAr.bcsar` + `.csidbin` | Yie Ar Kung-Fu+ SE / VX |
| `LP2_CTR_DLC_SE_001.bcsar` + `.csidbin` | Extra SE / skinship |
| `tmp/*.csid` | Leftover SoundMaker ID headers (`// SoundIDs`, `SAR_SE_* = 0xN.......`) |
| `Siren14voice.bin` + `Siren14Voice.spp` + `.dpb` | Concatenative name / voice TTS |

`code.bin` path strings (file offsets):

| String | File |
|--------|------|
| `rom:/Plus/Sound/` | `0x744D3B` |
| `LP2_CTR.bcsar` | `0x744D4C` |
| `LP2_CTR` | `0x744C80` |
| `.bcsar` / `.csidbin` | `0x744D53` / `0x744CF4` |
| Archive name table | `0x7A82B8` (`LP2_CTR`, then MG1 / MG2 / MG3 / DLC) |
| Siren paths | `0x7A829C`–`0x7A82A8` |

Runtime VA = file + `0x100000`. Archive setup that walks those tables:
`0x5D6F04`–`0x5D7AC0`. NintendoWare `nw::snd` sits at `0x5591B4`–`0x55C810`
(CSAR magic `0x55C7C8`, CSTM `0x55C51C`, CWAV `0x559350`). Ghidra was not
open for this pass; mapping used Capstone on vanilla `code.bin`.

## 2. Two kinds of BGM

`LP2_CTR.bcsar` magic `CSAR`, version `0x02030100`, three partitions:
`STRG` @ `0x40`, `INFO` @ `0x28500`, `FILE` @ `0x74860`.

`STRG` has **2398** names (sounds + banks + players + groups). The audio
table has **1745** sounds:

| Extended type | Count | Meaning |
|---------------|-------|---------|
| `0x2201` | **490** | Stream. FILE entry `0x220A` is external path `stream/<name>.bcstm` |
| `0x2203` | **1255** | Sequence / wave-style cue. FILE entry `0x220C` is embedded (`CSEQ` / banks) |

FILE table @ `0x637C4`, **1838** entries. First embedded payload is `CSEQ`
at `FILE+0x20`. Archive magics inside FILE: `CSEQ` 268, `CBNK` 638, `CWAR`
443, `CWAV` 1515. No embedded `CSTM`.

The game starts a **sound name**, not a filename.

| Cue | Index | Kind | What plays |
|-----|-------|------|------------|
| `STRM_BGM_NLPP_001` | 33 | stream | `stream/STRM_BGM_NLPP_001.bcstm` |
| `BGM_NLPP_001` | 727 | sequence | internal file id 725 |
| `BGM_001` | 491 | sequence | internal file id 491 |
| `BGM_000_DUMMY` | 490 | sequence | dummy file 490 |
| `BGM_NLPP_002` / `003` | 728 / 729 | sequence | dummy file 490 |
| `STRM_BGM_NLPP_002` / `003` | 34 / 35 | stream | real `.bcstm` files |

`BGM_094` is a sequence. `STRM_BGM_094` is a separate stream. Same number
does **not** mean the same asset.

`PLAYER_BGM` id is `0x04000000`. Other players: `PLAYER_SE_SYSTEM`,
`PLAYER_SE_BG`, `PLAYER_SE_EVENT`, `PLAYER_SE_FOOT`, `PLAYER_VX_1P`,
`PLAYER_VX_2P`, `PLAYER_CURSOL`. Wave archives: `WARC_BGM`, `WARC_SE_SYS`.
Init group: `GROUP_INIT_LOAD`.

All `BGM_*` / `BGM2_*` / `BGM_LP2_*` / `BGM_NLPP_*` / `BGM_MG*` cues in the
audio table are sequences (`0x2203`). Streamed music is the `STRM_*` set.

## 3. Stream inventory

Every `.bcstm` is magic `CSTM`, BOM little-endian, header `0x40`, version
`0x02020000`, three blocks `INFO` / `SEEK` / `DATA`. Encoding is **DSP-ADPCM**
(codec 2) on all 492 files. Block size **8192**, seek interval **14336**.

| Group | Count | Notes |
|-------|-------|--------|
| `STRM_VX_P1_*` / `P2_*` | 198 + 198 | Puzzle-dama character voices (Shalon, Rukia, …) |
| `STRM_BGM_*` | 39 | Includes `094`–`099`, `LP2_*`, `LP2_P*`, `MG2_*`, `NLPP_*` |
| `STRM_BGM_LP2_P001`–`P030` | 30 | No loop. `P001` L/R correlation 1.0 (dual-mono) |
| `STRM_BGM_LP2_056/064/074–077/081` | 7 | Mix of loop / one-shot |
| `STRM_BGM2_003/004/005/032` | 4 | `032` is a 352-byte stub |
| `STRM_VX_{MANAKA,NENE,RINKO}_SYS_01..04` | 12 | Short SYS voice clips |
| `STRM_EV_TV02/03/04` | 3 | Event TV audio, mono 19000 Hz |
| `STRM_BGM_NLPP_001`–`003` | 3 | Real streams. `001` loops |
| `STRM_BGM_NLPP_001_copy0` | 1 | 32728 Hz remaster; **not** in BCSAR `STRG` |
| `STRM_BGM_NLPP_004`–`019` | 16 | 352-byte stubs (1 sample, 32728 Hz mono) |
| `___________.dspadpcm_2.bcstm` | 1 | Same length / sample count as `STRM_BGM_LP2_P021`; **not** in `STRG` |

Sample rates in the stream folder: **19000** (461), **24546** (13),
**32728** (18). Channels: stereo 46, mono 446. Loop flag set on 20 files.

Decoded examples (offline DSP, 2026-12-29):

| File | Format | Length | Loop |
|------|--------|--------|------|
| `STRM_BGM_NLPP_001.bcstm` | stereo 24546 Hz | 3,423,265 samples (~139.5 s) | yes, start 315392 |
| `STRM_BGM_LP2_P001.bcstm` | stereo 19000 Hz | 2,361,396 samples (~124.3 s) | no |
| `STRM_VX_RINKO_SYS_01.bcstm` | mono 19000 Hz | 17,464 samples (~0.92 s) | no |

Scratch WAVs from that decode: `out/music_re/` (gitignored).

### CSTM stream info (INFO+0x20)

| Offset | Field |
|--------|--------|
| +0x00 | encoding, loop flag, channel count, pad |
| +0x04 | sample rate |
| +0x08 | loop start sample |
| +0x0C | sample count (loop end) |
| +0x10 | block count, block size, block samples |
| +0x1C | last block size / samples / padded size |
| +0x28 | seek size, seek interval |

DSP coefs live on each channel’s ADPCM info. DATA payload starts at
`DATA+0x20`. Stereo is interleaved by block.

## 4. Sequence BGM inside the BCSAR

A `BGM_*` cue points at an internal file. That file is a `CSEQ` (and the
bank / `WARC_BGM` waves it needs). Editing the matching `STRM_*` file does
nothing if the scene starts the sequence cue.

`BGM_NLPP_045`–`060` and several other `BGM_NLPP_*` slots point at dummy
file 490. Those names exist in the table; they are not extra songs.

Banks include `BANK_BGM_*`, `BANK_BGM2_*`, `BANK_BGM_MusicBox*`,
`BANK_BGM_NLPP_CANZONE`, `BANK_BGM_NLPP_JIGOKU`,
`BANK_BGM_NLPP_THEME_ARR_0`–`9` / `7z`, `BANK_BGM_PSG`.

Mini-game `.csid` files show the SoundMaker ID layout used at build time,
for example `SAR_SE_PZL01 = 0x11000000`, `PLAYER_SE = 0x14000000`. Main
archive player ids use `0x04000000`.

## 5. How to replace or edit

### Streamed cue (`STRM_*`)

This is the practical path.

1. Decode the vanilla `.bcstm` (vgmstream, Isabelle Sound Editor, or an
   offline DSP decoder).
2. Edit a WAV at the **same sample rate and channel count**.
3. Re-encode CSTM DSP-ADPCM, version `0x02020000`, with the original loop
   flag and loop start when the cue loops.
4. Keep the filename. Place it at
   `romfs/Plus/Sound/stream/<same>.bcstm`.
5. Ship both paths (`bakable-and-layeredfs`):
   - LayeredFS: Azahar mod `romfs/Plus/Sound/stream/…`
   - CIA: `src/patch_cia.py` `apply_romfs_overlay` copies overlay files
     onto RomFS, so a replacement **may change size**. Drop currently
     overlays TRBs from `release/romfs_overlay/`. A music file still has
     to be added to that tree (or another overlay Drop actually applies).

Do **not** treat streams like `img.bin`. There is no same-size zlib splice
and no BCLIM length check.

Keep loop points honest. A looping title / room cue that is encoded as a
one-shot will stop. A one-shot `LP2_P*` track that is encoded with loop
will repeat.

### Sequenced cue (`BGM_*`)

Edit `LP2_CTR.bcsar` (Citric Composer / Retsuko, or a CSAR rebuild).
Reinjecting one internal file is usually size-capped unless the archive is
rebuilt. Replacing only `STRM_BGM_….bcstm` does not rewrite a `BGM_*`
sequence.

### Leave these alone for BGM work

- `Siren14*` — TTS, not music
- Options / Gallery **Sound** / **BGM** labels — UI textures
- CESA boot warning
- `img.bin` packages

## 6. What is still open

1. Which cue title / my-room / date actually starts
   (`STRM_BGM_NLPP_001` vs `BGM_NLPP_001` vs a `BGM_0xx` sequence). Needs a
   live play trace or an `sbin2` opcode map. Dialog `.dbin2` / `.xml` do
   not store ASCII `BGM_*` names. `code.bin` has no `BGM_NLPP` / `STRM_BGM`
   strings.
2. `sbin2` BGM command IDs.
3. Sequence → bank → `WARC_BGM` wave mapping.
4. A checked encoder round-trip, then one LayeredFS swap of a **known**
   stream after the live cue is identified.
5. Title play / stop call sites (needed before any Konami / custom-cue hook).

## 7. Do not rediscover

- BGM is **not** in `Siren14Voice.spp`. Siren is name / voice TTS.
- Streamed music is **not** inside `LP2_CTR.bcsar` FILE. The archive only
  stores the external path `stream/….bcstm`.
- `STRM_BGM_NLPP_001_copy0` and `___________.dspadpcm_2.bcstm` are loose
  leftovers. The archive does not name them.
- `STRM_BGM_NLPP_004`–`019` are stubs. Filling those files does nothing
  until a cue points at them.
- Gallery strip `Gallery_txt07` staying vanilla `BGM` is a UI label, not
  the music system (`docs/technical.md` chrome table).

## 8. Title Konami plan

`docs/title-konami-bgm.md` still describes a Siren-style standalone stream
and a second-cue hook. After this inventory:

- Streamed BGM **is** a standalone DSP-ADPCM file, but the container is
  **CSTM / `.bcstm`**, not Siren.
- Many BGM cues are **sequences** in the BCSAR. If the title theme is one
  of those, replacing a `.bcstm` is the wrong project.
- Next gate: identify the title cue, then decide stream replace vs
  sequence edit vs a play-call hook.
