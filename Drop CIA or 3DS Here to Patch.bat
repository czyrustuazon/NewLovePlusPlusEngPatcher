@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

REM Drag a New Love Plus+ .cia / .3ds / .cci onto this file, or double-click for a drop window.
REM Echoed text stays ASCII. cmd reads this file in the OEM code page, so a
REM UTF-8 em dash is printed as garbage in Windows Terminal.
title New Love Plus+ - Drop ROM to Patch
set "SRC=%~dp0src"

if not exist "%SRC%\drop_zone.ps1" (
  echo.
  echo [error] Cannot find src\drop_zone.ps1 next to this bat.
  echo         Extract the entire archive / repo first, then run the bat from inside that folder.
  echo         Running it from inside a zip, or copying only the bat out, does this.
  echo.
  pause
  exit /b 1
)

REM Install Python packages before the drop window or any patch step.
call :find_python
if not defined PYTHON (
  echo.
  echo [!] Python 3.10+ not found.
  echo.
  echo     Fix ^(pick one^):
  echo       1. Install from https://www.python.org/downloads/
  echo          and CHECK "Add python.exe to PATH"
  echo       2. Or install from Microsoft Store: "Python 3.12"
  echo.
  echo     If you disabled "App execution aliases" for python.exe:
  echo     that only helps after a real install is on PATH / via py.
  echo     Try opening a NEW Command Prompt and running:  py -3 --version
  echo.
  pause
  exit /b 1
)

REM Best-effort: mirror tip of EngPatcher main ^(no git^). Release-zip users
REM stay current; files main dropped or the user edited are reset. Ignored
REM paths are kept. Offline / 404 keeps the local tree. .git checkouts skip.
REM   NLPP_SKIP_SOURCE_FETCH=1   skip
REM   NLPP_FORCE_SOURCE_FETCH=1  sync even with .git
REM   NLPP_SOURCE_REPO=owner/repo
REM Exit 2 = tree updated - re-exec once so the new bat/scripts run.
if /i "%NLPP_SOURCE_SYNCED%"=="1" goto :source_sync_done
if /i "%NLPP_SKIP_SOURCE_FETCH%"=="1" goto :source_sync_done
if not exist "%~dp0tools\fetch_main_tree.py" goto :source_sync_done
echo.
echo Checking EngPatcher sources against GitHub main...
"%PYTHON%" "%~dp0tools\fetch_main_tree.py" --best-effort
set "NLPP_SOURCE_RC=!ERRORLEVEL!"
if "!NLPP_SOURCE_RC!"=="2" (
  echo.
  echo [fetch] Sources updated from main - restarting Drop CIA once...
  echo.
  set "NLPP_SOURCE_SYNCED=1"
  set "NLPP_PY_DEPS="
  call "%~f0" %*
  exit /b !ERRORLEVEL!
)
:source_sync_done
set "NLPP_SOURCE_RC="

if /i "%NLPP_PY_DEPS%"=="1" goto :deps_ready
echo.
echo Installing Python packages ^(py -3 -m pip install -r requirements.txt^) ...
REM A Python newer than PyYAML's wheels makes pip build it from source, and
REM its C extension build dies without a compiler. Pure Python is enough here.
set "PYYAML_FORCE_LIBYAML=0"
"%PYTHON%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
  echo [!] pip install failed. Try: %PYTHON% -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo.
set "NLPP_PY_DEPS=1"
:deps_ready

if not "%~1"=="" goto :run_patch

