"""Home NEXT banner reads HH:MM AM/PM ~ HH:MM AM/PM (CmdJudge pkg 4182)."""

from __future__ import annotations

import re
import struct

import pytest

from conftest import TOOLS, load_module

ban = load_module("deploy_next_banner_time_en", TOOLS / "deploy_next_banner_time_en.py")
clock = load_module("deploy_clock_date_order_en", TOOLS / "deploy_clock_date_order_en.py")

ORDER = ["Pic_num04", "Pic_num03", "Pic_dot", "Pic_num02", "Pic_num01", "Pic_ampm"]
GLYPH_W = {"Pic_ampm": 20, "Pic_dot": 3}  # digits are 8
TILDE_X, TILDE_W = 80.0, 8
CLONE_DX, RANGE_DX = 12.0, -63.0  # FUN_0024bdf0
LABEL_COLUMNS = 21  # 144px text texture over a ~140px bar


def _pane(name: str, x: float, scale: float = 1.0) -> bytes:
    sec = bytearray(0x4C)
    sec[0:4] = b"pan1"
    struct.pack_into("<I", sec, 4, len(sec))
    sec[12 : 12 + len(name)] = name.encode("ascii")
    struct.pack_into("<f", sec, clock.X_OFF, x)
    struct.pack_into("<2f", sec, ban.SCALE_X_OFF, scale, scale)
    return bytes(sec)


def _layout(scale: float = 1.0) -> bytes:
    secs = [_pane(n, v, scale) for n, (v, _t) in ban.ANCHOR_X.items()]
    blob = struct.pack("<4sHHIII", b"CLYT", 0xFEFF, 20, 0, 0, len(secs)) + b"".join(secs)
    return blob[:0x0C] + struct.pack("<I", len(blob)) + blob[0x10:]


def _boxes(layout: bytes, dx: float) -> list[tuple[float, float]]:
    out = {}
    for tag, off, _size in clock._sections(layout):
        if tag in clock.PANE_TAGS:
            name = clock._pane_name(layout, off)
            x = struct.unpack_from("<f", layout, off + clock.X_OFF)[0] + dx
            sx, sy = struct.unpack_from("<2f", layout, off + ban.SCALE_X_OFF)
            assert sx == sy == pytest.approx(ban.SCALE)
            half = GLYPH_W.get(name, 8) * sx / 2
            out[name] = (x - half, x + half)
    return [out[n] for n in ORDER]


def test_both_times_read_digits_then_ampm_without_overlap():
    patched, changed = ban.patch_layout(_layout())
    assert changed == 3 * len(ban.ANCHOR_X)
    start, end = _boxes(patched, RANGE_DX), _boxes(patched, CLONE_DX)
    tilde = (TILDE_X + RANGE_DX - TILDE_W / 2, TILDE_X + RANGE_DX + TILDE_W / 2)
    row = [*start, tilde, *end]
    assert all(a[1] <= b[0] for a, b in zip(row, row[1:]))
    assert tilde[0] - start[-1][1] == pytest.approx(end[0][0] - tilde[1], abs=0.5)
    # Inside vanilla's span: AM/PM started at 21 - 10, minutes ended at 70 + 4.
    assert start[0][0] >= 21 - 10 + RANGE_DX
    assert end[-1][1] <= 70 + 4 + CLONE_DX


def test_single_time_stays_between_plans_and_tilde():
    boxes = _boxes(ban.patch_layout(_layout())[0], 0)
    assert boxes[0][0] > 7  # "Plans:" art ends at -10 + 17
    assert boxes[-1][1] < TILDE_X - TILDE_W / 2


def test_patch_is_idempotent():
    patched, _ = ban.patch_layout(_layout())
    assert ban.patch_layout(patched) == (patched, 0)


def test_unexpected_layout_fails():
    with pytest.raises(ValueError, match="expected vanilla"):
        ban.patch_layout(_layout(scale=2.0))


def test_main_patches_the_banner_plate(monkeypatch):
    calls = []
    monkeypatch.setattr(ban, "deploy_layout", lambda *a: calls.append(a))
    ban.main()
    assert calls == [(ban.MOD_IMG, 4182, ban.LAYOUT, ban.patch_layout, "next_banner_time")]


def test_banner_labels_fit_the_bar():
    from patch_textresource import DEFAULT_TRANSLATIONS, load_translations

    text = load_translations(DEFAULT_TRANSLATIONS)
    for jp in ("割込みイベントあり", "スケジュール未入力"):
        assert len(text[jp]) <= LABEL_COLUMNS, text[jp]


def test_bake_runs_banner_deploy():
    rebuild = load_module("rebuild_bake_img", TOOLS / "rebuild_bake_img.py")
    assert "deploy_next_banner_time_en.py" in rebuild.DEPLOY_SCRIPTS
    for name in rebuild.DEPLOY_SCRIPTS:
        if name != "deploy_next_banner_time_en.py":
            source = (TOOLS / name).read_text(encoding="utf-8")
            assert not re.search(r"^\s*PKG\s*=\s*4182\b", source, re.MULTILINE), name


@pytest.mark.local_data
def test_vanilla_layout_patches():
    from darcutil import DarcArchive
    from img import ARC, FileWindow, Image as ImgBin, Package
    from nlpp_paths import find_vanilla_img

    vanilla = find_vanilla_img()
    if vanilla is None:
        pytest.skip("no vanilla img.bin")
    img = ImgBin(str(vanilla))
    img.parse(False)
    res = img.entries[ban.PKG]
    pkg = Package(FileWindow(str(vanilla), res.fw.base_offset, res.fw.len()), 0)
    pkg.parse(False)
    arc = next(e for e in pkg.entries if isinstance(e, ARC))
    darc = DarcArchive(bytearray(arc.parsed()))
    layout = darc.extract_file(darc.find(ban.LAYOUT))
    patched, changed = ban.patch_layout(layout)
    assert changed == 3 * len(ban.ANCHOR_X)
    assert len(patched) == len(layout)
