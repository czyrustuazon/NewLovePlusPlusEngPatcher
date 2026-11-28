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
