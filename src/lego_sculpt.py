"""V3 Micro-Brick Voxel Sculpture Engine (LEGOLAND / LEGO Movie micro-brick realism).

Converts smooth 3D anatomical Signed Distance Fields (SDFs) into crisp, greedy-merged
micro-LEGO bricks & plates (micro-stud pitch MP = 0.032m, plate height MH = 0.020m)
complete with micro-seams, edge bevels, and raised cylindrical micro-studs on every
exposed top surface — batched cleanly into a single multi-material Blender Mesh per
articulated body part so thousands of micro-bricks render fast on RTX 4050!
"""
from __future__ import annotations

import math
from typing import Callable

import bmesh
import bpy
from mathutils import Vector

from src.lego_materials import get_lego_material

# Micro-brick scale (2.5x finer than standard V1/V2 bricks -> realistic organic LEGO sculptures!)
MP = 0.032           # micro-stud pitch (X, Y)
MH = 0.022           # micro-plate layer height (Z)
M_SEAM = 0.0008      # fine dark seam gap between adjacent micro-bricks
M_STUD_R = 0.0098    # micro-stud radius (~0.306 * MP)
M_STUD_H = 0.0068    # micro-stud height


def sdf_ellipsoid(p: tuple[float, float, float], c: tuple[float, float, float], r: tuple[float, float, float]) -> float:
    dx = (p[0] - c[0]) / max(r[0], 1e-5)
    dy = (p[1] - c[1]) / max(r[1], 1e-5)
    dz = (p[2] - c[2]) / max(r[2], 1e-5)
    k0 = math.sqrt(dx * dx + dy * dy + dz * dz)
    if k0 < 1e-6:
        return -min(r)
    k1 = math.sqrt((dx / r[0]) ** 2 + (dy / r[1]) ** 2 + (dz / r[2]) ** 2)
    return k0 * (k0 - 1.0) / max(k1, 1e-5)


def sdf_capsule(
    p: tuple[float, float, float],
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    ra: float,
    rb: float | None = None,
) -> float:
    """Tapered 3D capsule SDF from point `a` (radius `ra`) to `b` (radius `rb`)."""
    rb = ra if rb is None else rb
    pax, pay, paz = p[0] - a[0], p[1] - a[1], p[2] - a[2]
    bax, bay, baz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    ba2 = bax * bax + bay * bay + baz * baz
    h = max(0.0, min(1.0, (pax * bax + pay * bay + paz * baz) / max(ba2, 1e-6)))
    dx = pax - bax * h
    dy = pay - bay * h
    dz = paz - baz * h
    rad = ra + (rb - ra) * h
    return math.sqrt(dx * dx + dy * dy + dz * dz) - rad


def sdf_box(p: tuple[float, float, float], c: tuple[float, float, float], half: tuple[float, float, float], rad: float = 0.0) -> float:
    qx = abs(p[0] - c[0]) - half[0]
    qy = abs(p[1] - c[1]) - half[1]
    qz = abs(p[2] - c[2]) - half[2]
    ox, oy, oz = max(qx, 0.0), max(qy, 0.0), max(qz, 0.0)
    return math.sqrt(ox * ox + oy * oy + oz * oz) + min(max(qx, qy, qz), 0.0) - rad


def smin(a: float, b: float, k: float = 0.04) -> float:
    """Smooth polynomial union so anatomical dino/tree/cloud shapes blend organically before voxelizing."""
    h = max(k - abs(a - b), 0.0) / max(k, 1e-5)
    return min(a, b) - h * h * k * 0.25


