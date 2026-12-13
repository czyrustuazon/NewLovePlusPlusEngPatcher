#!/usr/bin/env python3
"""One-click New Love Plus+ English patcher (CIA or 3DS/CCI in → CIA out).

Pipeline:
  decrypted CIA or .3ds/.cci -> extract CXI/RomFS -> inject EN .dbin2
  -> English heroine-name patches (scripts / resident TRB / img.bin table)
  -> optional single-pane name code.bin patch (--patch-code)
  -> rebuild RomFS/CXI/CIA (decrypted, CFW/emulator ready)

Decrypt your dump yourself first (GodMode9, Batch CIA 3DS Decryptor, etc.).
This tool does not ship or run proprietary decryptors.

NLPPGit (https://github.com/Makein/NLPPGit) is translation assets only.
img.bin: kiwiz/nlpp-tools (ie, pe, png2bclim, img module); TRB codebook: Trb2xlsx
lookup.txt only; DARC: src/darcutil.py. DBIN2 format: NLPTextTool lineage (pre-built
rebuild_dbin2/). CIA: ctrtool / makerom / 3dstool (no in-tree decryptor).
See README.md Credits for full third-party list.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from live_status import latest_progress_line, live, paint, relax_stdio_errors
from overall_progress import finish_bound, overall_scope, tick
from nlpp_paths import (
    CACHE_VANILLA_CODE,
    CIA_FILENAME,
    LAYEREDFS_DIR_NAME,
    NAME_INPUT_CODE,
    OUT_CIA,
    DEV_TESTING_README_NAME,
    LAYEREDFS_ZIP_NAME,
    LAYEREDFS_ZIP_README,
    OUT_DEV_TESTING_NAME,
    OUT_LAYEREDFS_PREFIX,
    find_vanilla_code,
    install_luma_title_code,
)
from patcher_version import CIA_TITLE_VERSION, PATCHER_RELEASE
from nlpp_paths import OUT_LOG_NAME
from run_log import write_log
from run_timer import (
    RunTimer,
    elapsed_since_unix,
    format_started_at,
    parse_unix_start,
)
from scratch_cleanup import is_reparse_dir as _is_reparse_dir
from scratch_cleanup import path_is_under, remove_scratch
from smdh_meta import (
    LONG_TITLE,
    PUBLISHER,
    SHORT_TITLE,
    find_exefs_icon,
    patch_icon_file,
    patch_img_extdata_icon,
    patch_ncch_product_code,
    read_ncch_product_code,
    resolve_region,
)

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
TOOLS = ROOT / "tools"
CIA_TOOLS = TOOLS / "cia"
TOOL_3DS = CIA_TOOLS / "3dstool" / "3dstool.exe"
CTRTOOL = CIA_TOOLS / "ctrtool.exe"
MAKEROM = CIA_TOOLS / "makerom.exe"
SEEDDB = CIA_TOOLS / "seeddb.bin"

DEFAULT_DBIN = ROOT / "rebuild_dbin2"
DEFAULT_EXTRACTED = ROOT.parent / "New Love Plus Plus" / "extracted"
# Optional RomFS template (sibling dump). Copied by patch_cia — never mutated in-place.
DEFAULT_ROMFS = DEFAULT_EXTRACTED / "romfs"
DEFAULT_IMG_BIN = DEFAULT_EXTRACTED / "romfs" / "img.bin"
DEFAULT_IMAGES = ROOT / "assets" / "images"
# Optional PNG-pack intermediate (not gold).
DEFAULT_PACKED_IMG = ROOT / "cache" / "new_img.bin"
# Gold bake + TRB overlay (durable release artifacts).
DEFAULT_BAKE_IMG = ROOT / "release" / "bake_img.bin"
DEFAULT_ROMFS_OVERLAY = ROOT / "release" / "romfs_overlay"
_LEGACY_ROMFS_OVERLAY = ROOT / "cache" / "romfs_overlay"
DEFAULT_CODE_BIN = DEFAULT_EXTRACTED / "exefs" / "code.bin"
TITLE_ID = "00040000000F4E00"
PACKS = ("NLP_01", "NLP_02", "script")
# 16-bit CIA title version. The number itself lives in patcher_version.py
# (CIA_TITLE_VERSION) and is bumped by hand when an RC merges to main.
TITLE_VER_MAX = 0xFFFF

# Accepted SHA-1 digests for known New Love Plus+ dumps (CIA and/or .3ds/.cci).
# Typical decrypted CIAs will not match (by design).
# Some decrypted full .3ds dumps are listed (e.g. d138…) so cartridge dumps can hash-check.
# Encrypted dumps may still match SHA-1 but are rejected — decrypt yourself first.
ALLOWED_CIA_SHA1 = frozenset(
    {
        "a9fbd2e6d790b6cb6194f7820e1a71f597160f2b",  # encrypted CIA (headmasta) — hash only; reject at crypto gate
        "811d2f0f72c2a1437997256f30b18fbb2dea6cda",  # decrypted CIA
        "6af1751f8b4f9d074311f3a7cf2b5d3c5e807cc8",
        "d138d92fd9d522827cb9665bc2c954f1e8ba1f92",  # decrypted full .3ds
        "6428e72eefec31d19282d2c7f0cb5082723a3206",  # encrypted trim .3ds — hash only; reject at crypto gate
    }
)
ALLOWED_DUMP_SHA1 = ALLOWED_CIA_SHA1
# Primary / historically documented dump (kept for CLI help / display).
EXPECTED_CIA_SHA1 = "a9fbd2e6d790b6cb6194f7820e1a71f597160f2b"

_CCI_EXTS = {".3ds", ".cci"}
_CIA_EXTS = {".cia"}

ENCRYPTED_ROM_HELP = (
    "Input ROM is still encrypted. Decrypt it yourself first "
    "(GodMode9, Batch CIA 3DS Decryptor Redux, etc.), "
    "then drop the decrypted .cia or .3ds/.cci.\n"
    "This patcher does not include a decryptor."
)


class PatchError(RuntimeError):
    pass


def _run(cmd: list[str | Path], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    printable = " ".join(str(c) for c in cmd)
    pinned = live.active
    if pinned:
        live.set_job("cmd", f"> {printable}")
    else:
        print(f"  > {printable}")
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if pinned:
        last = latest_progress_line((proc.stdout or "") + "\n" + (proc.stderr or ""))
        if last:
            live.set_job("cmd", last)
        if check and proc.returncode != 0:
            detail = "\n".join(
                part.strip()
                for part in (proc.stdout, proc.stderr)
                if part and part.strip()
            )
            if detail:
                live.log(detail)
            raise PatchError(f"command failed ({proc.returncode}): {printable}")
        return proc
    if proc.stdout.strip():
        print(proc.stdout.rstrip())
    if proc.stderr.strip():
        print(proc.stderr.rstrip(), file=sys.stderr)
    if check and proc.returncode != 0:
        raise PatchError(f"command failed ({proc.returncode}): {printable}")
    return proc


def _require_tools() -> None:
    missing = [p for p in (TOOL_3DS, CTRTOOL, MAKEROM, SEEDDB) if not p.is_file()]
    if missing:
        names = ", ".join(p.name for p in missing)
        raise PatchError(
            f"missing CIA tools: {names}\n"
            f"Run: python src/setup_tools.py\n"
            f"Expected under: {CIA_TOOLS}"
        )


def _ctrtool_info(path: Path) -> str:
    proc = _run([CTRTOOL, "--seeddb", SEEDDB, path], check=False)
    return (proc.stdout or "") + (proc.stderr or "")


def detect_rom_kind(path: Path) -> str:
    """Return 'cia' or 'cci' from extension / NCSD magic."""
    ext = path.suffix.lower()
    if ext in _CIA_EXTS:
        return "cia"
    if ext in _CCI_EXTS:
        return "cci"
    try:
        with path.open("rb") as fh:
            fh.seek(0x100)
            magic = fh.read(4)
        if magic == b"NCSD":
            return "cci"
    except OSError:
        pass
    raise PatchError(
        f"unsupported rom type: {path.name} "
        f"(expected .cia / .3ds / .cci)"
    )


def is_encrypted_cia(cia: Path) -> bool:
    """True if main NCCH still has a retail crypto key (CIA or CCI)."""
    info = _ctrtool_info(cia)
    # Decrypted NCCH shows "Crypto Key: None"; encrypted shows Secure/Fixed/...
    if re.search(r"Crypto Key\s+None", info):
        return False
    if re.search(r"Crypto Key\s+(Secure|Fixed|Key 0x)", info):
        return True
    if "NCCH" in info and "Crypto Key" in info:
        return "None" not in info.split("Crypto Key", 1)[-1][:40]
    raise PatchError(f"could not determine encryption state of {cia}")


is_encrypted_rom = is_encrypted_cia


def require_decrypted_rom(rom: Path, *, assume_decrypted: bool = False) -> None:
    """Refuse encrypted dumps — user must decrypt outside this tool."""
    if assume_decrypted or ("decrypted" in rom.name.lower()):
        print("[crypto] skipped check (flag / filename assumes decrypted)")
        return
    try:
        encrypted = is_encrypted_rom(rom)
    except PatchError as exc:
        raise PatchError(
            f"{exc}\n"
            "Pass --assume-decrypted only if you are sure the dump is already decrypted."
        ) from exc
    if encrypted:
        raise PatchError(ENCRYPTED_ROM_HELP)
    print("[crypto] OK — dump is decrypted")


def extract_cci_partitions(cci: Path, out_dir: Path) -> tuple[Path, Path | None]:
    """Extract partition0 (game CXI) and optional partition1 (manual) from CCI."""
    out_dir.mkdir(parents=True, exist_ok=True)
    main = out_dir / "partition0.cxi"
    manual = out_dir / "partition1.cfa"
    if main.is_file():
        print(f"[extract] reusing {main.name}")
        return main, (manual if manual.is_file() else None)

    print(f"[extract] extracting CCI partitions from {cci.name} ...")
    cmd: list[str | Path] = [
        TOOL_3DS,
        "-xvtf",
        "cci",
        cci,
        "--partition0",
        main,
    ]
    # Always request partition1; 3dstool skips missing slots quietly on some dumps.
    cmd.extend(["--partition1", manual])
    _run(cmd, check=False)
    if not main.is_file():
        raise PatchError(f"3dstool failed to extract partition0 from {cci}")
    return main, (manual if manual.is_file() and manual.stat().st_size > 0 else None)


def prepare_cxi_from_rom(
    rom: Path,
    work: Path,
    *,
    kind: str,
    assume_decrypted: bool = False,
) -> tuple[Path, Path | None, int | None]:
    """Extract rom → (cxi, manual, title_version). Requires a decrypted dump."""
    require_decrypted_rom(rom, assume_decrypted=assume_decrypted)
    title_ver = parse_title_version(rom)

    if kind == "cia":
        cxi, manual = extract_cia_contents(rom, work / "contents")
        title_ver = parse_title_version(rom) or title_ver
        return cxi, manual, title_ver

    cxi, manual = extract_cci_partitions(rom, work / "cci_parts")
    return cxi, manual, title_ver


def extract_cia_contents(cia: Path, out_dir: Path) -> tuple[Path, Path | None]:
    """Extract CIA content files; return (content0, content1|None)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(out_dir.glob("content.0000.*"))
    if existing:
        c0 = existing[0]
        c1s = sorted(out_dir.glob("content.0001.*"))
        print(f"[extract] reusing {c0.name}")
        return c0, (c1s[0] if c1s else None)

    print(f"[extract] extracting contents from {cia.name} ...")
    _run([CTRTOOL, "--seeddb", SEEDDB, f"--contents={out_dir / 'content'}", cia])
    c0s = sorted(out_dir.glob("content.0000.*"))
    if not c0s:
        raise PatchError("ctrtool --contents produced no content.0000.*")
    c1s = sorted(out_dir.glob("content.0001.*"))
    return c0s[0], (c1s[0] if c1s else None)