where powershell >nul 2>&1
if errorlevel 1 (
  echo Double-click opens a drop window ^(needs PowerShell^).
  echo Or drag a .cia / .3ds / .cci file onto this bat.
  echo.
  set /p "CIA=ROM path: "
  if "%CIA%"=="" exit /b 1
  call "%~f0" "%CIA%"
  exit /b %ERRORLEVEL%
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%SRC%\drop_zone.ps1"
if errorlevel 1 (
  echo.
  echo [error] Drop window failed. The message above is the reason.
  echo.
  pause
  exit /b 1
)
exit /b 0

:run_patch
REM Stage dump path via PowerShell first. Names with Japanese glyphs or parentheses
REM (e.g. piratelegit "NEWラブプラス＋ (CTR-P-BLPJ) (v0.2.0)...") break cmd parsing
REM if we expand %~1 / %~nx1 inside IF blocks.
REM Read the result from a temp file - never for /f over powershell stdout
REM (error text like "Copy-Item" can leak into the captured path).
set "NLPP_ROM=%~1"
set "NLPP_DROP_PATH_FILE=%TEMP%\nlpp_drop_path.txt"
if exist "%NLPP_DROP_PATH_FILE%" del /f /q "%NLPP_DROP_PATH_FILE%" >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0src\short_path.ps1"
set "NLPP_ROM="
set "CIA="
if exist "%NLPP_DROP_PATH_FILE%" (
  set /p CIA=<"%NLPP_DROP_PATH_FILE%"
  del /f /q "%NLPP_DROP_PATH_FILE%" >nul 2>&1
)
set "NLPP_DROP_PATH_FILE="
if not defined CIA (
  echo [!] Could not resolve dump path.
  pause
  exit /b 1
)
for %%I in ("%CIA%") do (
  set "EXT=%%~xI"
  set "CIA_NAME=%%~nxI"
)

if /i not "%EXT%"==".cia" if /i not "%EXT%"==".3ds" if /i not "%EXT%"==".cci" (
  echo.
  echo [!] Drop a .cia / .3ds / .cci file ^(got: !CIA_NAME!^)
  echo.
  pause
  exit /b 1
)

if not exist "%CIA%" (
  echo [!] File not found:
  echo     "%CIA%"
  pause
  exit /b 1
)

echo.
echo  ============================================
echo   New Love Plus+ English Patcher
echo  ============================================
echo.
echo  Dropped:
echo    "%CIA%"
echo  Using:
echo    %PYTHON%
echo.

REM Installing the patched CIA can cost the player their save if they have no
REM backup. Asked first so nobody waits through the hash before being sent away.
REM Preset NLPP_BACKUP_CONFIRMED=1 skips the question for scripted runs.
if /i not "%NLPP_BACKUP_CONFIRMED%"=="1" (
  echo Before installing the patched CIA, back up your save and extra data
  echo ^(extdata^), e.g. with Checkpoint or JKSM on 3DS, or on Azahar:
  echo     python tools\restore_azahar_extdata.py backup
  echo Install over the existing game later - do not delete it first.
  echo.
  set "BACKUP_ANS="
  set /p "BACKUP_ANS=Have you backed up your New Love Plus+ save and extdata? [y/N]: "
  set "BACKUP_OK="
  if /i "!BACKUP_ANS!"=="y" set "BACKUP_OK=1"
  if /i "!BACKUP_ANS!"=="yes" set "BACKUP_OK=1"
  set "BACKUP_ANS="
  if not defined BACKUP_OK (
    echo.
    echo [cancelled] Back up your save and extdata first, then drop the dump again.
    echo.
    pause
    exit /b 1
  )
  set "BACKUP_OK="
  echo.
)

REM Do not use FOR /F around '"%PYTHON%" -c "import ...' - cmd treats
REM 'C:\...\python.exe" -c "import' as the executable name (quote pairing).
REM Write the unix stamp to a temp file instead (same pattern as SHA-1).
set "NLPP_T0="
set "NLPP_T0_FILE=%TEMP%\nlpp_t0.txt"
if exist "%NLPP_T0_FILE%" del /f /q "%NLPP_T0_FILE%" >nul 2>&1
"%PYTHON%" "%SRC%\run_timer.py" --now > "%NLPP_T0_FILE%"
if exist "%NLPP_T0_FILE%" (
  set /p NLPP_T0=<"%NLPP_T0_FILE%"
  del /f /q "%NLPP_T0_FILE%" >nul 2>&1
)
set "NLPP_T0_FILE="
if defined NLPP_T0 echo [timer] Drop CIA started
REM Whole Drop is 0-100. A rebuild that actually runs owns 0-80; the CIA step then owns 80-100.
set "NLPP_OVERALL_LO=0"
set "NLPP_OVERALL_HI=100"
set "NLPP_REBUILD_RAN="
REM Pass Drop start into patch_cia.py so PATCH SUMMARY elapsed includes bake.
set "STARTED_UNIX="
if defined NLPP_T0 set STARTED_UNIX=--started-unix !NLPP_T0!

echo Fetching / checking CIA tools ^(3dstool, ctrtool, makerom, seeddb^) ...
echo Decrypt your dump yourself first - this patcher does not include decrypt.exe.
"%PYTHON%" "%SRC%\setup_tools.py"
if errorlevel 1 (
  echo [!] Tool setup failed.
  pause
  exit /b 1
)

REM SHA-1 gate: known dumps pass; unknown dumps ask before continuing with --skip-hash.
set "SKIP_HASH="
echo.
echo Checking dump SHA-1 ^(this may take a minute on large .3ds files^)...
"%PYTHON%" -c "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); from patch_cia import sha1_file, ALLOWED_DUMP_SHA1; p=Path(sys.argv[2]); d=sha1_file(p); print(d); raise SystemExit(0 if d.lower() in ALLOWED_DUMP_SHA1 else 2)" "%SRC%" "%CIA%" > "%TEMP%\nlpp_sha1.txt" 2>nul
set HASH_ERR=!ERRORLEVEL!
set "GOT_SHA1="
if exist "%TEMP%\nlpp_sha1.txt" (
  set /p GOT_SHA1=<"%TEMP%\nlpp_sha1.txt"
  del "%TEMP%\nlpp_sha1.txt" >nul 2>&1
)

if "!HASH_ERR!"=="0" (
  echo [hash] OK - known dump
  echo         !GOT_SHA1!
  REM Already verified here; skip the second full-file hash inside patch_cia.py.
  set "SKIP_HASH=--skip-hash"
) else if "!HASH_ERR!"=="2" (
  echo.
  echo [!] SHA-1 is not in the known-dump allowlist.
  echo     got: !GOT_SHA1!
  echo.
  echo     This may still be a valid dump ^(e.g. a decrypted CIA with a
  echo     different hash^), but it was not verified against the list.
  echo.
  set /p "CONT=Continue patching anyway? [y/N]: "
  if /i not "!CONT!"=="y" if /i not "!CONT!"=="yes" (
    echo Aborted.
    pause
    exit /b 1
  )
  echo [hash] continuing with --skip-hash
  set "SKIP_HASH=--skip-hash"
) else (
  echo [!] Could not compute SHA-1 ^(exit !HASH_ERR!^).
  set /p "CONT=Continue without hash check? [y/N]: "
  if /i not "!CONT!"=="y" if /i not "!CONT!"=="yes" (
    echo Aborted.
    pause
    exit /b 1
  )
  set "SKIP_HASH=--skip-hash"
)

REM Git checkout: the published gold bake is built from main, so local edits to
REM baked inputs (name-input patches, UI PNGs, TRB) would not reach the CIA.
REM Ask before the wipe so the long build runs unattended. Any preset
REM NLPP_SKIP_GOLD_FETCH (0 or 1) or NLPP_REPACK_IMAGES=1 skips the question.
if exist "%~dp0.git" if not defined NLPP_SKIP_GOLD_FETCH if /i not "%NLPP_REPACK_IMAGES%"=="1" (
  echo.
  echo Git checkout detected. The GitHub gold bake is built from main and
  echo leaves out your local edits to name-input / message-speed patches,
  echo UI PNGs, and TRB text. Building locally includes them ^(~45 min^).
  set "GOLD_ANS="
  set /p "GOLD_ANS=Skip the gold download and build from this checkout? [y/N]: "
  if /i "!GOLD_ANS!"=="y" set "NLPP_SKIP_GOLD_FETCH=1"
  if /i "!GOLD_ANS!"=="yes" set "NLPP_SKIP_GOLD_FETCH=1"
  set "GOLD_ANS="
)

REM Optional Gemini Nene/Rinko dialogue and SMS (assets\gemini_heroines).
REM Asked after the gold-bake question. Any preset NLPP_INCLUDE_GEMINI_NENE
REM (0 or 1) skips the prompt. Default is off — community ~28% Nene/Rinko
REM and Japanese SMS. Workbench reviews in assets\script_contrib and
REM assets\sms_contrib still ship, and they win over this machine pass.
if not defined NLPP_INCLUDE_GEMINI_NENE (
  echo.
  echo Optional: Gemini machine-pass Nene and Rinko dialogue, plus SMS ^(unreviewed^).
  echo Default keeps the community ~28%% Nene/Rinko layer and Japanese SMS.
  echo Reviewed workbench files still ship either way and win over Gemini.
  set "NENE_ANS="
  set /p "NENE_ANS=Include Gemini Nene, Rinko, and SMS? [y/N]: "
  if /i "!NENE_ANS!"=="y" set "NLPP_INCLUDE_GEMINI_NENE=1"
  if /i "!NENE_ANS!"=="yes" set "NLPP_INCLUDE_GEMINI_NENE=1"
  if not defined NLPP_INCLUDE_GEMINI_NENE set "NLPP_INCLUDE_GEMINI_NENE=0"
  set "NENE_ANS="
)
if /i "%NLPP_INCLUDE_GEMINI_NENE%"=="1" (
  echo Including Gemini Nene, Rinko, and SMS ^(machine pass, unreviewed^).
) else (
  echo Skipping Gemini Nene, Rinko, and SMS ^(community layer, Japanese SMS^).
)

echo.
echo Wiping out\, release\, and cache\ before this from-scratch build...
echo Previous CIA, patch log, gold bake, TRB overlay, name-input code.bin,
echo vanilla RomFS, and PNG pack cache are deleted and rebuilt.
echo ab_test\azahar_instances\ is left as-is.
echo Close anything using files under out\, release\, or cache\.
set "NLPP_PARKED=%TEMP%\nlpp_parked_rom.txt"
if exist "%NLPP_PARKED%" del /f /q "%NLPP_PARKED%" >nul 2>&1
"%PYTHON%" "%SRC%\scratch_cleanup.py" --wipe-cia-build --preserve-rom "%CIA%" --preserve-out "%NLPP_PARKED%"
if errorlevel 1 (
  echo [!] Could not wipe out\, release\, and cache\.
  echo     Close programs that have files open in those folders, then drop again.
  pause
  exit /b 1
)
if exist "%NLPP_PARKED%" (
  set /p CIA=<"%NLPP_PARKED%"
  del /f /q "%NLPP_PARKED%" >nul 2>&1
  echo [wipe] dropped ROM lived under a wiped folder; using parked copy:
  echo     "!CIA!"
)
set "NLPP_PARKED="
echo.

echo Injecting scripts + UI / rebuilding CIA...
echo Requires a decrypted .cia or .3ds/.cci ^(decrypt yourself first^).
echo This can take several minutes and needs a few GB free disk.
echo.

REM CIA RomFS comes from this run's full extract under cache\vanilla_from_rom.
REM Set EXTRA_ROMFS only after rebuild, and only when Plus\ exists.
REM A slim tree (script\ + img.bin, no Plus\) must never be passed as --romfs.
REM Never --in-place-romfs (that overwrote img.bin with a bad UI pack).
set "EXTRA_ROMFS="
set "CACHE_ROMFS=%~dp0cache\vanilla_from_rom\romfs"

REM UI ON by default. out\ and release\ were wiped above; this run fills them again.
REM   release\bake_img.bin     - gold bake (built locally; gitignored)
REM   release\romfs_overlay\   - TRB overlays (auto-applied when present)
REM Optional PNG scratch:
REM   cache\new_img.bin        - PNG pack only (incomplete vs gold; NLPP_REPACK_IMAGES=1)
REM Opt out: set NLPP_WITH_IMAGES=0
REM Force PNG scratch rebuild: set NLPP_REPACK_IMAGES=1
REM After the wipe, poll GitHub Release tag gold.
REM   success → use that bake (no local PNG pack)
REM   missing Release or no internet → rebuild_bake_img.py --rom
REM   Release baked from another EngPatcher commit than .nlpp_main_sha
REM     → also a local rebuild (NLPP_GOLD_ANY_SHA=1 accepts it)
REM   NLPP_SKIP_GOLD_FETCH=1  skip the poll and pack locally
REM   NLPP_REUSE_BAKE=1  skip the stamp check on a leftover local bake
if not exist "%~dp0cache" mkdir "%~dp0cache"
REM Keep quotes inside the value so paths with spaces survive expansion
REM (e.g. E:\zip game\... GitHub unzip folders).
REM LayeredFS white-screens on real hardware (Luma v10.3 and v13). The CIA is
REM the only supported install. LayeredFS is still built for dev testing and
REM debugging only: --layeredfs-zip packs it into one store-only zip under
REM out\dev_testing\ whose name says it does not work, next to a README that
REM sends people to the CIA. It never copies code.bin onto a mounted SD card.
set LAYEREDFS=--layeredfs-out "%~dp0out\dev_testing\luma" --layeredfs-zip
set "PACKED_IMG=%~dp0release\bake_img.bin"
if exist "%~dp0release\bake_img.bin" (
  echo Using gold bake: release\bake_img.bin
) else if exist "%~dp0cache\bake_img.bin" (
  REM legacy path during transition
  set "PACKED_IMG=%~dp0cache\bake_img.bin"
  echo Using legacy bake: cache\bake_img.bin ^(move to release\^)
)
if exist "%~dp0release\romfs_overlay\SystemData" (
  echo TRB overlay will auto-apply from release\romfs_overlay
) else if exist "%~dp0cache\romfs_overlay\SystemData" (
  echo TRB overlay will auto-apply from cache\romfs_overlay ^(legacy^)
)
set "INJECT_CODE="
REM Profile name-input is required for a complete Drop (built by rebuild_bake_img).
if exist "%~dp0release\name_input_code.bin" (
  set INJECT_CODE=--inject-code "%~dp0release\name_input_code.bin"
  echo Including Profile name-input code.bin from release\name_input_code.bin
)
if /i "%NLPP_WITH_IMAGES%"=="0" (
  echo.
  echo [!] NLPP_WITH_IMAGES=0 is not allowed - incomplete patches are disabled.
  echo     Drop always builds a full CIA ^(UI gold bake + Eng Patch + name-input^).
  echo.
  pause
  exit /b 1
)
if /i "%NLPP_REPACK_IMAGES%"=="1" (
  echo UI packing - rebuilding cache\new_img.bin from assets\images ^(not gold bake^)
  if not defined INJECT_CODE (
    echo [!] release\name_input_code.bin required. Run rebuild_bake_img.py --rom first.
    pause
    exit /b 1
  )
  if defined NLPP_REBUILD_RAN (
    set "NLPP_OVERALL_LO=80"
    set "NLPP_OVERALL_HI=100"
  )
  "%PYTHON%" "%SRC%\patch_cia.py" --cia "%CIA%" --out "%~dp0out\NewLovePlusPlus-EN.cia" --packed-img "%~dp0cache\new_img.bin" --repack-images !EXTRA_ROMFS! %SKIP_HASH% !LAYEREDFS! !INJECT_CODE! !STARTED_UNIX!
) else (
  REM Default: download the published gold bake. Local pack only if that
  REM Release is missing or GitHub cannot be reached.
  set "FETCHED_GOLD="
  if /i not "%NLPP_SKIP_GOLD_FETCH%"=="1" (
    echo.
    "%PYTHON%" -c "import sys; sys.path.insert(0, sys.argv[1]); from live_status import enable_vt, paint; enable_vt(); print(paint(sys.argv[2], '1;95'), flush=True)" "%SRC%" "Polling GitHub Release tag gold..."
    "%PYTHON%" -c "import sys; sys.path.insert(0, sys.argv[1]); from live_status import enable_vt, paint; enable_vt(); print(paint(sys.argv[2], '1;95'), flush=True)" "%SRC%" "czyrustuazon/nlpp-gold-maker (set NLPP_GITHUB_REPO to override)"
    echo.
    "%PYTHON%" "%~dp0tools\fetch_release_bake.py" --best-effort
    if errorlevel 1 (
      "%PYTHON%" -c "import sys; sys.path.insert(0, sys.argv[1]); from live_status import enable_vt, paint; enable_vt(); print(paint(sys.argv[2], '1;95'), flush=True)" "%SRC%" "[fetch] GitHub gold bake unavailable - building locally from the dropped ROM."
    ) else (
      set "FETCHED_GOLD=1"
      set "NLPP_GITHUB_BAKE=1"
      "%PYTHON%" -c "import sys; sys.path.insert(0, sys.argv[1]); from live_status import enable_vt, paint; enable_vt(); print(paint(sys.argv[2], '1;95'), flush=True)" "%SRC%" "Using GitHub gold bake: release\bake_img.bin"
    )
  )
  REM A leftover local bake is ignored unless bake_stamp matches.
  REM A bake just downloaded from GitHub is used as-is.
  set "BAKE_STALE="
  if not defined FETCHED_GOLD if /i not "%NLPP_REUSE_BAKE%"=="1" (
    "%PYTHON%" "%SRC%\patcher_version.py"
    if errorlevel 1 set "BAKE_STALE=1"
  )
  if defined BAKE_STALE (
    echo.
    echo RC: bake stamp missing, other release, or UI PNGs changed - packing from this tree.
    echo Leftover release\bake_img.bin will be overwritten ^(from scratch^).
    echo Set NLPP_REUSE_BAKE=1 to inject the existing bake anyway.
    echo.
  )
  set "NEED_REBUILD="
  if defined BAKE_STALE set "NEED_REBUILD=1"
  if not exist "%~dp0release\bake_img.bin" if not exist "%~dp0cache\bake_img.bin" set "NEED_REBUILD=1"
  if defined FETCHED_GOLD set "NEED_REBUILD="
  REM NLPP_USE_PACK_CACHE is ignored: from-scratch deletes cache\ before the pack.
  set "PACK_CACHE="
  if defined NEED_REBUILD (
    if not exist "%~dp0release\bake_img.bin" if not exist "%~dp0cache\bake_img.bin" (
      echo.
      echo No gold bake at release\bake_img.bin - running tools\rebuild_bake_img.py
      echo This builds bake + textresource TRBs from assets\ ^(PNG pack + deploy chrome^).
      echo Vanilla RomFS is re-extracted from the dropped ROM ^(full tree, including Plus\^).
      echo cache\ was deleted, so this pack is cold. Leave this window open.
      echo.
      set "NLPP_OVERALL_LO=0"
      set "NLPP_OVERALL_HI=80"
      "%PYTHON%" "%~dp0tools\rebuild_bake_img.py" --rom "%CIA%" !PACK_CACHE!
      if errorlevel 1 (
        echo [!] rebuild_bake_img.py failed - see traceback above.
        echo     Common fixes:
        echo       py -3 -m pip install -r requirements.txt
        echo       ^(needs Pillow numpy zopfli etcpak PyYAML^)
        echo       Or set NLPP_VANILLA_IMG if vanilla extract failed.
        pause
        exit /b 1
      )
      set "NLPP_REBUILD_RAN=1"
    ) else if defined BAKE_STALE (
      echo.
      echo Overwriting leftover gold bake - running tools\rebuild_bake_img.py
      echo cache\ was deleted, so this pack is cold. Leave this window open.
      echo.
      set "NLPP_OVERALL_LO=0"
      set "NLPP_OVERALL_HI=80"
      "%PYTHON%" "%~dp0tools\rebuild_bake_img.py" --rom "%CIA%" !PACK_CACHE!
      if errorlevel 1 (
        echo [!] rebuild_bake_img.py failed - see traceback above.
        echo     Common fixes:
        echo       py -3 -m pip install -r requirements.txt
        echo       ^(needs Pillow numpy zopfli etcpak PyYAML^)
        echo       Or set NLPP_VANILLA_IMG if vanilla extract failed.
        pause
        exit /b 1
      )
      set "NLPP_REBUILD_RAN=1"
    )
    if not exist "%~dp0release\bake_img.bin" if not exist "%~dp0cache\bake_img.bin" (
      echo.
      echo [!] No gold bake available. English menus need release\bake_img.bin.
      echo     Run: python tools\rebuild_bake_img.py --rom your.cia
      echo     ^(must finish - first run is often ~16 hours^)
      echo     NLPP_WITH_IMAGES=0 is not allowed - incomplete patches are disabled.
      pause
      exit /b 1
    )
    if exist "%~dp0release\bake_img.bin" (
      set "PACKED_IMG=%~dp0release\bake_img.bin"
    ) else (
      set "PACKED_IMG=%~dp0cache\bake_img.bin"
    )
    echo Using gold bake: !PACKED_IMG!
  )
  if not exist "!PACKED_IMG!" (
    echo [!] Gold bake path missing: !PACKED_IMG!
    pause
    exit /b 1
  )
  REM Incomplete gold artifacts: finish rebuild (keeps PNG pack) until Eng_Patch
  REM and name_input_code.bin both exist - never inject a partial CIA.
  set "NEED_FINISH="
  "%PYTHON%" -c "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); from patch_cia import _title_pkg_has_eng_patch; raise SystemExit(0 if _title_pkg_has_eng_patch(Path(sys.argv[2])) else 2)" "%SRC%" "!PACKED_IMG!" >nul 2>&1
  if errorlevel 2 set "NEED_FINISH=1"
  if not exist "%~dp0release\name_input_code.bin" set "NEED_FINISH=1"
  if defined NEED_FINISH (
    echo.
    echo Gold artifacts incomplete ^(Eng Patch and/or name_input_code.bin missing^).
    echo Finishing with rebuild_bake_img.py --skip-pack ^(retries; no soft skips^)...
    echo.
    set "NLPP_OVERALL_LO=0"
    set "NLPP_OVERALL_HI=80"
    "%PYTHON%" "%~dp0tools\rebuild_bake_img.py" --rom "%CIA%" --skip-pack
    if errorlevel 1 (
      echo [!] rebuild_bake_img.py --skip-pack failed - see traceback above.
      echo     Re-run Drop after fixing the error; incomplete CIAs are not emitted.
      pause
      exit /b 1
    )
    set "NLPP_REBUILD_RAN=1"
    if exist "%~dp0release\bake_img.bin" (
      set "PACKED_IMG=%~dp0release\bake_img.bin"
    )
  )
  if not exist "%~dp0release\name_input_code.bin" (
    echo [!] release\name_input_code.bin still missing after rebuild - aborting.
    pause
    exit /b 1
  )
  set INJECT_CODE=--inject-code "%~dp0release\name_input_code.bin"
  echo Including Profile name-input code.bin from release\name_input_code.bin
  REM Full cart RomFS only. script\bin\script alone is the slim cache and drops Plus\.
  REM A complete gold download does not extract the dropped cart. Pull Plus\
  REM here so CIA inject does not rerun menu chrome just to get a RomFS tree.
  if not exist "%CACHE_ROMFS%\Plus" (
    echo.
    echo Extracting full RomFS from the dropped ROM ^(Plus\ voice and BGM^)...
    echo.
    "%PYTHON%" "%SRC%\extract_vanilla_from_rom.py" --rom "%CIA%"
    if errorlevel 1 (
      echo [!] Could not extract a full RomFS from the dropped ROM.
      pause
      exit /b 1
    )
  )
  if not exist "%CACHE_ROMFS%\Plus" (
    echo [!] cache\vanilla_from_rom\romfs\Plus is missing.
    echo     From-scratch rebuild did not extract a full RomFS. Refusing to build.
    pause
    exit /b 1
  )
  set EXTRA_ROMFS=--romfs "%CACHE_ROMFS%"
  echo Using full RomFS extracted this run: cache\vanilla_from_rom
  echo Injecting gold bake: !PACKED_IMG!
  if defined NLPP_REBUILD_RAN (
    set "NLPP_OVERALL_LO=80"
    set "NLPP_OVERALL_HI=100"
  )
  "%PYTHON%" "%SRC%\patch_cia.py" --cia "%CIA%" --out "%~dp0out\NewLovePlusPlus-EN.cia" --packed-img "!PACKED_IMG!" !EXTRA_ROMFS! %SKIP_HASH% !LAYEREDFS! !INJECT_CODE! !STARTED_UNIX!
)
set ERR=%ERRORLEVEL%

echo.
if not "%ERR%"=="0" (
  echo.
  echo [!] Patch failed ^(exit %ERR%^).
  pause
  exit /b %ERR%
)

echo [+] Patched CIA:
echo     %~dp0out\NewLovePlusPlus-EN.cia
echo     Install it with FBI. The CIA is the only supported install.
echo.
echo [!] IGNORE out\dev_testing\ - that LayeredFS zip is BROKEN ^(white screen on
echo     real hardware^). It is there for dev testing and debugging only.
echo     No support will be provided for it. Use the CIA.
echo.
if defined NLPP_T0 (
  set "NLPP_ELAPSED="
  set "NLPP_ELAPSED_FILE=%TEMP%\nlpp_elapsed.txt"
  if exist "!NLPP_ELAPSED_FILE!" del /f /q "!NLPP_ELAPSED_FILE!" >nul 2>&1
  "%PYTHON%" "%SRC%\run_timer.py" !NLPP_T0! > "!NLPP_ELAPSED_FILE!"
  if exist "!NLPP_ELAPSED_FILE!" (
    set /p NLPP_ELAPSED=<"!NLPP_ELAPSED_FILE!"
    del /f /q "!NLPP_ELAPSED_FILE!" >nul 2>&1
  )
  set "NLPP_ELAPSED_FILE="
  if defined NLPP_ELAPSED (
    echo [+] Time to finish: !NLPP_ELAPSED!
    echo.
  )
)
echo [+] Scroll up for PATCH SUMMARY ^([OK] lines - incomplete patches abort^).
echo [+] Patch log:
echo     %~dp0out\log.txt
echo.
echo [+] Install over the existing title in FBI/Azahar. Do NOT delete the title first
echo     ^(that orphans extra data^). CIA title version is CIA_TITLE_VERSION for this RC
echo     ^(src\patcher_version.py^). Bump that number when merging an RC into main.
echo.
echo [+] Azahar extra data backup/restore:
echo     python tools\restore_azahar_extdata.py backup
echo     python tools\restore_azahar_extdata.py restore
echo.
echo [+] out\ cleaned ^(scratch removed; kept the CIA folder + log.txt + extdata_backup^).
echo     SpotPass: Watcher #28 is built into the CIA ^(nothing to install^).
echo.

REM Soft-update companion site script-text progress bar (optional .env /
REM NLPP_PROGRESS_*). Missing config or network must never fail the patch.
echo Reporting script-text progress ^(optional^)...
"%PYTHON%" "%SRC%\report_progress.py" --best-effort
if errorlevel 1 echo [progress] optional update skipped ^(patch still OK^)
echo.
if exist "%~dp0out" (
  echo Opening out\ ...
  start "" explorer "%~dp0out"
)
echo.
pause
exit /b 0

:find_python
set "PYTHON="
REM 1) python on PATH - skip the zero-byte Microsoft Store alias stub
where python >nul 2>&1
if not errorlevel 1 (
  for /f "delims=" %%P in ('where python 2^>nul') do (
    if not defined PYTHON call :try_python "%%P"
  )
)
if defined PYTHON exit /b 0

