"""Tests for canonical path resolution (nlpp_paths.py)."""

from __future__ import annotations

from pathlib import Path

import nlpp_paths as paths


def test_title_id_constant():
    assert paths.TITLE_ID == "00040000000F4E00"


def test_drop_output_prefix_layout():
    assert paths.OUT_DEV_TESTING_NAME == "dev_testing"
    assert paths.OUT_LAYEREDFS_PREFIX == "dev_testing"
    assert paths.LAYEREDFS_DIR_NAME == "luma"
    assert paths.CIA_FILENAME == "NewLovePlusPlus-EN.cia"
    assert paths.OUT_LAYEREDFS == paths.OUT / paths.OUT_LAYEREDFS_PREFIX / "luma"
    assert paths.OUT_CIA == paths.OUT / "NewLovePlusPlus-EN.cia"
    assert paths.OUT_DEV_TESTING == paths.OUT / "dev_testing"
    assert paths.OUT_LAYEREDFS_ZIP == paths.OUT_DEV_TESTING / paths.LAYEREDFS_ZIP_NAME
    assert "DOES NOT WORK AT ALL" in paths.LAYEREDFS_ZIP_NAME
    assert "NO SUPPORT" in paths.LAYEREDFS_ZIP_NAME
    assert paths.LAYEREDFS_ZIP_NAME.endswith(".zip")
    assert paths.OUT_LOG == paths.OUT / "log.txt"


def test_azahar_user_dir_from_env(monkeypatch, tmp_path: Path):
    custom = tmp_path / "azahar-user"
    custom.mkdir()
    monkeypatch.setenv("NLPP_AZAHAR_USER_DIR", str(custom))
    assert paths.azahar_user_dir() == custom.resolve()


def test_azahar_mod_root():
    user = Path("/tmp/nlpp-test-user")
    mod = paths.azahar_mod_root(user_dir=user)
    assert mod == user / "load" / "mods" / paths.TITLE_ID


def test_find_vanilla_img_env_and_cache(tmp_path: Path, monkeypatch):
    img = tmp_path / "img.bin"
    img.write_bytes(b"vanilla")
    monkeypatch.setenv("NLPP_VANILLA_IMG", str(img))
    assert paths.find_vanilla_img() == img.resolve()


def test_find_vanilla_img_missing(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("NLPP_VANILLA_IMG", raising=False)
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_IMG", tmp_path / "missing.img")
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    monkeypatch.setattr(paths, "CACHE_VANILLA_IMG", tmp_path / "cache" / "img.bin")
    assert paths.find_vanilla_img() is None


def test_require_vanilla_img_raises(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("NLPP_VANILLA_IMG", raising=False)
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_IMG", tmp_path / "nope")
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    monkeypatch.setattr(paths, "CACHE_VANILLA_IMG", tmp_path / "nope2")
    try:
        paths.require_vanilla_img()
        raise AssertionError("expected FileNotFoundError")
    except FileNotFoundError as exc:
        assert "vanilla romfs/img.bin" in str(exc)


def test_find_translations_json_prefers_assets(tmp_path: Path, monkeypatch):
    assets = tmp_path / "assets" / "textresource" / "translations.json"
    assets.parent.mkdir(parents=True)
    assets.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(paths, "TRANSLATIONS_JSON", assets)
    monkeypatch.setattr(paths, "TEXTRESOURCE", tmp_path / "release" / "textresource")
    monkeypatch.setattr(
        paths, "OVERLAY_TRB_DIR", tmp_path / "release" / "romfs_overlay" / "SystemData" / "TextResource"
    )
    assert paths.find_translations_json() == assets.resolve()


def test_luma_title_code_from_env(tmp_path: Path, monkeypatch):
    title = tmp_path / "00040000000F4E00"
    title.mkdir()
    code = title / "code.bin"
    old = b"o" * 1_000_000
    new = b"n" * 1_000_000
    code.write_bytes(old)
    monkeypatch.setenv("NLPP_LUMA_TITLE", str(title))
    assert paths.luma_title_code() == code.resolve()

    src = tmp_path / "name_input_code.bin"
    src.write_bytes(new)
    written = paths.install_luma_title_code(src, backup_tag="name_walk")
    assert written == code.resolve()
    assert code.read_bytes() == new
    assert (title / "code.bin.bak_pre_name_walk").read_bytes() == old

    written = paths.install_luma_title_code(src, backup_tag="name_walk")
    assert written == code.resolve()
    assert (title / "code.bin.bak_pre_name_walk").read_bytes() == old


def test_find_vanilla_code_env(tmp_path: Path, monkeypatch):
    code = tmp_path / "code.bin"
    code.write_bytes(b"code")
    monkeypatch.setenv("NLPP_VANILLA_CODE", str(code))
    assert paths.find_vanilla_code() == code.resolve()


def test_find_vanilla_code_cache_when_sibling_missing(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("NLPP_VANILLA_CODE", raising=False)
    cache = tmp_path / "cache" / "vanilla_from_rom" / "exefs" / "code.bin"
    cache.parent.mkdir(parents=True)
    cache.write_bytes(b"vanilla-exefs")
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_CODE_BAK", tmp_path / "missing.bak")
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_CODE", tmp_path / "missing.bin")
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    monkeypatch.setattr(paths, "CACHE_VANILLA_CODE", cache)
    assert paths.find_vanilla_code() == cache.resolve()


def test_require_vanilla_code_mentions_cache(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("NLPP_VANILLA_CODE", raising=False)
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_CODE_BAK", tmp_path / "nope.bak")
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_CODE", tmp_path / "nope.bin")
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    cache = tmp_path / "cache" / "vanilla_from_rom" / "exefs" / "code.bin"
    monkeypatch.setattr(paths, "CACHE_VANILLA_CODE", cache)
    try:
        paths.require_vanilla_code()
        raise AssertionError("expected FileNotFoundError")
    except FileNotFoundError as exc:
        msg = str(exc)
        assert "vanilla exefs/code.bin" in msg
        assert "cache/vanilla_from_rom" in msg
        assert str(cache) in msg


def test_find_vanilla_script_dir_prefers_cache(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("NLPP_VANILLA_SCRIPT", raising=False)
    cache = tmp_path / "cache" / "script"
    cache.mkdir(parents=True)
    (cache / "a000.dbin2").write_bytes(b"jp")
    sibling = tmp_path / "sibling" / "script"
    sibling.mkdir(parents=True)
    (sibling / "a000.dbin2").write_bytes(b"en")
    monkeypatch.setattr(paths, "CACHE_VANILLA_SCRIPT", cache)
    monkeypatch.setattr(paths, "DEFAULT_VANILLA_SCRIPT", sibling)
    assert paths.find_vanilla_script_dir() == cache.resolve()


def test_find_vanilla_script_dir_env(tmp_path: Path, monkeypatch):
    script = tmp_path / "scripts"
    script.mkdir()
    (script / "t001.dbin2").write_bytes(b"jp")
    monkeypatch.setenv("NLPP_VANILLA_SCRIPT", str(script))
    assert paths.find_vanilla_script_dir() == script.resolve()