def split_cxi(cxi: Path, parts_dir: Path) -> dict[str, Path]:
    parts_dir.mkdir(parents=True, exist_ok=True)
    needed = {
        "header": parts_dir / "ncchheader.bin",
        "exh": parts_dir / "exheader.bin",
        "plain": parts_dir / "plain.bin",
        "logo": parts_dir / "logo.bin",
        "exefs": parts_dir / "exefs.bin",
        "romfs": parts_dir / "romfs.bin",
    }
    if all(p.is_file() for p in needed.values()):
        print("[cxi] reusing split NCCH parts")
        return needed

    print(f"[cxi] splitting {cxi.name} ...")
    _run(
        [
            TOOL_3DS,
            "-xvtf",
            "cxi",
            cxi,
            "--header",
            needed["header"],
            "--exh",
            needed["exh"],
            "--plain",
            needed["plain"],
            "--logo",
            needed["logo"],
            "--exefs",
            needed["exefs"],
            "--romfs",
            needed["romfs"],
        ]
    )
    return needed


def ensure_romfs_dir(romfs_bin: Path, romfs_dir: Path, reuse: Path | None) -> Path:
    if reuse and reuse.is_dir() and (reuse / "script" / "bin" / "script").is_dir():
        print(f"[romfs] using extracted tree: {reuse}")
        return reuse

    if romfs_dir.is_dir() and (romfs_dir / "script" / "bin" / "script").is_dir():
        print(f"[romfs] using existing work tree: {romfs_dir}")
        return romfs_dir

    print(f"[romfs] extracting {romfs_bin.name} (large, may take a few minutes) ...")
    romfs_dir.mkdir(parents=True, exist_ok=True)
    _run([TOOL_3DS, "-xvtf", "romfs", romfs_bin, "--romfs-dir", romfs_dir])
    return romfs_dir


# Layered inject: Manaka t* + EngPatcher p* + community ~28% + optional Gemini
# Nene/Rinko (see script_inject.py / NLPP_INCLUDE_GEMINI_NENE). The same flag
# also splices Gemini SMS into a copy of img.bin. Contributor files win.
from script_inject import CONTRIB_DBIN, resolve_script_source  # noqa: E402


def inject_dbin2(romfs_dir: Path, dbin_root: Path) -> int:
    from script_inject import ScriptInjectError, inject_scripts  # noqa: E402

    try:
        return inject_scripts(romfs_dir, dbin_root, create_dirs=False)
    except ScriptInjectError as exc:
        raise PatchError(str(exc)) from exc


def rebuild_romfs(romfs_dir: Path, out_bin: Path) -> None:
    print("[romfs] rebuilding romfs.bin (large, may take several minutes) ...")
    if out_bin.exists():
        out_bin.unlink()
    _run([TOOL_3DS, "-cvtf", "romfs", out_bin, "--romfs-dir", romfs_dir])
    if not out_bin.is_file() or out_bin.stat().st_size < 1024:
        raise PatchError("romfs rebuild failed")


def rebuild_cxi(parts: dict[str, Path], new_romfs: Path, out_cxi: Path) -> None:
    print("[cxi] rebuilding patched CXI ...")
    if out_cxi.exists():
        out_cxi.unlink()
    cmd: list[str | Path] = [
        TOOL_3DS,
        "-cvtf",
        "cxi",
        out_cxi,
        "--header",
        parts["header"],
        "--exh",
        parts["exh"],
        "--exefs",
        parts["exefs"],
        "--romfs",
        new_romfs,
        "--not-encrypt",
    ]
    if parts["plain"].is_file() and parts["plain"].stat().st_size:
        cmd.extend(["--plain", parts["plain"]])
    if parts["logo"].is_file() and parts["logo"].stat().st_size:
        cmd.extend(["--logo", parts["logo"]])
    _run(cmd)
    if not out_cxi.is_file():
        raise PatchError("CXI rebuild failed")


def rebuild_cia(cxi: Path, manual: Path | None, out_cia: Path, title_ver: int | None) -> None:
    ver_note = f" (title ver {title_ver})" if title_ver is not None else ""
    print(f"[cia] building {out_cia.name}{ver_note} ...")
    if out_cia.exists():
        out_cia.unlink()
    cmd: list[str | Path] = [
        MAKEROM,
        "-f",
        "cia",
        "-o",
        out_cia,
        "-ignoresign",
        "-target",
        "p",
        "-content",
        f"{cxi}:0:0",
    ]
    if manual and manual.is_file():
        cmd.extend(["-content", f"{manual}:1:1"])
    if title_ver is not None:
        cmd.extend(["-ver", str(title_ver)])
    _run(cmd)
    if not out_cia.is_file():
        raise PatchError("CIA rebuild failed")


def _resolve_resident_trb(romfs_hint: Path | None) -> Path | None:
    candidates = []
    for overlay in (DEFAULT_ROMFS_OVERLAY, _LEGACY_ROMFS_OVERLAY):
        candidates.append(
            overlay
            / "SystemData"
            / "TextResource"
            / "textresource_resident_jpn.trb"
        )
    if romfs_hint is not None:
        candidates.append(
            romfs_hint
            / "SystemData"
            / "TextResource"
            / "textresource_resident_jpn.trb"
        )
    candidates.append(
        DEFAULT_ROMFS
        / "SystemData"
        / "TextResource"
        / "textresource_resident_jpn.trb"
    )
    candidates.append(
        DEFAULT_EXTRACTED
        / "romfs"
        / "SystemData"
        / "TextResource"
        / "textresource_resident_jpn.trb"
    )
    for path in candidates:
        if path.is_file():
            return path
    return None


def apply_name_patches(
    romfs_dir: Path,
    *,
    skip: bool = False,
) -> None:
    """English heroine names in scripts / resident TRB / img.bin name table."""
    if skip:
        print("[names] skipped (--skip-name-patches)")
        return
    from patch_names import apply_romfs_name_patches

    apply_romfs_name_patches(romfs_dir)


def _unpack_exefs(exefs_bin: Path, exefs_dir: Path) -> tuple[Path, Path]:
    """Unpack ExeFS; return (code.bin path, exefs.header path)."""
    if exefs_dir.exists():
        shutil.rmtree(exefs_dir)
    exefs_dir.mkdir(parents=True)
    header = exefs_dir / "exefs.header"
    print("[code] unpacking ExeFS ...")
    _run(
        [
            TOOL_3DS,
            "-xvtf",
            "exefs",
            exefs_bin,
            "--exefs-dir",
            exefs_dir,
            "--header",
            header,
        ]
    )
    code = exefs_dir / "code.bin"
    if not code.is_file():
        alt = exefs_dir / ".code"
        if alt.is_file():
            code = alt
        else:
            raise PatchError(f"no code.bin in unpacked ExeFS: {exefs_dir}")
    if not header.is_file():
        raise PatchError(f"no ExeFS header written: {header}")
    return code, header


def _repack_exefs(exefs_dir: Path, header: Path, out: Path) -> Path:
    if out.exists():
        out.unlink()
    print("[code] repacking ExeFS ...")
    _run(
        [
            TOOL_3DS,
            "-cvtf",
            "exefs",
            out,
            "--exefs-dir",
            exefs_dir,
            "--header",
            header,
        ]
    )
    if not out.is_file():
        raise PatchError("ExeFS rebuild failed")
    return out


def _blz_uncompress(src: Path, dest: Path) -> Path:
    """BLZ-decompress ExeFS .code (stock ~4.4MB -> ~8.1MB)."""
    if dest.exists():
        dest.unlink()
    _run(
        [
            TOOL_3DS,
            "-uvf",
            src,
            "--compress-type",
            "blz",
            "--compress-out",
            dest,
        ]
    )
    if not dest.is_file():
        raise PatchError(f"BLZ uncompress failed: {src}")
    return dest


def _blz_compress(src: Path, dest: Path, *, exact_size: int | None = None) -> Path:
    """BLZ-compress decompressed code.bin back into ExeFS slot size."""
    if dest.exists():
        dest.unlink()
    _run(
        [
            TOOL_3DS,
            "-zvf",
            src,
            "--compress-type",
            "blz",
            "--compress-out",
            dest,
        ]
    )
    if not dest.is_file():
        raise PatchError(f"BLZ compress failed: {src}")
    if exact_size is not None and dest.stat().st_size != exact_size:
        raise PatchError(
            f"BLZ compress size {dest.stat().st_size} != ExeFS slot {exact_size}. "
            "code.bin changes must stay BLZ-compatible with the stock compressed size."
        )
    return dest


def patch_exefs_code(exefs_bin: Path, work: Path) -> Path:
    """Unpack ExeFS, BLZ-decompress, apply name patch, recompress, repack."""
    from patch_code import patch_code_bin

    exefs_dir = work / "exefs_patched"
    code_cmp, header = _unpack_exefs(exefs_bin, exefs_dir)
    slot = code_cmp.stat().st_size
    code_dec = work / "code_namepatch_dec.bin"
    _blz_uncompress(code_cmp, code_dec)
    try:
        patch_code_bin(code_dec, force=True)
    except ValueError as exc:
        raise PatchError(str(exc)) from exc
    _blz_compress(code_dec, code_cmp, exact_size=slot)
    return _repack_exefs(exefs_dir, header, work / "exefs_namepatch.bin")


def inject_exefs_code(exefs_bin: Path, work: Path, code_src: Path) -> Path:
    """Replace ExeFS .code with a prebuilt binary (decompressed or already BLZ).

    Decompressed LayeredFS/Azahar code.bin (~8.1MB) is BLZ-compressed. Small
    patches that fill .text zero-pad may grow the compressed payload slightly;
    3dstool ExeFS/CXI rebuild accepts the larger .code section.
    """
    code_src = code_src.resolve()
    if not code_src.is_file():
        raise PatchError(f"--inject-code not found: {code_src}")
    exefs_dir = work / "exefs_injected"
    code_cmp, header = _unpack_exefs(exefs_bin, exefs_dir)
    slot = code_cmp.stat().st_size
    src_size = code_src.stat().st_size

    if src_size == slot:
        code_cmp.write_bytes(code_src.read_bytes())
        print(f"[code] injected compressed {code_src} ({src_size:,} bytes)")
    else:
        # Azahar/LayeredFS code.bin is decompressed (~8.1MB).
        print(f"[code] BLZ-compressing {code_src.name} ({src_size:,}; stock slot {slot:,}) ...")
        tmp = work / "code_inject_cmp.bin"
        _blz_compress(code_src, tmp, exact_size=None)
        new_size = tmp.stat().st_size
        if new_size != slot:
            print(
                f"[code] BLZ size {new_size:,} (was {slot:,}; "
                f"delta {new_size - slot:+d}) — ExeFS will grow"
            )
        code_cmp.write_bytes(tmp.read_bytes())
        print(f"[code] injected decompressed->BLZ {code_src}")
    return _repack_exefs(exefs_dir, header, work / "exefs_injected.bin")


def patch_exefs_smdh(exefs_bin: Path, work: Path, *, region_lock: int) -> Path:
    """Unpack ExeFS, rewrite HOME-menu SMDH titles/region, repack (hashes regen)."""
    exefs_dir = work / "exefs_smdh"
    _code, header = _unpack_exefs(exefs_bin, exefs_dir)
    icon = find_exefs_icon(exefs_dir)
    patch_icon_file(icon, region_lock=region_lock)
    print(
        f"[meta] HOME title: {SHORT_TITLE!r} / {LONG_TITLE!r} / "
        f"publisher {PUBLISHER!r} (was Japanese SMDH in {icon.name})"
    )
    return _repack_exefs(exefs_dir, header, work / "exefs_smdh.bin")


def patch_ncch_header_meta(header_path: Path, *, product_code: str) -> None:
    raw = header_path.read_bytes()
    old = read_ncch_product_code(raw)
    if old == product_code:
        print(f"[meta] NCCH product code already {product_code}")
        return
    header_path.write_bytes(patch_ncch_product_code(raw, product_code))
    print(f"[meta] NCCH product code: {old} -> {product_code}")


