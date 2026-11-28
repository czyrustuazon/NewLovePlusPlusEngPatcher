#!/usr/bin/env python3
"""EN Gallery Common labels — pkg 5153.

Girl-select list chrome:
  Gallery_txt01 — Preview (ETC1A4)
  Gallery_txt02 — Slideshow (ETC1A4)
  Gallery_txt03 — All (ETC1A4)
  Gallery_txt04/05/06 — heroine names on save/card rows (RGBA4444)
  Gallery_txt08 — Playback Speed (ETC1A4; Gallery Options)
  Gallery_txt09 — Called As: (ETC1A4; Gallery Options 呼ばれ方 — same copy as Profile)
  Gal_girl_select{M,N,R} — Dream Gallery girl buttons (RGBA4444)
  Com_btn_rk01_b{,ON} — Lock (施錠) top-right button on the Trip Memory
      Gallery date list (RGBA4444 36×36)
  Com_btn_rk02_b{,ON} — Unlock (解除), same slot
  Gal_Kakudai01 / Gal_Kakudai03 — Zoom In (拡大) / Zoom Out (縮小) softkeys on
      the Special Gallery picture view (RGBA4444 40×40)

Gallery_txt07 is already Latin BGM in vanilla. Zhoumaru's 32×16 dump says
Fitness (Status pack mis-paint) — leave the slot alone.
"""
from __future__ import annotations

import os
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "nlpp-tools"))

from bclimutil import parse_bclim, png_to_bclim_same_size  # noqa: E402
from darcutil import DarcArchive  # noqa: E402
from img import ARC, FileWindow, Image as ImgBin, Package  # noqa: E402
from pack_images import PackError, splice_packages_into_img  # noqa: E402

from deploy_common import (  # noqa: E402
    UI_FONT,
    find_ui_png,
    maybe_backup_img,
    iter_deploy_targets,
    resolve_img_paths,
)

MOD_IMG, VANILLA = resolve_img_paths()

OUT = ROOT / "out" / "gallery_common_en"
FONT = UI_FONT
PKG = 5153
FOLDERS = ("Gallery_Common.check", "Gallery_Common")
# Prefer Zhoumaru paint when present (Called As / Playback Speed / Preview…).
ZHOUMARU_STEMS = frozenset(
    {
        "Gallery_txt01",
        "Gallery_txt02",
        "Gallery_txt03",
        "Gallery_txt04",
        "Gallery_txt05",
        "Gallery_txt06",
        "Gallery_txt08",
        "Gallery_txt09",
        "Gal_girl_selectM",
        "Gal_girl_selectR",
        "Gal_girl_selectN",
        "Com_btn_rk01_b",
        "Com_btn_rk01_bON",
        "Com_btn_rk02_b",
        "Com_btn_rk02_bON",
        # Nested Gallery_Common/timg revision ("Zoom In" / "Zoom Out"), which
        # find_ui_png ranks first; the top-level copy says only In / Out.
        "Gal_Kakudai01",
        "Gal_Kakudai03",
    }
)

# Zhoumaru ships two revisions of the lock toggle. find_ui_png ranks the
# nested Gallery_Common/timg copy first, and that one reads "Locked" (a
# state). ロック is the action, and the NCommonIcon twin @ 5238 says "Lock",
# so pin these to the top-level timg masters.
PINNED_MASTERS = {
    stem: ROOT / "assets" / "images" / "Gallery_Common.check" / "timg" / f"{stem}.png"
    for stem in (
        "Com_btn_rk01_b",
        "Com_btn_rk01_bON",
        "Com_btn_rk02_b",
        "Com_btn_rk02_bON",
    )
}

LABELS = [
    ("timg/Gallery_txt01.bclim", "Preview"),
    ("timg/Gallery_txt02.bclim", "Slideshow"),
    ("timg/Gallery_txt03.bclim", "All"),
    # Girl-select / card list name plates (120×18)
    ("timg/Gallery_txt04.bclim", "Takane Manaka"),
    ("timg/Gallery_txt05.bclim", "Kobayakawa Rinko"),
    ("timg/Gallery_txt06.bclim", "Anegasaki Nene"),
    # Gallery Options strips (再生スピード / 呼ばれ方) — Profile uses Called As:
    ("timg/Gallery_txt08.bclim", "Playback Speed"),
    ("timg/Gallery_txt09.bclim", "Called As:"),
    # Dream Gallery girl buttons (108×16; M/N/R = Manaka/Nene/Rinko)
    ("timg/Gal_girl_selectM.bclim", "Takane Manaka"),
    ("timg/Gal_girl_selectR.bclim", "Kobayakawa Rinko"),
    ("timg/Gal_girl_selectN.bclim", "Anegasaki Nene"),
    # Trip Memory Gallery lock toggle (top right, 36×36 buttons). Zhoumaru
    # paint only — the render fallback cannot draw the button chrome.
    ("timg/Com_btn_rk01_b.bclim", "Lock"),
    ("timg/Com_btn_rk01_bON.bclim", "Lock"),
    ("timg/Com_btn_rk02_b.bclim", "Unlock"),
    ("timg/Com_btn_rk02_bON.bclim", "Unlock"),
    # Special Gallery zoom softkeys (40×40 buttons; Zhoumaru paint only).
    ("timg/Gal_Kakudai01.bclim", "Zoom In"),
    ("timg/Gal_Kakudai03.bclim", "Zoom Out"),
]

