"""NLPP BONE / SMES / SMAT readers."""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

import pytest

import nlpp_model as models
from conftest import TOOLS, load_module
from nlpp_paths import find_vanilla_img


def _bone_blob() -> bytes:
    # Two bones: root id 342, child id 343 parent 0. Same layout as debug__sphere.
    ids = struct.pack("<2I", 342, 343)
    parents = struct.pack("<2i", -1, 0)
    rec = struct.pack("<9f", 0, 0, 0, 0, 0, 0, 1, 1, 1)
    header = b"BONE" + struct.pack("<4I", 2, 0x14, 0x1C, 0x24)
    return header + ids + parents + rec + rec


def _smes_blob() -> bytes:
    # One rigid triangle, stride 64, one bone palette entry.
    vertex = struct.pack("<3f", 0, 1, 0) + struct.pack("<3f", 0, 1, 0)
    vertex += struct.pack("<3f", 1, 0, 0) + struct.pack("<2f", 0, 0)
    vertex += bytes([0, 0, 0, 0]) + struct.pack("<4f", 1, 0, 0, 0)
    assert len(vertex) == 64
    verts = vertex * 3
    bound = struct.pack("<4f", 0, 1, 0, 1)
    skin = b"SKIN" + struct.pack("<I", 4) + struct.pack("<I", 0)
    boni = b"BONI" + struct.pack("<I", 4) + struct.pack("<HH", 1, 1)
    idx = b"IDX " + struct.pack("<I", 10) + struct.pack("<HH", 0, 3) + struct.pack("<3H", 0, 1, 2)
    body = bound + verts + skin + boni + idx
    # header 12 + desc 32 = 44 = 0x2c, matching debug sphere layout with mesh_count 1
    desc = struct.pack("<8I", 1, 0x2C, 7, 3, 0x3C, 0x3C + len(verts), 0, 0)
    table = struct.pack("<3I", 2, 342, 343)
    table_off = 12 + 32 + len(body)
    header = b"SMES" + struct.pack("<II", table_off, 1)
    blob = header + desc + body + table
    assert struct.unpack_from("<I", blob, 4)[0] == table_off
    return blob


def test_parse_bone_ids_parents_and_bind_pose():
    skel = models.parse_bone(_bone_blob())
    assert [b.bone_id for b in skel.bones] == [342, 343]
    assert [b.parent for b in skel.bones] == [-1, 0]
    assert skel.bones[1].scale == (1.0, 1.0, 1.0)
    assert skel.by_id(343).index == 1


def test_parse_smes_draw_and_vertex():
    blob = _smes_blob()
    smes = models.parse_smes(blob)
    assert smes.bone_ids == [342, 343]
    mesh = smes.meshes[0]
    assert mesh.vertex_count == 3
    assert mesh.triangle_count == 1
    assert mesh.draws[0].nodes == [1]
    vert = models.read_vertex(blob, mesh, 0)
    assert vert["weights"][0] == pytest.approx(1.0)
    assert vert["palette"][0] == 0


def test_parse_smat_tex_units():
    # One material at offset 12: TEXU with one unit.
    texu = b"TEXU" + struct.pack("<I", 24) + struct.pack("<I", 1) + struct.pack("<I", 0)
    texu += b"\0" * 16
    blob = b"SMAT" + struct.pack("<I", 1) + struct.pack("<I", 12) + texu
    mats = models.parse_smat(blob)
    assert mats[0].textures == [0]
    assert mats[0].chunks == ["TEXU"]


def test_dump_cli_help():
    dump = load_module("dump_nlpp_model", TOOLS / "dump_nlpp_model.py")
    with pytest.raises(SystemExit) as caught:
        dump.main(["--help"])
    assert caught.value.code == 0


# --- Synthetic packages, so CI covers the readers without a vanilla img.bin ---


class Ref(str):
    """SERI value stored as a 1-based index of another PACK entry."""


