"""Dump NLPP model packages: inventory, skeleton, mesh stats.

Read-only. Does not rewrite img.bin.

  python tools/dump_nlpp_model.py inventory
  python tools/dump_nlpp_model.py dump 244
  python tools/dump_nlpp_model.py dump m_face
  python tools/dump_nlpp_model.py bones m_face
  python tools/dump_nlpp_model.py mot m_00010_40
  python tools/dump_nlpp_model.py manm m_head_01
  python tools/dump_nlpp_model.py fsp cloth
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nlpp_model import (
    ImgBin,
    ModelError,
    find_entry,
    iter_model_packages,
    load_model_package,
    parse_fsp,
    parse_manm,
    parse_mot,
)
from nlpp_paths import require_vanilla_img


def _img(path: str | None) -> ImgBin:
    img = Path(path) if path else require_vanilla_img()
    return ImgBin(img)


def _resolve(img: ImgBin, token: str) -> int:
    if token.isdigit():
        return int(token)
    want = token if token.endswith(".mdl") else f"{token}.mdl"
    hits = [index for index, name, _pack in iter_model_packages(img) if name == want]
    if not hits:
        raise SystemExit(f"no model named {want}")
    if len(hits) > 1:
        raise SystemExit(f"{want} appears in packages {hits}")
    return hits[0]


def cmd_inventory(img: ImgBin) -> int:
    buckets: Counter[str] = Counter()
    rows = []
    for index, name, pack in iter_model_packages(img):
        stem = name[:-4] if name.endswith(".mdl") else name
        if stem.startswith("m_"):
            bucket = "manaka"
        elif stem.startswith("n_"):
            bucket = "nene"
        elif stem.startswith("r_"):
            bucket = "rinko"
        elif stem.startswith("map_"):
            bucket = "map"
        elif stem.startswith("sd_"):
            bucket = "sd"
        else:
            bucket = "other"
        buckets[bucket] += 1
        bone = next((e for e in pack.entries if e.typ == b"BONE"), None)
        smes = next((e for e in pack.entries if e.typ == b"SMES"), None)
        rows.append(
            {
                "pkg": index,
                "mdl": name,
                "bucket": bucket,
                "bones": bone.dec_len if bone else 0,
                "smes": smes.dec_len if smes else 0,
                "mot": sum(1 for e in pack.entries if e.typ == b"MOT "),
            }
        )
    print(f"model packages: {len(rows)}")
    for key, count in buckets.most_common():
        print(f"  {key:8} {count}")
    print("pkg   bucket   bones   smes     mot  mdl")
    for row in rows:
        print(
            f"{row['pkg']:4d}  {row['bucket']:7}  {row['bones']:5d}  {row['smes']:7d}  {row['mot']:3d}  {row['mdl']}"
        )
    return 0


def _print_tree(model) -> None:
    skel = model.skeleton
    if skel is None:
        print("no skeleton")
        return
    kids = skel.children()
    print(f"bones {len(skel.bones)}  ids {min(skel.ids)}..{max(skel.ids)}")

    def walk(index: int, depth: int) -> None:
        bone = skel.bones[index]
        tx, ty, tz = bone.translation
        rx, ry, rz = bone.rotation
        pad = "  " * depth
        print(
            f"{pad}{bone.index:3d} id={bone.bone_id:<4d} parent={bone.parent:3d}  "
            f"T=({tx:8.3f},{ty:8.3f},{tz:8.3f})  "
            f"R=({rx:7.3f},{ry:7.3f},{rz:7.3f})"
        )
        for child in kids[index]:
            walk(child, depth + 1)

    roots = [bone.index for bone in skel.bones if bone.parent < 0]
    for root in roots:
        walk(root, 0)


def cmd_dump(img: ImgBin, token: str, as_json: bool) -> int:
    model = load_model_package(img, _resolve(img, token))
    if as_json:
        payload = {
            "pkg": model.index,
            "name": model.name,
            "descriptor": model.descriptor,
            "yaml": model.yaml,
            "bones": [
                {
                    "index": b.index,
                    "id": b.bone_id,
                    "parent": b.parent,
                    "translation": b.translation,
                    "rotation": b.rotation,
                    "scale": b.scale,
                }
                for b in (model.skeleton.bones if model.skeleton else [])
            ],
            "meshes": [
                {
                    "index": mesh.index,
                    "vertices": mesh.vertex_count,
                    "triangles": mesh.triangle_count,
                    "material": mesh.material_index,
                    "draws": len(mesh.draws),
                    "bound_center": mesh.bound_center,
                    "bound_radius": mesh.bound_radius,
                }
                for mesh in (model.smes.meshes if model.smes else [])
            ],
            "materials": [
                {"index": m.index, "chunks": m.chunks, "textures": m.textures, "alpha_test": m.alpha_test}
                for m in model.materials
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    print(f"pkg {model.index}  {model.name}")
    print("MDL", model.descriptor)
    if model.yaml:
        print("YAML", ", ".join(model.yaml))
    _print_tree(model)
    if model.smes:
        print(
            f"SMES meshes {len(model.smes.meshes)}  "
            f"bone-id table {len(model.smes.bone_ids)}  stride {model.smes.stride}"
        )
        for mesh in model.smes.meshes:
            palettes = sorted({node for draw in mesh.draws for node in draw.nodes})
            print(
                f"  mesh {mesh.index}: verts {mesh.vertex_count}  tris {mesh.triangle_count}  "
                f"draws {len(mesh.draws)}  mat {mesh.material_index}  "
                f"palette {palettes[:12]}{'...' if len(palettes) > 12 else ''}"
            )
    if model.materials:
        print(f"SMAT materials {len(model.materials)}")
        for mat in model.materials:
            print(f"  mat {mat.index}: tex {mat.textures}  chunks {mat.chunks}  alpha {mat.alpha_test}")
    return 0


def cmd_mot(img: ImgBin, name: str) -> int:
    stem = name if name.endswith(".mot") else f"{name}.mot"
    index, pack, entry = find_entry(img, b"MOT ", stem)
    motion = parse_mot(pack.data(entry))
    print(f"pkg {index}  {entry.name}  tracks {len(motion.tracks)}  duration {motion.duration}")
    for track in motion.tracks:
        ch = ",".join(f"{comp}{axis}" for comp, axis in track.channels)
        first = track.keys[0].values if track.keys else []
        shown = " ".join(f"{v:.3f}" for v in first)
        print(f"  id {track.bone_id:<4d} mask {track.mask:#05x}  {ch}  keys {len(track.keys)}  t0 [{shown}]")
    return 0


def cmd_manm(img: ImgBin, name: str) -> int:
    stem = name if name.endswith(".manm") else f"{name}.manm"
    index, pack, entry = find_entry(img, b"MANM", stem)
    manm = parse_manm(pack.data(entry))
    print(f"pkg {index}  {entry.name}  tracks {len(manm.tracks)}  keys {len(manm.keys)}")
    for track in manm.tracks:
        print(f"  id {track.track_id}  channels {track.channels}")
    for i, key in enumerate(manm.keys):
        print(f"  key {i}: t={key.time:.3f}  v={key.value:.4f}  tan=({key.tangent_in:.4f},{key.tangent_out:.4f})")
    return 0


def cmd_fsp(img: ImgBin, name: str) -> int:
    pack = img.package(87)
    entries = [e for e in pack.entries if e.typ == b"FSP "]
    if name:
        entries = [e for e in entries if name in e.name]
        if not entries:
            raise SystemExit(f"no FSP matching {name}")
    for entry in entries:
        table = parse_fsp(entry.name, pack.data(entry))
        print(f"{table.name}  {table.kind}  header {table.header}  records {len(table.records)}")
        for rec in table.records[:8]:
            print(f"  {rec}")
        if len(table.records) > 8:
            print(f"  ... {len(table.records) - 8} more")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--img", help="img.bin path (default: vanilla dump / cache)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("inventory", help="list every MDL package")
    dump = sub.add_parser("dump", help="dump one model package")
    dump.add_argument("model", help="package index or mdl stem, e.g. 244 or m_face")
    dump.add_argument("--json", action="store_true")
    bones = sub.add_parser("bones", help="print the skeleton tree")
    bones.add_argument("model")
    mot = sub.add_parser("mot", help="dump one MOT clip")
    mot.add_argument("name", help="clip name, e.g. m_00010_40")
    manm = sub.add_parser("manm", help="dump one MANM curve file")
    manm.add_argument("name", help="e.g. m_head_01")
    fsp = sub.add_parser("fsp", help="dump fashion FSP tables from pkg 87")
    fsp.add_argument("name", nargs="?", default="", help="optional table stem")
    args = parser.parse_args(argv)
    try:
        img = _img(args.img)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 2
    try:
        if args.cmd == "inventory":
            return cmd_inventory(img)
        if args.cmd == "bones":
            model = load_model_package(img, _resolve(img, args.model))
            print(f"pkg {model.index}  {model.name}")
            _print_tree(model)
            return 0
        if args.cmd == "mot":
            return cmd_mot(img, args.name)
        if args.cmd == "manm":
            return cmd_manm(img, args.name)
        if args.cmd == "fsp":
            return cmd_fsp(img, args.name)
        return cmd_dump(img, args.model, args.json)
    except (ModelError, KeyError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