VANILLA_CANDIDATES = [
    VANILLA,
    Path(r"C:\Users\Zepse\nlpp_work\romfs\img.bin"),
]


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), size=size)


def interfile_zero_gaps(data: bytes) -> list[tuple[int, int]]:
    darc = DarcArchive(data)
    spans = sorted((e.offset, e.offset + e.length) for e in darc.files)
    gaps: list[tuple[int, int]] = []
    for (_a0, a1), (b0, _b1) in zip(spans, spans[1:]):
        if b0 > a1:
            gaps.append((a1, b0))
    if spans and spans[-1][1] < len(data):
        gaps.append((spans[-1][1], len(data)))
    out: list[tuple[int, int]] = []
    for g0, g1 in gaps:
        chunk = data[g0:g1]
        if len(chunk) >= 4 and chunk == b"\x00" * len(chunk):
            out.append((g1 - g0, g0))
    out.sort(reverse=True)
    return out


def apply_gap_pad(data: bytes, n_bytes: int, pad_rng: bytes) -> bytes:
    runs = interfile_zero_gaps(data)
    t = bytearray(data)
    left = n_bytes
    off = 0
    for sz, po in runs:
        take = min(left, sz)
        t[po : po + take] = pad_rng[off : off + take]
        left -= take
        off += sz
        if left <= 0:
            break
    return bytes(t)


def compress_exact_empty_blocks(data: bytes, exact_len: int) -> bytes | None:
    adler = struct.pack(">I", zlib.adler32(data) & 0xFFFFFFFF)
    bodies: list[bytes] = []
    for level in range(10):
        co = zlib.compressobj(level, wbits=-15)
        bodies.append(co.compress(data) + co.flush(zlib.Z_SYNC_FLUSH))
    hdrs = (b"\x78\x9c", b"\x78\xda", b"\x78\x5e", b"\x78\x01")
    for body in bodies:
        for hdr in hdrs:
            remain = exact_len - len(hdr) - 4 - len(body)
            if remain < 5 or remain % 5 != 0:
                continue
            n_empty = remain // 5
            extras = b"\x00\x00\x00\xff\xff" * (n_empty - 1)
            final = b"\x01\x00\x00\xff\xff"
            out = hdr + body + extras + final + adler
            d = zlib.decompressobj()
            try:
                got = d.decompress(out)
            except zlib.error:
                continue
            if got == data and not d.unused_data and d.eof:
                return out
    return None