def apply_cia_metadata(
    parts: dict[str, Path],
    work: Path,
    *,
    region_name: str,
) -> dict[str, Path]:
    """English HOME-menu title + region lock + US/EU product code. Same Title ID."""
    lock, product_code, label = resolve_region(region_name)
    parts = dict(parts)
    parts["exefs"] = patch_exefs_smdh(parts["exefs"], work, region_lock=lock)
    patch_ncch_header_meta(parts["header"], product_code=product_code)
    print(
        f"[meta] SMDH region: {label} (lock {lock:#x}). "
        f"Title ID stays {TITLE_ID} (saves / LayeredFS unchanged)."
    )
    return parts


def resolve_romfs_overlay(args: argparse.Namespace) -> Path | None:
    """Release/cache TRB overlay dir, if any."""
    if args.romfs_overlay:
        overlay = Path(args.romfs_overlay).resolve()
        return overlay if overlay.is_dir() else None
    if DEFAULT_ROMFS_OVERLAY.is_dir():
        return DEFAULT_ROMFS_OVERLAY
    if _LEGACY_ROMFS_OVERLAY.is_dir():
        return _LEGACY_ROMFS_OVERLAY
    return None


def apply_romfs_overlay(romfs_dir: Path, overlay: Path) -> int:
    """Copy files from overlay onto romfs_dir (files only; keeps relative paths)."""
    overlay = overlay.resolve()
    if not overlay.is_dir():
        raise PatchError(f"--romfs-overlay not a directory: {overlay}")
    count = 0
    for src in overlay.rglob("*"):
        if not src.is_file():
            continue
        rel = src.relative_to(overlay)
        dest = romfs_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        count += 1
    print(f"[overlay] copied {count} files from {overlay}")
    return count


def resolve_code_bin_src(args: argparse.Namespace) -> Path | None:
    """Vanilla code.bin for LayeredFS --patch-code.

    ``--code-bin`` default is the sibling dump path. On a clone that file is
    missing — fall through to ``find_vanilla_code()`` (cache/vanilla_from_rom).
    An explicit missing path is kept so the caller can error with that name.
    """
    if getattr(args, "code_bin", None):
        explicit = Path(args.code_bin)
        if explicit.is_file():
            return explicit.resolve()
        if explicit.resolve() != DEFAULT_CODE_BIN.resolve():
            return explicit.resolve()
    return find_vanilla_code()


_BROKEN_BANNER = (
    "!" * 66,
    "!!  BROKEN. DOES NOT WORK. DEV TESTING AND DEBUGGING ONLY.       !!",
    "!!  USE THE CIA (out/NewLovePlusPlus-EN.cia). NO SUPPORT GIVEN.  !!",
    "!" * 66,
    "",
)


def zip_layeredfs_for_dev_testing(
    layeredfs_out: Path, *, keep_folder: bool = False
) -> Path:
    """Pack a LayeredFS drop into one store-only zip beside it, then drop the folder.

    The zip lays files out as on an SD card (``luma/titles/<tid>/...``) and
    carries the README. Store-only: img.bin barely compresses and this keeps
    Drop fast. The zip name itself says the overlay does not work.
    """
    title_dir = _layeredfs_title_dir(layeredfs_out)
    if not title_dir.is_dir():
        raise PatchError(f"no LayeredFS folder to zip: {title_dir}")
    zip_path = layeredfs_out.parent / LAYEREDFS_ZIP_NAME
    part = zip_path.with_name(zip_path.name + ".part")
    part.unlink(missing_ok=True)
    print(f"[layeredfs] zipping (store only) -> {zip_path}")
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_STORED) as zf:
        readme = layeredfs_out / "README.txt"
        if readme.is_file():
            zf.write(readme, LAYEREDFS_ZIP_README)
        for f in sorted(title_dir.rglob("*")):
            if f.is_file():
                rel = f.relative_to(title_dir).as_posix()
                zf.write(f, f"{LAYEREDFS_DIR_NAME}/titles/{TITLE_ID}/{rel}")
    part.replace(zip_path)
    if not keep_folder:
        remove_scratch(title_dir, label=f"zipped LayeredFS {title_dir}")
        (layeredfs_out / "README.txt").unlink(missing_ok=True)
        try:
            if layeredfs_out.is_dir() and not any(layeredfs_out.iterdir()):
                layeredfs_out.rmdir()
        except OSError:
            pass
    return zip_path


def write_layeredfs(
    out_dir: Path,
    dbin_root: Path,
    img_bin: Path | None = None,
    *,
    resident_src: Path | None = None,
    code_bin_src: Path | None = None,
    patch_code: bool = False,
    patched_code: Path | None = None,
    skip_name_patches: bool = False,
    romfs_overlay: Path | None = None,
    install_sd_code: bool = True,
) -> int:
    """Emit a Luma/Azahar LayeredFS drop (same format as Makein/NLPPATCH releases).

    ``install_sd_code=False`` never touches a mounted SD card. Drop's
    dev_testing zip passes it so a user's card is left alone.
    """
    title_root = out_dir / TITLE_ID
    title_romfs = title_root / "romfs"
    title_dir = title_romfs / "script" / "bin"
    count = 0
    for pack in PACKS:
        src_dir = dbin_root / pack
        if not src_dir.is_dir():
            raise PatchError(f"missing packed scripts: {src_dir}")
        dest = title_dir / pack
        dest.mkdir(parents=True, exist_ok=True)
        files = sorted(src_dir.glob("*.dbin2"))
        pack_injected = 0
        pack_layers: dict[str, int] = {}
        for src in files:
            chosen, tag = resolve_script_source(pack, src.stem, dbin_root)
            if chosen is None:
                continue
            shutil.copy2(chosen, dest / src.name)
            count += 1
            pack_injected += 1
            # A chosen source is never tagged "jp" (that comes with None).
            pack_layers[tag] = pack_layers.get(tag, 0) + 1
        skipped = len(files) - pack_injected
        layer_note = ", ".join(f"{k}={v}" for k, v in sorted(pack_layers.items()))
        note = f" ({layer_note})" if layer_note else ""
        skip_note = f", {skipped} JP" if skipped else ""
        print(f"[layeredfs] {pack}: {pack_injected} EN{note}{skip_note}")

    if resident_src and resident_src.is_file():
        dest_trb = (
            title_romfs
            / "SystemData"
            / "TextResource"
            / "textresource_resident_jpn.trb"
        )
        dest_trb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(resident_src, dest_trb)
        print(f"[layeredfs] resident TRB <- {resident_src}")

    if img_bin and img_bin.is_file():
        title_romfs.mkdir(parents=True, exist_ok=True)
        dest_img = title_romfs / "img.bin"
        print(f"[layeredfs] copying img.bin ({img_bin.stat().st_size:,} bytes) ...")
        shutil.copy2(img_bin, dest_img)
        _patch_extdata_icon(dest_img)

    dest_code = title_root / "code.bin"
    # Drop leaves LayeredFS off. When it is turned back on, still ship the
    # same code.bin the CIA injects — not vanilla, and not only if --patch-code.
    prebuilt = patched_code if patched_code and patched_code.is_file() else None
    if prebuilt is None and not patch_code and NAME_INPUT_CODE.is_file():
        prebuilt = NAME_INPUT_CODE
    if prebuilt is not None:
        dest_code.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(prebuilt, dest_code)
        print(f"[layeredfs] code.bin <- {prebuilt}")
        if install_sd_code:
            install_luma_title_code(prebuilt)
    elif patch_code:
        src = code_bin_src if code_bin_src and code_bin_src.is_file() else find_vanilla_code()
        if src is None or not src.is_file():
            looked = code_bin_src or DEFAULT_CODE_BIN
            raise PatchError(
                f"--patch-code needs a vanilla code.bin (not found: {looked}). "
                "Pass --code-bin PATH, set NLPP_VANILLA_CODE, or extract via "
                f"rebuild --rom (cache: {CACHE_VANILLA_CODE})."
            )
        from patch_code import write_patched_code_bin

        write_patched_code_bin(src, dest_code, force=True)
        print("[layeredfs] code.bin (single-pane name draw)")
        if install_sd_code:
            install_luma_title_code(dest_code)

    if romfs_overlay is not None:
        apply_romfs_overlay(title_romfs, romfs_overlay)

    # Patch names in the overlay tree (dbin tokens → plain Takane/Rinko/Nene, etc.)
    apply_name_patches(title_romfs, skip=skip_name_patches)

    readme = out_dir / "README.txt"
    title_folder = f"{TITLE_ID}"
    readme.write_text(
        "\n".join(
            [
                *_BROKEN_BANNER,
                "New Love Plus+ English — LayeredFS overlay (DEV TESTING ONLY)",
                f"Title ID: {TITLE_ID}",
                "",
                "THIS DOES NOT WORK. It white-screens on real 3DS hardware with",
                "Luma (v10.3 and v13), even with an unmodified img.bin. It is here",
                "only so developers can test and debug. No support will be provided.",
                "",
                "USE THE CIA INSTEAD: install out/NewLovePlusPlus-EN.cia with FBI.",
                "Never use this overlay and the CIA together: that applies the",
                "patch twice.",
                "",
                "=== Dev testing: emulator (Azahar / Citra) ===",
                "",
                f"Copy luma/titles/{title_folder} from this zip to:",
                "  %AppData%/Azahar/load/mods/",
                "  (or your Citra load/mods/ folder)",
                "",
                "=== Dev testing: real 3DS (expect a white screen) ===",
                "",
                "Copy the luma folder from this zip to the root of the SD card so",
                f"you get SD:/luma/titles/{title_folder}/ (romfs/ + code.bin), then",
                "turn on Enable game patching in Luma config. To undo, delete",
                f"SD:/luma/titles/{title_folder}/ and install the CIA.",
                "",
                "=== What is inside ===",
                "",
                "  romfs/script/bin/{NLP_01,NLP_02,script}/*.dbin2  — English dialog",
                "  romfs/SystemData/.../textresource_resident_jpn.trb — heroine names",
                "  romfs/img.bin — English UI textures (when UI bake was included)",
                "  code.bin — release/name_input_code.bin from the same build",
                "    (English graphics load only with it beside romfs/).",
                "",
                "Why it fails: docs/layeredfs-investigation.md",
                "",
                *_BROKEN_BANNER,
            ]
        ),
        encoding="utf-8",
    )
    # Older runs also wrote LAYEREDFS_README.txt with the same text.
    leftover = out_dir / "LAYEREDFS_README.txt"
    leftover.unlink(missing_ok=True)
    print(f"[layeredfs] wrote {count} scripts under {title_root}")
    return count


def _resolve_source_img_bin(args: argparse.Namespace) -> Path:
    """Vanilla img.bin used as the pack base (never overwrite the dump in-place)."""
    explicit = Path(args.img_bin).resolve() if args.img_bin else DEFAULT_IMG_BIN
    if explicit.is_file():
        return explicit
    if DEFAULT_IMG_BIN.is_file():
        return DEFAULT_IMG_BIN.resolve()
    raise PatchError(
        "No source img.bin for UI packing. Pass --img-bin path/to/romfs/img.bin "
        f"(tried {explicit})."
    )


def resolve_inject_img(args: argparse.Namespace) -> Path:
    """Prefer release/bake_img.bin; fall back to cache/new_img.bin / --packed-img."""
    explicit = Path(args.packed_img).resolve() if args.packed_img else None
    default_packed = DEFAULT_PACKED_IMG.resolve()
    # --repack-images always targets the optional PNG path (not gold bake).
    if args.repack_images:
        return explicit if explicit is not None else default_packed
    # Explicit non-default --packed-img wins.
    if explicit is not None and explicit != default_packed:
        return explicit
    if DEFAULT_BAKE_IMG.is_file():
        return DEFAULT_BAKE_IMG.resolve()
    if explicit is not None:
        return explicit
    return default_packed


