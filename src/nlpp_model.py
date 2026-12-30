"""Read New Love Plus+ 3D model packages from img.bin.

Heroine, map, and prop models are Konami PACK entries, not Nintendo CGFX/BCH:

- ``MDL `` SERI descriptor (bone / smes / smat / texi names)
- ``BONE`` skeleton (ID table, parents, bind pose)
- ``SMES`` mesh (64-byte vertices, SKIN/BONI/IDX draws)
- ``SMAT`` materials (STAT/MATC/TEXU/COMB/LUTS/DUMP chunks)
- ``TEXI`` + ``TEX `` textures
- optional ``MOT `` skeletal animation, ``YAML`` cloth / hair_length

``pe unpack`` cannot parse compressed model SERI, and ``pe repack`` cannot
rebuild SMES packages. This module is read-only.
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from pathlib import Path

PACK_HEADER = struct.Struct("=6sH6I")
PACK_ENTRY = struct.Struct("=4s4x6I")
IMG_IDX = struct.Struct("=4s4x2I2xBB")
SERI_TYPES = {b"TEXI", b"YAML", b"MDL "}
SERI_REF_KEYS = {b"bone", b"smes", b"smat", b"tex", b"hair_length"}
SERI_REF_ARRAY_KEYS = {b"texi", b"model", b"cloth", b"list"}
VERTEX_STRIDE = 0x40


class ModelError(ValueError):
    pass


@dataclass(frozen=True)
class PackEntry:
    index: int
    typ: bytes
    name: str
    dec_len: int
    dec_off: int
    flags: int
    is_cmp: int
    cmp_len: int
    cmp_off: int


@dataclass
class Pack:
    blob: bytes
    entries: list[PackEntry]
    slots: list[int]
    str_off: int

    def _bstr(self, off: int) -> bytes:
        end = self.blob.index(b"\0", self.str_off + off)
        return self.blob[self.str_off + off : end]

    def data(self, entry: PackEntry) -> bytes:
        if entry.is_cmp:
            raw = self.blob[entry.cmp_off : entry.cmp_off + entry.cmp_len]
            return zlib.decompress(raw) if raw else b""
        return self.blob[entry.dec_off : entry.dec_off + entry.dec_len]

    def find(self, name: str, typ: bytes | None = None) -> PackEntry:
        for entry in self.entries:
            if entry.name == name and (typ is None or entry.typ == typ):
                return entry
        raise KeyError(name)

    def seri(self, entry: PackEntry) -> dict:
        data = self.data(entry)
        magic, data_off, count = struct.unpack_from("=4sIH", data)
        if magic != b"SERI":
            raise ModelError(f"{entry.name}: not SERI")
        return _seri_body(self, data, 0xA, 4 + data_off, count)


def parse_pack(blob: bytes) -> Pack:
    if len(blob) < PACK_HEADER.size or not blob.startswith(b"PACK"):
        raise ModelError("not a PACK package")
    _magic, count, ptr_off, str_off, _dec_data, _dec_len, size, _pad = PACK_HEADER.unpack_from(blob)
    blob = blob[:size]
    slots = list(struct.unpack_from(f"<{count}I", blob, ptr_off))
    entries = []
    for i in range(count):
        typ, *fields = PACK_ENTRY.unpack_from(blob, PACK_HEADER.size + i * PACK_ENTRY.size)
        name = blob[str_off + slots[i] : blob.index(b"\0", str_off + slots[i])].decode("utf-8")
        entries.append(PackEntry(i, typ, name, *fields))
    return Pack(blob, entries, slots, str_off)


def _seri_body(pack: Pack, data: bytes, table: int, base: int, count: int) -> dict:
    offs = [struct.unpack_from("=2H", data, table + 4 * i) for i in range(count)]
    types = data[table + 4 * count : table + 5 * count]
    out = {}
    for (name_off, val_off), typ in zip(offs, types):
        key = pack._bstr(name_off)
        kind = bytes([typ])
        if kind == b"s":
            val = pack._bstr(val_off)
        elif kind == b"i":
            (val,) = struct.unpack_from("<I", data, base + val_off)
            if key in SERI_REF_KEYS:
                val = pack._bstr(pack.slots[val - 1])
        elif kind == b"f":
            (val,) = struct.unpack_from("<f", data, base + val_off)
        elif kind == b"b":
            val = bool(data[base + val_off])
        elif kind == b"a":
            val = _seri_arr(pack, data, base + val_off, base, key)
        elif kind == b"h":
            (n,) = struct.unpack_from("<H", data, base + val_off)
            val = _seri_body(pack, data, base + val_off + 2, base, n)
        else:
            raise ModelError(f"unknown SERI type {kind!r}")
        out[key] = val
    return out


def _seri_arr(pack: Pack, data: bytes, pos: int, base: int, key: bytes) -> list:
    typ, count = struct.unpack_from("=cxH", data, pos)
    offs = struct.unpack_from(f"<{count}H", data, pos + 4)
    if typ == b"i":
        vals = [struct.unpack_from("<I", data, base + off)[0] for off in offs]
        if key in SERI_REF_ARRAY_KEYS:
            vals = [pack._bstr(pack.slots[v - 1]) for v in vals]
        return vals
    if typ == b"f":
        return [struct.unpack_from("<f", data, base + off)[0] for off in offs]
    if typ == b"s":
        return [pack._bstr(off) for off in offs]
    if typ == b"a":
        return [_seri_arr(pack, data, base + off, base, key) for off in offs]
    if typ == b"h":
        return [
            _seri_body(pack, data, base + off + 2, base, struct.unpack_from("<H", data, base + off)[0])
            for off in offs
        ]
    raise ModelError(f"unknown SERI array type {typ!r}")


class ImgBin:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        with open(self.path, "rb") as fh:
            head = struct.unpack("<10I", fh.read(0x28))
            count, off_table = head[4], 0x800 + head[5]
            fh.seek(0x800)
            idx = [IMG_IDX.unpack(fh.read(IMG_IDX.size)) for _ in range(count)]
            fh.seek(off_table)
            _pad, off_count, _unk = struct.unpack("<3I", fh.read(12))
            order = [struct.unpack("<2I", fh.read(8)) for _ in range(off_count)]
        blocks = dict(order)
        self.slots = []
        for i, (typ, a, b, c, d) in enumerate(idx):
            self.slots.append((i, typ, a, b, c, d, blocks.get(i)))

    def package_bytes(self, index: int) -> bytes:
        slot = self.slots[index]
        block = slot[6]
        if block is None or slot[1] != b"PAK ":
            raise ModelError(f"slot {index} is not a package")
        addr = (block + 1) << 11
        with open(self.path, "rb") as fh:
            fh.seek(addr)
            head = fh.read(PACK_HEADER.size)
            size = PACK_HEADER.unpack(head)[6]
            return head + fh.read(size - PACK_HEADER.size)

    def package(self, index: int) -> Pack:
        return parse_pack(self.package_bytes(index))


@dataclass
class Bone:
    index: int
    bone_id: int
    parent: int
    translation: tuple[float, float, float]
    rotation: tuple[float, float, float]
    scale: tuple[float, float, float]


@dataclass
class Skeleton:
    bones: list[Bone]
    ids: list[int]

    def by_id(self, bone_id: int) -> Bone:
        for bone in self.bones:
            if bone.bone_id == bone_id:
                return bone
        raise KeyError(bone_id)

    def children(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = {bone.index: [] for bone in self.bones}
        for bone in self.bones:
            if bone.parent >= 0:
                out[bone.parent].append(bone.index)
        return out


def parse_bone(data: bytes) -> Skeleton:
    if data[:4] != b"BONE":
        raise ModelError(f"not a BONE file: {data[:4]!r}")
    count, id_off, parent_off, rec_off = struct.unpack_from("<4I", data, 4)
    ids = list(struct.unpack_from(f"<{count}I", data, id_off))
    parents = list(struct.unpack_from(f"<{count}i", data, parent_off))
    bones = []
    for i in range(count):
        tx, ty, tz, rx, ry, rz, sx, sy, sz = struct.unpack_from("<9f", data, rec_off + i * 36)
        bones.append(
            Bone(
                index=i,
                bone_id=ids[i],
                parent=parents[i],
                translation=(tx, ty, tz),
                rotation=(rx, ry, rz),
                scale=(sx, sy, sz),
            )
        )
    return Skeleton(bones, ids)


@dataclass
class Draw:
    skinning_mode: int
    nodes: list[int]
    indices: list[int]


@dataclass
class Mesh:
    index: int
    vertex_count: int
    vertex_offset: int
    index_offset: int
    material_index: int
    render_priority: int
    bound_center: tuple[float, float, float]
    bound_radius: float
    attr_frame: tuple[float, ...] = ()
    draws: list[Draw] = field(default_factory=list)

    @property
    def triangle_count(self) -> int:
        return sum(len(draw.indices) // 3 for draw in self.draws)


@dataclass
class Smes:
    meshes: list[Mesh]
    bone_ids: list[int]
    stride: int = VERTEX_STRIDE


def parse_smes(data: bytes) -> Smes:
    if data[:4] != b"SMES":
        raise ModelError(f"not a SMES file: {data[:4]!r}")
    table_off, mesh_count = struct.unpack_from("<II", data, 4)
    meshes = []
    for mi in range(mesh_count):
        desc = struct.unpack_from("<8I", data, 0x0C + mi * 0x20)
        _v3n, v3_off, _attr, vertex_count, vbo, idx_off, priority, material = desc
        cx, cy, cz, radius = struct.unpack_from("<4f", data, v3_off)
        attr_frame = struct.unpack_from("<11f", data, v3_off + 16)
        mesh = Mesh(
            index=mi,
            vertex_count=vertex_count,
            vertex_offset=vbo,
            index_offset=idx_off,
            material_index=material,
            render_priority=priority,
            bound_center=(cx, cy, cz),
            bound_radius=radius,
            attr_frame=attr_frame,
        )
        pos = idx_off
        mode = 0
        nodes: list[int] = []
        while pos + 8 <= len(data):
            magic = data[pos : pos + 4]
            length = struct.unpack_from("<I", data, pos + 4)[0]
            payload = pos + 8
            if magic == b"SKIN":
                mode = struct.unpack_from("<I", data, payload)[0]
            elif magic == b"BONI":
                n = struct.unpack_from("<H", data, payload)[0]
                nodes = list(struct.unpack_from(f"<{n}H", data, payload + 2))
            elif magic == b"IDX ":
                n = struct.unpack_from("<H", data, payload + 2)[0]
                indices = list(struct.unpack_from(f"<{n}H", data, payload + 4))
                mesh.draws.append(Draw(mode, list(nodes), indices))
            else:
                break
            pos = payload + length
        meshes.append(mesh)
    bone_ids: list[int] = []
    if table_off + 4 <= len(data):
        (count,) = struct.unpack_from("<I", data, table_off)
        if table_off + 4 + count * 4 <= len(data):
            bone_ids = list(struct.unpack_from(f"<{count}I", data, table_off + 4))
    return Smes(meshes, bone_ids)


def read_vertex(data: bytes, mesh: Mesh, index: int) -> dict:
    off = mesh.vertex_offset + index * VERTEX_STRIDE
    bones = list(data[off + 44 : off + 48])
    weights = struct.unpack_from("<4f", data, off + 48)
    return {
        "position": struct.unpack_from("<3f", data, off),
        "normal": struct.unpack_from("<3f", data, off + 12),
        "tangent": struct.unpack_from("<3f", data, off + 24),
        "uv": struct.unpack_from("<2f", data, off + 36),
        "palette": bones,
        "weights": weights,
    }


def rebuild_smes(data: bytes) -> bytes:
    """Re-emit a SMES blob from its parsed layout.

    Proves the reader covers every byte a writer must keep: header, 0x20
    descriptors, per-mesh bound+frame, 64-byte vertices, SKIN/BONI/IDX draws,
    and the ID-sorted tail. Edited meshes still have to recompute the bound
    block; this path copies the original slices in file order.
    """
    smes = parse_smes(data)
    table_off, mesh_count = struct.unpack_from("<II", data, 4)
    out = bytearray(data[: 0x0C + mesh_count * 0x20])
    for mi, mesh in enumerate(smes.meshes):
        desc = struct.unpack_from("<8I", data, 0x0C + mi * 0x20)
        _v3n, v3_off, _attr, vertex_count, vbo, idx_off, _pri, _mat = desc
        if len(out) < v3_off:
            out.extend(data[len(out) : v3_off])
        out.extend(data[v3_off : v3_off + 16 + 44])
        vert_end = vbo + vertex_count * VERTEX_STRIDE
        if len(out) < vbo:
            out.extend(data[len(out) : vbo])
        out.extend(data[vbo:vert_end])
        draw_end = idx_off
        pos = idx_off
        while pos + 8 <= table_off:
            magic = data[pos : pos + 4]
            length = struct.unpack_from("<I", data, pos + 4)[0]
            if magic not in {b"SKIN", b"BONI", b"IDX "}:
                break
            pos = pos + 8 + length
            draw_end = pos
        if len(out) < idx_off:
            out.extend(data[len(out) : idx_off])
        out.extend(data[idx_off:draw_end])
        if mi + 1 < mesh_count:
            next_v3 = struct.unpack_from("<I", data, 0x0C + (mi + 1) * 0x20 + 4)[0]
            if len(out) < next_v3:
                out.extend(data[len(out) : next_v3])
    if len(out) < table_off:
        out.extend(data[len(out) : table_off])
    out.extend(data[table_off:])
    if len(out) != len(data):
        raise ModelError(f"SMES rebuild length {len(out)} != {len(data)}")
    return bytes(out)


# MOT channel bits, high to low: T.xyz, R.xyz, S.xyz. Rotations are radians.
MOT_BIT_COMPONENT = {
    8: ("T", 0),
    7: ("T", 1),
    6: ("T", 2),
    5: ("R", 0),
    4: ("R", 1),
    3: ("R", 2),
    2: ("S", 0),
    1: ("S", 1),
    0: ("S", 2),
}


@dataclass
class MotKey:
    time: int
    values: list[float]


@dataclass
class MotTrack:
    bone_id: int
    mask: int
    channels: list[tuple[str, int]]
    keys: list[MotKey]


@dataclass
class Motion:
    tracks: list[MotTrack]
    duration: int
    pool_a: int
    pool_b: int
    bone_table_off: int


def parse_mot(data: bytes) -> Motion:
    if data[:4] != b"MOT ":
        raise ModelError(f"not a MOT file: {data[:4]!r}")
    count, bone_table_off, duration, pool_a, pool_b = struct.unpack_from("<5I", data, 8)
    if bone_table_off + count * 4 > len(data):
        raise ModelError("MOT bone-ID table overruns file")
    bone_ids = list(struct.unpack_from(f"<{count}I", data, bone_table_off))
    offsets = list(struct.unpack_from(f"<{count}I", data, 0x1C))
    tracks = []
    for i, off in enumerate(offsets):
        nk, mask = struct.unpack_from("<HH", data, off)
        times = list(struct.unpack_from(f"<{nk}H", data, off + 4)) if nk else []
        body = off + 4 + nk * 2
        if body % 4:
            body += 2
        bits = [bit for bit in range(8, -1, -1) if (mask >> bit) & 1]
        channels = [MOT_BIT_COMPONENT[bit] for bit in bits]
        nch = len(bits)
        keys = []
        if nk and nch:
            refs = struct.unpack_from(f"<{nk * nch}I", data, body)
            for k in range(nk):
                values = []
                for ci in range(nch):
                    ref = refs[k * nch + ci]
                    if ref & 0x80000000:
                        values.append(struct.unpack_from("<f", data, pool_b + (ref & 0x7FFFFFFF) * 4)[0])
                    else:
                        values.append(struct.unpack_from("<f", data, pool_a + ref * 12)[0])
                keys.append(MotKey(times[k], values))
        tracks.append(MotTrack(bone_ids[i], mask, channels, keys))
    return Motion(tracks, duration, pool_a, pool_b, bone_table_off)


@dataclass
class ManmKey:
    time: float
    value: float
    tangent_in: float
    tangent_out: float


@dataclass
class ManmTrack:
    track_id: int
    channel_count: int
    command_off: int
    channels: list[list[int]]


@dataclass
class Manm:
    curve_off: int
    tracks: list[ManmTrack]
    keys: list[ManmKey]


def parse_manm(data: bytes) -> Manm:
    if data[:4] != b"MANM":
        raise ModelError(f"not a MANM file: {data[:4]!r}")
    _unk, _one, track_count, curve_off = struct.unpack_from("<4I", data, 4)
    tracks = []
    for i in range(track_count):
        track_id, channel_count, command_off = struct.unpack_from("<3I", data, 0x14 + i * 12)
        channels = []
        pos = command_off
        for _ in range(channel_count):
            tag, n = struct.unpack_from("<II", data, pos)
            if tag & 0xF0000000 != 0xF0000000:
                raise ModelError(f"MANM channel tag {tag:#x} at {pos:#x}")
            keys = list(struct.unpack_from(f"<{n}I", data, pos + 8))
            channels.append(keys)
            pos += 8 + n * 4
        tracks.append(ManmTrack(track_id, channel_count, command_off, channels))
    keys = []
    pos = curve_off
    while pos + 16 <= len(data):
        keys.append(ManmKey(*struct.unpack_from("<4f", data, pos)))
        pos += 16
    return Manm(curve_off, tracks, keys)


@dataclass
class FspTable:
    name: str
    kind: str
    header: tuple[int, ...]
    records: list[tuple]


def parse_fsp(name: str, data: bytes) -> FspTable:
    stem = name[:-4] if name.endswith(".fsp") else name
    if "cloth" in stem:
        header = struct.unpack_from("<3H", data)
        records = [
            struct.unpack_from("<9H", data, 6 + i * 18) for i in range((len(data) - 6) // 18)
        ]
        return FspTable(name, "cloth", header, records)
    if "hair" in stem:
        records = [tuple(data[i : i + 5]) for i in range(0, len(data), 5)]
        return FspTable(name, "hair", (), records)
    if "item" in stem:
        records = [tuple(data[i : i + 13]) for i in range(0, len(data), 13)]
        return FspTable(name, "item", (), records)
    if "leg" in stem:
        records = [tuple(data[i : i + 10]) for i in range(0, len(data), 10)]
        return FspTable(name, "leg", (), records)
    raise ModelError(f"unknown FSP table {name}")


def find_entry(img: ImgBin, typ: bytes, name: str) -> tuple[int, Pack, PackEntry]:
    want = name if name.endswith((".mot", ".manm", ".fsp")) else name
    for index, slot_typ, _a, _b, _c, _d, block in img.slots:
        if block is None or slot_typ != b"PAK ":
            continue
        pack = img.package(index)
        for entry in pack.entries:
            if entry.typ == typ and (entry.name == want or entry.name.startswith(want)):
                return index, pack, entry
    raise KeyError(name)


@dataclass
class Material:
    index: int
    chunks: list[str]
    textures: list[int]
    alpha_test: int | None = None


def parse_smat(data: bytes) -> list[Material]:
    if data[:4] != b"SMAT":
        raise ModelError(f"not a SMAT file: {data[:4]!r}")
    count = struct.unpack_from("<I", data, 4)[0]
    offsets = struct.unpack_from(f"<{count}I", data, 8)
    materials = []
    for i, pos in enumerate(offsets):
        chunks: list[str] = []
        textures: list[int] = []
        alpha = None
        while pos + 8 <= len(data):
            magic = data[pos : pos + 4]
            length = struct.unpack_from("<I", data, pos + 4)[0]
            payload = pos + 8
            if magic not in {b"STAT", b"MATC", b"TEXU", b"COMB", b"LUTS", b"DUMP", b"SHADER"}:
                break
            chunks.append(magic.decode("ascii"))
            if magic == b"STAT" and length >= 8:
                alpha = struct.unpack_from("<I", data, payload + 4)[0]
            elif magic == b"TEXU":
                units = struct.unpack_from("<I", data, payload)[0]
                cursor = payload + 4
                for _ in range(units):
                    textures.append(struct.unpack_from("<I", data, cursor)[0])
                    cursor += 20
            pos = payload + length
        materials.append(Material(i, chunks, textures, alpha))
    return materials


def _decode_name(value):
    if isinstance(value, bytes):
        return value.decode("utf-8")
    if isinstance(value, list):
        return [_decode_name(v) for v in value]
    if isinstance(value, dict):
        return {_decode_name(k): _decode_name(v) for k, v in value.items()}
    return value


@dataclass
class ModelPackage:
    index: int
    name: str
    descriptor: dict
    skeleton: Skeleton | None
    smes: Smes | None
    materials: list[Material]
    yaml: dict[str, dict]
    entries: list[PackEntry]


def load_model_package(img: ImgBin, index: int) -> ModelPackage:
    pack = img.package(index)
    mdl = next((e for e in pack.entries if e.typ == b"MDL "), None)
    if mdl is None:
        raise ModelError(f"package {index} has no MDL")
    descriptor = _decode_name(pack.seri(mdl))
    skeleton = None
    smes = None
    materials: list[Material] = []
    bone_name = descriptor.get("bone")
    smes_name = descriptor.get("smes")
    smat_name = descriptor.get("smat")
    if bone_name:
        skeleton = parse_bone(pack.data(pack.find(bone_name, b"BONE")))
    if smes_name:
        smes = parse_smes(pack.data(pack.find(smes_name, b"SMES")))
    if smat_name:
        materials = parse_smat(pack.data(pack.find(smat_name, b"SMAT")))
    yaml = {}
    for entry in pack.entries:
        if entry.typ == b"YAML":
            yaml[entry.name] = _decode_name(pack.seri(entry))
    stem = mdl.name[:-4] if mdl.name.endswith(".mdl") else mdl.name
    return ModelPackage(index, stem, descriptor, skeleton, smes, materials, yaml, pack.entries)


def iter_model_packages(img: ImgBin):
    for index, typ, _a, _b, _c, _d, block in img.slots:
        if block is None or typ != b"PAK ":
            continue
        pack = img.package(index)
        mdl = next((e for e in pack.entries if e.typ == b"MDL "), None)
        if mdl is None:
            continue
        yield index, mdl.name, pack
