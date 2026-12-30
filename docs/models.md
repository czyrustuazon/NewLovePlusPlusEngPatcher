# NLPP 3D models, bones, and animation

Findings from reverse-engineering New Love Plus+ character, map, and prop
models. Verified against the vanilla `img.bin` cache extract, 2026-12-29.
Title ID `00040000000F4E00`.

Parser: `src/nlpp_model.py`. Tests: `tests/test_nlpp_model.py`.
Short pointer: `docs/technical.md` §26.

```bash
python tools/dump_nlpp_model.py inventory
python tools/dump_nlpp_model.py dump m_face
python tools/dump_nlpp_model.py bones 244
python tools/dump_nlpp_model.py mot m_00010_40
python tools/dump_nlpp_model.py manm m_head_01
python tools/dump_nlpp_model.py fsp
python -m pytest -q tests/test_nlpp_model.py
```

## Findings

1. Models are Konami PACK formats (`MDL` / `BONE` / `SMES` / `SMAT`), not
   Nintendo CGFX / BCH / CMDL. `code.bin` has no `CGFX` / `BCH` / `CMDL`
   strings.
2. `img.bin` has **1458** `MDL` packages and **2941** meshes. Heroine parts
   start at Manaka **244**, Nene **904**, Rinko **1519**.
3. Face, hands, and default body share one **254-bone** rig. Bone **ID** is
   not skeleton **index**. MOT clips and hair YAML key off the ID.
4. `SMES` vertices are 64 bytes. Each draw has its own `BONI` palette of
   skeleton indices. After the bound vec4 sits an 11-float frame.
5. `MOT` clips live in separate packages (2207 clips). Tracks key off bone
   ID. Translations are absolute. Rotations are radians.
6. `MANM` is curve animation. Heroine head files are 168 bytes. `m_head_01`
   is a 40-frame toggle, id **49**.
7. Fashion tables are pkg **87** `FSP` rows: cloth 18 bytes, hair 5, leg 10,
   item 13.
8. `pe unpack` misses compressed model SERI. `pe repack` cannot rebuild
   SMES. `rebuild_smes()` re-emits a parsed vanilla blob byte-for-byte.

## Where the models are

| Prefix | Packages | Role |
|--------|----------|------|
| `m_` | 503 | Manaka parts (face, hand, hair, outfits, items) |
| `n_` | 366 | Nene |
| `r_` | 369 | Rinko |
| `i_` | 76 | Shared / item models |
| `map_` / `bg_` | 33 / 20 | Town maps and backgrounds |
| `sd_` | 49 | Super-deformed / effect models |
| other | rest | spots, `so_` props, debug sphere pkg **88** |

| Part | Manaka | Nene | Rinko |
|------|--------|------|-------|
| Face | **244** `m_face` | **904** `n_face` | **1519** `r_face` |
| Hands | **246** `m_hand` | **906** `n_hand` | **1522** `r_hand` |
| Default hair / body | **247** `m_00_000` | **907** `n_00_000` | **1523** `r_00_000` |

A typical heroine package holds:

| Entry | Type | Role |
|-------|------|------|
| `*.mdl` | `MDL ` SERI | Names the bone / mesh / material / texi files |
| `*.bone` | `BONE` | Skeleton |
| `*.smes` | `SMES` | Mesh + skin |
| `*.smat` | `SMAT` | Materials, TEV, PICA LUT commands |
| `Textures__*.texi` | `TEXI` + `TEX ` | Textures (SERI + tiled pixels) |
| `index.yaml` | `YAML` | `model` list; outfits also `cloth` + `hair_length` |
| `*_hair.yaml` / `*_growth.yaml` | `YAML` | Spring bones and hair-length node offsets |
| `*.manm` | `MANM` | Face package only (head curves, 168 bytes) |

`MOT ` animation clips live in **separate** packages. Pkg **2523** is
`m_00000_40.mot` … `_43`. There are 2207 `MOT ` entries.