def _title_pkg_has_eng_patch(img_path: Path, *, pkg_idx: int = 5261) -> bool:
    """True if Title.arc pkg contains ``timg/Eng_Patch.bclim`` (gold Eng badge)."""
    # Local imports: nlpp-tools + darcutil are heavy; only needed for this check.
    sys.path.insert(0, str(ROOT / "tools" / "nlpp-tools"))
    sys.path.insert(0, str(ROOT / "src"))
    from darcutil import DarcArchive
    from img import ARC, FileWindow, Image as ImgBin, Package

    raw = img_path.read_bytes()
    im = ImgBin(str(img_path))
    im.parse(False)
    if pkg_idx >= len(im.entries) or im.entries[pkg_idx] is None:
        return False
    res = im.entries[pkg_idx]
    blob = raw[res.fw.base_offset : res.fw.base_offset + res.fw.len()]
    tmp = img_path.parent / f"_engpatch_check_{pkg_idx}.bin"
    tmp.write_bytes(blob)
    try:
        pkg = Package(FileWindow(str(tmp)), 0)
        pkg.parse(False)
        arc = next((e for e in pkg.entries if isinstance(e, ARC)), None)
        if arc is None:
            return False
        darc = DarcArchive(bytearray(arc.parsed()))
        return darc.find("timg/Eng_Patch.bclim") is not None
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def _patch_extdata_icon(img_path: Path) -> None:
    """English name for System Settings > Data Management > Extra Data.

    Patches the injected copy, never the gold bake, so every bake gets it.
    """
    try:
        changed = patch_img_extdata_icon(img_path)
    except (ValueError, OSError, struct.error) as exc:
        print(f"[meta] extra-data SMDH left as is: {exc}")
        return
    if changed:
        print(
            f"[meta] extra-data SMDH (img.bin ICN 5376) -> {SHORT_TITLE!r}; "
            "applies to extra data created after install"
        )


def _require_img_idx_sync(img_path: Path, *, context: str) -> None:
    """Every PAK's img.bin idx dec_len must equal its PACK header dec_len.

    The game allocates from the idx size and decompresses the PACK size; a
    stale idx smashes the next heap header (malloc abort at 0x10DE4C).
    """
    from pack_images import img_idx_mismatches

    bad = img_idx_mismatches(img_path)
    if not bad:
        return
    rows = "\n".join(f"    pkg {i}: idx {a} != PACK {b}" for i, a, b in bad)
    raise PatchError(
        f"{context} has stale img.bin idx sizes (heap overflow on load): {img_path}\n"
        f"{rows}\n"
        "  Fix: re-splice the package with pack_images.splice_packages_into_img."
    )


def _require_eng_patch(img_path: Path, *, context: str) -> None:
    if _title_pkg_has_eng_patch(img_path):
        print(f"[images] Eng Patch badge present in Title pkg 5261 ({context})")
        return
    raise PatchError(
        f"{context} missing Title Eng_Patch badge (pkg 5261): {img_path}\n"
        "  Stale LayeredFS/luma imgs often have EN menus but no badge.\n"
        "  Fix: python tools/deploy_title_engpatch_en.py\n"
        "       (NLPP_DEPLOY_IMG=release/bake_img.bin), then Drop with that bake."
    )


def _require_name_input_for_ui(args: argparse.Namespace) -> None:
    """Full UI CIA must inject Profile name-input ExeFS (no soft skip)."""
    if not args.inject_code and not args.patch_code:
        raise PatchError(
            "Profile name-input code.bin is required for a full UI patch.\n"
            "  Missing --inject-code / --patch-code.\n"
            "  Fix: python tools/rebuild_bake_img.py --rom your.cia|.3ds\n"
            "       (writes release/name_input_code.bin), then Drop again."
        )
    if args.inject_code and not Path(args.inject_code).is_file():
        raise PatchError(
            f"Profile name-input missing: {args.inject_code}\n"
            "  Fix: python tools/rebuild_bake_img.py --rom your.cia|.3ds"
        )


GEMINI_SMS_IMG = "img_gemini_sms.bin"


def _apply_gemini_sms(img: Path, work: Path) -> Path:
    """Splice Gemini SMS into a copy of img.bin. Leaves the bake and XML alone.

    A file in assets/sms_contrib/ replaces that heroine's Gemini dictionary.
    """
    if not _env_flag("NLPP_INCLUDE_GEMINI_NENE"):
        return img
    sms_dir = ROOT / "assets" / "gemini_heroines" / "sms"
    if not (sms_dir / "maildic_m.en.xml").is_file():
        raise PatchError(f"Gemini SMS missing: {sms_dir}")
    dest = work / GEMINI_SMS_IMG
    print(f"[sms] copying {img.name} and splicing Gemini SMS")
    shutil.copy2(img, dest)
    script = ROOT / "tools" / "deploy_sms_maildic_en.py"
    _run(
        [
            sys.executable,
            str(script),
            "--img",
            str(dest),
            "--en-dir",
            str(sms_dir),
            "--no-backup",
        ]
    )
    return dest


def pack_ui_images(args: argparse.Namespace, work: Path) -> Path:
    """Inject gold bake, or pack assets/images into cache/new_img.bin."""
    from pack_images import PackError, pack_images

    images = Path(args.images).resolve()
    out_img = resolve_inject_img(args)
    out_img.parent.mkdir(parents=True, exist_ok=True)
    img_work = work / "img_work"

    # Gold bake: inject as-is (regenerate via tools/rebuild_bake_img.py).
    if (
        not args.repack_images
        and out_img.resolve() == DEFAULT_BAKE_IMG.resolve()
        and DEFAULT_BAKE_IMG.is_file()
    ):
        print(f"[images] using gold bake: {out_img}")
        print("         (rebuild with: python tools/rebuild_bake_img.py)")
        _require_eng_patch(out_img, context="gold bake")
        _require_img_idx_sync(out_img, context="gold bake")
        return out_img

    # Default: reuse PNG cache when present. --repack-images forces a rebuild.
    reuse = (not args.repack_images) and (
        args.reuse_packed_img or out_img.is_file()
    )
    if reuse and out_img.is_file():
        print(f"[images] reusing packed img.bin: {out_img}")
        print("         (delete it or pass --repack-images to rebuild from assets/images)")
        print(
            "         (gold bake: python tools/rebuild_bake_img.py "
            "→ release/bake_img.bin)"
        )
        # Explicit --packed-img (rebuild_test_cia / luma / Azahar) must still
        # carry the Eng Patch badge — stale Aug LayeredFS imgs omit it.
        _require_eng_patch(out_img, context=f"packed img {out_img}")
        _require_img_idx_sync(out_img, context=f"packed img {out_img}")
        return out_img

    src_img = _resolve_source_img_bin(args)
    workers = getattr(args, "image_workers", None)
    fine_tune = bool(getattr(args, "image_fine_tune", False))
    if not DEFAULT_BAKE_IMG.is_file():
        print(
            "[images] NOTE: release/bake_img.bin missing — packing PNG-only "
            "cache/new_img.bin (incomplete vs gold). "
            "Prefer: python tools/rebuild_bake_img.py",
            flush=True,
        )
    print(f"[images] packing UI PNGs from {images}")
    print(f"         base img.bin: {src_img}")
    print(f"         output:       {out_img}")
    print(
        "         (same-size BCLIM; exact-zlib"
        f"{' + fine-tune' if fine_tune else '; fine-tune off — use --image-fine-tune to enable'})"
    )
    try:
        pack_images(
            images,
            src_img,
            img_work,
            out_img,
            only_keys=None,
            workers=workers,
            fine_tune=fine_tune,
        )
    except PackError as exc:
        raise PatchError(f"image packing failed: {exc}") from exc
    if not getattr(args, "keep_work", False):
        remove_scratch(img_work, label="img_work")
    return out_img


def _layeredfs_title_dir(out_dir: Path) -> Path:
    return out_dir / TITLE_ID


def _discard_layeredfs_drop(out_dir: Path) -> None:
    """Delete a LayeredFS drop (title folder + README) and prune empty parents."""
    title_dir = _layeredfs_title_dir(out_dir)
    remove_scratch(title_dir, label=f"failed LayeredFS {title_dir}")
    readme = out_dir / "README.txt"
    if readme.is_file():
        try:
            readme.unlink()
        except OSError as exc:
            print(f"[layeredfs] warning: {readme}: {exc}")
    try:
        if out_dir.is_dir() and not any(out_dir.iterdir()):
            out_dir.rmdir()
        parent = out_dir.parent
        out_root = (ROOT / "out").resolve()
        if (
            parent.is_dir()
            and parent.resolve() != out_root
            and path_is_under(parent, out_root)
            and not any(parent.iterdir())
        ):
            parent.rmdir()
    except OSError:
        pass


def _discard_partial_out_cia(out_cia: Path) -> None:
    """Remove a CIA left behind by a failed rebuild, plus an empty parent under out/."""
    try:
        if out_cia.is_file():
            print(f"[cleanup] removing incomplete CIA {out_cia}")
            out_cia.unlink()
    except OSError as exc:
        print(f"[cleanup] warning: {out_cia}: {exc}")
        return
    try:
        parent = out_cia.parent
        out_root = (ROOT / "out").resolve()
        if (
            parent.is_dir()
            and parent.resolve() != out_root
            and path_is_under(parent, out_root)
            and not any(parent.iterdir())
        ):
            parent.rmdir()
    except OSError:
        pass


def _discard_install_choice_note() -> None:
    """Remove out/dev_testing/ (README + LayeredFS zip) after a failed CIA rebuild."""
    folder = ROOT / "out" / OUT_DEV_TESTING_NAME
    if not folder.exists():
        return
    remove_scratch(folder, label=f"install-choice note {folder}")


def _discard_outputs_after_cia_failure(
    layeredfs_out: Path | None,
    *,
    out_cia: Path | None,
) -> None:
    """On CIA rebuild failure, delete everything this run already wrote under out/."""
    if layeredfs_out is not None:
        title_dir = _layeredfs_title_dir(layeredfs_out)
        if title_dir.is_dir() or (layeredfs_out / "README.txt").is_file():
            print()
            print("=== LayeredFS removed ===")
            if title_dir.is_dir():
                print(f"Folder:  {title_dir}")
            print(
                "CIA rebuild failed. Removed the LayeredFS folder built by this run."
            )
            _discard_layeredfs_drop(layeredfs_out)
    if out_cia is not None:
        _discard_partial_out_cia(out_cia)
    _discard_install_choice_note()


