"""Procedural instanced LEGO brick primitive generator (Blender 5.3 bmesh)."""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from src.config import BEVEL_W, P, PLATE_H, SEAM_GAP, STUD_H, STUD_R
from src.lego_materials import get_lego_material

_MESH_CACHE: dict[tuple, bpy.types.Mesh] = {}


def clear_mesh_cache() -> None:
    _MESH_CACHE.clear()


def grid_to_world(gx: float, gy: float, gp: float) -> tuple[float, float, float]:
    """Convert LEGO grid coordinates (studs X, studs Y, plates Z) to meters."""
    return (gx * P, gy * P, gp * PLATE_H)


def _add_stud(bm: bmesh.types.BMesh, cx: float, cy: float, base_z: float, segs: int = 16) -> None:
    """Append a beveled LEGO stud cylinder with subtle embossed top rim."""
    r_outer = STUD_R
    r_bevel = STUD_R - 0.0022
    r_inner = STUD_R * 0.62
    z0 = base_z - 0.0005  # tiny overlap into brick top to prevent hairline light leaks
    z1 = base_z + STUD_H - 0.0022
    z2 = base_z + STUD_H
    z_rim = base_z + STUD_H + 0.0009

    ring0, ring1, ring2, ring_in = [], [], [], []
    for i in range(segs):
        ang = 2.0 * math.pi * i / segs
        ca, sa = math.cos(ang), math.sin(ang)
        ring0.append(bm.verts.new((cx + r_outer * ca, cy + r_outer * sa, z0)))
        ring1.append(bm.verts.new((cx + r_outer * ca, cy + r_outer * sa, z1)))
        ring2.append(bm.verts.new((cx + r_bevel * ca, cy + r_bevel * sa, z2)))
        ring_in.append(bm.verts.new((cx + r_inner * ca, cy + r_inner * sa, z_rim)))

    center_v = bm.verts.new((cx, cy, z2))

    for i in range(segs):
        j = (i + 1) % segs
        f_side = bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        f_side.smooth = True
        f_bev = bm.faces.new((ring1[i], ring1[j], ring2[j], ring2[i]))
        f_bev.smooth = True
        f_rim = bm.faces.new((ring2[i], ring2[j], ring_in[j], ring_in[i]))
        f_rim.smooth = False
        f_cap = bm.faces.new((ring_in[i], ring_in[j], center_v))
        f_cap.smooth = False


def _add_stud_grid(bm: bmesh.types.BMesh, sx: int, sy: int, top_z: float) -> None:
    for ix in range(sx):
        cx = (ix - (sx - 1) * 0.5) * P
        for iy in range(sy):
            cy = (iy - (sy - 1) * 0.5) * P
            _add_stud(bm, cx, cy, top_z)


def _bevel_solid(bm: bmesh.types.BMesh, width: float = BEVEL_W, segs: int = 2) -> None:
    bm.edges.ensure_lookup_table()
    edges = list(bm.edges)
    if not edges:
        return
    res = bmesh.ops.bevel(
        bm,
        geom=edges,
        offset=width,
        offset_type="OFFSET",
        segments=segs,
        profile=0.5,
        affect="EDGES",
        clamp_overlap=True,
    )
    bevel_faces = set(res.get("faces", []))
    for f in bm.faces:
        f.smooth = f in bevel_faces


def _build_box_bm(wx: float, wy: float, hz: float) -> bmesh.types.BMesh:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(wx, wy, hz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, hz * 0.5), verts=bm.verts)
    _bevel_solid(bm, BEVEL_W, 2)
    return bm


