#!/usr/bin/env python3
"""Home "NEXT" banner reads ``09:00 PM ~ 11:59 PM`` (CmdJudge pkg 4182).

Vanilla row is ``PM09:00~PM11:59``. The plate ``Pts_AcIn2_1Plate_H01`` only
holds one time: code attaches the glyph parts at the ``Pic_ampm`` /
``Pic_num04..01`` / ``Pic_dot`` anchors. For a special event with a time
range, ``FUN_0024bdf0`` clones the six anchors 12px to the right for the end
time, then moves the originals and the ``~`` (``Pic_Time02``) 63px left. So
moving the anchors here fixes both times, and the one-time ``Plans:`` plate.

Glyph parts are full size at scale 1: digits 8px with no gap, AM/PM 20px,
which filled the plate edge to edge. They are drawn at 85%, with AM/PM after
the minutes and the same gap on both sides of ``~``.

  python tools/deploy_next_banner_time_en.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from deploy_clock_date_order_en import move_panes  # noqa: E402
from deploy_common import resolve_img_paths  # noqa: E402
from deploy_header_clock_ampm_en import deploy_layout  # noqa: E402

MOD_IMG, _VANILLA = resolve_img_paths()

PKG = 4182
LAYOUT = "blyt/Pts_AcIn2_1Plate_H01.bclyt"
SCALE_X_OFF = 0x3C  # scale.x / scale.y inside a pane section
SCALE_Y_OFF = 0x40
SCALE = 0.85

# pane -> (vanilla x, US x), anchor centers.
ANCHOR_X: dict[str, tuple[float, float]] = {
    "Pic_num04": (37.0, 19.0),
    "Pic_num03": (45.0, 26.5),
    "Pic_dot": (53.0, 33.0),
    "Pic_num02": (62.0, 39.5),
    "Pic_num01": (70.0, 47.0),
    "Pic_ampm": (21.0, 61.0),
}


def patch_layout(layout: bytes) -> tuple[bytes, int]:
    """Reorder and shrink the time anchors. Returns (layout, floats changed)."""
    layout, changed = move_panes(layout, ANCHOR_X)
    for offset in (SCALE_X_OFF, SCALE_Y_OFF):
        layout, n = move_panes(layout, {k: (1.0, SCALE) for k in ANCHOR_X}, offset=offset)
        changed += n
    return layout, changed


def main() -> None:
    deploy_layout(MOD_IMG, PKG, LAYOUT, patch_layout, "next_banner_time")
    print("deployed NEXT banner HH:MM AM/PM ->", MOD_IMG, flush=True)


if __name__ == "__main__":
    main()
