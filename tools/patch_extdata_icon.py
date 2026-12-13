#!/usr/bin/env python3
"""English name for NLPP's Extra Data (System Settings > Data Management).

The CIA path already patches img.bin ICN 5376 (``patch_cia._patch_extdata_icon``).
A/B and combined LayeredFS deploys copy ``release/bake_img.bin`` directly, so
they call this instead. It also renames extra data the game already created in
an Azahar user dir, which would otherwise stay ``NEWラブプラス＋``.

  python tools/patch_extdata_icon.py                     # Azahar mod img + extdata
  python tools/patch_extdata_icon.py --img X.bin --no-extdata
  python tools/patch_extdata_icon.py --user-dir ab_test/azahar_instances/a/user
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nlpp_paths import azahar_mod_root, azahar_user_dir  # noqa: E402
from smdh_meta import (  # noqa: E402
    SHORT_TITLE,
    find_extdata_icons,
    patch_extdata_icon_file,
    patch_img_extdata_icon,
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--user-dir", type=Path, default=None,
                    help="Azahar user dir (default: NLPP_AZAHAR_USER_DIR or roaming)")
    ap.add_argument("--img", type=Path, default=None,
                    help="img.bin to patch (default: <user-dir>/load/mods/<title>/romfs/img.bin)")
    ap.add_argument("--no-img", action="store_true", help="leave img.bin alone")
    ap.add_argument("--no-extdata", action="store_true", help="leave existing extra data alone")
    args = ap.parse_args(argv)

    user = args.user_dir or azahar_user_dir()
    rc = 0
    if not args.no_img:
        img = args.img or (azahar_mod_root(user_dir=user) / "romfs" / "img.bin")
        if not img.is_file():
            print(f"[extdata] no img.bin at {img}")
            rc = 1
        else:
            try:
                changed = patch_img_extdata_icon(img)
            except (ValueError, OSError, struct.error) as exc:
                print(f"[extdata] img.bin ICN 5376 left as is: {exc}")
                rc = 1
            else:
                state = f"-> {SHORT_TITLE!r}" if changed else "already English"
                print(f"[extdata] {img} ICN 5376 {state}")
    if not args.no_extdata:
        for icon in find_extdata_icons(user):
            state = f"-> {SHORT_TITLE!r}" if patch_extdata_icon_file(icon) else "already English"
            print(f"[extdata] {icon} {state}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