def rebuild_patched_cia(
    args: argparse.Namespace,
    *,
    rom_in: Path,
    kind: str,
    dbin_root: Path,
    work: Path,
    out_cia: Path,
    packed_img: Path | None,
    romfs_overlay: Path | None,
) -> int:
    """Extract, inject, and rebuild the output CIA. Returns the CIA title version."""
    tick("extract", 0.0)
    # 1–2) Extract game CXI (+ optional manual) from decrypted rom
    title_ver: int | None = None
    if args.cxi and Path(args.cxi).is_file():
        cxi = Path(args.cxi).resolve()
        manual = Path(args.manual).resolve() if args.manual else None
        title_ver = parse_title_version(rom_in)
        print(f"[extract] using provided CXI: {cxi}")
    elif (
        kind == "cia"
        and DEFAULT_EXTRACTED.is_dir()
        and any(DEFAULT_EXTRACTED.glob("content.0000.*"))
    ):
        c0 = sorted(DEFAULT_EXTRACTED.glob("content.0000.*"))[0]
        c1s = sorted(DEFAULT_EXTRACTED.glob("content.0001.*"))
        cxi, manual = c0, (c1s[0] if c1s else None)
        title_ver = parse_title_version(rom_in)
        print(f"[extract] using sibling extracted/: {cxi.name}")
    else:
        cxi, manual, title_ver = prepare_cxi_from_rom(
            rom_in,
            work,
            kind=kind,
            assume_decrypted=args.assume_decrypted,
        )

    parts = split_cxi(cxi, work / "ncch_parts")
    tick("extract", 1.0)
    tick("RomFS", 0.0)
    keep_work = bool(getattr(args, "keep_work", False))

    def _drop(path: Path | None, label: str | None = None) -> None:
        if keep_work:
            return
        remove_scratch(path, label=label)

    # Original CXI is redundant once NCCH parts exist (keep sibling extracted/).
    if path_is_under(cxi, work):
        _drop(cxi, "extracted CXI")

    # 3) RomFS tree + inject
    reuse = Path(args.romfs).resolve() if args.romfs else (
        DEFAULT_ROMFS if DEFAULT_ROMFS.is_dir() else None
    )
    # Prefer linking/copying an existing RomFS tree; fall back to extracting romfs.bin.
    if args.in_place_romfs and reuse:
        romfs_dir = reuse
        print(f"[romfs] in-place inject into {romfs_dir}")
    else:
        romfs_work = work / "romfs"
        if reuse and (reuse / "script" / "bin" / "script").is_dir():
            if args.link_romfs:
                if romfs_work.exists():
                    # Only remove empty junction/dir we created previously
                    try:
                        romfs_work.rmdir()
                    except OSError:
                        shutil.rmtree(romfs_work)
                print(f"[romfs] junction -> {reuse}")
                _run(["cmd", "/c", "mklink", "/J", str(romfs_work), str(reuse)])
                romfs_dir = romfs_work
            elif (romfs_work / "script" / "bin" / "script").is_dir():
                print(f"[romfs] reusing work tree: {romfs_work}")
                romfs_dir = romfs_work
            else:
                print(f"[romfs] copying base tree from {reuse} (slow once) ...")
                if romfs_work.exists():
                    shutil.rmtree(romfs_work)
                shutil.copytree(reuse, romfs_work)
                romfs_dir = romfs_work
        else:
            romfs_dir = ensure_romfs_dir(parts["romfs"], romfs_work, reuse=None)

    # Tree is on disk; the split romfs.bin (~1GB+) can go.
    _drop(parts.get("romfs"), "split romfs.bin")

    injected = inject_dbin2(romfs_dir, dbin_root)
    print(f"[inject] total .dbin2 files: {injected}")

    if packed_img is not None:
        dest_img = romfs_dir / "img.bin"
        print(f"[inject] img.bin -> {dest_img}")
        shutil.copy2(packed_img, dest_img)
        _patch_extdata_icon(dest_img)
        _require_eng_patch(dest_img, context="injected img.bin")
        _require_img_idx_sync(dest_img, context="injected img.bin")

    if romfs_overlay is not None:
        apply_romfs_overlay(romfs_dir, romfs_overlay)

    # Heroine names: plain English in dialog scripts + UI name tables.
    apply_name_patches(romfs_dir, skip=args.skip_name_patches)

    if args.inject_code and args.patch_code:
        raise PatchError("use either --inject-code or --patch-code, not both")
    if args.inject_code:
        parts = dict(parts)
        parts["exefs"] = inject_exefs_code(parts["exefs"], work, Path(args.inject_code))
    elif args.patch_code:
        parts = dict(parts)
        parts["exefs"] = patch_exefs_code(parts["exefs"], work)

    if not getattr(args, "skip_cia_meta", False):
        parts = apply_cia_metadata(
            parts,
            work,
            region_name=getattr(args, "cia_region", "usa"),
        )

    _drop(work / "exefs_injected", "ExeFS unpack")
    _drop(work / "exefs_smdh", "SMDH unpack")
    _drop(work / "exefs_patched", "code-patch unpack")
    _drop(work / "code_inject_cmp.bin")
    _drop(work / "code_namepatch_dec.bin")

    # 4) Rebuild containers
    tick("RomFS", 1.0)
    tick("rebuild CIA", 0.0)
    new_romfs = work / "romfs_patched.bin"
    rebuild_romfs(romfs_dir, new_romfs)

    # Injected tree is packed; do not delete in-place / external RomFS.
    in_place = bool(args.in_place_romfs and reuse)
    if not in_place and path_is_under(romfs_dir, work):
        _drop(romfs_dir, "injected RomFS tree")

    patched_cxi = work / "patched.cxi"
    rebuild_cxi(parts, new_romfs, patched_cxi)
    _drop(new_romfs, "romfs_patched.bin")
    _drop(work / "ncch_parts")
    _drop(work / "exefs_injected.bin")
    _drop(work / "exefs_smdh.bin")
    _drop(work / "exefs_namepatch.bin")

    title_ver = resolve_cia_title_version(args, title_ver)
    rebuild_cia(patched_cxi, manual, out_cia, title_ver)
    _drop(patched_cxi, "patched.cxi")

    if not keep_work:
        cleanup_patch_artifacts(
            work,
            out_cia=out_cia,
            packed_img=packed_img,
        )
    tick("rebuild CIA", 1.0)
    return title_ver


def parse_title_version(cia: Path) -> int | None:
    info = _ctrtool_info(cia)
    m = re.search(r"TitleVersion:\s*.*?\((\d+)\)", info)
    if m:
        return int(m.group(1))
    m = re.search(r"Version:\s*(\d+)", info)
    return int(m.group(1)) if m else None


def next_cia_title_version(
    source_ver: int | None,
    *,
    release_ver: int | None = None,
    explicit: int | None = None,
    keep_source: bool = False,
) -> int:
    """CIA title version for this RC — not per-build auto increment.

    Default is ``CIA_TITLE_VERSION`` from ``patcher_version.py`` (bump that
    integer when merging an RC into main). Fresh clones then ship the same
    number as everyone else instead of resetting to dump+1.

    If the dump's version is already >= the pin (e.g. hShop CIA at 32), warn
    and use dump+1 so the build still finishes and FBI can install-over
    without deleting saves/extra data. Does not hard-fail.
    """
    src = source_ver if source_ver is not None else 0
    if src < 0 or src > TITLE_VER_MAX:
        raise PatchError(f"source title version {src} out of range 0..{TITLE_VER_MAX}")
    pin = CIA_TITLE_VERSION if release_ver is None else release_ver

    if keep_source:
        print(
            f"[cia] title version {src} (same as dump; FBI may ask to delete "
            "the title and wipe extra data)"
        )
        return src

    if explicit is not None:
        if explicit < 0 or explicit > TITLE_VER_MAX:
            raise PatchError(
                f"--title-ver {explicit} out of range 0..{TITLE_VER_MAX}"
            )
        print(
            f"[cia] title version {explicit} (--title-ver; install over the "
            "existing title, do not delete)"
        )
        return explicit

    if pin < 1 or pin > TITLE_VER_MAX:
        raise PatchError(
            f"CIA_TITLE_VERSION {pin} out of range 1..{TITLE_VER_MAX} "
            "(set it in src/patcher_version.py)"
        )
    if src >= pin:
        # Soft warn only: hard-failing blocked hShop/re-patched dumps (e.g. ver
        # 32) while CIA_TITLE_VERSION still trailed. Still stamp a version above
        # the dump so FBI can install-over without deleting the title (saves /
        # extra data). Prefer bumping CIA_TITLE_VERSION on the next RC merge.
        if src >= TITLE_VER_MAX:
            print(
                paint(
                    f"[cia] WARNING: dump title version {src} >= CIA_TITLE_VERSION "
                    f"{pin}, and cannot bump past {TITLE_VER_MAX}; keeping dump "
                    "version (FBI may ask to delete the title and wipe extra data). "
                    "Increase CIA_TITLE_VERSION in src/patcher_version.py when you can.",
                    "91",
                )
            )
            return src
        chosen = src + 1
        print(
            paint(
                f"[cia] WARNING: dump title version {src} >= CIA_TITLE_VERSION {pin}. "
                f"Using {chosen} so FBI can install over without deleting saves/"
                "extra data. Increase CIA_TITLE_VERSION in src/patcher_version.py "
                "(bump on each RC merge to main).",
                "91",
            )
        )
        return chosen
    print(
        f"[cia] title version {pin} ({PATCHER_RELEASE}, CIA_TITLE_VERSION; "
        f"dump {src} — bump the constant when merging RC to main)"
    )
    return pin


def resolve_cia_title_version(
    args: argparse.Namespace, source_ver: int | None
) -> int:
    explicit = getattr(args, "title_ver", None)
    keep = bool(getattr(args, "keep_title_ver", False))
    if explicit is not None and keep:
        raise PatchError("use either --title-ver or --keep-title-ver, not both")
    return next_cia_title_version(
        source_ver,
        explicit=explicit,
        keep_source=keep,
    )


def sha1_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha1()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_cia_sha1(
    cia: Path,
    expected: str | None = None,
    *,
    allowed: frozenset[str] | set[str] | None = None,
) -> str:
    """Verify CIA SHA-1 against one digest or the known-dump allowlist."""
    if expected:
        allowed_set = {expected.lower()}
    else:
        allowed_set = {h.lower() for h in (allowed or ALLOWED_CIA_SHA1)}

    print(f"[hash] computing SHA-1 of {cia.name} ...")
    digest = sha1_file(cia)
    print(f"[hash] got:      {digest}")
    if len(allowed_set) == 1:
        only = next(iter(allowed_set))
        print(f"[hash] expected: {only}")
    else:
        print(f"[hash] allowed:  {len(allowed_set)} known dumps")

    if digest.lower() not in allowed_set:
        listed = "\n".join(f"    {h}" for h in sorted(allowed_set))
        raise PatchError(
            "Dump SHA-1 mismatch - refusing to patch.\n"
            f"  file:     {cia}\n"
            f"  got:      {digest}\n"
            f"  allowed:\n{listed}\n"
            "Use a matching New Love Plus+ dump (.cia / .3ds / .cci). "
            "Many decrypted CIAs will not match these hashes."
        )
    print("[hash] OK")
    return digest


def emit_spotpass_inject(args: argparse.Namespace) -> None:
    """Build SpotPass boss info.dat into out/ (default: real3ds). Soft-fail on errors."""
    if getattr(args, "skip_spotpass", False):
        print("[spotpass] skipped (--skip-spotpass)")
        return
    mode = getattr(args, "spotpass_mode", "real3ds") or "real3ds"
    script = TOOLS / "build_spotpass_inject.py"
    if not script.is_file():
        print(f"[spotpass] warning: missing {script}")
        return
    # Importable API (same process) so patch_cia does not depend on PATH.
    import importlib.util

    spec = importlib.util.spec_from_file_location("nlpp_build_spotpass_inject", script)
    if spec is None or spec.loader is None:
        print(f"[spotpass] warning: cannot load {script}")
        return
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        install = None
        if getattr(args, "spotpass_install_azahar", False):
            install = True
        flat = mod.build_inject(mode, install_azahar_sdmc=install)
        print(f"[spotpass] wrote {flat}")
    except Exception as exc:
        print(f"[spotpass] warning: {exc}")


def _summary_line(status: str, label: str, detail: str = "") -> str:
    """One summary row: status is OK / SKIPPED / OFF / WARN."""
    mark = {
        "OK": "[OK]     ",
        "SKIPPED": "[SKIPPED]",
        "OFF": "[OFF]    ",
        "WARN": "[WARN]   ",
    }.get(status, f"[{status}]")
    if detail:
        return f"  {mark} {label}: {detail}"
    return f"  {mark} {label}"


