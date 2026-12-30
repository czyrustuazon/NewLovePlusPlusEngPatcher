"""NLPP BONE / SMES / SMAT readers."""
from __future__ import annotations

import struct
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