REM 2) Windows Python launcher (survives missing PATH / disabled aliases)
where py >nul 2>&1
if not errorlevel 1 (
  for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable) if sys.version_info >= (3,10) else None" 2^>nul') do (
    if not defined PYTHON if exist "%%P" call :try_python "%%P"
  )
)
if defined PYTHON exit /b 0

REM 3) Common install locations when PATH was never set
for %%V in (314 313 312 311 310) do (
  if not defined PYTHON if exist "%LocalAppData%\Programs\Python\Python%%V\python.exe" (
    call :try_python "%LocalAppData%\Programs\Python\Python%%V\python.exe"
  )
)
if defined PYTHON exit /b 0
for %%V in (3.14 3.13 3.12 3.11 3.10) do (
  if not defined PYTHON if exist "%ProgramFiles%\Python%%V\python.exe" (
    call :try_python "%ProgramFiles%\Python%%V\python.exe"
  )
)
if defined PYTHON exit /b 0
if exist "%LocalAppData%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python*\python.exe" (
  for /d %%D in ("%LocalAppData%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python*") do (
    if not defined PYTHON if exist "%%D\python.exe" call :try_python "%%D\python.exe"
  )
)
exit /b 0

:try_python
REM Reject Store stub (opens Store / tiny file) and require 3.10+
set "CAND=%~1"
if not exist "%CAND%" exit /b 1
for %%A in ("%CAND%") do if %%~zA LSS 1024 exit /b 1
REM Bare WindowsApps\python.exe is the Store alias stub; real Store Python is under PythonSoftwareFoundation.*
set "CAND_DIR=%~dp1"
echo "%CAND_DIR%" | findstr /i /c:"\WindowsApps\" >nul
if not errorlevel 1 (
  echo "%CAND_DIR%" | findstr /i /c:"PythonSoftwareFoundation" >nul
  if errorlevel 1 exit /b 1
)
"%CAND%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 exit /b 1
set "PYTHON=%CAND%"
exit /b 0
