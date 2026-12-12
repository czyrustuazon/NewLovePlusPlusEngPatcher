"""HOME-menu SMDH / NCCH product-code helpers."""

from __future__ import annotations

import argparse
from pathlib import Path

from conftest import SRC, load_module

smdh = load_module("smdh_meta", SRC / "smdh_meta.py")
patch_cia = load_module("patch_cia", SRC / "patch_cia.py")


def _blank_smdh() -> bytearray:
    buf = bytearray(smdh.SMDH_SIZE)
    buf[0:4] = smdh.SMDH_MAGIC
    # Japanese short title: ニューラブプラス＋
    jp = "ニューラブプラス＋".encode("utf-16le").ljust(smdh.SHORT_LEN, b"\x00")
    buf[smdh.TITLES_OFF : smdh.TITLES_OFF + smdh.SHORT_LEN] = jp
    buf[smdh.REGION_LOCK_OFF : smdh.REGION_LOCK_OFF + 4] = smdh.REGION_JAPAN.to_bytes(
        4, "little"
    )
    return buf


def _ncch_header(product: str = "CTR-P-BLPJ") -> bytes:
    buf = bytearray(0x200)
    buf[0x100:0x104] = b"NCCH"
    blob = product.encode("ascii").ljust(16, b"\x00")
    buf[0x150:0x160] = blob
    return bytes(buf)


def test_long_title_fits_smdh_field():
    raw = smdh.LONG_TITLE.encode("utf-16le")
    assert len(raw) <= smdh.LONG_LEN - 2
    assert smdh.LONG_TITLE != smdh.SHORT_TITLE
    assert "Manaka" in smdh.LONG_TITLE
    assert "Nene" in smdh.LONG_TITLE
    assert "Rinko" in smdh.LONG_TITLE


def test_patch_smdh_english_titles_and_usa_region():
    patched = smdh.patch_smdh(bytes(_blank_smdh()), region_lock=smdh.REGION_USA)
    assert patched[:4] == smdh.SMDH_MAGIC
    assert smdh.smdh_short_title(patched, lang=0) == "New Love Plus+"
    assert smdh.smdh_short_title(patched, lang=1) == "New Love Plus+"
    assert smdh.smdh_long_title(patched, lang=0) == smdh.LONG_TITLE
    assert smdh.smdh_long_title(patched, lang=1) == smdh.LONG_TITLE
    assert smdh.smdh_region_lock(patched) == smdh.REGION_USA
    # icons / trailing bytes preserved (we only filled titles + region)
    assert patched[0x2060:] == bytes(_blank_smdh())[0x2060:]


def test_utf16_field_null_pads_and_truncates():
    field = smdh.utf16_field("New Love Plus+", 0x80)
    assert len(field) == 0x80
    assert field.startswith("New Love Plus+".encode("utf-16le"))
    assert field.endswith(b"\x00\x00")
    long = smdh.utf16_field("A" * 80, 8)
    assert len(long) == 8
    assert long == ("A" * 3).encode("utf-16le") + b"\x00\x00"


def test_ncch_product_code_j_to_e():
    raw = _ncch_header()
    assert smdh.read_ncch_product_code(raw) == "CTR-P-BLPJ"
    out = smdh.patch_ncch_product_code(raw, "CTR-P-BLPE")
    assert smdh.read_ncch_product_code(out) == "CTR-P-BLPE"
    assert out[0x100:0x104] == b"NCCH"


def test_ncch_header_without_rsa_prefix():
    buf = bytearray(0x100)
    buf[0:4] = b"NCCH"
    buf[0x50:0x60] = b"CTR-P-BLPJ".ljust(16, b"\x00")
    out = smdh.patch_ncch_product_code(bytes(buf), "CTR-P-BLPE")
    assert smdh.read_ncch_product_code(out) == "CTR-P-BLPE"


def test_resolve_region_aliases():
    lock, code, label = smdh.resolve_region("usa")
    assert lock == smdh.REGION_USA
    assert code == "CTR-P-BLPE"
    assert "North America" in label
    assert smdh.resolve_region("na")[0] == smdh.REGION_USA
    assert smdh.resolve_region("free")[0] == smdh.REGION_FREE
    assert smdh.resolve_region("europe")[1] == "CTR-P-BLPP"


def test_patch_icon_file(tmp_path: Path):
    icon = tmp_path / "icon.bin"
    icon.write_bytes(_blank_smdh())
    smdh.patch_icon_file(icon, region_lock=smdh.REGION_FREE)
    data = icon.read_bytes()
    assert smdh.smdh_short_title(data, 1) == "New Love Plus+"
    assert smdh.smdh_region_lock(data) == smdh.REGION_FREE


def test_find_exefs_icon_prefers_icon_bin(tmp_path: Path):
    (tmp_path / "icon.bin").write_bytes(b"x")
    assert smdh.find_exefs_icon(tmp_path).name == "icon.bin"