## MDL descriptor

SERI keys (same binary YAML encoding as TEXI):

- `smdl` — leftover name (`m_face.smdl`); no matching PACK entry
- `bone`, `smes`, `smat` — sibling entry names
- `meshname`, `matname` — integer hashes, one per mesh / material
- `texi` — texture descriptor names, in SMAT unit order

Outfit `index.yaml` points `hair_length` at a growth table whose `node`
fields are **bone IDs**. Example: `m_00_000_growth.yaml` `node: 159` is
bone ID 159 = skeleton index 70.

## BONE layout

```
0x00  'BONE'
0x04  u32 count
0x08  u32 id_table_off      # usually 0x14
0x0C  u32 parent_table_off  # id_table_off + count*4
0x10  u32 record_off        # parent_table_off + count*4
      u32 ids[count]
      i32 parents[count]    # -1 = root
      record[count]         # 36 bytes: 9 floats
        f32 tx, ty, tz      # bind translation
        f32 rx, ry, rz      # bind rotation, radians
        f32 sx, sy, sz      # bind scale (1,1,1 on every heroine bone checked)
```

File size is `record_off + count*36`. Debug sphere pkg 88: 2 bones, 108
bytes. Map tiles: 1 bone, 64 bytes. Every Manaka / Nene / Rinko face, hand,
and outfit checked: **254 bones, 11196 bytes**.

### Heroine skeleton

- One root: index 0, ID 10.
- Pelvis: index **2**, ID **12**. Bind `T.y` is stature: Manaka **80.91**,
  Nene **82.96**, Rinko **75.67**.
- IDs are a global namespace (**10..322** on Manaka and Rinko). MOT clips
  and hair YAML key off the ID.
- Manaka face / hand / body share the same ID table and parent tree. Bind
  poses differ (face vs body: 95 of 254 records).
- Nene uses the same parent tree, but one ID slot differs: Manaka ID **148**
  vs Nene ID **918**. A Nene mesh on a Manaka skeleton needs that ID remapped.
- Skirt roots sit on the pelvis: indices 6..11, IDs 303, 307, 311, 314, 317, 320.
- Left fingers: indices 49..63, IDs 137..151. Right fingers: indices 210..224,
  IDs 274..288. Bind finger `R.z` is about ±1.7 rad.

`python tools/dump_nlpp_model.py bones m_face` prints the full tree.

## SMES layout

```
0x00  'SMES'
0x04  u32 tail_off          # bone-ID table at end of file
0x08  u32 mesh_count
0x0C  mesh descriptor[mesh_count], 0x20 bytes each:
        u32 vec4_count      # 1 on every mesh checked
        u32 vec4_off
        u32 attr_count      # 7 on every mesh checked
        u32 vertex_count
        u32 vertex_off
        u32 draw_off
        u32 render_priority
        u32 material_index
```

At `vec4_off`: 16-byte bound, then a 44-byte frame (11 floats), then the
vertex buffer. `attr_count` 7 is the vertex attribute count (position,
normal, tangent, UV, bone indices, weights, plus one more slot).

```
f32 cx, cy, cz, w     # center; w is 1.0 on most heroine meshes, 0 on the
                      # debug sphere, and negative on some body / map meshes
f32 frame[11]         # column-major 3x3, then two extents
  col0, col1          # unit length and orthogonal on every mesh checked
  col2                # stored un-normalized
  f32 ext0, ext1      # extents along col0 / col1 on m_face meshes 0,2,3 and m_hand
```

Verified sample, `m_face` mesh 0: `ext = (7.582, 4.793)`, `|col2| = 13.729`
= AABB size X. The same extent match holds for `m_hand`. Body / map meshes
store the same 11 floats; the extent match is still open there. A writer
should copy or recompute this block from the edited vertices.

Vertex stride is **64** on every mesh checked:

| Offset | Size | Field |
|--------|------|--------|
| 0 | 12 | position xyz |
| 12 | 12 | normal |
| 24 | 12 | tangent |
| 36 | 8 | UV |
| 44 | 4 | palette indices, `u8[4]` |
| 48 | 16 | weights, `f32[4]`, sum ≈ 1 |

Draw stream at `draw_off`, repeated:

```
'SKIN' u32 len=4   u32 mode     # 0 rigid, 1 smooth (4 weights)
'BONI' u32 len     u16 n, u16 skeleton_index[n]
'IDX ' u32 len     u16 0, u16 index_count, u16 indices[index_count]
```

A mesh is a list of these draws. Each draw has its **own** bone palette.
Vertex palette bytes index **into that draw's BONI list**. BONI values are
skeleton indices (`0 .. count-1`). Hand draws already list skeleton indices
49..63 and 210..224, so Ohana's depth-first remap is not applied here.

Tail at `tail_off`: `u32 count` then `u32 ids[count]`. Same ID **set** as
the BONE table, sorted by ID.

`m_face` pkg 244: 4 meshes, 170+856+170+118 verts.

## SMAT layout

```
'SMAT' u32 material_count
u32 offset[material_count]
chunks: 'STAT' 'MATC' 'TEXU' 'COMB' 'LUTS' 'DUMP' [ 'SHADER' ]
```

- `STAT` — alpha test. Word at +4 is PICA alpha-test config (`0x100` = off).
- `MATC` — 11 colors, stored **A,R,G,B**.
- `TEXU` — unit count, then per unit: texi index, border color,
  min/mag/wrapU/wrapV, two zero u32s.
- `COMB` — TEV stages.
- `LUTS` / `DUMP` — lighting LUTs; DUMP is a short PICA200 command stream.

`m_face` has 4 materials. Eyes use texi 0..2; face uses `m_face_col` plus
`m_face_02`.

## MOT layout

```
0x00  'MOT '
0x04  u32 0
0x08  u32 track_count
0x0C  u32 bone_id_table_off     # u32 bone ID per track, usually at end of file
0x10  u32 duration              # last key time; m_00010_40 = 70
0x14  u32 pool_a_off            # 3-float entries: value, tangent, tangent
0x18  u32 pool_b_off            # 1-float entries
0x1C  u32 record_off[track_count]
```

Each record:

```
u16 key_count
u16 channel_mask                # bits 8..0
u16 time[key_count]
pad to 4 bytes
u32 ref[key_count * channel_count]
```

Channel bits, consumed high to low:

| Bit | Component |
|-----|-----------|
| 8 / 7 / 6 | T.x / T.y / T.z |
| 5 / 4 / 3 | R.x / R.y / R.z |
| 2 / 1 / 0 | S.x / S.y / S.z |

`ref & 0x80000000` → pool B, index `ref & 0x7FFFFFFF`, one float.
Otherwise pool A, byte offset `pool_a + ref * 12`; the **value** is the
first of the three floats. Record size is
`4 + key_count*2 + pad + 4*key_count*nch`. Checked on all 60 tracks of
`m_00010_40`.

Verified samples:

- `m_00010_40` track 0 is bone ID **12** (pelvis). First key
  `T ≈ (7.48, 80.13, -4.28)` against bind `T.y = 80.91`. Translations are
  absolute.
- Skirt layer `m_skirt_000` (pkg **3585**) track 0 is ID **303**.
  `T.y/T.z = (12.0, -2.8002)`, matching skeleton index 6 bind pose.
- Rotations are radians. Local matrix order that keeps large pelvis turns
  upright is `Rz * Ry * Rx`.

Idle loops are four files: `_40` → `_41` → `_42` → `_43`. A `_skirt` clip
in the same package is the skirt overlay for that body clip.

```bash
python tools/dump_nlpp_model.py mot m_00010_40
```

## MANM layout

Seven `MANM` entries:

| File | Package | Size |
|------|---------|------|
| `m_head_01.manm` | **244** | 168 |
| `n_head_01.manm` | **904** | 168 |
| `r_head_01.manm` | **1519** | 168 |
| `m_seikou_effect.manm` | **5765** | 220 |
| `bg_move04_{a,b,c}.manm` | **224** | 428 |

Curve animation. The heroine head files are not a second skeleton.

```
0x00  'MANM'
0x04  u32 unk
0x08  u32 1
0x0C  u32 track_count
0x10  u32 curve_off
0x14  track[track_count]: u32 id, u32 channel_count, u32 command_off
```

Each channel at `command_off`:

```
u32 tag          # 0xF00000xx
u32 key_count
u32 key_index[key_count]
```

Keys at `curve_off`, 16 bytes each: `f32 time, value, tangent_in, tangent_out`.

Verified sample, `m_head_01`: id **49**, two channels, keys
`(0,0) (20,1) (40,0)` and `(0,1) (20,0) (40,1)` — a 40-frame toggle.
Nene / Rinko use ids **1029** / **1122**. Those ids sit outside the bone
ID space.

```bash
python tools/dump_nlpp_model.py manm m_head_01
```

## Fashion FSP tables (pkg 87)

Ten `FSP ` files. The payload has no `FSP ` magic.

| File | Record | Count (m / n / r) |
|------|--------|-------------------|
| `fashion_cloth_param_{m,n,r}.fsp` | 6-byte header of 3×`u16`, then 18-byte / 9×`u16` rows | 347 / 354 / 352 |
| `fashion_hair_param_{m,n,r}.fsp` | 5-byte rows | 60 / 59 / 59 |
| `fashion_leg_param_{m,n,r}.fsp` | 10-byte rows | 177 / 139 / 135 |
| `fashion_item_param.fsp` | 13-byte rows | 728 |

Manaka cloth header is `(194, 184, 39)`. First rows start at id **77**.
`0xFFFF` is the empty sentinel. Hair rows look like
`(index, bank, slot, a, b)` with `a ∈ {1,2}` and `b ∈ {0,1,2}`. Item rows
start with a `u16` id `0..727`. The tables are fully sliced. Column names
past the record size are still only partly known.

```bash
python tools/dump_nlpp_model.py fsp
```

## SMES writer

`pe repack` cannot rebuild a SMES package. A writer has to emit, in order:

1. `SMES` header and one 0x20 descriptor per mesh.
2. Per mesh: 16-byte bound, 44-byte frame, `vertex_count * 64` bytes, then
   the `SKIN` / `BONI` / `IDX ` draw stream.
3. Tail: `u32 count` + ID-sorted bone IDs.
4. Same-size PACK splice into live `img.bin`. Growing a slot still needs an
   in-order rewrite.

`rebuild_smes()` re-emits a parsed blob and matches vanilla `m_face`,
`m_hand`, `m_00_000`, the debug sphere, and `map_00_00`. An edited mesh
must also rewrite the bound / frame from the new vertices and keep BONI
values as skeleton indices.

## What replacement and optimization need

A drop-in heroine part has to keep:

1. The 254-bone ID table and parent tree (Nene's ID 918 exception).
2. SMES BONI lists as skeleton indices, with per-draw palettes.
3. Vertex weights that still sum to 1.
4. MOT / hair YAML IDs, if the part is animated or spring-driven.
5. Same-size package splice rules if the edit goes back into `img.bin`.

Useful first optimizations, once a splice path exists: merge draws that
share a palette, drop unused bones from a part's BONI lists, and keep the
shared 254-bone rig so existing MOT clips still bind.

## Still open

- Name every FSP field (cloth `u16` columns, hair / leg / item bytes).
- Confirm the SMES frame extents on body / map meshes that do not match
  `m_face` / `m_hand`.
- A splice path that writes an edited SMES back into `img.bin`.
