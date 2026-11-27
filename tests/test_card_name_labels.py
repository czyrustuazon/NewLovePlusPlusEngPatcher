"""Card field-row Vis_ flags go back to vanilla (hidden), safely twice.

Forcing them visible drew page 2 of Edit Display (Back Side) over page 1
and crashed on every ON/OFF tap.
"""

from __future__ import annotations

import struct

import pytest

from conftest import TOOLS, load_module

card = load_module("deploy_card_name_labels_en", TOOLS / "deploy_card_name_labels_en.py")


def _pane(name: str, flag: int) -> bytes:
    body = bytearray(64)
    body[0:4] = b"pan1"
    struct.pack_into("<I", body, 4, 64)
    body[8] = flag
    raw = name.encode("ascii")
    body[12 : 12 + len(raw)] = raw
    return bytes(body)


def _clyt(flags: dict[str, int]) -> bytes:
    chunks = [_pane(name, flags[name]) for name in sorted(card.HIDE_PANES)]
    payload = b"".join(chunks)
    header = struct.pack("<4sHHIII", b"CLYT", 0xFEFF, 20, 0, 20 + len(payload), len(chunks))
    return header + payload


def _visible_names(layout: bytes) -> set[str]:
    data = layout
    _magic, _bom, header_size, _rev, _file_size, section_count = struct.unpack_from(
        "<4sHHIII", data, 0
    )
    off = header_size
    shown = set()
    for _ in range(section_count):
        size = struct.unpack_from("<I", data, off + 4)[0]
        name = bytes(data[off + 12 : off + 36]).split(b"\x00", 1)[0].decode("ascii")
        if data[off + 8] & 1:
            shown.add(name)
        off += size
    return shown


def test_hide_field_row_clears_forced_visible_panes():
    """A bake carrying the old forced-visible flip goes back to vanilla."""
    layout = _clyt({name: 0x03 for name in card.HIDE_PANES})
    out = card.hide_field_row(layout)
    assert len(out) == len(layout)
    assert _visible_names(out) == set()
    # Other flag bits are left alone.
    assert out == _clyt({name: 0x02 for name in card.HIDE_PANES})


def test_hide_field_row_is_idempotent_on_vanilla():
    layout = _clyt({name: 0 for name in card.HIDE_PANES})
    out = card.hide_field_row(layout)
    assert out == layout
    assert card.hide_field_row(out) == layout


def test_hide_field_row_still_errors_when_a_pane_is_absent():
    names = [name for name in sorted(card.HIDE_PANES) if name != "Vis_White_Base"]
    chunks = [_pane(name, 1) for name in names]
    payload = b"".join(chunks)
    header = struct.pack("<4sHHIII", b"CLYT", 0xFEFF, 20, 0, 20 + len(payload), len(chunks))
    with pytest.raises(RuntimeError, match="Vis_White_Base"):
        card.hide_field_row(header + payload)


def test_rows_ship_zhoumaru_masters_matching_the_set():
    """txt01 / txt06 use the same Zhoumaru face as the other seven rows."""
    for stem in ("B_Card04_txt01", "B_Card04_txt06"):
        im = card.zhoumaru_master(stem, (128, 28))
        assert im is not None, stem
        assert im.getchannel("A").getbbox()
    assert card.zhoumaru_master("B_Card04_txt01", (64, 16)) is None
    assert card.zhoumaru_master("NoSuchStem", (128, 28)) is None


def test_fit_toggle_keeps_each_word_inside_its_pill_half():
    import numpy as np

    master = card.zhoumaru_master("Bc_04_b_btn1_lite", (126, 44))
    assert master is not None
    out = card.fit_toggle(master)
    assert out.size == (126, 44)
    alpha = np.array(out.getchannel("A"))
    cols = np.where((alpha > 24).any(axis=0))[0]
    left = cols[cols < 58]
    right = cols[cols >= 58]
    (lc, lw), (rc, rw) = card.TOGGLE_CELLS
    assert left.min() >= lc - lw / 2 - 1 and left.max() <= lc + lw / 2 + 1
    assert right.min() >= rc - rw / 2 - 1 and right.max() <= rc + rw / 2 + 1


def test_fit_toggle_rejects_empty_master():
    from PIL import Image

    with pytest.raises(RuntimeError, match="no glyphs"):
        card.fit_toggle(Image.new("RGBA", (126, 44), (0, 0, 0, 0)))