def test_find_exefs_icon_accepts_3dstool_icn(tmp_path: Path):
    (tmp_path / "icon.icn").write_bytes(b"x")
    assert smdh.find_exefs_icon(tmp_path).name == "icon.icn"


def test_find_exefs_icon_prefers_icn_over_bin(tmp_path: Path):
    (tmp_path / "icon.bin").write_bytes(b"bin")
    (tmp_path / "icon.icn").write_bytes(b"icn")
    assert smdh.find_exefs_icon(tmp_path).name == "icon.icn"


def test_summary_cia_meta_ok_by_default(tmp_path: Path, monkeypatch):
    bake = tmp_path / "bake.bin"
    bake.write_bytes(b"gold")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=bake,
        layered_img=bake,
        layeredfs_out=None,
        romfs_overlay=None,
        args=argparse.Namespace(
            no_images=False,
            with_images=True,
            inject_code=None,
            patch_code=False,
            skip_name_patches=False,
            skip_hash=False,
            cia_region="usa",
        ),
        eng_patch=True,
    )
    text = "\n".join(lines)
    assert "[OK]" in text and "CIA HOME-menu metadata" in text
    assert "New Love Plus+" in text
    assert "USA (North America)" in text
    assert "CTR-P-BLPE" in text


def test_summary_cia_meta_skipped(tmp_path: Path, monkeypatch):
    bake = tmp_path / "bake.bin"
    bake.write_bytes(b"gold")
    monkeypatch.setattr(patch_cia, "DEFAULT_BAKE_IMG", bake)
    lines = patch_cia.build_patch_summary(
        out_cia=None,
        packed_img=bake,
        layered_img=bake,
        layeredfs_out=None,
        romfs_overlay=None,
        args=argparse.Namespace(
            no_images=False,
            with_images=True,
            inject_code=None,
            patch_code=False,
            skip_name_patches=False,
            skip_hash=False,
            skip_cia_meta=True,
        ),
        eng_patch=True,
        layeredfs_only=False,
    )
    text = "\n".join(lines)
    assert "[SKIPPED]" in text and "--skip-cia-meta" in text


def test_parser_cia_region_defaults_to_usa():
    args = patch_cia.build_parser().parse_args(["--cia", "game.cia"])
    assert args.cia_region == "usa"
    assert args.skip_cia_meta is False
    args = patch_cia.build_parser().parse_args(
        ["--cia", "game.cia", "--cia-region", "free"]
    )
    assert args.cia_region == "free"

def test_patch_img_extdata_icon_rewrites_titles_in_place(tmp_path, monkeypatch):
    raw = _blank_smdh()
    img = tmp_path / "img.bin"
    head, tail = bytes([0xAA]) * 0x800, bytes([0xBB]) * 0x40
    img.write_bytes(head + bytes(raw) + tail)
    monkeypatch.setattr(smdh, "_img_extdata_icon_offset", lambda _p: 0x800)

    assert smdh.patch_img_extdata_icon(img) is True
    out = img.read_bytes()
    assert len(out) == 0x800 + smdh.SMDH_SIZE + 0x40
    assert out[:0x800] == head and out[-0x40:] == tail
    icon = out[0x800 : 0x800 + smdh.SMDH_SIZE]
    for lang in range(smdh.N_LANGUAGES):
        assert smdh.smdh_short_title(icon, lang) == smdh.SHORT_TITLE
    # The extra-data SMDH keeps its own region lock.
    assert smdh.smdh_region_lock(icon) == smdh.REGION_JAPAN
    assert smdh.patch_img_extdata_icon(img) is False


def test_patch_extdata_icon_skips_unexpected_img(tmp_path, monkeypatch, capsys):
    def _bad(_p):
        raise ValueError("img.bin entry 5376 is not ICN")

    monkeypatch.setattr(patch_cia, "patch_img_extdata_icon", lambda p: _bad(p))
    patch_cia._patch_extdata_icon(tmp_path / "img.bin")
    assert "left as is" in capsys.readouterr().out


class _FakeEntry:
    def __init__(self, typ: bytes, size: int, base: int = 0x1234):
        self.typ = typ
        self.fw = type("FW", (), {"len": lambda _s: size, "base_offset": base})()


def _fake_img_module(entries):
    import types

    closed = []

    class Image:
        def __init__(self, _name):
            self.entries = []
            self.fh = type("FH", (), {"close": lambda _s: closed.append(True)})()

        def parse(self, _recursive):
            self.entries = entries

    return types.SimpleNamespace(Image=Image), closed


def _use_fake_img(monkeypatch, entries, *, tools_on_path=False):
    import sys

    mod, closed = _fake_img_module(entries)
    monkeypatch.setitem(sys.modules, "img", mod)
    path = [p for p in sys.path if "nlpp-tools" not in p]
    if tools_on_path:
        path.insert(0, str(Path(smdh.__file__).resolve().parents[1] / "tools" / "nlpp-tools"))
    monkeypatch.setattr(sys, "path", path)
    return closed