def build_patch_summary(
    *,
    out_cia: Path | None,
    packed_img: Path | None,
    layered_img: Path | None,
    layeredfs_out: Path | None,
    romfs_overlay: Path | None,
    args: argparse.Namespace,
    layeredfs_only: bool = False,
    eng_patch: bool | None = None,
    elapsed: str | None = None,
    started_at: str | None = None,
    title_ver: int | None = None,
) -> list[str]:
    """Human-readable include/skip report for the end of a patch run.

    Callers may pass ``eng_patch`` when already known; otherwise the packed img
    is probed (None = not applicable / not checked).
    """
    lines: list[str] = [
        "",
        "=" * 60,
        "  PATCH SUMMARY — read this before testing",
        "=" * 60,
    ]

    lines.append(_summary_line("OK", "Dialog scripts (.dbin2)", "injected"))
    if _env_flag("NLPP_INCLUDE_GEMINI_NENE") or getattr(
        args, "include_gemini_nene", False
    ):
        lines.append(
            _summary_line(
                "OK",
                "Gemini Nene, Rinko, and SMS",
                "machine pass, unreviewed (assets/gemini_heroines)",
            )
        )
    else:
        lines.append(
            _summary_line(
                "SKIPPED",
                "Gemini Nene, Rinko, and SMS",
                "community Nene/Rinko layer, Japanese SMS",
            )
        )

    if CONTRIB_DBIN.is_dir():
        contrib_stems = {path.stem for path in CONTRIB_DBIN.glob("*/*.dbin2")}
        if contrib_stems:
            lines.append(
                _summary_line(
                    "OK",
                    "Contributor dialogue",
                    f"{len(contrib_stems)} script(s) from assets/script_contrib",
                )
            )

    if layeredfs_only:
        lines.append(
            _summary_line(
                "SKIPPED",
                "CIA HOME-menu metadata",
                "LayeredFS-only — SMDH is baked into the CIA, not the overlay",
            )
        )
    elif getattr(args, "skip_cia_meta", False):
        lines.append(
            _summary_line(
                "SKIPPED",
                "CIA HOME-menu metadata",
                "--skip-cia-meta (Japanese title/region kept)",
            )
        )
    else:
        region_key = getattr(args, "cia_region", "usa")
        try:
            _lock, product, label = resolve_region(region_key)
        except ValueError:
            label, product = region_key, "?"
        lines.append(
            _summary_line(
                "OK",
                "CIA HOME-menu metadata",
                f"{SHORT_TITLE} / {label} / {product} (title ID unchanged)",
            )
        )

    if layeredfs_only:
        lines.append(
            _summary_line(
                "SKIPPED",
                "CIA title version",
                "LayeredFS-only — no CIA",
            )
        )
    elif title_ver is not None:
        if getattr(args, "keep_title_ver", False):
            lines.append(
                _summary_line(
                    "WARN",
                    "CIA title version",
                    f"{title_ver} (same as dump; FBI may ask to delete the title)",
                )
            )
        else:
            lines.append(
                _summary_line(
                    "OK",
                    "CIA title version",
                    f"{title_ver} ({PATCHER_RELEASE}; CIA_TITLE_VERSION — bump when merging RC to main)",
                )
            )

    if args.no_images or not args.with_images:
        lines.append(
            _summary_line(
                "SKIPPED",
                "UI img.bin (menus / Eng Patch)",
                "--no-images or images disabled — menus stay JP",
            )
        )
        lines.append(
            _summary_line(
                "SKIPPED",
                "Eng Patch title badge",
                "needs gold bake img.bin",
            )
        )
    elif packed_img is not None:
        # Injection hard-fails, so a packed img here was injected. The Gemini
        # SMS copy lives in the work dir, which cleanup deletes before this.
        if packed_img.name == GEMINI_SMS_IMG:
            kind = "gold bake + Gemini SMS"
        elif packed_img.resolve() == DEFAULT_BAKE_IMG.resolve():
            kind = "gold bake"
        else:
            kind = "packed img"
        lines.append(
            _summary_line("OK", "UI img.bin (menus / chrome)", f"{kind}: {packed_img}")
        )
        if eng_patch is None and packed_img.is_file():
            try:
                eng_patch = _title_pkg_has_eng_patch(packed_img)
            except Exception:  # noqa: BLE001 — summary must not crash the run
                eng_patch = None
        if eng_patch is True:
            lines.append(
                _summary_line(
                    "OK", "Eng Patch title badge", "Title pkg 5261 has Eng_Patch"
                )
            )
        elif eng_patch is False:
            lines.append(
                _summary_line(
                    "WARN",
                    "Eng Patch title badge",
                    "MISSING in injected img — should have hard-failed",
                )
            )
        else:
            lines.append(
                _summary_line("WARN", "Eng Patch title badge", "could not verify")
            )
    else:
        lines.append(
            _summary_line(
                "SKIPPED",
                "UI img.bin (menus / Eng Patch)",
                "not injected — menus stay JP",
            )
        )

    if getattr(args, "inject_code", None):
        p = Path(args.inject_code)
        if p.is_file():
            lines.append(_summary_line("OK", "Profile name-input code.bin", str(p)))
        else:
            lines.append(
                _summary_line("WARN", "Profile name-input code.bin", f"missing: {p}")
            )
    elif getattr(args, "patch_code", False):
        lines.append(
            _summary_line("OK", "Profile name-input", "--patch-code (single-pane)")
        )
    else:
        lines.append(
            _summary_line(
                "SKIPPED",
                "Profile name-input code.bin",
                "no --inject-code / --patch-code",
            )
        )

    if romfs_overlay is not None and Path(romfs_overlay).is_dir():
        lines.append(
            _summary_line("OK", "RomFS overlay (TRB etc.)", str(romfs_overlay))
        )
    else:
        lines.append(
            _summary_line("SKIPPED", "RomFS overlay (TRB etc.)", "none applied")
        )

    if getattr(args, "skip_name_patches", False):
        lines.append(
            _summary_line(
                "SKIPPED", "Heroine name table patches", "--skip-name-patches"
            )
        )
    else:
        lines.append(_summary_line("OK", "Heroine name table patches", "applied"))

    if getattr(args, "skip_hash", False):
        lines.append(_summary_line("SKIPPED", "Input CIA SHA-1 check", "--skip-hash"))
    else:
        lines.append(_summary_line("OK", "Input CIA SHA-1 check", "verified"))

    if layeredfs_only:
        lines.append(_summary_line("OFF", "Output CIA", "LayeredFS-only mode"))
    elif out_cia is not None and out_cia.is_file():
        lines.append(
            _summary_line(
                "OK",
                "Output CIA",
                f"{out_cia} ({out_cia.stat().st_size:,} bytes)",
            )
        )
    else:
        lines.append(_summary_line("WARN", "Output CIA", "missing"))

    zipped = (
        layeredfs_out.parent / LAYEREDFS_ZIP_NAME if layeredfs_out is not None else None
    )
    if zipped is not None and zipped.is_file():
        lines.append(
            _summary_line(
                "OK",
                "Luma LayeredFS",
                f"{zipped} (BROKEN on hardware, dev testing only)",
            )
        )
    elif layeredfs_out is not None and _layeredfs_title_dir(layeredfs_out).is_dir():
        lines.append(
            _summary_line(
                "OK",
                "Luma LayeredFS",
                str(_layeredfs_title_dir(layeredfs_out)),
            )
        )
    elif layeredfs_out is not None and layered_img is None:
        lines.append(
            _summary_line(
                "WARN",
                "Luma LayeredFS",
                "path set but UI img.bin was not included",
            )
        )
    elif layeredfs_out is not None:
        lines.append(_summary_line("OK", "Luma LayeredFS", str(layeredfs_out)))
    else:
        lines.append(_summary_line("SKIPPED", "Luma LayeredFS", "not requested"))

    if elapsed:
        detail = elapsed if not started_at else f"{elapsed}  (started {started_at})"
        lines.append(_summary_line("OK", "Time to finish", detail))

    lines.append("=" * 60)
    images_off = args.no_images or not args.with_images or packed_img is None
    name_on = bool(
        getattr(args, "inject_code", None) or getattr(args, "patch_code", False)
    )
    if images_off and name_on:
        lines.append(
            "  !! Name-input ON but UI img OFF → JP menus, no Eng Patch badge."
        )
        lines.append(
            "  !! That is not a full English patch. Re-run with release/bake_img.bin."
        )
        lines.append("=" * 60)
    lines.append("")
    return lines


def resolve_started_unix(args: argparse.Namespace | None = None) -> float | None:
    """Drop CIA wall-clock start: ``--started-unix``, else ``NLPP_T0`` env."""
    raw = getattr(args, "started_unix", None) if args is not None else None
    parsed = parse_unix_start(raw)
    if parsed is not None:
        return parsed
    return parse_unix_start(os.environ.get("NLPP_T0"))


def summary_timing(
    timer: RunTimer,
    args: argparse.Namespace | None = None,
    *,
    now: float | None = None,
) -> tuple[str, str]:
    """Elapsed + started_at for PATCH SUMMARY.

    Drop CIA stamps ``NLPP_T0`` before pip / SHA-1 / gold bake. The CIA
    ``RunTimer`` only covers inject, so without this the summary stays ~1m.
    """
    t0 = resolve_started_unix(args)
    if t0 is not None:
        return elapsed_since_unix(t0, now=now), format_started_at(t0)
    return timer.elapsed_str(), timer.started_at


def _env_flag(name: str) -> bool:
    return str(os.environ.get(name, "")).strip().lower() in {"1", "true", "yes", "on"}


def default_patch_log_path(*, when: datetime | None = None) -> Path:
    """Single run log at ``out/log.txt`` (``when`` is unused; kept for callers)."""
    del when
    return ROOT / "out" / OUT_LOG_NAME


def resolve_patch_log_path(args: argparse.Namespace) -> Path | None:
    """Where to write the PATCH SUMMARY, or None to skip.

    Default: ``out/log.txt``, appended after a gold-rebuild section when that
    file already exists. ``--no-log`` or ``NLPP_NO_LOG=1`` disables. ``--log
    PATH`` writes that file (or ``log.txt`` inside PATH when PATH is a directory).
    """
    if getattr(args, "no_log", False) or _env_flag("NLPP_NO_LOG"):
        return None
    raw = getattr(args, "log", None)
    if raw:
        p = Path(raw).expanduser()
        if p.is_dir():
            return (p / OUT_LOG_NAME).resolve()
        return p.resolve()
    return default_patch_log_path()


def summary_status_counts(lines: list[str]) -> dict[str, int]:
    """Count [OK] / [SKIPPED] / [OFF] / [WARN] rows in a PATCH SUMMARY."""
    counts = {"OK": 0, "SKIPPED": 0, "OFF": 0, "WARN": 0}
    for line in lines:
        for status in counts:
            token = f"[{status}]"
            if token in line:
                counts[status] += 1
                break
    return counts


def format_patch_log(
    lines: list[str],
    *,
    rom_in: Path | None = None,
    out_cia: Path | None = None,
    when: datetime | None = None,
) -> str:
    """Header + PATCH SUMMARY text for a saved log file."""
    now = when or datetime.now()
    counts = summary_status_counts(lines)
    result = (
        f"{counts['OK']} OK, {counts['SKIPPED']} SKIPPED, "
        f"{counts['WARN']} WARN, {counts['OFF']} OFF"
    )
    header = [
        f"New Love Plus+ English Patcher  {PATCHER_RELEASE}",
        f"Logged: {now.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Result: {result}",
    ]
    if rom_in is not None:
        header.append(f"Input:  {rom_in}")
    if out_cia is not None:
        header.append(f"Output: {out_cia}")
    header.append("")
    body = "\n".join(lines).strip("\n")
    return "\n".join(header) + "\n" + body + "\n"


def write_patch_summary_log(
    path: Path,
    lines: list[str],
    *,
    rom_in: Path | None = None,
    out_cia: Path | None = None,
    when: datetime | None = None,
) -> Path | None:
    """Append the PATCH SUMMARY to ``out/log.txt``. Never raises.

    A custom ``--log`` file is overwritten and is not copied beside itself.
    """
    text = format_patch_log(lines, rom_in=rom_in, out_cia=out_cia, when=when)
    append = False
    try:
        append = path.resolve() == default_patch_log_path().resolve()
    except OSError:
        append = False
    return write_log(text, dest=path, append=append)


def print_patch_summary(
    lines: list[str],
    *,
    log_path: Path | None = None,
    rom_in: Path | None = None,
    out_cia: Path | None = None,
) -> Path | None:
    for line in lines:
        print(line, flush=True)
    if log_path is None:
        return None
    written = write_patch_summary_log(
        log_path, lines, rom_in=rom_in, out_cia=out_cia
    )
    if written is not None:
        print(f"  Patch log: {written}", flush=True)
    return written


