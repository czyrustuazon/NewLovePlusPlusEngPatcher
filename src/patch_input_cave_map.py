"""Name-input codecave placement (must be inside .text RX pages).

NLPP ExeFS CodeSetInfo (exheader):

  .text  VA 0x00100000 .. 0x00790000  (file 0x00000000 .. 0x00690000)  RX
  .ro    VA 0x00790000 .. 0x00889000  (file 0x00690000 .. 0x00789000)  R, no-X
  .data  VA 0x00889000 .. 0x008C0000                                RW

Azahar maps the whole decompressed code.bin executable, so caves in .rodata
work in emulator. On a real 3DS those same addresses prefetch-abort
(Permission-Page) — Luma dump PC 0x007E6A78 = old shared pad 0x006E6A38+0x40.

Use the last .text page's unused tail (after Text.size 0x0068F7FC, still RX).
"""
from __future__ import annotations

# File offsets (Ghidra base 0). VA = file + 0x100000.
TEXT_PAGE_END = 0x00690000
TEXT_SIZE = 0x0068F7FC

# 2 KiB zero pad at the end of the last RX page.
# Dead tail of FUN_002573ac (file 0x002573AC, 0xB0 bytes). The strcat patch
# branches away at the first instruction; the chunk-walk guard uses the rest.
ADDR_CHUNK_WALK_CAVE = 0x002573B0
ADDR_CHUNK_WALK_LIMIT = 0x0025745C

ADDR_SHARED_PAD = 0x0068F800
ADDR_ROMAJI_CAVE = 0x0068F900
# Communication Settings header DrawText. Last 44 bytes of the RX page,
# after the romaji / strcat / call-romaji caves.
ADDR_COMMU_HEADER_CAVE = 0x0068FFD4
COMMU_HEADER_CAVE_LEN = TEXT_PAGE_END - ADDR_COMMU_HEADER_CAVE
# My Camera Restore Default softkey (mirrors Back onto slot 3). Free run
# 0x68FF50..0x68FFCC after the chunk-walk caves, before ADDR_FILLCAND_TAIL.
ADDR_CAMERA_DEFAULTS_CAVE = 0x0068FF50
CAMERA_DEFAULTS_CAVE_LEN = 0x0068FFCC - ADDR_CAMERA_DEFAULTS_CAVE
# Talk-window English break. strcat-raw owns 0x68FDB4..0x68FEE4; the row
# check owns 0x68FDA8..0x68FDB4. This is the zero run before the camera cave.
ADDR_DIALOG_BREAK_CAVE = 0x0068FEE4
# Null checks from the chunk-walk guard that used to sit on float constants:
# menu pane 0x0C, row clear gate 0x08, zero-fill 0x10. 0x68FF40..0x68FF50 is free.
ADDR_NULL_CHECK_CAVES = 0x0068FF1C
NULL_CHECK_CAVES_LEN = 0x24
DIALOG_BREAK_CAVE_LIMIT = ADDR_NULL_CHECK_CAVES
# TalkWindow delay cap (min vs table). Cand nullguard starts at +0x40.
# +0x28 attach-null (lyt); +0xA0 FindPaneByName null vtable (was candmode_reset).
ADDR_TALK_CAP_CAVE = ADDR_SHARED_PAD
TALK_CAP_CAVE_LEN = 0x28

# Historical pads in .rodata — never execute from these on hardware.
OLD_RODATA_SHARED_PAD = 0x006E6A38
OLD_RODATA_ROMAJI_CAVE = 0x006FBB08
# SpotPass NsData body (data only). Same pad as OLD_RODATA_ROMAJI_CAVE.
ADDR_SPOTPASS_PAYLOAD = OLD_RODATA_ROMAJI_CAVE
SPOTPASS_PAYLOAD_MAX = 0x1001
# Profile confirm birthday names. Data only, in the unused tail of that pad
# (the payload itself is 0x914 bytes). Never execute from here.
ADDR_BIRTHDAY_MONTHS = ADDR_SPOTPASS_PAYLOAD + 0x914
BIRTHDAY_MONTH_STRIDE = 12
BIRTHDAY_MONTH_COUNT = 12