def _seri(root: dict, names: list[str], strings: bytearray) -> bytes:
    heap = bytearray()

    def text(value: str) -> int:
        off = len(strings)
        strings.extend(value.encode() + b"\0")
        return off

    def put(raw: bytes) -> int:
        off = len(heap)
        heap.extend(raw)
        return off

    def body(values: dict) -> bytes:
        types, table = b"", b""
        for key, value in values.items():
            typ, off = encode(value)
            types += typ
            table += struct.pack("<2H", text(key), off)
        return table + types

    def encode(value) -> tuple[bytes, int]:
        if value is None:
            return b"?", 0
        if isinstance(value, bool):
            return b"b", put(bytes([value]))
        if isinstance(value, Ref):
            return b"i", put(struct.pack("<I", names.index(value) + 1))
        if isinstance(value, int):
            return b"i", put(struct.pack("<I", value))
        if isinstance(value, float):
            return b"f", put(struct.pack("<f", value))
        if isinstance(value, str):
            return b"s", text(value)
        if isinstance(value, dict):
            return b"h", put(struct.pack("<H", len(value)) + body(value))
        items = [encode(item) for item in value]
        offs = struct.pack(f"<{len(items)}H", *(off for _typ, off in items))
        return b"a", put(items[0][0] + b"\0" + struct.pack("<H", len(items)) + offs)

    table = body(root)
    return b"SERI" + struct.pack("<IH", 10 + len(table) - 4, len(root)) + table + bytes(heap)


def _pack(entries: list[tuple[bytes, str, object]], compress: bool = False) -> bytes:
    """Entries are (type, name, payload); a dict payload is written as SERI."""
    names = [name for _typ, name, _payload in entries]
    strings = bytearray()
    slots = []
    for name in names:
        slots.append(len(strings))
        strings.extend(name.encode() + b"\0")
    blobs = [_seri(p, names, strings) if isinstance(p, dict) else p for _typ, _name, p in entries]
    ptr_off = 32 + 32 * len(entries)
    str_off = ptr_off + 4 * len(entries)
    pos = str_off + len(strings)
    table, tail = b"", b""
    for (typ, _name, _payload), raw in zip(entries, blobs):
        stored = zlib.compress(raw) if compress and raw else raw
        where = (0, 0, 1, len(stored), pos) if compress else (pos, 0, 0, 0, 0)
        table += struct.pack("<4s4x6I", typ, len(raw), *where)
        tail += stored
        pos += len(stored)
    header = struct.pack("<6sH6I", b"PACK", len(entries), ptr_off, str_off, 0, 0, pos, 0)
    return header + table + struct.pack(f"<{len(slots)}I", *slots) + bytes(strings) + tail


