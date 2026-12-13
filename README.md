# New Love Plus+ English Patch (2026)

One-click English patcher for **New Love Plus+** (New Love Plus Plus) on the Nintendo 3DS. This is the current patch. The 2017 [NLPPATCH](https://github.com/LovePlusProject/NLPPATCH) repo is the old 28% release, not this build.

Project site: [New Love Plus+ English patch](https://newloveplus.loc.moe)

You bring your own **decrypted** game dump. The patcher turns it into an English **CIA** you can install with FBI or open in Azahar / Citra.

**License:** EngPatcher original work is [MIT](LICENSE) for the community. That license covers **only** this project’s own code and assets — not third-party tools, fonts, or vendored trees (see [Credits](#credits) and `LICENSE`).

---

## What you need

- **Windows** (x64)
- **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/); tick **Add python.exe to PATH** when installing)
- A **decrypted** New Love Plus+ dump: `.cia`, `.3ds`, or `.cci`. Decrypt it first with GodMode9 or Batch CIA 3DS Decryptor Redux. The patcher does not decrypt.
- A few GB of free disk space

## Getting started

1. **Back up your save and extra data** (Checkpoint or JKSM on 3DS; on Azahar, `python tools\restore_azahar_extdata.py backup`).
2. Download this repo (**Code → Download ZIP**, then unzip) or clone it.
3. Double-click **`Drop CIA or 3DS Here to Patch.bat`**.
4. Drop your decrypted dump on the window (or use **Browse → Patch**). You can also drag the file straight onto the `.bat`.
5. Answer its questions:
   - **Have you backed up your save and extdata?** Answer `y` once you have. Anything else cancels.
   - **Include Gemini Nene, Rinko, and SMS?** Default is **no**. **Yes** adds an unreviewed machine translation of Nene's and Rinko's routes and the phone messages.
   - In a git clone it also asks whether to **build from this checkout** instead of downloading. Press Enter (no) unless you changed files yourself.
6. Wait. With an internet connection this takes a few minutes. Python packages are installed the first time.
7. Install **`out/NewLovePlusPlus-EN.cia`** over the existing game (do not delete the game first):
   - **3DS:** copy it to the SD card and install with FBI.
   - **Azahar / Citra:** install the CIA.

The title ID is unchanged, so your saves still match.

> **On a 3DS, keep `sdmc:/luma/titles/00040000000F4E00/` empty.** Delete it, or move it off the SD card, before you play. Anything in it (an old LayeredFS patch, a `code.bin` or `code.ips`, a `romfs` folder, or any other mod) loads on top of the CIA and can freeze the game or black out the bottom screen partway through. The CIA already contains everything the patch needs.

> Each run **deletes the `out/`, `release/`, and `cache/` folders** and builds from scratch. Copy the CIA somewhere else if you want to keep an older one.

`out/log.txt` records what the run did. Attach it when you report a problem.

## Common issues

**“Python not found”**
Install Python from [python.org](https://www.python.org/downloads/) with **Add python.exe to PATH** ticked. Open a **new** Command Prompt and check that `py -3 --version` works. Turning off the Windows “App execution aliases” for `python.exe` only helps after a real install exists.

**“Encrypted dump” / the patcher refuses the file**
The dump is still encrypted. Decrypt it with GodMode9 or Batch CIA 3DS Decryptor Redux, then drop the decrypted file.

**“SHA-1 is not in the known-dump allowlist”**
Your dump doesn't match a known one. Check that it is the Japanese New Love Plus+ (title ID `00040000000F4E00`), decrypted, and complete. Many valid decrypted CIAs have a different hash, so the patcher lets you continue with `y`. The known hashes are in [`docs/technical.md` §25.5](docs/technical.md).

**The build takes 40 minutes to 2 hours**
The patcher could not download the prebuilt English UI from GitHub (or you chose to build from your checkout), so it is building it locally. Without an internet connection this is expected. Let it finish. The progress line at the bottom of the window shows how far along it is.

**Installing over the network with Boop does not work**
Copy `out/NewLovePlusPlus-EN.cia` to the SD card and install it with FBI.

**White bottom screen after the warnings on a real 3DS**
That happens with a Luma LayeredFS folder. Delete `sdmc:/luma/titles/00040000000F4E00/` and install the CIA instead. LayeredFS is not supported on hardware ([details](docs/layeredfs-investigation.md)).

**The game freezes, or the bottom screen goes black with music still playing**
Check `sdmc:/luma/titles/00040000000F4E00/`. Any mod there (an old LayeredFS patch, `code.bin`, `code.ips`, `romfs/`) is loaded on top of the CIA and can mix old files with new ones. Delete the folder, or move it off the SD card, and start the game again. If it still happens, report it with `out/log.txt` and your save (exported with Checkpoint or JKSM).

**What is `out/dev_testing/`?**
Ignore it. It holds a LayeredFS zip that **does not work** (white screen on a real 3DS). It is only there so developers can test and debug, and no support is given for it. Install `out/NewLovePlusPlus-EN.cia` instead.

**Some lines or textures are still Japanese**
The translation isn't complete yet. Nene's and Rinko's routes are mostly Japanese unless you answer **yes** to the Gemini question. The phone messages are only English with that **yes** too.

**“No SpotPass data found.”**
This should not appear on the patched CIA. See [SpotPass](#spotpass-とわのウォッチャー) below.

### Voice-hint bubbles (Love Plus mode)

<img src="docs/images/voice-hint-bubbles.png" alt="Voice-hint bubbles around the heroine in Love Plus mode: ヒマだね, 遊ぼう, 好きですか？, あのさ, 選んで, お話しよう" width="369">

When the mic is open in Love Plus mode, bubbles like ヒマだね, 遊ぼう and お話しよう float around her. They tell you what you can say to her. The screenshot shows the unpatched game. The English patch writes each bubble in romaji, so ヒマだね reads "Hima da ne" and お話しよう reads "Ohanashi shiyou". You can read what to say, but the bubbles aren't translated into English. The game only listens for the Japanese words, so you need some basic Japanese to know what you're saying (why: [`docs/technical.md` §25.12](docs/technical.md)).

I might come back to this later. For now I'm focusing on translation and bug fixes.

---

## SpotPass (とわのウォッチャー)

**SpotPass already works in the patched CIA. You don't need to set anything up.** Nintendo's SpotPass servers are gone, so the unpatched game shows **“No SpotPass data found.”** The English CIA includes the archived issue 「とわのウォッチャー」第28号. After a save loads you get the Watcher, city voices, and outing/date/meal info. This works the same on a real 3DS and on Azahar.

Thank you to **[Cetaceaqua](https://github.com/Cetaceaqua/)** for providing the SpotPass dump this comes from. Technical notes: [`docs/technical.md` §16 and §25.9](docs/technical.md).

---

## Help translate

You can help **without Python** using the browser workbench: [czyrustuazon/nlpp-localization-workbench](https://github.com/czyrustuazon/nlpp-localization-workbench).

1. Clone or unzip the workbench and open **`index.html`**.
   - **Scripts:** dialogue for Nene `a*`, Rinko `k*`, Manaka `t*`, and common `p*` scenes.
   - **Strings:** phone messages and leftover system text.
2. Edit, then **Save progress** to download a JSON file.
3. Post the JSON in Discord **[#translated-work-to-review](https://discord.com/channels/1536915629787840572/1545180296343715891)**.

Leave nickname tokens (`▲高嶺＊＊▲`), `※`, and `▼` as they are. Translate `●`: it is the player's "I" (the game shows 俺 or 僕 there), so write I / me / my.

For patcher, reverse-engineering, and QA work, see [`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md).

## For developers

- [`docs/technical.md` §25](docs/technical.md): what Drop CIA does step by step, the gold bake and its environment variables, outputs, pipeline, repo layout, and the full CLI
- [`docs/technical.md`](docs/technical.md) (rest of the file): reverse-engineering notes. Start at §0.
- [`ab_test/README.md`](ab_test/README.md): dual Azahar instances for testing
- [`infra/README.md`](infra/README.md): the gold-bake runner (`python tools/fetch_release_bake.py --tag gold` fetches its output)
- [`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md): tests, coverage, and required commit signing

---

## Credits

Thank you to everyone whose work this patcher builds on — translators who lived in XML for years, painters who redrew every softkey, and the people who clicked through every menu so the rest of us didn’t have to. Their materials keep **their own** licenses; the MIT grant in [`LICENSE`](LICENSE) is only for EngPatcher original work.

### EngPatcher contributors

New work on **this** patcher. Not the 2016–17 NLPPATCH / tooling lineage in the tables below.

| Person | Contribution |
|--------|----------------|
| **[Zhoumaru](https://github.com/andiii-k/NLPP-ETT)** | Complete English UI texture translations ([NLPP-ETT](https://github.com/andiii-k/NLPP-ETT)) — the painted masters gold bake packs into `img.bin` |
| **DDMeisterX** | Manaka (`t*`) + everyday / player (`p*`) routes, and the early Rinko/Nene community layer (48 reviewed scripts each; see note below) |
| **[Cetaceaqua](https://github.com/Cetaceaqua/)** | [NLPP Toolchain](https://github.com/Cetaceaqua/) — EngPatcher and [nlpp-texture-tool](https://github.com/czyrustuazon/nlpp-texture-tool) borrow from it to fix packing / BCLIM issues; also SpotPass dump + RGB8/RGBA8 byte order (below) |
| **Dragios** & **D.** | QA testing — the “does this menu still say 決定?” crew |
| **Lieutenant Dan** | Proofreading |
| **Armando Esteban Quito** | Translated Nene's first day at Dixie's (`a000`) and lines in her confession and date scenes (`a002`, `a004`, `a005`) |
| **Dnnz.Cstr** | Translated Rinko's hair and outfit reactions (`k007`) |
| **Lyud** | Translated Nene's date cancellation calls, hair and outfit reactions, date outings, and childhood talks (`a006`, `a007`, `a011`, `a012`) |
| **i need help here...** | Knowledge sharing |
| **( ˘ ᵕ˘(˘ᵕ ˘ )** | Shared save files that unlocked quicker access to post-game context |

**Nene / Rinko coverage (2026-10-23):** the reviewed community layer is still **48 / 174** scripts each (**27.6%**), the early-story NLPPATCH files. A Gemini machine pass now covers every other script that has dialogue, **146 / 174 (83.9%)** per route. The other **28** files on each route are empty retail stubs with no lines. The fansite dialogue bar draws those **56** files as their own segment, so the bar fills to **100%**. **522 / 578 (90.3%)** is the count of files that actually contain lines. Spoken text plus phone messages is **2,344 / 2,400 (97.7%)** entries that contain text. The same **56** empty script files are the stone segment on that bar, so it fills to **100%** as well. Phone messages for all three heroines are translated in `assets/gemini_heroines/sms/` (**1822 / 1822**, unreviewed). Drop asks **Include Gemini Nene, Rinko, and SMS?** The default is no, so a default CIA keeps the community layer and Japanese SMS. Answering yes injects both machine passes, including post-game (`a900`, `a912`, `a970`, `a999`, `k912`, `k970`, `k999`, and the rest), and splices those messages into a copy of `img.bin`. The published gold bake stays Japanese. `--include-sms` is the older maintainer path.

**System text (2026-10-23):** `textresource_jpn.trb` is **25,333 / 25,346 (99.9%)**. The last **13** slots stay Japanese on purpose. They are single kanji a study quiz asks you to read (`胤`, `欧`, `戟`, `原`, `哉`, `諏`, `成`, `替`, `鉄`, `乍`, `蜂`, `憂`, `梨`). An English quiz prompt that quotes a Japanese word keeps that quotation. The player-name token, the middle dot `・`, and the long-vowel mark `ー` are already English, so the counter skips them.

### CIA / RomFS tooling

| Component | Credit |
|-----------|--------|
| `3dstool` / `ctrtool` / `makerom` / `seeddb.bin` | Vendored under `tools/cia/` ([CREDITS](tools/cia/CREDITS.md)); `setup_tools.py` fetches only if missing |
| `ctrtool` / `makerom` | [3DSGuy/Project_CTR](https://github.com/3DSGuy/Project_CTR) (auto-fetched) |
| `seeddb.bin` | [ihaveamac/3DS-rom-tools](https://github.com/ihaveamac/3DS-rom-tools) (auto-fetched) |

### Image packing / UI

| Component | Credit |
|-----------|--------|
| `nlpp-tools` (`ie`, `pe`, `png2bclim`, `png2texi`, …) | **[kiwiz/nlpp-tools](https://github.com/kiwiz/nlpp-tools)** — thank you to **kiwiz** |
| NLPP Toolchain (packing / BCLIM fixes used by EngPatcher + nlpp-texture-tool) | **[Cetaceaqua](https://github.com/Cetaceaqua/)** |
| BCLIM RGB8 / RGBA8 byte order | Thank you to **Cetaceaqua** for the RGB8 and RGBA8 byte order |
| Zhoumaru UI PNG masters (menus, softkeys, headers, …) | **[Zhoumaru / NLPP-ETT](https://github.com/andiii-k/NLPP-ETT)** |
| Name-select screen buttons (OK / Yes / No / Options) | **lolipop221** |
| UI glyph font `MPLUS1p-Regular.ttf` | [M PLUS 1p](https://fonts.google.com/specimen/M+PLUS+1p) / [Coji / M+ FONTS](https://github.com/coz-m/MPLUS_FONTS), SIL OFL 1.1 (`assets/fonts/OFL.txt`) |
| Menu-row font `Arimo[wght].ttf` | [Arimo](https://fonts.google.com/specimen/Arimo) by The Arimo Project Authors, SIL OFL 1.1 (`assets/fonts/Arimo-OFL.txt`) |
| Other fonts under `assets/fonts/` (Pixelify Sans, Press Start 2P, Silkscreen, VT323) | [Google Fonts](https://fonts.google.com/) / respective OFL authors (editor / optional assets) |

### Text / scripts / localization community

| Component | Credit |
|-----------|--------|
| NLPPATCH (historical community patch) | [LovePlusProject/NLPPATCH](https://github.com/LovePlusProject/NLPPATCH) and contributors (see [their credits](https://github.com/LovePlusProject/NLPPATCH/issues/1)) — EngPatcher ships its own `rebuild_dbin2/` + `assets/` |
| Manaka + common + early Rinko dialogue layer | **DDMeisterX** (via the NLPPATCH-era scripts this repo still injects) |
| NLPTextTool (XML ↔ `.dbin2`) | [LovePlusProject/NLPTextTool](https://github.com/LovePlusProject/NLPTextTool) (orig. [gdkchan](https://github.com/gdkchan)) |
| NLPUnpacker | [LovePlusProject/NLPUnpacker](https://github.com/LovePlusProject/NLPUnpacker) (orig. [gdkchan](https://github.com/gdkchan)) |
| Translation asset repo (reference) | [Makein/NLPPGit](https://github.com/Makein/NLPPGit) |
| `Trb2xlsx` / `lookup.txt` (TRB character codebook) | [deaknaew/Trb2xlsx](https://github.com/deaknaew/Trb2xlsx) (vendored under `tools/Trb2xlsx/`) |
| SpotPass / とわのウォッチャー archive (`tools/spotpass/`) | **[Cetaceaqua](https://github.com/Cetaceaqua/)** — thank you for providing the SpotPass dump |

Python packages used at runtime: [Pillow](https://python-pillow.org/), [NumPy](https://numpy.org/), [zopfli](https://github.com/google/zopfli) (`python-zopfli`), [etcpak](https://github.com/K0lb3/etcpak) (ETC1/ETC1A4 for BCLIM), [PyYAML](https://pyyaml.org/) (`yaml` — required by vendored `ie` / nlpp-tools).

---

## What this is not

- A full 100% translation of every line and texture yet.
- A copy of the game. You supply your own matching **decrypted** dump.
- A decryptor. Decrypt outside this tool first.
