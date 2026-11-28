"""Tests for gold bake rebuild pipeline configuration."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from conftest import TOOLS, load_module

rebuild = load_module("rebuild_bake_img", TOOLS / "rebuild_bake_img.py")


def test_deploy_scripts_include_menu_chrome():
    scripts = rebuild.DEPLOY_SCRIPTS
    required = [
        "deploy_msel_menus_en.py",
        "deploy_msel_options_en.py",
        "deploy_confirm_btn_en.py",
        "deploy_title_engpatch_en.py",
        "deploy_display_settings_en.py",
        "deploy_optionpassword_en.py",
        "deploy_myroom_options_en.py",
        "deploy_map_hub_en.py",
        "deploy_web_hub_en.py",
        "deploy_minigame_hub_en.py",
    ]
    for name in required:
        assert name in scripts, f"missing deploy script: {name}"


def _rebuild_args(**over):
    base = dict(
        skip_pack=False,
        reseed_from_pack=False,
        rom=None,
        skip_trb=False,
        skip_deploys=False,
        include_sound_settings=False,
        include_sms=False,
    )
    base.update(over)
    return SimpleNamespace(**base)


def test_deploy_plan_runs_multiwin_full_then_extras():
    plan = rebuild._deploy_plan(_rebuild_args())
    assert len(plan) == len(rebuild.DEPLOY_SCRIPTS) + 1
    multi = [row for row in plan if row[0] == "deploy_multiwin_headers_en.py"]
    assert [row[1] for row in multi] == [["--full"], []]
    labels = [row[2] for row in plan]
    assert len(labels) == len(set(labels))
    assert "profile" in labels
    assert "ui buttons (2)" in labels


def test_skip_pack_drops_the_png_weight_so_chrome_fills_the_bar():
    steps, _deploys = rebuild._rebuild_steps(_rebuild_args(skip_pack=True))
    names = [name for name, _weight in steps]
    assert "PNG pack" not in names
    assert "extract ROM" not in names
    assert names[0] == "text"
    assert names[-1] == "name-input"


def test_cold_rebuild_weights_pack_above_each_chrome_script():
    steps, deploys = rebuild._rebuild_steps(
        _rebuild_args(rom=Path("game.cia"))
    )
    weights = dict(steps)
    assert weights["extract ROM"] == 8.0
    assert weights["PNG pack"] == 55.0
    assert weights["profile"] == 1.0
    assert len(deploys) == len(rebuild.DEPLOY_SCRIPTS) + 1


def test_msel_menus_include_event_gallery_rows():
    text = (TOOLS / "deploy_msel_menus_en.py").read_text(encoding="utf-8")
    for stem in (
        "Com_M_Sel_Btn_Text02_01_01",
        "Com_M_Sel_Btn_Text02_01_02",
        "Com_M_Sel_Btn_Text02_01_03",
        "Com_M_Sel_Btn_Text02_01_04",
        "Com_M_Sel_Btn_Text02_02_00",
        "Com_M_Sel_Plate_Text02_01_01",
        "Com_M_Sel_Plate_Text02_01_03",
        "Com_M_Sel_Plate_Text02_01_04",
        "Com_M_Sel_Plate_Text04_01_01",
        "Com_M_Sel_Btn_Text04_01_04",
        "Com_M_Sel_Btn_Text04_01_05",
        "Com_M_Sel_Btn_Text04_01_06",
        "Com_M_Sel_Btn_Text04_01_07",
        "Com_M_Sel_Btn_Text04_01_08",
        "Com_M_Sel_Btn_Text04_01_09",
        "Com_M_Sel_Btn_Text04_01_10",
        "Com_M_Sel_Btn_Text04_03_00",
        "Com_M_Sel_Btn_Text04_03_01",
        "Com_M_Sel_Btn_Text04_03_02",
        "Com_M_Sel_Plate_Text04_03_00",
    ):
        assert stem in text
    assert "Find Two-Person Chat" in text
    assert "Find Three-Person Chat" in text
    assert "Join Chat" in text
    assert "Introduce Girlfriend" in text
    assert "Get Introduced" in text
    assert "Find Couple" in text
    assert "Join Double Date" in text
    assert "Find Battle Opponent" in text
    assert "Join Battle" in text
    assert "Communication Battle" in text
    assert '("Com_M_Sel_Btn_Text04_03_00.bclim", "Communication Battle")' in text
    assert '("Com_M_Sel_Btn_Text04_03_01.bclim", "Find Battle Opponent")' in text
    assert '("Com_M_Sel_Btn_Text04_03_02.bclim", "Join Battle")' in text
    assert '("Com_M_Sel_Btn_Text04_03_00.bclim", "Wireless Battle")' not in text
    assert "Heart to Heart" in text
    assert '("Com_M_Sel_Btn_Text04_01_01.bclim", "Heart to Heart")' in text
    assert "SKIP_UI_PNG" in text
    assert "Com_M_Sel_Plate_Text04_01_01" in text.split("SKIP_UI_PNG")[1]
    assert "FONT_BTN_H" in text
    assert "Com_M_Sel_Btn_Text04_01_01" in text.split("FONT_BTN_H")[1]
    assert "GF_COMM_PLATE_FROM_MULTIWIN" not in text
    assert '"Com_M_Sel_Plate_Text04_01_00": "Com_M_Sel_Plate_Text04_01_01"' not in text


def test_rebuild_from_scratch_wipes_cache_and_extracts_full_romfs():
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8", errors="replace")
    start = text.index("From-scratch only")
    end = text.index("if args.vanilla is not None")
    chunk = text[start:end]
    assert "wipe_directory(CACHE" in chunk
    assert "not args.skip_pack and not args.reseed_from_pack" in chunk
    assert "force=True, slim=False" in text[end:]
    assert "romfs/Plus" in text
    # Resume must not take the wipe branch.
    assert "--skip-pack leaves cache/" in chunk


def test_rebuild_rc_pack_is_from_scratch_by_default():
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8", errors="replace")
    assert "--use-cache" in text
    assert "no_cache=(not args.use_cache) or args.no_cache" in text
    assert "write_bake_stamp" in text
    assert "packed_assets=not args.skip_pack" in text
    assert "PATCHER_RELEASE" in text
    assert "write_rebuild_log" in text
    assert "format_rebuild_ok_lines" in text


def test_rebuild_name_input_is_required_not_optional():
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8", errors="replace")
    assert "--skip-name-input-code" not in text
    assert "build_name_input_code" in text
    assert "required name-input missing" in text
    assert "--keep-work" in text
    assert "cleanup_rebuild_scratch" in text
    deploy = (TOOLS / "deploy_name_input_en.py").read_text(encoding="utf-8")
    assert "apply_message_speed" in deploy
    assert "message_speed_already" in deploy
    assert "apply_spotpass_skip" in deploy
    assert "spotpass_skip_already" in deploy
    assert "apply_spotpass_embed" in deploy
    assert "spotpass_embed_already" in deploy
    assert "apply_password_uribo" in deploy
    assert "password_uribo_already" in deploy


def test_mail_sort_after_mail_home():
    scripts = rebuild.DEPLOY_SCRIPTS
    assert scripts.index("deploy_mail_sort_en.py") > scripts.index(
        "deploy_mail_home_en.py"
    )
    text = (TOOLS / "deploy_mail_sort_en.py").read_text(encoding="utf-8")
    assert "Mail_PopTxt04" in text
    assert "Mail_PopTxt05" in text
    assert "Sort Method" in text
    assert "Timestamp" in text
    assert "Sender" in text
    assert "C_Com_Win01_Btn02_Cancel" in text
    assert "5207" in text
    assert "Self-rendered" in text
    assert "find_ui_png" not in text


def test_card_name_labels_after_flist():
    scripts = rebuild.DEPLOY_SCRIPTS
    assert scripts.index("deploy_card_name_labels_en.py") > scripts.index(
        "deploy_card_flist_en.py"
    )
    text = (TOOLS / "deploy_card_name_labels_en.py").read_text(encoding="utf-8")
    assert "B_Card04_txt01" in text
    assert "B_Card04_txt06" in text
    # Zhoumaru row copy (same set as txt02..09); Heisei stays the fallback.
    assert '"Name Display"' in text
    assert "GF's Name" in text
    assert "Bc_04_b_btn1_lite" in text
    assert "HEADER_CORE_PX" in text
    assert "render_header_aa" not in text


def test_dsel_data_visible_hooked():
    scripts = rebuild.DEPLOY_SCRIPTS
    assert "deploy_dsel_data_visible.py" in scripts
    text = (TOOLS / "deploy_dsel_data_visible.py").read_text(encoding="utf-8")
    assert "Vis_Dsel_Data" in text
    assert "Pts_Dsel_Data" in text
    # Vanilla: hide static data03 Vis; keep Pts Pic so Act00 can show NO DATA.
    assert '(), ("Vis_Dsel_Data",)' in text
    assert '("Pic_Dsel_data",), ()' in text
    assert "5152" in text


def test_fileselect_dating_after_dsel_visible():
    scripts = rebuild.DEPLOY_SCRIPTS
    vis = scripts.index("deploy_dsel_data_visible.py")
    dating = scripts.index("deploy_fileselect_dating_en.py")
    assert dating > vis
    text = (TOOLS / "deploy_fileselect_dating_en.py").read_text(encoding="utf-8")
    assert "D_Select_data03" in text
    assert "5152" in text
    master = TOOLS.parent / "assets" / "images" / "FileSelect.check" / "timg" / "D_Select_data03.png"
    assert master.is_file()


def test_softkey_deploy_after_confirm():
    scripts = rebuild.DEPLOY_SCRIPTS
    confirm = scripts.index("deploy_confirm_btn_en.py")
    softkey = scripts.index("deploy_softkey_back_next_en.py")
    quit_sk = scripts.index("deploy_softkey_quit_en.py")
    defaults = scripts.index("deploy_softkey_defaults_en.py")
    sides = scripts.index("deploy_card_side_btn_en.py")
    assert softkey > confirm
    assert quit_sk > softkey
    assert defaults > quit_sk
    assert sides > defaults


def test_cesa_is_last_deploy_script():
    assert rebuild.DEPLOY_SCRIPTS[-1] == "deploy_cesa_en.py"
    assert rebuild.DEPLOY_SCRIPTS.index("deploy_web_event_date_en.py") < len(
        rebuild.DEPLOY_SCRIPTS
    ) - 1


def test_card_side_is_last_writer_on_pkg_5238():
    """No later bake script may splice NCommonIcon pkg 5238 after card_side."""
    scripts = rebuild.DEPLOY_SCRIPTS
    sides = scripts.index("deploy_card_side_btn_en.py")
    # Comments may mention 5238 softkeys; only flag a real PKG / splice target.
    pkg_re = re.compile(
        r"^\s*(PKG|pkg_id|PACKAGE)\s*=\s*5238\b|splice_packages_into_img\([^)]*\b5238\b",
        re.MULTILINE,
    )
    for name in scripts[sides + 1 :]:
        text = (TOOLS / name).read_text(encoding="utf-8")
        assert not pkg_re.search(text), f"{name} still targets pkg 5238 after card_side"


def test_input_keyboard_after_ui_buttons():
    scripts = rebuild.DEPLOY_SCRIPTS
    ui_idxs = [i for i, n in enumerate(scripts) if n == "deploy_ui_buttons_en.py"]
    assert ui_idxs
    keyboard = scripts.index("deploy_input_keyboard_en.py")
    assert keyboard > ui_idxs[-1]


def test_rebuild_sets_deploy_img_to_bake():
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8")
    assert 'env["NLPP_DEPLOY_IMG"] = str(BAKE_IMG)' in text


def test_deploy_scripts_splice_into_dest_not_bak():
    """splice_packages_into_img(src, …, dst) must use the same live dest twice.

    Passing bak as src copies the whole bak over live and wipes later EN pkgs.
    """
    import ast

    bad = []
    for name in rebuild.DEPLOY_SCRIPTS:
        path = TOOLS / name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=name)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            call_name = (
                func.id
                if isinstance(func, ast.Name)
                else func.attr
                if isinstance(func, ast.Attribute)
                else None
            )
            if call_name != "splice_packages_into_img" or len(node.args) < 4:
                continue
            src, dst = node.args[0], node.args[3]
            src_s, dst_s = ast.unparse(src), ast.unparse(dst)
            if src_s != dst_s:
                bad.append(f"{name}: src={src_s!r} dst={dst_s!r}")
            if "bak" in src_s.lower():
                bad.append(f"{name}: bak-like src {src_s!r}")
    assert not bad, "\n".join(bad)


def test_commu_settings_header_after_menus():
    scripts = rebuild.DEPLOY_SCRIPTS
    assert scripts.index("deploy_commu_settings_header_en.py") > scripts.index(
        "deploy_msel_menus_en.py"
    )
    text = (TOOLS / "deploy_commu_settings_header_en.py").read_text(encoding="utf-8")
    assert "Com_M_Sel_Plate_Text04_04_00" in text
    assert "Com_M_Sel_Btn_Text04_04_00" in text
    assert "Communication Settings" in text
    assert "5241" in text


def test_multiwin_after_datadelete():
    scripts = rebuild.DEPLOY_SCRIPTS
    assert scripts.index("deploy_multiwin_headers_en.py") > scripts.index(
        "deploy_datadelete_en.py"
    )


def test_datadelete_patches_save_sheets():
    """Delete Save Data summary rows are RGBA4444 DD_data02..05, not DrawText."""
    text = (TOOLS / "deploy_datadelete_en.py").read_text(encoding="utf-8")
    assert "SHEET_STEMS" in text
    assert "DD_data02" in text
    assert "DD_data05" in text
    assert "png_to_bclim_rgba4444_same_size" in text
    assert "DataDelete.check" in text
    assert "Last Saved" in text
    assert "Elapsed Days" in text


def test_multiwin_bake_runs_full_then_extras():
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8", errors="replace")
    assert 'name == "deploy_multiwin_headers_en.py"' in text
    assert '["--full"]' in text
    assert "into the vanilla --full pass" in text
    plan = rebuild._deploy_plan(_rebuild_args())
    multi = [row for row in plan if row[0] == "deploy_multiwin_headers_en.py"]
    assert [row[1] for row in multi] == [["--full"], []]


def test_day_counter_log_line_is_cp1252_safe():
    """Drop CIA uses a cp1252 console; a Japanese log line aborts the bake."""
    text = (TOOLS / "deploy_day_counter_en.py").read_text(encoding="utf-8")
    printed = [
        line
        for line in text.splitlines()
        if "print(" in line and "patched resident TRB" in line
    ]
    assert printed
    for line in printed:
        line.encode("cp1252")


def test_child_stdio_replaces_unencodable(monkeypatch):
    monkeypatch.delenv("PYTHONIOENCODING", raising=False)
    monkeypatch.setattr(rebuild.sys, "stdout", type("Out", (), {"encoding": "cp1252"})())
    env = rebuild._child_env(None, pipe=False)
    assert env["PYTHONIOENCODING"] == "cp1252:replace"
    piped = rebuild._child_env({"PATH": "x"}, pipe=True)
    assert piped["PYTHONIOENCODING"] == "utf-8:replace"
    assert piped["PATH"] == "x"
    kept = rebuild._child_env({"PYTHONIOENCODING": "utf-8"}, pipe=False)
    assert kept["PYTHONIOENCODING"] == "utf-8"


def test_myroom_options_after_shared_arc_writers():
    scripts = rebuild.DEPLOY_SCRIPTS
    opts = scripts.index("deploy_myroom_options_en.py")
    assert opts > scripts.index("deploy_schedule_header_en.py")
    last_ui = max(i for i, n in enumerate(scripts) if n == "deploy_ui_buttons_en.py")
    assert opts > last_ui
    text = (TOOLS / "deploy_myroom_options_en.py").read_text(encoding="utf-8")
    for stem in (
        "optn_tex_optionmenu_RGBA4",
        "optn_tex_optionhyouji_RGBA4",
        "optn_tex_optionsound_RGBA4",
        "optn_tex_optionmenu_01",
        "optn_tex_optionmenu_02",
    ):
        assert stem in text
    skip_block = text.split("SKIP_UI_PNG", 1)[1].split("JOBS", 1)[0]
    assert "optn_tex_optionkabegami_RGBA4" in skip_block
    assert "MOD_IMG.read_bytes" in text
    assert "_zero_all_darc_pads" in text
    assert "unsalted pads" in text


def test_map_hub_after_myroom_options():
    scripts = rebuild.DEPLOY_SCRIPTS
    map_hub = scripts.index("deploy_map_hub_en.py")
    assert map_hub > scripts.index("deploy_myroom_options_en.py")
    assert map_hub > scripts.index("deploy_schedule_header_en.py")
    text = (TOOLS / "deploy_map_hub_en.py").read_text(encoding="utf-8")
    for stem in (
        "map_text_townviewer_RGBA4",
        "map_text_townvoice_RGBA4",
        "map_text_title_RGBA4",
        "map_toptex_01",
    ):
        assert stem in text
    assert "City Viewer" in text
    assert "City Voice Settings" in text
    assert "MOD_IMG.read_bytes" in text
    assert "_zero_all_darc_pads" in text


def test_web_hub_after_map_hub():
    scripts = rebuild.DEPLOY_SCRIPTS
    web_hub = scripts.index("deploy_web_hub_en.py")
    assert web_hub > scripts.index("deploy_map_hub_en.py")
    assert web_hub > scripts.index("deploy_myroom_options_en.py")
    text = (TOOLS / "deploy_web_hub_en.py").read_text(encoding="utf-8")
    for stem in ("web_tex_net_RGBA4", "web_tex_watcher_RGBA4"):
        assert stem in text
    assert "TOWANO.NET" in text
    assert "Towano Watcher" in text
    assert "MOD_IMG.read_bytes" in text
    assert "_zero_all_darc_pads" in text


def test_minigame_hub_after_web_hub():
    scripts = rebuild.DEPLOY_SCRIPTS
    mini = scripts.index("deploy_minigame_hub_en.py")
    assert mini > scripts.index("deploy_web_hub_en.py")
    assert mini > scripts.index("deploy_schedule_header_en.py")
    text = (TOOLS / "deploy_minigame_hub_en.py").read_text(encoding="utf-8")
    for stem in (
        "game_text_title_RGBA4",
        "game_text_puzzle_RGBA4",
        "game_text_twinbe_RGBA4",
        "game_text_kanfu_RGBA4",
    ):
        assert stem in text
    assert "Mini-Game" in text
    assert "Puzzle-dama" in text
    assert "TwinBee+" in text
    assert "Yie Ar Kung-Fu+" in text
    skip_block = text.split("SKIP_UI_PNG", 1)[1].split("JOBS", 1)[0]
    assert "game_text_puzzle_RGBA4" in skip_block
    assert "MOD_IMG.read_bytes" in text
    assert "_zero_all_darc_pads" in text


def test_msel_options_omits_quit_azahar_prompt():
    text = (TOOLS / "deploy_msel_options_en.py").read_text(encoding="utf-8")
    assert "Fully quit Azahar" not in text
    assert "Com_M_Sel_Plate_Text03_05_00" in text
    assert "add_password_input_plate" in text
    assert "--plate-only" in text
    assert "Com_M_Sel_Plate_Text04_04_00" in text
    coverage = text.split("FORCE_COVERAGE", 1)[1].split(")", 1)[0]
    assert "Plate_Text04_04_00" in coverage
    assert "Btn_Text04_04" not in coverage
    plates = (TOOLS / "deploy_msel_opt_plates_en.py").read_text(encoding="utf-8")
    assert "Com_M_Sel_Plate_Text04_04_00" in plates
    assert "Communication Settings" in plates
    assert 'stem == "Com_M_Sel_Plate_Text04_04_00"' in plates


def test_multiwin_girlfriend_comm_self_renders():
    text = (TOOLS / "deploy_multiwin_headers_en.py").read_text(encoding="utf-8")
    common = (TOOLS / "deploy_common.py").read_text(encoding="utf-8")
    assert "Com_MultiWin_W01_Text04_01_00" in text
    assert "SKIP_UI_PNG" in text
    skip_block = text.split("SKIP_UI_PNG")[1].split("UI_PNG_FOLDERS")[0]
    assert "Com_MultiWin_W01_Text04_01_00" in skip_block
    assert "Com_MultiWin_W01_Text04_01_01" in skip_block
    assert '"Com_MultiWin_W01_Text04_01_00": "Com_MultiWin_W01_Text04_01_01"' not in text
    assert "Heart to Heart" in text
    assert "render_header_aa" in text
    assert "HEADER_INK" in common
    assert "df-heiseigothic-w5.ttc" in common
    assert "Confession Memories" in text
    assert "Trip Memories" in text
    assert "Drama Gallery" in text
    assert "Com_MultiWin_W01_Text03_05_00" in text
    assert "Password Input" in text
    assert "Com_MultiWin_W01_Text04_03_00" in text
    assert "Communication Battle" in text
    assert '("timg/Com_MultiWin_W01_Text04_03_00.bclim", "Wireless Battle")' not in text


def test_profile_deploy_includes_hometown_regions():
    text = (TOOLS / "deploy_profile_en.py").read_text(encoding="utf-8")
    assert "REGION_BUTTONS" in text
    assert "patch_region_buttons" in text
    assert "png_to_bclim_rgba4444_same_size" in text
    assert "Profile_Btn_Com02_Text" in text
    assert "range(1, 9)" in text
    assert "Profile.check" in text
    assert "fit_region_png" in text
    assert "REGION_PAD_X" in text
    assert "REGION_PAD_Y" in text


def test_profile_header_uses_heisei_heart_to_heart_chrome():
    text = (TOOLS / "deploy_profile_en.py").read_text(encoding="utf-8")
    assert "render_header_aa" in text
    assert "HEADER_CORE_PX" in text
    assert "HEADER_STRIP_H" in text
    assert "Com_M_Sel_Plate_Text01_00_00" in text
    assert "slot_len" in text
    assert "1651" not in text


def test_profile_call01_labels_use_heisei_chroma_aa():
    text = (TOOLS / "deploy_profile_en.py").read_text(encoding="utf-8")
    assert '(1, 14, 48, 192, "Last Name")' in text
    assert '(77, 89, 48, 192, "First Name")' in text
    # Profile list follows the fields: top row is 姓, second row is 名.
    assert '(10, 24, 48, 192, "Last Name")' in text
    assert '(49, 63, 48, 192, "First Name")' in text
    assert "CALL_LABEL_SIZE = HEADER_CORE_PX" in text
    assert "ATLAS_LABEL_SIZE = HEADER_CORE_PX" in text
    assert "CALL_PALETTE" in text
    hard_fn = text.split("def render_hard_label")[1].split("def paste_label")[0]
    assert "chrome_font" in hard_fn
    assert "BILINEAR" in hard_fn
    assert "CALL_PALETTE" in hard_fn or "_quantize_chroma" in hard_fn
    call_fn = text.split("def render_call_label")[1].split("def make_call_en")[0]
    assert "render_hard_label" in call_fn
    assert "Resampling.NEAREST" not in call_fn
    assert '(8, 21, 14, 88, "Last Name:")' in text
    assert '(47, 61, 14, 88, "First Name:")' in text
    assert '(27, 41, 14, 88, "Called As:")' in text
    assert "Profile_Info_Check03" in text
    assert "CHECK_PALETTE" in text
    assert "Profile_Info_Check02" in text
    assert "CHECK02_PALETTE" in text
    assert '(5, 17, 4, 71, "Username:")' in text
    from PIL import Image, ImageDraw, ImageFont

    hei = TOOLS.parent / "assets" / "fonts" / "reference" / "nlppatch-2025" / "df-heiseigothic-w5.ttc"
    font = ImageFont.truetype(str(hei), 15, index=1)
    dr = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    # Inclusive box widths in CALL01_LABELS after the wide-header change.
    for label, width in (
        ("Last Name", 145),
        ("First Name", 145),
        ("Written", 62),
        ("Called", 62),
    ):
        b = dr.textbbox((0, 0), label, font=font)
        assert b[2] - b[0] <= width - 1, f"{label} {b[2]-b[0]}px > {width}px box"
    font13 = ImageFont.truetype(str(hei), 13, index=1)
    for label in (
        "Last Name:",
        "Called As:",
        "First Name:",
        "Username:",
        "Birthday:",
        "Blood Type:",
        "Hometown:",
    ):
        b = dr.textbbox((0, 0), label, font=font13)
        assert b[2] - b[0] <= 74, f"{label} {b[2]-b[0]}px > 75px Check03 box"
    # Check02 cursor chip is 68px wide (x 4..71). Size 13 must fit that too.
    b = dr.textbbox((0, 0), "Username:", font=font13)
    assert b[2] - b[0] <= 66, f"Username: {b[2]-b[0]}px > 68px Check02 box"


def test_rebuild_ok_lines_include_elapsed(tmp_path: Path):
    lines = rebuild.format_rebuild_ok_lines(
        bake=tmp_path / "release" / "bake_img.bin",
        cache_new=None,
        main_trb=tmp_path / "release" / "textresource" / "textresource_jpn.trb",
        overlay=tmp_path / "release" / "romfs_overlay",
        name_code=tmp_path / "release" / "name_input_code.bin",
        stamp=tmp_path / "release" / "bake_stamp.txt",
        elapsed="1h02m18s",
        started_at="2026-09-17 00:02:00",
    )
    text = "\n".join(lines)
    assert text.startswith("[rebuild] OK")
    assert "time:          1h02m18s  (started 2026-09-17 00:02:00)" in text
    assert "gold bake:" in text
    assert "PNG optional:" not in text


def test_rebuild_disables_azahar_mirror_unless_flag():
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8")
    assert 'env["NLPP_ALSO_AZAHAR"] = "0"' in text
    assert 'env["NLPP_ALSO_AZAHAR"] = "1"' in text
    assert 'env.pop("NLPP_ALSO_AZAHAR"' not in text


def test_rebuild_skips_gold_bake_sidecars(tmp_path: Path):
    text = (TOOLS / "rebuild_bake_img.py").read_text(encoding="utf-8")
    assert "cleanup_bake_img_baks" in text
    assert 'env["NLPP_NO_IMG_BACKUP"] = "1"' in text
    assert "seed_vanilla_bak" not in text
    bake = tmp_path / "bake_img.bin"
    bake.write_bytes(b"gold")
    leftover = tmp_path / "bake_img.bin.bak_pre_cesa"
    leftover.write_bytes(b"old")
    rebuild.cleanup_bake_img_baks(bake)
    assert bake.read_bytes() == b"gold"
    assert not leftover.exists()


def test_write_rebuild_log_includes_total_time(tmp_path: Path):
    lines = rebuild.format_rebuild_ok_lines(
        bake=tmp_path / "bake_img.bin",
        cache_new=tmp_path / "new_img.bin",
        main_trb=tmp_path / "textresource_jpn.trb",
        overlay=tmp_path / "overlay",
        name_code=tmp_path / "name_input_code.bin",
        stamp=tmp_path / "bake_stamp.txt",
        elapsed="3m05s",
        started_at="2026-09-17 01:00:00",
    )
    path = rebuild.write_rebuild_log(
        lines,
        elapsed="3m05s",
        started_at="2026-09-17 01:00:00",
        log_path=tmp_path / "log.txt",
        pack_report="NLPP image pack report\npackages patched: 2\n",
        when=datetime(2026, 9, 17, 1, 3, 5),
    )
    assert path == tmp_path / "log.txt"
    text = path.read_text(encoding="utf-8")
    assert text.index("NLPP image pack report") < text.index("Gold rebuild")
    assert "Time:    3m05s" in text
    assert "Started: 2026-09-17 01:00:00" in text
    assert "time:          3m05s  (started 2026-09-17 01:00:00)" in text
    assert not (tmp_path / "rebuild_latest.txt").exists()
    assert not (tmp_path / "logs").exists()