def cmd_patch(args: argparse.Namespace) -> int:
    _require_tools()

    if getattr(args, "include_gemini_nene", False):
        os.environ["NLPP_INCLUDE_GEMINI_NENE"] = "1"

    rom_in = Path(args.cia).resolve()
    if not rom_in.is_file():
        raise PatchError(f"ROM not found: {rom_in}")
    kind = detect_rom_kind(rom_in)

    dbin_root = Path(args.dbin).resolve()
    work = Path(args.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    out_cia = Path(args.out).resolve()
    out_cia.parent.mkdir(parents=True, exist_ok=True)

    timer = RunTimer("CIA patcher", heartbeat_s=60.0)
    print("=== NLPP English Patcher (-> CIA) ===")
    print(f"input:  {rom_in} ({kind})")
    print(f"dbin:   {dbin_root}")
    print(f"work:   {work}")
    print(f"output: {out_cia}")
    if _env_flag("NLPP_INCLUDE_GEMINI_NENE"):
        print("gemini: Nene, Rinko, and SMS machine pass ON (assets/gemini_heroines)")
    print()

    try:
        return _cmd_patch_body(args, rom_in, kind, dbin_root, work, out_cia, timer)
    except Exception:
        timer.finish("CIA patcher failed")
        raise
    except KeyboardInterrupt:
        timer.finish("CIA patcher aborted")
        raise


def _cia_steps(args: argparse.Namespace) -> list[tuple[str, float]]:
    """Relative time inside the CIA process. Repack spends most of it on PNGs."""
    ui = 55.0 if getattr(args, "repack_images", False) else 2.0
    return [
        ("hash", 1.0),
        ("UI images", ui),
        ("LayeredFS", 4.0),
        ("extract", 3.0),
        ("RomFS", 10.0),
        ("rebuild CIA", 6.0),
    ]


def _cmd_patch_body(
    args: argparse.Namespace,
    rom_in: Path,
    kind: str,
    dbin_root: Path,
    work: Path,
    out_cia: Path,
    timer: RunTimer,
) -> int:
    with overall_scope(_cia_steps(args)):
        return _cmd_patch_body_impl(
            args, rom_in, kind, dbin_root, work, out_cia, timer
        )


def _cmd_patch_body_impl(
    args: argparse.Namespace,
    rom_in: Path,
    kind: str,
    dbin_root: Path,
    work: Path,
    out_cia: Path,
    timer: RunTimer,
) -> int:
    # Verify dump identity before extract / image / RomFS work.
    tick("hash", 0.0)
    if args.skip_hash:
        print("[hash] skipped (--skip-hash)")
    else:
        verify_cia_sha1(rom_in, expected=args.expect_sha1)
    print()
    timer.mark("hash OK")
    tick("hash", 1.0)

    packed_img: Path | None = None
    layered_img: Path | None = None
    eng_patch: bool | None = None
    if args.with_images and not args.no_images:
        # Hard-fail on image errors. Swallowing PatchError and continuing
        # scripts-only ships name-input code.bin + vanilla JP menus / no Eng
        # Patch badge — the Sep 2026 Desktop CIA regression.
        timer.mark("resolving / packing UI img.bin")
        tick("UI images", 0.0)
        packed_img = _apply_gemini_sms(pack_ui_images(args, work), work)
        layered_img = packed_img
        # Probe now: cleanup may delete a work-dir copy before the summary.
        try:
            eng_patch = _title_pkg_has_eng_patch(packed_img)
        except Exception:  # noqa: BLE001 — summary must not crash the run
            eng_patch = None
        timer.mark("UI img.bin ready")
        _require_name_input_for_ui(args)
    elif args.no_images:
        print("[images] skipped (--no-images)")
    tick("UI images", 1.0)

    romfs_hint = Path(args.romfs).resolve() if args.romfs else (
        DEFAULT_ROMFS if DEFAULT_ROMFS.is_dir() else None
    )
    resident_src = _resolve_resident_trb(romfs_hint)

    if layered_img is None and args.name_img:
        img_src = Path(args.img_bin).resolve()
        if img_src.is_file():
            layered_img = img_src
        else:
            print(f"[names] --name-img requested but img.bin missing: {img_src}")

    code_bin_src = resolve_code_bin_src(args)

    if args.layeredfs_only and not args.layeredfs_out:
        args.layeredfs_out = str(
            ROOT / "out" / OUT_LAYEREDFS_PREFIX / LAYEREDFS_DIR_NAME
        )

    romfs_overlay = resolve_romfs_overlay(args)
    log_path = resolve_patch_log_path(args)

    layeredfs_out: Path | None = None
    layeredfs_written = False
    layeredfs_zip: Path | None = None
    if args.layeredfs_out:
        layeredfs_out = Path(args.layeredfs_out).resolve()
        timer.mark("writing LayeredFS")
        tick("LayeredFS", 0.0)
        write_layeredfs(
            layeredfs_out,
            dbin_root,
            layered_img,
            resident_src=resident_src,
            code_bin_src=code_bin_src,
            patch_code=args.patch_code,
            patched_code=Path(args.inject_code) if args.inject_code else None,
            skip_name_patches=args.skip_name_patches,
            romfs_overlay=romfs_overlay,
            install_sd_code=not getattr(args, "layeredfs_zip", False),
        )
        layeredfs_written = _layeredfs_title_dir(layeredfs_out).is_dir()
        if layeredfs_written and getattr(args, "layeredfs_zip", False):
            layeredfs_zip = zip_layeredfs_for_dev_testing(
                layeredfs_out, keep_folder=args.keep_work
            )
        write_install_choice_note()
    tick("LayeredFS", 1.0)

    if args.layeredfs_only:
        print()
        print("Done (LayeredFS only). No CIA rebuilt.")
        elapsed, started_at = summary_timing(timer, args)
        print(f"Time: {elapsed}  (started {started_at})")
        summary = build_patch_summary(
            out_cia=None,
            packed_img=packed_img,
            layered_img=layered_img,
            layeredfs_out=layeredfs_out,
            romfs_overlay=romfs_overlay,
            args=args,
            layeredfs_only=True,
            eng_patch=eng_patch,
            elapsed=elapsed,
            started_at=started_at,
        )
        print_patch_summary(summary)
        if args.keep_work:
            emit_spotpass_inject(args)
        else:
            cleanup_out_dir(out_cia=out_cia, extra_keep=_log_keep_paths(log_path))
            print("  SpotPass: Watcher #28 is built into code.bin (nothing to install).")
        _emit_patch_log(log_path, summary, rom_in=rom_in, out_cia=None)
        finish_bound()
        timer.finish("CIA patcher OK (LayeredFS only)")
        return 0

    title_ver: int | None = None
    try:
        timer.mark("rebuilding patched CIA")
        title_ver = rebuild_patched_cia(
            args,
            rom_in=rom_in,
            kind=kind,
            dbin_root=dbin_root,
            work=work,
            out_cia=out_cia,
            packed_img=packed_img,
            romfs_overlay=romfs_overlay,
        )
    except Exception:
        _discard_outputs_after_cia_failure(
            layeredfs_out if layeredfs_written else None,
            out_cia=out_cia,
        )
        raise

    print()
    print("=== Done ===")
    print(f"Patched CIA: {out_cia}")
    print(f"Size:        {out_cia.stat().st_size:,} bytes")
    elapsed, started_at = summary_timing(timer, args)
    print(f"Time:        {elapsed}  (started {started_at})")
    if packed_img is not None and packed_img.is_file():
        print(f"Packed UI:   {packed_img}")
    if layeredfs_zip is not None:
        print(f"LayeredFS:   {layeredfs_zip}")
        print("             BROKEN, dev testing only. Install the CIA.")
        write_install_choice_note()
    elif layeredfs_written and layeredfs_out is not None:
        print(f"LayeredFS:   {layeredfs_out}")
        write_install_choice_note()
    summary = build_patch_summary(
        out_cia=out_cia,
        packed_img=packed_img,
        layered_img=layered_img,
        layeredfs_out=layeredfs_out,
        romfs_overlay=romfs_overlay,
        args=args,
        layeredfs_only=False,
        eng_patch=eng_patch,
        elapsed=elapsed,
        started_at=started_at,
        title_ver=title_ver,
    )
    print_patch_summary(summary)
    print("Notes:")
    print("  - Output is a decrypted CIA (works with FBI on CFW, Azahar, Citra).")
    print("  - Install over the existing title (do not delete title+ticket first).")
    print(
        "  - On a 3DS, empty or delete sdmc:/luma/titles/00040000000F4E00/ first."
    )
    print(
        "    Mods or an old LayeredFS patch there load on top of the CIA and can"
    )
    print("    freeze the game or black out the bottom screen.")
    print(
        f"  - CIA title version is {CIA_TITLE_VERSION} ({PATCHER_RELEASE}); "
        "bump CIA_TITLE_VERSION when merging an RC into main."
    )
    print("  - Azahar extra data: python tools/restore_azahar_extdata.py backup")
    print("  - Retail NCCH re-encryption is not done here; use Decrypt9WIP")
    print("    'CIA Encryptor (NCCH)' on a 3DS if you specifically need that.")
    if packed_img is None:
        print("  - UI images were SKIPPED — Main Menu stays Japanese.")
    elif packed_img.resolve() == DEFAULT_BAKE_IMG.resolve():
        print("  - UI images from gold bake (release/bake_img.bin), not PNG scratch.")
    else:
        print(f"  - UI images from packed img: {packed_img}")
    if args.keep_work:
        print("  - Scratch kept (--keep-work).")
        emit_spotpass_inject(args)
    else:
        cleanup_out_dir(out_cia=out_cia, extra_keep=_log_keep_paths(log_path))
        print(
            "  - out/ cleaned (kept the CIA, "
            f"{OUT_DEV_TESTING_NAME}/, {OUT_LOG_NAME}, extdata_backup/)."
        )
        print("  - SpotPass: Watcher #28 is built into code.bin (nothing to install).")
    _emit_patch_log(log_path, summary, rom_in=rom_in, out_cia=out_cia)
    finish_bound()
    timer.finish("CIA patcher OK")
    return 0


def _log_keep_paths(log_path: Path | None) -> list[Path]:
    """Keep the log file if it lives under out/. Do not keep out/ itself."""
    if log_path is None:
        return []
    out_root = (ROOT / "out").resolve()
    try:
        resolved = log_path.resolve()
    except OSError:
        return [log_path]
    if resolved == out_root:
        return []
    parent = resolved.parent
    if parent == out_root:
        return [resolved]
    return [resolved, parent]


def _emit_patch_log(
    log_path: Path | None,
    lines: list[str],
    *,
    rom_in: Path | None,
    out_cia: Path | None,
) -> None:
    if log_path is None:
        return
    written = write_patch_summary_log(
        log_path, lines, rom_in=rom_in, out_cia=out_cia
    )
    if written is not None:
        print(f"  Patch log: {written}", flush=True)


def cleanup_patch_artifacts(
    work: Path,
    *,
    out_cia: Path,
    packed_img: Path | None = None,
) -> None:
    """Remove patch scratch after a successful CIA write; keep the finished CIA."""
    work = work.resolve()
    out_cia = out_cia.resolve()
    keep: set[Path] = {out_cia}
    if packed_img is not None:
        try:
            keep.add(packed_img.resolve())
        except OSError:
            pass

    def _safe_rm_tree(path: Path) -> None:
        if not path.exists():
            return
        try:
            if path.resolve() == out_cia.parent.resolve() and path.name == "out":
                print(f"[cleanup] refusing to delete entire out/: {path}")
                return
        except OSError:
            pass
        # Drop junctions/symlinks first so we do not recurse into external RomFS trees.
        romfs = path / "romfs"
        if romfs.exists():
            try:
                if _is_reparse_dir(romfs):
                    # Junction/symlink: unlink/rmdir removes the link, not the target.
                    try:
                        romfs.unlink()
                    except OSError:
                        romfs.rmdir()
            except OSError:
                pass
        print(f"[cleanup] removing {path} ...")
        shutil.rmtree(path, ignore_errors=True)

    if not work.is_dir():
        return
    try:
        if out_cia == work or out_cia.parent == work:
            # CIA lives inside work — only purge sibling scratch, not the CIA.
            for child in list(work.iterdir()):
                if child.resolve() in keep:
                    continue
                if child.is_dir():
                    _safe_rm_tree(child)
                else:
                    try:
                        child.unlink()
                    except OSError as exc:
                        print(f"[cleanup] warning: {child.name}: {exc}")
        else:
            _safe_rm_tree(work)
    except OSError as exc:
        print(f"[cleanup] warning: work dir: {exc}")


# Dirs under out/ that survive post-patch cleanup (not patch scratch).
_OUT_KEEP_DIRS = frozenset(
    {
        OUT_DEV_TESTING_NAME,  # broken LayeredFS zip + README (dev testing only)
        LAYEREDFS_DIR_NAME,  # leftover unprefixed luma/ from older builds
        "extdata_backup",  # Azahar extra-data / title-save snapshots
    }
)
_OUT_KEEP_FILES = frozenset({OUT_LOG_NAME})


def write_install_choice_note(out_root: Path | None = None) -> Path:
    """Write the out/dev_testing/ README: LayeredFS is broken, use the CIA."""
    root = Path(out_root) if out_root is not None else (ROOT / "out")
    root.mkdir(parents=True, exist_ok=True)
    folder = root / OUT_DEV_TESTING_NAME
    if folder.is_file():
        folder.unlink()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / DEV_TESTING_README_NAME
    path.write_text(
        "\n".join(
            [
                *_BROKEN_BANNER,
                "STOP. YOU PROBABLY WANT THE CIA, NOT ANYTHING IN THIS FOLDER.",
                "",
                f"  Install out/{CIA_FILENAME} with FBI (or open it in Azahar/Citra).",
                "  That is the only supported way to play the English patch.",
                "",
                "This folder holds a LayeredFS overlay for developers to test and",
                "debug with. It DOES NOT WORK: on a real 3DS with Luma (v10.3 and",
                "v13) it boots to a white screen. NO SUPPORT WILL BE PROVIDED for",
                "it.",
                "",
                f"  {LAYEREDFS_ZIP_NAME}",
                "",
                "If you unzip it anyway, you accept that it does not work. Never",
                "use it together with the CIA: that applies the patch twice. If you",
                f"already copied it, delete SD:/luma/titles/{TITLE_ID}/ and install",
                "the CIA.",
                "",
                "Why it fails: docs/layeredfs-investigation.md",
                "",
                *_BROKEN_BANNER,
            ]
        ),
        encoding="utf-8",
    )
    # Earlier builds of this note used a plain README.txt name.
    (folder / "README.txt").unlink(missing_ok=True)
    return path


def cleanup_out_dir(
    *,
    out_cia: Path,
    extra_keep: list[Path] | tuple[Path, ...] | None = None,
) -> None:
    """Wipe EngPatcher out/ except CIA(s), numbered install folders, log.txt, backups."""
    out_root = (ROOT / "out").resolve()
    if not out_root.is_dir():
        return

    keep: set[Path] = set()
    try:
        cia_path = out_cia.resolve()
        keep.add(cia_path)
        parent = cia_path.parent
        if parent != out_root and path_is_under(parent, out_root):
            keep.add(parent)
    except OSError:
        pass
    for cia in out_root.glob("*.cia"):
        try:
            keep.add(cia.resolve())
        except OSError:
            pass
    for name in _OUT_KEEP_DIRS:
        p = out_root / name
        if p.exists():
            try:
                keep.add(p.resolve())
            except OSError:
                pass
    for name in _OUT_KEEP_FILES:
        p = out_root / name
        if p.exists():
            try:
                keep.add(p.resolve())
            except OSError:
                pass
    for extra in extra_keep or ():
        try:
            keep.add(Path(extra).resolve())
        except OSError:
            pass

    for child in list(out_root.iterdir()):
        try:
            resolved = child.resolve()
        except OSError:
            continue
        if (
            resolved in keep
            or child.name in _OUT_KEEP_DIRS
            or child.name in _OUT_KEEP_FILES
        ):
            continue
        if child.is_file() and child.suffix.lower() == ".cia":
            continue
        try:
            if child.is_dir():
                print(f"[cleanup] removing out/{child.name}/")
                shutil.rmtree(child, ignore_errors=True)
            else:
                print(f"[cleanup] removing out/{child.name}")
                try:
                    child.unlink()
                except FileNotFoundError:
                    pass
        except OSError as exc:
            print(f"[cleanup] warning: {child.name}: {exc}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=(
            "Patch New Love Plus+ from a decrypted .cia or .3ds/.cci and rebuild "
            "a decrypted English CIA. Decrypt the dump yourself first."
        ),
    )
    p.add_argument(
        "--cia",
        required=True,
        help="Path to decrypted input .cia / .3ds / .cci",
    )
    p.add_argument(
        "--out",
        default=str(OUT_CIA),
        help="Output patched CIA path",
    )
    p.add_argument(
        "--dbin",
        default=str(DEFAULT_DBIN),
        help="Folder with NLP_01/NLP_02/script *.dbin2 (default: rebuild_dbin2/)",
    )
    p.add_argument(
        "--work",
        default=str(ROOT / "out" / "cia_work"),
        help="Scratch directory",
    )
    p.add_argument("--cxi", help="Optional pre-extracted main content/CXI")
    p.add_argument("--manual", help="Optional content.0001 manual CFA")
    p.add_argument(
        "--romfs",
        help="Optional already-extracted RomFS directory to copy from",
    )
    p.add_argument(
        "--in-place-romfs",
        action="store_true",
        help="Inject into --romfs directly (mutates that tree)",
    )
    p.add_argument(
        "--link-romfs",
        action="store_true",
        help="Junction work/romfs to --romfs instead of copying (mutates linked tree)",
    )
    p.add_argument(
        "--assume-decrypted",
        action="store_true",
        help="Skip encryption check (only if you are sure the dump is decrypted)",
    )
    p.add_argument(
        "--layeredfs-out",
        default=None,
        help="Also write a Luma/Azahar LayeredFS overlay here (off by default)",
    )
    p.add_argument(
        "--layeredfs-only",
        action="store_true",
        help="Only write LayeredFS overlay (skip CIA rebuild)",
    )
    p.add_argument(
        "--layeredfs-zip",
        action="store_true",
        help="Pack the --layeredfs-out folder into one store-only zip beside it "
        "(Drop's out/dev_testing/; broken on hardware, dev testing only) and "
        "never copy code.bin onto a mounted SD card",
    )
    p.add_argument(
        "--keep-work",
        action="store_true",
        help="Keep out/ scratch after a successful build "
        f"(default: leave the CIA, {OUT_DEV_TESTING_NAME}/, "
        f"out/{OUT_LOG_NAME}, "
        "out/extdata_backup/)",
    )
    p.add_argument(
        "--log",
        default=None,
        metavar="PATH",
        help="Write the PATCH SUMMARY to PATH. Omit this flag to append "
        f"out/{OUT_LOG_NAME} (gold rebuild writes the same file first). "
        f"If PATH is a directory, write {OUT_LOG_NAME} inside it.",
    )
    p.add_argument(
        "--no-log",
        action="store_true",
        help="Do not write a PATCH SUMMARY log file (or set NLPP_NO_LOG=1)",
    )
    p.add_argument(
        "--with-images",
        action="store_true",
        default=True,
        help="Inject release/bake_img.bin when present, else pack cache/new_img.bin (default: on)",
    )
    p.add_argument(
        "--no-images",
        action="store_true",
        help="Skip UI packing / img.bin inject (scripts-only CIA)",
    )
    p.add_argument(
        "--images",
        default=str(DEFAULT_IMAGES),
        help="UI PNG root (default: assets/images) — drop your translated PNGs here",
    )
    p.add_argument(
        "--img-bin",
        default=str(DEFAULT_IMG_BIN),
        help="Vanilla source romfs/img.bin to pack from (default: sibling extracted/)",
    )
    p.add_argument(
        "--packed-img",
        default=str(DEFAULT_PACKED_IMG),
        help="Packed img path (default: cache/new_img.bin; bake preferred when present)",
    )
    p.add_argument(
        "--reuse-packed-img",
        action="store_true",
        help="Reuse --packed-img if present (default behavior when the file exists)",
    )
    p.add_argument(
        "--repack-images",
        action="store_true",
        help="Force rebuild cache/new_img.bin from assets/images (does not refresh gold bake)",
    )
    p.add_argument(
        "--image-workers",
        type=int,
        default=None,
        help="Parallel PNG→BCLIM workers for UI packing (default: CPU count, max 32)",
    )
    p.add_argument(
        "--image-fine-tune",
        action="store_true",
        help="Opt-in per-byte zopfli fine-tune during UI pack (very slow; off by default)",
    )
    p.add_argument(
        "--expect-sha1",
        default=None,
        help=(
            "Require this exact dump SHA-1. "
            "Default: accept any hash in ALLOWED_DUMP_SHA1 "
            f"(primary: {EXPECTED_CIA_SHA1})."
        ),
    )
    p.add_argument(
        "--skip-hash",
        action="store_true",
        help="Skip the input dump SHA-1 check (not recommended)",
    )
    p.add_argument(
        "--skip-name-patches",
        action="store_true",
        help="Skip English heroine-name patches (▲高嶺＊＊▲ → Takane, resident/img tables)",
    )
    p.add_argument(
        "--include-gemini-nene",
        action="store_true",
        help="Inject optional Gemini Nene a*, Rinko k*, and SMS from "
        "assets/gemini_heroines (or set NLPP_INCLUDE_GEMINI_NENE=1)",
    )
    p.add_argument(
        "--name-img",
        action="store_true",
        help="Include img.bin in LayeredFS and patch its name table (even without --with-images)",
    )
    p.add_argument(
        "--patch-code",
        action="store_true",
        help="Apply single-pane English name-draw patch to ExeFS code.bin (see src/patch_code.py)",
    )
    p.add_argument(
        "--inject-code",
        help="Replace ExeFS .code with this binary (decompressed ~8.1MB Azahar/LayeredFS "
        "code.bin is BLZ-compressed to the stock slot; already-compressed also OK)",
    )
    p.add_argument(
        "--romfs-overlay",
        default=None,
        help="RomFS overlay dir (default: release/romfs_overlay if present; "
        "e.g. SystemData/TextResource TRBs)",
    )
    p.add_argument(
        "--code-bin",
        default=str(DEFAULT_CODE_BIN),
        help="Vanilla code.bin for LayeredFS --patch-code "
        "(default: NLPP_VANILLA_CODE, sibling dump, or cache/vanilla_from_rom)",
    )
    p.add_argument(
        "--cia-region",
        choices=("usa", "japan", "europe", "free"),
        default="usa",
        help=(
            "HOME-menu SMDH region lock + NCCH product code "
            "(default: usa / North America, CTR-P-BLPE). "
            "'free' marks all 3DS regions. Title ID is never changed."
        ),
    )
    p.add_argument(
        "--skip-cia-meta",
        action="store_true",
        help="Keep original Japanese HOME-menu title (ニューラブプラス＋) and JP region",
    )
    p.add_argument(
        "--title-ver",
        type=int,
        default=None,
        metavar="N",
        help=(
            "CIA title version 0..65535 (default: CIA_TITLE_VERSION in "
            "src/patcher_version.py for this RC). Bump that constant when "
            "merging an RC into main — do not auto-increment per Drop CIA."
        ),
    )
    p.add_argument(
        "--keep-title-ver",
        action="store_true",
        help=(
            "Keep the dump's title version. FBI may then ask to delete the "
            "title, which orphans extra data."
        ),
    )
    p.add_argument(
        "--skip-spotpass",
        action="store_true",
        help="Skip building SpotPass boss info.dat into out/spotpass_*/",
    )
    p.add_argument(
        "--spotpass-mode",
        choices=("real3ds", "azahar", "azahar_exact"),
        default="real3ds",
        help="SpotPass inject mode (default: real3ds -> out/spotpass_real3ds/)",
    )
    p.add_argument(
        "--spotpass-install-azahar",
        action="store_true",
        help="Also sync SpotPass info.dat into Azahar AppData sdmc extdata 00000321/boss/",
    )
    p.add_argument(
        "--started-unix",
        default=None,
        metavar="SECONDS",
        help=(
            "Drop CIA wall-clock start (unix seconds). PATCH SUMMARY elapsed "
            "is from this instant (pip / hash / bake / inject). "
            "Default: NLPP_T0 environment variable."
        ),
    )
    return p


def main(argv: list[str] | None = None) -> int:
    relax_stdio_errors()
    args = build_parser().parse_args(argv)
    try:
        return cmd_patch(args)
    except PatchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
