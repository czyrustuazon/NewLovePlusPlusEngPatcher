"""Canonical EngPatcher paths — self-contained; Azahar is optional for testing only."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Gold bake + RomFS overlays. Drop CIA deletes this tree before each build.
RELEASE = ROOT / "release"
BAKE_IMG = RELEASE / "bake_img.bin"
NAME_INPUT_CODE = RELEASE / "name_input_code.bin"
ROMFS_OVERLAY = RELEASE / "romfs_overlay"
TEXTRESOURCE = RELEASE / "textresource"
OVERLAY_TRB_DIR = ROMFS_OVERLAY / "SystemData" / "TextResource"

# From-scratch Drop / rebuild --rom deletes this whole tree, then refills it.
# --skip-pack does not. Not gold.
CACHE = ROOT / "cache"
CACHE_NEW_IMG = CACHE / "new_img.bin"
# Content-addressed BCLIM + exact-zlib slots for pack_images (see img_pack_cache.py).
CACHE_IMG_PACK = CACHE / "img_pack"
# Vanilla RomFS extracted from a dropped .cia/.3ds when sibling dump is absent.
CACHE_VANILLA_ROMFS = CACHE / "vanilla_from_rom" / "romfs"
CACHE_VANILLA_IMG = CACHE_VANILLA_ROMFS / "img.bin"
CACHE_VANILLA_MAIN_TRB = (
    CACHE_VANILLA_ROMFS / "SystemData" / "TextResource" / "textresource_jpn.trb"
)
CACHE_VANILLA_EXEFS = CACHE / "vanilla_from_rom" / "exefs"
CACHE_VANILLA_CODE = CACHE_VANILLA_EXEFS / "code.bin"
CACHE_VANILLA_RESIDENT_TRB = (
    CACHE_VANILLA_ROMFS
    / "SystemData"
    / "TextResource"
    / "textresource_resident_jpn.trb"
)
CACHE_VANILLA_SCRIPT = CACHE_VANILLA_ROMFS / "script" / "bin" / "script"

# Scratch. Drop CIA deletes this tree before each build.
OUT = ROOT / "out"

# A/B Azahar copies (exe, user dir, saves). Lives under gitignored ab_test/
# so a CIA build can wipe out/ without deleting the instances.
AZAHAR_INSTANCES = ROOT / "ab_test" / "azahar_instances"

# Local Ghidra project (code.bin database). Ghidra rewrites this while the
# project is open. Never under OUT — Drop CIA deletes that tree.
GHIDRA_PROJECT = ROOT / "ghidra_nlpp"

# Drop-bat / patch_cia ship artifacts. The CIA sits directly in out/ and is
# the only supported install. LayeredFS white-screens on real hardware (see
# docs/layeredfs-investigation.md). Drop still builds it for dev testing and
# debugging only: out/dev_testing/ holds one store-only zip whose name says it
# does not work, plus a README telling people to use the CIA.
OUT_DEV_TESTING_NAME = "dev_testing"
OUT_LAYEREDFS_PREFIX = OUT_DEV_TESTING_NAME
LAYEREDFS_DIR_NAME = "luma"
LAYEREDFS_ZIP_NAME = (
    "IF YOU USE THIS YOU ACKNOWLEDGE IT DOES NOT WORK AT ALL - "
    "NO SUPPORT WILL BE PROVIDED.zip"
)
LAYEREDFS_ZIP_README = "README - BROKEN, DEV TESTING ONLY, USE THE CIA.txt"
DEV_TESTING_README_NAME = "READ ME FIRST - BROKEN, USE THE CIA INSTEAD.txt"
CIA_FILENAME = "NewLovePlusPlus-EN.cia"
OUT_DEV_TESTING = OUT / OUT_DEV_TESTING_NAME
OUT_LAYEREDFS = OUT_DEV_TESTING / LAYEREDFS_DIR_NAME
OUT_LAYEREDFS_ZIP = OUT_DEV_TESTING / LAYEREDFS_ZIP_NAME
OUT_CIA = OUT / CIA_FILENAME
# One Drop log: image pack + gold rebuild + PATCH SUMMARY. Not out/logs/.
OUT_LOG_NAME = "log.txt"
OUT_LOG = OUT / OUT_LOG_NAME

# Commit-worthy translation source (regenerates release TRBs).
ASSETS_TEXTRESOURCE = ROOT / "assets" / "textresource"
TRANSLATIONS_JSON = ASSETS_TEXTRESOURCE / "translations.json"

DEFAULT_EXTRACTED = ROOT.parent / "New Love Plus Plus" / "extracted"
DEFAULT_VANILLA_IMG = DEFAULT_EXTRACTED / "romfs" / "img.bin"
DEFAULT_VANILLA_RESIDENT_TRB = (
    DEFAULT_EXTRACTED / "romfs" / "SystemData" / "TextResource" / "textresource_resident_jpn.trb"
)
DEFAULT_VANILLA_MAIN_TRB = (
    DEFAULT_EXTRACTED / "romfs" / "SystemData" / "TextResource" / "textresource_jpn.trb"
)
DEFAULT_VANILLA_SCRIPT = DEFAULT_EXTRACTED / "romfs" / "script" / "bin" / "script"

TITLE_ID = "00040000000F4E00"


def azahar_user_dir() -> Path:
    """Azahar user root (mods, saves, config). Override with NLPP_AZAHAR_USER_DIR."""
    env = os.environ.get("NLPP_AZAHAR_USER_DIR") or os.environ.get("AZAHAR_USER_DIR")
    if env:
        return Path(env).expanduser().resolve()
    appdata = os.environ.get("APPDATA")
    if appdata:
        return (Path(appdata) / "Azahar").resolve()
    return (Path.home() / "AppData" / "Roaming" / "Azahar").resolve()


def azahar_mod_root(title_id: str = TITLE_ID, user_dir: Path | None = None) -> Path:
    root = user_dir or azahar_user_dir()
    return root / "load" / "mods" / title_id


_AZAHAR_MOD = azahar_mod_root()
AZAHAR_MOD_ROOT = _AZAHAR_MOD
AZAHAR_MOD_EXEFS = _AZAHAR_MOD / "exefs"
AZAHAR_MOD_CODE = AZAHAR_MOD_EXEFS / "code.bin"
AZAHAR_MOD_ROMFS = _AZAHAR_MOD / "romfs"
AZAHAR_MOD_IMG = AZAHAR_MOD_ROMFS / "img.bin"
AZAHAR_MOD_TRB_DIR = AZAHAR_MOD_ROMFS / "SystemData" / "TextResource"
DEFAULT_VANILLA_CODE = DEFAULT_EXTRACTED / "exefs" / "code.bin"
DEFAULT_VANILLA_CODE_BAK = DEFAULT_EXTRACTED / "exefs" / "code.bin.bak"


def _windows_drive_roots() -> list[Path]:
    if os.name != "nt":
        return []
    import ctypes

    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    return [Path(f"{chr(65 + i)}:/") for i in range(26) if bitmask & (1 << i)]


def luma_title_code(title_id: str = TITLE_ID) -> Path | None:
    """Mounted Luma overlay ``luma/titles/<tid>/code.bin``, if a card is present.

    ``NLPP_LUMA_TITLE`` may be that ``code.bin`` or the title directory.
    Otherwise every existing Windows drive is checked. Luma also accepts
    ``exefs/code.bin``; this project's 3DS card keeps ``code.bin`` beside ``romfs/``.
    """
    env = os.environ.get("NLPP_LUMA_TITLE")
    if env:
        p = Path(env).expanduser()
        if p.is_file():
            return p.resolve()
        if p.is_dir():
            for rel in ("code.bin", Path("exefs") / "code.bin"):
                cand = p / rel
                if cand.is_file():
                    return cand.resolve()
            return (p / "code.bin").resolve()
    for root in _windows_drive_roots():
        for rel in (
            Path("luma") / "titles" / title_id / "code.bin",
            Path("luma") / "titles" / title_id / "exefs" / "code.bin",
        ):
            cand = root / rel
            try:
                if cand.is_file():
                    return cand.resolve()
            except OSError:
                continue
    return None


def install_luma_title_code(src: Path, *, backup_tag: str = "name_walk") -> Path | None:
    """Copy a decompressed ``code.bin`` onto the mounted Luma title overlay.

    No-op when no card is present. The first copy keeps
    ``code.bin.bak_pre_<tag>`` beside the live file.
    """
    src = src.resolve()
    if not src.is_file():
        raise FileNotFoundError(src)
    src_bytes = src.read_bytes()
    # Drop's LayeredFS unit tests pass a short stand-in. A real ExeFS is ~8 MiB.
    if len(src_bytes) < 1_000_000:
        return None
    dest = luma_title_code()
    if dest is None:
        print("[luma] no SD card with luma/titles code.bin")
        return None
    if dest.is_file() and dest.read_bytes() == src_bytes:
        print(f"[luma] code.bin already current: {dest}")
        return dest
    bak = dest.with_name(f"code.bin.bak_pre_{backup_tag}")
    if dest.is_file() and not bak.exists():
        shutil.copy2(dest, bak)
        print(f"[luma] backup {bak.name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(src_bytes)
    print(f"[luma] code.bin <- {src.name} ({dest})")
    return dest


def find_vanilla_code() -> Path | None:
    env = os.environ.get("NLPP_VANILLA_CODE")
    if env:
        p = Path(env)
        if p.is_file():
            return p.resolve()
    for c in (
        DEFAULT_VANILLA_CODE_BAK,
        DEFAULT_VANILLA_CODE,
        ROOT / "extracted" / "exefs" / "code.bin.bak",
        ROOT / "extracted" / "exefs" / "code.bin",
        CACHE_VANILLA_CODE,
    ):
        if c.is_file():
            return c.resolve()
    return None


def require_vanilla_code() -> Path:
    p = find_vanilla_code()
    if p is None:
        raise FileNotFoundError(
            "vanilla exefs/code.bin not found.\n"
            "Provide one of:\n"
            "  • python tools/rebuild_bake_img.py --rom path\\to\\game.cia|.3ds|.cci\n"
            "    (fills cache/vanilla_from_rom/exefs/code.bin)\n"
            "  • set NLPP_VANILLA_CODE\n"
            "  • place a dump at:\n"
            f"      {DEFAULT_VANILLA_CODE_BAK} or {DEFAULT_VANILLA_CODE}\n"
            "  • or cache extract at:\n"
            f"      {CACHE_VANILLA_CODE}"
        )
    return p


def find_vanilla_img() -> Path | None:
    env = os.environ.get("NLPP_VANILLA_IMG")
    if env:
        p = Path(env)
        if p.is_file():
            return p.resolve()
    for c in (
        DEFAULT_VANILLA_IMG,
        ROOT / "extracted" / "romfs" / "img.bin",
        CACHE_VANILLA_IMG,
    ):
        if c.is_file():
            return c.resolve()
    return None


def require_vanilla_img() -> Path:
    p = find_vanilla_img()
    if p is None:
        raise FileNotFoundError(
            "vanilla romfs/img.bin not found.\n"
            "Provide one of:\n"
            "  • python tools/rebuild_bake_img.py --rom path\\to\\game.cia|.3ds|.cci\n"
            "  • set NLPP_VANILLA_IMG to a vanilla img.bin\n"
            "  • place a dump at:\n"
            f"      {DEFAULT_VANILLA_IMG}\n"
            f"  • or cache extract at:\n"
            f"      {CACHE_VANILLA_IMG}"
        )
    return p


def find_translations_json() -> Path | None:
    env = os.environ.get("NLPP_TRANSLATIONS_JSON")
    if env:
        p = Path(env)
        if p.is_file():
            return p.resolve()
    for c in (
        TRANSLATIONS_JSON,
        TEXTRESOURCE / "translations.json",
        OVERLAY_TRB_DIR / "translations.json",
    ):
        if c.is_file():
            return c.resolve()
    return None


def require_translations_json() -> Path:
    p = find_translations_json()
    if p is None:
        raise FileNotFoundError(
            "translations.json not found. Expected:\n"
            f"  {TRANSLATIONS_JSON}"
        )
    return p


def find_vanilla_main_trb() -> Path | None:
    env = os.environ.get("NLPP_VANILLA_TRB")
    if env:
        p = Path(env)
        if p.is_file():
            return p.resolve()
    for c in (
        DEFAULT_VANILLA_MAIN_TRB,
        ROOT / "extracted" / "romfs" / "SystemData" / "TextResource" / "textresource_jpn.trb",
        CACHE_VANILLA_MAIN_TRB,
    ):
        if c.is_file():
            return c.resolve()
    return None


def find_vanilla_resident_trb() -> Path | None:
    env = os.environ.get("NLPP_VANILLA_RESIDENT_TRB")
    if env:
        p = Path(env)
        if p.is_file():
            return p.resolve()
    for c in (
        DEFAULT_VANILLA_RESIDENT_TRB,
        ROOT
        / "extracted"
        / "romfs"
        / "SystemData"
        / "TextResource"
        / "textresource_resident_jpn.trb",
        CACHE_VANILLA_RESIDENT_TRB,
    ):
        if c.is_file():
            return c.resolve()
    return None


def find_vanilla_script_dir() -> Path | None:
    """Directory of Japanese .dbin2 scripts (prefer CIA cache over EN-patched dump)."""
    env = os.environ.get("NLPP_VANILLA_SCRIPT")
    if env:
        p = Path(env)
        if p.is_dir():
            return p.resolve()
    # Cache from extract_vanilla_from_rom first — sibling extracted/ is often EN-overwritten.
    for c in (CACHE_VANILLA_SCRIPT, DEFAULT_VANILLA_SCRIPT):
        if c.is_dir() and any(c.glob("*.dbin2")):
            return c.resolve()
    return None