def _build_extruded_profile_x(
    profile_yz: list[tuple[float, float]], wx: float
) -> bmesh.types.BMesh:
    """Extrude a 2D (y, z) polygon along X from -wx/2 to +wx/2 and bevel it."""
    bm = bmesh.new()
    v_left = [bm.verts.new((-wx * 0.5, y, z)) for (y, z) in profile_yz]
    v_right = [bm.verts.new((wx * 0.5, y, z)) for (y, z) in profile_yz]
    bm.faces.new(list(reversed(v_left)))
    bm.faces.new(v_right)
    n = len(profile_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_left[i], v_left[j], v_right[j], v_right[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _bevel_solid(bm, BEVEL_W * 0.85, 2)
    return bm


def _build_cylinder_bm(
    radius: float, hz: float, segs: int = 24, top_radius: float | None = None
) -> bmesh.types.BMesh:
    bm = bmesh.new()
    r2 = radius if top_radius is None else top_radius
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=radius,
        radius2=r2,
        depth=hz,
    )
    bmesh.ops.translate(bm, vec=(0.0, 0.0, hz * 0.5), verts=bm.verts)
    bm.edges.ensure_lookup_table()
    # Bevel only top and bottom circular rims
    rim_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4
    ]
    if rim_edges:
        bmesh.ops.bevel(
            bm,
            geom=rim_edges,
            offset=min(BEVEL_W, hz * 0.2),
            offset_type="OFFSET",
            segments=2,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    for f in bm.faces:
        f.smooth = abs(f.normal.z) < 0.92
    return bm


def _build_brick_bmesh(kind: str, sx: int, sy: int, plates: int, studs: bool) -> bmesh.types.BMesh:
    wx = sx * P - 2.0 * SEAM_GAP
    wy = sy * P - 2.0 * SEAM_GAP
    hz = plates * PLATE_H

    if kind == "brick":
        bm = _build_box_bm(wx, wy, hz)
        if studs:
            _add_stud_grid(bm, sx, sy, hz)
        return bm

    if kind == "tile":
        # Smooth flat LEGO tile with tiny bottom undercut lip
        bm = _build_box_bm(wx, wy, hz)
        return bm

    if kind in ("round", "cylinder"):
        rad = min(sx, sy) * P * 0.5 - SEAM_GAP
        bm = _build_cylinder_bm(rad, hz, segs=24)
        if studs:
            if min(sx, sy) == 1:
                _add_stud(bm, 0.0, 0.0, hz)
            else:
                _add_stud_grid(bm, sx, sy, hz)
        return bm

    if kind == "slope45":
        # Flat stud row along -Y (1 stud wide if sy >= 2), sloping down toward +Y
        y0, y1 = -wy * 0.5, wy * 0.5
        flat_depth = min(P - SEAM_GAP, wy * 0.48) if sy >= 2 else wy * 0.28
        lip_h = min(0.010, hz * 0.22)
        profile = [
            (y0, 0.0),
            (y1, 0.0),
            (y1, lip_h),
            (y0 + flat_depth, hz),
            (y0, hz),
        ]
        bm = _build_extruded_profile_x(profile, wx)
        if studs and sy >= 2:
            cy = -((sy - 1) * 0.5) * P
            for ix in range(sx):
                cx = (ix - (sx - 1) * 0.5) * P
                _add_stud(bm, cx, cy, hz)
        return bm

    if kind == "cheese":
        # Classic sharp 1x1 (or sx x sy) LEGO cheese slope, no studs
        y0, y1 = -wy * 0.5, wy * 0.5
        lip_h = min(0.008, hz * 0.18)
        profile = [
            (y0, 0.0),
            (y1, 0.0),
            (y1, lip_h),
            (y0 + 0.005, hz),
            (y0, hz),
        ]
        return _build_extruded_profile_x(profile, wx)

    if kind == "curved":
        # LEGO convex curved slope with 8-segment quarter-arch profile
        y0, y1 = -wy * 0.5, wy * 0.5
        lip_h = min(0.010, hz * 0.22)
        profile = [(y0, 0.0), (y1, 0.0), (y1, lip_h)]
        steps = 8
        for k in range(1, steps + 1):
            t = k / steps
            ang = t * (math.pi * 0.5)
            py = y0 + math.cos(ang) * wy
            pz = lip_h + math.sin(ang) * (hz - lip_h)
            profile.append((py, pz))
        bm = _build_extruded_profile_x(profile, wx)
        for f in bm.faces:
            if abs(f.normal.x) < 0.5 and f.normal.z > 0.05 and f.normal.y > 0.05:
                f.smooth = True
        return bm

    if kind == "inv_slope":
        # Inverted slope: narrow bottom at -Y, full studded top across Y
        y0, y1 = -wy * 0.5, wy * 0.5
        bot_depth = min(P - SEAM_GAP, wy * 0.45) if sy >= 2 else wy * 0.35
        top_lip = min(0.012, hz * 0.24)
        profile = [
            (y0, 0.0),
            (y0 + bot_depth, 0.0),
            (y1, hz - top_lip),
            (y1, hz),
            (y0, hz),
        ]
        bm = _build_extruded_profile_x(profile, wx)
        if studs:
            _add_stud_grid(bm, sx, sy, hz)
        return bm

    if kind in ("wedge_l", "wedge_r"):
        # Angled LEGO wedge plate for organic brick canopies, tails, and snouts
        x0, x1 = -wx * 0.5, wx * 0.5
        y0, y1 = -wy * 0.5, wy * 0.5
        cut_x = max(P - 2.0 * SEAM_GAP, wx * 0.45)
        if kind == "wedge_l":
            pts = [(x0, y0), (x1, y0), (x1, y1), (x1 - cut_x, y1)]
        else:
            pts = [(x0, y0), (x1, y0), (x0 + cut_x, y1), (x0, y1)]
        bm = bmesh.new()
        v_bot = [bm.verts.new((px, py, 0.0)) for (px, py) in pts]
        v_top = [bm.verts.new((px, py, hz)) for (px, py) in pts]
        bm.faces.new(list(reversed(v_bot)))
        bm.faces.new(v_top)
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((v_bot[i], v_bot[j], v_top[j], v_top[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        _bevel_solid(bm, BEVEL_W * 0.85, 2)
        if studs:
            for ix in range(sx):
                cx = (ix - (sx - 1) * 0.5) * P
                for iy in range(sy):
                    cy = (iy - (sy - 1) * 0.5) * P
                    # Keep studs strictly inside the wedge polygon
                    u = (cy - y0) / max(wy, 1e-5)
                    if kind == "wedge_l":
                        min_x = x0 + u * (wx - cut_x)
                        inside = cx >= min_x + STUD_R * 0.5
                    else:
                        max_x = x1 - u * (wx - cut_x)
                        inside = cx <= max_x - STUD_R * 0.5
                    if inside:
                        _add_stud(bm, cx, cy, hz)
        return bm

    if kind == "cone":
        # 1x1 LEGO cone (flame, claw tip, horn)
        rad_bot = P * 0.5 - SEAM_GAP
        rad_top = STUD_R + 0.002
        bm = _build_cylinder_bm(rad_bot, hz, segs=20, top_radius=rad_top)
        if studs:
            _add_stud(bm, 0.0, 0.0, hz)
        return bm

    if kind == "grass":
        # Authentic LEGO Plant Grass Stem (base cylinder + 3 angled rigid plastic blades)
        bm = bmesh.new()
        # Base stem cylinder
        base_h = PLATE_H * 0.9
        res_base = bmesh.ops.create_cone(
            bm, cap_ends=True, segments=12, radius1=0.015, radius2=0.014, depth=base_h
        )
        bmesh.ops.translate(bm, vec=(0.0, 0.0, base_h * 0.5), verts=res_base["verts"])

        blade_h = max(hz, PLATE_H * 3.0)
        for k in range(3):
            ang = k * (2.0 * math.pi / 3.0) + 0.25
            # Build tapered curved rigid blade from 4 cross-sections
            segs_b = 4
            ring_verts = []
            for s in range(segs_b + 1):
                t = s / segs_b
                radial_out = 0.007 + 0.044 * (t ** 1.35)
                z = base_h * 0.7 + blade_h * t
                w = 0.013 * (1.0 - 0.65 * t)
                thick = 0.0055 * (1.0 - 0.35 * t)
                ca, sa = math.cos(ang), math.sin(ang)
                tx, ty = -sa, ca
                cx, cy = radial_out * ca, radial_out * sa
                pts = [
                    (cx + tx * w - ca * thick, cy + ty * w - sa * thick, z),
                    (cx - tx * w - ca * thick, cy - ty * w - sa * thick, z),
                    (cx - tx * w + ca * thick, cy - ty * w + sa * thick, z),
                    (cx + tx * w + ca * thick, cy + ty * w + sa * thick, z),
                ]
                ring_verts.append([bm.verts.new(p) for p in pts])
            for s in range(segs_b):
                r0, r1 = ring_verts[s], ring_verts[s + 1]
                for c in range(4):
                    cn = (c + 1) % 4
                    f = bm.faces.new((r0[c], r0[cn], r1[cn], r1[c]))
                    f.smooth = False
            bm.faces.new(ring_verts[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return bm

    if kind == "flower":
        # Authentic LEGO Plate Round 1x1 Flower (5 rounded plastic petals + center stud)
        bm = bmesh.new()
        petal_h = PLATE_H
        res_hub = bmesh.ops.create_cone(
            bm, cap_ends=True, segments=16, radius1=0.026, radius2=0.026, depth=petal_h
        )
        bmesh.ops.translate(bm, vec=(0.0, 0.0, petal_h * 0.5), verts=res_hub["verts"])
        for k in range(5):
            ang = k * (2.0 * math.pi / 5.0)
            px = math.cos(ang) * 0.024
            py = math.sin(ang) * 0.024
            res_p = bmesh.ops.create_cone(
                bm, cap_ends=True, segments=12, radius1=0.017, radius2=0.016, depth=petal_h * 0.92
            )
            bmesh.ops.translate(bm, vec=(px, py, petal_h * 0.46), verts=res_p["verts"])
        for f in bm.faces:
            f.smooth = abs(f.normal.z) < 0.9
        if studs:
            _add_stud(bm, 0.0, 0.0, petal_h)
        return bm

    if kind == "dome":
        # LEGO 2x2 dome / mushroom cap (stepped beveled hemisphere with top stud)
        rad = min(sx, sy) * P * 0.5 - SEAM_GAP
        bm = bmesh.new()
        segs = 24
        rings = 6
        ring_list = []
        for r_idx in range(rings + 1):
            t = r_idx / rings
            phi = t * (math.pi * 0.48)
            rr = max(STUD_R * 1.05, rad * math.cos(phi))
            zz = hz * math.sin(phi)
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
            ring_list.append(ring)
        # Bottom cap
        bm.faces.new(list(reversed(ring_list[0])))
        # Dome rings
        for r_idx in range(rings):
            r0, r1 = ring_list[r_idx], ring_list[r_idx + 1]
            for i in range(segs):
                j = (i + 1) % segs
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                f.smooth = True
        # Top cap
        bm.faces.new(ring_list[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if studs:
            _add_stud(bm, 0.0, 0.0, hz)
        return bm

    if kind == "wheel":
        # LEGO toy wheel with chunky treaded cylinder along X axle
        rad = P * 0.46 * max(1, sx)
        width = P * 0.55
        bm = bmesh.new()
        res = bmesh.ops.create_cone(
            bm, cap_ends=True, segments=20, radius1=rad, radius2=rad, depth=width
        )
        bmesh.ops.rotate(
            bm,
            cent=(0.0, 0.0, 0.0),
            matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"),
            verts=res["verts"],
        )
        # Inner protruding hub pin (centered at z=0 axle so wheels spin in place without orbiting!)
        res_hub = bmesh.ops.create_cone(
            bm, cap_ends=True, segments=14, radius1=rad * 0.48, radius2=rad * 0.48, depth=width + 0.008
        )
        bmesh.ops.rotate(
            bm,
            cent=(0.0, 0.0, 0.0),
            matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"),
            verts=res_hub["verts"],
        )
        for f in bm.faces:
            f.smooth = abs(f.normal.x) < 0.9
        return bm

    raise ValueError(f"Unsupported LEGO brick kind: {kind}")


def get_brick_mesh(
    kind: str, sx: int = 1, sy: int = 1, plates: int = 3, studs: bool = True
) -> bpy.types.Mesh:
    """Return a cached, instanced LEGO mesh data-block for the requested geometry."""
    key = (kind, int(sx), int(sy), int(plates), bool(studs))
    if key in _MESH_CACHE:
        me = _MESH_CACHE[key]
        try:
            _ = me.name
            return me
        except ReferenceError:
            del _MESH_CACHE[key]

    mesh_name = f"LEGO_Mesh_{kind}_{sx}x{sy}_p{plates}_{'S' if studs else 'T'}"
    existing = bpy.data.meshes.get(mesh_name)
    if existing is not None:
        _MESH_CACHE[key] = existing
        return existing

    bm = _build_brick_bmesh(kind, int(sx), int(sy), int(plates), bool(studs))
    me = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(me)
    bm.free()
    me.update()
    _MESH_CACHE[key] = me
    return me


def place_brick(
    collection: bpy.types.Collection,
    kind: str,
    color_name: str,
    gx: float,
    gy: float,
    gp: float,
    sx: int = 1,
    sy: int = 1,
    plates: int = 3,
    studs: bool = True,
    rot_z_deg: float = 0.0,
    rot_x_deg: float = 0.0,
    rot_y_deg: float = 0.0,
    parent: bpy.types.Object | None = None,
    name: str | None = None,
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> bpy.types.Object:
    """Instantiate a brick mesh into `collection` at LEGO grid `(gx, gy, gp)`."""
    me = get_brick_mesh(kind, sx=sx, sy=sy, plates=plates, studs=studs)
    obj_name = name or f"B_{kind}_{color_name}"
    obj = bpy.data.objects.new(obj_name, me)
    collection.objects.link(obj)

    mat = get_lego_material(color_name)
    # Assign material at OBJECT slot level so one shared mesh can take many LEGO colors!
    if len(obj.material_slots) == 0:
        me.materials.append(None)
    obj.material_slots[0].link = "OBJECT"
    obj.material_slots[0].material = mat

    obj.location = Vector(grid_to_world(gx, gy, gp))
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = (
        math.radians(rot_x_deg),
        math.radians(rot_y_deg),
        math.radians(rot_z_deg),
    )
    obj.scale = scale
    if parent is not None:
        obj.parent = parent
    return obj