def _entries_with(entry):
    out = [None] * (smdh.IMG_EXTDATA_ICON_INDEX + 1)
    out[smdh.IMG_EXTDATA_ICON_INDEX] = entry
    return out


def test_img_extdata_icon_offset_finds_icn(tmp_path, monkeypatch):
    closed = _use_fake_img(
        monkeypatch, _entries_with(_FakeEntry(b"ICN ", smdh.SMDH_SIZE, 0x289C1800))
    )
    assert smdh._img_extdata_icon_offset(tmp_path / "img.bin") == 0x289C1800
    assert closed == [True]


import pytest  # noqa: E402


@pytest.mark.parametrize(
    "entries, msg",
    [
        ([None] * 10, "has no entry"),
        (_entries_with(None), "is not ICN"),
        (_entries_with(_FakeEntry(b"PAK ", smdh.SMDH_SIZE)), "is not ICN"),
        (_entries_with(_FakeEntry(b"ICN ", 0x100)), "bytes, not"),
    ],
)
def test_img_extdata_icon_offset_rejects_unexpected(tmp_path, monkeypatch, entries, msg):
    closed = _use_fake_img(monkeypatch, entries, tools_on_path=True)
    with pytest.raises(ValueError, match=msg):
        smdh._img_extdata_icon_offset(tmp_path / "img.bin")
    assert closed == [True]


def test_patch_extdata_icon_reports_change(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(patch_cia, "patch_img_extdata_icon", lambda _p: True)
    patch_cia._patch_extdata_icon(tmp_path / "img.bin")
    assert "New Love Plus+" in capsys.readouterr().out


def test_patch_extdata_icon_quiet_when_already_english(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(patch_cia, "patch_img_extdata_icon", lambda _p: False)
    patch_cia._patch_extdata_icon(tmp_path / "img.bin")
    assert capsys.readouterr().out == ""


def _extdata_icon(user: Path, *, ext_id: str = "00000F4E") -> Path:
    icon = (
        user / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32)
        / "extdata" / "00000000" / ext_id / "icon"
    )
    icon.parent.mkdir(parents=True)
    icon.write_bytes(bytes(_blank_smdh()))
    return icon


def test_find_extdata_icons_only_nlpp(tmp_path: Path) -> None:
    assert smdh.find_extdata_icons(tmp_path) == []
    ours = _extdata_icon(tmp_path)
    _extdata_icon(tmp_path / "other", ext_id="00000321")
    other_root = tmp_path / "sdmc" / "Nintendo 3DS" / ("0" * 32) / ("0" * 32)
    (other_root / "extdata" / "00000000" / "00000321").mkdir(parents=True)
    (other_root / "extdata" / "00000000" / "00000321" / "icon").write_bytes(b"x")
    assert smdh.find_extdata_icons(tmp_path) == [ours]


def test_patch_extdata_icon_file_keeps_region(tmp_path: Path) -> None:
    icon = _extdata_icon(tmp_path)
    assert smdh.patch_extdata_icon_file(icon) is True
    data = icon.read_bytes()
    assert smdh.smdh_short_title(data, 0) == smdh.SHORT_TITLE
    assert smdh.smdh_short_title(data, 1) == smdh.SHORT_TITLE
    assert smdh.smdh_region_lock(data) == smdh.REGION_JAPAN
    assert smdh.patch_extdata_icon_file(icon) is False


def test_patch_extdata_icon_tool(tmp_path: Path, monkeypatch, capsys) -> None:
    from conftest import TOOLS

    tool = load_module("patch_extdata_icon", TOOLS / "patch_extdata_icon.py")
    icon = _extdata_icon(tmp_path)
    img = tmp_path / "img.bin"

    # No img.bin: extdata still gets renamed, exit 1.
    assert tool.main(["--user-dir", str(tmp_path), "--img", str(img)]) == 1
    assert smdh.smdh_short_title(icon.read_bytes(), 0) == smdh.SHORT_TITLE

    img.write_bytes(b"\x00" * 16)
    calls = iter([True, False])
    monkeypatch.setattr(tool, "patch_img_extdata_icon", lambda p: next(calls))
    assert tool.main(["--user-dir", str(tmp_path), "--img", str(img)]) == 0
    assert tool.main(["--user-dir", str(tmp_path), "--img", str(img)]) == 0
    out = capsys.readouterr().out
    assert "-> 'New Love Plus+'" in out and "already English" in out

    def boom(p):
        raise ValueError("bad img")

    monkeypatch.setattr(tool, "patch_img_extdata_icon", boom)
    assert tool.main(["--user-dir", str(tmp_path), "--img", str(img), "--no-extdata"]) == 1
    assert "left as is: bad img" in capsys.readouterr().out
    assert tool.main(["--user-dir", str(tmp_path), "--no-img"]) == 0

    monkeypatch.setenv("NLPP_AZAHAR_USER_DIR", str(tmp_path))
    assert tool.main(["--no-extdata"]) == 1  # default mod img.bin missing