def _append_beveled_micro_box(
    bm: bmesh.types.BMesh,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    mat_idx: int,
) -> None:
    """Append a crisp chamfered LEGO brick rectangle with recessed micro-seams into `bm`."""
    # Inset by M_SEAM on XY and tiny 0.0003 on Z so horizontal brick layers catch light!
    xa, xb = x0 + M_SEAM, x1 - M_SEAM
    ya, yb = y0 + M_SEAM, y1 - M_SEAM
    za, zb = z0 + 0.0003, z1 - 0.0003
    if xb <= xa or yb <= ya or zb <= za:
        return

    # Slight top/bottom lip chamfer for authentic ABS specular highlights without heavy bevel ops
    ch = min(0.0014, (xb - xa) * 0.12, (yb - ya) * 0.12, (zb - za) * 0.18)
    # 8 main corner verts (fast crisp beveled-look brick box via 12-face top/bot inset cap)
    v_b = [
        bm.verts.new((xa, ya, za)),
        bm.verts.new((xb, ya, za)),
        bm.verts.new((xb, yb, za)),
        bm.verts.new((xa, yb, za)),
    ]
    v_t0 = [
        bm.verts.new((xa, ya, zb - ch)),
        bm.verts.new((xb, ya, zb - ch)),
        bm.verts.new((xb, yb, zb - ch)),
        bm.verts.new((xa, yb, zb - ch)),
    ]
    v_t1 = [
        bm.verts.new((xa + ch, ya + ch, zb)),
        bm.verts.new((xb - ch, ya + ch, zb)),
        bm.verts.new((xb - ch, yb - ch, zb)),
        bm.verts.new((xa + ch, yb - ch, zb)),
    ]

    faces = [
        bm.faces.new((v_b[3], v_b[2], v_b[1], v_b[0])),  # bottom
        bm.faces.new((v_t1[0], v_t1[1], v_t1[2], v_t1[3])),  # top cap
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(bm.faces.new((v_b[i], v_b[j], v_t0[j], v_t0[i])))  # side wall
        f_cham = bm.faces.new((v_t0[i], v_t0[j], v_t1[j], v_t1[i]))     # top bevel highlight rim!
        f_cham.smooth = True
        f_cham.material_index = mat_idx

    for f in faces:
        f.smooth = False
        f.material_index = mat_idx


def _append_micro_stud(
    bm: bmesh.types.BMesh,
    cx: float,
    cy: float,
    base_z: float,
    mat_idx: int,
    stud_r: float,
    stud_h: float,
    segs: int = 10,
) -> None:
    """Append a lightweight beveled cylindrical LEGO micro-stud."""
    r0 = stud_r
    r1 = stud_r * 0.86
    z0 = base_z - 0.0005
    z1 = base_z + stud_h * 0.78
    z2 = base_z + stud_h

    ring0, ring1, ring2 = [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ring0.append(bm.verts.new((cx + r0 * ca, cy + r0 * sa, z0)))
        ring1.append(bm.verts.new((cx + r0 * ca, cy + r0 * sa, z1)))
        ring2.append(bm.verts.new((cx + r1 * ca, cy + r1 * sa, z2)))

    for i in range(segs):
        j = (i + 1) % segs
        fs = bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        fs.smooth = True
        fs.material_index = mat_idx
        fb = bm.faces.new((ring1[i], ring1[j], ring2[j], ring2[i]))
        fb.smooth = True
        fb.material_index = mat_idx
    fc = bm.faces.new(ring2)
    fc.smooth = False
    fc.material_index = mat_idx


def sculpt_part_from_sdf(
    name: str,
    bounds_min: tuple[float, float, float],
    bounds_max: tuple[float, float, float],
    eval_fn: Callable[[float, float, float], str | None],
    pitch: float = MP,
    plate_h: float = MH,
    add_studs: bool = True,
    max_run: int = 3,
) -> tuple[bpy.types.Mesh, int]:
    """Sample a 3D anatomical shape onto a micro-LEGO brick grid and build a unified multi-material mesh.

    `eval_fn(x, y, z)` returns a LEGO color name string if `(x, y, z)` is inside the sculpture,
    or `None` if outside. Returns `(bpy.types.Mesh, brick_count)`.
    """
    ix0 = int(math.floor(bounds_min[0] / pitch))
    ix1 = int(math.ceil(bounds_max[0] / pitch))
    iy0 = int(math.floor(bounds_min[1] / pitch))
    iy1 = int(math.ceil(bounds_max[1] / pitch))
    iz0 = int(math.floor(bounds_min[2] / plate_h))
    iz1 = int(math.ceil(bounds_max[2] / plate_h))

    voxels: dict[tuple[int, int, int], str] = {}
    for iz in range(iz0, iz1 + 1):
        wz = (iz + 0.5) * plate_h
        for iy in range(iy0, iy1 + 1):
            wy = (iy + 0.5) * pitch
            for ix in range(ix0, ix1 + 1):
                wx = (ix + 0.5) * pitch
                col = eval_fn(wx, wy, wz)
                if col is not None:
                    voxels[(ix, iy, iz)] = col

    if not voxels:
        raise ValueError(f"sculpt_part_from_sdf({name!r}) produced 0 voxels!")

    # Keep only surface voxels (at least 1 of 6 neighbors empty) -> cuts internal unseen polys by ~70%!
    surface: dict[tuple[int, int, int], str] = {}
    nbrs = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    for k, col in voxels.items():
        ix, iy, iz = k
        if any((ix + dx, iy + dy, iz + dz) not in voxels for dx, dy, dz in nbrs):
            surface[k] = col

    # Build palette index map
    color_order: list[str] = []
    color_to_idx: dict[str, int] = {}
    for col in surface.values():
        if col not in color_to_idx:
            color_to_idx[col] = len(color_order)
            color_order.append(col)

    bm = bmesh.new()
    stud_r = pitch * 0.305
    stud_h = min(plate_h * 0.34, pitch * 0.22)

    # Greedy merge per layer `iz` into authentic staggered LEGO micro-bricks (1x1, 1x2, 1x3, 2x2)!
    # Stagger alternating layers along X vs Y just like real interlocking LEGO brick builds!
    visited: set[tuple[int, int, int]] = set()
    brick_count = 0

    for iz in range(iz0, iz1 + 1):
        layer_coords = [(ix, iy) for (ix, iy, zz) in surface.keys() if zz == iz]
        if not layer_coords:
            continue
        layer_coords.sort()
        stagger_x = (iz % 2 == 0)

        for ix, iy in layer_coords:
            if (ix, iy, iz) in visited:
                continue
            col = surface[(ix, iy, iz)]
            midx = color_to_idx[col]

            # Greedily grow brick along primary axis (up to max_run) then secondary (up to 2)
            dx_len, dy_len = 1, 1
            if stagger_x:
                while dx_len < max_run and (ix + dx_len, iy, iz) in surface and (ix + dx_len, iy, iz) not in visited and surface[(ix + dx_len, iy, iz)] == col:
                    dx_len += 1
                # Optional 2x2 merge if all row cells match
                if dx_len <= 2 and all(
                    (ix + ox, iy + 1, iz) in surface and (ix + ox, iy + 1, iz) not in visited and surface[(ix + ox, iy + 1, iz)] == col
                    for ox in range(dx_len)
                ):
                    dy_len = 2
            else:
                while dy_len < max_run and (ix, iy + dy_len, iz) in surface and (ix, iy + dy_len, iz) not in visited and surface[(ix, iy + dy_len, iz)] == col:
                    dy_len += 1
                if dy_len <= 2 and all(
                    (ix + 1, iy + oy, iz) in surface and (ix + 1, iy + oy, iz) not in visited and surface[(ix + 1, iy + oy, iz)] == col
                    for oy in range(dy_len)
                ):
                    dx_len = 2

            for ox in range(dx_len):
                for oy in range(dy_len):
                    visited.add((ix + ox, iy + oy, iz))

            x0, x1 = ix * pitch, (ix + dx_len) * pitch
            y0, y1 = iy * pitch, (iy + dy_len) * pitch
            z0, z1 = iz * plate_h, (iz + 1) * plate_h
            _append_beveled_micro_box(bm, x0, x1, y0, y1, z0, z1, midx)
            brick_count += 1

            # Add raised cylindrical LEGO micro-studs on every exposed top cell!
            if add_studs:
                for ox in range(dx_len):
                    for oy in range(dy_len):
                        if (ix + ox, iy + oy, iz + 1) not in voxels:
                            _append_micro_stud(
                                bm,
                                (ix + ox + 0.5) * pitch,
                                (iy + oy + 0.5) * pitch,
                                z1 - 0.0003,
                                midx,
                                stud_r,
                                stud_h,
                            )

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for cname in color_order:
        me.materials.append(get_lego_material(cname))
    me.update()
    return me, brick_count


def link_sculpt_object(
    name: str,
    mesh: bpy.types.Mesh,
    collection: bpy.types.Collection,
    loc: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = Vector(loc)
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.scale = Vector(scale)
    if parent is not None:
        obj.parent = parent
    return obj
