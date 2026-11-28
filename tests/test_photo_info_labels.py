"""Anywhere Date photo info pickers: English, fits its box, shared kanji rows untouched."""

from __future__ import annotations

import struct
import sys

import pytest

from conftest import SRC, TOOLS

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
from nlpp_paths import find_vanilla_main_trb
from patch_password_serials import _sub_u16_off
from patch_photo_info_labels import (
    PHOTO_INFO_CAT,
    PHOTO_INFO_LABELS,
    PHOTO_INFO_SUB,
    apply_photo_info_labels,
    label_columns,
)
from patch_textresource import LOOKUP_PATH, dump_entries, load_lookup, parse_chunks

VANILLA = find_vanilla_main_trb()


def test_labels_are_ascii_and_fit_their_box():
    assert len(PHOTO_INFO_LABELS) == 78
    for slot, label in enumerate(PHOTO_INFO_LABELS):
        assert label.isascii() and label.strip() == label, (slot, label)
        assert 0 < len(label) <= label_columns(slot), (slot, label)


def _slot_stri(indx: bytes, slot: int) -> int:
    u16, _count = _sub_u16_off(indx, PHOTO_INFO_CAT, PHOTO_INFO_SUB)
    return struct.unpack_from("<H", indx, u16 + slot * 2)[0]


@pytest.mark.local_data
@pytest.mark.skipif(VANILLA is None, reason="vanilla TRB not available")
def test_photo_info_slots_retarget_and_shared_kanji_stay():
    lookup = load_lookup(LOOKUP_PATH)
    vanilla = VANILLA.read_bytes()
    before = dump_entries(vanilla, lookup)
    vanilla_indx = parse_chunks(vanilla)["INDX"]
    # The Time / Wx. slots the screenshot showed in Japanese.
    assert before[_slot_stri(vanilla_indx, 6)]["text"] == "昼"
    assert before[_slot_stri(vanilla_indx, 13)]["text"] == "雨"

    patched, logs = apply_photo_info_labels(vanilla)
    entries = dump_entries(patched, lookup)
    indx = parse_chunks(patched)["INDX"]
    for slot, label in enumerate(PHOTO_INFO_LABELS):
        old = _slot_stri(vanilla_indx, slot)
        idx = _slot_stri(indx, slot)
        assert idx != old
        assert entries[idx] == {**entries[idx], "text": label, "flag": 1}
        # Shared rows (昼 is a name-input kanji candidate) keep their text.
        assert entries[old]["text"] == before[old]["text"]
    assert len(logs) == len(PHOTO_INFO_LABELS)

    again, logs2 = apply_photo_info_labels(patched)
    assert again == patched
    assert all("already" in line for line in logs2)


def test_name_kanji_rebuild_hooks_photo_info_labels():
    text = (TOOLS / "deploy_name_kanji_trb.py").read_text(encoding="utf-8")
    assert "apply_photo_info_labels(rebuilt)" in text


def _synthetic_trb(text: str = "昼", *, slots: int = len(PHOTO_INFO_LABELS)) -> bytes:
    """One shared STRI row; pack 0xC001 has ``slots`` slots all pointing at it."""
    from patch_password_serials import _pack_trb

    raw = text.encode("utf-8")
    stri = struct.pack("<IHH", 0, len(raw), 1)
    strb = raw + b"\x00"
    cat_off = 0x400
    sub0 = cat_off + 12
    sub1 = sub0 + 4
    indx = bytearray(sub1 + 4 + slots * 2)
    struct.pack_into("<I", indx, PHOTO_INFO_CAT * 4, cat_off)
    struct.pack_into("<III", indx, cat_off, 2, sub0 - cat_off, sub1 - cat_off)
    struct.pack_into("<I", indx, sub1, slots)
    chunks = {
        "STRI": stri,
        "STRB": strb,
        "INDX": bytes(indx),
        "_order": ["STRI", "STRB", "INDX"],
    }
    return _pack_trb(chunks)


@pytest.mark.parametrize("text", ["昼", "X", "XX", "XXX"])
def test_apply_retargets_every_slot_on_synthetic_trb(text):
    data = _synthetic_trb(text)
    patched, logs = apply_photo_info_labels(data)
    chunks = parse_chunks(patched)
    assert len(chunks["STRB"]) % 4 == 0
    assert chunks["STRB"].startswith(text.encode("utf-8") + b"\x00")
    for slot, label in enumerate(PHOTO_INFO_LABELS):
        idx = _slot_stri(chunks["INDX"], slot)
        assert idx == slot + 1
        off, length, flag = struct.unpack_from("<IHH", chunks["STRI"], idx * 8)
        assert flag == 1 and chunks["STRB"][off : off + length].decode("ascii") == label
        assert chunks["STRB"][off + length] == 0
        assert logs[slot] == f"c001[{slot}] -> {label} stri={idx}"
    # Shared row 0 keeps its text.
    off, length, _flag = struct.unpack_from("<IHH", chunks["STRI"], 0)
    assert chunks["STRB"][off : off + length].decode("utf-8") == text

    again, logs2 = apply_photo_info_labels(patched)
    assert again == patched
    assert logs2 == [
        f"c001[{s}] already {lab}" for s, lab in enumerate(PHOTO_INFO_LABELS)
    ]


def test_apply_pad_branches_both_taken():
    pads = {
        len(parse_chunks(apply_photo_info_labels(_synthetic_trb(t))[0])["STRB"])
        - len(parse_chunks(_synthetic_trb(t))["STRB"])
        - sum(len(lab) + 1 for lab in PHOTO_INFO_LABELS)
        for t in ("X", "XX", "XXX", "XXXX")
    }
    assert 0 in pads and len(pads) > 1


def test_apply_rejects_wrong_slot_count():
    with pytest.raises(ValueError, match="slots 77 != 78"):
        apply_photo_info_labels(_synthetic_trb(slots=77))
