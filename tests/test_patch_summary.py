"""Tests for patch_cia end-of-run PATCH SUMMARY (OK / SKIPPED)."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import pytest

from conftest import SRC, load_module

patch_cia = load_module("patch_cia", SRC / "patch_cia.py")


def _args(**kwargs) -> argparse.Namespace:
    base = dict(
        no_images=False,
        with_images=True,
        inject_code=None,
        patch_code=False,
        skip_name_patches=False,
        skip_hash=False,
    )
    base.update(kwargs)
    return argparse.Namespace(**base)


def test_summary_marks_ui_skipped_when_no_images(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", tmp_path / "bake.bin")
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=None,
        layered_img=None,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(no_images=True, inject_code=str(tmp_path / "code.bin")),
        eng_patch=None,
    )
    text = "\n".join(lines)
    assert "PATCH SUMMARY" in text
    assert "[SKIPPED] UI img.bin" in text
    assert "menus stay JP" in text
    assert "Name-input ON but UI img OFF" in text


def test_summary_ok_for_gold_bake_with_eng(tmp_path: Path, monkeypatch):
    bake = tmp_path / "release" / "bake_img.bin"
    bake.parent.mkdir(parents=True)
    bake.write_bytes(b"gold")
    code = tmp_path / "name_input_code.bin"
    code.write_bytes(b"code")
    out = tmp_path / "out" / "NewLovePlusPlus-EN.cia"
    out.parent.mkdir(parents=True)
    out.write_bytes(b"cia")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)

    lines = patch_cia.build_patch_summary(
        out_cia=out,
        packed_img=bake,
        layered_img=bake,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(inject_code=str(code)),
        eng_patch=True,
    )
    text = "\n".join(lines)
    assert "[OK]      UI img.bin" in text
    assert "gold bake" in text
    assert "[OK]      Eng Patch title badge" in text
    assert "[OK]      Profile name-input code.bin" in text
    assert "Name-input ON but UI img OFF" not in text


def test_summary_includes_time_to_finish(tmp_path: Path, monkeypatch):
    bake = tmp_path / "bake.bin"
    bake.write_bytes(b"gold")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=bake,
        layered_img=bake,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(),
        eng_patch=True,
        elapsed="4m32s",
        started_at="2026-09-08 00:12:03",
    )
    text = "\n".join(lines)
    assert "[OK]      Time to finish: 4m32s  (started 2026-09-08 00:12:03)" in text


def test_summary_timing_uses_drop_start_not_inject_timer(monkeypatch):
    """PATCH SUMMARY must include bake; CIA RunTimer alone is ~1m inject."""
    drop_start = 1_000_000.0
    monkeypatch.setenv("NLPP_T0", f"{int(drop_start)}\r")
    timer = patch_cia.RunTimer("CIA patcher", heartbeat_s=None)
    elapsed, started = patch_cia.summary_timing(timer, _args(), now=drop_start + 3723)
    timer.finish("test")
    assert elapsed == "1h02m03s"
    assert started == patch_cia.format_started_at(drop_start)
    # Inject-only clock stays short; summary must not use it.
    assert timer.elapsed() < 5


def test_summary_timing_cli_overrides_env(monkeypatch):
    monkeypatch.setenv("NLPP_T0", "1000")
    args = _args(started_unix="2000")
    timer = patch_cia.RunTimer("CIA patcher", heartbeat_s=None)
    elapsed, _started = patch_cia.summary_timing(timer, args, now=2065)
    timer.finish("test")
    assert elapsed == "1m05s"


def test_summary_timing_falls_back_to_inject_timer_without_t0(monkeypatch):
    monkeypatch.delenv("NLPP_T0", raising=False)
    timer = patch_cia.RunTimer("CIA patcher", heartbeat_s=None)
    elapsed, started = patch_cia.summary_timing(timer, _args())
    timer.finish("test")
    assert elapsed == timer.elapsed_str()
    assert started == timer.started_at


def test_summary_includes_bumped_title_version(tmp_path: Path, monkeypatch):
    bake = tmp_path / "bake.bin"
    bake.write_bytes(b"gold")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=bake,
        layered_img=bake,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(),
        eng_patch=True,
        title_ver=12,
    )
    text = "\n".join(lines)
    assert "[OK]      CIA title version: 12" in text
    assert "CIA_TITLE_VERSION" in text


def test_summary_warns_when_keeping_dump_title_version(tmp_path: Path, monkeypatch):
    bake = tmp_path / "bake.bin"
    bake.write_bytes(b"gold")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=bake,
        layered_img=bake,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(keep_title_ver=True),
        eng_patch=True,
        title_ver=0,
    )
    text = "\n".join(lines)
    assert "[WARN]    CIA title version: 0" in text
    assert "same as dump" in text


def test_summary_warns_if_eng_missing_despite_img(tmp_path: Path, monkeypatch):
    img = tmp_path / "img.bin"
    img.write_bytes(b"x")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", tmp_path / "other.bin")
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=img,
        layered_img=img,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(),
        eng_patch=False,
    )
    text = "\n".join(lines)
    assert "[WARN]    Eng Patch title badge" in text
    assert "MISSING" in text


def test_drop_bat_mentions_patch_summary():
    bat = (SRC.parent / "Drop CIA or 3DS Here to Patch.bat").read_text(
        encoding="utf-8", errors="replace"
    )
    assert "PATCH SUMMARY" in bat
    assert "incomplete patches abort" in bat
    assert "Time to finish" in bat
    assert "NLPP_T0" in bat
    assert "STARTED_UNIX" in bat
    assert "--started-unix" in bat
    assert "run_timer.py" in bat
    assert "out\\log.txt" in bat
    assert "Patch log" in bat
    assert "restore_azahar_extdata.py" in bat
    assert "Do NOT delete the title" in bat
    assert "CIA_TITLE_VERSION" in bat
    assert "NLPP_OVERALL_LO" in bat
    assert "NLPP_REBUILD_RAN" in bat


def test_patch_cia_requires_name_input_for_ui_inject():
    src = (SRC / "patch_cia.py").read_text(encoding="utf-8")
    assert "Profile name-input code.bin is required for a full UI patch" in src


def test_rebuild_always_builds_name_input():
    text = (SRC.parent / "tools" / "rebuild_bake_img.py").read_text(
        encoding="utf-8", errors="replace"
    )
    assert "skip-name-input-code" not in text
    assert "required release/name_input_code.bin failed after 3 attempts" in text
    assert "name-input] skip" not in text


def test_vanilla_extract_requires_code_bin():
    text = (SRC.parent / "src" / "extract_vanilla_from_rom.py").read_text(
        encoding="utf-8", errors="replace"
    )
    assert "warning: code.bin extract failed" not in text
    assert "ExeFS code.bin extract" in text
    assert "VANILLA_CODE.is_file()" in text


def test_summary_status_counts_tallies_rows():
    lines = [
        "  PATCH SUMMARY",
        "  [OK]      Dialog scripts (.dbin2): injected",
        "  [SKIPPED] Input CIA SHA-1 check: --skip-hash",
        "  [WARN]    Eng Patch title badge: MISSING",
        "  [OFF]     Output CIA: LayeredFS-only mode",
        "  [OK]      Time to finish: 3s",
    ]
    counts = patch_cia.summary_status_counts(lines)
    assert counts == {"OK": 2, "SKIPPED": 1, "OFF": 1, "WARN": 1}


def test_format_patch_log_includes_summary_and_counts(tmp_path: Path):
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=None,
        layered_img=None,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(no_images=True),
        elapsed="12s",
        started_at="2026-09-10 19:00:00",
    )
    text = patch_cia.format_patch_log(
        lines,
        rom_in=tmp_path / "game.cia",
        out_cia=None,
        when=datetime(2026, 9, 10, 19, 21, 0),
    )
    assert "PATCH SUMMARY" in text
    assert "[SKIPPED] UI img.bin" in text
    assert "Result:" in text
    assert "SKIPPED" in text.split("Result:", 1)[1].splitlines()[0]
    assert "Input:" in text
    assert "game.cia" in text
    assert patch_cia.PATCHER_RELEASE in text


def test_write_patch_summary_log_appends_default_file(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(patch_cia, "ROOT", tmp_path)
    path = patch_cia.default_patch_log_path()
    path.parent.mkdir(parents=True)
    path.write_text("NLPP image pack report\n\nGold rebuild\n", encoding="utf-8")
    lines = ["", "=" * 60, "  PATCH SUMMARY — read this before testing", "=" * 60, ""]
    written = patch_cia.write_patch_summary_log(
        path,
        lines,
        rom_in=tmp_path / "in.cia",
        when=datetime(2026, 9, 10, 19, 21, 0),
    )
    assert written == path
    text = path.read_text(encoding="utf-8")
    assert "Gold rebuild" in text
    assert "PATCH SUMMARY" in text
    assert "image pack report" in text
    assert not (path.parent / "latest.txt").exists()
    assert not (path.parent / "logs").exists()


def test_write_patch_summary_log_skips_latest_outside_logs_dir(tmp_path: Path):
    path = tmp_path / "custom_summary.txt"
    written = patch_cia.write_patch_summary_log(
        path, ["  PATCH SUMMARY"], when=datetime(2026, 9, 10, 19, 21, 0)
    )
    assert written == path
    assert path.is_file()
    assert not (tmp_path / "latest.txt").exists()


def test_resolve_patch_log_path_default_and_flags(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(patch_cia, "ROOT", tmp_path)
    when = datetime(2026, 9, 10, 19, 21, 0)
    default = patch_cia.default_patch_log_path(when=when)
    assert default == tmp_path / "out" / "log.txt"

    custom = tmp_path / "my.log"
    assert (
        patch_cia.resolve_patch_log_path(
            argparse.Namespace(log=str(custom), no_log=False)
        )
        == custom.resolve()
    )

    log_dir = tmp_path / "somewhere"
    log_dir.mkdir()
    resolved = patch_cia.resolve_patch_log_path(
        argparse.Namespace(log=str(log_dir), no_log=False)
    )
    assert resolved == log_dir.resolve() / "log.txt"

    assert (
        patch_cia.resolve_patch_log_path(
            argparse.Namespace(log=str(custom), no_log=True)
        )
        is None
    )
    monkeypatch.setenv("NLPP_NO_LOG", "1")
    assert (
        patch_cia.resolve_patch_log_path(argparse.Namespace(log=None, no_log=False))
        is None
    )


def test_cleanup_out_dir_keeps_log_file(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(patch_cia, "ROOT", tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "scratch.bin").write_bytes(b"x")
    log = out / "log.txt"
    log.write_text("summary\n", encoding="utf-8")
    old_logs = out / "logs"
    old_logs.mkdir()
    (old_logs / "latest.txt").write_text("old\n", encoding="utf-8")
    cia = out / "NewLovePlusPlus-EN.cia"
    cia.write_bytes(b"cia")
    luma = out / "luma"
    luma.mkdir()
    bak = out / "extdata_backup"
    bak.mkdir()
    (bak / "keep.txt").write_text("snap\n", encoding="utf-8")
    patch_cia.cleanup_out_dir(out_cia=cia)
    assert cia.is_file()
    assert luma.is_dir()
    assert log.read_text(encoding="utf-8") == "summary\n"
    assert not old_logs.exists()
    assert (bak / "keep.txt").is_file()
    assert not (out / "scratch.bin").exists()


def test_cleanup_out_dir_keeps_prefixed_install_outputs(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(patch_cia, "ROOT", tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "scratch.bin").write_bytes(b"x")
    luma = (
        out
        / patch_cia.OUT_LAYEREDFS_PREFIX
        / patch_cia.LAYEREDFS_DIR_NAME
        / "00040000000F4E00"
    )
    luma.mkdir(parents=True)
    cia = out / patch_cia.CIA_FILENAME
    cia.write_bytes(b"cia")
    note = patch_cia.write_install_choice_note(out)
    patch_cia.cleanup_out_dir(out_cia=cia)
    assert luma.is_dir()
    assert cia.is_file()
    assert note.parent.is_dir()
    assert note.parent.name == patch_cia.OUT_DEV_TESTING_NAME
    assert note.name == patch_cia.DEV_TESTING_README_NAME
    assert note.is_file()
    text = note.read_text(encoding="utf-8")
    assert "DOES NOT WORK" in text
    assert "NO SUPPORT WILL BE PROVIDED" in text
    assert "USE THE CIA" in text
    assert "white screen" in text
    assert patch_cia.LAYEREDFS_ZIP_NAME in text
    assert not (out / "scratch.bin").exists()


def test_parser_has_log_flags():
    p = patch_cia.build_parser()
    args = p.parse_args(["--cia", "game.cia"])
    assert args.log is None
    assert args.no_log is False
    assert args.cia_region == "usa"
    assert args.skip_cia_meta is False
    assert args.title_ver is None
    assert args.keep_title_ver is False
    assert args.started_unix is None
    assert args.out == str(patch_cia.OUT_CIA)
    assert patch_cia.CIA_FILENAME in args.out
    args = p.parse_args(["--cia", "game.cia", "--log", "out/mylog.txt"])
    assert args.log == "out/mylog.txt"
    args = p.parse_args(["--cia", "game.cia", "--no-log"])
    assert args.no_log is True
    args = p.parse_args(["--cia", "game.cia", "--started-unix", "1758410000"])
    assert args.started_unix == "1758410000"


def test_summary_ok_when_gemini_copy_was_cleaned_up(tmp_path: Path, monkeypatch):
    # Cleanup deletes out/cia_work (and the Gemini SMS img copy in it) before
    # the summary. It used to report "[SKIPPED] UI img.bin" for an injected img.
    bake = tmp_path / "release" / "bake_img.bin"
    bake.parent.mkdir(parents=True)
    bake.write_bytes(b"gold")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)
    gone = tmp_path / "cia_work" / patch_cia.GEMINI_SMS_IMG
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=gone,
        layered_img=gone,
        layeredfs_out=None,
        romfs_overlay=None,
        args=_args(),
        eng_patch=True,
    )
    text = "\n".join(lines)
    assert "[OK]      UI img.bin" in text
    assert "gold bake + Gemini SMS" in text
    assert "[OK]      Eng Patch title badge" in text
    assert "[SKIPPED] UI img.bin" not in text


def test_zip_layeredfs_for_dev_testing_packs_sd_layout(tmp_path: Path):
    import zipfile

    out = (
        tmp_path / "out" / patch_cia.OUT_DEV_TESTING_NAME / patch_cia.LAYEREDFS_DIR_NAME
    )
    title = out / patch_cia.TITLE_ID
    (title / "romfs").mkdir(parents=True)
    (title / "code.bin").write_bytes(b"code")
    (title / "romfs" / "img.bin").write_bytes(b"img")
    (out / "README.txt").write_text("broken\n", encoding="utf-8")

    zip_path = patch_cia.zip_layeredfs_for_dev_testing(out)

    assert zip_path == out.parent / patch_cia.LAYEREDFS_ZIP_NAME
    assert not out.exists()  # loose folder removed; only the zip is left
    with zipfile.ZipFile(zip_path) as zf:
        assert all(i.compress_type == zipfile.ZIP_STORED for i in zf.infolist())
        names = set(zf.namelist())
    base = f"luma/titles/{patch_cia.TITLE_ID}"
    assert names == {
        patch_cia.LAYEREDFS_ZIP_README,
        f"{base}/code.bin",
        f"{base}/romfs/img.bin",
    }


def test_zip_layeredfs_keep_folder_and_missing_title(tmp_path: Path):
    out = tmp_path / "luma"
    with pytest.raises(patch_cia.PatchError, match="no LayeredFS folder"):
        patch_cia.zip_layeredfs_for_dev_testing(out)
    (out / patch_cia.TITLE_ID).mkdir(parents=True)
    (out / patch_cia.TITLE_ID / "code.bin").write_bytes(b"c")
    patch_cia.zip_layeredfs_for_dev_testing(out, keep_folder=True)
    assert (out / patch_cia.TITLE_ID / "code.bin").is_file()


def test_write_layeredfs_readme_says_broken(tmp_path: Path, monkeypatch):
    calls = []
    monkeypatch.setattr(patch_cia, "install_luma_title_code", lambda p: calls.append(p))
    dbin = tmp_path / "dbin"
    for pack in patch_cia.PACKS:
        (dbin / pack).mkdir(parents=True)
    code = tmp_path / "code.bin"
    code.write_bytes(b"c")
    out = tmp_path / "luma"
    patch_cia.write_layeredfs(
        out, dbin, patched_code=code, skip_name_patches=True, install_sd_code=False
    )
    assert calls == []  # dev_testing zip never touches a mounted SD card
    text = (out / "README.txt").read_text(encoding="utf-8")
    assert "THIS DOES NOT WORK" in text
    assert "USE THE CIA INSTEAD" in text
    assert "No support will be provided" in text


def test_zip_layeredfs_leaves_nonempty_parent_and_tolerates_rmdir_error(
    tmp_path: Path, monkeypatch
):
    out = tmp_path / "luma"
    (out / patch_cia.TITLE_ID).mkdir(parents=True)
    (out / patch_cia.TITLE_ID / "code.bin").write_bytes(b"c")
    (out / "other.txt").write_text("keep", encoding="utf-8")
    patch_cia.zip_layeredfs_for_dev_testing(out)
    assert (out / "other.txt").is_file()  # folder not empty: left in place
    assert not (out / patch_cia.TITLE_ID).exists()

    out2 = tmp_path / "x" / "luma"
    (out2 / patch_cia.TITLE_ID).mkdir(parents=True)
    (out2 / patch_cia.TITLE_ID / "code.bin").write_bytes(b"c")

    def deny(self):
        raise OSError("busy")

    monkeypatch.setattr(Path, "rmdir", deny)
    zip_path = patch_cia.zip_layeredfs_for_dev_testing(out2)
    assert zip_path.is_file()
    assert out2.is_dir()  # rmdir failure is ignored


def test_write_layeredfs_patch_code_skips_sd_install(tmp_path: Path, monkeypatch):
    import patch_code

    calls = []
    monkeypatch.setattr(patch_cia, "install_luma_title_code", lambda p: calls.append(p))
    monkeypatch.setattr(
        patch_code,
        "write_patched_code_bin",
        lambda src, dest, force=True: dest.write_bytes(b"patched"),
    )
    monkeypatch.setattr(
        patch_cia, "NAME_INPUT_CODE", tmp_path / "absent_name_input.bin"
    )
    dbin = tmp_path / "dbin"
    for pack in patch_cia.PACKS:
        (dbin / pack).mkdir(parents=True)
    vanilla = tmp_path / "vanilla_code.bin"
    vanilla.write_bytes(b"v")
    out = tmp_path / "luma"
    patch_cia.write_layeredfs(
        out,
        dbin,
        patch_code=True,
        code_bin_src=vanilla,
        skip_name_patches=True,
        install_sd_code=False,
    )
    assert calls == []
    assert (out / patch_cia.TITLE_ID / "code.bin").read_bytes() == b"patched"


def test_summary_names_dev_testing_zip(tmp_path: Path):
    out = tmp_path / "dev_testing" / "luma"
    out.mkdir(parents=True)
    zipped = out.parent / patch_cia.LAYEREDFS_ZIP_NAME
    zipped.write_bytes(b"PK")
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=None,
        layered_img=None,
        layeredfs_out=out,
        romfs_overlay=None,
        args=_args(),
    )
    text = "\n".join(lines)
    assert str(zipped) in text
    assert "BROKEN on hardware, dev testing only" in text
