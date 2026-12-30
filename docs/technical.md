# New Love Plus+ — reverse engineering notes

Technical reference from localization / RE work on title `00040000000F4E00` (New Love Plus+), focused on UI text, textures, name-input, and system chrome. This file lives in **NewLovePlusPlusEngPatcher** (with the patcher tooling).

Cursor rules under `.cursor/rules/` summarize the same material for agents — keep them in sync when you learn something new.

---

## 0. Start here (do not restart from scratch)

Before hunting strings, re-extracting packages, or inventing a new “global text fix”:

1. Read **this file** end-to-end (especially §§5–6, 9, 11–12).
2. Skim Cursor rules: `read-docs-first`, `patch-safety`, `ghidra-mcp`, `ui-localization-method`, `nlpp-repo-workflow`, `clock-confirm-ui-localization`, `azahar-test-workflow`.
3. For LayeredFS iteration: **`ab_test/README.md`**.
4. Reuse EngPatcher work products before regenerating them:
   - `assets/textresource/translations.json` — TRB translation source (tracked; Drop CIA wipes `out/`, `release/`, and `cache/`, so nothing under those survives a Drop)
   - `assets/images/*.check/` — decoded UI masters (prefer over guessing filenames)
5. For volunteer HTML kits / Discord ingest: **§20** (kits: https://github.com/czyrustuazon/nlpp-localization-workbench).

**Already settled (do not rediscover):**

- Clock Back/Next/Confirm = NCommonIcon pkg **5238** `Com_btn_{m,t,k}01_b` (pixel-matched; Confirm EN = `OK`).
- Header `３ＤＳ本体時計` is **not** a contiguous string in romfs/`code.bin`/`img.bin` (any common encoding) — see §9.
- Global MakeStr hook and full `img.bin` rewrite are banned — see §11.
- **Never** `splice_packages_into_img(bak, …, live MOD)` — copies bak over the whole LayeredFS img and wipes later EN packages (§12.5.1).
- **Main Menu hub rows** (ゲームスタート / オプション / …) = `Title.arc` pkg **5261** `Title_btn02_t01..t06` — **not** NCommonMSel Text02–05 (those are submenus). See §15.
- Gold bake / clone pitfalls and fixes: **§15** (acquisition workflow **§15.5**; unit tests / coverage ratchet **§15.6**; title-loop NX abort **§15.7**).
- Cold PNG-pack / exact-zlib speedup (empty-block-before-zopfli + `--pkg-workers` + zopfli pad; roughly 40 minutes to 2 hours, depending on hardware): **§12.5.3**.

- **Boot CESA warning** (pkg **90** TEX, not Zhoumaru / not `IMAGE_MAP`): `tools/render_cesa_en.py` 2× masks + companion `logo_white` blurb, then `deploy_cesa_en.py` — **§12.7**.

- **Girlfriend Comm. white header** (`カノジョ通信`) is MultiWin **5237** 192×16 ETC1A4, not the MSel plate. Full “Girlfriend Communication” fries that bar; shipped copy is **Heart to Heart** (**§12.4.1**).
- **Anywhere Date "Communication Menu" header** (Direct Send/Receive screen) is LA8 `DE_plt_txt0500` @ DateEditCom **4198** (+ **4195**), packed from Zhoumaru by `pack_images` — **not** MSel `Plate_Text04_01_00` @ **5241**. The DateEdit / Camera / Main / SpotInfo copies (**5382**, **5384–5386**) use Zhoumaru's light outlined master. Fried text there was the fmt 3 encoder (**§5.1**).
- **Profile white header** (`プロフィール`) is A8 `Plate_Text01_00_00` @ **5246** 144×28. Ship Heisei W5 on a 16px strip (same as Heart to Heart), not MPLUS and not Zhoumaru paint — **§12.4.2**.
- **Profile Call / atlas labels** (`Last Name` / `Written` / `Called`) are RGB565 chroma @ **5252**. Use JP yellow/green/cyan **ramps** (2× Heisei), not 1-bit crush — **§12.4.4**.
- **Profile name rows** stay family-name first. `Profile_Info_Profile_t` top row is 姓 (**Last Name**), second row is 名 (**First Name**). Call01 matches. Do not paint Western order onto those boxes — the panes still edit 姓 then 名. Verified in Azahar A, 2026-10-10. **§12.4.4**.
- **Profile hometown region chips** (`全国` / `北海道東北` / …) are RGBA4444 `Profile_Btn_Com02_Text01..08` @ **5252**, not DrawText. Zhoumaru two-line EN overflowed the rounded pills — contain-fit to the 6px inset (**§12.4.3**).
- **Profile First Name / name-input:** `python tools/deploy_name_input_en.py` or `.\ab_test\make.ps1 deploy-a` — **§17**. Never deploy `candmode_reset` (`+0x24=0` → dead taps).

- **Message Speed delays:** Options preview is `FUN_005d1e18` @ `0x005D1E18` (vanilla 18/12/6/0 → **5/3/2/0**). In-game TalkWindow table @ `0x006E3024` is **ms per glyph** (vanilla 40/70/90/110/220 → **10/20/35/60/120**) plus tick cap `min(delay, table)` so voiced lines honor the slider — **§21**. Sample sentence is UTF-8 at `0x005D1928`, not TRB.

- **Azahar a/b instances:** `ab_test/README.md` — dual LayeredFS user dirs; do not tell the user to quit Azahar between tests.
- **Communications load hang on Azahar (2026-09-18):** not extra data `00000F4E`, not pkg **5237**. Stock `FSFile::OpenLinkFile` reset the clone to the full extra-data blob; **§10.1**.
- **Game Start hang on Azahar (2026-09-18):** same extra-data smash (`Write32 0x33373338`), but `OpenLinkFile` of the **parent** archive (`size≈1.62 GiB`, `subfile=false`). Clone patch does not help; reset unsticks it. **Not hardware.** **§10.2**.
- **Title hub loop NX abort (2026-09-18):** prefetch abort PC `0`, LR `0x00645A2C` (`FindPaneByName` `BLX r3`) — null child in the pane list (`r4=4`). Guard is `src/patch_lyt_null_pane.py` in `name_input_code.bin` — **§15.7**.
- **BCLIM load path (vanilla `code.bin`):** `FUN_00542c30` accepts a texture only when the pointer is 128-byte aligned and the `CLIM` / `imag` headers match; `FUN_00542828` maps the format byte through the table at `0x006E9964` and uploads with target `0x0DE1`. English LayeredFS still needs this repo’s `code.bin` for the title-loop guard and the CESA logo size — **§5.4**.
- **CIA patcher input:** decrypted dumps only — no `decrypt.exe` in tree (user decrypts first).
- **Patcher build / ops reference** (what Drop CIA does, gold bake env vars, known SHA-1s, outputs, pipeline, layout, CLI) moved out of the root README: **§25**.
- **3D models** are Konami `MDL`/`BONE`/`SMES`/`SMAT` packages, not CGFX. Heroine rig is 254 bones with a separate ID table. Findings: **`docs/models.md`**. Dump: `python tools/dump_nlpp_model.py bones m_face`. **§26**.
- **BGM / sound** is NintendoWare CSAR + external `.bcstm` under `romfs/Plus/Sound/`, not Siren. Stream cues are `STRM_*`; most `BGM_*` names are sequences inside `LP2_CTR.bcsar`. **`docs/music.md`**, **§27**.

---

## 1. Address spaces and binaries

| Item | Value |
|------|--------|
| Title ID | `00040000000F4E00` |
| Main code | `extracted/exefs/code.bin` |
| Image archive | `extracted/romfs/img.bin` (~712 MB) |
| Sound / BGM | `romfs/Plus/Sound/` — `LP2_CTR.bcsar` + `stream/*.bcstm` (`docs/music.md`, §27). Siren TTS is the same folder, different files |
| TextResource | `extracted/romfs/SystemData/TextResource/textresource_jpn.trb` (+ `textresource_config.trb`) |
| Resident / TOP blob | **Runtime:** `img.bin` pkg **5508** (custom `TOP` chunks). RomFS `textresource_resident_jpn.trb` is the same format but **unused** — not referenced in `code.bin` (dev leftover). |
| Ghidra image base | `0` |
| Runtime VA | **file offset + `0x100000`** |

Pointers stored in `code.bin` are usually **runtime VAs**. Convert before seeking:

```text
file_offset = runtime_va - 0x100000
```

#### TextResource notes (2026-07-28)

- `code.bin` string table under `/SystemData/TextResource/` names only `textresource_config.trb` and `textresource_jpn.trb` — **no** `textresource_resident*`.
- Day-counter / resident name TOP data: patch **pkg 5508**; optional `release/textresource/textresource_resident_jpn.trb` is an edit convenience only.
- **Pending (unverified collaborator notes):** resident may be a pre-merged dev dump; main TRB ≈30k entries with reuse → ~45–50k uses; an ID→text map exists (improved `trb2xlsx` forthcoming). See Cursor rule `nlpp-repo-workflow` § Unverified / pending.

### Useful restore points

- `extracted/exefs/code.bin.bak_clocktext` — pre–MakeStr-hook backup (do not redeploy the abandoned global hook).

### 1.1 Ghidra MCP (`user-ghidra`)

1. Call `GetDynamicTools` (`namespace: "user-ghidra"`) for schemas before invoking tools (`CallDynamicTool`).
2. `list_open_programs` / `list_instances` + `connect_instance` if disconnected.
3. Prefer current program `code.bin` (also `/codeV2.bin` may exist). Image base **0**.

**Xrefs / pointers**

- Ghidra file address ≈ offset in `code.bin`.
- When `get_xrefs_to` on a string at file `0x006c3ea4` is empty, search LE bytes of the **runtime** pointer `0x007c3ea4` via `search_byte_patterns`.
- Ghidra string search often **misses UTF-8 Japanese** — use Python over `code.bin` / TRB instead.

**Efficient RE pattern**

- Start from ASCII anchors (`OptionAdjustTimeUIOperator`, `Lyt_Clock*`, `Pos_Com_btn_*`) → xrefs → decompile callers.
- Softkey Pos names are duplicated (`Pos_Com_Btn_m` vs `Pos_com_btn_m`) — different UI families; confirm which DAT a function uses.
- Tool schemas matter: e.g. `analyze_function_complete` wants `name`; `batch_decompile` wants `functions` (not ad-hoc keys).

**Known APIs (don’t re-derive)**

| Role | Address / name |
|------|----------------|
| TextResource pack+slot | `FUN_005c0e7c` → `FUN_0056ed00` |
| MakeStr | `FUN_005a1ec8` @ `005A1EC8` |
| DrawTextToPane | `FUN_0054b880` |
| Header pane draw | `FUN_0024842c` |
| Softkey m / o / t enable | `FUN_001d2498` / `001d1c70` / `001d2080` |
| Options button BCLIM bind | `OptionMenu_BindBtnTextures` @ `001eb3dc` |
| MSel icon+text bind | `BindMSelBtnIconAndText` @ `0020ad74` |
| Options/clock plate bind | `OptionMenu_BindPlateTextures` @ `0020bcc0` (slot 6 = clock title) |
| Message Speed delay table | `FUN_005d1e18` @ `005D1E18` (Options 18/12/6/0 → 5/3/2/0) — **§21** |
| TalkWindow delay table | `0x006E3024` (40/70/90/110/220 → 10/20/35/60/120 ms/glyph) — **§21** |

---

## 2. Text / draw pipeline (high level)

```text
TextResource TRB (STRI/STRB/INDX)
        │
        ▼
FUN_005c0e7c(dst, maxlen, pack, slot)
        │  pack = (cat << 8) | sub
        ▼
FUN_0056ed00(…, cat, sub, slot, …)  → decode NLP codebook / UTF-8 into buffer
        │
        ▼
FUN_005a1ec8  MakeStr
        │
        ▼
FUN_0054b880  DrawTextToPane  → A8 / alpha pane (often dumped as RGB=0, alpha=glyph)
```

Alternate path for softkeys: **no MakeStr** — BCLIM textures bound to layout panes (`Pos_Com_Btn_*` / `Pos_com_btn_*`).

Header-pane helper used by option/date UIs:

- `FUN_0024842c(ui, paneIndex, stringSrc)` → MakeStr + `DrawTextToPane` into pane slot.

---

## 3. TextResource details

### 3.1 Main TRB (`textresource_jpn.trb`)

Chunks (order matters): `STRI`, `CDEI`, `STRB`, `CDEB`, `CONF`, `INDX`.

| Chunk | Role |
|-------|------|
| STRI | Entry table: `stringindex`, `bytelength`, `flag` per slot |
| STRB | String payloads (NLP codebook indices or UTF-8 when `flag == 1`) |
| INDX | Hierarchy: category → subcategory → slot → STRI entry index |
| CDEI / CDEB | Codebook-related |
| CONF | Small config (`trb` size bookkeeping) |

Codebook file used by EngPatcher:

`NewLovePlusPlusEngPatcher/tools/Trb2xlsx/TrbExport/lookup.txt` (~3445 entries, 1-based indices in NLP encoding).

**Companion site progress (script text):** `src/report_progress.py` diffs
`release/textresource/textresource_jpn.trb` vs vanilla JP — count of non-empty
`JP_RE` entries whose text changed → `scriptPercent`. POSTs to the site Worker
KV (`POST /api/admin/progress`). Auto after `rebuild`, Drop CIA.bat, and
nlpp-gold-maker CI when `NLPP_PROGRESS_*` is set. Resident TOP TRB is **out of scope**.
Graphics track is manual. See `infra/README.md`.

### 3.2 Pack / hierarchy lookup

```c
// FUN_005c0e7c
FUN_0056ed00(..., (pack & 0xff00) >> 8, pack & 0xff, slot, 1);
```

Example known IDs (from earlier RE):

| String | Hierarchy `(cat, sub, slot)` | Pack |
|--------|------------------------------|------|
| `もどる` | `(3, 0, 0)` | `0x0300` |
| `戻る` | `(18, 0, 40)` | `0x1200` slot 40 |
| `次へ` | `(131, 0, 3)` | `0x8300` slot 3 |
| Flat STRI | 3453=`戻る`, 23509=`次へ`, 157/158/159=`日`/`月`/`年` |

**INDX parse sketch (cat 1 verified):**

- Bytes `0x00..0x3FF`: `u32` offsets per category (0 = unused).
- At `cat_off`: `u32 sub_count`, then `sub_count` relative `u32` offsets.
- Sub at `cat_off + rel`: `u32 slot_count`, then `slot_count` × `u16` STRI entry indices.

**Gotcha:** `FUN_0034cd98` calls `FUN_005c0e7c(..., pack=0x107, slot from +0x84)`.  
`0x107` → `(cat=1, sub=7)` = **prefecture names**, not the clock header. That fill targets object `+0x106` in a broader date/profile UI.

### 3.3 Resident TRB

- Magic/layout starts with `TOP` sections (null-separated UTF-8 fragments).
- Contains date/time building blocks (`０時`…`２３時`, `年`/`月`/`日`, weekdays, etc.).
- Does **not** contain contiguous `３ＤＳ本体時計`.

### 3.4 Translation quirks

- EngPatcher translations: `assets/textresource/translations.json` (`nlpp_paths.TRANSLATIONS_JSON`).
- Many UI strings are already EN in the Azahar LayeredFS TRB overlay; if a screen stays JP, **do not assume missing TRB** — check textures / DrawText source.
- Closest TRB string to the clock header: `ＤＳ本体の時計と同じ` (different wording; not the confirm title).
- `３ＤＳ本体時計` was **not** found as UTF-8, UTF-16LE, Shift-JIS, or NLP codebook index sequence in `code.bin`, `img.bin`, main TRB, resident TRB, or BCLYT files.
- **Dialog wrap:** `fit_wrap` / `python src/patch_textresource.py rewrap --deploy-azahar` reflows multi-line EN to ~2× the longest JP line (clamped 18–30). Skips single-line blobs (newsletters). Rollback: `textresource_jpn.trb.bak_pre_rewrap`.

---

## 4. Image archive (`img.bin`)

### 4.1 Tools

Under `NewLovePlusPlusEngPatcher/tools/nlpp-tools/` (vendored **[kiwiz/nlpp-tools](https://github.com/kiwiz/nlpp-tools)**):

| Tool | Role |
|------|------|
| `bin/ie` | Unpack package blob(s) from `img.bin` by index |
| `bin/pe` | Unpack/repack a package → `.arc` / `new_NNNN` |
| `opt/bin/png2bclim.exe` | Fallback BCLIM encode (often changes size — avoid when possible) |
| Python `img` module | Package/ARC model imported by `pack_images.py` and `deploy_*` |

These are **Python entrypoints** (invoke with `python ie …`), not Win32 native binaries.

**DARC on Windows:** use EngPatcher `src/darcutil.py` (same-size inject). The in-tree `opt/bin/darctool` ([yellows8/darctool](https://github.com/yellows8/darctool)) is a Linux ELF and is **not** invoked by deploy scripts. `png2texi.exe` ([deaknaew/png2texi](https://github.com/deaknaew/png2texi)) is bundled but unused on the gold UI bake path.

```bash
python ie --src_img <img.bin> --img_dir <out> unpack --idx 5238
python pe <out>/5238 unpack    # → 5238_data/*.arc
python pe <out>/5238 repack    # → new_5238
```

### 4.2 Safe vs unsafe rebuild

| Method | Result |
|--------|--------|
| Same-offset **package splice** (`pack_images.splice_packages_into_img`) | Safe for LayeredFS |
| Full `Image.write()` / `--full-repack` | **Black-screen boot** — do not use |

If `pe` recompresses slightly smaller, pad the spliced blob to the original package slot length.

### 4.3 EngPatcher image map

`src/image_map.py` maps folder keys → `(package_index, arc_name)`.

Important keys for clock / softkeys:

| Key | Pkg | ARC |
|-----|-----|-----|
| `ncommonicon` | 5238 | `NCommonIcon.arc` |
| `ncommonmsel(8)` | **5240** | `NCommonMSel.arc` — Business Card submenu (Text04_02) |
| `ncommonmsel(7)` | **5241** | `NCommonMSel.arc` — Communication home (Text04) |
| `ncommonmsel(6)` | **5242** | `NCommonMSel.arc` — Data Management home (Text05) |
| `ncommonmsel(4)` | **5244** | `NCommonMSel.arc` — Gallery home (Text02) |
| `ncommonmsel(3)` | **5245** | `NCommonMSel.arc` — Options chrome + clock title plate |
| `option06` | 5248 | `Option06.arc` — Y/M/D date units |
| `dateeditbase01` / `02` | 4195 / 4196 | `DateEditBase01/02.arc` |
| `optionclock` | 5249 | `OptionClock.arc` |
| `myroomheader` | 5575 | `MyroomHeader.arc` — hub Options/clock titles are **5245**; in-room overlay `optn_tex_optionmenu_*` is this package |
| `syspopup` | 5259 | `SysPopup.arc` |

CESA is **not** in this map. Boot warning is `CESA_240X400.texi` inside img.bin package **90** (TEX, not BCLIM/ARC). See **§12.7**.

Pack CLI:

```bash
python src/pack_images.py --only ncommonicon --img-bin <src> --out cache/new_img.bin [--deploy-azahar]
```

Prefer `assets/images/<Name>.check/` over raw trees when both exist.

---

## 5. BCLIM / imaging conversion quirks

### 5.1 Format IDs (this project)

| CLIM fmt | Meaning | Notes |
|----------|---------|--------|
| 1 | A8 | Alpha / text panes |
| 3 | LA8 | Stored **A, L**. Date Edit plates `DE_plt_txt*`, SysPopup Release buttons. Not RGB565 (that is fmt 5); see below |
| 8 | RGBA4444 | Common UI labels |
| `0xB` / 11 | ETC1A4 | 16 bytes per 4×4 block; Ohana scramble |

**Azahar dump filenames** use a different “fmt” number (e.g. `_13_`). Never trust dump fmt for encode — always `parse_bclim` on the archive file.

Implementation: `EngPatcher/src/bclimutil.py`

- Morton / Z-order 8×8 tiles: `d2xy`, `gcm`
- ETC1A4: `etc1_scramble`, `encode_etc1a4_pixels` (etcpak + byte-reversed color + scramble). A same-size edit keeps any 8×8 tile whose pixels already match the decoded original (`decode_etc1a4_pixels`), so the rest of the texture is not re-compressed.
- RGB8 (fmt 6) is stored **B, G, R**. RGBA8 (fmt 9) is stored **A, B, G, R**. Thank you to Cetaceaqua for the RGB8 and RGBA8 byte order.
- Same-size writers: `png_to_bclim_a8_same_size`, `png_to_bclim_rgba4444_same_size`, `png_to_bclim_etc1a4_same_size`, `png_to_bclim_la8_same_size`
- **fmt 3 is LA8** (GPU table row 3, §5.4). `png_to_bclim_same_size` (used by `pack_images` and `deploy_ui_buttons_en`) used to write RGB565 bytes there, so the low color byte became alpha and Zhoumaru masters came out mottled ("deep fried"), e.g. the Anywhere Date **Communication Menu** header `DE_plt_txt0500`. It now writes LA8. Hand-tuned deploys (Profile **5252**, Card flist **4152**, Delete Save Data, Commu Option, Watcher) still call `png_to_bclim_rgb565_same_size` on purpose, and `decode_bclim_to_image` still reads fmt 3 as 565 for those round trips.

### 5.2 Hard rules for conversion

1. **Output BCLIM byte length must equal original** or DARC inject / in-game panes break (grey panels, wrong alpha).
2. `png2bclim` often expands (e.g. 4 KB → 32 KB) — EngPatcher rejects those.
3. Transparent pixels: encoder may fill RGB with `(86,86,86)` when `a==0` (matches prior png2bclim behavior).
4. ETC1A4 logical size may be smaller than compressed canvas (POT derived from payload length).
5. Alpha-only GPU dumps: RGB channels are 0; visualize via alpha before comparing.

### 5.3 Pixel-matching methodology

When identifying which BCLIM a screen uses:

1. Capture Azahar texture dump at the moment the UI is visible.
2. Decode candidate BCLIMs (correct fmt).
3. Compare with text-region MAD / glyph Jaccard (or full-frame MAD for opaque buttons).
4. **MAD = 0** against `assets/images/NCommonIcon.check/timg/…` confirmed exact masters for clock softkeys.

### 5.4 How `code.bin` loads a BCLIM (2026-09-23)

Retail `code.bin` already turns a BCLIM into a GPU texture. English `img.bin` bytes ride that path. The patched ExeFS from this repo (`release/name_input_code.bin`) is still required on LayeredFS because two English graphics sit outside what that loader can finish: the title-hub Eng Patch pane (**§15.7**) and the CESA thank-you quad (**§12.7**). Addresses below are Ghidra image base 0. Runtime VA = file offset + `0x100000`.

**Shared NW4C header check** `FUN_00541ce0` (`0x00541CE0`). A resource header passes when the 4-byte magic matches, the BOM is `0xFEFF`, the version top byte is `0x02` and the minor is no newer than `0x02020000`, and the header is large enough for the block count at `+0x10`. The same check covers `CLIM`, `CLYT`, `CLAN`, and `CFNT` (font sites near `0x0056AB08`).

**BCLIM parse** `FUN_00542c30` (`0x00542C30`). Writes a 12-byte record `{file base, imag block, end pointer}`, or zeroes it and returns 0.

| Check | Requirement |
|-------|-------------|
| Pointer | Non-null and **128-byte aligned** (`ptr & 0x7F == 0`) |
| Size | 4-byte aligned and greater than `0x28` |
| Tail dword | File-size field (last 4 bytes) is smaller than the buffer, then 4-aligned |
| Header | `CLIM` + version `0x02020000` at that aligned offset |
| Block | An `imag` block (magic test adds `0x989E9297`, which wraps to 0 only for `imag`) |

A BCLIM whose file pointer is not 128-byte aligned never becomes a texture, so the pane stays empty. That is why DARC entries for these files stay on an absolute alignment when the bake repacks an ARC.

`imag` fields the uploader reads: `+0x08` width (`u16`), `+0x0A` height (`u16`), `+0x0C` format byte, `+0x0D` low 2 bits = pixel-layout version (`0` → `0x02010000`, `1` → `0x02020000`, `2` → `0x02030000`). This game’s tiled UI textures are the `0x02020000` case.

**GPU upload** `FUN_00542828` (`0x00542828`) is the only caller of the parser. Both sites virtual-call “get resource” (`vtable + 0x08`) for the file pointer and size, then call it:

| Call site | Role |
|-----------|------|
| `0x00543C7C` | Layout material / picture pane |
| `0x005EA4F0` | Second resource accessor |

The format byte indexes a 20-byte row at file `0x006E9964`. Word 1 is the GX internal format, word 2 is the pixel type, and the low half of word 3 is the size quantum. Width and height round up to the next power of two starting from that quantum (8 for almost every format, 16 for ETC1).

| `imag` fmt | Pixels | Internal | Type |
|------------|--------|----------|------|
| 0 | L8 | `0x6757` | `0x1401` unsigned byte |
| 1 | A8 | `0x6756` | `0x1401` |
| 2 | LA4 | `0x6758` | `0x6760` |
| 3 | LA8 | `0x6758` | `0x1401` |
| 4 | HILO8 | `0x6759` | `0x1401` |
| 5 | RGB565 | `0x6754` | `0x8363` |
| 6 | RGB8 | `0x6754` | `0x1401` |
| 7 | RGBA5551 | `0x6752` | `0x8034` |
| 8 | RGBA4444 | `0x6752` | `0x8033` |
| 9 | RGBA8 | `0x6752` | `0x1401` |
| 10 | ETC1 | `0x675A` | quantum `0x10` |
| 11 | ETC1A4 | `0x675B` | flags `0x101` |
| 12 | L4 | `0x6757` | `0x6761` |
| 13 | A4 | `0x6756` | `0x6761` |

`0x1401`, `0x8033`, `0x8034`, and `0x8363` are the usual unsigned-byte and unsigned-short 4444 / 5551 / 565 types. The `0x67xx` values are this GX layer’s internal formats. For the normal `0x02020000` layout, `FUN_006691d0` supplies a converter invoked with mode `0x101` (`0x00542A6C`) so Morton-tiled pixels match what the GPU samples. `FUN_00661e80` allocates a texture id, `FUN_0065f4d4` binds it, and `FUN_00660498` uploads with target `0x0DE1` (`GL_TEXTURE_2D`). Filter and wrap constants sit at `0x00542B40`. A failed parse zeroes the output object through `+0x0E` and returns, so the pane has no texture id.

**Layout that places the texture.** `FUN_00548A84` (`0x00548A84`) builds a BCLYT (`CLYT`, version `0x02020000`) and walks sections named from the pool at `0x00548D0C`: `txl1` (texture list), `usd1` (user data), `pic1` (picture panes). Picture panes reach the upload via `0x00543C7C`. `FUN_00542D64` (`0x00542D64`) loads BCLAN animation (`CLAN`, sections `pai1` and `pat1`).

**What the patched ExeFS adds on top of this loader** (ships in `release/name_input_code.bin`; the CIA injects it, and a hand-built `--layeredfs-out` folder needs it beside `romfs/`):

| Hook | Why a retail `code.bin` is not enough for this overlay |
|------|--------------------------------------------------------|
| `src/patch_lyt_null_pane.py` | English `Pts_Copyright` adds `Pic_EngPatch`. A null child on hub rebuild makes `FindPaneByName` `BLX` address 0 (**§15.7**). The guard lets the menu finish drawing. |
| `patch_cesa_logo_white_native_size` | Retail forces a 400×400 quad on `logo_white`. The English TEXI is 240×320; the hook keeps that size (**§12.7**). |
| `patch_nintendo_logo_skip_thank_flash` | NintendoLogo writes `logo_white` into both panes, so the thank-you banner flashes on both screens before CESA. The pool id is cleared; CesaLogo still sets left = CESA and right = the banner (**§12.7**). |

`deploy_name_input_en.py` rebuilds that `code.bin` from vanilla. An older ExeFS, or a LayeredFS folder with only `romfs/img.bin`, still has the retail loader and misses both hooks.

---

## 6. Softkey system

### 6.1 NCommonIcon (pkg 5238)

Contents:

- `NCommonIcon.arc` — button BCLIMs
- `MenuNComBtnM.dmst` — DMST state (`DMST` magic) listing `Pos_*` / `Pts_*` / `.bclan` tags

Button letter codes (decoded from usage / art):

| Code | Meaning (JP) |
|------|----------------|
| `m` | 戻る (Back) |
| `t` | 次へ (Next) |
| `k` | 決定 |
| `o` | OK |
| `re` | 再検索 |
| `tk` | 投稿 |
| `dl` / `dlr` | DL variants |
| … | `chg`, `hs`, `hz`, `pr`, `bye`, `q`, `plus`, `exp`, … |

Enable helpers (write visibility flags + poke layout Pos):

| Function | Pos | Object flag |
|----------|-----|--------------|
| `FUN_001d2498` | `Pos_Com_Btn_m` | `+0x25` / sticky `+0x38` |
| `FUN_001d1c70` | `Pos_Com_Btn_o` | `+0x28` / `+0x3b` |
| `FUN_001d2080` | `Pos_Com_btn_t` | `+0x37` / `+0x49` |

Init table builder: `FUN_001d14e0`.

### 6.2 Clock confirm softkeys (verified)

| UI | GPU dump | BCLIM | Pkg | Fmt | Size |
|----|----------|-------|-----|-----|------|
| Back `戻る` | `tex1_64x64_F305C9338867CC37_13_mip0.png` | `timg/Com_btn_m01_b.bclim` | 5238 | ETC1A4 (11) | 4136 |
| Next `次へ` | `tex1_64x64_4352FF452CC91909_13_mip0.png` | `timg/Com_btn_t01_b.bclim` | 5238 | ETC1A4 (11) | 4136 |

ON variants: `Com_btn_m01_bON`, `Com_btn_t01_bON` (dumps `42FF2BB2…`, `75A87132…`).

Exact PNG masters:

`NewLovePlusPlusEngPatcher/assets/images/NCommonIcon.check/timg/Com_btn_{m,t}01_b.png`

**Note:** Nested `NCommonIcon.check/NCommonIcon/timg/` copies are different art (poor match). DateEdit `Com_btn_m01_b` is a different style (e.g. hiragana もどる + arrow).

`OptionClockPopSetup` (`0034d214`) enables **m + o**, not m + t. The confirm screen that shows Next may use another state; textures still come from NCommonIcon `t01` when that Pos is shown.

### 6.3 Wrong softkey path (do not patch for clock)

`FUN_00249fd4` / `Tex_Bt%02d` uses `FUN_005c0e7c(..., 0x106, buttonIndex)` → hierarchy `(1,6,*)` = blood types (Ａ型/Ｂ型/…). Profile UI, not clock Back/Next.

---

## 7. Clock / option UI anchors (Ghidra)

| Symbol / item | File address | Notes |
|---------------|--------------|--------|
| `OptionAdjustTimeUIOperator` | `002d2ea0` | Class name string |
| Factory | `FUN_002d2e50` | Alloc / vtable install |
| Caller | `FUN_0039fc64` | Creates operator |
| Vtable (runtime ptr `0x0081c6a8`) | `0071c6a8` | Method slots |
| `Lyt_ClockPop_01.bclyt` | `0073d8ac` | |
| `Lyt_ClockSet_01.bclyt` | `0073d8c2` | |
| Layout desc ClockPop | `~079d2ec` | Points at lyt + handlers |
| Layout desc ClockSet | `~079d30c` | |
| `Com_lyt_rigt_hdr.bclyt` | `0073f63f` | Header chrome layout name |
| Rigt_hdr descriptor | `006c505c` | Loaded with clock UIs via `FUN_001dc494` path |
| `OptionClockPopSetup` | `0034d214` | Softkeys + may copy title buffer |
| `FUN_00350a1c` | `00350a1c` | Multi-pane `FUN_0024842c` draws |
| `Anm_ClockPop_01` / `Anm_ClockSet_01` | `00239298` / `00239b38` | |

MyroomHeader pkg **5575** contains `blyt/Com_lyt_rigt_hdr.bclyt` (tiny ~312 B shell) and `Com_pts_rigt_hdr.bclyt` — **no embedded title string**.

OptionClock pkg **5249**: Cancel/Ok + date spinner assets; **not** the square Back/Next pair.

---

## 8. Clock confirm UI — observed GPU dumps

| Role | Dump pattern | Notes |
|------|--------------|--------|
| Header | `tex1_256x32_2EC64BAE152688B3_8_mip0.png` | Alpha-only lookalike; actual source = A8 BCLIM `Plate_Text03_06_*` @ **5245** — **EN verified** |
| Year unit 年 | `tex1_16x16_8B9E56BD535BF1C4_11_mip0.png` | = `Opt_Time_tex2` (Option06 A4) — now the `/` after the month |
| Month unit 月 | `tex1_16x16_6B2CD1FB667B8DF0_11_mip0.png` | = `Opt_Time_Week01` (also Mon) — pane rebound to `Opt_Time_tex2` (`/` after the day) |
| Day unit 日 | `tex1_16x16_63A5BD96C326E5FF_11_mip0.png` | = `Opt_Time_Week07` (also Sun) — pane hidden |
| Back / Next | 64×64 dumps above | NCommonIcon — EN `Back`/`Next` **verified** |

Dump folder:

`%AppData%\Azahar\dump\textures\00040000000F4E00\`

**Option06 note:** in `Pts_Opt_Time_Win`, the `月`/`日` unit panes (`Pic_Opt_Win_tex3`/`tex4`) bind the weekday textures Week01/Week07 (Mon/Sun), so no glyph pair can serve both rows. `tools/deploy_clock_date_order_en.py` makes the rows US `MM / DD / YYYY (Sa)` and `HH : MM PM`: it moves the code-attached `Pos_Opt_Num_*` / `Pos_Opt_Btn_{T,U}_*` anchors in `Lyt_Opt_Time` and the field frames, paints `Opt_Time_tex2` as `/`, rebinds `tex3` to it, and hides `tex4`. AM/PM (`Pos_Opt_ampm`, `window_05`) moves after the minutes and the time row is centered. The spinner arrows (`Pic_Opt_Btn_{Up,D}0N`) draw at their texture's own 32px width instead of vanilla's 48px stretch, so fields pack to English spacing; each `/` and `:` sits outside the neighbouring white field frames (drawn over the part's pictures). Weekday glyphs are untouched. The `( )` around the weekday are baked into `Opt_Time_Win1_img` (RGBA4444, world x≈61..88); the US row is shorter, so the deploy repaints that texture with the brackets 24px left (only changed texels are rewritten; the repo encoder would turn transparent white texels grey) and moves `Pos_Opt_week` 74 → 50 with the date fields, centering the date under the time.

---

## 9. Header string — negative findings

Searched and **not found** as a contiguous payload:

- `code.bin` (UTF-8 / UTF-16 / SJIS / u16 codepoint run / NLP index run)
- `img.bin` (same)
- Main TRB flat + full INDX walk for `本体時計` / `３ＤＳ本体時計`
- Resident TRB
- BCLYT embedded strings in MyroomHeader header layouts

**Resolved (2026-07-20):** title is **not** a contiguous string and **not** DrawText. It is A8 BCLIM `Com_M_Sel_Plate_Text03_06_00` (+ `_01`) in pkg **5245**, bound by `OptionMenu_BindPlateTextures` (slot 6). See §§12.4–12.5.

`optn_tex_optionmenu_05` (MyroomHeader) and the earlier DrawText/`FUN_0024842c` path are **dead ends** for this title.

---

## 10. Emulator / LayeredFS

```text
%AppData%\Azahar\load\mods\00040000000F4E00\
  romfs\img.bin
  romfs\SystemData\TextResource\...
  exefs\code.bin
```

| Path | Use |
|------|-----|
| `…\romfs\img.bin` | Texture packages (spliced) |
| `…\romfs\SystemData\TextResource\*.trb` | Strings |
| `…\exefs\code.bin` | This repo’s patched ExeFS (`release/name_input_code.bin`). Retail code loads BCLIM (**§5.4**); the English overlay also needs the title-loop guard (**§15.7**) and the CESA logo size (**§12.7**). |
| `%AppData%\Azahar\dump\textures\00040000000F4E00\` | GPU dumps |

Custom texture replacements (`pack.json`, `use_new_hash: true`) can briefly remap dumps but caused misbinds/crashes. **OK for RE reconnaissance only** — not a shipping strategy. Prefer archive splice; keep custom/dump/async off unless deliberately testing.

When deploying with `pack_images --deploy-azahar`, prefer splicing onto the **current Azahar mod** `img.bin` if it already has other patches (e.g. CESA), not only vanilla.

Treat dump `extracted/` as mostly **read-only**; write patches through EngPatcher → LayeredFS.

### 10.1 `OpenLinkFile` — Communications stuck on loading (2026-09-18)

**Symptom:** Main-menu **Communication** stays on the loading spinner. Guest is already dead.

**Log (instance A):**

1. `OpenLinkFile Path: [Binary: 0000…]` (was logged as STUBBED).
2. Unmapped `Read32` @ `PC 0x0010CAB4`.
3. Heap smash `Write32 0x33373338` @ `PC 0x0011531C` / `0x00120590`, then `WriteBlock` @ `PC 0x005EF4CC`.

**Not the cause (verified):**

| Suspect | Why it looks related | Why it is not |
|---------|----------------------|----------------|
| Title extra data `00000F4E` “broken” | Communications reads `LP_NET` / `LP_NET_CARD` | Archives present; same file set/sizes as instance B |
| SpotPass extra data `00000321` missing | Log: `Failed to open SpotPass ext data archive` | Boot SpotPass check only (§16). Not the StreetPass Communication menu |
| MultiWin pkg **5237** extras / zopfli salt | Timed with Girlfriend Comm. header work | Packages decompress `unused_data=0`; rolling **5237** back did not stop the smash |
| LayeredFS `img.bin.bak_*` in `romfs/` | Extra overlay files + `OpenLinkFile` in the same log | Still move baks to `_bak/` (`.\ab_test\make.ps1 launch-a`); hang persisted with only `img.bin` + two TRBs |

**Cause:** Azahar `File::OpenLinkFile` created a new session but **did not clone** the current handle. 3dbrew / libctru: “opens a clone / duplicate handle.” The stub set `offset=0`, `size=backend->GetSize()`, `subfile=false`. NLPP opens an extra-data **subfile** (`OpenSubFile`) then `OpenLinkFile`. `GetSize` on the clone then returned the **entire** extra-data blob (tens–hundreds of MB). The game treated that as a small `NLPPARC` record and heap-walked ASCII as pointers (`0x33373338`).

**Fix (local Azahar, not CIA `img.bin`):** `File::OpenLinkFile` snapshots `priority` / `offset` / `size` / `subfile` from the source session *before* `ClientConnected`, then copies them onto the clone. `File::Close` must **not** close the shared backend while another session (the clone) is still live — that zeros later reads and brings the spinner back. Patch in this repo: `ab_test/patches/azahar-openlinkfile.patch`. `.\ab_test\make.ps1 build-azahar` applies it if missing, rebuilds `citra_meta`, and copies `azahar.exe` into `ab_test/azahar_instances/{a,b}/`. Default log line: `OpenLinkFile … clone offset=… size=… subfile=… backend=…`. Drop CIA does not need this — hardware FS clones handles correctly.

**Do not** restore extra data or re-splice **5237** / **5241** for this spinner. **Do not** treat missing `00000321` as a Communication-menu fix.

Texture dump (`Utility_DumpTextures`) floods `Texture size (1x1) is not multiple of 4` and makes a wedged guest look frozen. Leave it off while playtesting. Game Start can look the same with dump **off** — NLPP itself uses 1×1 textures, and a smashed guest keeps the GPU thread alive (**§10.2**).

### 10.2 Game Start hang — parent extra-data `OpenLinkFile` (2026-09-18)

**Symptom:** Tapping Main Menu **Game Start** sometimes freezes. Azahar **reset** tears down the guest (`GDBStub` stop + `Cleaning up process 11`) and the next boot can continue. Looks like a hang, not a crash dialog.

**Live instance A (2026-09-18):** `ab_test/azahar_instances/a/azahar.exe` (`75134fc-dirty`, clone patch **present**). Log rotated to `user/log/azahar_log.old.txt`.

1. `OpenLinkFile Path: [Binary: 0000…] clone offset=0x0 size=0x65a13720 subfile=false backend=0x65a13720`  
   (`0x65a13720` ≈ **1.62 GiB** — ExtSaveData **quota / backend** size, not an on-disk file that large.)
2. Heap smash `Write32 0x33373338` @ `PC 0x0011531C` (file `0x0001531C`, `FUN_00015304` heap unlink), then `PC 0x00120590` / `WriteBlock` @ `PC 0x005EF4CC`. Same ASCII-as-pointer walk as **§10.1**.
3. GPU keeps logging `Texture size (1x1)` (`Utility_DumpTextures: false`) — wedged guest looks frozen.
4. Reset at ~122 s guest time: `Stopping GDB` + process-11 cleanup. That is why reset “fixes” it.

**Same smash as Communications, different FS shape:**

| | Communications **§10.1** | Game Start **§10.2** |
|--|--------------------------|----------------------|
| Game call | `OpenSubFile` then `OpenLinkFile` | `OpenLinkFile` on the **parent** extra-data handle |
| Stock Azahar | Clone reset to full blob (`subfile=false`) | Source **already** the full blob |
| `azahar-openlinkfile.patch` | Fixes — clone inherits the small window | **Does not help** — faithfully copies `size=0x65a13720`, `subfile=false` |
| Hardware | Clones the subfile | `GetSize` is the real extra-data file, not a 1.7 GiB quota |

**Not the cause:** gold bake `img.bin` / Title pkg **5261**, `name_input_code.bin`, extra-data “restore”, missing SpotPass `00000321`, pkg **5237**.

**Do not:** treat this as a Drop CIA / console bug; ship a `code.bin` workaround; restore extra data; re-splice menus. Remaining Azahar gap is `GetSize` / `OpenLinkFile` on the **parent** ExtSaveData archive reporting quota instead of an inner file. That is still HLE. Hardware FS will not expose this.

---

## 11. Patch safety and abandoned approaches

### 11.1 Hard bans (never)

- Full-rebuild `img.bin` with `Image.write()` or `pack_images --full-repack` → black-screen boot.
- Bring back a global MakeStr hook (the removed `src/patch_clock_text.py`) → crash or blank all text.
- BCLIM size/format changes — if encode differs from original length, keep the archive entry.
- Broad image packs without `--only` that skip-fail half of NCommonIcon; scope keys and only replace intended PNGs.
- Shipping Azahar custom-texture packs as the real localization fix.
- `pe` repack that grows a PACK slot, or short zlib + trailing NUL / shrunk `cmp_len` into a compressed ARC (Options freeze / CESA-class crash).
- Treating MyroomHeader `optn_tex_*` as Options/clock titles (use NCommonMSel **5245**).
- **`splice_packages_into_img(bak, …, live MOD)`** when bak ≠ MOD — copies the whole bak over LayeredFS and wipes later EN packages (§12.5.1).
- Per-byte zopfli fine-tune loops on large ARCs (hangs for minutes); use seed retries + bounded scans instead.

### 11.2 Always

- Same-offset / same-length package splice into the **current** LayeredFS `img.bin`.
- Exact-length zlib for compressed ARCs (`unused_data == 0`); see §12.5.2 (zopfli gap-salt **or** SYNC_FLUSH empty-blocks; zero gaps first on large ARCs when needed).
- Backup before each feature deploy (`img.bin.bak_pre_<feature>`); test one change at a time; fully quit Azahar after `img.bin` changes.
- Verify asset identity (MAD≈0 vs dump) before patching “similar” filenames.

### 11.3 Abandoned approaches (do not revive blindly)

1. Global MakeStr UTF-8 hook at `FUN_005a1ec8` (`005A1EC8`) — cave outside `.text` crashed; cave in `.text` blanked all text.
2. Patching SysPopup / OptionClock pill buttons for square Back/Next.
3. Assuming TRB EN for `戻る`/`次へ`/`年`/`月`/`日` updates this confirm chrome.
4. Full `img.bin` rewrite.
5. `FUN_00249fd4` blood-type softkey drawer as clock buttons.
6. Treating prefecture pack `0x107` fill as clock title.
7. Treating `optn_tex_optionmenu_05` / MyroomHeader as Options or clock confirm titles.
8. **`pe` repack that grows a PACK** then selective `ie` rewrite — avoid; keep same package slot size.
9. **Zlib ARC replace with trailing NUL / shrunk `cmp_len`** — freezes Options (same class as CESA white boot). Must be an **exact-length** zlib stream (`unused_data == 0`).
10. **Options redeploy with bak as splice base** — wiped Confirm / Myroom / header EN (2026-07-20). Fixed in `deploy_msel_options_en.py`.

---

## 12. UI localization method

### 12.1 Decision tree (screen still JP despite EN TRB)

1. **GPU-dump** the visible chrome. Note W×H and whether RGB is empty (**alpha text**) vs full color (**baked control**).
2. **Opaque/colored control** (softkey, icon label): pixel-match BCLIM in `img.bin` → EngPatcher PNG → same-size splice. TRB edits will not change it.
3. **Alpha-only “text” that survives a DrawText nuclear remap:** still a **BCLIM** (often A8 menu plate/button). Trace filename strings in Ghidra (`Com_M_Sel_*_Text*.bclim`) → bind function → package. Do **not** assume DrawText.
4. **True runtime DrawText** (help/error lines, some titles): `DrawTextToPane` / MakeStr. Nuclear test: force all DrawText → if chrome stays JP, it’s textures.
5. **List/quest titles already EN but clipped:** TRB string too long for the capsule — **shorten EN** (pane font is global). See §12.6 (To-Do STRI 2837).
6. **TRB already EN for the same words:** wrong path (different asset or runtime buffer). Stop re-translating those keys.
7. **ETC1A4 MultiWin 192×16 bar fried or pixel-y:** BCLIM, not TRB. Zhoumaru stem may be Network or an 8px strip. Full EN 2× as wide as Communication cannot keep ~13px cores — shorten the **bar** copy (Girlfriend Comm. → **Heart to Heart**, **§12.4.1**). Never LANCZOS-fill a plate onto this bar.

### 12.2 Verify identity before patching

- Prefer MAD≈0 against dumps over filename similarity (`OptionClock` ≠ confirm softkeys).
- Confirm package via `image_map.py` + `ie`/`pe`; confirm fmt via `bclimutil.parse_bclim` (ignore Azahar dump “fmt” numbers).
- Shared softkeys (`Com_btn_*` in pkg 5238) affect **all** screens that use them — usually desirable for EN.

### 12.3 Practical loop

1. Hit the screen in Azahar → dump textures.
2. Classify (texture vs DrawText) using §12.1.
3. Patch the smallest surface (one BCLIM set, one TRB slot, or one call site).
4. Same-size splice + LayeredFS deploy → retest.
5. Document new dead ends / wins back into this file and the matching Cursor rule.

### 12.4 Clock confirm + Options — verified in-game (2026-07-20)

| Piece | Kind | Status |
|-------|------|--------|
| Back / Next | ETC1A4 BCLIM `Com_btn_{m,t}01_b` @ 5238 | **EN verified** |
| Confirm `決定` | ETC1A4 BCLIM `Com_btn_k01_b{,ON}` @ **5238** | Deployed (`OK`) — `tools/deploy_confirm_btn_en.py` |
| Quit `やめる` | ETC1A4 BCLIM `Com_btn_y01_b{,ON}` @ **5238** | Deployed (`Quit`) — Zhoumaru `NCommonIcon.check`; `tools/deploy_softkey_quit_en.py` (Save Export confirm, shared) |
| Clock header `３ＤＳ本体時計` | A8 BCLIM `Com_M_Sel_Plate_Text03_06_00` (+ `_01`) @ **5245** | **EN verified** (`3DS System Clock`) |
| Options header + buttons + Display/Sound plates | A8 BCLIM Text03 / Text04_04 @ **5245** | **EN** (Options / Display Settings / Sound Settings / Network / Password + **Communication Settings** plate) — `tools/deploy_msel_options_en.py` / `deploy_msel_opt_plates_en.py`. Menu button `Btn_Text04_04` stays Zhoumaru AA, same weight as Display / Sound / Password. A coverage mask is the header plate only; masking the button makes a heavier stroke. |
| Password entry window `パスワード` | ETC1A4 `Pass_Win01` @ OptionPassword **5251** | **EN** (`Password`) — `tools/deploy_optionpassword_en.py` (Zhoumaru; not DrawText) |
| Password entry header `パスワード入力` | A8 rewrite of `Com_M_Sel_Plate_Text03_05_00` @ **5245** (`OptionMenu_BindPlateTextures` slot 5) | **EN** (`Password Input`) — Zhoumaru. Vanilla plate is ETC1A4 and misses the slot; encode as A8 like the other Options plates. MultiWin `Text03_05` @ **5237** is a different bind (`FUN_00255a18` idx 0x1f), not this screen. |
| Display Settings panel | RGBA4444 `Opt_TxtItem_{Help,Message}` + `Opt_HelpBtn_{A,B}_*` @ Option **5247** | **EN** (`Help Display` / `Message Speed` / `Every Time` / `Once`) — `tools/deploy_display_settings_en.py` |
| Sound Settings panel | RGBA4444 `Opt_txtItem_{SE,VOICE,MIC}` @ Option **5247** | **EN** (`SE` / `Voice` / `Mic Sensitivity`) — same script (also `deploy_sound_settings_en.py`) |
| Floating `初期設定` (Defaults) | ETC1A4 `Com_btn_sy01_{a,b}` @ **5238** (not pkg **5247**) | **EN** (`Restore Default`) — Zhoumaru `NCommonIcon.check`; `tools/deploy_softkey_defaults_en.py`. Twin BCLIM also in Common02Icon **4184** `C_Com_icon_Sy` (already in bake). |
| My Camera right tab `設定` | ETC1A4 `C_Com_icon_Setting{,ON}` @ Common02Icon **4184** (part `Pts_C_Com_icon_s`, pane `C_Com_Setting_RG`, one fixed texture) | **EN** (`Select`). The `s` softkey slot (`0x7c1b80` table, no variants) is shown only by the camera UI (`FUN_001f5a9c(mgr, 4, 1)` @ `0x2d07c0` / `0x2d0d14`). It is shown on both the equipment list and the single-effect picker. On both screens it means "set/choose", so Zhoumaru's **Settings** read wrong in the picker. The `.check` masters are re-rendered: the text-free background is rebuilt from the Settings / Confirm / Reply / Send tabs, and "Select" is set in Arial 15.5 px at the Settings center and baseline, then packed by `pack_images`. |
| Camera Settings note `撮影モード中でも特殊効果を変更することができます。` | RGBA `CamSet_Alert01` 176×32 @ CameraSetting **4151** | **EN** (`Special effects can still be` / `changed in Photo Mode.`). The Zhoumaru master read "During in Photo Mode, special effects can still be changed." `tools/render_camset_alert_en.py` re-renders it in the `CamSet_Alert00` style (Arial 13.25 px, ink 51) into `CameraSetting.check`; `pack_images` bakes it. |
| My Camera **Restore Default** softkey (new) | Common02Icon **4184** slot 3 `Pos_C_icon_Sy` / `Pos_C_icon_hSy` (`C_Com_icon_Sy`, already EN). Softkey slots (name table `0x6c1af0` file, stride 0x24): 0 `t`, 1 `k`, 2 `m` Back, 3 `Sy`, 4 `s` Select | **Display only.** Vanilla camera never shows slot 3. `src/patch_camera_restore_default.py` points the equipment list's Back calls (`SetSoftkey` `FUN_001f5a9c` @ `0x2d0564` show / `0x2d08e0` hide, in `FUN_002d0438`) at a cave @ `0x68ff50` that repeats the call for slot 3. The drawn pane is `Pos_C_icon_Sy`, placed every frame at the slot's base (`slot+0xC`, set by the hold-angle setter `0x1f60a0` from the saved `Pos_C_icon_hSy` spot `slot+0x24` when held sideways) plus the slide offset (`0x1f5d3c`), so editing the layout pane at runtime does nothing. The cave writes (121, −85) to slot 3's `+0xC` and `+0x24` (`mgr+0x114` / `mgr+0x12C`) before showing it, and the vanilla (87, −97) back on hide (another screen also shows slot 3). **Press:** `src/patch_camera_defaults_reset.py` asks first. The list's Back check (`ldrb r0, [r6, #0xdb]` @ `0x2d07c8`) becomes a call that reads slot 3's pressed byte `[mgr+0x10f]`; on a press it opens the game's message dialog `FUN_00195fa4(*0x8bfa7c, layout 53, mode 3, 2 = Yes/No, style 2, …)` (the album wallpaper confirm's call, `0x2ded38`), keeps the handle in `r4+0x4c` (picker sub-state, −1 while the list runs) with `r4+0x5d` (padding) as the open flag, and jumps to the list's exit hide `0x2d08d4` (Back, slot 3 via the softkey cave, Select). The active-list check (`ldrb r0, [r4, #0x52]` @ `0x2d0760`) polls `FUN_00196ff8`: 1 = Yes, 2 = No (also for a failed open, handle 0), else return 0 and leave the list alone. On Yes it unequips every camera category except the Memory Card: operator `r4[0x84+cat*4] = -1`, then `SetCameraEquip(cat, -1)` `0x5cfb04` (the picker's Equip setter → `0x2e1094`: `save+0xC+cat*2 = -1`, clears the category bit in `save+0x59`), so it saves like a normal equip, then `CalcCameraStats(r4+0x68)` `0x5cdd9c`. Yes and No both set `r4[0x50]=r4[0x51]=1` (return-from-picker redraw, re-shows Back/Restore Default) and `r4[0x58]=-2` (re-shows Select for the cursor). Categories are not in row order (row setter `0x1e380c(list, row, text)`): cat 3 = Mem. Card (row 0, never offered by the picker), 1 = Lens, 4 = Stabilization, 2 = S. Effects, 0 = Parts (row 4). **Sentence:** pack `0x1901` slot = `table[layout] + mode` (`0x6c6f5c`); layout 53 starts at 498 and the vanilla sub has 501 slots, so `append_confirm_message` (last step of `tools/deploy_name_kanji_trb.py`) adds slot 501 → a new UTF-8 STRI entry, inserting 4 bytes in INDX (u16 + pad) so later offsets keep their alignment. **Room:** the caves sit in the dead body of `FUN_000ea964` (`0xea968`–`0xeab80`), whose entry `patch_spotpass_skip` stubs to `bx lr`; the patch refuses to apply without that stub. |
| Message speed sample `メッセージ速度テストです。` | UTF-8 in `code.bin` @ `0x005D1928` + typewriter `FUN_002d544c` | **EN** (`This is a text-speed test.`) — in-place pool rewrite in `patch_message_speed.py` §21.7 |
| Extra-data recreate warning `作成には時間がかかるので…` | DrawText / TRB STRI **4429** (`Lyt_C_Com_Win01` `Tex_Sentence`; SysPopup). Not `Com_Win_Warning` BCLIM (that is empty chrome). | **EN** — `translations.json`. Sibling create/start strings STRI 4431–4434. |
| Anywhere Date empty list `デートデータがありません。「デートの編集」から…` | DrawText / TRB STRI **25183** on `Lyt_De0200` Opt_Win (no body BCLIM; DateEdit `De_*_Txt` are short labels). | **EN** — full JP key in `translations.json`. A truncated key ending `デートを作` never matched, so LayeredFS kept JP. |
| Options help line | DrawText / TRB | Already EN |
| 年 / 月 / 日 | Option06 A4 @ 5248 (`Lyt_Opt_Time` + `Pts_Opt_Time_Win`) | US `MM / DD / YYYY (Sa)` centered under `HH : MM PM` (baked `( )` repainted 24px left, native-width spinner arrows) — `tools/deploy_clock_date_order_en.py` |
| Gallery home | ETC1A4 Text02 @ **5244** | Deployed (`Gallery` / Event / Illustration / Options). `deploy_msel_menus_en.py` keeps Zhoumaru masters in vanilla ETC1A4 (RGB flattened to the master ink) for **5240** / **5241** / **5242** / **5244**; A8 dropped the gray ink. Font-rendered labels there stay A8 |
| Event Gallery rows | ETC1A4 `Com_M_Sel_Btn_Text02_01_01..04` @ **5244** | Zhoumaru `NCommonMSel(4).check`: Memory / Dream After / Trip Memory / Drama Gallery |
| Event Gallery girl-list headers `告白までの思い出` / `旅の思い出` / `青春の１ページ` | ETC1A4 MultiWin `Text02_01_01..04` @ **5237** + A8 plates @ **5244** | Plates **Memory Gallery** / **After the Dream** / **Trip Memory Gallery** / **Drama Gallery**. Dream list header is **Dream Gallery**. Illustration row **Special** is **Special Gallery**. MultiWin `01_01` PNG is Friend's Memory — do not use |
| Gallery **submenu white headers** | ETC1A4 `Com_MultiWin_W01_Text02_*` @ **5237** via `FUN_00255a18` | Deployed (`Gallery` / Event / Illustration / Dream / Special / Gallery Options) — `tools/deploy_multiwin_headers_en.py` (plates of same labels also in **5244**) |
| Gallery girl-select labels | ETC1A4 `Gallery_txt01..03` + RGBA4444 `Gallery_txt04..06` + `Gal_girl_select{M,N,R}` @ **5153** | Deployed (`Preview` / `Slideshow` / `All` + heroine names on list + Dream Gallery buttons) — `tools/deploy_gallery_common_en.py` |
| Gallery Options strips `再生スピード` / `呼ばれ方` | ETC1A4 `Gallery_txt08` / `Gallery_txt09` @ **5153** | Deployed (`Playback Speed` / `Called As:` — Profile confirm copy; Zhoumaru). `Gallery_txt07` stays vanilla `BGM` (Zhoumaru dump is wrong Fitness). Same deploy. |
| Trip Memory Gallery top-right lock toggle `解除` | RGBA4444 `Com_btn_rk01_b{,ON}` / `Com_btn_rk02_b{,ON}` @ **5153** (36×36, only copy in img.bin) | Deployed (`Lock` / `Unlock`; Zhoumaru `Gallery_Common.check/timg`, pinned — the nested `Gallery_Common/timg` revision reads `Locked`, a state, and `find_ui_png` would pick it). NCommonIcon **5238** has its own ETC1A4 64×64 twins, already EN. Same deploy. |
| Special Gallery zoom softkeys `拡大` / `縮小` | RGBA4444 `Gal_Kakudai01` / `Gal_Kakudai03` @ **5153** (40×40, only copy in img.bin) | Deployed (`Zoom In` / `Zoom Out`; Zhoumaru nested `Gallery_Common/timg` revision — the top-level `timg` copy reads only `In` / `Out`). Same deploy. |
| Communication home | ETC1A4 Text04 @ **5241** (Heart to Heart pill/plate font-rendered A8) | Deployed (`Communication` / Heart to Heart / Business Card / Wireless Battle) |
| Girlfriend Comm. session rows `２人会話を募集` / `３人会話を募集` / `会話に参加` | ETC1A4 `Com_M_Sel_Btn_Text04_01_04..06` @ **5241** | Zhoumaru `NCommonMSel(7).check`: **Find Two-Person Chat** / **Find Three-Person Chat** / **Join Chat** — `deploy_msel_menus_en.py` |
| Wireless Battle session rows `対戦相手を募集` / `対戦参加` | ETC1A4 `Com_M_Sel_Btn_Text04_03_01..02` @ **5241** | Zhoumaru `NCommonMSel(7).check`: **Find Battle Opponent** / **Join Battle** — same deploy |
| Profile Card edit menu `名刺編集` + rows `デザイン変更(表面)` / `表示設定(裏面)` / `添付画像(裏面)` / `メッセージ編集(裏面)` (+ exchange / select / sticker rows) | ETC1A4 `Com_M_Sel_Btn_Text04_02_00`, `_04..12` + `Com_M_Sel_Plate_Text04_02_02..08` @ **5240** | Zhoumaru `NCommonMSel(8).check`: **Edit Profile Card** / Edit Design (Front Side) / Edit Display (Back Side) / Attach Photo (Back Side) / Edit Message (Back Side) / Find Exchange Partner / Join Direct Exchange / Edit / Select Profile Card / Apply Sticker. Fits the 5240 zopfli slot without hard glyphs. `deploy_msel_menus_en.py` |
| Girlfriend Introduction / Double Date rows | ETC1A4 `Com_M_Sel_Btn_Text04_01_07..10` @ **5241** | Zhoumaru: **Introduce Girlfriend** / **Get Introduced** / **Find Couple** / **Join Double Date** |
| Girlfriend Comm. white header `カノジョ通信` | ETC1A4 MultiWin `Text04_01_00` (+ `01_01`) @ **5237** + A8 plate `Plate_Text04_01_01` @ **5241** | **Heart to Heart** — see **§12.4.1**. Home-menu row `Btn_Text04_01_01` is the same wording. Loading hang was Azahar `OpenLinkFile` — **§10.1**. |
| Business Card submenu | A8 Text04_02 @ **5240** | Deployed (header + My/Friends/Direct Exchange/StreetPass) |
| Communication settings rows `すれちがい通信` / `いつの間に通信` / `ダブルデート` | RGBA4444 `Commu_Op_Text02/03/04` @ **4185** | **StreetPass** / **SpotPass** / **Double Date**. Zhoumaru Text02/Text04 are ToDoList / Gallery. Help line `Commu_Op_Text01` is the Zhoumaru ON/OFF sentence composited from alpha (RGB dump was noisy). The SpotPass row (`Pos_Text03`, `Pos_Btn_Change02`) and the DATA button (`Pos_Data_Btn`) are hidden and moved to y −1000 in `Lyt_Commu_Option.bclyt`: SpotPass state is read back from BOSS queries that `patch_spotpass_embed` stubs to 1, so OFF never stuck, and DATA needs the servers. The operator code (`0x104000..0x106800`) is vanilla. `tools/deploy_commu_option_en.py` |
| Communication settings header `通信設定` | ETC1A4 `Com_M_Sel_Plate_Text04_04_00` @ **5241** (144×28) | **Communication Settings**, same cap line and face as the Gallery plates (Zhoumaru button glyphs, y=8). Mode 6 on the settings open binds this plate from the Communication archive. The menu row is the same words: `Com_M_Sel_Btn_Text04_04_00` (246×48, Geomanist). MultiWin `Text04_04_00` @ **5237** and the Options plate @ **5245** were already EN and are not this bar. `tools/deploy_commu_settings_header_en.py` (after `deploy_msel_menus_en.py`). |
| StreetPass Settings slot badge `登録中` | ETC1A4 `Com_PassMarker02` (48×16) @ **5237**, `Pts_PassMarker` (arrow icon is `Com_PassMarker01`, no text) | **REC.** Zhoumaru `NCommon.check` master, vanilla yellow. `tools/deploy_multiwin_headers_en.py` (the 5237 last writer; in both the `--full` and the extras list). |
| Select Save Data / StreetPass / Friends headers | plates @ **5240** | Deployed |
| Select Save Data **表面 / 裏面** toggle | ETC1A4 `B_Card_b_btn_lite` @ **5238** (highlight `B_Card_b_btn_on`, pill `B_Card_b_btn_base` stay) | **Front Side / Back Side** — Zhoumaru `NCommonIcon.check`. Last-writer on **5238** after Restore Default so the softkey chain cannot drop it. `tools/deploy_card_side_btn_en.py` |
| Friends list sort `受信日時` | LA8 `Flist_Txt03` @ Card **4152** | Deployed (`Received Date`; Zhoumaru `Card.check` master as LA8. fmt 3 is LA8, so the old "yellow key / cyan ink" read was LA8 bytes decoded as RGB565 and shipped a 1-bit slab) |
| Mail sort popup `並べ替え方法` | ETC1A4 `Mail_PopTxt04` / `05` + RGBA4444 Cancel @ Mail **5207** | Deployed (`Sort Method` / Timestamp·Sender·Lock / `Cancel`; Heisei self-render — `deploy_mail_sort_en.py`; not Zhoumaru) |
| Save-card field labels `名前` / `カノジョの名前` | RGBA4444 `B_Card04_txt01` / `txt06` @ Card **4152**, **128×28** | **Name Display** / **GF's Name** (Zhoumaru, same face as the other Edit Display (Back Side) rows; 本名 / HN toggle `Bc_04_b_btn1_lite` fitted to the pill). The two-bar pink screen is a different draw — see **§12.4.5**. A blank folder from the main menu is `FUN_0014ed0c` — **§12.4.6**. |
| Business Card field-label stickers `名前` / `呼ばれ方` / `出身地` / `呼び方` / `カノジョの名前` | ETC1A4 `Seal_T000`–`T004`, **160×64**, one per package `ExCardCommonT000..004.arc` @ **4315–4319** | **Name / She Calls Me / Hometown / I Call Her / Girlfriend's Name**. Vanilla plate with the tab rows re-interpolated over the old glyphs (the Chinese-patch PSDs have seams), DF Chubu Maru Gothic W7 in each sticker's ink + pale halo. `tools/render_card_seal_labels_en.py` → `assets/images/ExCardCommonT00N/timg/`, baked by `pack_images`. `Seal_T005`+ are award/play-style badges, still JP |
| Profile header + field labels | A8 `Com_M_Sel_Plate_Text01_00_00` @ **5246** + RGB565 atlas `Profile_Info_Profile_t` @ **5252** | Header **Profile** — see **§12.4.2**. Field labels Heisei W5 size 15 2× AA + vanilla chroma ramps (Last Name / First Name / Birthday / M·D / Blood / Hometown). Order is the JP fields (姓 then 名), not Western — **§12.4.4**, `tools/deploy_profile_en.py` |
| Profile Written/Called names | RGB565 `Profile_Info_Call01_t` @ **5252** | Deployed (`Last Name` / `First Name` / `Written` / `Called`; chroma AA, not 1-bit) — **§12.4.4**, `tools/deploy_profile_en.py` |
| Profile confirm list `苗字` / `呼ばれ方` / `名前` / `HN` / `誕生日` / `血液型` / `出身地` | RGB565 `Profile_Info_Check03` @ **5252**, **240×168**, plus cursor chip RGBA4444 `Profile_Info_Check02` 76×24 | **Last Name / Called As / First Name / Called As / Username / Birthday / Blood Type / Hometown**. Check03 is the sheet. `Pts_Prf_Info_Check_Tag_Act00` fades `Pic_Check02` (`H N :`) over the Username row once the cursor starts. Heisei W5 size 13 on both. Zhoumaru Check02/Check03 PNGs are gray mocks. `tools/deploy_profile_en.py` |
| Profile hometown region chips `全国` / `北海道東北` / … | RGBA4444 `Profile_Btn_Com02_Text01..08` @ **5252** | Deployed (Zhoumaru: Nation / Hokkaido Tohoku / Kanto / Chubu / Kinki / Chugoku Shikoku / Kyushu Okinawa). Two-line EN is contain-fit to a **6px** side inset so it stays inside the rounded pill — **§12.4.3**. |
| Myroom main buttons | ETC1A4 `main_tex_{yotei,sleep,mail,tel}_RGBA4_NEW` + `main_tex_love_RGBA4` + `common_modoru_RGBA4` @ **5380** | Deployed (`Schedule` / `Sleep` / `Mail` / `Phone` / `Love Plus` / `Back`) — `tools/deploy_myroom_main_en.py` (Love Plus is rendered with `render_menu_label` (§ Menu-row lettering) at wght **700** / 9 px caps to match the Zhoumaru Youth Story pill beside it; Zhoumaru's own love master reads `LovePlus`. Pink NEW badge is separate) |
| In-room Options overlay `オプションメニュー` | ETC1A4 `optn_tex_optionmenu_RGBA4` + `optn_tex_option{hyouji,sound,jikan,real,skip,kabegami}_RGBA4` @ **5380** + header `optn_tex_optionmenu_{RGBA4,01..05}` @ **5575** | **EN** (`Options Menu` / Display / Sound / …) — Zhoumaru; `tools/deploy_myroom_options_en.py`. Not hub Options **5245**. `optionkabegami` dump is a black slab — re-render Wallpaper with `render_menu_label` (§ Menu-row lettering). Shared-ARC writers from vanilla wiped these until this last-writer. |
| In-room WEB hub `TOWANO.NET` / `とわのウォッチャー` | ETC1A4 `web_tex_{net,watcher}_RGBA4` @ **5380** | **EN** (`TOWANO.NET` / `Towano Watcher`) — Zhoumaru; `tools/deploy_web_hub_en.py` (after map hub). |
| In-room Mini-game hub `ミニゲーム` / `ぱずるだま` / `ツインビー+` / `イーアルカンフー+` | ETC1A4 `game_text_{title,puzzle,twinbe,kanfu}_RGBA4` @ **5575** + **5380** | **EN** (`Mini-Game` / `Puzzle-dama` / `TwinBee+` / `Yie Ar Kung-Fu+`) — Zhoumaru title/TwinBee/Kung-Fu; puzzle dump is wrong `Subarudama` → re-render `Puzzle-dama` with `render_menu_label` (§ Menu-row lettering) (the old hard-threshold Heisei render looked deep fried). `tools/deploy_minigame_hub_en.py` (after web hub). |
| Mini-game start screen `3DS本体をよこに持ちかえてください` / `準備ができたら🅐ボタンを押してね` / `LとRを同時に押すと…` | Raw `.l2mgtex` ETC1A4 (not BCLIM, `src/l2mgtex.py`: 0x80 header w/h/fmt 13/len + PICA data), one zlib element each, in pkg **95** `AttentionStart` (`005` 256×64 both blue lines, `006` 512×32 title, `007` 256×64 A line, `008` 512×256 composite). The end screen pkg **94** `AttentionEnd` reuses the A line as `005` 256×32 | **EN** (`Please hold the 3DS system sideways` / `Press the Ⓐ Button when you’re ready` / `Press L and R at the same time to end the game`). Masters cut from the EN mockup by `tools/cut_minigame_attention_en.py` into `assets/images/minigame/`. `tools/deploy_minigame_textures_en.py` splices each texture at the vanilla `cmp_len` (empty-block padding, never gap salt). The title is 23 px with 5 alpha levels: 16-level edges overflow its 3682-byte slot. The A line is width-bound to the 256 px strip (~17 px tall). The `AttentionEnd` title `楽しかったよ また遊んでね♪` (`006`) is still JP. Mini-game textures live in pkgs **94–155** (`*.l2rg` layout + `NNN.l2mgtex`); none are in `image_map.py`. |
| Puzzle-dama how-to-play card `対戦パズルの真骨頂！` / `もっともえろ！対戦ぱずるだま` / `操作方法` / `移動` `左回転` `右回転` | pkg **117** `InstCard` `000.l2mgtex`: one 512×256 **RGBA8** (fmt 10, 8×8 Morton tiles, A B G R) texture with the 320×240 bottom-screen card at (96, 8). Left half x 96–256 is the controls card; right half is the `秘密のたまは2種類！` card. TwinBee+ / Yie Ar Kung-Fu+ cards are pkgs **135** / **141** (same layout) | **EN** both halves. Left: `THE ULTIMATE PUZZLE BATTLES!` / `MORE MOE! BATTLE PUZZLE-DAMA` / `CONTROLS` / `MOVE` `Rotate L` `Rotate R`. Right: `There are 2 types of secret balls!` / `BIG BALL SECRETS` / `SMALL BALL SECRETS` / …. `tools/cut_minigame_instcard_en.py` registers each EN screenshot on its vanilla half, takes only the changed pixels (diff mask, grown, whole box for text lines, feathered), and quantizes them to 256 colours. Raw screenshot noise compressed to ~105 KB for the left half alone against the 87894-byte slot. With the palette both halves are ~90 KB at zlib-9 and ~85 KB with zopfli, which the deploy falls back to. The small logo is then synced with the title screen (`sync_logo`): EN `PuzzleTitle_*` bubbles M / O / E and the BATTLE burst are pasted at the card positions of the JP pieces (bubbles 0.29×, burst 0.26×), and the mockup's MOE! burst and small green BATTLE label are covered or inpainted. That leaves ~340 bytes of zopfli headroom in the slot. `tools/deploy_minigame_textures_en.py`. |
| TwinBee+ how-to-play card `ベルをとってパワーアップ！` / `操作方法` / `移動` `ショット` `ボム` | pkg **135** `InstCard` `000.l2mgtex`, same 512×256 RGBA8 layout as pkg 117 (slot 90897) | **EN** both halves. Left: `Grab bells to power up!` / `CONTROLS` / `MOVE` `SHOT` `BOMB`. Right: item list (`Bonus Points`, `Repairs your arms if you lose both!`, `Speed Up`, `Twin Cannon`, `Barrier`, `Clone`). Same `tools/cut_minigame_instcard_en.py` pipeline (`SETS` per package; the logo sync is Puzzle-dama only). The EN pixels use a 64-colour palette here: at 128+ both halves overflow the 90897-byte slot. |
| Yie Ar Kung-Fu+ how-to-play card `功夫の極意を体で受けてみよ！` / `操作方法` / control rows | pkg **141** `InstCard` `000.l2mgtex`, same 512×256 RGBA8 layout (slot 85983) | **EN** left half (`Feel the essence of Kung-Fu firsthand!` / `HOW TO PLAY` / `Move Left/Right` `Long Jump` `Jump` `Crouch` `Punch` `Kick`); the move-list half is still JP. The mockup art is softer than the game's, so a diff mask flagged every edge and the auto fit skewed the frame: this card uses a fixed two-axis fit (0.23 × 0.2295, offset 5, 0) and replaces three explicit regions (title line, plate text, control rows incl. the mockup's arrowed d-pad icons). |
| Puzzle-dama title logo `もっと` / `も` `え` `ろ` / `対戦` / `ぱずるだま` | pkg **125** `Title` RGBA4444 (fmt 9) `.l2mgtex` pieces: `010` 128×128 heart, `007`/`006`/`008` 64×64 bubbles (`005` `!` unchanged), `011` 256×128 burst (animated scale, ~0.66× in the mockup frame), `009` 512×128 logo. Background tile is `002` (ETC1 fmt 12, 64×64). `000`/`001` (score panels `通信プレイ回数`…) still JP | **EN** (`MORE` / `M` `O` `E` / `BATTLE` / `PUZZLE-DAMA`). `tools/cut_minigame_title_en.py` (scipy + cv2): fitted background tile → element mask; bubbles/heart/burst keep the JP silhouette (hidden parts take JP or nearest-visible pixels); logo is bounded by its magenta outer ring. Draw order front→back: bubbles, logo, heart, burst. Each piece is palette-quantized (32–64 colours) to fit its zlib slot; raw resampled art was ~2× the slot. |
| Puzzle-dama character-select names `デキシー` `まなか` `ミミ` `ねね` `ニャミ` `パステル` `りんこ` `ルキア` `シャロン` `しおり` `ひかり` | pkg **120** `Select` ETC1A4 128×32 `.l2mgtex`: blue under PLAYER `137`–`147`, red under COM `149`–`159` (same order; `148` is the plate art). The curved names `092`–`115` (`SHALON`, `DEXIE`, `RUQUIA`, …) and `PLAYER`/`COM` are already EN. Footer: see the row below | **EN** (`DIXIE` `MANAKA` `MIMI` `NENE` `NYAMI` `PASTEL` `RINKO` `RUQUIA` `SHARON` `SHIORI` `HIKARI`). `tools/cut_minigame_select_names_en.py` renders Arial Rounded MT Bold (Windows font, not committed) in the mockup's SHARON colours: white on navy / light pink on maroon. Slots are 634–1203 bytes, so caps are 13 px (mockup ~17) and each strip keeps the most alpha levels whose zopfli stream fits (16 down to 2). |
| Puzzle-dama course plates `初級コース` / `上級コース` | pkg **120** `Select` ETC1A4 256×64 `070` (blue) / `071` (red). Both plates stick ~15 px off the screen edge | **EN** (`BEGINNER COURSE` / `ADVANCED COURSE`). `tools/cut_minigame_select_course_en.py`: the vanilla plate with its JP text replaced by its own checker, then each row flattened to its mean colour, plus the mockup lettering keyed by colour at 75% size. Full-size lettering was ~2.4 KB against slots of 2272 / 1960; 75% on the flat plate is the largest that fits the red slot. **Do not re-lay out a package to make room:** rewriting pkg 120 at the same length with later streams shifted (16-byte starts, `cmp_off`/`cmp_len` updated, shared streams kept, every element decompressing correctly) hung the game on a blank blue top screen after the Puzzle-dama title, before character select. Cause unknown; something else must depend on the vanilla stream offsets. |
| Puzzle-dama attack-pattern prompt `こうげきだまのパターンをえらんでね♥` | pkg **120** `Select` ETC1A4 256×64 `015`, drawn 1:1 | **EN** (`Choose an attack pattern! ♥`). `tools/cut_minigame_select_prompt_en.py` keys the mockup's pink lettering (hue excludes the orange TIME LIMIT dial), grows it by the white outline, and keeps the most alpha levels that fit the 3108-byte slot (6; full edges are ~3.5 KB). |
| Puzzle-dama footer `✚選択` / `Ⓐ決定` | pkg **120** `Select` ETC1A4 64×32 `123` / `122`, drawn 1:1, icon in columns 0–21 | **EN** (`✚ SELECT` / `Ⓐ DECIDE`). `tools/cut_minigame_select_footer_en.py` keeps the vanilla icon and fits the mockup word (keyed off the bar green) into the free 40 px: ~13 px tall, 70% condensed. The mockup words are ~80 px wide at 1:1. |
| Puzzle-dama end-of-round stamps `まけ` / `かち` | pkg **116** `GameMain` ETC1A4 128×64, drawn 1:1: word `043` / `125` plus shadow `044` / `126` (the word's alpha extended 0–4 px down, 0–1 px right, flat (43,43,43) on every texel; the words store white under clear texels) | **EN** (`LOSE` / `WIN`). `tools/cut_minigame_result_en.py` keys the mockup lettering by outline + fill (the LOSE navy test excludes the purple stripes behind it), adds the white outline, scales to 74% (slots 1805 / 1750, shadows ~470), and rebuilds the shadows from the EN alpha. Uniform shadow RGB is what makes the shadows fit. Other JP in pkg 116 (`れんさ`, pause / continue menus, STAGE BONUS rows) is untouched. |
| Puzzle-dama high score `ハイスコア更新！` / course badges `初級` `上級` | pkg **119** `Result`: `004` 256×64 RGBA4444 banner, `000` / `001` 32×32 ETC1A4 badges. pkg **118** `Ranking` `181` / `182` are byte-identical badge copies | **EN** (`NEW HIGH SCORE!`, `EASY` / `HARD`). `tools/cut_minigame_highscore_en.py`: the banner is the mockup lettering keyed by its reds, shadow turned into semi-transparent black, palette-quantized to 32 colours for the 5332-byte slot (raw ~9.3 KB). The mockup only shows EASY, so both badges are rendered (vanilla badge, kanji painted out per row, white two-line Arial Rounded MT Bold squeezed to the badge width); HARD fits its 383-byte slot by 3 bytes. Anchor for the mockup: the unchanged TOTAL SCORE panel `016`. |
| Schedule header `予定入力` | ETC1A4 `scd_toptex_RBGA4` @ MyroomHeader **5575** | Deployed (`Schedule`) — `tools/deploy_schedule_header_en.py` (live-package splice) |
| Mail home | ETC1A4 `mail_toptex_RBGA4` @ **5575** + RGBA4444 `mail_tex_{jyusin,shinki,chak}` + `C_Btn_Play_{Off,On}` + `Sel_Tex_ma02_01..05` @ **5207** | Deployed (`Mail` / `Inbox` / `New Message` / **Ringtone Settings** / **Play** / Girlfriend·Friend·Contact·Info·**Mystery** Mail) — `tools/deploy_mail_home_en.py`. Inbox / New Message / `chak` + Play are Zhoumaru (gray, like vanilla); inbox categories are rendered with `render_menu_label` (§ Menu-row lettering) (Zhoumaru left 01 JP and called 05 Apology). |
| Mail compose / phone / emoji chrome `挨拶` `愛の言葉` `気分送信` `特殊`, `絵文字選択`, `着信履歴`…, emoji names, `確認` / `返信`, OK | RGBA4444 / ETC1A4 `Mail_SendType_T01..04`, `Mail_PopTxt03`, `Sel_Tex_na01..03`, `Sel_Tex_te01..11`, `Tel_PlayBtn_*`, `Emoji_Name_01..24`, `C_Com_icon_{Confirm,Repry1}`, `C_Com_Win01_Btn02_Ok_*` @ Mail **5207** | Deployed from Zhoumaru `Mail.check` via `ZHOUMARU_ONLY` in `tools/deploy_mail_home_en.py`. That script rebuilds Mail.arc from vanilla, so these shipped JP until listed. Phrase rows (`Tex_Reply_Text` on `Pts_Mail_Btn02`) were clipped at 128 px inside the 200 px pill (`Good nigh…`); the pane and `FUN_001acc64` now lay the line out at 180 px (`patch_mail_reply_width.py`). `C_Com_icon_Repry2` (送信 Send) stays JP: Zhoumaru labeled it Reply. The Mail header is owned by `deploy_schedule_header_en.py` |
| My Data home | ETC1A4 `mydata_toptex_RGBA4` @ **5575** + `mcmn_tex_{todo,status,item,camera}` @ **5380** | Deployed (`My Data` / `To-Do List` / `Status` / `Item List` / `My Camera`). All four buttons are Zhoumaru `Myroom.check` masters — `tools/deploy_mydata_en.py`. `tools/deploy_schedule_header_en.py` (the 5575 last writer) packs the gray Zhoumaru `MyroomHeader.check` masters for Schedule Entry / Mail / Phone / To-Do / Status / Item List / My Camera. `My Data` is rendered to match them, because the Zhoumaru `mydata_toptex_RGBA4` master is letter-spaced |
| Album `アルバム` / `検索` / `実行` / export + search popups / wallpaper picker | ETC1A4 `album_top_tex` @ **5575** + every `Album.check` master (RGBA4444/ETC1A4) @ Album **4149** | Deployed. The header is rendered gray `Album` by `tools/deploy_schedule_header_en.py` (the Zhoumaru master is a letter-spaced `inbox`). `tools/deploy_ui_buttons_en.py` rebuilds 4149 from vanilla, so its Album group lists every Zhoumaru master (Search / Execute / Bulk Export / popups / Wall_*); before that, only Delete shipped EN |
| WEB header `W E B` | ETC1A4 `web_toptex_RGBA4` @ MyroomHeader **5575** | Deployed (Zhoumaru gray `WEB`) — `tools/deploy_schedule_header_en.py`. `tests/test_zhoumaru_coverage.py` caught it: no 5575 writer listed it |
| Status / boyfriend-power stats + `所持リッチ：` / `ゲームコイン交換` | ETC1A4 `stat_tex_{undo,chisiki,kanse,miryoku}` @ **5501** + `Scd_Status_Tit_{M,K,S,C}` colored pills, RGBA4444 `Scd_Result_Rich_Text`, RGB5A1 `Scd_Result_Btn_Exchange_Text` @ **5255** | Deployed from the Zhoumaru `KareshiPower.check` / `ScdStatus.check` masters (`Fitness` / `Intel.` / `Sense` / `Charm`, `Owned Rich:`, `G-Coin Exchange`) — `tools/deploy_status_stats_en.py`. Both packages rebuild from vanilla, so the script lists every master. The older font render dropped the pill colors and shipped `所持リッチ：` in Japanese |
| To-Do submenu | ETC1A4 `mydata_toptex_01..06` @ **5575** + RGBA4444 `Que_Txt01{b,d}` @ Quest **5253** | Deployed (headers + `To-Do List` / `History`) — `tools/deploy_todo_en.py` |
| To-Do History points | RGBA4444 `Que_Txt01c` @ Quest **5253** | Deployed (`Earned ToDo Points:`) — `tools/deploy_todo_en.py` packs every `Quest.check` master, including 01b/01c/01d, Deadline / Success Condition (`Que_Txt02*`) and `Quest_TimeLimit_*`. The old `deploy_todo_hist_en.py` rebuilt 5253 from vanilla after it and put those back in Japanese; it is removed. |
| Home header clock `18日(日)午後04:53` | ClockInfo **5402** `manl_lyt_left_0` anchors (layout drawn rotated: rz=-90, layout y = screen x, higher y is further left) | `HH:MM PM` after the weekday — `tools/deploy_header_clock_ampm_en.py` moves `manl_pos_btn06..10_0` (hour, colon, minutes) left by 24.4 and `manl_pos_btn05_0` (AM/PM) after the minutes, inside vanilla's span |
| Home NEXT banner `PM09:00~PM11:59` | CmdJudge **4182** `Pts_AcIn2_1Plate_H01` anchors. `FUN_0024bdf0` clones the six time anchors +12px for the end time, then moves the originals and `~` −63px | `09:00 PM ~ 11:59 PM` at 85% — `tools/deploy_next_banner_time_en.py`. The bar under it (TRB pack `0xB200` slots 18 / 19) fits 21 ASCII columns: `Interruption event` / `Schedule not entered.` |
| Play-day counter `N日目(曜)` | TOP `日目` + weekday `(月)`… inside **img.bin pkg 5508** (loose RomFS resident TRB is unused leftover) | Deployed (`N Day  (Mon)`) — `tools/deploy_day_counter_en.py` (**5508** is what matters; release resident file is only a convenient edit source) |
| Girl SMS / mail bodies | MDC `maildic_{m,n,r}.mdc` @ img.bin pkg **92** (UTF-8 records; **not** `dictionary/all2_u.bin`) | Deployed EN — `tools/translate_sms_en.py` → `tools/deploy_sms_maildic_en.py` (FF-pad to slot) |
| Love Plus mode voice-hint bubbles `ヒマだね` / `遊ぼう` / `お話しよう`… | NUL-separated UTF-8 `keyword_stringu_{0,1,2}.lmb` (Manaka / Rinko / Nene) + `keyword_category_stringu.lmb` @ Keyword **4073**; row *i* is the bubble for Shift-JIS reading *i* in `keyword_strings_N.lmb`, which is all the recognizer hears. Loaders `0x1F98F0` / `0x1F9D58` count NULs, allocate that many pointers and index by ordinal (count not stored; no 4-byte UTF-8 case) | Deployed **romaji** of each row's reading (`Hima da ne`, `Ohanashi shiyou`) so the bubble says what to say — `tools/deploy_voice_keywords_en.py` from reviewed `assets/voice_keywords/romaji.json` (tests check every entry spells its reading). Same table lengths: saved bytes become one spare row. Trip mode `tripmode_keyword_*_tkn.tmb` @ **5398** not done |
| Data Management home | A8 Text05 @ **5242** | Deployed (`Data Management` / Delete / Export Save Data) |
| Delete Save Data summary sheet `データ更新` / `名前` / … / `経過日数` | RGBA4444 `DD_data02..05` @ DataDelete **4187**, **256×256** | **Last Saved / Full Name / Called As / Username / Birthday / Blood Type / Hometown / Elapsed Days** — Zhoumaru; values are DrawText. Buttons (LA8 `DD_Data_Txt_Big01/02`, Zhoumaru **Delete Play Data / Delete All Gallery Data**) + MultiWin header already in the same deploy. `tools/deploy_datadelete_en.py` (must patch sheets here — this script rebuilds **4187** from vanilla and would wipe a pack_images-only EN sheet). |
| Boot CESA anti-piracy warning | RGB TEX `CESA_240X400.texi` @ pkg **90** (240×400 visible) | **EN** — NLPPPATCH Heisei Gothic, vanilla layout; **§12.7** |
| CESA companion blurb | RGB TEX `logo_white.texi` @ pkg **90** (CesaLogo `0x5A0008`; **240×320** portrait; vanilla 16×16 stub) | **EN** (verified 2026-09-15) — teal gothic; PACK rebuild **+ idx `dec_len` 1576192** + skip 400×400 stub quad; **§12.7** |

#### Local UI edits vs. Zhoumaru updates

`assets/images/LOCAL_EDITS.json` lists the 66 `*.check` PNGs we edited after the Zhoumaru import `7ce3dd3`: canvas fits (`1082419`), the camera **Select** tab, the Camera Settings note, the **Drama Gallery** bar, Towano Watcher banners, Web weather/date panels, the clock, Main Menu and Eng Patch title art. `tests/test_local_ui_edits.py` checks each git blob hash. The `d201351` pack update overwrote four of them (the camera tab ×2, the note, the Drama Gallery bar); they were restored from `d201351^` on 2026-10-23. The import procedure and the code-level overrides are in `.cursor/rules/zhoumaru-ui-pack.mdc`.

#### Menu-row lettering (`render_menu_label`)

Rendered stand-ins for Zhoumaru's in-room menu rows (`game_text_twinbe`, `optn_tex_option*`, `main_tex_seisyunno1P`): Mail inbox categories, Wallpaper, Puzzle-dama, Love Plus.

| | |
|--|--|
| Font | `assets/fonts/Arimo[wght].ttf` (OFL, Arial metrics), `MENU_FONT` in `deploy_common.py` |
| Weight | `MENU_WEIGHT=550`; Love Plus passes `weight=700` (Youth Story is heavier than the rows) |
| Size / ink | `MENU_CAP_PX=11` caps, shrinks to fit; tracking −3 %; flat RGB `MENU_INK=(47,47,47)`, only alpha is AA |
| Downscale | 4× paint, `BOX` alpha downscale. `LANCZOS` ringing left a faint alpha haze around the glyphs |

These labels draw at 1:1 (Girlfriend Mail is ~98 px wide on screen and in the texture). Matching on ink coverage picked wght 700, which read bold in-game: Zhoumaru's softer, wider edges add ink without looking heavier. Pick the weight by eye against a master at display size. The title hub (`Title_btn02_t*`, bold italic caps) is a different style; these menus do not use it.

**Ghidra bind sites (code.bin):**

| Addr | Name | Role |
|------|------|------|
| `001eb3dc` | `OptionMenu_BindBtnTextures` | Wires 4 Options buttons |
| `0020ad74` | `BindMSelBtnIconAndText` | Loads icon+text BCLIM by filename |
| `0020bcc0` | `OptionMenu_BindPlateTextures` | Plate header/text; slot **6** = clock title |
| `00255a18` | MultiWin header bind | Filename table ~`0x6c3f9c`; Girlfriend Comm. bar = `Text04_01_00` |
| `0016f338` | `CesaLogo` ctor | `+0x60` / `+0x64` constructor IDs (pkg **90** TEXI, **1-based**) |
| `0016ec1c` | `CesaLogo` state 2 | `FUN_005af3ac` bind; `0x5A0008` 400×400 stub quad @ `0x0016ed84` |
| `00598ff4` | TEXI lookup | `(id & 0xffff) - 1` → TEXI index |

Button map from `OptionMenu_BindBtnTextures`:
0. `Btn_Text03_01` Display · 1. `Btn_Text03_02` Sound · 2. `Btn_Text04_04` Network · 3. `Btn_Text03_05` Password

`optn_tex_optionmenu_*` (MyroomHeader **5575**) has **no xrefs** for the hub Options/clock list (**5245**) — dead end for that screen. The **in-room** overlay `オプションメニュー` does use these plus Myroom **5380** `optn_tex_option*_RGBA4` (`deploy_myroom_options_en.py`).

#### 12.4.1 Girlfriend Comm. white header — Heart to Heart (2026-09-18)

The thin white bar on Girlfriend Communication is **not** DrawText, not TRB, and **not** the 144×28 MSel plate that `find_ui_png` prefers by filename.

| | |
|--|--|
| Bind | `FUN_00255a18` table ~`0x6c3f9c`; `Text04_01_00` pointer @ file `0x006c4030` |
| Live BCLIM | ETC1A4 `Com_MultiWin_W01_Text04_01_00` (+ sibling `01_01`) @ pkg **5237**, **192×16** |
| Home-menu row | A8 `Com_M_Sel_Btn_Text04_01_01` @ **5241** — **Heart to Heart** (Geomanist Regular, sibling core gh 18). Zhoumaru PNG is the long title; `FONT_BTN_H` skips it. |
| Help blurb | TRB DrawText (shortened to five lines in `53010b1`; not this bar) |

**Zhoumaru files do not match the live bar**

| Stem | What the PNG actually is |
|------|--------------------------|
| MultiWin `Text04_01_00` | **Network** (wrong screen) |
| MultiWin `Text04_01_01` | Cramped **8px-tall** 192×16 strip of the long EN title |
| MSel `Plate_Text04_01_01` | Same 192×16 strip, while the live plate BCLIM is **144×28** |

`Communication` / `Double Date` look smooth because Zhoumaru painted them **native 192×16** with ~13px glyph height, dark ink **(68,68,68)**, and a few gray AA ramps (~989 ink px, bbox ~48–142). ETC1 4×4 blocks keep those cores.

**What failed (do not repeat)**

1. Canvas-fit / glyph-fill the 8px plate onto the 192×16 bar (LANCZOS + threshold = “deep fried”).
2. Override `01_00` → `01_01` and ship that cramped strip as-is (still fried).
3. Letterbox-contain `01_01` onto the 144×28 plate (readable but tiny).
4. Self-render the **full** phrase `Girlfriend Communication` at 192×16:
   - MPLUS 2× bilinear, white RGB: max alpha ~216, ~11px, ETC1 eats hairlines (“broken lined”).
   - Heisei W5 1-bit + 4× dilate + nearest: readable, but chunkier than Communication. That is the **format ceiling** for ~24 letters on this bar.

**What shipped**

Shorten the **bar copy** to **Heart to Heart** (カノジョ通信). Heisei W5 size 15, 2× bilinear, ink (68), alpha normalized to 255: bbox **47–143**, gh **12** — same scale as Communication. Skip both Zhoumaru MultiWin files (`SKIP_UI_PNG`) and font-render (`render_header_aa` in `deploy_common.py`). Plate `Plate_Text04_01_01` @ **5241** uses the same wording at 144×28 `target_h=13` (do not glyph-fill the 8px PNG). The Communication home pill `Btn_Text04_01_01` uses the same wording (`FONT_BTN_H`, Geomanist Regular, gh 18) so the weight matches the Zhoumaru Name Card / Communication Battle pills. Heisei W5 read thin on this row; Heisei W7 went darker than those pills. The Zhoumaru PNG of this stem is the long title and is skipped. The white bar above stays Heisei W5.

Redeploy: `python tools/deploy_msel_menus_en.py --only 5241` then `python tools/deploy_multiwin_headers_en.py` (extras pass; exact-zopfli pad, splice live bake + instance A). Do **not** treat a Communications **loading** spinner as a 5237 fault — that is Azahar `OpenLinkFile` (**§10.1**).

`find_ui_png` / `fit_png_to_canvas` must **never** resample a mismatched master onto dest **(192, 16)**. `contain_no_upscale` is the letterbox helper if a strip must sit on a taller plate without upscaling glyphs.

#### 12.4.2 Profile white header — match Heart to Heart (2026-09-18)

The Profile screen title is the same *kind* of white bar as Girlfriend Communication, but it is **not** MultiWin **5237**. Filling the 144×28 A8 plate with MPLUS made “Profile” look unlike Heart to Heart / Communication.

| | |
|--|--|
| Live BCLIM | A8 `Com_M_Sel_Plate_Text01_00_00` @ pkg **5246**, **144×28** |
| Shared renderer | `render_header_aa` / `chrome_font` in `deploy_common.py` (Heisei W5 index 1, ink **(68,68,68)**, `HEADER_CORE_PX=15`, `HEADER_STRIP_H=16`) |
| Field atlas / Call / hometown | RGB565 Call/atlas labels are chroma AA, not 1-bit crush — **§12.4.4**. Hometown chips stay Zhoumaru @ **5252** — **§12.4.3**. |

**Zhoumaru files exist but are the wrong look**

| Stem | What the PNG actually is |
|------|--------------------------|
| `NCommonMSel.check` `Com_M_Sel_Plate_Text01_00_00` | Native 144×28 painted **Profile** (~13px). Same family as other Zhoumaru plates, **not** the Heisei Heart to Heart bar. |
| `Profile.check` `Profile_Plate_Text01` | 128×16 **Profile** (different canvas; not the 5246 plate). |
| `Title.check` `Profile_Plate_Text01` | Misnamed — reads **ToDoList**. |

Heart to Heart skipped Zhoumaru because those stems were Network / an 8px strip (**§12.4.1**). Profile *does* have a correct-stem Zhoumaru PNG; we still font-render so the title matches the main-menu bars the player already saw.

**What shipped**

Paint Heisei W5 size 15 on a **16px** strip (gh **12**, same as Heart to Heart at 192×16), then center that strip on the 144×28 A8 canvas. Do **not** start `render_header_aa` at 28px tall — size 15 on the full plate would be larger than the MultiWin bar. Soft AA zopfli is **1719**; pkg **5246** ARC slot is **1725**. The old trial cap **1651** is stale — it forced `hard=True` 1-bit and undid the AA match. `patch_header_arc(..., slot_len=cmp_len)` uses the live slot.

Redeploy: `python tools/deploy_profile_en.py` (bake + instance A via `_iter_splice_imgs`). Fully quit Azahar so LayeredFS reloads.

**Do not**

1. Re-render this header with MPLUS / JP glyph-height (`render_en_alpha` before `c6b3f9e`).
2. `find_ui_png` the Zhoumaru Profile plate to “use the pack” — that is a different gothic than Heart to Heart.
3. Glyph-fill `Profile_Plate_Text01` (128×16) onto 144×28.
4. Gate the soft-AA trial on a hardcoded 1651-byte budget.

#### 12.4.3 Profile hometown region chips (2026-09-18)

The Hometown dropdown (`▼全国` / `北海道東北` / `関東` / …) is **not** DrawText and **not** TRB. It is RGBA4444 text overlays on rounded pills.

| | |
|--|--|
| Live BCLIM | `Profile_Btn_Com02_Text01..08` @ pkg **5252**, **64×24** fmt **8** |
| Pill chrome | `Profile_Btn_Com02_Color` is ETC1A4 **80×40**; text sits in the inner 64×24 |
| Masters | Zhoumaru `Profile.check/timg/Profile_Btn_Com02_Text01.png` … `Text08` |
| Deploy | `fit_region_png` in `tools/deploy_profile_en.py` then exact-zlib splice **5252** |

| Stem | EN (Zhoumaru) | Notes |
|------|----------------|-------|
| Text01 / Text02 | ▼/▲ Nation | Collapsed / expanded `全国` |
| Text03 | Hokkaido Tohoku | Two-line |
| Text04 | Kanto | One-line; already fit |
| Text05 | Chubu | One-line; already fit |
| Text06 | Kinki | One-line; already fit |
| Text07 | Chugoku Shikoku | Two-line |
| Text08 | Kyushu Okinawa | Two-line |

Vanilla JP (even 北海道東北) is **one line**, glyph box **52×12**, **6px** pad on every side of the 64×24 overlay. Zhoumaru two-line paint filled ~55×21 (pad ~4–5 / 1–2), so Hokkaido / Chugoku / Kyushu clipped the rounded 80×40 pill.

**What shipped**

Keep Zhoumaru paint. `fit_region_png` contain-scales any glyph bbox that exceeds inner **52×18** (`REGION_PAD_X=6`, `REGION_PAD_Y=3`) and recenters it. Kanto / Chubu / Kinki stay native. Do **not** font-render these chips (Heisei two-line is a different gothic than the pack).

Redeploy: `python tools/deploy_profile_en.py` (bake + instance A). Gold PNG pack still skipped these — they only land via this deploy.

**Do not**

1. Canvas-fill the 64×24 overlay with two-line EN (clips the pill).
2. Treat this list as StreetPass / Card / TownVoice (wrong packages).
3. LANCZOS-fill onto a different canvas size; the BCLIM is already 64×24.

#### 12.4.4 Profile Call / atlas labels — chroma AA (2026-09-18)

Verified in-game: **Last Name** / **Written** / **Called** now match the **Profile** header and **Clear** / **Delete** instead of looking deep-fried. **Not word count** — those strings are short.

| | |
|--|--|
| Live BCLIM | RGB565 `Profile_Info_Call01_t` (+ Call02 + `Profile_Info_Profile_t`) @ pkg **5252**, **240×152** |
| Header (good) | A8 `Plate_Text01_00_00` @ **5246** — real alpha AA |
| Clear / Delete (good) | RGBA4444 `Profile_Btn_Clear_*` / `Profile_Btn_Com01_Text07` — painted AA |
| Why it fried | `render_hard_label` crushed to **3 colors** (yellow / green / cyan). Vanilla JP uses **~18** chroma ramps. |

**Vanilla Call01 unique colors (do not flatten)**

Yellow key `(255,226,0)` (most of the atlas). Plate `(49,129,0)` plus G steps `133…157`. Ink `(49,157,255)`. Mid AA is the same G steps with **B=131**. Cyan remaps to dark text in UI; yellow keys out to the bar/cell.

**What failed**

1. 1× Heisei + threshold (`dist > 40` → solid ink). Same gothic as the header, still 1-bit.
2. Soft yellow↔cyan lerp without snapping to the JP palette (DataDelete: pale outlined mush).
3. Atlas ink `(160,210,230)` — not vanilla cyan `(49,157,255)`.
4. Zhoumaru `Profile_Info_Call01_t.png` is gray AA **Written :** / **Called As :** — different copy, not chroma.

**What shipped**

`render_hard_label` in `tools/deploy_profile_en.py`: Heisei W5 size 15, **2× bilinear** (same as the header), lerp **plate→ink** (JP green halo), quantize to `CALL_PALETTE`. Box fill stays yellow key or green plate. Field atlas uses the same path. Deployed unique colors went **3 → 9** (subset of the JP ramps).

Redeploy: `python tools/deploy_profile_en.py` (bake + instance A). Then `.\ab_test\make.ps1 deploy-a` copies that bake into instance A.

**Field order (2026-10-10)**

The atlas boxes are the JP fields. Top box `(10, 24)` is 姓 → **Last Name**. Next box `(49, 63)` is 名 → **First Name**. Call01 is the same pair: `(1, 14)` Last Name, `(77, 89)` First Name. An earlier EN pass painted First Name on the 姓 row, so the label and the save field disagreed. `ATLAS_LABELS` in `tools/deploy_profile_en.py` follows the fields. `test_profile_call01_labels_use_heisei_chroma_aa` locks both pairs. Verified on the Profile list in Azahar A.

**Confirm sheet (2026-10-12)**

`Profile_Info_Check03` @ **5252** is the 8-row list (苗字, 呼ばれ方, 名前, 呼ばれ方, HN, 誕生日, 血液型, 出身地), RGB565 fmt 3, 240×168. Magenta `(213,28,255)` is the gray cell, cyan `(49,157,255)` is the ink, yellow is the gap, white is the value cell. Zhoumaru `Profile_Info_Check03.png` is a gray mock of the same words. `make_check03_en` repaints Heisei W5 size 13 onto the magenta plate (`CHECK_PALETTE`). Order stays family name first. The value column (KOKEKO, the date, blood, hometown) is DrawText and stays.

`Pts_Prf_Info_Check_Tag_Act00` then shows `Pic_Check02` (`Profile_Info_Check02`, RGBA4444 76×24) on top of the HN row. That chip is still vanilla `H N :` until `make_check02_en` paints **Username:** on plate `(119,255,255)` → ink `(51,51,51)`. Zhoumaru `Profile_Info_Check02.png` is a gray mock. Do not pack it.

The birthday value is the DrawText at file `0x00350254` (pane index 5). Vanilla sprintf's the month byte, strcat's TRB slot `0x3f` (`月` → `Month`), then the day byte and slot `0x3e` (`日` → ` Day(s)`), so June 23 reads `6Month23 Day(s)`. `patch_profile_birthday.py` overwrites that stretch and writes `June 23` into the same 24-byte buffer. The shared `月` / `日` tokens stay. The year-month-day sprintfs at `0x0021620c` and `0x00228910` stay.

**Save dates MM/DD/YYYY (2026-10-27)**

Data select **Last Saved** is not a `%4d/…` format. File `0x00057940` sprintf's `"%d%s%d%s%d"` into the slot buffer at `+0xf0` with year, TRB `0x100` slot `0xd` (`/`), month, `/`, day, so it reads `2026/7/23` (no padding). The day / month / year getters are `0x733280` / `0x733428` / `0x7333d0`. `patch_save_slot_date.py` only reorders the stacked args to month, `/`, day, `/`, year, so the result is `7/23/2026`. `0x0005f3a8` is the same `%d%s%d%s%d` date and gets the same swap.

The patch also reorders three dates whose screens are not identified yet: `0x0036a4e8` and `0x0036ea04` (`"%4d/%2d/%2d"`, 12 bytes, too short). Their `add r2, pc` becomes `ldr r2, [pc]` with the same offset, and the old string's first word now points to `"%02d/%02d/%4d"` right after the birthday month table in the SpotPass pad. At `0x0021c0c4` (`"%4d/%02d/%02d"`) the three getter calls are reordered and the format is rewritten in place. Not changed: TRB 6047 `%4d/%02d/%02d %s %s` (pack `0x3103`, trip photos) and TRB 24547 `%04d/%02d/%02d` (pack `0x9d02` slot 4, `CardTradeUIOperator` @ `0x0024df58`).

**Web weather dates in ASCII (2026-10-27)**

The weather string builder at file `0x005cc680` is the only code that reads TRB packs `0xD000`–`0xD002`. It builds every date out of vanilla full-width pieces: formats `%s%s／%s%s` and `%s%s／%s%s～%s%s／%s%s` (`0xD000` slots 0–1), weekdays (`0xD001`: bare `日`… in slots 0–6 for the forecast row, `（日）`… in slots 7–13 for today, which `translations.json` made `Ｓｕｎ`…), and digits `０`–`３１` (`0xD002`, tens and ones for dates, whole numbers for the day pills). Full-width glyphs are one em wide, so `１０／２０` and `Ｔｕｅ` drew with a gap after every character. `src/patch_weather_weekdays.py` (run by `deploy_name_kanji_trb.py`) appends ASCII rows and retargets only these INDX slots: `%s%s/%s%s`, `…-…`, `Su`…`Sa`, `Sun`…`Sat`, `0`–`31`. The vanilla STRI rows stay, because the day counter and the month unit share them.

Anywhere Date → View Photo → Edit → i draws every picker value (Ssn., Time, Wx., Mood, Loc., Sit., plus the restaurant and transport lists) from TRB pack `0xC001` (INDX cat `0xC0` sub 1, 78 slots). Slots 5–8, 13, 14, 16 and 76 point at the shared single-kanji rows `朝 昼 夕 夜 雨 雪 雷 船`. The name-kanji rebuild leaves those rows Japanese, so the Time and Wx. boxes showed `昼` and `雨`. The small boxes are ~96 px and the Loc./Sit. boxes ~163 px, at ~9.7 px per ASCII column, and labels are centered and clip on both sides (`Early morning` drew as `rly mornin`). `src/patch_photo_info_labels.py` (run by `deploy_name_kanji_trb.py`) appends one ASCII row per slot and retargets only this pack, at most 9 columns in the small boxes (slots 0–34) and 15 in the wide ones. Its table, not `translations.json`, owns the English on this screen.

The setter at `0x001ff868` also sets each text object's per-glyph spacing (`+0x178`, added to every advance in the draw at `0x0054b880`). It is -3 px for `Txt_Week` (the `10/21-10/27` range) and -2 px for `Txt_Week_%02d` (the day pills). That tightened the em-wide digits, but ASCII digits overlap at -3, and at -2 the first digit of `31` was clipped. `src/patch_weather_day_text.py` sets both to 0 (`0x001ffbf8`, `0x001ffcd0`: `mvn r0, #n` → `mov r0, #0`), next to its 64×28 `Txt_Day` capture. Months and days below 10 keep a leading zero (`09/05`) because the builder always looks up a tens digit.

**BONUS! Riches amounts in ASCII (2026-10-29)**

"You got %s Riches! Now you have %s Riches." (TRB 4795, pack `0x1901` slot 473) drew `５ ０` / `１ ０ ０`. Its setter `FUN_002ef9fc` formats both numbers with `FUN_0056f930`, which splits the value (capped at 999999) into digits and appends pack `0x0100` slot *digit* (`０`–`９`). The same pack already holds ASCII `0`–`9` at slots 17–26, so `src/patch_bonus_digits.py` (name-input step 25) changes `uxth r1, r0` at `0x0056F9E4` to `add r1, r0, #17`. `FUN_002ef9fc` is the formatter's only caller. Pack `0x0100` slots 0–9 are left alone; other code (clock, dates) still reads them.

**Do not**

1. Crush Call/atlas glyphs to 1-bit “because chroma cannot AA.”
2. Blame overflowing English — **Last Name** / **Written** / **Called** all fit size 15.
3. `find_ui_png` the Zhoumaru Call01 mock for this BCLIM.
4. Put **First Name** above **Last Name**. Those boxes are 姓 then 名. Western label order writes the given name into the family-name field.
5. Pack Zhoumaru `Profile_Info_Check03.png` onto the confirm sheet. It is gray paint. The live BCLIM is magenta/cyan chroma.
6. Pack Zhoumaru `Profile_Info_Check02.png` onto the cursor chip. It is the same gray mock. The live BCLIM is the `(119,255,255)` pill that covers the HN row when the cursor starts.
7. Retarget TRB `月` / `日` to fix this one cell. Those tokens are the duration units (`3 Day(s)`, month counts). The confirm sheet has its own formatter.

#### 12.4.5 Save-card name labels vs the two-bar plate (2026-09-22)

`B_Card04_txt01` / `txt06` @ Card **4152** are the card field list (名前 / カノジョの名前, 128×28 RGBA4444). Heisei **Name** / **Girlfriend's Name** is spliced there (`tools/deploy_card_name_labels_en.py`). The field row itself is `Lyt_B_Card04_btn`: `Vis_White_Base` and `Vis_com_btn_m_00`–`_08` are stored with pane flag bit 0 clear, and they must stay clear. `Lyt_B_Card04_btn` is the **Edit Display (Back Side)** ON/OFF list: six rows under `Anm_Btn_P01` (page 1) and three under `Anm_Btn_P02` (page 2); the game shows the current page's rows itself. The card deploy used to force all ten visible (chasing the main-menu Name Card, which is not this layout — §12.4.6). That drew page 2's labels over page 1 and every ON/OFF tap data-aborted (FAR `0x4`, PC `0x6C2FD0`, LR `0x6C7198`). The deploy now clears the bit (`hide_field_row`), which also repairs a bake that still carries the flip.

FileSelect **5152** has two `Pic_Dsel_data` panes. `Pts_Dsel_Data` is the live one: `MenuDSelData.dmst` plays `Pts_Dsel_Data_Tag_Act00..02` and swaps the BCLIM:

| Sheet | When | Labels |
|------|------|--------|
| `D_Select_data01` | empty slot | **NO DATA** |
| `D_Select_data02` | save, pre–post-game | profile rows through Elapsed Days — **no Title** |
| `D_Select_data03` | save, post-game | adds **Dating** + **Title** (was Zhoumaru `D-Duration`; Heisei re-render — `deploy_fileselect_dating_en.py`) |

`Lyt_Dsel_data.Vis_Dsel_Data` holds a second picture locked to `data03`; vanilla stores that Vis **off**. Forcing Vis on and hiding the Pts picture (an older EN double-draw fix) left every slot on the static Full Name / Last Saved / Title sheet. `tools/deploy_dsel_data_visible.py` restores vanilla: Vis off, Pts Pic on — empty → NO DATA, Title only after post-game. Folder-tab flips on `Lyt_C_Com_folder` @ pkg **5208** stay in the same script. Those visibility flips do not restore the main-menu Name Card. That empty folder is `FUN_0014ed0c` state 1 never entering `0x14EEC8` — **§12.4.6**. The pink two-bar screen is a different draw — see below.

The pink two-bar screen is a **folder tab**: a short upper-left tab holds the blue label, and the wider cream body holds the save value (`(・_・)` / Anegasaki). On the crop, one bar is about 177×38 and the tab is about 60% of that width. The same shape is the magazine NOTICE window `Mag_Enq_Notice_Win01` (184×40 RGBA4444, TownGuide **5265**), which bakes its tab word into the texture.

`Lyt_Com_DataPlate` @ **5237** is a different widget. `Com_Dataplate01` is a plain 256×64 rounded bar with no glyphs. Its row setter `FUN_002240f8` (callers `0x14dca0` and `0x14dd54`) draws either pack `0x9d02` slot 0 `"%s %s"` filled from the save, or pack `0x9d00` slot 3 `NO DATA`. Those are the values, not the tab labels. `名前` / `カノジョの名前` are not standalone strings in `code.bin`, the main TRB, or uncompressed `img.bin` (the only full NLP phrase is the voice-recognition sentence in pkg **5373**).

Next step for this screen: GPU-dump the two bars and match the texture. Do not treat `Pic_Font` on the data plate as these tabs.

| | |
|--|--|
| Live BCLIM | `B_Card04_txt01` = 名前, `B_Card04_txt06` = カノジョの名前 @ Card **4152**, **128×28** fmt 8 |
| Ink | Gray `(48,48,48)` + alpha. The pane tints it blue. Same header ink `(68,68,68)` |
| Placement | Glyphs sit in the top 16px, left pad **x≈13**. Centered header text would land in the value field |

**What shipped (2026-11-27)**

These labels are the **Edit Display (Back Side)** rows. Zhoumaru `Card.check` paints all nine (`txt01..09`) in one face, ink `(51,51,51)` and left edge x≈10. The current pack's `txt01` reads **Name Display** (an older pack read Last Name) and `txt06` reads **GF's Name**. `tools/deploy_card_name_labels_en.py` ships both, so the two rows match the other seven. The earlier Heisei W5 render (`render_tab_label`: gray `(68,68,68)`, x=13, a different face) stood out next to them and is now only the fallback when a master is missing.

The 本名 / HN toggle `Bc_04_b_btn1_lite` (126×44 RGBA4444) keeps Zhoumaru's "Full Name / Username" glyphs, but that master spans x 6–54 and 70–120 and runs past the pill. `fit_toggle` splits it at the widest gap, scales both words by the same factor (~0.85) to fit 42 / 44 px, and centres them on the ON / OFF columns (x 34 / 83), the same centres as `B_Card04_b_btn_lite`.

Live Card.arc, after `deploy_card_flist_en.py`, so Received Date stays. Redeploy: `python tools/deploy_card_name_labels_en.py` (bake + Azahar). Fully quit Azahar so LayeredFS reloads.

**Do not**

1. Mix Heisei renders into this row set while Zhoumaru masters exist.
2. Ship the raw Zhoumaru toggle — the words overflow the pill.
3. Force the `Lyt_B_Card04_btn` `Vis_` panes visible (page 2 draws over page 1 and ON/OFF crashes; see above).
4. Treat this card list as the pink two-bar screen. That screen is a folder-tab (see above), not `Pic_Font` on `Lyt_Com_DataPlate`.
5. Flip `Vis_` on **5208** / **5152** / **4152** to bring back the main-menu Name Card. That page is the `FUN_0014ed0c` setup branch — **§12.4.6**.

#### 12.4.6 Main-menu Name Card stays an empty folder (2026-09-22)

Clicking **Name Card** on the main menu used to open the two selection bars. After a `code.bin` restart it opens a blank folder (dotted heart/plus paper, solid black tab caps) and the bars never appear. `img.bin` pkg **4202** (the exchange-card ARC) is byte-identical in vanilla, the gold bake, and both Azahar instances, so the page was not a broken BCLIM splice.

`FUN_0014ed0c` @ `0x14ED0C` is that screen and the save/boot DATA apply. State byte is `+0x84`. The dispatcher (`cmp` `#0x2b`, table @ `0x14ED2C`) falls through to the idle epilogue `0x150658` when the state is out of range. Layouts are built by `FUN_00150668` @ `0x150668`.

Opening the card leaves `+0x85` clear. State 1 (`0x14EE34`) then does:

```text
ldrb r0, [r4, #0x85]
cmp  r0, #0
beq  0x14EEC8          ; vanilla 21 00 00 0a
```

`0x14EEC8` is the setup that actually reveals the card. It requires `+0xb1 != 0` (cleared in the ctor @ `0x151250`; set by `FUN_0014b730` when called with `r1=0, r2=0`, which does not change the state). It creates the MultiWin into group 1 slot 9, looks up group 1 slots 1–3, fades those panes in (`0x208F48` / `0x1A953C` / `0x219490`), and draws pack `0x9d00` slot `0xc` (“You can create your Name Card…”) plus slot `0xd` (“Please select an item.”). It then asks `FUN_00150668` for the next state.

`src/patch_spotpass_skip.py` had retargeted that `beq` to `0x150658` (`05 06 00 0a`, `OLD_14ED_ST1_SKIP`). Every tick returned immediately, so the folder paper stayed up and the selection panes never faded in. The 1×1 GPU rejection (`Texture size (1x1) is not multiple of 4`) is logged on boots where the bars were visible too. It is not this bug.

The DATA apply chain (states 22+) stays idle, including jump-table slots 24–31 / 41–42 at `0x150658`. After the help line, `0x14EFE8` is `mov r1, #2` so state 2 (`0x14FAC0`, `FUN_0014d584`) draws the two right-hand bars. Setup’s head at `0x14EEC8` no longer idles on a clear `+0xb1` — it loads `DAT_008c78e0` and calls `FUN_00197ffc` (card slot alloc) then continues. Vanilla allocated those slots in apply state 22 via `FUN_0059a788`; skipping that state left `+0x10` null and state 3’s `FUN_0014da1c` data-aborted at `0x198108` (`ldr` from null, FAR `0x18`). Softkey Back (bit `0x20000` from `FUN_0014b890`) is vanilla: each site stores its return state in `+0xb8` and goes to state **26**. **States 26–30 are the card exit, not SpotPass (2026-10-15).** 26 takes the sleep/HOME lock (`+0x8a8`) and reads the card manager `DAT_008c78e0` (`[0]` = job state, `+4 & 0xf` = dirty). When dirty, 27–29 save through card job `0xf` (`0x198714` / poll `0x198748`) under layout `0xCA`. Then 30 releases the lock and goes to `+0xb8`. The return values are `0x13` (leave CardUI from the bars: message 2, then state 19), `0xD` or `3` from state 4, and `2` from the friend’s card in state 12. The 2026-09-24 skip idled JT 26–31 and NOP’d state 28’s waits (`0x14F30C` / `0x14F31C`). The 2026-10-12 build then pointed Back at a stub state 20 that parked on 21 and sent vtable message 7. That stub ignored `+0xb8`, so Back on a friend’s name card did nothing. Back, JT 26–30, those waits and state 20 are vanilla again. State 30’s pack `0x9d01` slot 9 dialog (state 31) is still skipped, now at its gate (`beq` → `b 0x14F4FC` @ `0x14F4AC`). The old `mov r1,#3` @ `0x14F4C0` ran 31’s lock retake (`0x14F4CC`), which left the HOME lock held. MultiWin binds at state 2 / state 3 stay vanilla. `apply_patch` upgrades older skips (including a prior NOP-only `+0xb1` gate). Ships in `release/name_input_code.bin` and the Azahar instance `exefs/code.bin`.

State 11 of the same setter (`0x150CB4`) is the exchange-card cluster, group 0: slot 1 `Lyt_LP2_Ex_Card_KiraBase`, slot 2 `Lyt_LP2_Ex_Card`, slot 3 `Lyt_LP2_Ex_Card_Efect`, slot 4 `Lyt_B_Card07`. Those layouts live in pkg **4202** (`Pts_LP2_Ex_Card_Base`, `Lyt_LP2_Ex_Card_KiraBase`, `Lyt_LP2_Ex_Card_Efect`; `Lyt_B_Card07` is Card **4152**). `Vis_Ex_Card_Base` in the KiraBase layout is stored hidden. Do not force it on to “fill” the folder.

**Do not**

1. Retarget `0x14EE3C` to `0x150658` again. That is the empty Name Card.
1. Idle JT 26–30 or retarget Back away from 26. Those states are the card save/exit and return to `+0xb8`.
2. Treat pkg **5208** `Lyt_C_Com_folder`, FileSelect `Vis_Dsel_Data`, or Card field `Vis_com_btn_m_*` as this page.
3. Repack pkg **4202** to fix the blank folder. It already matches vanilla.

### 12.5 Exact-zlib ARC splice (Options / clock plates / softkeys)

Compressed ARCs (e.g. NCommonMSel **5245** ~18672 B, NCommonIcon **5238** ~22519 B, Myroom **5380** ~134232 B) must be spliced **without** growing the PACK:

1. Decompress ARC from a **vanilla package extract** (from `img.bin.bak_pre_msel5245` if needed) — or from live when preserving prior EN in the same ARC.
2. Same-size BCLIM replace; for A8 **full-clear** canvas before drawing EN (avoids JP glyph stain).
3. Build an exact-length zlib stream (`unused_data == 0`) — see strategies below.
4. Write compressed blob back at original `cmp_off`; **do not** change entry `cmp_len` / headers / DMST.
5. `splice_packages_into_img(**live MOD_IMG**, img_data, [pkg], MOD_IMG)`.

#### 12.5.1 NEVER wipe live LayeredFS with bak

`splice_packages_into_img(src, …, dst)` **copies `src` → `dst` when paths differ**, then overlays packages.

```text
# BAD  — restores entire img.bin to bak_pre_msel5245, wiping Confirm/Myroom/etc.
splice_packages_into_img(bak_pre_msel5245, img_data, [5245], MOD_IMG)

# GOOD — vanilla bak only to extract pkg 5245; splice result into live MOD
splice_packages_into_img(MOD_IMG, img_data, [5245], MOD_IMG)
```

Incident (2026-07-20): Options redeploy used bak as splice base → Options EN returned but Confirm / My Data / Schedule headers reverted to JP. Recovery: restore newest feature bak (`bak_pre_confirm_btn`), re-apply Confirm + 5380 To-Do/Status; fix `deploy_msel_options_en.py`.

#### 12.5.2 Compression strategies

**Cold-build order in `compress_to_exact_slot` (2026-09-05):** fast → slow. Do **not** start with zopfli.

| Priority | Situation | Strategy |
|----------|-----------|----------|
| 1 | Level-9 SYNC_FLUSH body fits under slot | `compress_exact_empty_blocks` (stdlib zlib + empty stored blocks; `remain >= 5` and `remain % 5 == 0`) — **no zopfli** |
| 2 | Fits but congruence miss | Gap-salt + empty-block (`compress_exact_with_gap_tune`) — still zlib-speed |
| 3 | Large ARC; prior urandom salt bloated body | **Zero all inter-file pads**, then empty-block again |
| 4 | zlib body already larger than slot budget | Escalate to **zopfli**; binary-search gap salt / near-miss for exact length |
| — | Soft AA overshoots slot | Trial hard edges / smaller glyphs (`deploy_msel_menus_en.py` pattern) |
| — | Shared header ARC **5575** | Rebuild all known `*_toptex_*` EN labels from vanilla in one pass |

`try_fast_exact_slot` / `zlib_body_fits_slot` gate step 1–3. Finished `zlib.compress()` / zopfli blobs **cannot** have empty blocks appended (stream already closed with final block + Adler) — empty pads only apply to SYNC_FLUSH raw bodies.

**Do not:** `pe` repack (grows PACK); trailing NUL after short zlib; shrink `cmp_len`; bak→MOD wipe; per-byte zopfli fine-tune on large ARCs (`--fine-tune` is opt-in only).

Tools: `deploy_msel_options_en.py`, `deploy_msel_menus_en.py`, `deploy_confirm_btn_en.py`, `deploy_mydata_en.py`, …  
Rollbacks: `img.bin.bak_pre_<feature>` under LayeredFS `romfs/`.

#### 12.5.3 Cold PNG-pack speedup (2026-09-05)

Historical first-run gold bake was **~16 hours**, dominated by sequential **zopfli** exact-length searches (one heavy compress per binary-search / near-miss trial per changed ARC element). Three changes cut that without relaxing slot constraints:

**A. Empty-block / zlib before zopfli** (`src/exact_zlib.py`)

Previously `compress_to_exact_slot` always ran zopfli first, then fell back to empty-block. That paid zopfli’s CPU cost even when stdlib zlib already fit under `cmp_len`. New order:

1. `zlib_body_fits_slot` — if level-9 SYNC_FLUSH + one empty block already exceeds the slot, skip straight toward zopfli (after a zero-gaps retry).
2. Else `try_fast_exact_slot` → empty-block → gap-tune empty-block → zeroed-gaps empty-block.
3. Only then `compress_exact_zopfli` (binary-search salt, bounded near-miss ThreadPool, then empty-block fallback).

Game constraints unchanged: stream length == slot, `unused_data == 0`, same-size BCLIM / package splice.

**B. Package-level `ProcessPoolExecutor`** (`src/pack_images.py`)

PNG→BCLIM was already threaded; packages were sequential. Now:

- Main thread: `ie` unpack + `pe` unpack all packages, then splice finished blobs into `img.bin`.
- Workers (`_process_one_package`): convert PNGs + exact-zlib repack; return picklable result dicts.
- `--pkg-workers` (default `min(8, cpu//2)`); `--workers` = per-package PNG threads (lowered automatically when `pkg_workers > 1` to avoid oversubscribe).
- Shared `cache/img_pack/` still content-addressed with atomic writes (safe across processes).
- Near-miss zopfli pool capped at ~4 threads (was 8) so package workers do not multiply into dozens of concurrent zopflis.

```bash
python src/pack_images.py --img-bin <vanilla> --out cache/new_img.bin
python src/pack_images.py --pkg-workers 1          # sequential packages (debug)
python tools/rebuild_bake_img.py --rom game.cia --pkg-workers 4
```

**C. Closed-stream zopfli pad (2026-09-15)** (`src/exact_zlib.py`)

When zopfli comes in *short* of the slot, pad the finished stream at EOB with empty deflate blocks instead of burning CPU on 256 near-miss trials (the old 56-byte-undershoot stall). Still only then binary-search salt / bounded near-miss.

Warm `cache/img_pack/` still turns re-packs into minutes. Cold time depends on how many ARCs miss the zlib fast path (tight ETC1A4 softkeys still often need zopfli).

**Live elapsed timer:** `pack_images`, `rebuild_bake_img`, and `patch_cia` keep one bottom row (Docker-style, redrawn in place): the run name, elapsed time, then the progress bar and the file being read. That clock follows Drop's ``NLPP_T0`` stamp, so it keeps counting when gold rebuild hands off to the CIA step (each of those is its own ``RunTimer``). The bar fill is green. A scrolling line that starts with ``[tag]`` takes that tag's color (`[pack]` and `[trb]` differ; failures stay red). The percent is the whole Drop (`src/overall_progress.py`): PNG pack, each chrome deploy, and the CIA rebuild move it. A from-scratch Drop gives the rebuild 0–80% and the CIA step 80–100% (`NLPP_OVERALL_LO` / `NLPP_OVERALL_HI`, set only when a rebuild actually ran). Stage marks still scroll above that row. ``[timer] total …`` prints at finish. Piped logs and ``NLPP_PLAIN_LOG=1`` use the old line log instead: start, stage marks, a heartbeat every 60s, the total, and an ``overall`` line only when the integer percent changes. ``NO_COLOR`` turns the colors off. Gold rebuild also writes its summary into ``out/log.txt``.

**Ballpark (cold, no bake cache) — engineering estimate only:**

| Machine | Cold full gold rebuild (`rebuild_bake_img.py`) |
|---------|--------------------------------------------------|
| Typical hardware (`--pkg-workers` default) | Roughly **40 minutes to 2 hours**, depending on the machine |
| Low-core / `--pkg-workers 1` | Longer — can still approach historical ~16h if every tight ARC hits zopfli |
| Warm `cache/img_pack/` (manual `rebuild_bake_img.py` only — Drop CIA deletes `cache/` first) | **Minutes** |
| Drop CIA with the published gold Release | **Minutes** (downloads the bake; no local pack) |

### 12.6 To-Do list titles (TRB, not BCLIM)

Numbered To-Do rows (e.g. 021–024) draw titles via `FUN_005c0e7c(..., pack=0x0600, slot)` → DrawText into Quest pane `Txt_Title` (`Lyt_Quest_o01`/`o02`).

| UI # | Slot | STRI | JP | EN (current) |
|------|------|------|----|--------------|
| 021 | 20 | 2835 | 写真を100枚撮る | Take 100 Photos |
| 022 | 21 | 2836 | 写真を500枚撮る | Take 500 Photos |
| 023 | 22 | 2837 | カノジョ専属カメラマン | Girlfriend's Personal Photographer (**overflows** capsule) |
| 024 | 23 | 2838 | 全スポットを解禁 | Unlock All Spots |

Also reused at pack `0x0601` slot 22. Source: `assets/textresource/translations.json` → rebuild TRB with `patch_textresource.py`.

**Overflow fix:** shorten EN string — font size is **pane-global**, not per-line. Prefer e.g. `Personal Photographer` over shrinking every list row.

**Quest To-Do titles, STRI 13326–13471 (2026-10-29).** The list box shows about 27–28 ASCII characters before it crops ("In search of the finest donuts" lost its last letter). No Japanese title has a line break, so a second line is unproven; shorten instead. 73 titles are now ≤24 columns (ASCII 1, `？` 2), e.g. `Seeking the best donuts`, `Art exhibition prep` (the `Preparing for …` series is `… prep`), `Couple Day flyer`. 十羽野 in two titles is `Towano`, not `Jubano` (13 other strings still say Jubano), and 図書通信 is `Library newsletter`. STRI 13390–13416 (`・…` weekly goals; JP 30–52 columns) are descriptions in a larger pane and were left alone. STRI 13550+ is a quiz-answer list, not To-Do.

### 12.7 Boot CESA warning (pkg 90 TEX — 2026-09-13)

Not Zhoumaru UI pack, not `IMAGE_MAP`, not BCLIM, not TRB. The boot anti-piracy slide is a **TEX** in img.bin package **90** (`CESA_240X400.texi`): 256×512 Morton BGR8, **240×400** visible, black padding. Vanilla compressed slot is **13667 bytes**. `pack_images` still **skips** CESA unless `--only cesa` (white-boot history); gold path is `tools/deploy_cesa_en.py` at the tail of `rebuild_bake_img.py`.

The **blank screen beside CESA** is `logo_white.texi` (verified Azahar A/B, 2026-09-15): same 240-wide **portrait** column as CESA, **240×320** visible / 256×512 canvas.

**Constructor IDs are 1-based TEXI indices** (`FUN_00598ff4`: `(id & 0xffff) - 1`). Do not treat `0x5A0000` as TEXI 0.

| TEXI (0-based) | Filename | Constructor ID |
|----------------|----------|----------------|
| 0 | `Bottom_Thank.texi` | `0x5A0001` |
| 1 | `CESA_240X400.texi` | `0x5A0002` |
| 2 | `CESA_400X240.texi` | `0x5A0003` |
| 7 | `logo_white.texi` | `0x5A0008` |
| 8 | `ProductionLogo_240X320.texi` | `0x5A0009` |
| 9 | `ProductionLogo_320X240.texi` | `0x5A000A` |
| 10 | `Upper_ThankYou_00.texi` | `0x5A000B` |

CesaLogo (`FUN_0016f338`): `+0x60 = 0x5A0002` (`CESA_240X400`) and `+0x64 = 0x5A0008` (`logo_white`) in orientation 0/2. State 2 (`FUN_0016ec1c`) binds both via `FUN_005af3ac`. Vanilla then forces a **400×400** quad on `0x5A0008` (`s19` at `0x0016ed84`) so the 16×16 white stub fills the pane. A real TEX at that size stretches and clips. `patch_cesa_logo_white_native_size` (`src/patch_code.py`) turns the `bne` at `0x0016ED80` into an always-`b` so bind keeps `FUN_005aeef4`'s TEXI size (**240×320**). Ships in `deploy_name_input_en.py` → `release/name_input_code.bin`.

`NintendoLogo` ctor `FUN_0016ea1c` loads one pool word at `0x0016EA8C` (`0x5A0008`) and stores it in **both** `+0x60` and `+0x64`. State 2 then binds that id on both panes. Vanilla `logo_white` was a 16×16 white stub, so this beat was a white flash. With the English thank-you TEX in that slot, the banner flashes on both screens before CESA. `patch_nintendo_logo_skip_thank_flash` writes `0` into that pool word. State 2 already skips a zero id (`cmp r1, #0` @ `0x0016ED5C`). CesaLogo's pool (`0x0016F3C4` right = `logo_white`, `0x0016F3D0` left = `CESA_240X400`) is untouched.

**Wrong slots (right pane stayed white):** `Bottom_Thank` (`0x5A0001`), `CESA_400X240` (`0x5A0003`), `ProductionLogo_320X240` (`0x5A000A`). Patching CesaLogo IDs to those slots duplicated CESA / Love Plus Production eyecatches — do not remap `+0x60`/`+0x64`. Landscape **320×240** art on `logo_white` sat on its side next to portrait CESA.

Vanilla `logo_white` is a **16×16 stub**. Cannot grow the 15-byte stub zlib in place. Deploy **rebuilds** the PACK inside the original **29232-byte** img.bin package from **vanilla** pkg 90: zopfli the three real TEXs (CESA / Konami / ProductionLogo), give `logo_white` its own 256×512 / **240×320** TEX, leave the other stubs, pad the file back to 29232. Pair by **filename**. Do not shrink img.bin package length. Rebuilding from an already-patched bake leaves leftover TEXI dims and can hide the blurb or smash boot.

**Idx table (hardware crash 2026-09-14):** growing the inner PACK header `dec_len` 1182976 → 1576192 is not enough. img.bin's index table (`0x800 + 90*0x14`, `=4s4x2I2xBB`) still stored **1182976**. The game mallocs **that** arena, then writes the companion TEX at `dec_off=1182976` (one byte past the end) → heap smash → ARM11 data abort in malloc `FUN_0000de04` @ runtime `0x0010DE4C` (FAR=3, `ldr r2,[r0,#4]` with `r0=0xFFFFFFFF`). `patch_img_bin_with_companion` now writes the matching idx `dec_len`. Do not grow PACK `dec_len` without the idx field.

**Idx table, Title pkg 5261 (Azahar crash 2026-10-15):** the same overflow, on any spliced package. `deploy_title_engpatch_en.py` grows the Title ARC for the Eng Patch badge (PACK `dec_len` 408496 → 417584), but the idx entry stayed at 408496. Pressing Back on Select Data reloads Title, the 9088-byte overflow smashes the next heap header, and malloc data-aborts at runtime `0x10DE4C` (`ldr r2,[r0,#4]`, `r0` = `PUPU` `0x55505550`, FAR `0x55505554`). `pack_images.splice_packages_into_img` now writes each spliced PACK's `dec_len` into its idx entry, so every deploy script gets this, not only pkg 90. `patch_cia._require_img_idx_sync` hard-fails a gold bake, packed img or injected img.bin when any PAK's idx `dec_len` differs from its PACK header (`pack_images.img_idx_mismatches`). Vanilla has no mismatches.

Vanilla JP (decode with `src/patch_cesa.py --decode`): white field, `#FF0000` gothic title with ruby, **two** title lines each with a 2px red underline, black body, one red legal line, black closing. Ink occupies roughly **y=73–322**.

#### English master (how it is drawn)

`tools/render_cesa_en.py` → `assets/images/cesa/CESA_240X400.png`. Fonts are the NLPPPATCH Graphics & Text Reference (2025) already at `assets/fonts/reference/nlppatch-2025/` ([LovePlusProject/NLPPCTR](https://github.com/LovePlusProject/NLPPCTR) zip). **Not** MPLUS1p and **not** Geomanist — those miss the JP gothic.

| Role | File | TTC face |
|------|------|----------|
| Title (heavy) | `df-heiseigothic-w9.ttc` | index **1** `DFPHSGothic-W9` (proportional Latin; index 0 is fullwidth) |
| Body / emphasis | `df-heiseigothic-w5.ttc` | index **1** `DFPHSGothic-W5` |

Layout copies vanilla: two red title lines with **per-line** underlines, five black body lines, red `strictly prohibited by law.`, two-line thanks. No English ruby; title starts ~y=82 to keep the JP title band.

**2× coverage masks (the AA / “drop-shadow” fix):**

1. Draw red glyphs + underlines onto an **L** mask and black glyphs onto a **second** L mask, both at **480×800**.

2. LANCZOS-downscale each mask to 240×400.

3. Composite onto white: black coverage darkens RGB; red coverage then lerps toward `(255,0,0)`. Where red coverage > 0, **zero the black coverage** so red AA is only red↔white (pink), never red mixed with black.

4. Quantize each coverage to **8 ramp steps** (`RAMP_STEPS`, shared with the companion blurb). That keeps visible AA but few unique colors.

`deploy_cesa_en.py` re-runs both renders, then `rebuild_pkg90_with_companion` (zopfli, same 29232-byte PACK) into live bake (and Azahar when present), and **syncs img.bin idx-table `dec_len`** to the new PACK header. The 400×400 skip lives in `name_input_code.bin` (bake rebuild / Drop CIA). Rollback: `bake_img.bin.bak_pre_cesa`. Tests: `tests/test_render_cesa_en.py`, `tests/test_patch_cesa_idx.py`, `tests/test_patch_cesa_logo_scale.py`. A/B: `.\ab_test\make.ps1 cesa-ab` then `launch-a` (thank-you) / `launch-b` (CESA EN, white stub).

#### Companion blurb (`logo_white` — 2026-09-15)

`tools/render_cesa_en.py` `render_cesa_companion_en()` → `assets/images/cesa/logo_white.png` (**240×320** portrait, same 240-wide column as CESA; spliced into `logo_white.texi`). Same Heisei W9/W5 index 1, **no red**: two-line title + highlights in dark teal `(16,96,112)` (`free`, `never be sold`, `scammed`, `official release`). 2× masks and the **same 8-step ramp** as CESA (`COMPANION_RAMP_STEPS = RAMP_STEPS`, 2026-11-14) so both panes look equally smooth; the old 3-step blurb looked jagged next to the 12-step warning. White TEX padding (not black) so Morton tiles at the 240×320 crop stay poster-white.

Budget after lossless zopfli of Konami (~2875) + ProductionLogo (~8021) + 16×16 stub: CESA + companion share ~15.7k of the 29232 PACK. Measured zopfli: 8/8 = 9370 + 5553 (end 28368, ~860 spare); 9/9 fits with ~160 spare; 12/6 overflows by 64; 12/3 was the old jagged split. Fill `logo_white` **by filename**. Always extract pkg 90 from vanilla before the PACK rebuild.

#### Compression (why not “just keep full AA”)

| Approach | ~zlib lvl9 of the TEX | On-screen |
|----------|----------------------|-----------|
| Vanilla JP | **13667** on the nose (lvl6) | Smooth gothic, pink/gray AA |
| Early EngPatcher MPLUS1p EN | ~3k | Thin, not gothic |
| Full AA Heisei on one RGB canvas | ~17–19k | Smooth, but **over** the slot |
| Hard 3-color snap (white / `#FF0000` / black) | ~5k | Fits, but **grainy**; dark red AA → black fringe that reads as a **drop-shadow** |
| 2× masks + 12-step ramps (CESA warning, until 2026-11-14) | zopfli ~10934 | Smooth gothic, no red shadow; left only room for a 3-step blurb |
| 2× masks + 3-step ramps (logo_white blurb, until 2026-11-14) | zopfli ~3.5k | Fits, but jagged next to the warning |
| 2× masks + 8-step ramps (both panes, current) | zopfli 9370 + 5553 | Both smooth and matching; ~860 bytes spare |

`compress_zlib_exact` can **pad a short** stream (SYNC_FLUSH empty stored blocks, `unused_data == 0`). It **cannot** shrink a stream that already exceeds 13667. Zopfli of a too-fat TEX is still over; do not NUL-pad or shrink `cmp_len` (CESA white boot — same class as §12.5).

#### Do not

- Snap to 3 colors to “make zlib fit.”

- Draw red and black with `ImageDraw` on the **same** RGB image (PIL AA blends red into neighboring black).

- Use Geomanist / MPLUS1p for this slide.

- Auto-pack CESA through `pack_images` (opt-in `--only cesa` only).

- `pe` grow / trailing NUL zlib / bak→MOD wipe.

- Fill `Bottom_Thank` / `CESA_400X240` / `ProductionLogo_320X240` for the dual-screen (wrong constructor IDs).

- Remap CesaLogo `+0x60`/`+0x64` (duplicates CESA / Production eyecatches).

- Landscape **320×240** `logo_white` next to portrait CESA.

- Leave the vanilla 400×400 `logo_white` stub quad (`bne` @ `0x0016ED80`).

---

## 13. EngPatcher scripts and Cursor rules

### 13.1 Scripts

| Script | Purpose |
|--------|---------|
| `src/pack_images.py` | PNG → BCLIM → DARC same-size → img splice; `--pkg-workers` ProcessPool |
| `src/bclimutil.py` | BCLIM parse/encode helpers |
| `src/darcutil.py` | DARC extract / same-size replace |
| `src/image_map.py` | Folder key → package index |
| `src/patch_textresource.py` | TRB dump / translate / rebuild / inplace |
| `src/patch_cesa.py` | Boot CESA TEX encode/decode + pkg **90** PACK rebuild (`logo_white` 240×320 companion) |
| `src/patch_code.py` | code.bin patches (incl. CesaLogo skip 400×400 stub quad @ `0x0016ED80`) |
| `src/patch_message_speed.py` | Options 18/12/6/0 → **5/3/2/0**, TalkWindow 40/70/90/110/220 → **10/20/35/60/120** ms/glyph, tick `min` vs table @ `0x0013B718` |
| `tools/render_cesa_en.py` | EN CESA 240×400 + companion 240×320 PNG: NLPPPATCH Heisei Gothic (**§12.7**) |
| `src/dialog_wrap.py` | At script inject: swap glyphs the dialog font lacks, then break English lines at spaces before the game's 30/28-column wrapper cuts a word or a choice runs off the screen past 26 (**§24.1–24.2**) |
| `src/patch_bonus_digits.py` | BONUS! popup Riches amounts in ASCII digits (name-input step 25, **§24.8**) |
| `src/patch_profile_caret.py` | Profile name caret sits after the centered text: `center + 3.5 × (cells + 2)` (name-input step 26, **§17.10**) |
| `tools/translate_heroines_gemini.py fix-pronoun` / `fix-address` | Redo Gemini lines that kept `●` or name the heroine where English says "you" (**§24.3–24.4**) |
| `tools/deploy_msel_options_en.py` | Options + clock-title A8 → exact zlib pkg **5245** (splice into **live** MOD) |
| `tools/deploy_optionpassword_en.py` | Password window `パスワード` → `Password` ETC1A4 `Pass_Win01` @ **5251** |
| `tools/deploy_msel_menus_en.py` | Gallery/Comm/Data A8 → pkgs **5244/5241/5242** (+ Business Card **5240**) |
| `tools/deploy_msel_opt_plates_en.py` | Soft re-render Options plates on live **5245** (best-effort; uses shared `exact_zlib`) |
| `tools/deploy_confirm_btn_en.py` | Confirm `決定` → `OK` ETC1A4 @ **5238** (lean trials + shared exact zlib) |
| `tools/deploy_softkey_quit_en.py` | Quit `やめる` → `Quit` ETC1A4 `Com_btn_y01_b{,ON}` @ **5238** (after Back/Next) |
| `tools/deploy_softkey_defaults_en.py` | Restore Default `初期設定` ETC1A4 `Com_btn_sy01_{a,b}` @ **5238** (last-writer after Quit) |
| `tools/deploy_title_engpatch_en.py` | Hub rows + Eng Patch badge + gray `Title_menu_word` @ **5261** (bake last-writer). Labels-only `deploy_title_main_menu_en.py` is leftover — do not put it back on the bake list |
| `tools/deploy_cesa_en.py` | Re-render CESA + companion then splice rebuilt pkg **90** |
| `tools/rebuild_bake_img.py` | Gold bake: PNG pack → TRB → ordered deploys → SMS → `release/bake_img.bin` + `name_input_code.bin` |
| `tools/fetch_release_bake.py` | Optional: download `bake_img.bin` + `romfs_overlay.zip` from **nlpp-gold-maker** GitHub Release tag `gold`, plus `name_input_code.bin` when that Release has it (`--best-effort` for Drop CIA fallback) |
| `src/patch_cia.py` | Decrypted CIA/3DS in → inject scripts + gold bake + TRB overlay + name patches → CIA out (`out/NewLovePlusPlus-EN.cia`). LayeredFS with `--layeredfs-out` (white-screens on hardware, see README); Drop adds `--layeredfs-zip` to pack it as the dev-testing-only zip in `out/dev_testing/` |
| `src/extract_vanilla_from_rom.py` | Decrypt/extract vanilla `img.bin` + TRBs from dropped `.cia`/`.3ds` → `cache/vanilla_from_rom/` |
| `src/exact_zlib.py` | Exact-length zlib: **empty-block first**, then zopfli / gap-tune / near-miss |
| `src/run_timer.py` | Elapsed time on the same bottom row as the progress bar and current file (plain log + 60s heartbeat if not a TTY / ``NLPP_PLAIN_LOG=1``) |
| `src/overall_progress.py` | Overall percent on that same row. Drop maps rebuild to 0–80 and the CIA step to 80–100 |
| `tools/deploy_display_settings_en.py` | Display + Sound panel labels @ **5247** |
| `tools/deploy_sound_settings_en.py` | Sound-only subset of **5247** (HelpBtn note: not Defaults) |
| `tools/deploy_myroom_main_en.py` | Myroom buttons + Love Plus badge + Back @ **5380** (live splice) |
| `tools/deploy_myroom_options_en.py` | In-room Options overlay `optn_tex_*` @ **5380** + **5575** (Zhoumaru; after shared-ARC writers) |
| `tools/deploy_web_hub_en.py` | In-room WEB hub `web_tex_{net,watcher}` @ **5380** (Zhoumaru; after map hub) |
| `tools/deploy_minigame_hub_en.py` | In-room Mini-game hub `game_text_*` @ **5380** + **5575** (Zhoumaru; after web hub) |
| `tools/deploy_minigame_textures_en.py` | Mini-game `.l2mgtex` screens: hold-sideways @ **95** / **94**, Puzzle-dama card @ **117**, TwinBee+ card @ **135**, Kung-Fu+ card @ **141**, Puzzle-dama title logo @ **125**, character-select names, course plates, prompt and footer @ **120**, LOSE / WIN stamps @ **116**, high-score banner + EASY / HARD badges @ **119** / **118** (vanilla pkgs; each texture must fit its own slot; masters from `cut_minigame_*.py`) |
| `tools/deploy_mydata_en.py` | My Data header **5575** + To-Do/Status/Item List/My Camera **5380** (zero-gaps → empty-block; item/camera from Zhoumaru) |
| `tools/deploy_schedule_header_en.py` | Schedule header @ **5575** (rebuild shared toptex set) |
| `tools/deploy_profile_en.py` | Profile Heisei header **5246** (§12.4.2) + Call/atlas chroma AA **5252** (§12.4.4) + hometown chips (§12.4.3) |
| `tools/deploy_status_stats_en.py` | Fitness / Intel / Sense / Charm |
| `tools/deploy_todo_en.py` | To-Do submenu chrome |
| `tools/deploy_mail_home_en.py` | Mail home |
| `tools/translate_sms_en.py` | OpenAI-translate SMS maildic XML → `assets/sms_en/` |
| `tools/mdcutil.py` + `deploy_sms_maildic_en.py` | Pack EN SMS into MDC + splice img.bin pkg **92** |
| `tools/deploy_day_counter_en.py` | Play-day counter TRB + pkg **5508** |
| `tools/deploy_card_flist_en.py` | Friends list sort label |
| `tools/deploy_card_name_labels_en.py` | Save-card **Name** / **Girlfriend's Name** @ **4152** (§12.4.5); after flist |
| `tools/build_spotpass_inject.py` | SpotPass boss `info.dat` → `out/spotpass_*` (+ optional Azahar SDMC) |
| `tools/spotpass/` | Archived BOSS dump (`info.dat`, `.boss`, decrypted container) |
| `src/patch_names.py` | Heroine names in `.dbin2`, resident TRB, `img.bin` table (NLPTextTool XOR reimplemented) |
| `src/script_inject.py` | Layered `.dbin2` inject used by `patch_cia` (`rebuild_dbin2` → optional NLPPATCH → ROM) |
| `src/deploy_nlppatch_scripts.py` | Optional deploy of community (ex-NLPPATCH) `.dbin2` from rebuild_dbin2 / assets/nlppatch |
| `tools/deploy_ui_buttons_en.py` | UI Buttons bundle: keyboard **5190**, SysPopup **5259**, scoped Back **5380**, Album **4149** (all Zhoumaru `Album.check` masters) |
| `tools/import_ui_buttons_bundle.py` | One-time import from `NLPP_English_UI_Buttons_only.zip` → `assets/images/*.check/timg/` |
| `tools/import_nlppctr_textures.py` | Optional dev: import [LovePlusProject/NLPPCTR](https://github.com/LovePlusProject/NLPPCTR) Citra textures for A/B compare (`ab_test/`) |
| `tools/export_progress_metrics.py` | Fansite metrics → `out/progress_metrics.json` |

**Dialog scripts at patch time:** `rebuild_dbin2/*.dbin2` (pre-built from `assets/scripts/*.xml`). XML uses the [NLPTextTool](https://github.com/LovePlusProject/NLPTextTool) DBIN2 schema; rebuild offline with a local NLPTextTool clone if you edit scripts — the CIA pipeline does not invoke NLPTextTool.

### 13.2 Cursor rules (`.cursor/rules/`, mirrored in EngPatcher)

| Rule | Mirrors this doc | Role |
|------|------------------|------|
| `read-docs-first.mdc` | §0 | Don’t restart from scratch; read this file + rules first |
| `nlpp-repo-workflow.mdc` | §§1, 3–5, 10 | Addresses, pack/deploy, TRB, tools |
| `patch-safety.mdc` | §11 | Hard bans and LayeredFS layout |
| `img-exact-zlib-deploy.mdc` | §12.5 | Exact-length zlib/zopfli; bak wipe ban; script map |
| `ghidra-mcp.mdc` | §1.1 | Ghidra MCP, VA conversion, known APIs |
| `ui-localization-method.mdc` | §12 | Texture vs TRB vs DrawText tree + chrome status |
| `clock-confirm-ui-localization.mdc` | §§6–9, 12.4–12.5 | Clock + Options + Confirm softkeys |
| `zhoumaru-ui-pack.mdc` | §12.7 | Zhoumaru `.check` PNGs; **CESA is not in that pack** |
| `from-scratch-bake.mdc` | §15.5 | Drop CIA / gold bake; name-input caves in `.text` |
| `azahar-test-workflow.mdc` | §10, §18 | a/b instances; **OpenLinkFile** Communications hang + Game Start parent-archive hang |

When RE discovers something durable, update **both** this file and the relevant rule so agents don’t diverge.

### 13.3 Third-party stack (what EngPatcher actually invokes)

Full fan-facing credits: root [`README.md` Credits](../README.md#credits). Summary for RE / tooling:

| Tier | Components |
|------|------------|
| **Vendored + invoked** | kiwiz **nlpp-tools** (`ie`, `pe`, `png2bclim`, `img`); deaknaew **Trb2xlsx** → `lookup.txt` only; optional **NLPPATCH** snapshot; EngPatcher **darcutil** / **bclimutil** |
| **Vendored CIA tools** | 3dstool, ctrtool, makerom, seeddb.bin under `tools/cia/` (`setup_tools.py` downloads only a missing bin) |
| **Format / lineage only** | gdkchan / LovePlusProject **NLPTextTool** (DBIN2 XML + XOR); **NLPUnpacker** superseded by `ie`/`pe` |
| **Bundled, unused on gold path** | yellows8 **darctool** ELF, deaknaew **png2texi** exe (inside nlpp-tools tree) |
| **Optional dev** | LovePlusProject **NLPPCTR** import (`import_nlppctr_textures.py`) |
| **Not dependencies** | kiwiz **nlpp-fmt**, **NLPLineWrapper**, **Kuriimu**; **Makein/NLPPGit** is a sister asset repo (no code copied) |

---

## 14. DrawText UI headers (capture → narrow patch → CIA)

### 14.1 Capture site

| Item | Value |
|------|--------|
| Function | `DrawTextToPane` `FUN_0054b880` |
| Runtime VA | `0x0064B880` (file + `0x100000`) |
| MakeStr object | `r3` on entry |
| C-string | `[r3+4]` — DrawText re-`MakeStr`s from this pointer (`ldr r1,[r3,#4]` @ `0054b8a4`) |
| Encoding | Match UTF-8, NLP codebook, and Shift-JIS of known titles (string absent from rom) |
| GDB capture | Break on DrawTextToPane, log `[r3+4]` + LR (JIT off; customs off) |

**Why not `FUN_0024842c` alone:** infinite-loop patch on that entry did **not** freeze opening clock confirm → header is not always on that drawer. `OptionClockPopSetup` *can* call `FUN_0024842c(..., 5, ClockSet+0x3c)` when flag `+0x38` is set, and `HeaderRelated_24a7d4` also calls `DrawTextToPane` directly. Shared choke point is **DrawTextToPane**.

### 14.2 Narrow patch

- Script: `src/patch_drawtext_titles.py` (never on the bake; removed in 9e7c6cb)
- Hook: branch at `0054b880` → cave `0x68F7FC` (~1096 B table-driven exact-match remap)
- String pointers in the cave use **runtime VA** (`file + 0x100000`); file offsets alone miss guest RAM.
- Remaps only listed titles (clock / Options / Gallery set); other DrawText untouched
- Backup: `code.bin.bak_drawtext` (seeded from `.bak_titles` when present)
- Deploy: Azahar `load/mods/.../exefs/code.bin`, then CIA via `--inject-code`
- BLZ note: filling `.text` zero-pad grows compressed `.code` by a few hundred bytes; `inject_exefs_code` allows ExeFS growth (3dstool rebuild).

**Nuclear DrawText test (2026-07-20):** forcing every `DrawTextToPane` string to `"Options"` changed help/error text but **left Options header + four buttons Japanese**. Those chrome labels are **A8 BCLIMs** in `NCommonMSel` pkg **5245** (see §12.4–12.5), **not** MyroomHeader `optn_tex_*` and **not** DrawText.

DrawText remapper remains useful for true DrawText titles (Gallery strings, some help). Options/clock **menu chrome** uses §12.5 exact-zopfli BCLIM splice.

---

## 15. Gold bake / clone readiness retrospective (2026-07-22)

First successful **self-contained** gold bake on a clean clone (no sibling `New Love Plus Plus/extracted/`), then CIA patch. Record of what failed, what fixed it, and what not to repeat.

### 15.1 What we got wrong

| Mistake | Symptom | Root cause |
|---------|---------|------------|
| Assumed sibling dump always exists | `FileNotFoundError: vanilla … img.bin` on first drop | Clone only had EngPatcher + ROM; path `../New Love Plus Plus/extracted/` missing |
| Omitted `etcpak` from `requirements.txt` | `ModuleNotFoundError: etcpak` mid PNG pack | ETC1A4 BCLIM encode needs it; bat pip install couldn’t pull what wasn’t listed |
| Omitted `PyYAML` from `requirements.txt` | `ModuleNotFoundError: yaml` in `ie` / `img/__init__.py` at gold unpack | Vendored nlpp-tools imports `yaml`; drop-bat only pip’d Pillow/numpy/zopfli/etcpak |
| Local exact-zlib forks in deploy scripts | `could not build exact zlib` / `could not hit exact zopfli` on **5245** plates, **5242**, etc. | Hand-rolled binary search without empty-block / near-miss; after Options filled the slot, soft plates overshot congruence |
| Confirm deploy: one heavy ETC1A4 style only | `zopfli 23082 exceeds slot 23047` @ **5238** | Live ARC already fat from PNG pack; no lean trials / zero-gaps / vanilla base |
| Day-counter assumed release resident TRB | `resident TRB not found` | Main TRB rebuild doesn’t emit resident; clone never copied `textresource_resident_jpn.trb` into `release/` |
| Treated NCommonMSel deploys as “main menu” | Hub rows stayed JP while Gallery submenu was EN | **Main Menu list = `Title.arc` pkg 5261** (`Title_btn02_t01..t06`), not Text02/03/04/05 plates |
| CESA left opt-in / off rebuild path | Boot warning stayed JP or vanished after ad-hoc patch | `pack_images` skips CESA unless `--only cesa` (white-boot history); no deploy until late |
| Patched bake but not Azahar LayeredFS | Emulator still showed JP hub + old CESA after “success” | `iter_deploy_targets` only mirrored Azahar when `NLPP_ALSO_AZAHAR=1`; bake ≠ what Azahar loaded |
| Gold rebuild popped `NLPP_ALSO_AZAHAR` | Drop CIA sat at `deploy_mail_home_en.py`, then `KeyboardInterrupt` in `splice_packages_into_img` `write_bytes` | Unset means mirror-on. Bake **and** `ab_test/azahar_instances/{a,b}/…/img.bin` each rewrote the whole ~680MB file per package (`open("wb")` truncates if that write is killed). Fix: rebuild sets `NLPP_ALSO_AZAHAR=0` unless `--also-azahar`. Splice is in-place (`r+b` seek to the package). |
| Misleading bat error after deploy failure | “Need a .cia / set NLPP_VANILLA_IMG” after zlib fail | Generic message ignored the real traceback |
| Old Drop CIA fell through without bake | English dialog + heroine names OK, **menus still JP** | Bat defaulted `PACKED_IMG` to `cache/new_img.bin` and could patch without `release/bake_img.bin`; menu chrome lives only in gold bake |
| Assumed git clone includes English menus | Clean machine “patched in minutes” with JP UI | `release/bake_img.bin` is **gitignored** (~680 MB); clone has sources + scripts, not the pre-baked `img.bin` |
| Ran `python tools\rebuild…` from inside `tools\` | `tools\tools\rebuild_bake_img.py` not found | CWD doubled the path |
| Added `timg/Eng_Patch.bclim` + edited `Lyt_Copyright.bclyt` (DARC grow) without abs BCLIM align | Title logo / chrome went **black** | Need `DarcArchive.insert_file_entry` + `rebuild_from_dir(..., align_mode="absolute")` + Pts_Copyright wire; bake now uses `deploy_title_engpatch_en.py` |
| Packed Zhoumaru `Title_menu_word.png` + rebuilt Title.arc from `bak_pre_title_engpatch` | First hub show: **colorful tiled noise** where “Main Menu” should be; `Title_btn02_t*` rows + Eng Patch still EN | GPU dump: alpha = glyphs, RGB = swizzle garbage. Offline alpha-composite looks fine. Magenta probe confirmed `Pts_Title_menu`. Encode gray “Main Menu” (RGBA4444); never pack the dump. `bak_pre_*` was packed MOD, not vanilla — **§15.1.1** |

**Eng Patch badge (verified standalone — do not merge into `Copyright.bclim`):**

| Piece | Role |
|-------|------|
| `timg/Eng_Patch.bclim` | Separate ETC1A4 strip (`Eng Patch {PATCHER_RELEASE}` + newloveplus.loc.moe; currently **`v1.0.0-rc5.6.1`** on main); **Konami copyright style**: Heisei Gothic W5 half-width 12px, dark gray ink + white halo (`render_copyright_line`) |
| `timg/Copyright.bclim` | **Vanilla Konami only** — never overwrite with Eng text |
| `blyt/Pts_Copyright.bclyt` | `Pic_EngPatch` under `Nul_Copyright` (`ENG_PANE_TY=20`, `NUL_H=56`); DMST path, not `Lyt_Copyright` pics |
| Deploy | `tools/deploy_title_engpatch_en.py` (hub labels + Eng insert); bake list last-writer for **5261** |

**Badge tap → localization credits (2026-10-23):** `src/patch_title_engpatch_info.py` (name-input stack step 21). The badge is a picture, so the tap is read from HID shared memory (`*(0x9A13F8+0xC)` = touch section) in the title operator's Main Menu wait (`ldr r0, [r5, #0x70]` @ `0x2C6018`, r5 = hub) and tested against the badge rectangle for the hold angle in `hub+0x64` (H / VR / VL, from `Pos_Copyright_*` + `Pic_EngPatch`). Release on the badge opens the localization credits: `FUN_00195fa4` layout 53, OK only, style 2, mode 4 = pack `0x1901` slot **502** (`CREDIT_PAGES`, one scrolling box of at most 64 lines; `PAGE_LINES` > 0 splits it into pages chained by OK). `CREDITS` is (role, names): a `[Role]` line, then its names comma-separated and wrapped at 26 cells (no bullet); names `None` is a team heading (blank line before it), and `("", None)` is one blank line. Five limits had to go for one box:
  - **Texture:** the text texture is `Tex_Sentence`'s size rounded up to a power of two (`0x24E7E0` → `0x54C088`), and vanilla's 204×256 holds ~16 lines of 14 px. `deploy_ui_buttons_en.py` (`tall_sentence_pane`) makes that pane 1024 tall in **pkg 5259** `Lyt_C_Com_Win01.bclyt` only (the map's copies, pkg 4183 `Common.arc` and a 136-tall one in pkg 4074 `map_layout.arc`, stay vanilla: factory `0x18E378` builds them into a different class, vtable `0x80D738`, that shares none of the SysPopup Win01 code).
  - **32-line table:** `DrawTextToPane` `0x54B880` kept glyph counts (`sp+0x35c`, 32 words) and widths (`+0x80`, 32 words) on the stack, so line 33 overwrote `widths[0]` and the line counter at `sp+0x45c`. Later lines lost their centring and landed at x = half the texture. `src/patch_drawtext_64_lines.py` (step 22) packs width (low) and count (high) into one word per line: 64 lines in the same 0x100 bytes. Strings of 32 lines or fewer draw exactly as before.
  - **Scroll windowing:** the box does not clip long text with its `MaskDraw_*` / `Mask_*` stencil panes. Past 8 lines, `FUN_001d92f8` (Win01 class, ctor `0x1D9BAC`) windows the text pic every frame: V = (scroll + 67) × **1/256** (clamped to 1) and pane scale Y = window height × **1/255**. Both assume a 256-tall texture; with 1024 the slice clamped to the whole texture and the pane drew 4× the window over the screen. `src/patch_syspopup_tall_text.py` (step 23) sets that function's two pool floats to 1/1024 and 256/(255·1024), the vanilla slice and on-screen height. Win02 (`0x227364`) has a twin of that function and keeps 256.
  - **Progress boxes (blank "Creating extra data", fixed 2026-10-24):** the text setup `FUN_001d94d0` (r1 = box mode, jump table `0x1D9668`) runs modes 3 and 4 for the boxes with a progress bar. They clear the pic's `+0x181` (text drawn from the top of the texture instead of centred) and park the centre-origin `Tex_Sentence` at y = −67, so its top edge sat under the header at −67 + 256/2. With the 1024-tall pane that edge moved to −67 + 512 and the text drew off screen; the Yes/No boxes keep `+0x181` = 1 (centred), so they were unaffected. Confirmed in Azahar with no extra data: blank with the 1024 pane, text back with the pane at 256 or with the fix. `patch_syspopup_tall_text` (step 23) rewrites both mode blocks (`0x1D96E4`, `0x1D975C`) to store y = −67 − (1024 − 256)/2 = −451. The −67 literal itself (`0x1D98F0`) is also the scroll origin, so it stays.
  - **Scroll bar:** `FUN_001d8f54` placed the bar at t = (scroll + 67) × (1 − bar/track) / winH, as if the scroll range were one window (about right for vanilla's ≤16-line boxes); with 59 lines it hit the bottom after ~9 lines. `FUN_001d92f8` also clamped scroll to textPane.y + 14 − winH + textH, past the last line into blank texture. `src/patch_syspopup_scroll_bar.py` (step 24) clamps to textH − winH − 67 (last line stops at the window bottom) and divides by textH instead of winH; with bar = track × winH/textH that is the exact position, ending with the bar's bottom on the track's end. Applies to every long Win01 message box.

Opening the box is slower than a short popup: `DrawTextToPane` renders every line into the 256×1024 A8 texture on the CPU (Azahar's texture dumping adds more). Hub vtable `+0x28` (touch-down) is guarded while a page is open. Do not route it through the operator's own `+0x58` dialog wait: that path ends in `0x1EED80(hub, 1)`, which replays the hub intro.

**Credits paging (kept, off by default).** Before the single box, the credits were 4 INFORMATION boxes (slots 502–505, ~14 lines each) chained by OK. The code still supports it; set `PAGE_LINES` in `src/patch_title_engpatch_info.py` to a line count (title included) and rebuild both outputs (`code.bin` for the page count in the cave, TRB for the slots). How it works:
  - `_credit_pages()` splits `CREDITS` at role boundaries so no role's names straddle a box; every page gets the title `Localization Credits (n/N)` (one page = plain title + blank line).
  - The cave keeps the page in the `.data` cell `+3` (`CELL`, VA `0x8A5180`). Opening page *p* calls `FUN_00195FA4` with mode `DIALOG_MODE + p` = 4 + *p*, i.e. pack `0x1901` slot `502 + p` (layout 53 base 498, table at `0x6C6F5C`). The poll path, on `FUN_00196F88` reporting closed, does page + 1, `cmp r0, #len(CREDIT_PAGES)` and `blo open`; past the last page it goes idle. The page count is baked into that `cmp` immediate, so it must stay ≤ 255 and `code.bin` must be rebuilt whenever the page count changes.
  - `append_info_message()` appends one TRB slot per page, contiguous after the camera confirm's slot 501 (`tools/deploy_name_kanji_trb.py`). Any other patch that wants slots 503+ collides with paging; take slots after the last credits page instead.
  - Vanilla Win01 boxes run up to ~16 lines and 36 characters; 14-line pages scroll briefly but fit the vanilla 204×256 texture. With pages ≤ 32 lines, `patch_drawtext_64_lines`, the 1024-tall `Tex_Sentence` and `patch_syspopup_tall_text` are not needed, but they are harmless to keep (the scroll bar fix still helps).
  - Tests: `test_credit_lines_fit_the_box_width` checks every page's title, width and `PAGE_LINES`; `test_boxes_are_information_with_one_ok_from_slot_502` checks the `cmp #pages`; `test_append_info_message_needs_the_camera_slot_first` checks one slot per page.

Working recipe: Pts wire + standalone BCLIM (Aug 2026 confirm). Soft white-only fringe **vanishes** on Main Menu even when bake/CIA contain the strip — outline strength is the visibility fix, not “merge into Copyright.”

**Title loop NX abort** when rebinding this Parts tree: **§15.7** (do not treat as a CESA / extra-data / `.rodata` cave crash).

**Bake vs CIA mismatch (2026-09-05):** `release/bake_img.bin` pkg **5261** can contain `Eng_Patch` while a Drop’d CIA does not. Desktop `NewLovePlusPlus-EN.cia` (6:31pm) had **vanilla** Title (`sha=37dad8c6aca1`, hub labels JP, no Eng) while bake had EN+Eng (`8b9916be34b2`). Name-input still worked (`--inject-code`). Root causes: (1) shipping **stale luma/Azahar** imgs without the badge; (2) **`patch_cia` swallowed `PatchError` from the Eng-Patch guard and continued scripts-only** — vanilla `img.bin` + EN `code.bin` = JP menus, no badge, name input OK. Fixes: refuse any inject without `Eng_Patch`; **hard-fail** image errors (no scripts-only fallback); `rebuild_test_cia` prefers bake. Tests: `tests/test_patch_cia_gold_bake.py`, `tests/test_rebuild_test_cia_img.py`.

**Wrong Title asset wording (fixed in deploy):** old `assets/images/Title/Title_btn02_t04..t06` said “Save Data / Connection / Dating App”. Vanilla mapping is:

| BCLIM | JP | EN (deploy) |
|-------|----|-------------|
| `t01` | オプション | Options |
| `t02` | ゲームスタート | Game Start |
| `t03` | ギャラリー | Gallery |
| `t04` | データ管理 | Data Management |
| `t05` | コミュニケーション | Communication |
| `t06` | どこでもデート | Anywhere Date |

(`Title_btn02_01..06` are **32×32 icons**, not labels. Header “Main Menu” is BCLIM `Title_menu_word` — **§15.1.1**, not TRB.)

#### 15.1.1 Hub header garbled on first boot (`Title_menu_word` RGB dump — 2026-09-18)

**Symptom:** After CESA / title logo, the Main Menu hub shows a small **colorful tiled noise** strip at the top (above Game Start). Hub rows stay EN (`GAME START` / `OPTIONS` / …) and the Eng Patch badge is readable. Looks like a format/swizzle smash, not Japanese leftover.

**What it is:** RGBA4444 BCLIM `timg/Title_menu_word.bclim` (100×20) in Title.arc pkg **5261**, bound by `Pts_Title_menu` onto `Lyt_Tit02` `Pos_Tit02_menu` / `Vis_Tit02_menu`. Not TRB, not DrawText, not `Title_btn02_t01..t06`.

**Vanilla is already English.** Opaque pixels are gray `(51,51,51)` “Main Menu”. No localization splice was required.

**Zhoumaru `Title.check/timg/Title_menu_word.png` is a bad GPU dump:**

| Channel | Dump | In-game |
|---------|------|---------|
| Alpha | Clean “Main Menu” glyphs | Mask only |
| RGB | Swizzled black/white noise (often just `(0,0,0)` and `(255,255,255)`) | **This is what the pic pane shows** |

`decode_bclim_to_image` + alpha-composite on gray looks like a clean label (alpha hides the RGB trash). Do not trust that preview for GPU dumps. Split RGB vs alpha; if opaque chroma is high while alpha looks like text, **do not pack**.

**How it landed in gold bake:** `pack_images` prefers `.check` and replaced the vanilla BCLIM. `deploy_title_engpatch_en.py` is last-writer for **5261**, but it used `img.bin.bak_pre_title_engpatch` as the Title ARC source. That bak is created from **packed** MOD (`bak.write_bytes(MOD_IMG.read_bytes())`), so the dump survived. Deploy only rewrote hub labels + `Eng_Patch`.

**Fix:** Rebuild Title.arc from **vanilla** (`src_for_pkg = VANILLA`). Encode `Title_menu_word` with the same `png_to_bclim_rgba4444_same_size` path as `Title_btn02_t*` (do not keep vanilla BCLIM bytes, and never pack the Zhoumaru dump). Keep vanilla `Title_Logo*` — Zhoumaru logos are still JP. Overwrite `assets/images/Title.check/timg/Title_menu_word.png` with the gray render. Tests: `tests/test_title_engpatch_badge.py` (`test_title_engpatch_rebuilds_title_arc_from_vanilla`, `test_title_menu_word_png_rgb_matches_glyphs`).

**Magenta probe:** A solid `(255,0,255)` 100×20 spliced into `Title_menu_word` on bake + instance A showed magenta in-game → pane identity confirmed, and this RGBA4444 encoder is what the GPU draws. Replace the probe before shipping; do not leave magenta in `release/bake_img.bin`.

**Do not:** treat this as a CESA / extra-data / §15.7 null-pane leftover; those crash or skip panes, they do not paint swizzled RGB into `Pts_Title_menu`.

### 15.2 What we got right

| Practice | Why it worked |
|----------|----------------|
| `release/bake_img.bin` as gold; `cache/` scratch | One file to inject; Drop fetches the published bake in minutes, and a local rebuild is the long fallback |
| `tools/rebuild_bake_img.py --rom <cia\|3ds>` + `extract_vanilla_from_rom.py` | Clone can seed vanilla from the dropped ROM → `cache/vanilla_from_rom/` |
| `--skip-pack` after PNG pack finished | Resume deploys/TRB/SMS without another long pack |
| Shared `src/exact_zlib.py` for deploys | Gap-tune, empty-block, near-miss; **zlib/empty-block before zopfli** (§12.5.3) |
| Soft-then-hard glyph trials | Soft AA prettier; hard 1-bit often the only fit under slot |
| Zero DARC inter-file gaps before measuring zopfli | Prior urandom salt inflates zlib on shared ARCs |
| Package ProcessPool (`--pkg-workers`) | Parallel exact-zlib across packages; main thread splices (§12.5.3) |
| Seed resident TRB into `release/textresource/` from vanilla/cache | Convenient same-size TOP blob to patch before splicing into pkg **5508** (RomFS resident path itself unused at runtime) |
| `deploy_title_engpatch_en.py` + `deploy_cesa_en.py` on rebuild list | Hub rows + Eng Patch badge + boot warning on gold path |
| Softkeys / multiwin / gallery / UI buttons / keyboard tabs on rebuild list | Remaining chrome deploy scripts in `DEPLOY_SCRIPTS` |
| `release/name_input_code.bin` from bake | Drop injects it when present (bake always rebuilds it) |
| Mirror Azahar on standalone `deploy_*`; gold rebuild stays bake-only unless `--also-azahar` | `NLPP_ALSO_AZAHAR` defaults on. Rebuild must set `0` explicitly — popping the var turns the mirror back on. Splice writes the package slot in place |
| Soft-skip redundant `opt_plates` when exact zlib fails | Options deploy already wrote those plates; don’t fail the whole rebuild |
| Drop CIA polls CI then rebuild; hard-stop without bake | Prevents silent “scripts-only” CIAs that look partially EN (§15.5) |
| `fetch_release_bake.py --best-effort` + `try_fetch_gold()` | 404 / missing Release → exit 1 quietly; bat falls back to local rebuild |
| `try_fetch_gold(expected_sha=…)` | Release body `engpatcher_sha:` must match `.nlpp_main_sha` (zip-synced trees only; git checkouts skip). Mismatch or missing → exit 1 → local rebuild. `--any-sha` / `NLPP_GOLD_ANY_SHA=1` accepts it |
| `fetch_main_tree.py` mirror | Zip-synced trees match `main` the way git sees them: a file not in the zipball and not ignored by its `.gitignore` files (or a local one such as `.ruff_cache/.gitignore`) is deleted, on the first sync too, so Release-zip leftovers go. Ignored paths (downloaded `tools/*`, `paths.local.*`, dumps) and protected dirs are kept. A forced sync into a git checkout only prunes the previous manifest, never untracked work. A zipball without `.gitignore` is refused |
| `.nlpp_main_files` hashes | One SHA-256 per synced file. When `.nlpp_main_sha` already matches `main`, Drop still hashes the tree (~3 s) and resyncs on any edited, missing or extra file, so a damaged tree heals without a reinstall. Older bare-path manifests count as drift and resync once |
| `pytest` suite under `tests/` (§15.6) | Guards gold-bake resolution, fetch fallback, bat workflow strings |

### 15.3 Clone / first-drop checklist

1. Python 3.10+ + `pip install -r dev/requirements.txt` (**must** include Pillow, numpy, zopfli, **etcpak**, PyYAML).
2. Drop known-dump `.cia` / `.3ds` / `.cci` on **`Drop CIA or 3DS Here to Patch.bat`** (or run `patch_cia.py` / `rebuild_bake_img.py --rom …` manually).
3. **Drop downloads the published gold bake, then packs locally only if that fails.** It deletes `out/`, `release/`, and the entire `cache/` folder, polls GitHub Release tag `gold`, and uses that bake when the download succeeds. A missing Release or no internet falls through to `rebuild_bake_img.py --rom`, which extracts a full RomFS (`Plus/` included) from the dropped cart. A slim `cache/vanilla_from_rom` (no `Plus/`) is refused. `NLPP_USE_PACK_CACHE` does not keep `cache/img_pack` across that wipe. `NLPP_SKIP_GOLD_FETCH=1` skips the poll. See **§15.5**.
4. First **local** gold rebuild: PNG pack is the long step (historically ~16h when every ARC ran zopfli sequentially). Empty-block-first + `--pkg-workers` + zopfli undershoot pad → typically **about 40 minutes to 2 hours**, depending on hardware (§12.5.3); leave the window open. The bottom line leads with the run name and elapsed time, then the percent bar and the package being packed.
   From-scratch does not reuse ``cache/img_pack/``. `--skip-pack` resumes deploys and leaves `cache/` in place.
5. Every Drop starts from an empty `release/`, so a second Drop does not reuse the first one's bake. It is **minutes** only when the gold Release downloads; otherwise it packs again.
6. Resume mid-deploy only: `python tools/rebuild_bake_img.py --skip-pack` from **repo root**.
7. Testing in Azahar: fully quit the emulator; confirm LayeredFS `img.bin` was spliced (or re-drop CIA). Don’t assume bake alone updated mods.

8. CESA: `tools/render_cesa_en.py` then `deploy_cesa_en.py` / rebuild tail — not ad-hoc `pe` repack. Rollback: `bake_img.bin.bak_pre_cesa`. **§12.7**.

9. Dev sanity: `pip install -r dev/requirements-dev.txt && python -m pytest tests/ -v` (§15.6).

### 15.4 Package quick map (hub vs submenu)

| UI | Package | Deploy / note |
|----|---------|----------------|
| Boot CESA warning | **90** | `render_cesa_en.py` → `deploy_cesa_en.py` (CESA + `logo_white` 240×320; PACK rebuild) + `patch_cesa_logo_white_native_size` + `patch_nintendo_logo_skip_thank_flash` in `name_input_code.bin`. **§12.7** |
| Main Menu **rows** + Eng Patch badge | **5261** Title.arc | `deploy_title_engpatch_en.py` (hub labels + `Eng_Patch.bclim`; replaces labels-only `deploy_title_main_menu_en.py` in bake) |
| Gallery / Comm / Data **homes** | **5244 / 5241 / 5242** | `deploy_msel_menus_en.py` |
| Gallery girl-select | **5153** | `deploy_gallery_common_en.py` |
| MultiWin headers (+ Delete Save Data) | **5237** | `deploy_datadelete_en.py` then `deploy_multiwin_headers_en.py --full` (gold Gallery/Comm home). Bake then runs the same script with no flag (Girlfriend Communication extras; zopfli empty-block pad, not gap-salt). |
| Softkeys Back / Next / Confirm / Quit / Restore Default | **5238** | `deploy_confirm_btn_en.py` then `deploy_softkey_back_next_en.py` then `deploy_softkey_quit_en.py` then `deploy_softkey_defaults_en.py` |
| Options chrome | **5245** | `deploy_msel_options_en.py` (+ optional opt_plates) |
| Password entry window | **5251** | `deploy_optionpassword_en.py` (`Pass_Win01`) |
| Keyboard mode tabs / popup buttons | **5190** / **5259** / … | `deploy_ui_buttons_en.py` then `deploy_input_keyboard_en.py` |
| In-room Options overlay | **5380** / **5575** | `deploy_myroom_options_en.py` (`optn_tex_*`; after shared-ARC writers) |
| In-room Mini-game hub | **5380** / **5575** | `deploy_minigame_hub_en.py` (`game_text_*`; after web hub) |
| Mini-game hold-sideways screen / Puzzle-dama + TwinBee+ + Kung-Fu+ cards / title logo / select screens / LOSE·WIN / high score | **95** / **94** / **117** / **135** / **141** / **125** / **120** / **116** / **119** / **118** | `deploy_minigame_textures_en.py` (`.l2mgtex`, not BCLIM) |
| Profile name-input (romaji) | ExeFS `code.bin` | `deploy_name_input_en.py` → `release/name_input_code.bin` (not in `img.bin`; also applies Message Speed Options 5/3/2/0 frames + TalkWindow 10/20/35/60 ms + voice cap, §21) |
| “Main Menu” title string | **5261** `Title_menu_word` (`Pts_Title_menu`) | Render gray EN + RGBA4444 encode (same path as hub rows); Zhoumaru dump RGB was swizzled |

### 15.5 Gold bake acquisition workflow (Drop CIA — 2026-09-01)

Design goal: **self-contained clone** — everything needed to *build* the bake is in git; the bake binary itself is not. Optional **nlpp-gold-maker** CI can publish a pre-built bake to skip the first local pack (typically about 40 minutes to 2 hours, depending on hardware; historically ~16h sequential zopfli) when that infra exists. This tree on **main** is still stamped **`v1.0.0-rc5.6.1`** (`PATCHER_RELEASE` / Eng Patch badge). `CIA_TITLE_VERSION` is **13**.

#### What git contains vs what a patched CIA needs

| Layer | In git? | Role |
|-------|---------|------|
| English dialog `.dbin2` | Yes (`rebuild_dbin2/`) | Injected into RomFS `script/bin/` |
| TRB overlay source | Yes (`assets/textresource/translations.json`) | Rebuilt into `release/romfs_overlay/` during bake |
| UI PNG sources | Yes (`assets/images/`) | Packed into `img.bin` during bake |
| Deploy scripts | Yes (`tools/deploy_*_en.py`) | Menu chrome splices during bake |
| **`release/bake_img.bin`** | **No** (gitignored) | Pre-packed English `img.bin` — **all menu textures** |
| **`release/romfs_overlay/`** | **No** (generated) | Patched TRBs auto-applied by `patch_cia` |
| **`release/name_input_code.bin`** | **No** (generated) | Profile romaji stack → ExeFS inject |

**Symptom cheat sheet:** English dialog + heroine name rewrites but **Japanese menus** → `img.bin` menu chrome never landed. Scripts/TRB/name patches do not replace bake.

#### Default Drop CIA flow (`Drop CIA or 3DS Here to Patch.bat`)

```text
decrypted .cia / .3ds / .cci dropped
  → pip install requirements.txt + setup_tools.py
  → SHA-1 gate (known dumps)
  → wipe out/, release/, and cache/
  → unless NLPP_SKIP_GOLD_FETCH=1:
        fetch_release_bake.py --best-effort
          poll GitHub Release czyrustuazon/nlpp-gold-maker @ tag gold
          success → use release/bake_img.bin + romfs_overlay/ (no local PNG pack)
          fail (404, no repo, no internet) → continue
  → if still no bake:
        rebuild_bake_img.py --rom <dropped ROM>
        (deletes cache/, then full RomFS extract into cache/vanilla_from_rom/)
  → if still no bake:
        HARD STOP — do not patch (prevents half-EN CIA)
  → if release/name_input_code.bin is missing or Title pkg 5261 has no Eng Patch:
        rebuild_bake_img.py --rom <dropped ROM> --skip-pack   (NEED_FINISH; deploys only, ~37 min)
  → patch_cia.py:
        inject rebuild_dbin2 + gold bake img.bin + romfs_overlay
        + apply_name_patches + name_input_code.bin when present
  → out/NewLovePlusPlus-EN.cia
```

Each successful patch appends the **PATCH SUMMARY** (the `[OK]` / `[SKIPPED]` / `[WARN]` box) to **`out/log.txt`**. The same file already holds the image-pack report and gold-rebuild summary from that Drop. It sits in the root of `out/` and survives `out/` cleanup. `--log PATH` chooses a different file (or `log.txt` inside a directory). `--no-log` or `NLPP_NO_LOG=1` skips the summary. Full `[images]` / `[inject]` console lines are still console-only — redirect stdout if you need those for diagnosis.

Scratch cleanup is incremental (not only at the end): PNG pack drops each package’s ie/pe unpack after `new_XXXX` is written; gold rebuild deletes `out/rebuild_bake_img_work`, the duplicate `cache/new_img.bin`, deploy `out/*` dirs, and any leftover `bake_img.bin.bak_pre_*` sidecars (gold bake no longer writes those ~680MB copies); CIA rebuild deletes extracted CXI, `romfs.bin`, the injected RomFS tree, `romfs_patched.bin`, and `patched.cxi` as soon as the next container exists. `--keep-work` keeps pack/deploy scratch, not bake sidecars. From-scratch deletes `cache/` before extract, then writes a new full `cache/vanilla_from_rom/` (`Plus/` required). `--skip-pack` does not delete `cache/`. Artifacts of a finished Drop: `release/bake_img.bin`, that new `cache/vanilla_from_rom/`, `out/NewLovePlusPlus-EN.cia`, `out/log.txt`.

#### Environment overrides

| Variable | Effect |
|----------|--------|
| `NLPP_SKIP_GOLD_FETCH=1` | Skip GitHub Release poll; go straight to local rebuild (offline) |
| _(git checkout, unset)_ | Drop asks before the wipe: `Skip the gold download and build from this checkout? [y/N]`. **y** sets `NLPP_SKIP_GOLD_FETCH=1` so local edits to baked inputs reach the CIA; Enter keeps the gold download. Setting the variable (0 or 1) or `NLPP_REPACK_IMAGES=1` skips the question |
| `NLPP_GITHUB_REPO` / `NLPP_GOLD_REPO` | Override gold bake repo (default `czyrustuazon/nlpp-gold-maker`) |
| `NLPP_GOLD_TAG` | Release tag (default `gold`) |
| `NLPP_WITH_IMAGES=0` | **Refused by Drop CIA** (no incomplete patches). For a scripts-only test CIA run `patch_cia.py --no-images` by hand |
| `NLPP_REPACK_IMAGES=1` | Dev: rebuild `cache/new_img.bin` PNG scratch only — **incomplete vs gold** |
| `NLPP_VANILLA_IMG` | Point rebuild at a vanilla `img.bin` if ROM extract fails |
| `NLPP_INCLUDE_GEMINI_NENE=1` | Drop asks `Include Gemini Nene, Rinko, and SMS? [y/N]` before the wipe. **y** sets this. Injects Gemini `a*` and `k*` from `assets/gemini_heroines/dbin2` and splices Gemini SMS into a **copy** of `img.bin` (`assets/gemini_heroines/sms`). `0` skips the prompt. Contributor files still ship either way |
| `NLPP_NO_LOG=1` | Skip appending the PATCH SUMMARY to `out/log.txt` |
| `NLPP_OVERALL_LO` / `NLPP_OVERALL_HI` | Map this process's 0–100% onto that slice of the Drop bar. Drop sets 0–80 for a rebuild that actually runs, then 80–100 for `patch_cia.py`. Unset means the process owns 0–100. |

#### nlpp-gold-maker CI (optional accelerator)

When set up (`infra/README.md`), pushes to EngPatcher `main` can trigger an Ubuntu runner that publishes rolling Release tag **`gold`** with `bake_img.bin`, `name_input_code.bin`, and `romfs_overlay.zip`. If that Release already has the bake and overlay, the runner downloads them and skips the PNG pack unless image-pack inputs changed since the published EngPatcher commit, or the dispatch sets `force_pack`. A Release that matches the EngPatcher SHA but is missing `name_input_code.bin` rebuilds only that file. If `github.com:443` is unreachable, the runner bakes offline from its local vanilla files and does not upload. Drop CIA does the same: `fetch_release_bake.py` returns immediately when GitHub is unreachable, then `rebuild_bake_img.py` packs from the dropped ROM. The Drop CIA bat **polls this automatically** when local bake is absent.

**Not required** for the self-contained design — if CI is missing or returns 404, local `rebuild_bake_img.py` is the fallback. Manual fetch: `python tools/fetch_release_bake.py --repo OWNER/nlpp-gold-maker --tag gold`.

#### `patch_cia.py` image resolution

`resolve_inject_img()` prefers `release/bake_img.bin` over `cache/new_img.bin` unless `--repack-images`. The bat always passes `--packed-img release/bake_img.bin` on the normal path.

### 15.6 Unit tests and CI (2026-09-01)

Regression guards for the gold-bake workflow and core helpers:

```bash
pip install -r dev/requirements-dev.txt
python -m pytest tests/ -v
```

| Test module | Guards |
|-------------|--------|
| `test_drop_bat_gold_flow.py` | Bat: CI poll before rebuild, `PACKED_IMG` → release bake, hard-stop without bake |
| `test_patch_summary.py` | PATCH SUMMARY rows + `out/log.txt` append / `--no-log` / cleanup keeps `log.txt` |
| `test_fetch_release_bake.py` | `try_fetch_gold()`, `--best-effort` exit codes, 404 → fallback, `engpatcher_sha` match / mismatch |
| `test_patch_cia_gold_bake.py` | Gold bake preferred over PNG cache in inject path |
| `test_rebuild_bake_img.py` | `DEPLOY_SCRIPTS` includes menu chrome + ordering |
| `test_scratch_cleanup.py` | Incremental scratch delete (pack/extract/CIA intermediates) |
| Others | `patch_names`, `exact_zlib`, `nlpp_paths`, `image_map`, `img_pack_cache`, … |

GitHub Actions: `.github/workflows/test.yml` on push/PR to **`main` only** (not Bleeding-Edge / ticket branches).

**Local vs CI coverage (2026-10-27).** `dev/check_coverage.py` passing in the working tree does not mean CI passes. Tests that find vanilla dumps (`extracted/`, `cache/vanilla_from_rom/`, `release/bake_img.bin`) but are not marked `local_data` (e.g. `test_deploy_msel_comm_battle_en.py`: "no vanilla img.bin") run here and skip on CI. Untracked files are present here and absent on CI. Both make local coverage higher, so a floor can pass locally and fail on GitHub. NLPP-035 hit this: `patch_called_readings.py` (35.58% < floor 38%; only `local_data` tests covered `plan` / `apply_*`) and the new `patch_save_slot_date.py` (95.24%, new files need 100%). The installed `.git/hooks/pre-push` was also an older copy without the coverage step.

Use `python dev/ci_local.py` (also what `dev/hooks/pre-push` runs). It clones HEAD into a temp dir, drops `NLPP_*` / `AZAHAR_*`, points `APPDATA` at an empty dir, and runs the workflow's steps in order. It checks committed code only. Raise floors with `python dev/ci_local.py --update-floors`, not an in-tree `check_coverage.py --update`. After pulling hook changes, run `python dev/install_hooks.py --force`.

Gaps `ci_local.py` does not close:

| Gap | Effect | Mitigation |
|-----|--------|------------|
| OS: CI is Ubuntu, local is Windows (no WSL on the dev box) | `os.name` / `sys.platform` branches cover different lines | `SLACK` in `dev/check_coverage.py` keeps those files' floors a few points low |
| Toolchain on `PATH` (e.g. clang for `test_call_romaji_match.py`, which skips unless the version matches the blob's) | A test can run on one side and skip on the other | None yet; keep such code covered by tests that need no toolchain |
| Python / dependency versions (`>=` pins in `dev/requirements-dev.txt`) | Different Pillow / coverage behavior | None yet; CI prints its versions in "Verify Python" |

**Out of scope for unit tests** (integration / manual): full PNG pack, CIA rebuild via makerom, per-screen Azahar verify. `deploy_*` splices are covered offline with `tests/fake_img.py` (tiny PACK/DARC/BCLIM blobs); that is not a substitute for looking at the screen.

#### 15.6.1 Coverage ratchet — 100% line and branch (2026-10-31)

`dev/check_coverage.py` + `tests/snapshots/coverage_floor.json`: line **and** branch coverage of `src/` and `tools/` (omit vendored `tools/nlpp-tools/*`). Every file is at 100%, so the floor file holds only `_total` (99 = 100 minus `SLACK`). A file without a floor must stay at 100%: any new uncovered line or branch fails CI.

Measured with `python -m coverage run -m pytest tests/ -m "not local_data"` (same marker as GitHub Actions): **100.00%** (31 047 statements, 9 674 branches, 159 files). The `local_data` suite (vanilla dumps) still passes on its own.

How the last 9% was closed (2026-10-30 → 31):

| Area | How |
|------|-----|
| Mini-game cutters `tools/cut_minigame_*.py` | `opencv-python-headless` + `scipy` are in `dev/requirements-dev.txt`. `tests/test_cov_minigame_cutters.py` fakes the img.bin reader and l2mgtex (raw = PIL image), uses the committed mockups, writes masters to `tmp_path`. |
| ARM caves (`patch_input_*`, password, lyt, message speed, CESA, SpotPass, chunk walk, camera / Eng Patch info) | A zero bytearray the size of code.bin with only the checked sites filled. Vanilla body SHA-256 checks are monkeypatched to the synthetic bytes. SpotPass skip: flip one byte at every address constant and check each predicate rejects it. |
| `pack_images` ProcessPool | An in-process executor stand-in, so the status queue, drain thread and result loop run under coverage. |
| `exact_zlib` / deploy copies of it | A fake zopfli whose length follows the gap salt; a body that decodes to the wrong data uses an Adler-32 collision (`00 02 00` vs `01 00 01`). |
| Platform branches (`os.name`, `sys.platform`, `ctypes.windll`) | Faked in both directions, so Windows and Ubuntu runs cover the same lines. |

Production changes made only where a branch could not be reached. Each was checked to keep behavior:

- **Invariants of the code builders** (fixed ARM blob lengths, cave-end limits on constant code) are `assert`s, not `if …: raise ValueError`: `patch_spotpass_embed`, `patch_chunk_walk_guard`, `patch_commu_settings_header`, `patch_profile_birthday`, `patch_message_speed`, `patch_cesa`. Nothing runs Python with `-O`, so they still fire. Checks on **input bytes** (unexpected site, occupied cave) stay `ValueError` / `SystemExit` and have tests.
- **Provably dead checks removed**: re-checking `len(out) == exact_len` after building exactly that length (exact_zlib and the 12 deploy copies); `if take:` around a slice assignment that is a no-op at 0; "nonzero byte" skips inside loops over all-zero gap runs; `best[0] > slot` after a loop that returns on any fit (`deploy_mydata_en`, `deploy_msel_options_en`, `deploy_profile_en`); `encode_imm12`'s rotate-back compare (identical on 278k values incl. all 4096 encodable ones); header / entry checks after writing only `blob[cmp_off:]`.
- `exact_zlib.pad_closed_zlib_stream` keeps every verification, folded into one `ok` expression. Fuzzed against the old version: identical on 24 000 cases.
- `scan_nl_spotpass_zip`: progress intervals are `CD_PROGRESS_EVERY` / `LOCAL_PROGRESS_EVERY` (same values) so tests can lower them.
- `patch_cesa.patch_img_bin_tex`: the "package 90 did not change" check could never fire (pkg 90's `FileWindow` was already read to the end, so `da == b""`). It is removed, not fixed: making it live would fail an in-place re-run with the same TEX.

Remaining risk: the ratchet has only been run on Windows here. CI is Ubuntu; platform branches are faked both ways, but a Linux-only miss would show as "new files must be at 100%". Fix it with a test, not a floor (a floor on a file at 100% locally fails the Windows run).

**Hang under coverage (do not rediscover).** `patch_cia.cmd_patch(..., include_gemini_nene=True)` sets `NLPP_INCLUDE_GEMINI_NENE=1` on `os.environ`. A later `monkeypatch.delenv` records that `1` as the original and **restores it at teardown**. Later `inject_scripts` then walks the real Gemini `a*`/`k*` tree and `dialog_wrap`s every file with the coverage tracer — looks like a freeze at ~90% of the suite (`test_script_inject_layeredfs`). Record the env as unset **before** `cmd_patch` (`monkeypatch.delenv` at the start of the test), then `os.environ.pop` after the assert. `NLPP_PLAIN_LOG=1` on `RunTimer` tests so a TTY does not pin `sys.stdout` for the rest of the process.

Raise floors the CI-equivalent way: `python dev/ci_local.py --update-floors` (or an in-tree `coverage run` with `-m "not local_data"` then `python dev/check_coverage.py --update` only when you know dumps did not inflate the numbers).

### 15.7 Title hub loop — prefetch abort PC 0 (2026-09-18)

NX-accurate Azahar (and a real 3DS) abort when the title hub **loops back to itself** (Main Menu rebuild / copyright Parts rebind). Older Azahar executed the bytes at address 0 anyway (`ExceptionRaised(NoExecuteFault)` text: “Azahar used to run the bytes anyway”).

| Dump field | Value | Meaning |
|------------|-------|---------|
| Process | `nlpp` `00040000000F4E00` | Guest, not host Qt |
| Exception | prefetch abort, **Permission - Page**, `NoExecuteFault` | Instruction fetch from NX / page 0 |
| PC | `0x00000000` | `BLX` to a null fn pointer |
| LR | `0x00645A2C` | Next insn after `BLX r3` (VA = file + `0x100000`) |
| r3 | `0` | Vtable slot `+0x2C` was 0 |
| r4 | `4` | Intrusive list node for a **null pane** (`object+4`) |
| r12 | `0x5F736F50` (`Pos_`) | Search name was `Pos_Copyright_*` / `Pos_Tit02_*` |

**Call site (file / Ghidra base 0):** `Pane_FindPaneByName` loop @ `0x005459D8` … `0x00545A48`.

```
LDR r1, [r4, #-4]     ; vtable
LDR r3, [r1, #0x2C]   ; virtual Find/Compare
MOV r1, r7            ; name (Pos_…)
BLX r3                ; @ 0x00545A28  → PC=0 when r3=0
```

**How `r4` becomes 4:** `Pane_AttachToParent` @ `0x00545550` takes parent in `r0`, child in `r1`. `IntrusiveDList_InsertFront` uses node `child+4`. A **null child** inserts node address `4` into the parent’s child list. The next recursive `FindPaneByName` (`r2=1`) walks that poison and `BLX`s through page 0.

Likely constructor failure: extra `pic1` **`Pic_EngPatch`** in `Pts_Copyright` (pkg **5261**, `deploy_title_engpatch_en.py`) — new material/tex index 1 on a Parts instance under `Pos_Copyright_*`. Vanilla Pts has only `Pic_Copyright`. First hub show can work; **rebind on loop-back** hits the poison. This is **not** the old `.rodata` name-input pad (that dump was PC `0x007E6A78`).

**Fix (code.bin, last `.text` RX page — ships in `release/name_input_code.bin`):** `src/patch_lyt_null_pane.py`, applied from `tools/deploy_name_input_en.py` (stack step **1b**). Does **not** replace the name-input call-site parent guard @ `0x001FA790`.

| Cave | File | Role |
|------|------|------|
| Shared pad `+0x28` (`0x0068F828`, 0x18) | Hook `0x00545550` | Skip attach if child (`r1`) or parent (`r0`) is 0 — stops writing node `4` |
| Shared pad `+0xA0` (`0x0068F8A0`, 0x20) | Hook `0x00545A28` (`BLX r3`) | If node is 0/4 → not-found; if vtable slot is 0 → next sibling; else `BLX r3` |

`+0xA0` was reserved for banned `candmode_reset` — **this** is the shipped occupant now. Tests: `tests/test_name_input_caves.py` (`test_lyt_null_pane_caves_assemble_and_hook_vanilla`). Rebuild from vanilla `code.bin.bak` after moving caves, then Drop CIA / LayeredFS `exefs/code.bin`.

**Verified 2026-09-18:** instance A title → menu → title loop **no longer prefetch-aborts** with this `name_input_code.bin`. Guard skips a failed Eng pic attach; it does not by itself prove `Pic_EngPatch` always constructs (badge visibility is still the Pts/BCLIM path in §15.1).

---

## 16. SpotPass (BOSS NsData / とわのウォッチャー)

### 16.1 What this is (and is not)

| Item | Detail |
|------|--------|
| Feature | SpotPass / いつの間に通信 — boot-time BOSS NsData check |
| **Not** | In-game **Communication** menu (Girlfriend Comm / Business Card / Wireless Battle = StreetPass / local wireless) |
| Title | `00040000000F4E00` |
| Boss extdata ID | **`0x321`** (`extdata/00000000/00000321/boss/`) |
| NsDataId | **`1`** |
| Datatype | `0x10001` |
| Payload version | `0x500` |
| On-disk name | `info.dat` (game string + Azahar/Citra boss scan) |
| Archived content | 「とわのウォッチャー」第28号 |
| Dump credit | **Cetaceaqua** (provided the SpotPass archive) |

Vendored sources: EngPatcher `tools/spotpass/` (`info.dat`, `info.dat.boss`, `info.dat.boss.decrypted`). Builder: `tools/build_spotpass_inject.py` (default mode **`real3ds`**). These paths are tracked in git (see `.gitignore` exceptions) so a **GitHub clone can rebuild injects** with `python tools/build_spotpass_inject.py` after the SpotPass commit lands — no separate download.

The English CIA does not need these files: Watcher #28 is embedded in `code.bin` (**§16.7–§16.8**). `src/patch_cia.py` builds `out/spotpass_real3ds/` after a patch only with `--keep-work`; a normal run cleans `out/` instead. Flags: `--skip-spotpass`, `--spotpass-mode {real3ds,azahar,azahar_exact}`, `--spotpass-install-azahar`.

### 16.2 How the inject file is made (shareable summary)

For title `00040000000F4E00`, the archived payload is a raw NsData blob (`tools/spotpass/info.dat`, **2324** bytes). The game does not use that file alone on disk — BOSS expects it as extdata:

`extdata/00000000/00000321/boss/info.dat`

**What we do to the file:** we do **not** change the payload contents. We prepend a **0x34-byte Boss header** (program ID, datatype `0x10001`, size, NsDataId `1`, version `0x500`) in front of the original 2324 bytes → **2376** bytes total for hardware / exact mode.

**On Azahar**, stock HLE has two issues:

1. The game tries to `ReadNsData` with a huge buffer (`0x7D004`) while the real payload is small — so we **zero-pad** the file to that size for the emulator (`--azahar`), or use an Azahar build that allows short reads (`--azahar-exact`).
2. `GetNsDataNewFlag` always returns `0`, so the boot prompt never treats the data as new — that needs a small Azahar fix/patch so the flag returns `1` when NsDataId `1` exists.

**On a real 3DS**, use the **exact** (unpadded) header+payload file, and put it **only** under `…/00000321/boss/` (create `boss` on PC/GodMode9 if FBI does not show it). Do **not** paste it into normal Extra Data / `user/` or you will break additional data.

### 16.3 How we accomplished the Azahar inject (RE detail)

1. **Located the payload** in Cetaceaqua’s archived CDN dump:
   - `info.dat.boss` — encrypted BOSS container (`boss` magic)
   - `info.dat.boss.decrypted` — cleartext container (headers + UTF-16 notification)
   - `info.dat` — NsData body, **2324** bytes (`0x914`)
2. **Parsed** the payload content header (program ID + size + NsDataId + version) from the decrypted container.
3. **Built** a Citra/Azahar `BossHeader` (**0x34** bytes = 0x18 extdata prefix + 0x1C payload content header fields, big-endian) + payload, matching Azahar `OnlineService::BossHeader`.
4. **Installed** under Azahar SDMC:

   `%AppData%\Azahar\sdmc\Nintendo 3DS\…\extdata\00000000\00000321\boss\info.dat`

5. **Hit two stock Azahar HLE bugs** (game path is correct; emulator stubs are not):

| Bug | Symptom | Workaround / fix |
|-----|---------|------------------|
| `ReadNsData` rejects short reads when the title asks for buffer **`0x7D004`** but payload is `0x914` | Log: `Invalid request to read 0x7D004 … payload length is 0x914` | Pad header+file to `0x7D004` (`--azahar`), **or** patch Azahar `online_service.cpp` to clamp/short-read like real BOSS |
| `GetNsDataNewFlag` always returns module default **`0`** | Boot dialog **“No SpotPass data found.”**; no `ReadNsData` | Return **`1`** when NsDataId exists under boss extdata (source map in `boss.cpp`), **or** binary-patch the stub so the IPC reply flag is `1` |

6. With both addressed (padded inject + flag returning `1`), cold boot proceeds past the “not found” gate and can `ReadNsData`.

**Ghidra / game anchors (image base 0):** `info.dat` consumers around `FUN_00608cac` / `FUN_00609ef4`; `SpotPass_TryReadNsData` @ `00609c98`; ReadNsData wrappers `FUN_0051eb8c` / IPC `FUN_0051f238`. CDN task strings include `PTASK01` / `PTASK02` and `https://npdl.cdn.nintendowifi.net/p01/nsa/QwyHOPV4LsvQ2I3U/`.

### 16.4 Implement in Azahar

```bash
cd NewLovePlusPlusEngPatcher
python tools/build_spotpass_inject.py --azahar
# exact size if your Azahar has the short-read clamp:
python tools/build_spotpass_inject.py --azahar-exact
```

- `--azahar` writes `out/spotpass_azahar/` and syncs live SDMC (unless `--no-install-azahar`).
- Relaunch Azahar after replacing `info.dat` (cold-boot NLPP to re-check SpotPass).
- Confirm the **running** `azahar.exe` is the one with the `GetNsDataNewFlag` fix (Programs install vs Documents build vs Desktop Localization Studio Fork are different binaries).
- Expect log: `GetNsDataNewFlag` with `ns_data_new_flag=0x01`, then `ReadNsData` success — not the ERROR dialog alone.

Upstream-style source fixes (for a proper rebuild):

- `core/hle/service/boss/online_service.cpp` — clamp `ReadNsData` length to remaining payload.
- `core/hle/service/boss/boss.cpp` / `boss.h` — per-NsDataId new-flag map; if uncached and entry exists → return `1`.

### 16.5 Implement on real hardware (CFW)

Nintendo’s SpotPass CDN will not re-serve this archive. Inject cleartext boss extdata (same approach as community Puzzle Swap BOSS pastes).

```bash
python tools/build_spotpass_inject.py
# → out/spotpass_real3ds/info.dat          (flat)
# → out/spotpass_real3ds/00000321/boss/info.dat
# → out/spotpass_real3ds/README.txt
```

Exact size only: **2376** bytes (`0x34 + 0x914`). **Never** use the Azahar HLE-padded ~512 KiB blob on a console.

1. Luma CFW; NLPP installed / run once so extdata `00000321` exists.
2. Enable SpotPass in the game’s **network / communication settings** if present (again: not the StreetPass Communication submenu).
3. Put `info.dat` **only** under `…/00000321/boss/` (create `boss` via PC or GodMode9 — FBI often has no SpotPass browse path). Leave `user/` alone.
4. Fully close the title, cold-boot, watch for the SpotPass apply prompt.

SD layout (ID0/ID1 are console-specific):

`Nintendo 3DS/<ID0>/<ID1>/extdata/00000000/00000321/boss/info.dat`

**Caveat:** Real BOSS also tracks “new” / arrived state in sysmodule DBs. Azahar invents entries by scanning boss files; hardware may still report “not found” if NsDataId `1` is not marked new. If paste alone fails, next steps are BOSS DB / proper container install paths (Luma unsigned BOSS), not re-padding the file. Pasting into Ext Save Data **without** `/boss` can corrupt **additional data** (追加データ) and show a “not compatible / not from this game card” style error.

### 16.6 File / size cheat sheet

| Artifact | Bytes | Notes |
|----------|------:|-------|
| `tools/spotpass/info.dat` | 2324 | Raw NsData payload (Cetaceaqua) |
| `tools/spotpass/info.dat.boss` | 9414 | Encrypted CDN container |
| `tools/spotpass/info.dat.boss.decrypted` | 9414 | Header source for builder |
| `out/spotpass_real3ds/info.dat` | 2376 | Hardware / exact |
| `out/spotpass_azahar/info.dat` | ~512056 | Stock Azahar HLE pad |

### 16.7 Skip “No SpotPass data found.” without BOSS (2026-09-20)

Boot nag is **not** Enoshima. The string is TRB STRI **4808**, pack **`0x1901`** slots **`0x1e6` / `0x1e7`**. Overlay translation is blanked (`" "` in `translations.json`) so leftover `0x2b61` call sites cannot print it. TitleUI ctor pane stays msgid **`0x2b61`** (STRI **4808**, blanked). Title init state 8 creates layout 49 (title attract) and skips the apply-done wait; hiding `+0x90` first, skipping that create, or stubbing `FUN_00443cd8` at the function itself left a blank boot. Overlay states 1–5 stay, including state 1 show `bl FUN_00443cd8` (`+0x90` cafe overlay). `FUN_0014ed0c` is the main-menu Name Card operator and the save/boot DATA apply. State 1 `+0x85==0` still `beq 0x14EEC8`, which fades in the card panes and the pack `0x9d00` slot `0xc` help (“You can create your Name Card…”). Retargeting that `beq` to `0x150658` left Name Card as an empty folder (**§12.4.6**). The `mov` at `0x14EFE8` goes to state 2 (right-hand bars) instead of state 22, so the DATA apply chain stays idle. Overlay 24–31 / 41–42 idle-stay at `0x150658`. Parent helpers were thought to open the same chrome from Communication Settings: `FUN_0014b890` `beq 0x14B988` MultiWin (state 2), `FUN_0014e648` `beq 0x14E808` pack `0x9d01` slot 4 DrawText (state 8), and state 3 `blne FUN_00255a18` idx `0x16`. All three are vanilla again. The two MultiWin binds are the Name Card bars. `FUN_0014e648` (only caller `0x14FF40`) is Profile Card → Edit Message: the slot 4 window is its notice popup (`MenuCComPopupUISequence`, `0x207b74`), and its OK resumes the input kit (`0x2566b4`) and sets `+0x810` so editing starts. Skipped, Edit Message showed an empty keyboard grid (pager 0/0) with dead Back/OK (2026-11-27). **Communication Settings DATA** is `CommunicationOptionUIOperator` `FUN_0010ef5c`, not `FUN_0014ed0c`. State 3 pack `0xd201` DrawText r1=#2 (ERROR chrome, blanked body) is skipped. Overlay show/wait helpers stay vanilla. TitleUI state 2 no longer stays on `FUN_0026c9ac==0`. Ghidra: `FUN_0059a010` is a **heap-arena stats** fill, not DrawText. `FUN_000ea254` and its neighbours were taken for a boot SpotPass screen here. They are the `Introduction` class and are vanilla again (**§16.7.2**). Tick `+0x46 = 4` is a separate idle flag.

`src/patch_spotpass_skip.py` NOPs `bl FUN_004b17b0` (`0x2b61`) and `bl FUN_004b119c` (`0x1e7` / `0x2b61`) at the sites outside `Introduction`, skips TitleUIOperator’s `+0x8c` fail flag and pack `0xd201` DrawText (`“Failed to apply SpotPass data.”`), NOPs the `FUN_00443cd8` call at `0x000E0EAC` (the helper itself stays vanilla), turns TitleUIOperator apply states 6/7 / 0xA–0xC / 0xF into hide `+0x90` then `+0x5c=0` (state 1 still shows `+0x90`; title-init state 8 skips `FUN_00443e18` / `FUN_00196b7c`, releases the home-jump lock that state 1's show already took (`0x2C6CE0` drains `+0x10` and calls `FUN_0059a824` when overlay `+0x4c` is set; the `FUN_00443e18` poll that used to do this is skipped, and state 15 no longer runs), and runs `FUN_00195fa4`; `FUN_0014ed0c` DATA kick then idle-stays so state 41 pack `0x9d01` slot `0x10` DrawText never runs), turns the type-2 `beq` @ `0x0011021C` into `b`, still NOPs leftover `bl FUN_0059a010` in NetDlTaskManager, retargets the NetDl state-0 jump table (`0x00709708` → `0x00709734`), and changes the imm to `#0` so a missing CDN stays idle. Ships in `deploy_name_input_en.py` / `release/name_input_code.bin` **and** `--deploy-azahar`. **Verified 2026-09-22 Azahar A:** cafe title attract returns; applying/no-data may flash once from leftover TitleUI, then in-game reset stays clean. State 1 still shows `+0x90`. That show takes the home-jump lock (`0x008ab420+0xc`) and the paired sleep count (`+0x10`) and sets overlay `+0x4c`. Vanilla state 8 waited in `FUN_00443e18`, which released both; state 15's `FUN_0059a824` @ `0x2C7188` released state 8's own extra increment. The wait is skipped and state 15 never runs. NOP'ing only `FUN_0059a7c4` @ `0x2C6540` left the show's lock held, so a HOME press was cancelled and the system drew the crossed-out icon. State 8 now branches to `0x2C6CE0`, which drains `+0x10` and decrements `+0xc` when `+0x4c` is set, and the following `bl FUN_0059a938` is a NOP so the sleep count is not taken again. That release covers the title overlay. The crossed icon stayed on every screen until **§16.8.1**. Watcher / city / meal tables are applied by **§16.8** (embedded NsData), not by this skip. Enoshima is already on-cart (script `t146`) and uses extra data `00000f4e`, not boss `00000321`.

**Do not un-stub `FUN_006092C8`** (`patch_spotpass_embed`) without moving two caves. It is the only live caller of `FUN_00608CAC` (the other, `0x0060936C`, has no callers), whose dead body (`0x608CAC`–`0x608EC4`) holds the My Camera Restore Default confirm (`src/patch_camera_defaults_reset.py`) and the Main Menu Eng Patch badge tap (`src/patch_title_engpatch_info.py`). Both refuse to apply unless the entry is `mov r0,#1; bx lr`. The same goes for `CecCheckEula` (`patch_eula_agreed`), whose body holds the rest of the badge tap.

#### 16.7.1 Delete Save Data softlock (2026-10-14)

**Cause: §16.8's "WEB Watcher" sites were in the SaveErase scene.** `0x5A564..0x5C1A8` is the SaveErase scene (scene table entry `0x2E` at `0x00690200` → factory `0x5AB58`, vtable `0x80502C`; Data Management → Delete Save Data). Nothing in the room creates it. Its message-0x17 handler `0x5B61C` maps menu item 9 (`0x5B6DC`) to "save slot picked" (`+0x64 = slot`, state `0xD` delete confirm) and item 10 (`0x5B724`) to back. The embed patch branched both to the epilogue as "Watcher pills", so picking a save did nothing. The scene stayed in state 7, `+0x64 = -1`, and the DataDelete UI waited forever for message 2/3. This reproduced on Azahar A as well as hardware. All seven sites in that range (`0x5B0F0`, `0x5B544`, `0x5B570`, `0x5B6DC`, `0x5B724`, `0x5BC58`, `0x5BC70`) are vanilla again.

**Also fixed: title exit leaked the save manager.** Any button on the title (states 18–31, `0x2C6748`) goes to state 10. Vanilla 10 → 11 → 12 → 15 is the title exit, and state 15 destroys the BuiltIn SaveLoad Manager that state 3 created (`+0x84`, owned when `+0x8d`; global `0x8BFAFC`) at `0x2C712C`. With those states on the §16.7 stub, that manager outlived the title, and Data Management (`0x00055494`) built a second one. The stub now calls `0x2C6CB8` (the dead state-7 body). It clears `+0x84`/`+0x8d` and tail-calls the node destroy `0x00016030` when the title owns the manager, as state 15 did.

#### 16.7.2 Introduction and read-together freezes (2026-12-29)

**Cause: two scenes were patched as if they were boot SpotPass UI.** They pass the numbers `0x1e5`–`0x1e7` and `0x2b61`, which match the “No SpotPass data” message slots. Here they are scene ids: `FUN_002626e8` picks a resource by id, date and hour, and read-together uses `0x1e3` / `0x1e4` / `0x1e5` for the three girls.

| Scene | Range | What the old patch did |
|-------|-------|------------------------|
| `Introduction` (introducing a friend or relative to the girlfriend) | `0xE9000`–`0xEFB08` | Skipped building the menu (state 0), stubbed `FUN_000ea964` (fills the people list), and made all eight `FUN_0062fa8c` waits take the “still busy” exit. Any wait with an overlay at `+0xd0` hung for good. |
| Read a book together, `FUN_004b2574` | `0x4B2634` | For the third girl, sent the `0x1e5` case to the epilogue with state `+0x47` still 0, so the sequence never started. Only the evening/night path (or `FUN_00633340` = 0) reaches it. |

Every site in both scenes is vanilla again. `restored_sites()` in `src/patch_spotpass_skip.py` lists them with the old bytes. A `code.bin` that still has the old bytes is restored, unless the two caves are in `FUN_000ea964`; then the patch asks for a rebuild from vanilla. The caves moved to `FUN_00608CAC`.

**Checked** by running the state functions in unicorn with the helpers reporting “done”: Introduction modes 7, 8, 9 and 12, and read-together for all three girls by day and by night. Vanilla and the fixed build advance in the same number of frames; the old build stuck for 300. Neither scene has been played through in the game yet.

### 16.8 Bake Watcher #28 without a BOSS inject (2026-09-20)

CIA install cannot write `extdata/00000321/boss/`. LayeredFS cannot overlay it. `src/patch_spotpass_embed.py` impersonates the two BOSS results so the stock apply path runs on the vendored payload:

| Piece | Address | Patch |
|-------|---------|-------|
| Payload | `0x006FBB08` `.rodata` (file; VA `0x007FBB08`) | `tools/spotpass/info.dat` (2324 B). Data only — NX on hardware. |
| GetNsDataNewFlag | `FUN_00609ab0` @ `0x00609AB0` | Always **1** so tick can enter apply after §16.7 hides the nag. |
| Confirm | `0x00609750` | `mov r0,#1` (do not wait on tick `+0x48`). `bl FUN_0059a7c4` @ `0x00609764` and `bl FUN_0059a824` @ `0x0060978C` are NOP so the forced re-entry cannot hold `0x008ab420+0xc` (**§16.8.1**). |
| ReadNsData | BLs @ `0x00609FD8` / `0x0060A018` | `bl` memcpy into dest `r1`, or store payload VA at wrapper `+0x48` when dest is 0. Do **not** write wrapper `+0x200`. |
| Watcher magazine | `0x006092C8` / `0x00609164` / `0x00609600` / `0x006093F4` / `0x006090B0` | `mov r0,#1; bx lr`. **Not** `FUN_005fe9d8` (has-rows must poll). MagList state 6 polls until rows bind; keep layout `+0x7c`. (The forced command **9** at `0x0010441C` is vanilla again since 2026-10-18: that “MagList” is the Communication Settings StreetPass handler, and command 9 is the “agree to the latest terms of use” error. See `src/patch_eula_agreed.py`.) Parent skips MagList-equal gate and after MagList goes **0x17** (dismiss), not Watcher. NOP MagList pump / has-rows / bind `+0x45/+0x46` and parent state 0 so `FUN_005fe5d0` inits. Watcher extra `bne` restored. WEB **とわのウォッチャー** is Myroom layout **0xC** (`FUN_0005b49c` @ `0x0005B49C`), not TownGuide MagOp layout `0x31`. **Correction (2026-10-14, §16.7.1):** `0x5A564..0x5C1A8` is the SaveErase scene, not the room WEB. The `0x5B…`/`0x5AC04` edits below broke Delete Save Data and are vanilla again. Extra-data `FUN_004e7d34==0` or article `+0x70==0` set `+0x5e=9` (empty viewer → ERROR “No data.”). NOP the extra `beq` @ `0x0005B570`; `+0x70` miss and empty `FUN_00444cd8` count (`0x0005B600` / `0x0005BC74` / `0x0005AC04`) go hub state **7**. State 9 entry `0x0005BA44` `b 0x5ba20`. Watcher pill buttons 9 and 10 (`0x0005B6DC`, `0x0005B724`) branch to the click epilogue, so neither builds the empty viewer. `0x0005B574` also goes to hub state 7. Empty count @ `0x0005BC70` dismisses the page. `FUN_0005b49c` stays vanilla. Myroom 0x84 ERROR `0x0004FC20`/`0x0004FC58` and leftover pack `0x9d01` slot 8 `0x0014E110` are NOP. MagOp: extra-missing left Watcher `0x31` empty (pack `0xB200`). State 0 goes **5** (no layout), extra cmp `mov r0,#1`, parent after Watcher **0xC** MagList (cart `Mag_Tit`). `FUN_0014eb9c` returns `(extra & ~bit0x20 & has-rows) ^ 1` and binds pack `0x9d01` when extra is **missing** (slot `0x60`) or extra+no bit+no rows (slot `0xf`). Stub the entry `mov r0,#0; bx lr` @ `0x0014EB9C`. Caller leftover `+0xb4 != -1` still opened the 0x84 ERROR window; `0x0014E16C` `beq` → `b 0x14e2a4`. Inner `bl FUN_005fe9d8` stays vanilla. |
| Merge | `FUN_006088c8` | **`mov r0,#1; bx lr`** — do not parse. Skip-ac:u still let WaitSync set `+0x250=1` with a bad handle; next tick `bl FUN_004e19b0` @ `0x00608984` smashed (`LR` `0x00708988`, `PC` garbage). `0x0010441C` stays vanilla (forcing command **9** there broke StreetPass ON); Watcher extra-data `bne` @ `0x0010472C` NOP. |
| DATA kick | `0x0014F018` | After `FUN_0059a788`, mark type-`0xf` job idle (`+0=0`, `+1=0`, `+4=0`). `+1=1` opened state 24 (layout `0xCA` blank ERROR). |

Title ticks stay in state 0 until a save is loaded, so §16.7 still suppresses “No SpotPass data found.” Enoshima is unchanged.

Does **not** require `out/spotpass_real3ds/` or Azahar SDMC inject. Those remain optional for a real BOSS-shaped file.

#### 16.8.1 Crossed HOME icon for the whole session (2026-10-10)

A HOME press asks APT to jump to the system menu. While the home-jump refcount at `0x008ab420+0xc` is above 0, the pump rejects that jump and the system draws the HOME icon with a cross. Vanilla `code.bin` returns to the menu. The English patch kept the cross up on the title screen and on every screen after it.

The title overlay show in state 1 increments that refcount. §16.7 state 8 releases the hold at `0x2C6CE0` when overlay `+0x4c` is set. A CIA with only that release still showed the cross everywhere. The count that stayed up belongs to the SpotPass tick `FUN_006096d8`.

`src/patch_spotpass_embed.py` forces confirm `+0x48` with `mov r0,#1` at `0x00609750`, so state 1 enters apply without waiting on a BOSS latch. Vanilla state 1 then calls `FUN_0059a7c4` at `0x00609764` (increment) and stores state 2. State 2 calls `FUN_0059a824` at `0x0060978C` (decrement) only after `FUN_006094c0` returns non-zero, clears `+0x48`, and stores state 1. The forced `mov` ignores the cleared byte, so the next tick increments again. When apply never returns non-zero, the first increment stays. Boot skip already hides the apply UI, so this tick must not hold HOME.

Both calls are `nop` (`00f020e3`). The decrement stays paired with the increment: a live decrement would drop a count another overlay still holds. The destructor's own increment at `0x006097E8` and decrement at `0x0060987C` still run. The title release at `0x2C6CE0` stays. `is_patched` rejects a binary that puts either call back, and `apply_patch` writes both `nop`s again. Hardware confirmed HOME returns for the whole session after the code-only CIA with this pair NOP'd.

### 16.9 In-room Watcher ERROR card is the Town Guide book (2026-09-24)

The bottom-screen **ERROR / sentence / OK** box on the in-room とわのウォッチャー tap is **not** `FUN_0005b49c`, message id 80, the layout-29 store at `0x000F3ED8`, or the menu mapper at `0x00100DA0`. Those were patched in turn and the card stayed. (**Correction, 2026-12-30:** “message id 80” and “message id 3” were never messages. `FUN_0030BE90` maps special-day types to calendar event ids for the event condition check `FUN_0030628C`. The leftover edits at `0x30C008` and `0x30C198` gave two special days the wrong date test; both are vanilla again.) §16.8’s “Myroom layout 0xC, not TownGuide” line is that other operator. This tap is the tick at **`0x003E67C8`** (vtable word at file `0x00722EB0`).

`FUN_00195fa4` both links a one-line message record and returns a packed layout id. The sentence is pack **`0x1901`**, slot = table A[`layout`] + `mode` (halfwords at file `0x006C6F5C`). Slot **356** is STRI **3346** `データがありません。` Table A base **355** is layout **29**, so mode **1** is the only pair that prints that sentence. State 6 (`0x003E6DB8`) does exactly that when `[this+0x88]==0`:

```
ldrb r0, [r4, #0x88]
cmp  r0, #0
moveq r1, #0x1d    @ 0x003E6DC0 layout 29
moveq r2, #1       @ mode 1
beq  dialog        @ 0x003E6DC8 → bl FUN_00195fa4
```

**Dialog call (2026-10-19).** `FUN_00195fa4(*0x8bfa7c, layout, mode, buttons, style, p1, p2, dedupe, p3, alt)`: `r3` is the button set (1 = OK, 2 = Yes/No) and the first stack word the window style, which picks the header `C_Com_Win01_t0{style}` in SysPopup **5259**: 1 COMMUNICATION, 2 INFORMATION (wallpaper confirm `0x2ded38`), 3 ERROR, 4 WARNING, 5 EVENT, 6 TODO, 7 HELP, 8 BONUS!, 9 TUTORIAL. `p1`–`p3` are `%s` strings (0 = empty), `alt` non-zero switches to the second table (`0x6c6fc8`, pack `0xb2xx`). It returns a handle, or 0 when nothing was queued. `FUN_00196ff8(_, handle)` returns 1 = Yes, 2 = No (also for handle 0), anything else = still open; `FUN_00196f88` returns whether it has closed. The sentence slot has no bounds besides the INDX count, so a new sentence can be appended to pack `0x1901` sub 1 (501 slots; last layout 53 starts at 498): see `append_confirm_message` in `src/patch_camera_defaults_reset.py` (My Camera Restore Default).

Rewriting `r1` to layout `0x31` inside that call changed the sentence (SpotPass opt-in) and left the ERROR skin. The function cannot draw magazine rows. Returning 0 from it bounces to the selection. Returning a packed id with no record blanks the bottom screen. State 6’s OK tail (`0x003E6E80`, state `0xB`) is the same menu loop.

The book is state 3 (`0x003E6908`). A blob whose first byte is 0 used to `moveq r0,#6; beq 0x3e6d90` and come back as this card. The success tail at **`0x003E6D28`** registers that buffer and `bl 0x4dcf30`, which constructs **`TownGuideUIOperator`** and links it on `this+0x60`, then state 4. `src/patch_spotpass_embed.py` retargets the empty `beq` at **`0x003E6948`** from `0x3e6d90` to **`0x3e6d28`**, and retargets state 6’s empty `beq` at **`0x003E6DC8`** to state 3 so the card is never built. Setting state 4 without that `bl` is the blank screen (the selection is already gone and no window was linked).

**Verified 2026-09-24 Azahar A:** the tap opens the Towano Watcher book (page 01/02, New Open, SPOT / AREA). Back and the page arrow respond. The speech bubble and **もどる** are still Japanese art. STRI 3346 stays **No data.** — the “Towano Watcher #28” body was only a probe.

This restores **access to the magazine viewer**. The cart spread that used to open here is issue 2 (pages 01/02, New Open). **§16.11** replaces that with issue 28’s holy-site corner: the lake paragraph on the right page, 「湖」 in the SPOT text slot, and 奥十羽野駅 in the AREA text slot. `FUN_006088c8` stays a stub. Both names are a cave draw into `Tex_Name` / `Tex_Place`, not a merge fill.

### 16.10 What else SpotPass delivers on this title (2026-09-24)

Besides the magazine, this title’s SpotPass blob is the shared city update. The upload string (TRB, rendered in `translations.json`) says Konami reviews player uploads and sends them back through SpotPass as **city voices** (街の声), **city changes** (街の変化), and the magazine. City voices are other players’ map comments. City changes are the aggregate: which spots are busy, which shops open or close, and the meal rankings. §16.8 applies Watcher, city, and meal tables from the same `info.dat`. The boot line “Received the latest NEW Love Plus+ info via SpotPass” is the apply prompt for that blob.

The real-place trips are **not** in that delivery. **Nikko / Kinugawa**, **Hakone**, and **Atami** ship on the cart and open from the save clock and relationship progress (Nikko earliest in May, Hakone about two months in). **Enoshima** was the 2012 game’s SpotPass day trip (added with ver 1.2). On this title it is already on-cart (script `t146`) and uses extra data `00000f4e`, not boss `00000321`. NEW Love Plus+ also removed the 2012 “download distribution data” menu, so the three heroine SpotPass packs from that game (Manaka / Rinko / Nene) are not applied here.

Public archive (No-Intro / Internet Archive `3ds-boss-data`), task id from the CDN URL in §16.3:

| Archive | Task ID | Size | Role |
|---------|---------|------|------|
| New Love Plus + (Japan) | `QwyHOPV4LsvQ2I3U` | 16 MB | This title’s whole SpotPass set. Vendored issue 28 is one file inside it. |
| New Love Plus (Japan) | `NiAJFnn4fyAAiggq` | 1.4 TB | 2012 game. CDN mirror of player uploads plus whatever magazine file was still on the server. Parts `.000`–`.006` walked in **§16.12**. One magazine file, dated 2014-03-17. Not one console’s save. |
| New Love Plus – Nene / Rinko / Aika | `yMkh08f1lW0DafIi` / `XT7XAO9p7C9Rfvvx` / `BDgoKPBE6iIm6GvU` | 11 MB each | 2012 heroine tasks. Not this title’s magazine list. |

Delivery of とわのウォッチャー started 2012-02-22. The official site on 2012-04-04 listed issue 6 as the current number. Issues were weekly. The server replaced the downloadable issue, and a missed week was not backfilled. Transcripts exist for issues 1–3 only ([NEWラブプラス wiki](https://w.atwiki.jp/newloveplus2ch/pages/126.html)). The book does not store a stack. `ReadNsData` loads one payload, NsDataId **1**, and the next week replaces that slot. The copy already on the console stays readable until that happens. The page arrows walk the filled corners of that issue (the mask at `[magazine+0x8c]`, §16.11), not earlier issues. Both public archives still hold one magazine file: the 2012 server’s remaining file (2014-03-17, §16.12) and the ++ file that labels itself 第28号. Issue 28 is that file’s label, not a proven last issue.

### 16.11 Issue 28 holy-site page, right side only (2026-09-25)

The book §16.9 opens is seven cart spreads (pages 01–14) in TownGuide package **5265**. Banners change per corner. The lined body is one shared LA4 sheet, `timg/Mag_Page01.bclim` (320×248, fmt 2). The left page draws that same sheet flipped, which is why the cart ships it blank. SpotPass did not paint glyphs into it. Merge `FUN_006088c8` is still the §16.8 stub. Un-stubbing it crashed (`bl FUN_004e19b0` @ `0x00608984` after a bad ac:u WaitSync).

Issue 28’s cleartext body is six city comments, one lake paragraph, and one heated-pool paragraph. The city comments belong on the map (街の声), not as extra magazine pages (§16.13). The lake sentence is the pink 「恋愛の聖地」NEW誕生 corner (`Mag_Tit03`). The pool sentence is FEVER 今週の人気デートスポット (`Mag_Tit05`). Both corners used `Mag_Page01`. That sheet stays off the page. Holy Site and FEVER each draw their own sentence into `Tex_Info_01` (§16.11.3). A weekly file supplied the place strings, and the game drew them into one-sided text panes (`Tex_Name_00` / `Tex_Place_00`, 120×12, under `Anm_Rot` on `Lyt_Spot_O01`). Merge never fills those buffers. Both names below are a cave draw into those panes.

The page walker at `0x004DA658` loads the article mask from `[r4,#0x8c]` and counts bits 0–6. `FUN_00631348` @ `0x00631348` returns the bit index of the Nth set bit. The caller at `0x004DA710` (`cmp r1,#7`, then a jump table; file = VA − `0x100000`):

| Bit | Page type | Title index | Banner |
|-----|-----------|-------------|--------|
| 0 | `0xA` | 0 | `Mag_Tit02` New Open |
| 1 | `0xB` | 1 | `Mag_Tit03` 恋愛の聖地 (lake). Mask value **2**. English banner (“Love Sanctuary” NEW Is Born!) is all on `Mag_Tit03_Pnl`; `Mag_Tit03_Logo` is blank. |
| 2 | `0xC` | 2 | `Mag_Tit04` START |
| 3 | `0xD` | 3 | `Mag_Tit05` FEVER (pool). English banner is all on `Mag_Tit05_Pnl`; `Mag_Tit05_Logo` is blank. |
| 4 | `0xE` | 4 | `Mag_Tit06` PICK UP |
| 5 | `0xF` / `0x10` | ≥5 | `Mag_Tit07` (clamped) |
| 6 | survey | | `Mag_Tit08` |

The title binder at `0x00247018` uses index `r4`. When `r4<5`, the Mag_Tit number is `r4+2` (`add r0, r7, #2` at `0x00247088`). `cmp r0,#0xe` at `0x004DC788` and `0x004DC874` is the page-type case for type `0xE` (Tit06), not a 14-page count. Do not patch those immediates.

`src/patch_spotpass_embed.py` forces both mask loads to bits 1 and 3 (`0x0A`). Holy Site is the first page and FEVER is the second. Empty corners stay clear. The default “all sections” getter `mov r0,#0x3f; bx lr` at `0x004D5A00` stays vanilla. Both sites ship in the name-input `code.bin` rebuild:

| Site | Vanilla | Patch |
|------|---------|-------|
| `0x004DA664` `ldr r2,[r4,#0x8c]` | `8c2094e5` | `mov r2,#0x0A` `0a20a0e3` |
| `0x00631354` `ldr ip,[r0,#0x8c]` | `8cc090e5` | `mov ip,#0x0A` `0ac0a0e3` |

`tools/deploy_watcher_issue28_en.py` rebuilds 5265 from vanilla after `pack_images`, so it first packs every `TownGuide.check` master itself. It then paints the lake paragraph onto `Mag_Page01` and splices package 5265 at the same offset. The sheet is drawn in screen space (248 wide by 320 tall) with the UI font at size 13, then rotated 270° so the lines read upright under the banner. Each of the eight lines is centered in the gap above one rule (§16.11.1). The SPOT name is not on that sheet. One spread is two layouts:

| Page | Layout | What stays |
|------|--------|------------|
| Right | `Lyt_Spot_U01` / `Pts_Page_U01a` | Banner `Pic_Tit_*`, rules `Pic_Line01`–`08`. Sheet `Pic_Page01_04` / parts `Pic_Page01_00` stay size-zero; Holy Site draws the lines into `Tex_Info_01` (§16.11.3). |
| Left | `Lyt_Spot_O01` / `Pts_Page_O01a` | Photo, 緊急速報, SPOT, AREA. Sheet panes hidden. |

Hiding only the extra flipped panes (`Pic_Page01_03` / `_05`, parts `Pic_Page01_01`) left the backwards paragraph. The copy on the photo is the left layout’s own sheet (`Pic_Page01_04` and parts `Pic_Page01_00`), the same texture the right page shows. Narrowing that pane clipped both copies together. `Mag_Page_Efe01` is opaque RGB565 (gold); painting the paragraph there covered the banner. `Mag_Spot_Line01`–`06` are 16×16 fmt 7, stretched across the rules, so they cannot hold the paragraph. The left sheet is hidden by clearing the visible bit, alpha, and size on `Lyt_Spot_O01` `Pic_Page01_02`–`05` and `Pts_Page_O01a` `Pic_Page01_00` / `_01`. Shadow parts no longer name `Mag_Page01.bclim` (same-length rename to `Mag_Page02.bclim`).

SPOT is a short place name and AREA is the station (issues 1–3: 海水浴場 / 臨海駅, then 噴水公園 / 新とわの駅). Issue 28’s lake record (`02 02 01 91` then the paragraph at `info.dat` offset 1415) names only 「湖」. The station is the game’s own 奥十羽野駅: the map area 奥十羽野, and the Love Plus grouping that puts 十羽野湖 under 奥十羽野駅周辺. `info.dat` has no station field on this record.

The layout’s texture list names the green set (`Mag_Obj_Spot01`). After load, the page swaps in a color set from the name table at file `0x00738CD8` (five groups: Area / Line / Mark / Spot, plus the matching Deco). The holy-site corner uses set 02, the pink badge `Mag_Obj_Spot02`. Painting only `Spot01` never appeared. Putting a name on `Pic_Line01` did not work: the game rebinds the line to `Mag_Spot_Line02` (16×16, stretched). Painting 奥十羽野駅 into the AREA badge’s unused 128-wide pixel buffer showed the five characters, and they were soft. Painting 「湖」 into the right 24 pixels of a widened `Pic_Spot` (72×32 grown to 108×32) put the character on the row, and the RGBA4444 scale made it soft. Size 22 was larger than the station name; size 12 was smaller and blurrier. Both badges stay the vanilla 72×32 graphics. 「湖」 is the game font in `Tex_Name`, the same size as the station.

Both names are the game font. `Tex_Name` (pane index 0, 120×12) is the SPOT row. `Tex_Place` (pane index 1, 120×12) is the AREA row. The name refresh at `0x004DCA94` draws when `[magazine+0x5c]!=0`. Page index 0 uses the inline record at `this+0x90`. SPOT would be the bytes at `record+4`; AREA would be the bytes at `record+0x84`. Merge never writes them. `0x004DCBC0` calls `0x002469D8` (index 0, `Tex_Name`) and `0x004DCBCC` calls `0x002469CC` (index 1, `Tex_Place`). Both tail-call `0x00199C20`, which MakeStrs `r2` and DrawTextToPanes the pointer at `widget+0x74+index*4`. A null pane returns without drawing.

The binder at `0x00246838` is what stores those pane pointers. It treats `[widget+4]` as a boolean and searches layout group 0 when that pointer is null, so with merge stubbed the lookup misses and both panes stay null. Merge stays the stub. The binder stays uncalled: its first call, `0x00225B58`, rebinds the whole widget. The hook replaces the three instructions at `0x004DCBCC` with a branch to a cave at `0x0014EBC8`, in the dead body of the ret0 gate, after the vanilla has-rows BL at `0x0014EBC4` and before that function’s `pop` at `0x0014ECF8`. `r8` is still the spot widget. If `[r8+0x74]` or `[r8+0x78]` is null, the cave sets `[r8+0x70]=0`, looks the layout up with key `[r8+8]` in group 1 and then group 0 (`0x005C6E84`), finds `Pos_Spot_O01` (`0x005EBA00`), and stores `Tex_Name` then `Tex_Place` (`0x00199B98`). That store increments `+0x70`, so the first store lands on index 0 and the second on index 1. It then draws the UTF-8 literal 「湖」 through `0x002469D8` and 奥十羽野駅 through `0x002469CC`. The vanilla SPOT call at `0x004DCBC0` still runs first; with the pane null it returns, and once the cave has bound the pane the following draw replaces whatever that call wrote.

The paragraph is hooked from `rebuild_bake_img.py` immediately before `deploy_cesa_en.py`. The name draw ships in the name-input `code.bin` rebuild with the rest of `patch_spotpass_embed.py`. Exact-zlib; slot length stays 424287.

#### 16.11.1 Ruled-paragraph recipe (issues 1–27)

Issue 28 is the measured page. Issues 1–27 use this same right-page sheet and these same eight rules, so a later chapter changes the strings and keeps these coordinates.

`Pic_Line01`–`08` sit under `Anm_Rot` at `(0, −128)` on `Lyt_Spot_U01`. Local Y starts at 8 and steps by −16. Each pane is 184×16 and they tile, so the pink rules are 16px apart. After the book’s quarter turn, screen Y of rule `i` is `143 + i*16`. A font’s own line height is about 26px and walks the glyphs across the rules. The pitch has to be 16.

For each source line `i`, at most eight:

- UI font, size 13, ink `(40, 40, 40)`.
- Center the glyph ink in the gap above that rule. The gap center is `rule_y − 8`. With the font bbox `(left, top, right, bottom)`, `draw_y = gap_center − (bottom − top) / 2 − top`.
- Left edge `x = 58`, off the spine. A 14-character line at size 13 is about 182px wide and still fits the 248-wide page.
- Draw into the 248×320 screen image, `ROTATE_270`, and composite onto `Mag_Page01`. The left page stays the hidden copy of that sheet.

The SPOT name stays the `Tex_Name` cave string 「湖」. The AREA station stays the `Tex_Place` cave string. Neither is painted on `Mag_Page01` or on the badges.

**Verified 2026-09-26 Azahar A:** holy-site spread only, before the section list. The left page keeps the photo, 緊急速報, the vanilla pink SPOT badge, 「湖」 in the game font on that row, and the vanilla AREA badge with 奥十羽野駅 in the same font on the pink rule. No backwards paragraph. The painted right-page sheet was later taken off the draw list; the eight lines now come from `Tex_Info_01` (§16.11.3).

#### 16.11.2 Magazine list: dead ends (2026-09-26)

The in-room tap still opens the holy-site spread. These attempts to put a magazine list up first were tried on Azahar A and put back. Do not repeat them. The name cave and the book-only `beq` at `0x003E6948` stay. The live page mask is bits 1 and 3 (`0x0A`) in the table above, not `mov #2` and not `mov #0x3f`.

| Attempt | Result |
|---------|--------|
| Two synthetic records (ニューオープン, 恋愛の聖地) in the in-room parser | State 3 (`0x003E6908`) always falls through to the TownGuide constructor at `0x003E6D28`. The titles are copied into the publish buffer. They are not a menu. 「恋愛の聖地」 was then DrawText'd onto the first rule, over the paragraph. |
| Magazine operator `0x001064F4` in the book slot, `+0x5e = 0xC` | White screen. vtable`+0x10` (`0x001040D8`) reads a null SpotPass session. |
| Same operator, `+0x10` stubbed to `mov r0,#1; bx lr` | COMMUNICATION dialog: StreetPass registration sentence, いいえ / はい. `FUN_00195fa4` layout 7 mode 1. Then `bl FUN_004fd248` at `0x00104418` fatals (`0xD8E007F7`, ADR `0x005FD264`). |
| That `bl` NOP'd so command 9 runs (`0x00104454` → `FUN_005fe780`) | Same dialog, then undefined instruction. `*0x008BFAEC` is null. The pump adds `#0x910` (`R0 = 0x910`) and jumps a null vtable. `PC = 0`, `LR = 0x006FE7A4`. |
| Book tail redirected into state 6's `FUN_00195fa4` (layout 7) | ERROR card, same StreetPass sentence, one OK button. Layout index only changes the sentence. |
| Room opener `0x003E6574` calls WebUIOperator `0x0014A31C` | `PC = 0`, `LR = 0x0024977C`. WebUI state 0 calls parent vtable`+0x58`. The room's slot is 0. |
| That `blx` NOP'd (`0x00149778`) | Classroom on both screens. WebUI state 1 returns without drawing. Its parent is WebSequence (`0x003B03BC` / LoveplusModeHome), not the room. |
| Book tick held in state 2 (`0x004DBA58`, `mov r0,#3` → `#2`) | Classroom on both screens. State 1's layouts are not shown. State 2 returns while its animation slot is empty. The spread is built from state 3 on. |
| Factory `0x00249C2C` (2656-byte worker) stored at `*0x008BFAEC`, magazine hosted, `+0x10` stubbed, fatal `bl` NOP'd | StreetPass registration, then undefined instruction. `R8` is the worker. State 6 calls `FUN_005fe718`, which calls `FUN_004f9974` on `worker+0x4c` and jumps vtable`+0x24`. That slot is 0. `PC = 0`, `LR = 0x005F99B4`, `R2 = 0xB`. |
| Same operator left in state 0, worker stored, `+0x10` stubbed, fatal `bl` kept | Classroom on both screens. State 0 (`0x001057E0`) returns before it allocates anything while `*0x008BFA50` `+0x50` / `+0x58` / `+0x59` are not the ready set. The stubbed draw paints nothing. |
| Those three returns NOP'd | SpotPass tutorial (“Download game info”, then the City Viewer / DATA sentence), then undefined instruction after OK. State 10 (`0x00105CB4`) calls vtable`+0x5c` on `[this+0x60]`. That child is still null because `+0x10` is the function that builds it (`0x004525F4`, id `0x37`) and the stub returns first. `PC = 0`, `LR = 0x00205CB8`, `R0 = 0`. The City Viewer sentence is not the missing object. |
| Same path, but the tap also calls `0x0044D370` slot 2 and `0x004525F4` id `0x37` | Same crash, same registers. Slot 2 of `*0x008A6558` is empty at the tap, so `+0x60` stays 0. |
| That attach moved to after OK, and a null slot returns instead of `blx` | Tutorial, then a blank screen. State 11 (`0x00105CC0`) returns while `+0xdc` and `+0xdd` stay 0. The draw (`vtable+0x10`) is still stubbed, so nothing is painted once the tutorial window closes. |
| Draw restored (caves moved out of `vtable+0x10`) | Classroom is replaced by the dotted 2D backdrop. After the download tutorial the white page stays empty. `+0xdc` never gets set: the list child (id `0x37`) is only created from UI-root slot 2, and that slot is empty, so state 11 (`0x00105CC0`) idles. |
| After the tutorial, set `+0xdc` and enter MagList at inner state 6 (skip the StreetPass dialog, stay instead of dismissing) | Same empty page. State 6 polls the worker and does not paint titles onto this shell. |
| Mask `mov #0x3f` at `0x004DA664` / `0x00631354` | The page arrow walks the six banners. That is the book pager, not a menu. The lined paragraph stays the lake text on every page. |

Not launched, for a measured reason:

- SaveErase (`0x0005C120`) is the object whose tick opens Myroom layout `0xC`. Its only caller allocates `0xA8`; the room opener allocates `0x90`. State `0xB` is another `FUN_00195fa4` call. State `0xD` with no article is the empty viewer; pills 9 and 10 (`0x0005B6DC`, `0x0005B724`) were already skipped because drawing on `+0x60` cleared the room.
- WebSequence as the tap target waits in state 0 until `+0x64` and `+0x78` are both set. The constructor stores 0 in both.
- `FUN_005fe5d0` does not allocate the worker. It stores `+0x46` on an object that must already exist at `*0x008BFAEC`. Magazine parent state 0 calls it, so entering that state while the global is null writes through 0.

The cart row list is command 9 on that worker, after the window exists. The window without the worker is the StreetPass sentence above. The factory object is not enough either: command 9 can return, and `FUN_005fe718` still jumps the empty method at `worker+0x4c`.

#### 16.11.3 Section names in `Tex_Info_01` (2026-09-26)

**Verified Azahar A.** The right-page info pane `Tex_Info_01` (`Pts_Spot_U01`, 180×128) is null while merge is stubbed. The refresh at `0x004DCBD8` would DrawText `record+0x104` into index 0 on the right widget (`r6`) through `0x0024700C`. `src/patch_spotpass_embed.py` `apply_info_menu` binds `Pos_Spot_U01` / `Tex_Info_01` from the dead body at `0x006093FC` (the state-6 entry at `0x006093F4` stays `mov r0,#1; bx lr`) and draws the corners that have a sentence. The string is data at `0x006E6A38`, one 128-byte slot per banner index. Empty slots stay zero and the arrow never selects them. The first draw uses the Holy Site slot. Pointing the string at slot 0 clears the page, because that slot is the empty corner. Those names first drew on top of the lake lines, and the 恋愛の聖地 banner still opened, because the mask was still bit 1. The two title-binder tail calls (`0x004DB6C8`, `0x004DB730`) are now `bx lr`, so the book does not swap the banner every frame. Clearing the picture’s visible flag, or writing its size after load, does not take it off the screen. `Pic_Page01_04` (`Lyt_Spot_U01`) and `Pic_Page01_00` (`Pts_Page_U01a`) are size-zero in the bclyt, so the painted `Mag_Page01` is not on the draw list. The lake pixels stay in that texture. Holy Site (index 1) points the info string at the eight-line lake sentence at `0x006E6F42`. FEVER (index 3) points it at the heated-pool sentence packed right after that. DrawText puts the chosen sentence in `Tex_Info_01`. Any other open row keeps the empty string. A two-name list (Holy Site / FEVER), letter A, and returning to that list with the page arrows were confirmed on Azahar A, 2026-09-27, then replaced. The book opens on the Holy Site article. The front and back arrows are the vanilla page step at `0x004DCCA8` (`bl 0x004DA658`). The page number is the ordinal of the set mask bit, so Holy Site is 01/02 and FEVER is 03/04. A step that returns −1 takes the vanilla consume at `0x004DCCB4` (`beq 0x004DCCE0`) and does not enter the old list cave. Turning the page swaps the banner, the sentence, and the left-page names. FEVER's lines are the heated-pool paragraph from `info.dat`. That record names the facility and no station, and the left layout has one photo. FEVER redraws the spot line as 温水プール and clears the station line. The photo stays. もどる leaves the book. New Open, START, PICK UP, and Photo Contest are not pages you can turn to.

The first successful turn then crashed: undefined instruction, `PC = 0`, `LR = 0x0070969C` (the `pop` after the place-name draw). The name pad at `0x001FC308` was drawing on every steady frame. The turn clears `[magazine+0x5c]` before that poll, and the widget method is still null. The pad now returns unless `+0x5c` is still set, which is the content refresh. That turn was confirmed on Azahar A, 2026-09-27.

The back arrow is hidden on the first page and the forward arrow is hidden on the last page. The name refresh and the other book update each probe `0x004DA658` with `r1 = -1` and `r1 = +1`. A result of −1 used to hide that arrow (`0x00225FDC` previous, `0x00225F58` next) and skip the call when the direction was open, so a hidden arrow stayed hidden after the turn. Forcing `mov r1,#1` on those hides kept both arrows up, which is what a one-page book needed so the latches still fired. Each probe now always calls the helper: `moveq r1,#0` when it returns −1, `movne r1,#1` otherwise. Holy Site has no back arrow. FEVER has no forward arrow. Turning back shows the arrow that direction needs. Confirmed on Azahar A, 2026-09-27.

Issues 1–3 did not show a corner that had no article. The [NEWラブプラス wiki](https://w.atwiki.jp/newloveplus2ch/pages/126.html) marks issue 1 pages 5, 6, 7, 8, 9, and 11 as なし, and issues 2 and 3 simply omit the corners they do not have. New Open is only in issue 2. START is only in issue 1. The game stores that choice as the page mask at `[magazine+0x8c]` and the page arrows only stop on set bits. Issue 28's file has a sentence for Holy Site (banner index 1) and FEVER (banner index 3).

### 16.12 NEW Love Plus archive, parts `.000`–`.006` (2026-09-27)

The local-header walk covers this zip. It is **1,603,977** stored files in seven slices. One magazine payload appears, and only in `.000` and `.001`: `info.dat` size **400,453**, unix **1395051340** (2014-03-17 10:15:40 UTC). `info.dat.boss` is **401,115** bytes, **1,596** region copies (1,004 in `.000`, 592 in `.001`). Every other file is `ITASK01` city date data, almost all `dateeditNNNNN.boss` at **946,292** bytes. `.006` adds six timestamped copies of three of those files (`dateedit10184` on 2012-02-20 04:10:00 UTC, `dateedit10452` on 2012-03-22 09:10:00 UTC, `dateedit10768` on 2012-04-06 07:30:00 UTC, two hashes each). The copies written into the scan report are the same 946,292-byte boss payload. There is no second `info.dat` and no older weekly Towano Watcher issue. One copy is saved at `tools/spotpass/nl2012/info.dat.boss` (401,115 bytes, CRC `0888bc7c`), taken from `TT/it/PTASK01/info.dat.boss` in `.000`. `CZ/en` in `.000` and `CN/en` in `.001` are the same CRC. `tools/spotpass/nl2012/filelist.txt` is the 86-byte `MS/ko/PTASK01` catalog. This is the encrypted BOSS container. The ++ issue 28 file stays `tools/spotpass/info.dat.boss` (9,414 bytes).

`tools/spotpass/nl2012/info.dat.boss.decrypted` is that same container with the payload decrypted from offset `0x28` (the first 40 bytes match the encrypted file). The content header at `0x15A` is program id `0004000000032100` (NEW Love Plus, 2012), datatype `0x10001`, size **400,453**, NsDataId **1**, version `0x215`. A 288-byte trailer follows the payload. The cleartext is this one weekly issue. This week’s holy site is the indoor pool (室内プール), with a short invitation to spend time there with a girlfriend. A fountain-park paragraph describes 噴水公園 near 新とわの駅 (cherry blossoms in spring, ginkgo in autumn). Short city comments sit with those blocks (an event request, Italian food, まったりんこ). A notice says the 20 past gold-award works from the Towano citizen photo contest are included, and that they show up from the main menu under Camera → Photo Contest. Those are 20 JPEGs of about 20 KB each. Each has a caption and a player name. The first is 「海の見える坂道」 by `chya_bow`. Later captions include 年賀状, 母の日, 天の川ダブルデート, and 紅葉乱舞. The ++ issue 28 payload is the other file: title `00040000000F4E00`, **2,324** bytes, and no photos.

`.000`–`.003` came from the Internet Archive directory [3ds-boss-data-2](https://archive.org/download/3ds-boss-data-2). That listing shows `.000`–`.003` at 232.8G each (250,000,000,000-byte slices; the page prints GiB). `.005` and `.006` are on [3ds-boss-data-3](https://archive.org/download/3ds-boss-data-3) ([`.005`](https://archive.org/download/3ds-boss-data-3/NiAJFnn4fyAAiggq.zip.005), [`.006`](https://archive.org/download/3ds-boss-data-3/NiAJFnn4fyAAiggq.zip.006)). Local copies were under `D:\Archive\Downloads\`. `.000` was **250,000,000,001** bytes: the 250 GB slice plus the one extra leading byte Archive.org added so the piece would upload. `.001`–`.005` are **250,000,000,000** bytes and have no extra byte. `.006` is the tail, **11,285,786,186** bytes. `tools/scan_nl_spotpass_zip.py --walk-local` follows each stored local header. A `boss` payload’s length is the big-endian u32 at offset 8. `filelist.txt` / `tasksheet.xml` end at a 24-byte Zip64 data descriptor (`PK\x07\x08`, crc32, then two u64 sizes). After the last local file in `.006` the next bytes are the central directory (`PK\x01\x02` at logical `0x29807E83A`). The Zip64 end-of-central-directory and the end record are at the end of that file.

`.000` held **267,273** files (**249,973,289,312** payload bytes) and stopped on `US/en/ITASK01/dateedit10971.boss` at logical `0x3A352082EF`. That `dateedit` is 946,292 bytes; 573,713 of them are in `.000`, and `.001` begins with the remaining 372,579 bytes plus the 24-byte descriptor (`--skip-first 372603`). `.001` then held **266,183** files (**249,972,712,412** payload bytes) and stopped on `DE/fr/ITASK01/dateedit10917.boss` at logical `0x3A3516BE6D`, 841,240 bytes short of the end of the piece. `.002` is another **250,000,000,000**-byte slice. It begins with the remaining 105,052 bytes of that `dateedit` plus the 24-byte descriptor (`--skip-first 105076`), then **264,684** files (**249,973,375,476** payload bytes), and stops on `MS/ru/ITASK01/dateedit10128.boss` at logical `0x3A351EC311`, 583,291 bytes short of the end. `.003` begins with the rest of that file: the first real header is `MO/ru/ITASK01/dateedit10692.boss` at file offset `0x58A11` (`--skip-first 363025`). That walk read **264,697** files (**249,973,655,456** payload bytes) and stopped on `KW/pt/ITASK01/dateedit10268.boss` at logical `0x3A35230D8D`, 44,130 bytes short of the end of the piece. `.004` is another **250,000,000,000**-byte slice. It begins with the remaining 902,162 bytes of that `dateedit` plus the 24-byte descriptor (`--skip-first 902186`; sizes 946,292 / 946,292, then `PK\x03\x04`), then **264,677** files (**249,972,745,778** payload bytes), and stops on `EC/nl/ITASK01/dateedit10683.boss` at logical `0x3A351524D5`, 416,513 bytes short of the end. `.005` is another **250,000,000,000**-byte slice from [3ds-boss-data-3](https://archive.org/download/3ds-boss-data-3/NiAJFnn4fyAAiggq.zip.005). It begins with the remaining 529,779 bytes of that `dateedit` plus the 24-byte descriptor (`--skip-first 529803`; sizes 946,292 / 946,292, then `PK\x03\x04`), then **264,667** files (**249,973,506,668** payload bytes), and stops on `EC/it/ITASK01/dateedit10345.boss` at logical `0x3A3520BD77`, 28,926 bytes short of the end. `.006` begins with the remaining 917,366 bytes of that `dateedit` plus the 24-byte descriptor (`--skip-first 917390`; sizes 946,292 / 946,292, then `PK\x03\x04`), then **11,796** files (**11,139,433,226** payload bytes), and stops on the central directory.

| Part | `ITASK01` | `PTASK01` |
|------|-----------|-----------|
| `.000` | 264,235 entries. 263,725 are `dateeditNNNNN.boss`. Each `filelist.txt` is 37,054 bytes and lists 1000 numbered `dateedit` names. | 3,038 entries. `filelist.txt` is 86 bytes and names one file: `info.dat`, size **400,453**, unix **1395051340** (2014-03-17 10:15:40 UTC). `info.dat.boss` is **401,115** bytes, **1,004** region copies. |
| `.001` | 264,433 entries. 263,899 more `dateedit` files. File lists are the same 1,000 numbered names. | 1,750 entries. **592** `info.dat.boss` copies, still **401,115** bytes. 582 catalog rows, every one size 400,453 and the same timestamp. |
| `.002` | 264,684 entries, the whole piece. 264,150 are `dateedit`. 279 `filelist.txt`, 255 `tasksheet.xml` (same 1,000 numbered names). | None. No `info.dat`. |
| `.003` | 264,697 entries, the whole piece. 264,151 are `dateedit`. 285 `tasksheet.xml`, 261 `filelist.txt` (same 1,000 numbered names). | None. No `info.dat`. |
| `.004` | 264,677 entries, the whole piece. 264,150 are `dateedit`. 265 `tasksheet.xml`, 262 `filelist.txt` (same 1,000 numbered names). | None. No `info.dat`. |
| `.005` | 264,667 entries, the whole piece. 264,151 are `dateedit`. 259 `tasksheet.xml`, 257 `filelist.txt` (same 1,000 numbered names). | None. No `info.dat`. |
| `.006` | 11,796 entries, the tail. 11,765 are numbered `dateedit`. 17 `filelist.txt`, 8 `tasksheet.xml`, plus the six timestamped copies above. | None. No `info.dat`. |

Name totals: `.000` is `dateedit` 263,725, `filelist.txt` 1,273, `tasksheet.xml` 1,271, `info.dat` 1,004. `.001` is `dateedit` 263,899, `tasksheet.xml` 849, `filelist.txt` 843, `info.dat` 592. `.002` is `dateedit` 264,150, `filelist.txt` 279, `tasksheet.xml` 255. `.003` is `dateedit` 264,151, `tasksheet.xml` 285, `filelist.txt` 261. `.004` is `dateedit` 264,150, `tasksheet.xml` 265, `filelist.txt` 262. `.005` is `dateedit` 264,151, `tasksheet.xml` 259, `filelist.txt` 257. `.006` is `dateedit` 11,765, `filelist.txt` 17, `tasksheet.xml` 8, plus six timestamped `dateedit` names. `.000` and `.001` repeat the same magazine payload per region. `.002`–`.006` are only city date edits.

### 16.13 Issue 28 city comments in the map bubble (2026-09-27)

The six lines are the voice records in `tools/spotpass/info.dat`, offset `0x29A`, stride `0x7C`. Each record is signed とわの市の人々. The comment starts at record+24. The place id is the big-endian u16 at `rec[-4:-2]`: **1, 2, 3, 4, 6, 28**.

| Place | Comment |
|-------|---------|
| 1 | ラ一メン最高です～よね～ (`一` is U+4E00) |
| 2 | 最近，面白い映画は見ましたかぁ？ |
| 3 | 古本屋の女店主は名探偵らしい。 |
| 4 | ショッピング最高！！！ |
| 6 | ぴょんぴょこビ－ム・・・なんて (fullwidth `－`) |
| 28 | カメラを新調したいなぁ |

Merge `FUN_006088c8` stays `mov r0,#1; bx lr`. The stock game never walks this payload; every `info.dat` use ends in a BOSS call. The strings are copied from the file into the bubble the street viewer already draws.

That bubble is the one that says **People of Towano** and a one-liner. The speaker is TRB pack `0xB100` slot `0x41` (“People of Towano City”). The stock body the player photographed is pack `0xB105` slot 8: きゃー、出てきたこっち見てー！ (“Eek, it came out, look over here!”). The Ramen Shop card (“Don't miss the owner's famous noodles…”) is the shop TRB blurb. The floating tags “New Towano” and “Ramen Shop” are place names. A hook on `ShopUIOperator`’s description fill (`bl 0x005CB9C0` at `0x00259878`, text at record+`0xc8`) wrote into that blurb and the card did not change. `apply_map_comments` puts that `bl` back to `0x005CB9C0` if it finds the hook.

The filler is `0x003D6ED8` (reached from `0x004917F8` through the thunk at `0x0048FA18`). It calls `FUN_005c0e7c` twice per bubble:

| Site | What it writes |
|------|----------------|
| `0x003D7064` and `0x003D70BC` | Body. Pack and slot come from the halfword table. Dest is `record+0x21`, maxlen `0x41`. |
| The call after each of those | Speaker. Fixed pack `0xB100`, slot `0x41`, maxlen `0x21`, dest is the start of the record. |

`r4` is the bubble index, 0..9. `r5` is the record. The original `r1` (saved as `fp`) is an area index below 7. The cart’s 234 comment records (8 bytes each, file `0x006D36E8`) pick a line with area-bit tests and a month/flag switch on byte 1. They do not store place ids 1, 2, 3, 4, 6, or 28, so the replacement is not keyed off the focused building.

The cave sits in the dead merge body at `0x00608930` (the entry stub never reaches it). It is `0x4C` bytes and stops before the ac:u site at `0x006089EC`. Both body `bl`s branch there. The cave calls `FUN_005c0e7c`, then if the pack is `0xB105` it copies one file line over `record+0x21`. Bubble index modulo 6 selects the line: slots 0..5 are the six places in the table order, and slots 6..9 repeat the first four. The copy is `0x0001026C`, which stores the NUL when the `0x41` buffer still has room. The table and the UTF-8 live at `0x006E7194`, after the article sentences and before `0x006E731C`. Each entry is `<HHI` place, pad, string VA.

`apply_patch` calls `apply_map_comments` on the already-patched return and after the payload write. `tools/deploy_name_input_en.py` calls it after `apply_info_menu`, including when the embed is already applied, so a name-input rebuild still installs the bubble. The magazine mask stays `0x0A`.

**Verified Azahar A, 2026-09-27:** street viewer, bubble “People of Towano” / ショッピング最高！！！. The Ramen Shop card still shows the noodles sentence.

---

## 17. Profile name-input (gojūon romaji + direct insert) — 2026-08-31

Screen: Profile → First Name. Gojūon grid shows Hepburn; tap inserts romaji into the name field. Kanji candidate list is suppressed. Text entry opens on the grid (`Lyt_Prf_Win_ML`) in ABC mode, not handwriting (`Lyt_Prf_Win_Write`); the pencil/grid tab and the Kanji / Kana 1 / Kana 2 / S. Kana buttons are removed (`patch_input_force_ml.py`, **§17.9**).

**Outcome:** scrap the candidate-list caves (C3/C4/B_Place @ `0x006FC000` etc.) — ship nullguards + romaji DrawCell cave + one NOP so mode-0 uses the ABC insert path.

### 17.1 Verified working LayeredFS stack

**Isolation (how name-input was proven):** Azahar **a/b** + **vanilla** `img.bin` / `code.bin.bak` — **not** bake alone. Full EN TRB maps gojūon `あ→A` and blanks those cells.

```bash
.\ab_test\make.ps1 deploy-a      # post-bake stack: bake img.bin + name_input_code.bin + overlay TRBs + .dbin2
.\ab_test\make.ps1 launch-a
```

`deploy-a` used to install name-input + name-kanji TRB on a vanilla `img.bin` (how the stack was first isolated). It now copies the finished `release/` files and stops if a bake is missing.

**Combine with gold bake UI** (EN chrome + working Profile keyboard):

```bash
.\ab_test\make.ps1 combine-a     # instance A
.\ab_test\make.ps1 combine       # roaming AppData
# or: python tools/deploy_bleeding_edge_name_input.py --refresh-artifacts
```

(`deploy_bleeding_edge_name_input.py` is the historical script name.)

Writes: `bake_img.bin` + `name_input_code.bin` + **name-kanji** TRB (not full EN TRB). Drop-bat already injects `release/name_input_code.bin`; bake rebuild uses name-kanji TRB via `rebuild_bake_img.py`.

a/b guide: **`ab_test/README.md`**.

| # | Patch | Script | Role |
|---|-------|--------|------|
| 1 | Pane attach null parent | `src/patch_input_pane_registry_nullguard.py` | Skip `Pane_AttachToParent` @ `0x1fa790` when parent is 0 |
| 1b | Attach/FindPane null child | `src/patch_lyt_null_pane.py` | Title hub loop NX abort — skip attach if child/parent is 0; skip `FindPaneByName` `BLX r3` if node/`+0x2C` is 0 (**§15.7**) |
| 2 | SetDisplayMode +0x10 guard | `src/patch_input_candidate_nullguard.py` | Guard `0x1fbc08` / `0x1fbd24` |
| 3 | Fill-flag + mode clamp | `src/patch_input_candmode_fillflag_reset.py` | `+0x44=0`, clamp `+0x30` @ `0x1fa828` |
| 4 | Romaji DrawCell | `src/patch_input_romaji.py` | Hepburn labels **and** insert buffer; ABC fullwidth→ASCII (**§17.7**); cave `@0x0068F900` |
| 5 | Skip kanji list | `src/patch_input_kana_direct_insert.py` | NOP `@0x1fb070` — gojūon uses ABC insert path |
| 5b | Force ML grid | `src/patch_input_force_ml.py` | Kit open `0x255f40` → `Win_ML` in ABC; Kanji/Kana/S. Kana buttons and pencil tap ignored (**§17.9**) |
| 6 | Skip ASCII dakuten | `src/patch_input_skip_ascii_dakuten.py` | Hepburn taps skip ゛/っ combine |
| 7 | Raw strcat join | `src/patch_input_strcat_raw.py` | byte strcat; collapse KKE; 8-glyph cap |
| 7b | Called list romaji lookup | `src/patch_input_call_romaji.py` | Compiled romaji matcher in `FUN_00147b3c` / `FUN_00147e04` / `FUN_00148f44` (exact + fuzzy suggestions with reading IDs); no match leaves the list empty (**§17.8**) |
| 8 | Message Speed delays | `src/patch_message_speed.py` | Options 5/3/2/0 + TalkWindow 10/20/35/60 ms + voice/script cap (bake sidecar) |
| 9 | CesaLogo native size | `patch_cesa_logo_white_native_size` | skip 400×400 stub quad on `logo_white` |
| 9b | Nintendo thank flash | `patch_nintendo_logo_skip_thank_flash` | zero `0x0016EA8C` so the boot beat does not bind `logo_white` on both screens |
| 10 | SpotPass no-data skip | `src/patch_spotpass_skip.py` | NOP `FUN_004b17b0` 0x2b61 show + `FUN_004b119c` 0x1e7 pane outside `Introduction` + title states + leftover `FUN_0059a010` NOPs + NetDl jt0 + `moveq #4`→`#0` (**§16.7**) |
| 11 | SpotPass NsData embed | `src/patch_spotpass_embed.py` | Bake Watcher #28; spoof NewFlag/ReadNsData after save load; forced confirm does not take the home-jump lock (**§16.8**, **§16.8.1**) |
| 12 | ウリボー傘 grant | `src/patch_password_uribo.py` | `UriboKasa*` slots 33–35 → item ids 465/466/467; `cmp r4,#0x21` → `#0x24` so they are presents, not 内部 (**§22**) |

Umbrella rollback: `exefs/code.bin.bak_pre_name_input_en`. Optional mode-tab BCLIM: `tools/deploy_input_keyboard_en.py` (pkg **5190**).

**Live checklist:** first-boot Register Last name and Profile name edit open on the **grid** in **ABC** (not the CLEAR handwriting pad); only ABC, Symbols and Delete show in the button column; no pencil/grid tab, and tapping where the hidden buttons were does nothing. **Hiragana/Kata** show Hepburn romaji on the gojūon grid (not an empty checkerboard); tap → romaji in name field; **Kanji** tab has no candidate list (empty candidate chrome is OK — the gojūon keyboard itself must still show keys); ABC/Lower insert **ASCII** (not fullwidth `Ａ`); name length still ≤8 chars (Spot Name in Anywhere Date › photo info takes its vanilla 10: `patch_input_strcat_raw` caps at max(caller r3, 8), and r3 is each field's vanilla glyph limit, 4 on the Profile name fields); Called list shows the typed ASCII name (not leftover `づ`).

### 17.2 Hard ban: `candmode_reset` (`+0x24 = 0`)

The `+0x24 = 0` candidate-mode reset (once `src/patch_input_candmode_reset.py`) **must not be deployed.** Bisect (vanilla → add one patch at a time):

- pane nullguard → taps OK  
- \+ candidate nullguard → taps OK  
- \+ **candmode_reset** → **taps dead**  
- fillflag_reset **without** candmode_reset → taps OK  

`nameInputObj+0x24` selects keyboard vs candidate identification/lookup tables inside `NameInput_OnCellTap` / fill helpers. Vanilla often shows stale non-zero heap (e.g. `0xffffffa6`) and **still works**. Forcing `+0x24=0` on every redraw makes OnCellTap match the wrong pane-name table → silent no-op taps. Shared-pad `+0xA0` now holds the FindPane NX guard (**§15.7**), not this banned patch.

### 17.3 Architecture notes (verified)

**Addresses (file / Ghidra base 0; VA = file + `0x100000`):**

| Name | File |
|------|------|
| Pane warmup / create+attach loop | `0x1fa2d0` … (absorbed into bogus mega-fn `FUN_000f9ea8` in Ghidra — re-split later) |
| `Pane_AttachToParent` call (create path) | `0x1fa790` |
| `NameInput_RedrawKeyboard` | `0x1fa81c` |
| `NameInput_FillKeyboard_Kanji` | `0x1fa918` (tail before shared epilogue `0x1faa20`) |
| `NameInput_FillKeyboard_ABC` | `0x1fab9c` (mode 4; pack `0x7004`) |
| `NameInput_OnCellTap` | `0x1faee4` |
| `GetCharWidthCells` | `0x005c0748` (ASCII `< 0x80` → 1, else 2; used by `DrawTextToPane`) |
| `NameInput_SetDisplayMode` | `0x1fba38` |
| `NameInput_FillCandidates` | `0x1fb438` (tail `strb +0x44=1` @ `0x1fb724`) |
| `NameInput_FillGridFromResourceTable` | (fills all 60 from TRB when tick allows) |
| `NameInput_TickDeferredGridFill` | `0x1fb964` (vtable; if `+0x44!=0` && `+0x540==0` → FillGrid…) |
| `NameInput_DrawCell` | `0x1fc304` |
| `Delegate_BindByKey` | `0x005eba00` |
| `Pane_AttachToParent` | `0x00545550` |
| `Pane_FindPaneByName` | `0x005459d8` (`BLX r3` @ `0x00545a28`, VA `0x00645A2C` = LR of the title NX dump) |

**Parent for attach is not “uninitialized luck” alone:** `Delegate_BindByKey` writes an out-struct at `sp+0x38`; field at `+4` (`sp+0x3c`) is the parent passed to attach. Live vanilla/modded (when Bind succeeds): `sp+0x38` stable (e.g. `0x82ee38`), `sp+0x3c` = per-cell parent stepping by `0x250`.

**Candidate packs:** runtime pack table for candidates is `0x7008`–`0x7033` (not keyboard-label pack `0x7002`). Cell metadata at `nameInputObj + cellIdx*0x10 + 0x180` (string / flags / pack / slot).

**gdb_probe gotcha:** `break` with `max-hits N` **detaches on the last hit without `continue`**, aborting the function. Attaching mid pane-warmup (e.g. 5/60 attaches) leaves a half-built, unclickable grid until a clean re-entry. Prefer post-fill tail breaks (`0x1faa20`, `0x1fb724`) or read-only `gdb_probe.py read`. Tool: `tools/gdb_probe.py` (Azahar gdbstub port `24689`; never committed to this repo).

**LayeredFS:** “vanilla ROM” still loads `mods\00040000000F4E00\exefs\code.bin` if present under the **active** Azahar user dir — use a/b instances or rename that folder to test true vanilla. Prefer `NLPP_AZAHAR_USER_DIR` → `ab_test/azahar_instances/{a,b}/user` over roaming AppData while iterating.

**Live code caves (shipped stack only; file `< 0x00690000` = .text RX):**

| Pad | Contents |
|-----|----------|
| `@0x0068F800` | Shared nullguard / fillflag caves (do not collide offsets below) |
| `@0x0068F900` | Romaji DrawCell blob (Hepburn tables + code; strings still built on stack); strcat-raw then the Called typed-name fallback after it |
| `@0x1fb070` | Kana-direct = **single NOP** (no cave) |
| `@0x0068FEE4` | Talk-window space break (`patch_dialog_break.py`, 0x38). Owns to `0x0068FF1C` |
| `@0x0068FF1C` | Null checks from `patch_chunk_walk_guard.py`: title menu pane (0x0C), row clear gate (0x08), zero-fill (0x10). `0x0068FF40`–`0x0068FF50` is free. rc4 to rc5.6 kept them on zero words at `0xD4C90`, `0x5AEC0C`, `0x64790C` and `0x21D5B4`, which are 0.0 constants that live code loads. The Love Plus camera preview scaler reads `0xD4C90`, so the preview was a black square while the saved photo was fine; `cos()` reads `0x647910` and returned garbage below pi/4. Zeros after a return are not proof of padding: `test_no_patch_overwrites_a_constant_live_code_loads` checks every pc-relative load |
| `@0x0068FF50` | My Camera Restore Default softkey (`patch_camera_restore_default.py`, 0x58). `0x0068FFA8`–`0x0068FFCC` is free before the Communication Settings header |
| `@0x00608CAC` | My Camera Restore Default confirm + reset (`patch_camera_defaults_reset.py`, 0xF4, owns to `0x00608DA4`), in the dead body of `FUN_00608CAC` (caller stubbed by `patch_spotpass_embed`) |
| `@0x00608DA4` | Main Menu Eng Patch badge tap + press tracking (`patch_title_engpatch_info.py`, 0xFC), same dead body, owns to `0x00608EC4`; `0x00608EC4`–`0x00608EE8` is free |
| `@0x0063253C` | Eng Patch INFORMATION box open/poll, hub-enter clear, hub touch-down guard (`patch_title_engpatch_info.py`, 0xC0), dead body of `CecCheckEula` (entry stubbed by `patch_eula_agreed`) to `0x00632604` |
| `@0x0068FFD4` | Communication Settings header DrawText (`patch_commu_settings_header.py`, to the page end) |

Old pads `@0x006E6A38` / `@0x006FBB08` are **.rodata** (no-X). Azahar still runs them; a real 3DS prefetch-aborts (`Permission - Page`, PC `0x007E6A78` = old shared +0x40).

Shared map `@0x0068F800`:

| Offset | Patch |
|--------|--------|
| `+0x00` | TalkWindow delay cap (`patch_message_speed.py`, 0x28) — **§21** |
| `+0x28` | `patch_lyt_null_pane.py` attach null child/parent (0x18) — **§15.7** |
| `+0x40` / `+0x60` | candidate nullguard |
| `+0x90` | pane-registry nullguard |
| `+0xA0` | `patch_lyt_null_pane.py` FindPaneByName `BLX r3` guard (0x20) — **§15.7**. Slot was candmode_reset (banned); do not revive `+0x24=0` here |
| `+0xC0` | fillflag_reset (`+0x44` / `+0x30`) |

**Scrapped caves (do not revive):** `@0x006FC000` was reserved for B_Place / C4 candidate-list placers (`FillCandidates` hooks, wipe+place ≤6 cells, SHOW/`+0x540` gymnastics). That whole path was abandoned — we **skip the kanji list** with the NOP at `@0x1fb070` and insert romaji via the DrawCell cave instead. Leave `@0x006FC000` empty unless a new experiment documents a fresh carve.

### 17.4 TRB

`tools/deploy_name_kanji_trb.py` — keep single CJK **and** single hiragana/katakana as JP for name-input keys (Latin-only EN mappings blank this font). Romaji path does **not** require changing gojūon TRB slots (DrawCell rewrite).

### 17.5 Abandoned approaches (removed from tree 2026-08-31)

We tried custom candidate UI (B_Place SHOW `0x1E`, C3 `MList` stripes, C4 left-column placer @ `0x006FC000`) and various hide/redraw hacks. **Scrapped** — product path is romaji keyboard + direct insert (§17.1). Do not revive without a fresh bisect:

- B_Place SHOW slot `0x1E` / hometown slots 1/7
- C3 `MList` stripe img splice (shared UV with gojūon → hybrid chrome)
- C4 left-column kanji placer (`FillCandidates` cave @ `0x006FC000`)
- Hide empty panes via `pane+0xb7`; SetDisplayMode → RedrawKeyboard/FillCandidates
- `candmode_reset` (`+0x24=0`)

### 17.6 Next steps

1. Header cleanup — title can show stray kanji + reading (DrawText, not DrawCell).
2. Name length — 8-char pane budget vs multi-letter Hepburn syllables.
3. Optional EN mode-tab BCLIM via `deploy_input_keyboard_en.py`.
4. **Hardware NX:** name-input caves must stay in `.text` page padding (`src/patch_input_cave_map.py`). Rebuild `release/name_input_code.bin` from vanilla after moving caves, then re-Drop the CIA.
5. Optional: compact ABC grid empty slots 26–29 (Y/Z then four blanks before lowercase) — TRB pack `0x7004` leftover 6-col layout, not the spacing bug.
6. **Romaji display, hiragana voice (2026-09-18):** gojūon keys stay Hepburn, but a tap must still bind the original hiragana so 呼ばれ方 can hit TRB **`0x7100`**. Today `insert=display` writes `akiko` and Siren never sees `あきこ`. Keep Latin on screen; store or reverse-map the kana reading for speech. The Called list no longer needs this: it matches romaji against the romanized pack 0x7200 and stores the reading ID (**§17.8**). See `docs/sayable-names.md`.

### 17.7 ABC fullwidth Latin → ASCII (2026-09-18)

ABC/Symbols TRB pack **`0x7004`** (`NameInput_FillKeyboard_ABC` `@0x001fab9c`; mode-4 packs at file `0x006c2d48`) is U+FF01–U+FF5E (`Ａ` not `A`). `GetCharWidthCells` `@0x005C0748` (from `DrawTextToPane`) returns **2** for those codepoints (ASCII `< 0x80` → 1), so First Name and in-game DrawText look like `A B C`. Do **not** change `GetCharWidthCells` globally.

`kana_to_romaji` (`patch_input_romaji.py` cave `@0x0068F900`) maps that UTF-8 (`EF BC 81..BF` / `EF BD 80..9E`) to ASCII **before** the DrawCell copy into `obj+idx*8+0x541`. `NameInput_OnCellTap` copies that slot into `+0x46`; strcat-raw joins the save string. New ABC names are packed halfwidth everywhere DrawText runs (profile field + dialogue tags). Re-enter an already-saved fullwidth name to convert it.

Tests: `tests/test_name_input_caves.py` (`test_fullwidth_latin_to_ascii_abc_pack`, `test_romaji_cave_converts_fullwidth_utf8`). Rebuild: `python tools/deploy_name_input_en.py --src <code.bin.bak> --out release/name_input_code.bin`.

| Symbol | File |
|--------|------|
| `NameInput_OnCellTap` | `0x1faee4` |
| Kana-direct NOP site | `0x1fb070` |
| `NameInput_DrawCell` | `0x1fc304` |
| Romaji cave | `0x0068F900` |

### 17.8 Called list: romaji lookup and suggestions (2026-10-17)

Profile **Called** (`呼ばれ方`) fills `Lyt_Prf_Win_Call01/02` via `FUN_0023e468` (Call01, Profile) / `FUN_001f1a6c` (Call02, first boot). Each builder calls the exact lookup `FUN_00147b3c(name, mode, out)` and draws its hit as candidate 0, then the list `FUN_00147e04(name, mode, 0, out)` and draws up to 10 rows in total. The list loop skips a row whose text `strcmp`s equal to the typed name.

**Why vanilla can't work in the patched game.** Vanilla buckets the typed name by its first kana against pack **0x7000** (`FUN_00147808`, `ptr + i*3`), compares 3 bytes per character in **0x7100 / 0x712E / 0x715C + bucket** (`FUN_00147a58`), then maps the hit to a reading ID by an equal string in pack **0x7200** over seven ID ranges (VA `0x7A484E`). The shipped TRB romanizes 0x7100+ and 0x7200 (`Akiko` is ID 4780), but 0x7000 stays kana and the compare stays 3-byte. No name could match. Before the walk was fixed (2026-09-18), the `*3` walk also stepped past the NUL of an ASCII name into leftover kana, so slot `0x40` `づ` showed as the only candidate, and holding the cursor in `r1` data-aborted on hardware (ASCII `T` → FAR `0x55`, Luma PC `0x0078FEFC`).

**Romaji matcher.** `src/call_romaji_match.c` replaces the bodies of `FUN_00147b3c` and `FUN_00147e04` with the same contracts. It is compiled by `tools/build_call_romaji_match.py` (clang + ld.lld, armv6k ARM, `-Oz`) into the committed `src/call_romaji_match_blob.py`; the deploy never compiles.

| Region (file) | Was | Holds |
|---|---|---|
| `0x147B3C`–`0x147E03` | `FUN_00147b3c` | `nlpp_call_exact` at the entry, `normalize`, `same`, `distance` |
| `0x147E04`–`0x1480A7` | `FUN_00147e04` | `nlpp_call_list` at the entry (`FUN_001480a8` after it stays live) |
| `0x148F44`–`0x1493EF` | `FUN_00148f44` | `scan` (only `FUN_00147e04` called it; `FUN_00147808` is only reached from these two) |

`patch_input_call_romaji.py` checks a SHA-256 of each vanilla body before writing. The blob scans pack 0x7200 over the vanilla ranges through `FUN_005c0d4c(0x7200, id, 1)` and compares lower-case letters only (`ō`/`é` fold to `o`/`e`; apostrophes, spaces and hyphens drop):

- `nlpp_call_exact`: first equal reading → `out = {1, id}`, return 1. Mode 1 (Call01) skips the 23 IDs vanilla rejects (VA `0x7A4986`); mode ≥ 3 never matches, as in vanilla.
- `nlpp_call_list`, flag 0: fuzzy suggestions without the exact reading, best first, at most 10, one row per distinct reading (FNV-1a). A reading that differs from the typed name only in vowel length ranks first, at any length (`600 − length difference`: `Ryuji` → `Ryuuji`, `Sato` → `Satou`, `Oki` → `Ooki`, `Ohno` → `Oono`; a doubled vowel, `ou` and `oh` before a consonant count once), and is never an exact match because vowel length tells names apart (`Yuki` / `Yuuki`). Otherwise scoring follows media-kit `js/fuzzy.js` (the master-music-player search): prefix (`500 − extra letters`), then optimal-string-alignment typos (one slip for 4–7 letters, two for 8+; `400 − 50·d − length difference`), then readings the typed name starts with (`300 − …`). Subsequences and typos against a reading's beginning are left out: on short names they listed noise (`Taro` → Tanoe, Tamotsu, Tanokura). Flag ≠ 0 (the two-name compare at `0x2A601C`) returns exact matches only.
- Non-ASCII names match nothing (the kana tabs are hidden, §17.9).

A full list build is about 1.2M instructions for the exact lookup and 2M for the suggestions, plus the TRB getter, once when the list opens.

**No match.** A failed exact lookup keeps the vanilla `beq` (`0x23E4BC` Call01, `0x1F1A9C` Call02) to the suggestion list call, so a name with no exact reading still lists its suggestions (`Yuji` → `Yuuji`), and one with none leaves the list empty. The tap handlers keep the vanilla strncpy. Removed 2026-10-25: the typed-name row (`Zack *` with reading ID `-1`, or a long-vowel match's ID), the strip of the ` *` on tap (`nlpp_call_pick`), and the "* = She can't say this name" legend painted under the Profile name boxes (`patch_call_legend.py`). In testing, a Called name with no reading still ended up as "Aizawa" (reading 0), so the row only listed a name she could not say.

**Two Called names, two voice slots.** Profile keeps one Called name and reading ID per name row. Handler `0x3507BC` builds its list from `operator+0x146` and stores the pick at `+0x186` / `+0x308`, which `0x34F37C` / `0x34F388` save to global `+0xAC` / `+0x1E`. Handler `0x350410` uses `+0x1C6`, stores at `+0x206` / `+0x30C`, and saves to global `+0xB0` / `+0x20`. The talk setup registers both: `0xE2B08` (`0x5D28FC`, global `+0x1E`) → voice slot 0 at `0xE2B2C`, and `0xE2B7C` (`0x5D27B4`, global `+0x20`) → slot 1 at `0xE2BA0`. At load `0xE1EFC` / `0xE1F20` read them back from the talk object's slots (`0x629064`, `obj+0xC+i*4`). The line picks the slot, so the heroine calls the player by one name while they are not close and switches later: a Nene save's day history (`savedata21`, a `0x8E`-byte record per day) shows `903` (むー) early, then `758` (ちー). Verified 2026-10-18 in Azahar A, slot 3 with Called `Yuuji` / `Naka`: early in the story she says "Naka-kun", with her own honorific, from the second Called field. The 198-byte profile record (`savedata8` / `33` / `58` for game slots 1–3) holds Written 1/2 at `0x04` / `0x14`, Called 1/2 at `0x24` / `0x44` and the username at `0x64`. The game says the Profile cannot change once the game starts (TRB 3546 / 4664). The Called name can still change in the Gallery ("Called As", TRB 3565) or at a meal (TRB 14819). To check the voice, replay a Gallery event.

**Reading ID.** Tapping candidate *i* copies its text into the Called name and its reading ID next to it: Call01 `0x23E690` (`obj+0x394+i*4` → `obj+0x70`), Call02 `0x1F1CF0` (`obj+0x234+i*2` → `obj+0x248`). Profile saves the text with `0x5D2818` and the ID as a halfword at save `+0x20` with `0x5D282C`. The getter `0x5D27B4` returns `-1` for any ID `>= 0x1444` (5188, the size of pack 0x7200), and the talk setup at `0xE2B84` registers the voice reading (`0x2E556C(obj, 1, id)`) only when the ID is above `-1`. `0x147AF8` / `0x1480FC` show the ID indexes a fixed voice entry; no text is spoken, so only a dictionary reading can be said. A chosen suggestion or exact match stores its real ID (`Akiko` → 4780). A Called name that was never picked from the list keeps the ctor's 0 (`0x23EA44`, pack 0x7200 slot 0 `あいざわ`) or a stale ID, so she says "Aizawa".

**Reading text.** `rebuild_trb` translates by Japanese text, so 254 short readings took the dialogue meaning of the same word (`うみ` "sea", `えび` "shrimp", `いま` "now"), and others were mis-cased or wrong (`OOTake`, `Kuni masa`, `HaruYuki`, `Shunsuke` for しんすけ, a Cyrillic `о` in `Mamikо`). `src/patch_called_readings.py` runs in `tools/deploy_name_kanji_trb.py` after the weekday pass and rewrites a 0x7200 reading with Hepburn from the vanilla kana when the text is not a clean Title-case name or does not spell that kana Long vowels are always spelled out (`おう` → ou, `おお` → oo, `うう` → uu, `ー` repeats the vowel, after o → ou), so curated `Kato` for かとう became `Katou` and `Ryuji` for りゅうじ `Ryuuji` (2026-10-27, 280 entries). Before that the readings mixed both styles (`Kouji` beside `Ryuji`), and dropping the length made different readings look alike (`Sato` for both さと and さとう; `Yoko` was ようこう, while ようこ was `Youko`). Entries shared with packs outside 0x71xx / 0x72xx keep their text: quiz answers (`さくら` in 0xA000), forms of address (`ハニー` in 0x202) and the 0x70xx name-input packs.

Tests: `tests/test_call_romaji_match.py` (the blob in unicorn with a fake getter and tables; source hash; rebuild with the same clang; local_data on the shipped dictionary), `tests/test_called_readings.py` (Hepburn, the fix rule; local_data: the pass is clean, idempotent and present in `release/`), `tests/test_name_input_caves.py` (`test_call_romaji_matcher_fits_dead_lookup_bodies`, `test_call_romaji_no_match_shows_typed_name`, `test_call_romaji_id_store_encodings`, `test_call_romaji_hooks_vanilla`).

### 17.9 Text entry: grid only, ABC default, no pencil or kana buttons (2026-10-17)

Vanilla name entry opens **handwriting** (`Lyt_Prf_Win_Write`: CLEAR pad + pencil). Eng wants the gojūon board (`Lyt_Prf_Win_ML`) as the default.

**Shared input kit.** Every text-entry operator embeds one kit struct. Its create `0x255ba4` registers `Win_Write` (`0x222204`), `Win_ML` (`0x1fb22c`), `Btn_Change` (`0x22c2ec`), `Btn_ML` (`0x1f8fbc`). Twelve operators use it: IntroductionInputUtil (first-boot "Register Last name"), Profile, DateEditName, InputUtil, OptionPassword, Card, Album, Quest, TownVoice, DateEdit Album/Evaluate, DataManage export.

| Kit byte | Meaning |
|----------|---------|
| `+0` | colour variant (selects descriptor params) |
| `+1` | **mode: 0 = Write, 1 = ML** |
| `+2` / `+3` | ML / Write layout slot |
| `+4` / `+5` | Btn_ML / Btn_Change layout slot |
| `+8` (word) | keyboard mode = Btn_ML button index: 0 Kanji, 1 Kana 1, 2 Kana 2, 3 S. Kana, 4 ABC, 5 Symbols (Delete is id 6) |

| Kit fn | Role |
|--------|------|
| `0x255f38` | open: Write or ML from `+1`, then Btn_ML + Btn_Change |
| `0x2571d4` | sync after open/toggle: ML `+0x30`, Btn_Change icon (`0x22bf00`), Btn_ML `+0x34`, ML/Write init |
| `0x25601c` | Write tick; Btn_Change press → `+1 = 1` |
| `0x2567a8` | ML tick (also §17 dakuten site); Btn_Change press → `+1 = 0` |

Operators set `+1 = 0` in create (Intro: `strb r6,[r4,#0x5d]` @ `0x133b5c`) and dispatch the Write/ML tick on it after open.

`src/patch_input_force_ml.py` (in place, no cave):

| Site | Vanilla | Patched |
|------|---------|---------|
| `0x255f40`–`0x255f5c` kit open | read `+1`, `beq` Write / ML | `+8 = 4` (ABC), `+1 = 1` (ML), keep `ldr r5` / `ldrb r1`, `mov r6,#0`, `b` ML open `0x255fe8` |
| `0x257238` kit sync | ML `+0x30` = `+1` | ML `+0x30` = `+8` (board mode matches the highlighted button) |
| `0x1f8c9c`–`0x1f8ca8` Btn_ML release jump table | ids 0–3 → select | ids 0–3 → handler exit `0x1f8fa8` |
| `0x22bfa4`, `0x22c1f8` Btn_Change touch | `beq` pencil branch | NOP |

**Btn_ML** (`Lyt_Prf_Btn_ML`, class vtable VA `0x80f3c0`): six mode buttons `Pos_Btn_C01_01`…`_06` plus `Pos_Btn_Del`. `+0x28` (`0x1f898c`) records the touched part; `+0x30` (`0x1f8c78`) jumps on its id (`[part+0x24]`) on release. In grid mode `0x1f9138(btn, sel)` selects one button (`+0x42+i`); the ML tick reads it back with `0x627238` and sets ML `+0x30`. Only the kit calls those, so the jump table is the one tap path.

**Pencil removed.** `Lyt_Prf_Btn_Change` is one button: `Pic_Obj` draws `Profile_Btn_Change_Obj` (96×32, pencil x<48, grid x≥64), `Pic_Color` is the animated highlight, and two bound panes take touches — `Bod_Obj01` (pencil) and `Bod_Obj02` (grid). Its touch handlers (vtable `+0x2c` `0x22bf74`, `+0x28` `0x22c1c8`) `beq` to the pencil branch when `Bod_Obj01` is hit; `patch_input_force_ml.py` NOPs both (`0x22bfa4`, `0x22c1f8`) so a pencil tap falls through to the `Bod_Obj02` compare and exits. Btn_Change never raises `+0x30`, so the kit never switches to Write.

The glyph is blanked in the texture (`bclimutil.blank_texels_left_of`, x<48 → corner texel = transparent): InputC/InputNTexture in pkg **5190** (RGBA4444) via `deploy_input_keyboard_en.py`, and `Profile.arc` in pkg **5252** (LA8) via `deploy_profile_en.py`.

**Hidden panes.** Both copies of the input layouts (`Input.arc` in pkg **5190**, `Profile.arc` in pkg **5252**) clear the visible bit on `Lyt_Prf_Btn_ML` `Pos_Btn_C01_01`–`_04` (Kanji, Kana 1, Kana 2, S. Kana) and `Lyt_Prf_Btn_Change` `Pos_Btn_Change` (the whole tab), via `hide_input_panes` in `deploy_input_keyboard_en.py` (also called by `deploy_profile_en.py`). The `Pts_Prf_Btn_C01` / `Btn_Change` animations only drive `Nul_`/`Bod_`/`Pic_` children, never the `Pos_*` parents, so the hide sticks. ABC, Symbols and Delete keep their vanilla positions (gap above them).

Tests: `tests/test_name_input_caves.py` (`test_force_ml_is_inplace_kit_open`, `test_force_ml_on_vanilla`). `tests/test_input_panes_hidden.py` locks the hide list, checks that the hide writers are the last scripts to touch pkg 5190 / 5252 in the bake, and (local_data) checks that both copies in `release/bake_img.bin` are hidden and the pencil blanked. On 2026-10-17 a bake from before this change reached Azahar A through `deploy-a`, and both screens showed the buttons again.

### 17.10 Profile text caret follows ASCII width (2026-11-14)

The Profile form (`Lyt_Prf_Info_Profile`, `Tex_Profile%02d`, class around `0x247xxx`) draws Last/First Name **centered** on the field in DrawText's 7 px cells (`GetCharWidthCells`: ASCII 1, anything else 2). Its blinking turquoise caret (`Pts_Prf_Cur_Moji` under `Pos_Cur01`) comes from the glyph count `n` that the setter `FUN_0024842c(obj, row, str)` stores at `obj+0x4c+row*4`, clamped to 4. The caret is `FUN_00247d98` (rows 0/1 only), plus an inlined copy in the focus refresh `FUN_00248124` (`0x2482bc`, `0x248330`). Both compute `x = fieldCenter + 14 + (n−1)·7`, minus 14 once `n >= 4` (`fieldCenter` = `obj+0x64+row*12`). That is half a caret past centered fullwidth text (right edge `center + 7n`). ASCII is half as wide, so "AAA" left a 17 px gap, and an 8-letter name (clamped to 4) put the caret on the last two letters. Measured from screenshots: caret center +28.6 for "AAA"/"DDD", +21 for "DDDccccc", text right edges +10 / +27.

`src/patch_profile_caret.py` (name-input step 26) stores the **cell count** in that slot and uses `x = center + 3.5·(cells + 2)` at both caret sites. The setter's caret block (`0x2484d0`) runs `MeasureText` `FUN_005c0760` on the MakeStr char* at `[sp+0xc]` straight into `obj+0x4c+row*4`. `FUN_00247d98` and the refresh read cells from there. Their 14.0 / 7.0 pool words (`0x247e80`, `0x248388`) become 3.5. Kana give the vanilla position (cells = 2n), and there is no back-step when full. Nothing else reads the slot; the ctor zeroes it at `0x24855c`. All edits are in place.

Do not confuse this with `FUN_0023c040` (the class with `Tex_Check%02d`, `Lyt_Prf_Info_Check`). That is the confirm sheet's caret: row 4 is Username, edited live from `0x34ee50`. It uses `rowLeft + 14n` and is left as vanilla. A first attempt (2026-11-14) rewrote it by mistake and the Profile caret did not move. Other `Pts_Prf_Cur_Moji` users: Called lists `0x244144` / `0x244ac4`. Tests: `tests/test_patch_profile_caret.py`.

### 17.11 Empty grid on Profile Card Edit Message is not a keyboard bug (2026-11-27)

Symptom: Profile Card → Edit Message (Back Side) showed the ML grid as an empty checkerboard, pager **0/0**, Back/OK dead. Tapping Symbols filled it. The input kit was fine. `CardUIOperator` (kit at `op+0x814`) opens the kit on load, then `FUN_0014e648` shows a notice popup (pack `0x9d01` slot 4), suspends the kit (`0x256214`), and on OK resumes it (`0x2566b4`) and sets `+0x810`. Only then do the kit ticks run. `patch_spotpass_skip.py` had retargeted that popup's `beq` (`0x14E7B0`), so editing never started. It is vanilla again (**§16.7**).

Three keyboard patches (sync after open, sync after resume, press the highlighted Btn_ML button) changed nothing, because none of that code ran. What found it:

- **Log markers.** A throwaway `code.bin` in A's `exefs/` hooked kit open / sync / suspend / resume / `RedrawKeyboard` with `svc 0x3D` (`OutputDebugString`) and a **negative** length `-lr`. Azahar logs `OutputDebugString called with invalid length -N` at Warning, which the default `*:Info` filter shows, so `N` is the caller's VA. Only open (`0x24FF30`) and sync (`0x24E6DC`) appeared: no suspend or resume.
- **Vanilla split in A.** Vanilla `img.bin` with patched code stayed broken. Vanilla code worked (popup, filled grid, Back/OK). That put the cause in `code.bin`. `tests/snapshots/code_patch_map.json` then showed which steps touch the Card handler (`0x14D000`–`0x151400`).

### 17.12 Text-entry length: each field's own limit, at least 8 (2026-11-28)

Symptom: Anywhere Date → View Photo → Edit → i → Spot Name stopped at 8 characters. Its grid has 10 boxes, and vanilla takes 10.

The kit's join `FUN_002573ac(dest, maxbytes, pending, maxglyphs)` is reached from the two kit ticks `FUN_0025601c` (grid) and `FUN_002567a8` (gojūon). Both pass their own `r3` through, and every screen that opens the kit sets it as a constant. In vanilla, the join trims `dest` to `maxglyphs − 1` glyphs (MakeStr) and then `strncat`s. The `r3` values in vanilla:

| `r3` | Call sites (grid tick) | Field |
|------|------------------------|-------|
| 4 | `0x34DE04`, `0x34E94C` | Profile register name (four kana) |
| 8 | `0x133F04`, `0x34EE18`, `0x34F67C`, `0x34FD8C` | Called / nickname |
| 10 | `0x2BA7C8`, `0x2DA6F0`, `0x4BF9E8` | Spot Name |
| 15 / 16 | `0x26937C`; `0x14E980`, `0x4DDECC` | longer text (comments) |
| table | `0x36D240`, `0x370868`, `0x374F4C` | per-row limit from a table |

`patch_input_strcat_raw` used to cap every field at a hardcoded 8, because the Profile name's `r3 = 4` stopped Hepburn at two taps (KAKE). Now it keeps `r3` in `r7` at entry (`Runtime_StrNCpyZeroFill` clobbers `r3`) and caps at `max(r3, NAME_FLOOR = 8)`. Fields at 8 or below get 8, as before, and Spot Name gets its 10. No field drops below the old cap. Romaji ASCII is narrower than the kana each limit was sized for, so nothing overflows.

The cave `0x68FDB4..0x68FEE4` has no spare bytes: `ADDR_DIALOG_BREAK_CAVE` starts at its end. The two new instructions were paid for by the dot strip, which now stores the `r1` it has just tested as zero instead of loading a fresh 0. Verified in Azahar A: Spot Name takes 10 and the Profile name still stops at 8. Test: `test_strcat_raw_replaces_makestr_join`.

---

## 18. Azahar a/b + CIA input policy (2026-08-31)

### 18.1 Dual Azahar instances

Scripts: `ab_test/` (`.\ab_test\make.ps1`, or `make -C ab_test`). Guide: **`ab_test/README.md`**.

| Item | Path / note |
|------|-------------|
| Instance user dirs | `ab_test/azahar_instances/{a,b}/user` (outside `out/`; a CIA wipe does not delete them) |
| Env override | `NLPP_AZAHAR_USER_DIR` / `AZAHAR_USER_DIR` |
| Machine paths | `ab_test/paths.local.ps1` (from `.example`; gitignored) |
| Default `deploy-a` | Post-bake stack from `release/` (bake `img.bin`, `name_input_code.bin`, overlay TRBs, `.dbin2`); stops if a bake is missing |
| Shared Nene save | `ab_test/saves/nene/` via `.\ab_test\make.ps1 save-nene` (`tools/import_azahar_save.py`) — SD title save `sdmc/.../000f4e00/data/00000001`, not extra data. The pack is gitignored and stays on this machine; no test reads it |

Do **not** tell the user to quit Azahar between deploys (standing preference).

### 18.2 CIA patcher — no decryptor

`src/patch_cia.py` / drop bat accept **decrypted** `.cia` / `.3ds` / `.cci` only (`Crypto Key: None`). Encrypted input fails with a short “decrypt yourself first” message. `decrypt.exe` / Batch CIA 3DS Decryptor Redux were **removed** from the tree — users decrypt outside EngPatcher (GodMode9, etc.). Still vendored: `tools/cia/` `3dstool` / `ctrtool` / `makerom` / `seeddb`.

Community NLPPATCH scripts already ship in `rebuild_dbin2/` (NLPP-005). Offline `vendor/NLPPATCH/` is optional re-import only — **not** required for Drop. Dialogue/TRB live in `rebuild_dbin2/` + `assets/` (`assets/nlppatch/`). Optional: `patch_textresource.py seed --alt-trb <other.trb>` if you bring an external EN TRB. See **§19**.

### 18.3 Communications loading hang — OpenLinkFile (2026-09-18)

See **§10.1**. `.\ab_test\make.ps1 build-azahar` applies `ab_test/patches/azahar-openlinkfile.patch` and copies `azahar.exe` into the instance folders. Drop CIA / gold `img.bin` do not include this (hardware FS is fine).

### 18.4 Game Start hang — parent extra-data OpenLinkFile (2026-09-18)

See **§10.2**. Same `0x33373338` smash as Communications, but the clone patch is already in instance A and the source handle is the full extra-data backend (`subfile=false`, `size=0x65a13720`). Reset unsticks it. Does **not** extend to a real 3DS. Do not restore extra data or patch `code.bin` for this.

---

## 19. Patch composition reset + progress metrics (2026-09-01 session)

Session goal: ship a **known-good stack** — community NLPPPATCH baseline + full Manaka + EN UI bake + working nicknames — and document **measurable progress** for a fansite.

### 19.1 Script inject (layered)

**Module:** `src/script_inject.py` — used by `patch_cia.py` `inject_dbin2()`.

| Priority | Source | Stems |
|----------|--------|-------|
| 1 | `assets/script_contrib/dbin2` | Any reviewed stem. Always on. Wins over Gemini and community. Does not rewrite `assets/gemini_heroines/` |
| 2 | `rebuild_dbin2/<pack>/t*.dbin2` | Manaka 100% (175 in `script` pack) |
| 3 | `rebuild_dbin2/<pack>/p*.dbin2` | Common 100% (55) |
| 4 | `assets/gemini_heroines/dbin2` | Optional Nene `a*` and Rinko `k*` machine pass (`NLPP_INCLUDE_GEMINI_NENE=1`). Allowlist `assets/gemini_heroines/stems.json` |
| 5 | `rebuild_dbin2/script/{a,k}*.dbin2` | Community ~28% (ex-NLPPATCH; allowlist `assets/nlppatch/stems.json`, ~96 stems). Skipped when (1) or (4) already took the stem |
| 6 | Base ROM | Everything else JP |

**Not injected from XML at Drop time:** Nene and Rinko ship as prebuilt `.dbin2` (community, or Gemini when opted in). (Former `assets/scripts_deferred/` machine-EN stash removed 2026-09-03.)

**Community layer:** integrated into EngPatcher — no `vendor/NLPPATCH` required for Drop. Re-import: `tools/fetch_nlppatch_release.py` then `tools/integrate_nlppatch_into_rebuild.py` (NLPPCTR fallback if the old release zip 404s).

**Headline script-pack coverage:** **522 / 578 (90.3%)** including the Gemini machine pass (reviewed community layer alone is 326 / 578, 56.4%). Legacy "28%" = community Nene+Rinko (~169 stems upstream / ~96 injected after Manaka/`p*` override).

### 19.2 Nickname / name-table fix

| Issue | Fix |
|-------|-----|
| `▲高嶺＊＊▲` expanded to plain `Takane` in `.dbin2` | `patch_names.py` default keeps dialog tokens; `--strip-dialog-tokens` legacy |
| Stale `rebuild_dbin2` without tokens | Rebuild from XML (`tools/rebuild_dbin2_from_xml.py` when present); `tools/restore_nickname_tokens.py` (Makein ref in `cache/makein_compare/`) |
| Resident TRB sourced from EN-pre-patched sibling dump → 0 `patch_names` replacements | `patch_cia._resolve_resident_trb()` prefers `release/romfs_overlay/.../textresource_resident_jpn.trb` first |
| Family slot still the Japanese surname while the script marker used different bytes | Exact C-string slots, 2026-10-11 — **§23** |

### 19.3 UI / menu images (NLPPCTR migration)

Community EN menu art was merged into the normal `img.bin` pipeline (not Citra hash overrides):

| Source | Tool | Into |
|--------|------|------|
| [NLPPCTR](https://github.com/LovePlusProject/NLPPCTR) texture pack | `tools/import_nlppctr_textures.py` | `assets/images/*.check/timg/` → `pack_images` / `release/bake_img.bin` |
| NLPP English UI Buttons zip | `tools/import_ui_buttons_bundle.py` | pkgs **5190** / **5259** / **5380** / **4149** via `deploy_ui_buttons_en.py` |
| A/B compare baseline vs NLPPCTR winners | Isolated Azahar instances (`deploy-a` / `deploy-b`; the old `nlppctr-ab` target is gone) | Isolated Azahar instances |

Gold bake unchanged by script-layer changes; redeploy LayeredFS after `img.bin` edits.

### 19.4 SMS / phone text

| Item | Detail |
|------|--------|
| Storage | `img.bin` pkg **92**: `maildic_m.mdc`, `maildic_n.mdc`, `maildic_r.mdc` |
| Gold bake | **Japanese** (rolled back for nickname-placeholder audit). The bake file itself stays Japanese |
| Gemini opt-in | Same Drop yes as Nene/Rinko (`NLPP_INCLUDE_GEMINI_NENE=1`). `patch_cia.py` copies `img.bin` and `deploy_sms_maildic_en.py --en-dir assets/gemini_heroines/sms` splices `maildic_{m,n,r}` into that copy |
| Contributor SMS | `assets/sms_contrib/maildic_{m,n,r}.en.xml` replaces that heroine's Gemini dictionary when the file exists. Gemini `sms/` is not edited. Script-pack ingest does not write this directory |
| Older EN path | `tools/translate_sms_en.py` → `assets/sms_en/` → `rebuild_bake_img.py --include-sms` or `deploy_sms_maildic_en.py` |
| Restore JP | `tools/restore_sms_maildic_jpn.py` |

**1822** SMS messages total (599 + 634 + 589). Included in fansite “scripts + SMS” rollup (**326 / 2400 = 13.6%** with current JP SMS).

### 19.5 Progress metrics export (fansite)

| Tool | Output |
|------|--------|
| `tools/export_progress_metrics.py` | `out/progress_metrics.json` — per-file script lists, SMS messages, TRB STRI indices, UI PNG names |
| `tools/script_coverage_report.py` | Console summary |
| `docs/TRANSLATION_PROGRESS.md` | Human-readable headline table + fansite layout notes (2026-10-20: **564** chrome / **1765** mapped PNG masters in **101 / 101** folders) |

Regenerate before publishing; `out/` is gitignored.

### 19.6 `cache/` hygiene

Safe to delete (~5 GB): duplicate `cache/*.img.bin` scratch (smoke tests, NLPPCTR A/B, deploy intermediates). **Keep** `cache/nlppctr/import/` (A/B) and `cache/makein_compare/` (nickname restore) unless abandoning those workflows.

### 19.7 Open / next steps

| Item | Status |
|------|--------|
| In-game verify nicknames after resident TRB fix | Family slots shipped 2026-10-11 (**§23**). `▲主人公＊▲` and the player marks `▲苗字▲` / `▲名前▲` are still open |
| Re-enable EN SMS after placeholder audit | Opt-in on Drop (`NLPP_INCLUDE_GEMINI_NENE=1`) splices Gemini `assets/gemini_heroines/sms`. Gold bake stays JP. `assets/sms_en/` + `--include-sms` remains the older path |
| Full Rinko / Nene routes | Community ~28% by default. Gemini `a*` / `k*` machine pass when Drop opts in. Reviewed stems in `assets/script_contrib/` always win |
| `img.bin` name table — 0 replacements on last deploy | Exact C-string slots via `deploy_day_counter_en.py` (**§23**). Leave `patch_name_table_bytes` off the live blob |
| Fansite progress page | Consume `out/progress_metrics.json`; see `docs/TRANSLATION_PROGRESS.md` (recounted 2026-10-20: **564** chrome / **1765** mapped) |
| Image % denominator | Count vanilla BCLIMs per UI ARC (`ie`/`pe`) — export currently reports PNG master **counts** only |
| README | Updated 2026-10-20 (mini-games, My Camera, Communication Settings, US clock, PNG recount). A forum post is still optional |

---

## 20. Volunteer localization workbench (2026-09-03)

Browser HTML kits for community translators (no Python). Script packs (`nlpp-contrib` JSON) apply with `tools/ingest_pack.py`. HTML templates and the strings / images ingest scripts are still not built.

### 20.1 Three trees

| Path | Role |
|------|------|
| `…/nlpp-localization-workbench/` | **Volunteer share** — `index.html` hub + `kit/` (built Scripts / Strings / Images) |
| `…/nlpp-localization-workbench-parser/` | **Maintainer** — `export_*.py`, `ingest_*.py`, `common.py`, `paths.py`, `sync_hub.py` only |
| `EngPatcher/tools/localization_workbench/` | **Templates** — `workbench.html`, `strings_workbench.html`, `images_workbench.html`, hub `index.html`. **Planned, not built yet.** |

GitHub (volunteer): https://github.com/czyrustuazon/nlpp-localization-workbench.

Configure parser `paths.local.json` (gitignored; see `.example`):

```json
{
  "eng_patcher": "C:/path/to/NewLovePlusPlusEngPatcher",
  "workbench": "C:/path/to/nlpp-localization-workbench"
}
```

Or set `NLPP_ENG_PATCHER` / `NLPP_WORKBENCH`.

### 20.2 What each kit is for

| Kit | Built output | Content | Save → Discord JSON |
|-----|--------------|---------|---------------------|
| **Scripts** | `kit/NLPP_Translate.html` | All contentful dialogue. Japanese baseline is vanilla. The edit box is the text the patcher ships | `nlpp-contrib-….json` (`kind: nlpp-contrib`) |
| **Strings** | `kit/NLPP_Translate_Strings.html` | SMS for all three heroines. TRB rows only while that exact vanilla string is still missing from `translations.json` | `nlpp-strings-….json` (`kind: nlpp-strings-contrib`) |

The images tab was removed from the volunteer workbench. UI PNG masters stay in `assets/images/` and the bake.

Hub tabs lazy-load iframes; unsaved edits warn via `postMessage` `{type:'nlpp-unsaved', tool, dirty}`.

**Volunteer loop:** open hub → edit → **Save progress** → post JSON in Discord `#translated-work-to-review`.

Snapshot sizes fluctuate as EN lands. Rebuild with `python tools/sync_workbench.py` before sharing. Chrome-only subset for the fansite bar is **564** in 25 folders (`tools/export_progress_metrics.py`). Dialogue scripts are **522 / 578 (90.3%)** with the Gemini machine pass (community layer alone remains 326 / 578).

#### Scripts kit — routes and sources (`export_workkit.py`)

Includes stems for **all routes**. **Needs translation** lists a script when the edit box still has Japanese, or when that box is still the unreviewed Gemini pass. Finished Manaka, common, and community scripts show the current `rebuild_dbin2` text and drop out of that filter.

| Prefix | Route |
|--------|-------|
| `a*` | Nene |
| `k*` | Rinko |
| `t*` | Manaka |
| `p*` | Common |

**Source priority** for `python tools/sync_workbench.py` is the patcher: vanilla Japanese as the reference when the line count matches, Gemini `dbin2/script` as the edit box for `a*` / `k*` that have a machine pass, and `rebuild_dbin2` otherwise. The September export order below is only history:

1. **Post-game** (`a`/`k`/`t`/`p` id ≥ **800**, incl. **Manaka `t8xx`/`t9xx`**): JP `.dbin2` first (CIA cache → NLPPATCH → dump), then `assets/scripts/`
2. **Early-game:** `assets/scripts/*.xml` first (Manaka/common WIP), then the same `.dbin2` search order
3. **JP `.dbin2` order:** `cache/vanilla_from_rom/romfs/script/bin/script/` (from known JP CIA) → NLPPATCH → sibling `extracted/` (often EN-overwritten — last resort)

Refresh JP cache (keeps scripts even with `--slim`):

```text
python src/setup_tools.py
python src/extract_vanilla_from_rom.py --rom "<known JP .cia>" --force --slim
```

Known encrypted CIA SHA-1 `a9fbd2e6…` (see README). Env override: `NLPP_VANILLA_SCRIPT`.

Former `assets/scripts_deferred/` (machine/community EN) was **deleted** 2026-09-03.

**Empty post-game stubs:** many ids (`a800`, `t800`, `t921`, …) are **0 dialogs** even on JP retail — export correctly skips them. Contentful post-game (e.g. `a970` / `k970` / `t970` / `t912` / `t999`) loads from the JP cache.

Jump: `a042`, `k100`, `a970`, `k970`, `t151 - #775`. Filter: All / Needs JP / Done / Edited (no route dropdown).

`python tools/sync_workbench.py` rebuilds both kits from the patcher. The Japanese baseline is the current vanilla script when it has the same line count as the shipped text. The edit box is Gemini `dbin2/script` for an `a*` / `k*` stem that has one, and `rebuild_dbin2` otherwise. The same command rewrites a Gemini XML that lagged its `dbin2`, and points a Gemini phrase-map entry at that shipped English when every script agrees. `python tools/export_workbench_gemini.py` only refreshes the Gemini columns, and it reads `dbin2/script` ahead of the XML.

#### Strings kit — SMS + TRB (`export_strings.py`)

| Kind | What | Source | Notes |
|------|------|--------|-------|
| **SMS** | Phone texts for Manaka / Nene / Rinko | `img.bin` package **92** `maildic_{m,n,r}.mdc` (vanilla or bake) | Optional overlay `assets/sms_en/*.en.xml` if present; only lines still JP after overlay |
| **TRB** | Main table leftovers | `textresource_jpn.trb` + `assets/textresource/translations.json` | A row stays only when the full vanilla string is not a `translations.json` key and still has Japanese. `sync_workbench.py` drops the rest |

Heroine SMS stems: Manaka `maildic_m`, Nene `maildic_n`, Rinko `maildic_r`. Jump: `sms/manaka#12`, `trb#2837`. SMS max ~254 UTF-8 bytes. Keep `※` / `▼` / `▲…＊…▲`.

The images kit is not part of the workbench. UI review uses the PNG masters under `assets/images/`.

### 20.3 Maintainer export / ingest

Script packs (`kind: nlpp-contrib`, schema **1**) apply in this repo:

```bash
python tools/ingest_pack.py path/to/nlpp-contrib.json
python tools/ingest_pack.py path/to/nlpp-contrib.json --apply
```

Dry-run is the default. `--apply` writes a changed line only when that repo dialog is still the Japanese baseline. A line that already has other text (shipped English) is a conflict and is left alone. `--force` replaces conflicts. A nickname-token multiset change on a line the volunteer changed, a drop in `※` or `▼`, or an edit to a circle / punctuation placeholder rejects the item and writes nothing. A line that already equals the shipped file is not a new token edit. A `●` count change warns and still applies.

A changed line wider than the game draws warns and still applies: 30 columns in the talk window, 26 on a choice button (§24.1), counted as `dialog_wrap.columns` counts them (ASCII 1, anything else 2, name markers at their budget). After `--apply`, run `python tools/audit_dialog_width.py <stem>` and re-break or shorten each listed line in the merged script before committing. The same audit runs when a review lands in `assets/script_contrib/` or a stem joins `proofread.json`. Older shipped text in stems nobody is adding is left alone; inject re-wraps it at spaces. The Scripts kit warns on every too-wide line and blocks Save only on lines the volunteer edited.

Writes go to `assets/scripts/<stem>.xml` when that file exists, and to every matching `rebuild_dbin2/<pack>/<stem>.dbin2`. A stem Gemini already translated (Nene `a*` or Rinko `k*`) is not written back onto `assets/gemini_heroines/` or `rebuild_dbin2`. That review goes to `assets/script_contrib/` (`xml/<stem>.xml` and `dbin2/<pack>/<stem>.dbin2`). `script_inject.py` ships a contributor file whenever it is present, ahead of the optional Gemini pass and ahead of the community file. Review the diff, then bake / Drop CIA. This command does not bake. SMS proofreads are not part of this pack; a reviewed `assets/sms_contrib/maildic_*.en.xml` is only read at SMS splice time.

**Every pack copy.** A stem with no contributor file yet branches from `rebuild_dbin2`, which may hold only `script/`. When Gemini ships that stem in `NLP_01` / `NLP_02` too (`a002`–`a005` do), copy the new `script/<stem>.dbin2` into those folders (the three Gemini copies are byte-identical). `script_inject` takes a contributor file only for the pack folder it is in; the other packs would keep the old text.

**Line credits (2026-11-14).** After a pack lands, record where each shipped line came from, so the workbench credits only the lines whose wording ships:

```bash
python tools/line_credits.py a002 --name "Armando Esteban Quito" --pack path/to/nlpp-contrib.json
```

It writes `assets/script_contrib/line_credits.json`, one code per dialog: `c` the contributor's wording, `c+` theirs edited in review, `g` / `g+` Gemini (improved), `n` / `n+` the community NLPPATCH line Gemini kept (improved), `""` nameplates and `○` placeholders. Only wording counts; punctuation and line breaks keep the source's code. `--pack` repeats for several packs by one person; `--edited` forces `c+` where an agent changed a contributor line and the pack is gone; `--reviewed` forces `g+` / `n+` where review dropped the contributor's wording and rewrote the line from the Japanese. Early Nene and Rinko scripts are mostly community text: Gemini `a000` equals `rebuild_dbin2` on all 141 lines, `a002` on 312 / 333, `k007` on 293 / 330. `sync_workbench.py` embeds the codes as `line_credit`, and each card shows "English in patch: <who>".

Rebuild the kits from the patcher, then bump the workbench build:

```bash
python tools/sync_workbench.py
```

`export_workbench_gemini.py` only refreshes Gemini columns onto an existing kit. Strings ingest is not built. The images tab was removed from the volunteer hub.

Pack **schema `1`**. Edit UI behavior in the kit HTML, then rebuild with `sync_workbench.py` (do not hand-edit the embedded JSON).

### 20.4 Validation / UX rules (kit + ingest)

| Rule | Behavior |
|------|----------|
| Nickname tokens `▲…＊…▲` (incl. unclosed forms) | Warn / confirm on save; ingest errors if a volunteer edit changes the multiset. A line that already equals the shipped file is left as-is |
| Control marks `※`, `▼` | **Hard block** save if count drops vs baseline; ingest rejects |
| `●` (player's "I", shown as 俺/僕) | Translate as I / me / my; ingest warns if a translated line keeps it |
| Lone `ー` / `・` | Not counted as “needs JP” (katakana block false positive) |
| Punct-only / circle placeholders `○○○` | Locked / skip “needs work” |
| SMS UTF-8 length | Cap 254 bytes (+NUL slot); Strings kit blocks oversize |
| Script list badge | `N left · total` (lines still needing work, including an unedited Gemini pass) |

Nav: Prev/Next paginate; jump (`t151 - #775`, `sms/manaka#12`, `trb#2837`); Last spot + `localStorage`.

### 20.5 What not to confuse

- Volunteer **built** kits ≠ EngPatcher **templates** — only templates are edited for UI changes.
- `tools/localization_workbench/` templates and strings ingest are not built yet. Script ingest is `tools/ingest_pack.py`. Kits are refreshed with `tools/sync_workbench.py`. The images tab was removed.
- Parser repo must stay **Python-only** (HTML removed 2026-09-03).
- `contrib/` in EngPatcher is a pointer README only (old in-tree workbench moved out).
- Workbench kits show vanilla Japanese beside the text the patcher ships. Finished UI PNGs stay under EngPatcher `assets/images/`.

### 20.6 Open follow-ups

| Item | Notes |
|------|-------|
| Private vs public parser GitHub | Parser has local paths via `paths.local.json` only; safe to publish if desired |
| Large kit HTML on Git | Volunteer repo may ship full `kit/` (~tens of MB); Drive/zip OK as alternate |
| Discord size limits | Script and string JSON is the volunteer upload. There is no image pack |
| Bake after ingest | Always re-run bake / deploy / CIA after applying contrib packs |

---

## 21. Message Speed typewriter (2026-09-13, in-game 2026-09-17)

Display Settings → **Message Speed** is a 1–4 slider. It is **not** TRB and not a BCLIM. Three printers share the saved level (`cfg+0x0C`) but **not** the same delay table:

1. Options preview widget — `FUN_005d1e18` 18/12/6/0 → **5/3/2/0** (§21.2).
2. Unvoiced TalkWindow — `.rodata` @ `0x006E3024` 40/70/90/110/220 → **10/20/35/60/120** (§21.4).
3. Voiced / scripted TalkWindow — `+0xd60` / `+0xd5c` replace that table unless capped (§21.5–21.6).

Ghidra image base **0**. Runtime VA = file + `0x100000`.

### 21.1 Call chain

1. Display Settings UI operator setup `FUN_001d2f90` @ `0x001D2F90` (VA `0x002D2F90`) copies the sample via `FUN_005d191c` and binds pane `Window_Message` (`0x001D3080`) through `FUN_002d4d2c` → ctor `FUN_002d5574`.

2. Slider change `FUN_001d2e5c` @ `0x001D2E5C` reads the slit/knob with `FUN_005c4578`, maps level→delay with `FUN_005d1e18`, stores delay at UI object **`+0x118`**.

3. Tick `FUN_002d544c` @ `0x002D544C` (VA `0x003D544C`) advances one glyph when the frame accumulator at widget `+0x2C` reaches delay at **`+0x24`**. Delay `0` dumps the whole string through `DrawTextToPane` (`FUN_0054b880`). Replay/reset is `FUN_002d553c` (clears `+0x28` / `+0x2C` on the widget at UI `+0xF4`).

Message widget (Display Settings `this+0xF4`; delay alias `this+0x118` = widget `+0x24`):

| Offset | Field |
|--------|--------|
| `+0x08` | Text pane |
| `+0x0C` | MakeStr object (`FUN_005a1dcc`) |
| `+0x1C` | Glyph total (used when delay is 0) |
| `+0x24` | **Frames per glyph** (`0` = instant) |
| `+0x28` | Glyphs currently shown |
| `+0x2C` | Frame accumulator |
| Symbol | File offset | Runtime VA |
|--------|-------------|------------|
| `FUN_005d1e18` delay lookup | `0x005D1E18` | `0x006D1E18` |
| `FUN_002d544c` typewriter tick | `0x002D544C` | `0x003D544C` |
| `FUN_002d5574` message-pane ctor | `0x002D5574` | `0x003D5574` |
| `FUN_002d553c` replay/reset | `0x002D553C` | `0x003D553C` |
| `FUN_001d2e5c` slider → delay | `0x001D2E5C` | `0x002D2E5C` |
| `FUN_001d2f90` sample setup | `0x001D2F90` | `0x002D2F90` |
| `FUN_005d191c` strncpy wrapper | `0x005D191C` | `0x006D191C` |
| Sample UTF-8 `メッセージ速度テストです。` | `0x005D1928` | `0x006D1928` |
| `Window_Message` C-string | `0x001D3080` | `0x002D3080` |
| `DrawTextToPane` | `0x0054B880` | `0x0064B880` |

Options Display Settings is window index **2** (`FUN_00682830` / `UIWindowMgr_Show(..., 0, 2, ...)`).

### 21.2 Delay table (patched 5/3/2/0 frames)

`FUN_005d1e18` is a unique `cmp` / `moveq r0,#imm` / `beq` chain (only one copy in `code.bin`). The tick `FUN_002d544c` is called from `FUN_002d53b0` with `step = FUN_0059a7fc()`, the scene frame step at `*(0x008AB378)+0x18`. Scenes set it with `FUN_0059a814`: **1** at 60 fps, **2** at 30 fps (e.g. `0x003C36D8`, `0x00404708`, `0x00413954`). The tick does `acc += step; if (acc < delay) return; show one glyph; acc -= delay`, so it shows at most **one glyph per call**. Any delay ≤ step therefore runs at the cap.

NLPP-035 first shipped 4/2/1/0, which assumed step 1 (15 / 30 / 60 glyphs/s). In Display Settings, sliders 2 and 3 looked identical: with step 2, delays 2 and 1 both hit the 30 glyphs/s cap. 5/3/2/0 never goes under step 2, so the rate is `60 / delay` at either step: **12 / 20 / 30 glyphs/s**, then instant. That roughly matches the in-game 60/35/20/10 ms steps (§21.4); the preview cannot reach 50 glyphs/s without a multi-glyph tick. The patcher upgrades 14/8/2/0 (NLPP-024..034) and 4/2/1/0 (NLPP-035) in place.

| Slider | Vanilla frames | Vanilla insn | Patch frames | Patch insn |
|--------|----------------|--------------|--------------|------------|
| 1 | 18 | `moveq r0,#0x12` @ `0x005D1E1C` | **5** | `#0x05` |
| 2 | 12 | `moveq r0,#0x0C` @ `0x005D1E28` | **3** | `#0x03` |
| 3 | 6 | `moveq r0,#0x06` @ `0x005D1E34` | **2** | `#0x02` |
| 4 | 0 (instant) | `moveq r0,#0x00` @ `0x005D1E40` | **0** | unchanged |

Script: `src/patch_message_speed.py` (Options + TalkWindow table §21.4 + voice/script cap §21.6). Applied from `tools/deploy_name_input_en.py` so Drop CIA / `rebuild_bake_img.py` inject it inside `release/name_input_code.bin`. LayeredFS-only: `python src/patch_message_speed.py --deploy-azahar` (backup `exefs/code.bin.bak_pre_msg_speed`). Tests: `tests/test_patch_message_speed.py`.

### 21.3 Save encoding

The slider **level** (1–4), not the 18/12/6/0 delay, is what gets written to save/config. `FUN_005d1e18` has **two** Options-only callers (`FUN_001d2e5c` and the Display Settings tick at `0x001D3520`). In-game talk does **not** read that table.

Config manager singleton pointer **`0x0089A330`** (literals at `0x005CD30C` load / `0x005CDBA0` save).

| Op | Function | File | What |
|----|----------|------|------|
| Save | `FUN_005cdaa0` → `FUN_002d87a4` | `0x005CDAA0` / `0x002D87A4` | `*(cfg+0x0C) = level * 0x40 - 1` → `0x3F` / `0x7F` / `0xBF` / `0xFF` |
| Load | `FUN_005cd218` | `0x005CD218` | `level = (*(cfg+0x0C) + 1) >> 6` (clamped 1–4) |
| Clamp | `FUN_002d87a4` | `0x002D87A4` | min word `0x006C5504` = `0`, max `0x006C5508` = `0xFF` |
| Load object | `*(singleton+0x68)+0x0C` | | |
| Save object | `*(singleton+0x6C)+0x0C` | | |

Help Display Every Time/Once is a neighboring byte at config `+0x20` (inverted: `0` → show every time). Color knob is `+0x10…+0x1C` via `FUN_002d8754`.

### 21.4 In-game TalkWindow delay (ms per glyph)

NLPP-024 patched only `FUN_005d1e18`. That table is **Options-only** (`FUN_002d544c` has no ARM `BL` callers — vtable / Display Settings widget). Date talk did not change.

Live date talk is `TalkWindowProcess` (`FUN_0013f6a4`), not `Window_Message`. Glyph progress lives at talk object `+0xd50` (shown) / `+0xd54` (total). The per-glyph tick at `0x0013B6C4` divides elapsed time by a wait from this `.rodata` table:

| File | Runtime VA | Vanilla dwords | Patch |
|------|------------|----------------|-------|
| `0x006E3024` | `0x007E3024` | **40, 70, 90, 110, 220, 0** | **10, 20, 35, 60, 120, 0** |

Index is TalkWindow `+0xd9c`. Setter `FUN_0013f260` @ `0x0013F260` stores `r1` only if `r1 < 5` (so table[5]=0 instant is unused; delay 0 would divide-by-zero in `FUN_0001a43c`). Converter `FUN_002d8874` @ `0x002D8874` maps saved `cfg+0x0C`:

| Slider | Saved rate | Index | Vanilla wait | Patch wait |
|--------|------------|-------|--------------|------------|
| 1 | `0x3F` | 3 | 110 | **60** |
| 2 | `0x7F` | 2 | 90 | **35** |
| 3 | `0xBF` | 1 | 70 | **20** |
| 4 | `0xFF` | 0 | 40 | **10** |

Units: the tick caller `0x0013EE8C` passes `now − +0xd28` from `FUN_0060e24c` (`svc 0x28` GetSystemTick → ns via `0x0059DD2C`). The tick adds that to `+0xd30` and computes `glyphs = (+0xd30 / 1e6) / delay`, so table values are **milliseconds per glyph**.

Step sizes (2026-10-19): NLPP-025 shipped vanilla ÷4 = **28/22/18/10**. That kept vanilla's ~20% steps between sliders 1–3. A 40-glyph line took 1.12 / 0.88 / 0.72 s, and at 60 fps all three show under one glyph per frame. Users reported sliders 1–3 felt the same. The current table spaces each step about 1.7–2×: 2.4 / 1.4 / 0.8 / 0.4 s per 40-glyph line. Index 4 (unused by the slider) is 120 to keep the table monotonic.

Callers (pass `*(obj+0x0C)` through `FUN_002d8874` then `FUN_0013f260`): `FUN_003bd280`, `FUN_003c2130`. Draw with new glyph count: `FUN_0013bd20`. Tap-to-complete is a separate skip (`r11`) that copies `+0xd54` → `+0xd50`.

Patching this table (still `src/patch_message_speed.py`) made **unvoiced player** lines fast. It is not sufficient for voiced talk — §21.5.

### 21.5 Tick delay select (player vs NPC vs heroine)

After the table load, the same tick **replaces** `r2` before `cpy r6, r2` @ `0x0013B718`:

| Priority | Condition | `r2` becomes | Who |
|----------|-----------|--------------|-----|
| 1 | `+0xd5c > 0` | script wait (skip voice) | some NPC / scripted lines |
| 2 | `+0xd5c == 0` and `+0xd60 > 0` and `+0xd54 > 0` | `(+0xd60 / +0xd54) + 1` via `FUN_00022d48` | main heroines (voice clip) |
| 3 | else | `table[+0xd9c]` | unvoiced player |

Voice divide is `BL 0x00022D48` @ `0x0013B710`, then `add r2, r0, #1` @ `0x0013B714`. That `BL` clobbers `r2`, so the table value is gone by the time voice-sync finishes. `GetTalkDelay` @ `0x00625EC4` duplicates this logic; no ARM `BL` callers in `code.bin` (leave it).

`+0xd60` writers (duration, one path clamps `movge r0, #0x1F4` = 500): `0x0013F4C8`, `0x0013C00C`, `0x0013C09C`. `+0xd5c` writers: `0x0013EC3C`, `0x0013EF08`, ctor `0x0013F930`.

A/B on Azahar instances (2026-09-17), same /4 table, same slider:

- Player lines: fast (table path).
- NPC lines: slightly slower (`+0xd5c` or a short `+0xd60`).
- Heroine date lines: vanilla-slow (voice-sync ignores the table).

Do **not** hunt `cfg+0x0C` readers in `FUN_005cb47c` / `FUN_005d1d00` — those are unrelated. Do **not** treat Options `FUN_002d544c` as the in-game printer.

### 21.6 Voice/script cap cave (NLPP-025)

Intent: Message Speed is a **ceiling**. Script/voice may still print *faster* than the slider; they must not print *slower*.

Hook **after** all three paths, replacing `cpy r6, r2` (`E1A06002`) @ `0x0013B718` with `BL` to a `.text` cave. Cannot fold the `min` into the `0x0013B710` `BL` slot — the divide already ate `r2`, and a callee-saved save would need the same extra bytes.

Cave @ `0x0068F800` (`ADDR_TALK_CAP_CAVE`, `TALK_CAP_CAVE_LEN = 0x28`). Last `.text` RX page (hardware NX: do not put this in `.rodata`). Cand nullguard starts at shared pad `+0x40` (`0x0068F840`); this cave must stay below that.

`r4` is TalkWindow `this` for the whole tick. `r0`/`r1` are scratch after return (`0x0013B720` reloads a 1e6 constant into `r2`). Cave:

```
ldr  r0, [r4, #0xd9c]          ; slider index
ldr  r1, [pc, #table]          ; VA 0x007E3024
ldr  r1, [r1, r0, lsl #2]      ; table[index]
cmp  r1, #0
moveq r1, #1                   ; never cap with 0 (divide-by-zero)
cmp  r2, r1
movgt r2, r1                   ; r2 = min(computed, table)
cpy  r6, r2                    ; original insn
bx   lr
.word 0x007E3024
```

`is_fully_patched` requires Options **and** TalkWindow table **and** this hook (half-patched `name_input_code.bin` used to skip the table because `is_patched` meant Options-only).

Ship path: `apply_patch` from `tools/deploy_name_input_en.py` → `release/name_input_code.bin` (Drop CIA / `rebuild_bake_img.py`). Rebuild from vanilla (`code.bin.bak` preferred) when gold still has TalkWindow 40/70/90/110/220:

```bash
python tools/deploy_name_input_en.py --src extracted/exefs/code.bin.bak --out release/name_input_code.bin
```

LayeredFS: copy that file to instance `exefs/code.bin` (and mod-root `code.bin`), or `--deploy-azahar`. (The `talk-speed-ab` target and `tools/ab_talk_speed.py` that compared **A** = table + cap vs **B** = table only were removed in 9e7c6cb.) Tests: `tests/test_patch_message_speed.py`, cave overlap in `tests/test_name_input_caves.py`.

Verified 2026-09-17: heroine date line on **A** matches player speed; **B** still crawls.

### 21.7 Sample sentence

`メッセージ速度テストです。` is a UTF-8 literal in `code.bin` at `0x005D1928` (39 bytes + NUL, immediately before the next ARM insn at `0x005D1950`). Ghidra string search misses it; it is **not** TRB. `FUN_001d2f90` copies it through `FUN_005d191c`.

Patch: in-place EN `This is a text-speed test.` + NUL pad in the same 40-byte slot (`patch_message_speed.py` / gold `name_input_code.bin`). Do not grow the pool. Do not use a `.rodata` pad.

### 21.8 Speaker name spacing (2026-10-18)

A three-letter player name drew as `P P P` on the talk-window plate. The save and TalkWindow `+0x10e` both hold ASCII `PPP`. The gaps are added when the plate is drawn.

`FUN_0013b9a0` counts the speaker's glyphs (`0x005BF428`, capped at 8) and indexes `.rodata` `0x006E3000` (VA `0x007E3000`): `{x offset, spacing}` halfword pairs. The x offset moves the name pane (`+0xc4`, `+0xec`). The spacing goes to the glyph-quad `+0x17c` and is added after every glyph.

| Glyphs | 1 | 2 | 3 | 4 | 5–8 |
|--------|---|---|---|---|-----|
| Vanilla | 21, 0 | 6, 16 | −1, 8 | −3, 2 | 0, 0 |
| Patched | 0, 0 | 0, 0 | 0, 0 | 0, 0 | 0, 0 |

Vanilla spreads short kanji names across the plate. The rule depends on glyph count, not letter case: any Latin name of 2–4 letters spreads out, and short NPC names (`TAM`, `Nene`) use the same table. `src/patch_speaker_spacing.py` sets every entry to `0, 0`. `+0xdbc` (the same count) still positions the plate chevron for 5+ glyphs; that is left alone.

Verified on Azahar A (2026-10-18): the `PPP` plate draws without gaps. Ships in the gold `name_input_code.bin` (step 17 of `tools/deploy_name_input_en.py`).

---

## 22. Shared password serials / ウリボー傘 grant

Player cheat sheet: **`docs/password-codes.md`**.

Passwords are **not** ASCII in `code.bin`. `FUN_00132d40` (`0x00132D40`) `strcmp`s the ABC buffer against pack **`0xb000`** (INDX cat 176 sub 0, slots 0–52). Pack **`0xb001`** is the source label only. Shared hit: `+0x88=1`, `+0x94=slot`, `+0x89=0`. Serial/PAK path (`FUN_00598f14`): `+0x89=1`, `+0x8b=1`. Used-bit: `FUN_00257600` / `FUN_002575c4` (8 bytes at save `+0xc`). UI after match: `FUN_001330d8` returns `+0x94`; OptionPassword @ `0x002DB790`.

Vanilla holes all pointed at STRI **24550** `なし` (NLP flag 0). ABC cannot type it. `src/patch_password_serials.py` appends unique STRI rows and retargets INDX only — do **not** rewrite 24550. Hook: `tools/deploy_name_kanji_trb.py`.

Match does not grant. `FUN_0038dc70` (`0x0038DC70`) applies `s32 item_id[53]` @ file **`0x006B6F00`** (VA `0x007B6F00`, `DAT_0038e108`):

| Sentinel / id | Slots | Effect |
|---------------|-------|--------|
| positive | 0–17, 19–22 | `FUN_00390058` present (`0x0404` ids; slot 0 = 355 gloves) |
| `-1` | 18, 23, 30–32 | Riches `FUN_0025959c(..., 100)` |
| `-200` | 24–26 | VISA: items **465/466/467** (heroine `param_5`) + nickname (`FUN_003b82e0` tests slot `0x18`) |
| `-100` | 27–29 | Pia muffler **350 / 352 / 353** (`0x160` imm for Rinko) |
| `-500` (`0xFFFFFE0C`) | 33–40 vanilla | `uxth` junk + **内部** flags |
| `-300` | 41–52 | collab straps (`DAT_0038e11c` + `(slot-0x29)*0xC`) |

Inventory-key split (`cmp r4,#0x21` @ **`0x0038DDA0`**, then `bge` 内部 base):

- slot `< 0x21` → `slot - DAT_0038e10c` = `0x04000614 + slot`
- slot `< 0x34` → `DAT_0038e110 + slot` = `0x04000659 + slot` (内部)
- else → `DAT_0038e114 + slot` = `0x0400066C + slot`

Vanilla ウリボー is PAK-only (no `0xb000` slot). EngPatcher lands `UriboKasa*` on 33–35, then `src/patch_password_uribo.py` writes 465/466/467 over `-500` and changes the compare to `#0x24` so those three use present flags `0x04000635..637`. Slots 36–40 stay 内部. `.rodata` table; no cave. Ships in `deploy_name_input_en.py` / `release/name_input_code.bin`.

内部 names (wiki / success copy, slots 33–40): Colorful Clip, MEDAL Happy Daily Life, all Love Plus mode, all illustrations, card templates, card stickers, all costumes, all 着ボイス.

---

## 23. Heroine family slots and the player-name marks (2026-10-11)

Live name data is `img.bin` package **5508** (223280 bytes at file `0x298FF000`), a raw copy of the resident TOP blob. Loose RomFS `textresource_resident_jpn.trb` is unused at runtime (§0). `tools/deploy_day_counter_en.py` patches the resident, splices that whole blob into pkg 5508 on the bake and both Azahar imgs, and leaves the day suffix at `0x674` as ` Day  ` (6 bytes). `DURABLE_TRBS` writes `release/textresource/` and `release/romfs_overlay/` only; the Azahar loose resident copies were updated to match. `release/**`, `img.bin`, and `ab_test/azahar_instances/` are gitignored, so the commit carries the slot tables, the script rewriter, `rebuild_dbin2`, the XML, and the JSON values. No CIA was rebuilt. A 3DS that already has a CIA keeps the previous package until the next Drop.

### 23.1 Exact C-string surname slots

`replace_exact_cstring` rewrites a string only when the byte before it is NUL (or it is the start of the blob) and the byte after it is NUL. Shorter English is NUL-padded inside the original span. A longer English string is rejected. A hit inside a longer C string is left alone. Longer rows are listed before the bare surname.

Deploy calls `patch_nene_surname_bytes`, `patch_rinko_surname_bytes`, and `patch_manaka_surname_bytes` only. `patch_name_table_bytes` runs those three and then `replace_all` over `NAME_REPLACEMENTS`. `replace_all` plants a NUL in the middle of any longer string that merely contains the key, and it raises when the English is longer (`小早川 凛子` is 16 bytes, `Kobayakawa Rinko` is 17). `patch_img_name_table` also limits itself to `IMG_NAME_REGION` (`0x298FF000`–`0x29908000`, the first 36864 bytes). Leave the live package on the three exact-slot functions.

Each heroine nickname marker is an 18-byte C string: `▲` (3) + a 12-byte inner field + `▲` (3). The inner field is the family-name bytes padded with `＊` (U+FF0A, 3 bytes) out to 12. From resident `0x11f4` those tokens sit on a 20-byte stride (18-byte token + NUL + pad). The assumption used for the three slots below, and not confirmed by naming the ARM function, is that the substituter builds the search key from the live family-name C string (`strlen`, stop at NUL) padded with `＊`. A family name whose byte length is not a multiple of 3 cannot pad to 12 with `＊` and still fit that 18-byte slot.

| Heroine | Family slot | Marker |
|---------|-------------|--------|
| Manaka | `高嶺` (6) → `Takane` (6) at `0x118c` | `▲高嶺＊＊▲` → `▲Takane＊＊▲` (18 exact) at `0x121c` |
| Rinko | `小早川` (9) → `Kobayaka` (8 + NUL) at `0x1194` | `▲小早川＊▲` → `▲Kobayaka＊▲` (17 + NUL) at `0x1230` |
| Nene | `姉ヶ崎` (9) → `Anegasaki` (9) at `0x11a0` | `▲姉ヶ崎＊▲` → `▲Anegasaki＊▲` (18 exact) at `0x1244` |

Fit limits, from `MANAKA_SURNAME_SLOTS` / `RINKO_SURNAME_SLOTS` / `NENE_SURNAME_SLOTS`:

- `高嶺様` is 9 bytes and `Takane-sama` is 11, so that slot and `高嶺選手` are the bare word `Takane`. The JSON values stay `Takane-sama` and `Team-player`. Cast brackets that already have a space are `［Takane Manaka］`. The 15-byte `TOP高嶺愛花` slot is `TOPTakaneManaka` with no space. Given-name slots here are Manaka. The JSON word Aika stays out of the resident.
- `Kobayakawa` is 11 bytes. It fits the youth-page title (`"A Page of Youth: Kobayakawa Rinko"`) and does not fit the family slot, the 18-byte marker, or `［Kobayakawa Hyosuke］` (25 vs 22). `小早川氏` is `Kobayaka`. `▲Kobayaka＊＊▲` is 20 bytes and needs a 21st for the NUL, so it does not fit the 20-byte stride. The spelling Kobayaka is the one that was accepted.
- `姉ヶ崎先輩` is 15 bytes and `Anegasaki-senpai` is 16, so that slot is `Nene-senpai`.

The same-length `Takane` write at `0x118c` does not shift `0x1194`. Short keys `高嶺` / `小早川` / `愛花` / `凛子` / `寧々` stay in `EXACT_NAME_REPLACEMENTS` (whole C string only). A substring swap of `寧々` (6) → `Nene` (4) inside `姉ヶ崎寧々` plants a NUL and truncates the longer name. `小早川` (9) → `Kobayaka` (8) does the same inside `▲小早川＊▲`. `高嶺` and `Takane` are both 6 bytes, so a substring swap would turn the marker into `▲Takane＊＊▲` and would also rewrite `高嶺` inside every longer string. The exact-slot pass is what leaves a Japanese sentence alone.

`code.bin` still has the eight circles at file `0x74291d` and the Japanese surnames at `0x742936` / `0x742940` / `0x74294a`. The only pointers are the VA words at file `0x6e321c`–`0x6e3228`. No word `0x7E321C` and no `MOVW #0x321C` takes that table's address. Leave `code.bin` alone.

Dialogue and the other copies:

- A dialog whose whole text is `高嶺` becomes `Takane` on every stem (`rewrite_manaka_surname_speakers`). A dialog whose whole text is `小早川` or `Kobayaka` becomes `Kobayakawa` on every stem (`rewrite_rinko_surname_speakers`). Script dialogs are length-prefixed, so the nameplate is not held to the 9-byte family slot. The first pass wrote `Kobayaka` there and cut the name on screen (`k000` entry 2, dialog 25); the 2,670 committed `Kobayaka` plates in `rebuild_dbin2` (48 files) were rewritten to `Kobayakawa`. A dialog whose whole text is `姉ヶ崎` becomes `Anegasaki` on every stem (`rewrite_nene_surname_speakers`), both English copies and Japanese base-ROM overlays. Until 2026-10-18 this ran on `a*` stems only, which left `姉ヶ崎` plates in `k050`, `k086`, and `k118`. The committed `rebuild_dbin2` `a*` plates (rewritten at inject time before) and the four in `k050` now carry `Anegasaki` in the files.
- Every route's vanilla nameplate is the family name (`高嶺` 11,828 plates on `t*`, `小早川` 11,845 on `k*`, `姉ヶ崎` 11,836 on `a*`). Manaka's English `t*` scripts had spelled plates with given names. Each dialog that is exactly `Manaka`, `Rinko`, or `Nene` lines up with a vanilla surname plate (34,500 aligned, no exceptions), so the speaker rewriters map them to `Takane`, `Kobayakawa`, and `Anegasaki` (2026-10-18). `assets/scripts` and `rebuild_dbin2` carry the surnames; Gemini `a*` copies get them at inject.
- A Japanese sentence that merely contains the kanji is left alone.
- `src/script_inject.py` runs the rewriters on `rebuild_dbin2`. `apply_nene_marker_to_romfs` (name kept) also rewrites Japanese base-ROM scripts that are not already in the English overlay (including exact `姉ヶ崎` nameplates), and it does not replace an existing English file with the vanilla script. Common tokens that stay Japanese: `▲彼女＊＊▲`, `▲主人公＊▲`, `▲苗字▲`, `▲名前▲`, and the place / choice tokens.
- The four local main TRBs (release, overlay, Azahar A, Azahar B) were rewritten with `rewrite_manaka_marker_in_trb` / `rewrite_rinko_marker_in_trb` and the earlier Nene pass. File size stayed **1115112**. `textresource_config.trb` SIZE stays **1115648**. The rewriter writes the new UTF-8 + NUL at the start of a slot that already fits and leaves the tail. `restore_control_tokens_in_trb` is the wrong tool here: its keep path writes raw + NUL with the original bytelength and can desync flag-0 gaps.
- `assets/textresource/translations.json` keys stay the Japanese source strings. Only values changed, by a surgical replace that kept CRLF. Writing a dump through `Path.write_text(..., newline='\n')` rewrites every line. `CONTROL_TOKEN_RESTORES` maps the old English and Japanese heroine markers onto the live English markers, and maps `▲Last Name▲` / `▲Last name▲` → `▲苗字▲` and `▲First Name▲` / `▲Name▲` → `▲名前▲`. The live English markers are values, not restore keys.
- `--strip-dialog-tokens` still expands markers to plain English and breaks nicknames. Leave it off this path.

A save that already stored the nickname as `高嶺`, `小早川`, or `姉ヶ崎` is not rewritten by the ROM patch. Whether an English sentence now substitutes `▲Takane＊＊▲` / `▲Kobayaka＊▲` / `▲Anegasaki＊▲` was not re-screenshotted. The earlier failure was a key mismatch: `a001` drew `▲姉ヶ崎＊▲` while the family slot was already `Anegasaki`.

Tests: `tests/test_patch_names.py`, `tests/test_patch_textresource.py`, `tests/test_script_inject_layeredfs.py`, `tests/test_deploy_day_counter_en.py`.

### 23.2 Player marks `▲苗字▲` and `▲名前▲` still draw themselves

Nene's diner intro is `script/a000.dbin2`, entry 2, dialog 12:

```text
Um, I'm
▲苗字▲ ▲名前▲.
My pleasure to meet you.
```

The space between the marks is ASCII `U+0020`. The vanilla Japanese line uses an ideographic space `U+3000` (`えっと、▲苗字▲　▲名前▲です。よろしくお願いします。`). Dialog 0 of that entry is `○○○○○○○○`. On a hardware photo of this scene the speaker plate showed the saved speaker name (`KUSU`) and the body still showed both marks. The `姉ヶ崎` on the uniform is painted on the portrait.

These two marks are the player's family name and given name. `translations.json` keeps the key and the value as the Japanese mark, including the joined `▲苗字▲ ▲名前▲`. Putting the English words "Last name" and "First name" in those values would print those words. `CONTROL_TOKEN_RESTORES` exists to put such English words back to these keys.

Resident layout after the surname pass (223280 bytes; same key offsets on `release`, Azahar A, and the vanilla cache):

| Offset | String |
|--------|--------|
| `0x11b1` | `TOP` + eight `○` (speaker-plate placeholder; `0x11b0` is the preceding NUL) |
| `0x11d0` | `▲名前▲` (12 bytes) |
| `0x11e0` | `▲苗字▲` (12 bytes) |
| `0x11f0` | `●` |
| `0x11f4` | `▲主人公＊▲` (18); first of the 20-byte `＊` stride |
| `0x121c` / `0x1230` / `0x1244` | `▲Takane＊＊▲` / `▲Kobayaka＊▲` / `▲Anegasaki＊▲` |
| `0x789c` | `▲苗字▲ ▲名前▲` (25 bytes: 12 + ASCII space + 12). A read at `0x7890` returns `ROUP` because that offset is inside `GROUP`. |

`▲苗字▲` and `▲名前▲` have no `＊` pad. They sit on a 16-byte stride (`0x11d0`, `0x11e0`, then `●` at `0x11f0`), separate from the heroine markers. Each key occurs twice in the resident, and the joined ASCII-space string occurs once. The surname pass did not move them.

Three strings, and two of them already show the typed name:

1. The speaker plate is dialog 0's eight circles. On the photo it filled.
2. Select Data's words "Full Name" are the painted label on FileSelect pkg **5152** (`Vis_Dsel_Data`). The value beside that label is a different widget, `Lyt_Com_DataPlate` @ pkg **5237**, drawn by `FUN_002240f8` (**§12.4.5**). The `push` is at file `0x22410c`; `0x2240f8` is three addressing adds in front of it. Callers are `0x14dca0` and `0x14dd54`. Name path: pack `0x9d02` slot 0, format `"%s %s"`. The two `%s` come from the save object `FUN_001980e4` returns, plus 8, at `+0x0a` and `+0x2c`, when halfword `+8` bit 0 is set. When that bit is clear the formatter uses the single string at `+0x4e`. Empty path: pack `0x9d00` slot 3 `NO DATA`. The same field pair is sprintf'd again at `0x1e6014`, `0x1e6c94`, and `0x1a4ec0`. A full name on Select Data means those save bytes are nonempty. This draw does not read the `▲` marks, and the two `%s` were not traced onto `▲苗字▲` / `▲名前▲`. Profile rows stay 姓 above 名 (**§12.4.4**).
3. The diner sentence still contains both marks when MakeStr copies it. The copy that should replace them with the saved family name and given name did not run on this line.

`MakeStr` (`FUN_005a1ec8`, file `0x5A1EC8`, ARM) measures and copies. It calls the UTF-8 classifier at `0x5A1C98` and does not expand marks. `FUN_005a1dcc` (the prep §21.1 stores on the message widget at `+0x0C`) is `strlen` (`0x200e60`), `memcpy` (`0x317dc`), and that same classifier. A global MakeStr hook stays banned (**§11.1**, **§11.3**): a cave outside `.text` crashed, and a cave in `.text` blanked all text.

Checked for this line, and not the filler:

- `0x256a40` (parent `0x2567a8`, `patch_input_skip_ascii_dakuten.py`) returns 0 unless the first character is 3 bytes, then checks fullwidth `EF BC` / `EF BD`. That is the profile dakuten/sokuon skip.
- Typewriter `FUN_002d544c` is a timer and `DrawText` (**§21**).
- Thumb `0xB40` (`strstr`) has 26 ARM `BLX` callers in this scan. None replaces a dialog `▲` mark. `0x5cf8f4` sanitizes the binary needle table at `0x7be23c`. `0x23ec04` walks pack `0x7000` slot 8 (kana readings).
- `code.bin` has no UTF-8 of `▲苗字▲` or `▲名前▲`, no `DBN2`, and no aligned package id `5508` (`0x1584`). The `SDL2` bytes at file `0xdd5cc` are an ARM instruction. ARM `cmp rn, #0xE2` is absent. Inside `.text` (below `0x690000`) no Thumb `cmp` of `#0xE2` sits within 48 bytes of both a `#0x96` and a `#0xB2` compare, so the triangles are not hardcoded immediates. The keys are loaded from the resident blob.
- The Called-list `*3` walk (`FUN_00147808`, `GetUtf8CharByteLength` at `0x005BF4E8`) is the `づ` bug in **§17.8**.
- The circle/surname pointer table at file `0x6e321c` is not the body-token source.

A stride-3 scan does not explain the photo by itself. `"Um, I'm\n"` is 8 bytes, so a scan of the whole line misses `▲苗字▲` and can hit `▲名前▲`. A scan that restarts on the second line does the opposite. Both marks are on screen. Halfwidth ABC names (**§17.7**) already reach the speaker plate and Select Data, which is evidence of two paths and not a located cause.

The function that should copy the saved names onto these two keys was not found. Leave the keys in Japanese. Leave `code.bin` unpatched. Leave the MakeStr hook retired.

## 24. Dialogue fit and translation QA fixes (2026-10-29)

Fixes for tester reports: words cut in half, missing punctuation, `●` in English, stiff wording, To-Do art and titles, credits. Each subsection gives the cause, the fix, and what was left alone.

### 24.1 Words cut mid-word (talk window and choice buttons)

The talk window and the choice buttons wrap their text in `FUN_005bf750` (file `0x005BF750`), after name marks are filled in. It walks codepoints: below U+0080 is 1 column, anything else is 2 (`？`, `…`, `「`, `▼`), and `\n` resets the count. When a line passes the width it inserts `\n` in front of the character that crossed. The only look-back is the Japanese kinsoku table, so English is cut wherever the column lands ("Guess I have no choi / ce.").

| Caller | Width | Text |
|--------|-------|------|
| `0x0013BC40`, `0x0013E7F4` | 30 | talk window |
| `0x00140EA4` | 28 | choice buttons (up to four 0x80-byte slots) |
| `0x001430xx`–`0x00145Exx` | 18 | Control/Question windows, TRB text, not scripts |

**Choice detection.** An SDL2 command whose `value0` is `0x0001NNNN` with an empty value list names dialog NNNN as a choice option (k142 `まあいいか` / `自分でやれって` are `0x10007` / `0x10008`). Talk commands (`0x24000`/`0x24002`) carry the index as `N << 16` instead. On vanilla this finds ~13,800 options, almost all one line of ≤28 columns; the few longer hits are debug strings (`【DEBUG】…`, `※未使用`).

**Fix:** `src/dialog_wrap.py`, called from `script_inject._copy_script` for every shipped `.dbin2` (CIA and LayeredFS). A dialog the game would cut (a line past its width) is re-flowed at spaces: 26 for choice options (`CHOICE_COLUMNS`, see below), 30 for talk. Name marks count at a budget (`NAME_COLUMNS` 10, Kobayakawa; month 9, day 4, weekday 9, time 8; other marks 16). Hand hyphenation (`spring- \ntime`) joins back to `spring-time`. Dialogs with kana or kanji are left to the game's kinsoku. Unchanged files keep their bytes; source XML / `rebuild_dbin2` are not edited.

A nickname longer than that budget, or a line this pre-wrap did not see, still reaches `FUN_005bf750`. `src/patch_dialog_break.py` (in `deploy_name_input_en.py`) makes the overflow walk back to the previous ASCII space and break there. Japanese lines have no ASCII space, so they keep kinsoku. The cave is `0x0068FEE4`, in the RX pad after the strcat-raw cave (`0x0068FDB4`–`0x0068FEE4`) and before the camera-defaults cave.

Checked on the Gemini-on A deploy: 434,213 talk lines and 12,685 choice buttons, zero words cut.

**Choice buttons show 26 columns, not 28 (2026-11-27).** The game breaks a button at 28, but the button art runs off the right edge of the bottom screen. On hardware k142's 28-column "Head straight to the library" and "Maybe she's in her classroom" showed as "…librar" and "…classroc": column 27 clipped, column 28 gone. The font is not the cause: FNTB 5371 advances ASCII 7 px and every full-width glyph 14 px (5370: 6 / 12), so 28 letters and 14 kanji are the same width. `dialog_wrap.CHOICE_COLUMNS` is 26 (`GAME_CHOICE_COLUMNS` 28 is the game's break); the audit, `ingest_pack`, and the Scripts kit Save gate use 26. A scan before the change found ~195 shipped choice lines at 27–28 columns; inject now re-breaks them onto a second line.

**Not fixed (needs shorter text):** ~190 choice options wrap to 3+ lines (a button visibly holds 2), and ~1,400 talk boxes reach 6–8 lines where Japanese never needs more than 5. Both are long source lines, mostly Gemini.

### 24.2 Glyphs the dialog font cannot draw

Dialogue uses the game's own bitmap font, `img.bin` entries **5370** (12×13) and **5371** (14×14), type `FNTB`: a 16-byte header, then 12-byte records `{code u32, size u16, x u8, advance u8, offset u32}`, 3,905 glyphs, 4 bpp. Codes above U+007F are keyed by their UTF-8 bytes packed big-endian (`0xefbfa5` = U+FFE5). It has all printable ASCII (space has no glyph; the renderer just advances) and the Japanese punctuation, and every glyph has ink. It has no `—` `–` `〜` `♥` or accented Latin.

`dialog_wrap.fit_font` runs before the wrap: `—` → `―` (U+2015, the dash the hand-made scripts use), `–` → `-`, `〜` → `～`, accented letters → their base letter (NFKD; `×` `÷` kept), and a typed-out backslash-n → a real break. That covered ~812 Gemini dialogs (749 `—`) and 11 Manaka lines (`señor`, `Ponpokorīn`, `Gyōja`). Vanilla Japanese uses nothing outside the font.

Text-level missing end punctuation is ~0.1% in every layer and is mostly choice options without a period by design. About 15 human talk lines lack a final period; those need hand edits.

### 24.3 `●` is the player's "I"

`●` in the scripts is a run-time key like `▲苗字▲`: resident TRB `0x11f0`, next to `▲名前▲`/`▲苗字▲`/`▲主人公＊▲`, with the values `TOP俺` / `僕` at resident `0x1594` / `0x1598` (still Japanese in the EN resident). English that keeps `●` shows 俺 or 僕.

Human scripts never kept it (0 of 3,797 lines). Gemini did in 1,300 XML lines (3,583 counting every pack), because `gemini_translate.MARKER_RE` protected `●` as a marker. Gemini also often read it as the heroine or "you" ("Yeah, you're surprised too, huh, ●" for `●もびっくり`).

Fix:

- `src/gemini_translate.py`: `●` is no longer a marker. The prompt says it means "I". Output that still has `●` is rejected (`kept_pronoun`) and retried with that note.
- `tools/translate_heroines_gemini.py fix-pronoun` re-translated the 1,300 lines from the JP with the scene as context and wrote each stem to its XML and to every `dbin2/<pack>/` slot it already ships in (some `a15x` stems ship in NLP_01/NLP_02 although the vanilla cache lists them only in `script`, so `rebuild_dbin2_from_xml.py --vanilla-bin` would skip them). Pronoun-only lines (`●？`, `……●!?`) became `Me`.
- `tools/ingest_pack.py` now warns when a translated line keeps `●`, not when it drops it. README, the volunteer page prompt and §20.4 say to translate `●`.
- `save_json` in the tool writes through a temp file and `os.replace` with retries: `translations.json` (~7 MB, rewritten per script) once failed with Windows EINVAL while another program held it.

### 24.4 The heroine's name where English says "you"

The heroine marks (`▲Takane＊＊▲`, `▲Kobayaka＊▲`, `▲Anegasaki＊▲`, JP forms in Gemini) fill with the player's nickname, often "Takane-san". Japanese uses the listener's name where English says "you", and lines like "I'm sure Anegasaki-san will look great" are spoken to her face.

- **Gemini:** `fix-address` redoes spoken lines (not parenthesized monologue) that use her mark as subject, possessive or object, plus "What/How about <mark>?" (`▲小早川＊▲は？` = "And you?"). It passes `optional_markers=HEROINE_MARKERS` so the model may drop her mark for "you"; every other mark is still required. 255 lines redone, 0 rejected, e.g. "I bet you'd make a great mom, ▲姉ヶ崎＊▲." The 45 still flagged are correct: the player talking about her to someone else. The six Rinko `▲小早川＊▲は？` lines are "What about you, ▲小早川＊▲？" (Gemini Nene and Manaka already said "how about you").
- **Human scripts:** not machine-edited. `docs/proofreading/human_tone_review.csv` lists 236 lines (73 Manaka, 87 Nene, 74 Rinko, 2 common) for proofreaders: the same pattern plus stiff "I've arrived" (`p000` `よし、着いた。` → "All right, I've arrived.").

### 24.5 Wording and spelling normalized across layers

| Problem | Fix | Where |
|---------|-----|-------|
| "I'm a library committee", "as a library committee" (図書委員 as a person) | "… library committee member"; 図書委員さん → "Mr. Librarian" | 22 human (`a050`, `k000`, `k001`, `k050`), 7 Gemini; meetings and "on the library committee" untouched |
| "Dexies", "Dexy's", "Dixies" (デキシーズ) | **Dixie's**; "the Dexies" → "Dixie's" except before a noun ("the Dixie's part-time job") | 7 UI strings (incl. Beautification Week description), Manaka `t970`, Gemini scripts + cache, 3 Gemini Nene SMS |

Gemini edits go to the XML, to every pack slot, and to `assets/gemini_heroines/translations.json` so a later run does not restore the old wording.

### 24.6 To-Do textures (pkg 5253) and headers (pkg 5575)

- **Japanese labels on the To-Do screen** (`期限` Deadline, `成功条件` Success Condition, the select prompts, `あと1日`): `deploy_todo_en.py` packs all 17 `Quest.check` masters, but `deploy_todo_hist_en.py` ran after it in the bake and rebuilt 5253 from vanilla with three rendered labels. `deploy_todo_hist_en.py` is deleted and removed from the bake list. The masters fit: 32 KB zopfli in a 41 KB slot.
- **"Deep fried" headers** (`History`, `To-Do List`): `deploy_todo_en.py` also rendered blue ETC1A4 text into 5575 (hard alpha, wrong font), which `deploy_schedule_header_en.py` (Zhoumaru masters) normally paints over later in the bake. A standalone re-run left the render. `deploy_todo_en.py` no longer touches 5575 (`test_todo_no_longer_writes_the_header`, same as the mail-home fix).
- Re-running one deploy against a finished bake must also re-run every later writer of the same package: after the schedule header, `deploy_myroom_options_en`, `deploy_map_hub_en`, `deploy_minigame_hub_en` (all write 5575). Deploys also splice into Azahar **B**'s `img.bin` when it exists.

### 24.7 Badge credits

`src/patch_title_engpatch_info.py` `CREDITS`: `[Developers]` (was Software Engineers); `[Translation]` (2026-11-14) is Armando Esteban Quito (`a000`) and Dnnz.Cstr (`k007`); `[QA & Proofreading]` adds Lieutenant Dan (README contributors table: Proofreading); Pioneer Legacy roles merged into `[Translation & Editing]` (+ Proofreading, Text & Strings, New Script, Later Passes), `[Hacking & Tools]` (+ Script Integration) and `[Graphics]`. The box is 55 of `MAX_BOX_LINES` 64. A role costs 3 lines (blank, heading, names at `LINE_WIDTH` 26).

### 24.8 BONUS! Riches digits

Detail in §12.4 ("BONUS! Riches amounts in ASCII", beside the Web weather notes): `src/patch_bonus_digits.py` makes `FUN_0056f930` fetch pack `0x0100` slot digit + 17 (ASCII `0`–`9`) instead of slot digit (`０`–`９`), so "５ ０ Riches" draws "50 Riches". Its only caller is the popup setter `FUN_002ef9fc`.

### 24.9 Rebuild notes

- TRB-only rebuild without repacking images: `python tools/rebuild_bake_img.py --skip-pack --skip-deploys` (regenerates the TRB from `translations.json`, syncs the overlay, rebuilds `release/name_input_code.bin`). It marks the bake stamp stale, so the next Drop packs from scratch.
- Edit `assets/textresource/translations.json` with its own format (1-space indent, CRLF) or the diff rewrites every line.
- Shell heredocs mangle `\b`, `\n` and `\s` in inline Python; write edits with a file or an editor.

### 24.10 Generated-choice needles `▲生成選択肢Ｎ▲`

A talk line that is only `▲生成選択肢１▲。` (a142: the player calls out a generated form of address; the same key is the dish on date menus) was still drawing the placeholder.

Vanilla main TRB STRI **389–394** are those six needles, 24 bytes each, in the control-token dictionary with `▲デート場所▲` and `▲メニュー▲` (indices 370–408). `code.bin` does not contain the bytes. Scripts keep the Japanese needle, and the game replaces a match with the choice it just generated. `translations.json` had mapped each needle to `▲Raw`, so the rebuilt slots were flag 1 and 6 bytes. The dialog still contains `▲生成選択肢１▲`, the lookup misses, and the placeholder is spoken.

The values are the keys again. `test_translation_values_keep_japanese_control_tokens` locks all six. The rebuilt main TRB is **1115556** bytes; slots 389–394 are flag 1, length 24, the Japanese token, and `textresource_config.trb` SIZE matches. The resident copy (28-byte stride at file `0x1378`: 24-byte token, NUL, 3 pad) was already the Japanese needle and was left alone.

LayeredFS copies of the main TRB and config (Azahar A, Azahar B, and `%AppData%\Azahar`) were updated from that rebuild. Fully quit Azahar so it reloads. A CIA already installed keeps the old table until the next Drop. Do not translate these six keys, and do not replace a script line that is the token with English words.

---

## 25. Patcher operations reference (moved from the root README, 2026-11-27)

The root `README.md` now covers only getting started and common problems. The build detail that used to live there is here.

### 25.1 What Drop CIA does

Drop in a **decrypted** dump (`.cia` or `.3ds` / `.cci`) and it will:

1. **Verify** the dump (SHA-1) before touching anything
2. **Wipe `out/`, `release/`, and `cache/`** completely, then recreate them empty. That deletes the previous CIA, logs, `out/extdata_backup/`, gold bake, TRB overlay, name-input `code.bin`, the vanilla RomFS extract, and the PNG pack cache. The A/B Azahar copies in `ab_test/azahar_instances/` are left in place. `python src/patch_cia.py` on its own does not do this wipe
3. **Reject encrypted dumps** — decrypt yourself first (GodMode9, Batch CIA 3DS Decryptor, etc.)
4. **Inject English scripts** — layered: contributor reviews in `assets/script_contrib/` (always, when present), Manaka `t*` + common `p*` from `rebuild_dbin2/`, plus community ~28% Rinko/Nene stems (ex-NLPPATCH, also in `rebuild_dbin2/script/`; see `assets/nlppatch/`) via `src/script_inject.py`. After the gold-bake question, Drop asks **Include Gemini Nene, Rinko, and SMS?** The default is no, which keeps the community Nene and Rinko layer and Japanese phone messages. Answering yes sets `NLPP_INCLUDE_GEMINI_NENE=1` and injects the unreviewed machine pass for both routes, plus SMS, from `assets/gemini_heroines/`. A contributor file for a stem wins over that Gemini copy.
5. **English heroine names** — rewrite dialog tokens (`▲高嶺＊＊▲` → `Takane`, etc.) and patch UI name tables in `textresource_resident_jpn.trb` / `img.bin`
6. **Inject Profile name-input `code.bin`** from `release/name_input_code.bin` when present (romaji keyboard, Called-name list, Message Speed, US date order, AM/PM on the home clock, title-loop guard, My Camera Restore Default, Communication Settings StreetPass). Older single-pane `--patch-code` is still available and is **not** this stack
7. **Inject gold UI** from `release/bake_img.bin` when present (PNG pack + menu chrome + English mini-game screens + CESA + day-counter). Phone-message bodies in that bake stay Japanese. The Gemini yes above splices English SMS into a copy of `img.bin` instead of replacing the published bake.
8. **Apply TRB overlay** from `release/romfs_overlay/` when present
9. **Rebuild** a decrypted **CIA** for FBI / Azahar / Citra (even when the input was `.3ds`) at `out/NewLovePlusPlus-EN.cia`. A Luma LayeredFS folder is **not** built ([`layeredfs-investigation.md`](layeredfs-investigation.md))
10. **Clean** `out/` to the CIA + `log.txt` (SpotPass Watcher #28 is baked into `code.bin`)
11. **Append a PATCH SUMMARY** to `out/log.txt` (same file as the image-pack report and gold-rebuild summary; `--no-log` / `NLPP_NO_LOG=1` to skip)

| Included assets | Approx. count |
|-----------------|--------------:|
| Finished dialog scripts (XML → `.dbin2`) | 230 XML in `assets/scripts` → 753 `.dbin2` across `NLP_01` / `NLP_02` / `script` |
| Unique EN UI PNG masters (`IMAGE_MAP`) | **1765** in **101 / 101** folders |
| Chrome subset (site “UI textures”) | **564** in **25 / 25** folders |

PNG counts are **audited English masters present** (deduped by stem under `assets/images/`, prefer `.check`; recounted 2026-10-20). Not a percent of every BCLIM in vanilla `img.bin`. Chrome = the 25 folders `tools/export_progress_metrics.py` posts as UI textures. Full mapped pack is what gold bake packs. All 101 `IMAGE_MAP` keys have an asset folder (`intro111` / `intro203` / `intro304` are sparse dumps).

Title ID: `00040000000F4E00`

### 25.2 Why this rebuilds a CIA

Most 3DS mods ship as a Luma LayeredFS folder. You copy the changed files to `sdmc:/luma/titles/<titleid>/`, the stock install or cartridge stays untouched, and a bad mod is removed by deleting the folder. That became the usual path because a lot of games store textures and text as loose RomFS files, a public mod page can host those files without hosting the game, and rebuilding a CIA means unpacking the RomFS, rebuilding its hash tree, and reinstalling through FBI.

This project started from the other problem: images, dialog, and `code.bin` each had their own patch, and nothing required them to be the same game. Copying one of them left English names and script on Japanese menus. Drop CIA injects the gold `img.bin`, the script and TRB overlay, and `name_input_code.bin` together, and it stops if the bake is missing instead of emitting that half-English title. A LayeredFS folder of whichever piece you happened to have would still have been those separate routes.

The English release is also its own installable title, which a loose overlay does not produce.

- **HOME menu, region, and product code live in the CIA.** Vanilla shows ニューラブプラス＋, region Japan, product code `CTR-P-BLPJ`. LayeredFS does not rewrite the SMDH or the NCCH header. The rebuilt CIA sets the English title **New Love Plus+**, a USA region lock by default, and product code `CTR-P-BLPE`. The title ID stays `00040000000F4E00`, so existing saves still match. Other regions: `--cia-region japan|europe|free`.
- **Extra Data has its own SMDH.** System Settings > Data Management > Extra Data does not read the ExeFS icon. It shows the `icon` file inside the extra data, which the game writes once, from img.bin entry 5376 (type `ICN `, a raw SMDH titled `NEWラブプラス＋`), when it first creates its extra data. The patcher rewrites that entry's title slots to **New Love Plus+** in the img.bin copy it injects, at the same size and offset, and leaves the gold bake alone. Extra data that already exists keeps its old name. On Azahar that icon is a plain SMDH file, so `tools/patch_extdata_icon.py` renames it in place, together with the LayeredFS img.bin, and the A/B and combined deploys run it. On a real 3DS the SD copy is encrypted: deleting the extra data to pick up the new name also deletes the photos, DLC, and SpotPass data stored there.
- **Menus are one archive.** UI chrome sits inside `img.bin` (about 680 MB), so a LayeredFS copy of the English UI is still that whole file. Drop CIA deletes `release/` at the start of every build and packs a new `release/bake_img.bin` before inject.
- **FBI, Azahar, and Citra install a CIA.** A dropped `.3ds` / `.cci` is rebuilt into the same CIA at `out/NewLovePlusPlus-EN.cia`. Drop CIA no longer writes a Luma LayeredFS folder, because it white-screens on real hardware ([`layeredfs-investigation.md`](layeredfs-investigation.md)).

The git repo still does not contain a dump. You bring your own decrypted CIA or `.3ds`. `release/bake_img.bin` and the finished CIA are generated on your machine (or fetched as a bake by collaborators) and are not committed.

### 25.3 Sharing a build (skip the cold PNG pack)

`release/bake_img.bin` is **gitignored** (too large for GitHub). Assets under `assets/` **are** in the repo.

**Preferred:** push/merge to EngPatcher **`main`** → **nlpp-gold-maker** Ubuntu runner builds `release/` and updates GitHub Release tag `gold`. See [`infra/README.md`](../infra/README.md). Collaborators:

```bash
python tools/fetch_release_bake.py --tag gold
# default repo: czyrustuazon/nlpp-gold-maker
# or: set NLPP_GITHUB_REPO=other-owner/nlpp-gold-maker
```

Manual handoff still works:

1. Clone / zip this repo (includes `assets/`, scripts, tools).
2. Also give them your finished **`release/`** pack:
   - `release/bake_img.bin` — English UI bake
   - `release/romfs_overlay/` — TRB overlay
   - `release/textresource/` — optional but useful
3. They supply **their own** matching dump.

Running the drop bat deletes that copied `release/` and packs again from `assets/`. To inject a bake already on disk, run `python src/patch_cia.py` (that command does not wipe `out/` or `release/`).

Do **not** ship the game dump, `cache/`, `out/`, or `*.bak_pre_*` sidecars. CIA patching stays on **Windows**.

### 25.4 Gold bake on every Drop CIA

**Drop CIA wipes `out/`, `release/`, and `cache/` first,** then downloads the published GitHub gold bake. If that Release is missing or GitHub cannot be reached, it packs from this tree and re-extracts a full RomFS (`Plus/` included) from the dropped ROM. `PATCHER_RELEASE` is **`v1.0.0-rc5.6.1`** on main. `CIA_TITLE_VERSION` is **13**. `NLPP_USE_PACK_CACHE` does not survive that wipe. `set NLPP_SKIP_GOLD_FETCH=1` skips the download and packs locally. `set NLPP_REUSE_BAKE=1` skips the stamp check on a leftover local bake. `rebuild_bake_img.py --skip-pack` does **not** refresh the PNG fingerprint when PNGs changed, and it does not wipe `out/`, `release/`, or `cache/`.

The drop bat then runs:

```bash
python tools/rebuild_bake_img.py --rom path\to\game.cia   # or .3ds / .cci
```

That regenerates bake + TRBs from sources. A cold pack is typically **about 40 minutes to 2 hours**, depending on hardware (historically ~16h sequential zopfli). Empty-block-first + `--pkg-workers` + zopfli undershoot pad; see §12.5.3. The console keeps one bottom line: the overall percent (PNG pack, then each chrome script, then the CIA step), the file in progress, and the elapsed time. Each ``[tag]`` line has its own color.

- Vanilla RomFS is re-extracted from the dropped ROM into `cache/vanilla_from_rom/` (full tree, including `Plus/`). A slim cache is refused.
- Resume after pack finishes: `python tools/rebuild_bake_img.py --skip-pack` (from **repo root**).
- Drop CIA refuses `NLPP_WITH_IMAGES=0` (no incomplete patches). For a scripts-only test CIA, run `python src/patch_cia.py --no-images` by hand.

Details / pitfalls: §15.

### 25.5 Known dumps (SHA-1)

Known New Love Plus+ dumps. Encrypted hashes may still match the allowlist but are **rejected** at the crypto gate:

```
a9fbd2e6d790b6cb6194f7820e1a71f597160f2b  # encrypted CIA (decrypt first)
811d2f0f72c2a1437997256f30b18fbb2dea6cda  # decrypted CIA
6af1751f8b4f9d074311f3a7cf2b5d3c5e807cc8
d138d92fd9d522827cb9665bc2c954f1e8ba1f92  # decrypted full .3ds
6428e72eefec31d19282d2c7f0cb5082723a3206  # encrypted trim .3ds (decrypt first)
```

Many other decrypted CIAs will fail the hash check (by design). Use `--expect-sha1 <hash>` to require one specific dump, or `--skip-hash` to bypass (not recommended).

### 25.6 Requirements detail

- `py -3 -m pip install -r requirements.txt` installs Pillow, numpy, zopfli, **etcpak**, PyYAML via `dev/requirements.txt` — the drop bat runs this first.
- First run verifies vendored `tools/cia/` bins (`3dstool` / `ctrtool` / `makerom` / `seeddb`); downloads only if a bin is missing.
- UI glyph font is bundled: `assets/fonts/MPLUS1p-Regular.ttf` (SIL OFL).
- This patcher does not ship `decrypt.exe`.

### 25.7 Outputs and cleanup

| Path | Description |
|------|-------------|
| `out/NewLovePlusPlus-EN.cia` | Patched **decrypted** CIA — install with FBI, or open in Azahar/Citra |
| `out/log.txt` | One log for the run: image-pack report, gold rebuild, and PATCH SUMMARY |
| `release/bake_img.bin` | Gold UI `img.bin` (preferred by drop-bat / `patch_cia`) |
| `release/romfs_overlay/` | Durable RomFS overlay (TRBs); auto-applied if present |
| `release/textresource/` | Durable TRB / translation work |
| `cache/new_img.bin` | Optional PNG-pack scratch (incomplete vs gold) |
| `cache/vanilla_from_rom/` | Vanilla RomFS extracted from a dropped ROM when needed |

Before that build starts, Drop CIA deletes **`out/`, `release/`, and `cache/` completely** (previous CIA, patch log, `extdata_backup/`, gold bake, overlay, name-input `code.bin`, vanilla RomFS extract, PNG pack cache) and recreates them empty. `ab_test/azahar_instances/` is not part of that wipe. After a successful patch, `out/` is cleaned again to **the CIA + `log.txt`**. Large intermediates (unpacked packages, extracted CXI/RomFS, duplicate `img.bin` copies) are deleted **as soon as each step finishes**, not only at the end. Pass `--keep-work` to `patch_cia.py` to retain scratch from that inject step; it does not skip the Drop CIA wipe. Towano Watcher #28 (SpotPass) ships in `release/name_input_code.bin`; there is nothing to paste.

Hand-built LayeredFS folders for emulator tests (`--layeredfs-out`, and why they need this repo’s `code.bin`): [`layeredfs-investigation.md`](layeredfs-investigation.md) → *Emulator LayeredFS folders*.

### 25.8 Pipeline (what runs under the hood)

```
decrypted .cia  OR  decrypted .3ds/.cci
  → SHA-1 check
  → crypto gate (refuse if still encrypted)
  → extract CXI (ctrtool contents / 3dstool partitions)
  → extract RomFS (3dstool)
  → inject rebuild_dbin2/*.dbin2 into script/bin/{NLP_01,NLP_02,script}/
  → name patches (plain Takane/Rinko/Nene in scripts + resident/img tables)
  → inject gold bake img.bin + romfs_overlay TRBs
  → rebuild RomFS → CXI → CIA (makerom, decrypted)
  → append PATCH SUMMARY to out/log.txt
  → clean out/ (keep the CIA + log.txt)
```

CLI example (cartridge dump → English CIA):

```bash
python src/patch_cia.py --cia "C:\path\to\00040000000F4E00_v00.3ds" --out "out/NewLovePlusPlus-EN.cia"
```

**Heroine names**

- Finished XML under `assets/scripts` uses plain **Takane** / **Rinko** / **Nene** (not `▲高嶺＊＊▲`). Player tokens like `▲主人公＊▲` are unchanged.
- At patch time, `src/patch_names.py` also rewrites any leftover tokens inside `.dbin2` and patches the resident TRB + `img.bin` name table.
- Standalone: `python src/patch_names.py --romfs path\to\romfs`, `python src/patch_names.py --xml assets/scripts`, `python src/patch_names.py --dbin rebuild_dbin2`
- Skip with `--skip-name-patches`. For LayeredFS without a full UI pack but with the name table: `--name-img`.

**Player name UI (`code.bin`)**

- **Default (gold / Drop CIA):** inject `release/name_input_code.bin` from `deploy_name_input_en.py` — romaji Profile keyboard, Message Speed, title-loop null-pane guard (§17 / §21). Bake always rebuilds it from vanilla.
- Older opt-in `--patch-code` only rewrites `SetNameCharsToPanes` / clear / backspace so the whole name draws in one pane (max still 8). It is **not** the name-input stack.
- Standalone (legacy): `python src/patch_code.py` (uses `cache/vanilla_from_rom` or sibling dump) or `python src/patch_code.py path\to\code.bin`
- LayeredFS installs `code.bin` next to `romfs/` (Azahar/Luma ExeFS overlay).
- CIA builds unpack/repack ExeFS via `3dstool`.

**Encryption notes**

- Input must already be **decrypted** (`Crypto Key: None`). Encrypted dumps are refused.
- Output is a **decrypted** CIA — correct for CFW and emulators.
- True retail NCCH re-encryption is **not** done here; use Decrypt9WIP *CIA Encryptor (NCCH)* on a console if you specifically need that.

**UI bake (gold `img.bin`)**

- Put translated UI PNGs under `assets/images`.
- **Gold path:** `python tools/rebuild_bake_img.py` → `release/bake_img.bin` (+ `release/name_input_code.bin`). PNG pack + main TRB from `assets/textresource/translations.json` + ordered `deploy_*` chrome (Options / menus / Confirm / softkeys / multiwin / gallery / UI buttons / keyboard tabs / Title / CESA / …) + SMS + day-counter + overlay + Profile name-input `code.bin`.
- No sibling dump needed: pass `--rom game.cia|.3ds|.cci` (drop-bat does this automatically).
- Drop-bat **downloads the published gold bake** first. It runs a full local rebuild only when that Release is missing or unreachable (or `NLPP_SKIP_GOLD_FETCH=1`), then patches the CIA.
- Drop-bat / `patch_cia.py` **prefer `release/bake_img.bin`** when present; inject `release/name_input_code.bin` when present.
- **Cold PNG pack** is CPU-bound exact-zlib (§12.5.3): empty-block-first + `--pkg-workers` + zopfli empty-block pad. Watch live ``[timer]`` elapsed / heartbeat lines. Expect roughly **40 minutes to 2 hours** depending on hardware (historically ~16h sequential zopfli). Warm `cache/img_pack/` re-packs take minutes, but only for manual `rebuild_bake_img.py` runs: Drop CIA deletes `cache/` first, so its local packs are always cold.
- Resume deploys only: `python tools/rebuild_bake_img.py --skip-pack`.
- Optional PNG-only scratch: `cache/new_img.bin` via `pack_images` / `NLPP_REPACK_IMAGES=1` — incomplete vs gold; does not refresh bake.
- Scripts-only: `python src/patch_cia.py --no-images` (Drop CIA refuses `NLPP_WITH_IMAGES=0`).
- Parallel convert: `--workers` / `--image-workers`. Fine-tune opt-in: `--fine-tune` / `--image-fine-tune` (very slow).
- Exact-length zlib for compressed ARCs: `src/exact_zlib.py` (§12.5 / §15).
- The drop bat does **not** mutate your RomFS dump in-place.

**Main Menu vs submenus**

| Screen | Package | Notes |
|--------|---------|--------|
| Main Menu **rows** + Eng Patch badge | **5261** `Title.arc` | `deploy_title_engpatch_en.py` (replaces labels-only `deploy_title_main_menu_en.py` in bake) |
| Gallery / Communication / Data Management homes | **5244 / 5241 / 5242** | `deploy_msel_menus_en.py` |
| Gallery girl-select / multiwin headers | **5153** / **5237** | `deploy_gallery_common_en.py` / `deploy_multiwin_headers_en.py` |
| Softkeys Back / Next / Confirm / Quit / Restore Default | **5238** | `deploy_softkey_back_next_en.py` + `deploy_confirm_btn_en.py` + `deploy_softkey_quit_en.py` + `deploy_softkey_defaults_en.py` |
| Options chrome | **5245** | `deploy_msel_options_en.py` |
| In-room Options overlay | **5380** + **5575** | `deploy_myroom_options_en.py` (`optn_tex_*`, Zhoumaru) |
| Password entry window | **5251** `OptionPassword.arc` | `deploy_optionpassword_en.py` (`Pass_Win01`) |
| Password entry header | **5245** | `Password Input` (`Plate_Text03_05`) |
| Boot CESA warning | **90** | `deploy_cesa_en.py` (not auto PNG-pack) |
| Profile name-input (romaji) | ExeFS `code.bin` | `deploy_name_input_en.py` → `release/name_input_code.bin` |
| “Main Menu” title string | **5261** `Title_menu_word` | Render gray EN (do not pack Zhoumaru RGB dump) |

### 25.9 SpotPass in the CIA

The English CIA ships 「とわのウォッチャー」第28号 inside `code.bin` (`src/patch_spotpass_skip.py` + `src/patch_spotpass_embed.py`, §16.7–§16.8). After a save loads, the game takes that issue through its normal apply path once: Watcher, city voices, and outing/date/meal info.

SpotPass is **not** the in-game **Communication** menu (Girlfriend Comm / Business Card / Wireless Battle are StreetPass / local wireless). Enoshima is already on the cart (script `t146`, extra data `00000f4e`) and has nothing to do with SpotPass.

`tools/build_spotpass_inject.py` still builds a BOSS-shaped `extdata/…/00000321/boss/info.dat` for RE and emulator experiments. The English CIA does not use it. See [`tools/spotpass/README.md`](../tools/spotpass/README.md) and §16. [`spotpass-rebuild.md`](spotpass-rebuild.md) covers rebuilding the service so new issues can go out.

### 25.10 Azahar a/b testing (devs / agents)

Dual isolated Azahar user dirs for LayeredFS experiments (no fighting roaming AppData):

```powershell
.\ab_test\make.ps1 instances
.\ab_test\make.ps1 deploy-a    # default: name-input stack → instance A
.\ab_test\make.ps1 save-nene   # shared Nene title save → A and B
.\ab_test\make.ps1 launch-a
.\ab_test\make.ps1 restore-a
```

Full guide: [`ab_test/README.md`](../ab_test/README.md). Paths: an Azahar checkout next to this repo (`..\azahar`) and MSYS2 at `C:\msys64` are found automatically; otherwise copy `ab_test/paths.local.ps1.example` → `ab_test/paths.local.ps1` or set the `NLPP_*` variables listed there. Name-input RE: §17. Policy: §18.

### 25.11 Companion site progress bar

The bars on [newloveplus.loc.moe](https://newloveplus.loc.moe) are the committed file `src/data/progress.json` in the site repo. Recount here with `python tools/export_progress_metrics.py`, then run `node scripts/import-progress.mjs` in the site repo and commit the result. The site does not read a live progress endpoint, and the old admin panel is gone. `src/report_progress.py` and `.\ab_test\make.ps1 progress` still know the old POST; that route is no longer on the site.

Use **564** (chrome) or **1765** (all mapped UI masters) from §25.1. `images_ui.ui_png_masters_total` in the export is the chrome subset.

### 25.12 Voice-hint bubbles: why they stay romaji

Each Love Plus mode bubble is tied to a Japanese reading, and that reading is the only thing the game listens for. The bubbles live in `img.bin` package 4073 (`keyword_stringu_*.lmb`). Each one is paired, row for row, with a katakana reading in `keyword_strings_*.lmb`, and the mic matches your speech against that katakana. An English bubble would tell you what she means but not what to say. Accepting English speech would mean changing the recognizer's vocabulary, which is the voice-to-text side of the game.

### 25.13 Workbench ingest (maintainers)

Script packs (`nlpp-contrib-….json`) apply with:

```bash
python tools/ingest_pack.py path\to\nlpp-contrib.json
python tools/ingest_pack.py path\to\nlpp-contrib.json --apply
```

The first command only reports. `--apply` writes a line only when the volunteer changed it and the repo line is still the Japanese baseline they edited. A script that already has English on that line is listed as a conflict and left as-is. `--force` replaces those conflicts. Nickname tokens (`▲…▲`, including an unclosed `▲`) must keep the same multiset. A drop in `※` or `▼`, or an edit to a circle / punctuation placeholder, rejects the pack and writes nothing. A `●` count change is a warning.

Writes land in `assets/scripts/<stem>.xml` and the matching `rebuild_dbin2/<pack>/<stem>.dbin2`. A stem Gemini already translated is left alone: the review is written under `assets/script_contrib/` instead, and Drop CIA includes that file on its own, ahead of the Gemini machine pass. A stem that exists only as `.dbin2` also gains an XML file. Review the diff, then run Drop CIA. This command does not bake.

Strings packs are not applied by `ingest_pack.py`. The HTML templates under `tools/localization_workbench/` are not built yet. Rebuild the kits with `python tools/sync_workbench.py`; the images tab was removed, and UI masters stay in `assets/images/`. Kit sources, pack schema and the rest of the rules: §20.

### 25.14 Repo layout

```
Drop CIA or 3DS Here to Patch.bat   ← only end-user entry point
README.md
LICENSE                          MIT for this project's own code
.env.example                     copy to .env (progress-bar token; gitignored .env)
docs/technical.md                RE notes (§15 gold bake, §16 SpotPass, §17 name-input, §18 a/b, §25 patcher ops)
.github/CONTRIBUTING.md          how to pick up a task, commit signing
.github/CODE_OF_CONDUCT.md
requirements.txt                 Drop CIA installs this first (`py -3 -m pip install -r`)
dev/requirements.txt             runtime pins (Pillow, numpy, zopfli, etcpak, PyYAML)
dev/requirements-dev.txt         pytest
ab_test/
  README.md                  Azahar dual-instance workflow
  make.ps1                   .\ab_test\make.ps1 instances / deploy / launch / restore
  Makefile                   make -C ab_test <target>
  setup_azahar_instances.ps1
  paths.local.ps1.example    → paths.local.ps1 (gitignored)
  azahar_instances/{a,b}/    portable Azahar + saves (survives a CIA wipe)
  patches/azahar-openlinkfile.patch  Azahar OpenLinkFile clone (`build-azahar`)
  saves/nene/                local Nene title save, gitignored (`.\ab_test\make.ps1 save-nene`)
assets/
  scripts/                   finished DBIN2 XML
  images/                    finished UI PNGs (+ editor sources)
  textresource/              translations.json (source for main TRB rebuild)
  fonts/                     MPLUS1p + OFL (UI deploy glyph font)
src/
  patch_cia.py               CIA extract → inject → rebuild (decrypted input only)
  patch_names.py             heroine names (dbin2 / resident TRB / img.bin)
  patch_code.py              single-pane name draw (ExeFS code.bin)
  patch_input_*.py           Profile name-input code.bin patches (§17)
  pack_images.py             PNG → img.bin
  exact_zlib.py              exact-length zlib/zopfli for ARC slots
  extract_vanilla_from_rom.py  vanilla img/TRB from dropped ROM
  darcutil.py / bclimutil.py / image_map.py
  setup_tools.py             verify vendored CIA bins (no decrypt.exe)
  drop_zone.ps1              WinForms drop window
tools/
  rebuild_bake_img.py        regenerate bake + TRBs from sources
  deploy_*.py / restore_*.py / import_azahar_save.py / rebuild_test_cia.py
  build_spotpass_inject.py   optional BOSS info.dat (RE only; Watcher #28 is baked in)
  spotpass/                  archived BOSS dump + README
  nlpp-tools/                vendored img.bin helpers (kiwiz/nlpp-tools)
  cia/                       3dstool / ctrtool / makerom / seeddb (see CREDITS.md)
rebuild_dbin2/               finished English .dbin2 scripts
assets/gemini_heroines/      optional Gemini Nene, Rinko, and SMS (Drop asks; default no; NLPP_INCLUDE_GEMINI_NENE=1)
release/                     gold bake + TRB overlay; Drop CIA deletes this folder before each build (binaries gitignored; §15.5)
cache/                       PNG scratch + vanilla_from_rom (gitignored; Drop CIA deletes this folder on every from-scratch build)
out/                         Drop CIA deletes this folder before each build; the run then writes the CIA and log.txt (gitignored)
```

Finished `.dbin2` scripts used at patch time live in `rebuild_dbin2/` (generated from `assets/scripts`).

### 25.15 Advanced CLI

```bash
# Tool setup
python src/setup_tools.py

# Rebuild gold bake (from repo root)
python tools/rebuild_bake_img.py
python tools/rebuild_bake_img.py --rom path\to\game.cia
python tools/rebuild_bake_img.py --skip-pack          # resume after PNG pack

# Full CIA patch (prefers release/bake_img.bin; same as the .bat)
python src/patch_cia.py --cia "path\to\game.cia"
# Run log: out/log.txt (image pack + gold rebuild + PATCH SUMMARY)
# python src/patch_cia.py --cia "path\to\game.cia" --log D:\patch.txt
# python src/patch_cia.py --cia "path\to\game.cia" --no-log

# Optional PNG-only scratch rebuild (does not refresh gold bake)
python src/patch_cia.py --cia "path\to\game.cia" --repack-images

# Scripts only (skip UI inject)
python src/patch_cia.py --cia "path\to\game.cia" --no-images

# LayeredFS only
python src/patch_cia.py --cia "path\to\game.cia" --layeredfs-only

# UI bank only
python src/pack_images.py
python src/pack_images.py --only title mail

# Skip SHA-1 (not recommended)
python src/patch_cia.py --cia "..." --skip-hash

# Name patches only
python src/patch_names.py --romfs "path\to\romfs"
python src/patch_names.py --dbin rebuild_dbin2

# Volunteer Scripts pack (report only; add --apply to write)
python tools/ingest_pack.py path\to\nlpp-contrib.json

# Name-input LayeredFS (Azahar a/b)
.\ab_test\make.ps1 deploy-a
.\ab_test\make.ps1 launch-a
# or: python tools/deploy_name_input_en.py

# Hub main menu + Eng Patch badge / CESA only (onto release/bake_img.bin)
python tools/deploy_title_engpatch_en.py
python tools/deploy_cesa_en.py

# SpotPass inject (RE / emulator experiments only — Watcher #28 is already in name_input_code.bin)
# python tools/build_spotpass_inject.py
# python tools/build_spotpass_inject.py --azahar

# Patch code.bin only (finds cache/vanilla_from_rom or sibling dump)
python src/patch_code.py

# Asset helpers
python src/patcher.py status
python src/patcher.py validate
python src/patcher.py dialogs --script a002
python src/patcher.py build --clean
```

`patcher.py build` only stages loose `assets/` → `out/patch/`. CIA / LayeredFS work is the drop bat / `src/patch_cia.py`.

---

## 26. 3D models and bones (2026-12-29)

Findings and full layout: [`docs/models.md`](models.md). Parser: `src/nlpp_model.py`. Dump: `python tools/dump_nlpp_model.py inventory|dump|bones|mot|manm|fsp`.

- Not CGFX/BCH. `img.bin` has **1458** `MDL ` packages. Heroines: Manaka **244+**, Nene **904+**, Rinko **1519+**.
- `BONE`: count, `u32` ID table, `i32` parents, 36-byte bind records (T/R/S, rotation in radians). Heroine parts share a **254**-bone tree; MOT and hair YAML key off **bone ID**, not index.
- `SMES`: 64-byte vertices (pos/n/tan/uv + 4 palette bytes + 4 weights). Each draw has its own `BONI` palette of **skeleton indices**. After the bound vec4 sits an 11-float frame (two unit axes + extents).
- `MOT `: track count, bone-ID table, pool A (value+tangents) and pool B (constants). Record = keys + mask + refs. Translations absolute, rotations radians.
- `MANM`: curve tracks (`m_head_01` id 49, 40-frame toggle). Pkg **87** `FSP ` fashion tables: cloth 18-byte rows, hair 5, leg 10, item 13.
- `rebuild_smes()` roundtrips vanilla SMES. `pe unpack` misses compressed model SERI; `pe repack` cannot rebuild SMES.

---

## 27. Music and sound archives (2026-12-29)

Full layout: [`docs/music.md`](music.md). Vanilla tree: `cache/vanilla_from_rom/romfs/Plus/Sound/`.

- Not Siren. Main archive `LP2_CTR.bcsar` (`CSAR` v`0x02030100`) plus **492** external `.bcstm` streams. Mini-games and DLC SE have their own `.bcsar` files.
- **1745** sounds: **490** streams (`0x2201` → `stream/<name>.bcstm`) and **1255** sequences (`0x2203` inside the BCSAR). Cue name is what the game starts (`STRM_BGM_NLPP_001` ≠ `BGM_NLPP_001`).
- Streams are CSTM DSP-ADPCM v`0x02020000`. Replace by filename under `Plus/Sound/stream/`; size may change. CIA overlay is `apply_romfs_overlay`; Drop still has to actually ship that overlay. Sequenced `BGM_*` needs a BCSAR edit.
- `code.bin` loads `rom:/Plus/Sound/LP2_CTR.bcsar` (strings `0x744D3B` / `0x744D4C`; archive table `0x7A82B8`; setup `0x5D6F04`). `nw::snd` `0x5591B4`–`0x55C810`.
- Still open: which cue title / room / date starts, `sbin2` BGM opcodes, sequence→bank→wave map. Do not follow `docs/title-konami-bgm.md` until that cue is known.

---

*Last updated 2026-12-29 — MOT / MANM / FSP / SMES frame and writer layout in `docs/models.md` (§26). Music / CSAR / BCSTM layouts in `docs/music.md` (§27). 2026-11-27 — patcher build / ops reference moved here from the root README (§25). 2026-11-06 — generated-choice needles `▲生成選択肢Ｎ▲` stay Japanese (§24.10). 2026-10-29 — dialogue fit, font glyphs, `●` and "you" Gemini passes, To-Do art/titles, credits, BONUS! digits, Dixie's (§24). 2026-10-23: Drop Gemini opt-in now covers Nene `a*`, Rinko `k*`, and SMS (§15.6, §19.1, §19.4). Contributor dialogue still wins and leaves `assets/gemini_heroines/` untouched. fmt 3 packs as LA8 (§5.1); English mini-game `.l2mgtex` screens (§12); My Camera Select tab and Restore Default with a Yes/No confirm; Communication Settings (StreetPass without the terms check, SpotPass row hidden); Called-name romaji lookup (§17.8); US date order and AM/PM on the home clock. Player marks `▲苗字▲` / `▲名前▲` still draw themselves (§23). Workbench ingest is still planned, not built (§20). Still `v1.0.0-rc5.6.1` / CIA title version 13. UI PNG masters **1765** mapped (**101 / 101** folders) / **564** chrome. Dialogue scripts **522 / 578 (90.3%)** with the Gemini machine pass; SMS machine pass **1822 / 1822**, off unless Drop opts in. The gold bake file stays Japanese.*