def compress_exact_with_gap_tune(data: bytes, exact_len: int) -> tuple[bytes, bytes]:
    runs = interfile_zero_gaps(data)
    cap = sum(sz for sz, _ in runs)
    pad_rng = os.urandom(max(1, cap))
    print(f"  gap capacity={cap}; tuning pad for exact zlib…", flush=True)
    step = max(1, cap // 400) if cap else 1
    for n in range(cap, -1, -step):
        cand = apply_gap_pad(data, n, pad_rng)
        slot = compress_exact_empty_blocks(cand, exact_len)
        if slot is not None:
            print(f"  hit at pad_bytes={n}", flush=True)
            return cand, slot
    for n in range(cap, -1, -1):
        cand = apply_gap_pad(data, n, pad_rng)
        slot = compress_exact_empty_blocks(cand, exact_len)
        if slot is not None:
            print(f"  hit at pad_bytes={n}", flush=True)
            return cand, slot
    raise SystemExit("could not build exact zlib stream with gap tune")


def render_label(w: int, h: int, text: str, fmt: int) -> Image.Image:
    """ETC1A4: white alpha strip. RGBA4444: dark-gray glyphs (name plates)."""
    if fmt == 0xB:
        for size in range(min(14, h + 2), 6, -1):
            scale = 2
            big = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
            dr = ImageDraw.Draw(big)
            f = font(size * scale)
            b = dr.textbbox((0, 0), text, font=f)
            tw, th = b[2] - b[0], b[3] - b[1]
            if tw > w * scale - 2:
                continue
            x = (w * scale - tw) // 2 - b[0]
            y = (h * scale - th) // 2 - b[1]
            dr.text((x, y), text, font=f, fill=(255, 255, 255, 255))
            return big.resize((w, h), Image.Resampling.BILINEAR)
        raise RuntimeError(f"cannot fit label {text!r} into {w}x{h}")

    # RGBA4444 name plates — match vanilla dark-gray-on-clear style.
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    for size in range(min(15, h + 1), 6, -1):
        f = font(size)
        b = dr.textbbox((0, 0), text, font=f)
        tw, th = b[2] - b[0], b[3] - b[1]
        if tw > w - 2:
            continue
        x = (w - tw) // 2 - b[0]
        y = (h - th) // 2 - b[1]
        dr.text((x, y), text, font=f, fill=(51, 51, 51, 220))
        return im
    raise RuntimeError(f"cannot fit name {text!r} into {w}x{h}")


def pick_vanilla() -> Path:
    for p in VANILLA_CANDIDATES:
        if p.is_file():
            return p
    raise SystemExit("no vanilla img.bin found")


def main() -> None:
    if not MOD_IMG.is_file():
        raise SystemExit(f"missing {MOD_IMG}")

    bak = maybe_backup_img(MOD_IMG, "gallery_common")

    vanilla = pick_vanilla()
    print("vanilla ARC source:", vanilla, flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    pkg_dir = OUT / "img_data"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "_fit"
    tmp.mkdir(parents=True, exist_ok=True)

    vraw = vanilla.read_bytes()
    vimg = ImgBin(str(vanilla))
    vimg.parse(False)

    res = vimg.entries[PKG]
    if res is None:
        raise SystemExit(f"pkg {PKG} missing")
    src_pkg = pkg_dir / f"{PKG:04d}"
    src_pkg.write_bytes(
        vraw[res.fw.base_offset : res.fw.base_offset + res.fw.len()]
    )

    pkg = Package(FileWindow(str(src_pkg)), 0)
    pkg.parse(False)
    arc_elem = next(e for e in pkg.entries if isinstance(e, ARC))
    cmp_len = arc_elem.fw.len()
    print(
        f"\n=== PKG {PKG} Gallery_Common labels dec={len(arc_elem.parsed())} "
        f"slot={cmp_len} ===",
        flush=True,
    )

    darc = DarcArchive(bytearray(arc_elem.parsed()))
    for path, en in LABELS:
        entry = darc.find(path) or darc.find(Path(path).name)
        if entry is None:
            raise SystemExit(f"missing {path}")
        raw = darc.extract_file(entry)
        _pix, w, h, fmt, _ft = parse_bclim(raw)
        if fmt not in (0xB, 8):
            raise SystemExit(f"{path} fmt {fmt:#x} unsupported")
        stem = Path(path).stem
        png = tmp / f"{stem}.png"
        orig = tmp / f"{stem}.bclim"
        orig.write_bytes(raw)
        if stem in PINNED_MASTERS:
            master = PINNED_MASTERS[stem]
        elif stem in ZHOUMARU_STEMS:
            master = find_ui_png(FOLDERS, stem, (w, h))
        else:
            master = None
        if master is not None:
            with Image.open(master) as im:
                rgba = im.convert("RGBA")
            if rgba.size != (w, h):
                rgba = rgba.resize((w, h), Image.Resampling.LANCZOS)
            src = master.name
        else:
            rgba = render_label(w, h, en, fmt)
            src = "render"
        rgba.save(png)
        new = png_to_bclim_same_size(png, orig)
        rgba.save(OUT / f"{stem}_en.png")
        darc.replace_same_size(entry, new)
        print(
            f"  OK {path} -> {en!r} ({w}x{h} fmt={fmt}; {src})",
            flush=True,
        )

    patched = bytes(darc.data)
    tuned, slot = compress_exact_with_gap_tune(patched, cmp_len)
    do = zlib.decompressobj()
    got = do.decompress(slot)
    if got != tuned or do.unused_data or not do.eof:
        raise SystemExit("exact zlib verify failed")
    print(f"  ARC exact zlib {len(slot)} unused_data=0", flush=True)

    blob = bytearray(src_pkg.read_bytes())
    entry_off = Package.ENTRY_SIZE
    _typ, dec_len, _do, _fl, is_cmp, slot_len, cmp_off = Package.parse_entry(
        bytes(blob[entry_off : entry_off + Package.ENTRY_SIZE])
    )
    if not is_cmp or slot_len != cmp_len or len(tuned) != dec_len:
        raise SystemExit("ARC entry mismatch")
    blob[cmp_off : cmp_off + cmp_len] = slot
    new_pkg = pkg_dir / f"new_{PKG:04d}"
    new_pkg.write_bytes(blob)

    pkg2 = Package(FileWindow(str(new_pkg)), 0)
    pkg2.parse(False)
    for a, b in zip(pkg.entries, pkg2.entries):
        if isinstance(a, ARC):
            if b.parsed() != tuned:
                raise SystemExit("ARC mismatch")
        elif a.parsed() != b.parsed():
            raise SystemExit(f"DMST changed {a.fn}")
    print("  DMST unchanged OK", flush=True)

    try:
        for _dest in iter_deploy_targets(MOD_IMG):
            splice_packages_into_img(_dest, pkg_dir, [PKG], _dest)
    except PackError as exc:
        raise SystemExit(f"splice failed: {exc}") from exc

    print("\ndeployed Gallery_Common EN pkg", PKG, "->", MOD_IMG, flush=True)
    print("Rollback:", bak, flush=True)
    print(
        "Note: installed CIA may still have vanilla 5153 — rebuild CIA or "
        "confirm LayeredFS overrides after a full Azahar quit.",
        flush=True,
    )


if __name__ == "__main__":
    main()