def _img(path: Path, packages: dict[int, bytes]) -> Path:
    """Write an img.bin. Other slots are empty; the last one is a non-package block."""
    count = max(packages) + 2
    index = b"".join(
        struct.pack("<4s4x2I2xBB", b"PAK " if i in packages else b"ICN ", 0, 0, 0, 0) for i in range(count)
    )
    table_len = 12 + 8 * (len(packages) + 1)
    first = -(-(0x800 + len(index) + table_len) // 0x800)
    # Block numbers in the table are one less than the 0x800-byte sector.
    order, data = [(count - 1, 0)], b""
    for slot, blob in packages.items():
        order.append((slot, first + len(data) // 0x800 - 1))
        data += blob + b"\0" * (-len(blob) % 0x800)
    table = struct.pack("<3I", 0, len(order), 0) + b"".join(struct.pack("<2I", *row) for row in order)
    head = struct.pack("<10I", 0, 0, 0, 0, count, len(index), 0, 0, 0, 0).ljust(0x800, b"\0")
    path.write_bytes((head + index + table).ljust(first * 0x800, b"\0") + data)
    return path


def _two_mesh_smes(gap: bytes = b"", nodes: int = 2) -> bytes:
    """Two meshes laid out like vanilla: bound, 11-float frame, vertices, draws."""
    start = 0x0C + 2 * 0x20
    descs, body = b"", b""
    for mesh in range(2):
        body += gap
        v3_off = start + len(body)
        body += struct.pack("<15f", 1, 2, 3, 4, *range(11)) + gap
        vbo = start + len(body)
        body += bytes(range(64)) * 3 + gap
        idx_off = start + len(body)
        body += b"SKIN" + struct.pack("<2I", 4, 1)
        body += b"BONI" + struct.pack(f"<IH{nodes}H", 2 + 2 * nodes, nodes, *range(nodes))
        body += b"IDX " + struct.pack("<I2H3H", 10, 0, 3, 0, 1, 2)
        descs += struct.pack("<8I", 1, v3_off, 7, 3, vbo, idx_off, 5, mesh)
    body += gap
    header = b"SMES" + struct.pack("<2I", start + len(body), 2)
    return header + descs + body + struct.pack("<3I", 2, 342, 343)


def _smat_blob() -> bytes:
    stat = b"STAT" + struct.pack("<3I", 8, 0, 0x100)
    texu = b"TEXU" + struct.pack("<2I", 44, 2) + struct.pack("<5I", 3, 0, 0, 0, 0) + struct.pack("<5I", 4, 0, 0, 0, 0)
    first = stat + b"MATC" + struct.pack("<I", 0) + texu + b"NEXT" + b"\0" * 4
    second = b"STAT" + struct.pack("<2I", 4, 0)
    return b"SMAT" + struct.pack("<3I", 2, 16, 16 + len(first)) + first + second


def _mot_blob() -> bytes:
    # Track 0: two keys of T.x (pool A) and S.z (pool B). Track 1: one key, so its
    # refs need padding. Track 2: no keys. Track 3: a key with no channels.
    tracks = [
        struct.pack("<4H4I", 2, 0x101, 0, 30, 0, 0x80000000, 1, 0x80000001),
        struct.pack("<3H2xI", 1, 0x20, 7, 1),
        struct.pack("<2H", 0, 0x100),
        struct.pack("<3H2x", 1, 0, 9),
    ]
    pos = 0x1C + 4 * len(tracks)
    offsets = []
    for raw in tracks:
        offsets.append(pos)
        pos += len(raw)
    pool_a = struct.pack("<6f", 1.5, 0, 0, 2.5, 0, 0)
    pool_b = struct.pack("<2f", 0.25, 0.75)
    pool_b_off = pos + len(pool_a)
    ids_off = pool_b_off + len(pool_b)
    header = b"MOT " + struct.pack("<6I", 0, len(tracks), ids_off, 30, pos, pool_b_off)
    return (
        header + struct.pack("<4I", *offsets) + b"".join(tracks) + pool_a + pool_b + struct.pack("<4I", 12, 13, 14, 15)
    )


def _manm_blob(tag: int = 0xF0000001) -> bytes:
    channel = struct.pack("<4I", tag, 2, 0, 1)
    curve_off = 0x20 + len(channel)
    header = b"MANM" + struct.pack("<4I", 0, 1, 1, curve_off) + struct.pack("<3I", 49, 1, 0x20)
    return header + channel + struct.pack("<8f", 0, 0, 0, 0, 20, 1, 0, 0)


def _face_entries() -> list[tuple[bytes, str, object]]:
    descriptor = {
        "smdl": "m_face.smdl",
        "bone": Ref("m_face.bone"),
        "smes": Ref("m_face.smes"),
        "smat": Ref("m_face.smat"),
        "matname": [7, 8],
        "texi": [Ref("eye.texi")],
    }
    return [
        (b"MDL ", "m_face.mdl", descriptor),
        (b"BONE", "m_face.bone", _bone_blob()),
        (b"SMES", "m_face.smes", _two_mesh_smes(nodes=14)),
        (b"SMAT", "m_face.smat", _smat_blob()),
        (b"TEXI", "eye.texi", b""),
        (b"YAML", "m_hair.yaml", {"spring": True}),
    ]


@pytest.fixture
def img_path(tmp_path: Path) -> Path:
    bare = {name: _pack([(b"MDL ", f"{name}.mdl", {"smdl": name})]) for name in ("n_a", "r_a", "map_a", "sd_a", "dup")}
    clips = _pack([(b"MOT ", "clip.mot", _mot_blob()), (b"MANM", "head.manm", _manm_blob())])
    fashion = _pack(
        [
            (b"FSP ", "fashion_cloth_param_m.fsp", struct.pack("<3H", 1, 2, 3) + bytes(18 * 9)),
            (b"FSP ", "fashion_hair_param_m.fsp", bytes(range(10))),
        ]
    )
    packages = {0: clips, 1: _pack(_face_entries(), compress=True), 87: fashion}
    packages |= dict(enumerate([*bare.values(), bare["dup"]], start=2))
    return _img(tmp_path / "img.bin", packages)


@pytest.fixture
def dump():
    return load_module("dump_nlpp_model", TOOLS / "dump_nlpp_model.py")


@pytest.mark.parametrize(
    "parse", [models.parse_bone, models.parse_smes, models.parse_mot, models.parse_manm, models.parse_smat]
)
def test_readers_reject_other_files(parse):
    with pytest.raises(models.ModelError, match="not a "):
        parse(b"NOPE" + bytes(64))


def test_parse_pack_rejects_other_files():
    with pytest.raises(models.ModelError, match="not a PACK"):
        models.parse_pack(b"PACK")
    with pytest.raises(models.ModelError, match="not a PACK"):
        models.parse_pack(b"NOPE" + bytes(64))


def test_skeleton_children_and_missing_id():
    skel = models.parse_bone(_bone_blob())
    assert skel.children() == {0: [1], 1: []}
    with pytest.raises(KeyError):
        skel.by_id(1)


@pytest.mark.parametrize("compress", [False, True])
def test_pack_data_and_find(compress):
    pack = models.parse_pack(_pack([(b"BONE", "a", b"payload"), (b"TEX ", "b", b"")], compress))
    assert pack.data(pack.find("a")) == b"payload"
    assert pack.data(pack.find("b", b"TEX ")) == b""
    with pytest.raises(KeyError):
        pack.find("a", b"SMES")
    with pytest.raises(models.ModelError, match="not SERI"):
        pack.seri(models.PackEntry(0, b"YAML", "a", 32, 0, 0, 0, 0, 0))


def test_seri_value_types():
    root = {
        "text": "hi",
        "number": 159,
        "ratio": 0.5,
        "on": True,
        "off": False,
        "bone": Ref("b"),
        "nested": {"node": 3},
        "ints": [1, 2],
        "floats": [0.25, 4.0],
        "names": ["x", "y"],
        "rows": [[1], [2, 3]],
        "maps": [{"a": 1}, {"b": 2}],
        "cloth": [Ref("b"), Ref("a")],
    }
    pack = models.parse_pack(_pack([(b"YAML", "a", root), (b"BONE", "b", b"")]))
    assert models._decode_name(pack.seri(pack.entries[0])) == root


@pytest.mark.parametrize(("value", "message"), [(None, "SERI type"), ([None], "SERI array type")])
def test_seri_unknown_type(value, message):
    pack = models.parse_pack(_pack([(b"YAML", "a", {"key": value})]))
    with pytest.raises(models.ModelError, match=message):
        pack.seri(pack.entries[0])


@pytest.mark.parametrize("gap", [b"", b"\xff" * 8])
def test_rebuild_smes_keeps_every_byte(gap):
    blob = _two_mesh_smes(gap)
    smes = models.parse_smes(blob)
    assert [mesh.material_index for mesh in smes.meshes] == [0, 1]
    assert [mesh.triangle_count for mesh in smes.meshes] == [1, 1]
    assert smes.meshes[1].draws == [models.Draw(1, [0, 1], [0, 1, 2])]
    assert smes.meshes[1].attr_frame == tuple(range(11))
    assert models.rebuild_smes(blob) == blob


def test_rebuild_smes_rejects_overlapping_blocks():
    # This blob has no 11-float frame, so bound + frame runs into the vertices.
    with pytest.raises(models.ModelError, match="rebuild length"):
        models.rebuild_smes(_smes_blob())


def test_parse_smes_without_a_full_bone_table():
    blob = _two_mesh_smes()
    assert models.parse_smes(blob[:-12]).bone_ids == []
    assert models.parse_smes(blob[:-4]).bone_ids == []


def test_parse_smat_alpha_and_textures():
    first, second = models.parse_smat(_smat_blob())
    assert first.chunks == ["STAT", "MATC", "TEXU"]
    assert first.textures == [3, 4]
    assert first.alpha_test == 0x100
    assert second.chunks == ["STAT"]
    assert second.alpha_test is None


def test_parse_mot_pools_padding_and_empty_tracks():
    motion = models.parse_mot(_mot_blob())
    assert motion.duration == 30
    assert [track.bone_id for track in motion.tracks] == [12, 13, 14, 15]
    both, padded, empty, no_channels = motion.tracks
    assert both.channels == [("T", 0), ("S", 2)]
    assert both.keys == [models.MotKey(0, [1.5, 0.25]), models.MotKey(30, [2.5, 0.75])]
    assert padded.channels == [("R", 0)]
    assert padded.keys == [models.MotKey(7, [2.5])]
    assert empty.keys == [] and no_channels.keys == []


def test_parse_mot_rejects_truncated_bone_table():
    with pytest.raises(models.ModelError, match="overruns"):
        models.parse_mot(_mot_blob()[:-4])


def test_parse_manm_curves_and_bad_tag():
    manm = models.parse_manm(_manm_blob())
    assert manm.tracks == [models.ManmTrack(49, 1, 0x20, [[0, 1]])]
    assert [(key.time, key.value) for key in manm.keys] == [(0.0, 0.0), (20.0, 1.0)]
    with pytest.raises(models.ModelError, match="channel tag"):
        models.parse_manm(_manm_blob(tag=1))


@pytest.mark.parametrize(("kind", "width"), [("hair", 5), ("item", 13), ("leg", 10)])
def test_parse_fsp_byte_rows(kind, width):
    table = models.parse_fsp(f"fashion_{kind}_param.fsp", bytes(range(width * 2)))
    assert table.kind == kind
    assert table.records == [tuple(range(width)), tuple(range(width, width * 2))]


def test_parse_fsp_cloth_and_unknown():
    table = models.parse_fsp("fashion_cloth_param_m", struct.pack("<12H", *range(12)))
    assert table.header == (0, 1, 2)
    assert table.records == [tuple(range(3, 12))]
    with pytest.raises(models.ModelError, match="unknown FSP"):
        models.parse_fsp("other.fsp", b"")


def test_img_bin_packages(img_path):
    img = models.ImgBin(img_path)
    names = [(index, name) for index, name, _pack_ in models.iter_model_packages(img)]
    assert names == [
        (1, "m_face.mdl"), (2, "n_a.mdl"), (3, "r_a.mdl"), (4, "map_a.mdl"), (5, "sd_a.mdl"),
        (6, "dup.mdl"), (7, "dup.mdl"),
    ]  # fmt: skip
    for slot in (50, 88):  # empty slot, non-package block
        with pytest.raises(models.ModelError, match="not a package"):
            img.package(slot)
    index, _pack_, entry = models.find_entry(img, b"MANM", "head")
    assert (index, entry.name) == (0, "head.manm")
    with pytest.raises(KeyError):
        models.find_entry(img, b"MOT ", "head")


def test_load_model_package(img_path):
    img = models.ImgBin(img_path)
    face = models.load_model_package(img, 1)
    assert face.name == "m_face"
    assert face.descriptor["bone"] == "m_face.bone"
    assert face.descriptor["texi"] == ["eye.texi"]
    assert face.yaml == {"m_hair.yaml": {"spring": True}}
    assert len(face.skeleton.bones) == 2
    assert len(face.smes.meshes) == 2
    assert len(face.materials) == 2
    bare = models.load_model_package(img, 2)
    assert bare.skeleton is None and bare.smes is None and bare.materials == []
    with pytest.raises(models.ModelError, match="has no MDL"):
        models.load_model_package(img, 0)


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (["inventory"], ["model packages: 7", "manaka   1", "other    2"]),
        (["bones", "m_face"], ["bones 2  ids 342..343", "    1 id=343"]),
        (["dump", "1"], ["YAML m_hair.yaml", "SMES meshes 2", "10, 11]...", "tex [3, 4]"]),
        (["dump", "n_a.mdl"], ["pkg 2  n_a", "no skeleton"]),
        (["mot", "clip"], ["pkg 0  clip.mot  tracks 4  duration 30", "T0,S2  keys 2  t0 [1.500 0.250]"]),
        (["manm", "head"], ["id 49  channels [[0, 1]]", "key 1: t=20.000  v=1.0000"]),
        (["fsp"], ["cloth  header (1, 2, 3)  records 9", "... 1 more", "(5, 6, 7, 8, 9)"]),
        (["fsp", "hair"], ["fashion_hair_param_m.fsp"]),
    ],
)
def test_dump_cli(dump, img_path, capsys, args, expected):
    assert dump.main(["--img", str(img_path), *args]) == 0
    out = capsys.readouterr().out
    for text in expected:
        assert text in out


def test_dump_cli_json_from_default_img(dump, img_path, capsys, monkeypatch):
    monkeypatch.setattr(dump, "require_vanilla_img", lambda: img_path)
    assert dump.main(["dump", "m_face", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [bone["id"] for bone in payload["bones"]] == [342, 343]
    assert payload["meshes"][0]["triangles"] == 1
    assert payload["materials"][0]["alpha_test"] == 0x100


@pytest.mark.parametrize(
    ("args", "message"),
    [(["dump", "nope"], "no model named"), (["dump", "dup"], "appears in packages"), (["fsp", "nope"], "no FSP")],
)
def test_dump_cli_unknown_names(dump, img_path, args, message):
    with pytest.raises(SystemExit, match=message):
        dump.main(["--img", str(img_path), *args])


def test_dump_cli_errors(dump, img_path, tmp_path, capsys):
    assert dump.main(["--img", str(tmp_path / "missing.bin"), "inventory"]) == 2
    assert dump.main(["--img", str(img_path), "dump", "0"]) == 1
    assert "has no MDL" in capsys.readouterr().err


@pytest.mark.local_data
def test_vanilla_manaka_face_skeleton_and_mesh():
    img_path = find_vanilla_img()
    if img_path is None:
        pytest.skip("no vanilla img.bin")
    img = models.ImgBin(img_path)
    face = models.load_model_package(img, 244)
    assert face.name == "m_face"
    assert face.skeleton is not None
    assert len(face.skeleton.bones) == 254
    assert face.skeleton.bones[0].parent == -1
    assert face.skeleton.bones[2].bone_id == 12
    assert face.skeleton.bones[2].translation[1] == pytest.approx(80.9108, abs=1e-3)
    assert face.smes is not None
    assert sorted(face.smes.bone_ids) == sorted(face.skeleton.ids)
    assert face.smes.bone_ids != face.skeleton.ids  # SMES tail is ID-sorted
    assert all(mesh.vertex_count > 0 for mesh in face.smes.meshes)
    pack = img.package(244)
    smes = pack.data(pack.find("m_face.smes", b"SMES"))
    mesh = face.smes.meshes[0]
    weights = models.read_vertex(smes, mesh, 0)["weights"]
    assert sum(weights) == pytest.approx(1.0, abs=1e-5)
    hand = models.load_model_package(img, 246)
    body = models.load_model_package(img, 247)
    assert hand.skeleton.ids == face.skeleton.ids
    assert body.skeleton.ids == face.skeleton.ids
    assert [b.parent for b in hand.skeleton.bones] == [b.parent for b in face.skeleton.bones]
    assert models.rebuild_smes(smes) == smes
    assert len(face.smes.meshes[0].attr_frame) == 11


@pytest.mark.local_data
def test_vanilla_mot_manm_and_fsp():
    img_path = find_vanilla_img()
    if img_path is None:
        pytest.skip("no vanilla img.bin")
    img = models.ImgBin(img_path)
    mot_pack = img.package(2525)
    motion = models.parse_mot(mot_pack.data(mot_pack.find("m_00010_40.mot", b"MOT ")))
    assert motion.tracks[0].bone_id == 12
    assert motion.tracks[0].channels[:3] == [("T", 0), ("T", 1), ("T", 2)]
    assert motion.tracks[0].keys[0].values[1] == pytest.approx(80.126, abs=1e-3)
    skirt = img.package(3585)
    skirt_mot = next(e for e in skirt.entries if e.typ == b"MOT ")
    layer = models.parse_mot(skirt.data(skirt_mot))
    assert layer.tracks[0].bone_id == 303
    assert layer.tracks[0].keys[0].values[0] == pytest.approx(12.0, abs=1e-4)
    face = img.package(244)
    manm = models.parse_manm(face.data(face.find("m_head_01.manm", b"MANM")))
    assert manm.tracks[0].track_id == 49
    assert manm.tracks[0].channels == [[0, 1, 2], [3, 4, 5]]
    assert [key.time for key in manm.keys] == [0.0, 20.0, 40.0, 0.0, 20.0, 40.0]
    fsp = img.package(87)
    cloth = models.parse_fsp(
        "fashion_cloth_param_m.fsp",
        fsp.data(fsp.find("fashion_cloth_param_m.fsp", b"FSP ")),
    )
    assert cloth.header == (194, 184, 39)
    assert len(cloth.records) == 347
    hair = models.parse_fsp(
        "fashion_hair_param_m.fsp",
        fsp.data(fsp.find("fashion_hair_param_m.fsp", b"FSP ")),
    )
    assert len(hair.records) == 60
    item = models.parse_fsp(
        "fashion_item_param.fsp",
        fsp.data(fsp.find("fashion_item_param.fsp", b"FSP ")),
    )
    assert len(item.records) == 728
