#!/usr/bin/env python3
"""Anywhere Date photo info pickers in short English (Ssn./Time/Wx./Mood/Loc./Sit.).

Main Menu > Anywhere Date > View Photo > Edit > i reads every picker value
from TRB pack 0xC001 (INDX cat 0xC0 sub 1, 78 slots). Several slots point at
shared single-kanji STRI rows (朝 昼 夕 夜 雨 雪 雷 船). deploy_name_kanji_trb
leaves those Japanese on purpose because they double as name-input kanji
candidates, so the Time and Wx. boxes showed 昼 / 雨. Other slots carried
English too long for their box (``Early morning`` clipped to ``rly mornin``).

Box widths, measured on an Azahar capture (font ~9.7 px per ASCII column):
Ssn./Time/Wx./Mood boxes are ~96 px, so labels hold to SMALL_COLUMNS;
Loc./Sit. boxes (purpose, scene, restaurant, transport) are ~163 px, so
WIDE_COLUMNS. Labels are centered, and overflow clips on both sides.

Append one ASCII row per slot and retarget only these INDX slots, so the
shared STRI rows keep their text everywhere else. This table, not
translations.json, owns the English on this screen.
"""
from __future__ import annotations

import struct

from patch_password_serials import _pack_trb, _slot_text, _strb_used, _sub_u16_off

PHOTO_INFO_CAT = 0xC0
PHOTO_INFO_SUB = 1
SMALL_COLUMNS = 9
WIDE_COLUMNS = 15
# Slots 0..WIDE_FIRST_SLOT-1 draw in the small boxes; the rest in Loc./Sit.
WIDE_FIRST_SLOT = 35

# Index = INDX slot. Comment = vanilla Japanese.
PHOTO_INFO_LABELS: tuple[str, ...] = (
    # Ssn.
    "Spring",  # 春
    "Summer",  # 夏
    "Autumn",  # 秋
    "Winter",  # 冬
    # Time
    "Early AM",  # 早朝
    "Morning",  # 朝
    "Daytime",  # 昼
    "Evening",  # 夕
    "Night",  # 夜
    "Midnight",  # 夜中
    "Wee hours",  # 深夜
    # Wx.
    "Sunny",  # 晴れ
    "Cloudy",  # 曇り
    "Rain",  # 雨
    "Snow",  # 雪
    "Windy",  # 強風
    "Thunder",  # 雷
    # Mood
    "Fun",  # たのしい
    "At ease",  # 安心
    "Happy",  # 幸福
    "Relaxed",  # リラックス
    "Close",  # 親近感
    "Hopeful",  # 期待
    "Excited",  # 興奮
    "Curious",  # 好奇心
    "Calm",  # 冷静
    "Wondrous",  # 不思議
    "Nervous",  # 緊張
    "Amusing",  # 面白い
    "Pleased",  # 快感
    "Superior",  # 優越感
    "Anxious",  # 不安
    "Shocked",  # 驚愕
    "Scared",  # 恐怖
    "Hungry",  # 空腹
    # Purpose
    "Not set",  # 未設定
    "Meal",  # 食事
    "Shopping",  # ショッピング
    "Sightseeing",  # 観光
    "Strolling",  # 散策
    "Walking",  # 散歩
    "Attraction",  # アトラクション
    # Scene
    "Not set",  # 未設定
    "View/City",  # 風景／街中
    "View/Seaside",  # 風景／海辺
    "View/Waterside",  # 風景／水辺
    "View/Nature",  # 風景／自然
    "Dark/Outdoor",  # 暗い／屋外
    "Dark/Indoor",  # 暗い／屋内
    "Bright/Outdoor",  # 明るい／屋外
    "Bright/Indoor",  # 明るい／屋内
    "Narrow/Outdoor",  # 狭い／屋外
    "Narrow/Indoor",  # 狭い／屋内
    "Wide/Outdoor",  # 広い／屋外
    "Wide/Indoor",  # 広い／屋内
    # Restaurant
    "Eatery",  # お食事処
    "Sushi Bar",  # 寿司屋
    "Restaurant 1",  # レストラン１
    "Restaurant 2",  # レストラン２
    "Italian",  # イタリアン
    "Chinese",  # 中華料理屋
    "Curry Shop",  # カレー屋
    "Ramen Shop",  # ラーメン屋
    "Yakiniku",  # 焼肉屋
    "Sweets Shop",  # 和食甘味屋
    "Cake Shop",  # ケーキ屋
    "Burger Shop",  # ハンバーガー
    "Coffee Shop",  # 珈琲ショップ
    "Cafe",  # 喫茶店
    "Cafeteria",  # 学食
    "Beach Hut",  # 海の家
    # Transport
    "Local Train",  # 電車だけ
    "Express",  # 特急電車
    "Bus",  # バス
    "Taxi",  # タクシー
    "Bicycle",  # 自転車
    "Boat",  # 船
    "Jumbo Jet",  # ジャンボジェット
)


def label_columns(slot: int) -> int:
    return SMALL_COLUMNS if slot < WIDE_FIRST_SLOT else WIDE_COLUMNS


def apply_photo_info_labels(data: bytes) -> tuple[bytes, list[str]]:
    """Append one ASCII label per photo-info slot and retarget those slots."""
    from patch_textresource import iter_entries, parse_chunks

    chunks = parse_chunks(data)
    stri = bytearray(chunks["STRI"])
    strb = bytearray(chunks["STRB"])
    indx = bytearray(chunks["INDX"])
    logs: list[str] = []
    n_entries = sum(1 for _ in iter_entries(stri))
    strb = strb[: _strb_used(stri, strb)]
    changed = False

    u16_off, slot_count = _sub_u16_off(indx, PHOTO_INFO_CAT, PHOTO_INFO_SUB)
    if slot_count != len(PHOTO_INFO_LABELS):
        raise ValueError(
            f"pack {PHOTO_INFO_CAT:02x}{PHOTO_INFO_SUB:02x} slots {slot_count}"
            f" != {len(PHOTO_INFO_LABELS)}"
        )
    for slot, label in enumerate(PHOTO_INFO_LABELS):
        cur_idx = struct.unpack_from("<H", indx, u16_off + slot * 2)[0]
        flag, text = _slot_text(stri, strb, cur_idx)
        tag = f"{PHOTO_INFO_CAT:02x}{PHOTO_INFO_SUB:02x}[{slot}]"
        if flag == 1 and text == label:
            logs.append(f"{tag} already {label}")
            continue
        payload = label.encode("ascii")
        stri += struct.pack("<IHH", len(strb), len(payload), 1)
        strb += payload + b"\x00"
        struct.pack_into("<H", indx, u16_off + slot * 2, n_entries)
        logs.append(f"{tag} -> {label} stri={n_entries}")
        n_entries += 1
        changed = True

    if not changed:
        return data, logs

    pad = (4 - (len(strb) % 4)) % 4
    if pad:
        strb += b"\xc9" * pad
    chunks["STRI"] = bytes(stri)
    chunks["STRB"] = bytes(strb)
    chunks["INDX"] = bytes(indx)
    return _pack_trb(chunks), logs
