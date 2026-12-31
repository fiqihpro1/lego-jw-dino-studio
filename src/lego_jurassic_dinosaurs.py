"""V4 Official Smooth Injection-Molded LEGO Jurassic Park / Jurassic World Characters & Props (Blender 5.3)."""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from src.config import P, PLATE_H
from src.lego_bricks import place_brick
from src.lego_characters import _new_collection, _new_empty, _set_vis_recursive, set_trex_expression
from src.lego_jurassic_materials import get_lego_abs_mat, get_printed_lego_mat


def _smooth_mesh(mesh: bpy.types.Mesh) -> None:
    if mesh.polygons:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def _add_subsurf(obj: bpy.types.Object, levels: int = 2) -> None:
    mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod.levels = levels
    mod.render_levels = levels


def _add_bevel(obj: bpy.types.Object, width: float = 0.004, segments: int = 2) -> None:
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(32.0)


def _assign_side_uv(bm: bmesh.types.BMesh, axis_u: str = "Y", axis_v: str = "Z", flip_u: bool = False) -> None:
    """Assign clean planar side-projection UVs so 2K LEGO printed graphics wrap symmetrically with zero stretch."""
    uv_layer = bm.loops.layers.uv.verify()
    ax_map = {"X": 0, "Y": 1, "Z": 2}
    iu, iv = ax_map[axis_u], ax_map[axis_v]

    u_vals = [v.co[iu] for v in bm.verts]
    v_vals = [v.co[iv] for v in bm.verts]
    u0, u1 = min(u_vals), max(u_vals)
    v0, v1 = min(v_vals), max(v_vals)
    du = max(1e-5, u1 - u0)
    dv = max(1e-5, v1 - v0)

    for face in bm.faces:
        for loop in face.loops:
            co = loop.vert.co
            u = (co[iu] - u0) / du
            if flip_u:
                u = 1.0 - u
            v = (co[iv] - v0) / dv
            loop[uv_layer].uv = (u, v)


def _build_lofted_mold(
    name: str,
    col: bpy.types.Collection,
    stations: list[tuple[tuple[float, float, float], float, float, float]],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    uv_axes: tuple[str, str] = ("Y", "Z"),
    flip_u: bool = False,
    n_ring: int = 16,
    subsurf: int = 2,
    cap_ends: bool = True,
) -> bpy.types.Object:
    """Build a sleek, curved injection-molded toy shell loft along spine `stations`:
    Each station = ((cx, cy, cz), rx, rz, boxiness[0=ellipse .. 0.45=crisp molded LEGO facet]).
    """
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []

    for (cx, cy, cz), rx, rz, boxy in stations:
        ring = []
        exp = max(0.45, 1.0 - boxy)  # Superellipse exponent: <1 gives crisp beveled injection-molded flats!
        for i in range(n_ring):
            ang = (i / float(n_ring)) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            sx = math.copysign(abs(ca) ** exp, ca) * rx
            sz = math.copysign(abs(sa) ** exp, sa) * rz
            # Subtle angular LEGO upper brow/snout flat + gentle fuller belly
            if sa > 0.35:
                sz *= 0.96
            ring.append(bm.verts.new((cx + sx, cy, cz + sz)))
        rings.append(ring)

    bm.verts.ensure_lookup_table()
    for si in range(len(rings) - 1):
        r0, r1 = rings[si], rings[si + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    if cap_ends:
        # Smooth quad-pole cap at both ends (cleaner SubSurf than giant n-gon!)
        for end_ring, flip in ((rings[0], True), (rings[-1], False)):
            ctr_co = sum((v.co for v in end_ring), Vector((0, 0, 0))) / len(end_ring)
            # Slight dome push outward along spine
            c_vert = bm.verts.new(ctr_co)
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                if flip:
                    bm.faces.new((end_ring[ni], end_ring[i], c_vert))
                else:
                    bm.faces.new((end_ring[i], end_ring[ni], c_vert))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _assign_side_uv(bm, axis_u=uv_axes[0], axis_v=uv_axes[1], flip_u=flip_u)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)

    obj = bpy.data.objects.new(name, me)
    obj.rotation_mode = "XYZ"
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if subsurf > 0:
        _add_subsurf(obj, levels=subsurf)
    return obj


def _build_limb_mold(
    name: str,
    col: bpy.types.Collection,
    stations: list[tuple[tuple[float, float, float], float, float, float]],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    n_ring: int = 14,
    subsurf: int = 2,
) -> bpy.types.Object:
    """Build a vertical molded limb (thigh / shin / arm) lofted along Z with X/Y cross-sections."""
    bm = bmesh.new()
    rings = []
    for (cx, cy, cz), rx, ry, boxy in stations:
        ring = []
        exp = max(0.45, 1.0 - boxy)
        for i in range(n_ring):
            ang = (i / float(n_ring)) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            sx = math.copysign(abs(ca) ** exp, ca) * rx
            sy = math.copysign(abs(sa) ** exp, sa) * ry
            ring.append(bm.verts.new((cx + sx, cy + sy, cz)))
        rings.append(ring)

    for si in range(len(rings) - 1):
        r0, r1 = rings[si], rings[si + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    for end_ring, flip in ((rings[0], True), (rings[-1], False)):
        ctr_co = sum((v.co for v in end_ring), Vector((0, 0, 0))) / len(end_ring)
        c_vert = bm.verts.new(ctr_co)
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((end_ring[ni], end_ring[i], c_vert) if flip else (end_ring[i], end_ring[ni], c_vert))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _assign_side_uv(bm, axis_u="Y", axis_v="Z")

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)

    obj = bpy.data.objects.new(name, me)
    obj.rotation_mode = "XYZ"
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    if subsurf > 0:
        _add_subsurf(obj, levels=subsurf)
    return obj


def _add_toy_joint_socket(
    name: str,
    col: bpy.types.Collection,
    loc: tuple[float, float, float],
    radius: float,
    depth: float,
    mat_outer: bpy.types.Material,
    mat_pin: bpy.types.Material,
    parent: bpy.types.Object,
    axis: str = "X",
) -> bpy.types.Object:
    """Add authentic LEGO Jurassic World circular mechanical hip/shoulder pin-socket joint collar!"""
    bm = bmesh.new()
    rot = Matrix.Rotation(math.pi * 0.5, 4, "Y") if axis == "X" else (Matrix.Rotation(math.pi * 0.5, 4, "X") if axis == "Y" else Matrix.Identity(4))
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=radius, radius2=radius * 0.94, depth=depth, matrix=rot)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_outer)
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(loc)
    col.objects.link(obj)
    obj.parent = parent
    _add_bevel(obj, width=radius * 0.08, segments=2)

    # Recessed central pin ring
    bm2 = bmesh.new()
    bmesh.ops.create_cone(bm2, cap_ends=True, cap_tris=False, segments=20, radius1=radius * 0.44, radius2=radius * 0.42, depth=depth * 1.12, matrix=rot)
    me2 = bpy.data.meshes.new(f"{name}_Pin")
    bm2.to_mesh(me2)
    bm2.free()
    _smooth_mesh(me2)
    me2.materials.append(mat_pin)
    pin = bpy.data.objects.new(f"{name}_Pin", me2)
    col.objects.link(pin)
    pin.parent = obj
    return obj


def _add_molded_tooth(
    name: str,
    col: bpy.types.Collection,
    loc: tuple[float, float, float],
    radius: float,
    height: float,
    mat: bpy.types.Material,
    parent: bpy.types.Object,
    point_down: bool = True,
) -> bpy.types.Object:
    """Create a smooth glossy molded LEGO dinosaur conical fang tooth."""
    bm = bmesh.new()
    mat_t = Matrix.Rotation(math.pi, 4, "X") if point_down else Matrix.Identity(4)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=radius, radius2=radius * 0.16, depth=height, matrix=mat_t)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(loc)
    obj.rotation_mode = "XYZ"
    col.objects.link(obj)
    obj.parent = parent
    return obj


def _add_molded_dino_foot(
    prefix: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    z_base: float,
    scale: float,
    mat_skin: bpy.types.Material,
    mat_claw: bpy.types.Material,
    sickle_inner: bool = False,
    side_sign: int = 1,
) -> None:
    """Build authentic official LEGO splayed 3-toed molded foot with glossy painted black claws (like 12:26 screenshot!)."""
    # Ankle heel block
    heel_bm = bmesh.new()
    bmesh.ops.create_cube(heel_bm, size=1.0, matrix=Matrix.Diagonal((0.15 * scale, 0.17 * scale, 0.068 * scale, 1.0)))
    me_h = bpy.data.meshes.new(f"{prefix}_Heel")
    heel_bm.to_mesh(me_h)
    heel_bm.free()
    me_h.materials.append(mat_skin)
    heel = bpy.data.objects.new(f"{prefix}_Heel", me_h)
    heel.location = Vector((0.0, -0.02 * scale, z_base + 0.034 * scale))
    col.objects.link(heel)
    heel.parent = parent
    _add_bevel(heel, width=0.012 * scale, segments=2)

    # 3 distinct splayed molded toes extending forward (-Y) + glossy painted black wedge claws!
    toe_specs = [
        (-0.068 * scale, -0.115 * scale, 22.0, 0.044 * scale, 0.135 * scale, False),
        (0.0, -0.135 * scale, 0.0, 0.050 * scale, 0.155 * scale, False),
        (0.068 * scale, -0.115 * scale, -22.0, 0.044 * scale, 0.135 * scale, False),
    ]
    for ti, (tx, ty, yaw_d, tw, tl, _) in enumerate(toe_specs):
        is_sickle = sickle_inner and ((side_sign > 0 and ti == 0) or (side_sign < 0 and ti == 2))
        t_bm = bmesh.new()
        bmesh.ops.create_cube(t_bm, size=1.0, matrix=Matrix.Diagonal((tw, tl, 0.052 * scale, 1.0)))
        t_me = bpy.data.meshes.new(f"{prefix}_Toe{ti}")
        t_bm.to_mesh(t_me)
        t_bm.free()
        t_me.materials.append(mat_skin)
        t_obj = bpy.data.objects.new(f"{prefix}_Toe{ti}", t_me)
        t_obj.location = Vector((tx, ty, z_base + 0.028 * scale + (0.018 * scale if is_sickle else 0.0)))
        t_obj.rotation_euler = (math.radians(-18.0 if is_sickle else 0.0), 0.0, math.radians(yaw_d))
        col.objects.link(t_obj)
        t_obj.parent = parent
        _add_bevel(t_obj, width=0.008 * scale, segments=2)

        # Sharp glossy black painted LEGO claw tip!
        c_bm = bmesh.new()
        rot_c = Matrix.Rotation(math.radians(-78.0 if not is_sickle else -52.0), 4, "X")
        bmesh.ops.create_cone(
            c_bm, cap_ends=True, cap_tris=False, segments=10,
            radius1=tw * 0.56, radius2=tw * 0.10,
            depth=(0.095 if is_sickle else 0.068) * scale,
            matrix=rot_c,
        )
        c_me = bpy.data.meshes.new(f"{prefix}_Claw{ti}")
        c_bm.to_mesh(c_me)
        c_bm.free()
        _smooth_mesh(c_me)
        c_me.materials.append(mat_claw)
        c_obj = bpy.data.objects.new(f"{prefix}_Claw{ti}", c_me)
        c_obj.location = Vector((0.0, -tl * 0.54, -0.005 * scale + (0.016 * scale if is_sickle else 0.0)))
        col.objects.link(c_obj)
        c_obj.parent = t_obj


def _add_back_stud_saddle(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    rot_x_deg: float,
    cols_x: int,
    rows_y: int,
    stud_pitch: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Add official LEGO Jurassic World recessed stud saddle (2x4 studs on Rexy's back!)"""
    root = _new_empty(name, col, loc=loc, parent=parent)
    root.rotation_euler = (math.radians(rot_x_deg), 0.0, 0.0)
    w = cols_x * stud_pitch + 0.016
    l = rows_y * stud_pitch + 0.016
    p_bm = bmesh.new()
    bmesh.ops.create_cube(p_bm, size=1.0, matrix=Matrix.Diagonal((w, l, 0.022, 1.0)))
    p_me = bpy.data.meshes.new(f"{name}_Plate")
    p_bm.to_mesh(p_me)
    p_bm.free()
    p_me.materials.append(mat)
    plate = bpy.data.objects.new(f"{name}_Plate", p_me)
    col.objects.link(plate)
    plate.parent = root
    _add_bevel(plate, width=0.004, segments=2)

    # Embossed crisp cylindrical LEGO studs!
    s_bm = bmesh.new()
    for ix in range(cols_x):
        for iy in range(rows_y):
            sx = (ix - (cols_x - 1) * 0.5) * stud_pitch
            sy = (iy - (rows_y - 1) * 0.5) * stud_pitch
            bmesh.ops.create_cone(
                s_bm, cap_ends=True, cap_tris=False, segments=20,
                radius1=stud_pitch * 0.30, radius2=stud_pitch * 0.295, depth=0.018,
                matrix=Matrix.Translation((sx, sy, 0.019)),
            )
    s_me = bpy.data.meshes.new(f"{name}_Studs")
    s_bm.to_mesh(s_me)
    s_bm.free()
    _smooth_mesh(s_me)
    s_me.materials.append(mat)
    studs = bpy.data.objects.new(f"{name}_Studs", s_me)
    col.objects.link(studs)
    studs.parent = root
    return root


def _build_rexy_trex_v4(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Official Smooth Injection-Molded LEGO Jurassic Park T-Rex ('Rexy' mold 98158/98160!)."""
    mat_body = get_printed_lego_mat("RexyBody", "rexy_body_print.png", roughness=0.20, coat=0.30)
    mat_head = get_printed_lego_mat("RexyHead", "rexy_head_print.png", roughness=0.19, coat=0.32)
    mat_brown = get_lego_abs_mat("RexyBrown", (0.28, 0.20, 0.12), roughness=0.20, coat=0.30)
    mat_dark = get_lego_abs_mat("RexyDark", (0.14, 0.10, 0.07), roughness=0.22, coat=0.24)
    mat_cream = get_lego_abs_mat("RexyCream", (0.68, 0.56, 0.38), roughness=0.21, coat=0.28)
    mat_claw = get_lego_abs_mat("ClawBlack", (0.04, 0.04, 0.05), roughness=0.14, coat=0.45)
    mat_tooth = get_lego_abs_mat("ToothIvory", (0.88, 0.86, 0.78), roughness=0.16, coat=0.38)
    mat_tongue = get_lego_abs_mat("TonguePink", (0.68, 0.24, 0.24), roughness=0.22, coat=0.40)
    mat_white = get_lego_abs_mat("EyeWhite", (0.92, 0.92, 0.90), roughness=0.14, coat=0.42)
    mat_yellow = get_lego_abs_mat("ClawYellow", (0.86, 0.64, 0.10), roughness=0.18, coat=0.34)
    mat_silver = get_lego_abs_mat("TechnicSilver", (0.58, 0.60, 0.64), roughness=0.24, coat=0.25, metallic=0.82)
    mat_red = get_lego_abs_mat("ClawRed", (0.72, 0.14, 0.12), roughness=0.18, coat=0.34)

    root = _new_empty("TRex_Root", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)
    hip_z = 0.58
    body = _new_empty("TRex_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    # 1. Sleek Injection-Molded Sculpted T-Rex Torso (smooth pear-curved dino chest + 2x4 LEGO stud saddle on back!)
    torso_stations = [
        ((0.0, -0.32, 0.24), 0.115, 0.135, 0.16),
        ((0.0, -0.22, 0.22), 0.175, 0.185, 0.18),
        ((0.0, -0.08, 0.16), 0.205, 0.205, 0.20),
        ((0.0, 0.08, 0.08), 0.200, 0.195, 0.20),
        ((0.0, 0.24, 0.04), 0.160, 0.155, 0.18),
        ((0.0, 0.34, 0.03), 0.115, 0.115, 0.14),
    ]
    _build_lofted_mold("Rexy_Torso", col, torso_stations, mat_body, parent=body, uv_axes=("Y", "Z"))

    # Iconic Official LEGO 2x4 Stud Saddle recessed into Rexy's back!
    _add_back_stud_saddle("Rexy_BackStuds", col, body, loc=(0.0, 0.02, 0.32), rot_x_deg=-24.0, cols_x=2, rows_y=4, stud_pitch=0.058, mat=mat_brown)

    # 2. Smooth Articulated 2-Joint Molded Dinosaur Legs with Visible Circular LEGO Hip Pin-Sockets!
    legs, knees = {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(f"TRex_Leg_{tag}", col, loc=(sx * 0.195, 0.04, hip_z), parent=root)
        # Signature circular molded toy hip joint collar!
        _add_toy_joint_socket(f"Rexy_HipJoint_{tag}", col, loc=(sx * 0.032, 0.0, 0.0), radius=0.095, depth=0.065, mat_outer=mat_brown, mat_pin=mat_dark, parent=leg_piv, axis="X")

        # Muscular forward-angled official LEGO T-Rex thigh & curved shin (clean brown ABS plastic, no pale knee stripe!)
        thigh_st = [
            ((0.0, 0.03, 0.09), 0.080, 0.120, 0.22),
            ((0.0, 0.01, -0.02), 0.112, 0.158, 0.24),
            ((0.0, -0.04, -0.14), 0.092, 0.120, 0.24),
            ((0.0, -0.06, -0.23), 0.074, 0.086, 0.22),
        ]
        _build_limb_mold(f"Rexy_Thigh_{tag}", col, thigh_st, mat_brown, parent=leg_piv)

        knee_piv = _new_empty(f"TRex_Knee_{tag}", col, loc=(0.0, -0.05, -0.22), parent=leg_piv)
        shin_st = [
            ((0.0, 0.00, 0.02), 0.072, 0.084, 0.22),
            ((0.0, 0.06, -0.11), 0.064, 0.076, 0.24),
            ((0.0, 0.05, -0.25), 0.058, 0.070, 0.26),
            ((0.0, 0.00, -0.34), 0.072, 0.084, 0.28),
        ]
        _build_limb_mold(f"Rexy_Shin_{tag}", col, shin_st, mat_brown, parent=knee_piv)
        # Splayed 3-toed molded LEGO foot resting flush at z = -0.36 (0.58 - 0.22 - 0.36 = 0.00!)
        _add_molded_dino_foot(f"Rexy_Foot_{tag}", col, knee_piv, z_base=-0.36, scale=1.18, mat_skin=mat_brown, mat_claw=mat_claw, sickle_inner=False, side_sign=sx)

        legs[tag] = leg_piv
        knees[tag] = knee_piv

    # 3. Sculpted S-Curve Molded Neck & Iconic Official LEGO Jurassic Park T-Rex Head!
    neck = _new_empty("TRex_Neck", col, loc=(0.0, -0.24, 0.24), parent=body)
    neck_st = [
        ((0.0, 0.06, -0.02), 0.130, 0.135, 0.16),
        ((0.0, -0.04, 0.08), 0.122, 0.125, 0.18),
        ((0.0, -0.14, 0.18), 0.118, 0.120, 0.18),
    ]
    _build_lofted_mold("Rexy_NeckMold", col, neck_st, mat_body, parent=neck, uv_axes=("Y", "Z"))

    head = _new_empty("TRex_Head", col, loc=(0.0, -0.13, 0.18), parent=neck)
    # Iconic boxy-yet-smooth official LEGO T-Rex upper skull with angled brow crest & tapering flat-top snout!
    skull_st = [
        ((0.0, -0.45, 0.105), 0.068, 0.066, 0.28),  # Rounded flat-topped snout tip
        ((0.0, -0.36, 0.118), 0.102, 0.095, 0.32),  # Nostril bridge
        ((0.0, -0.20, 0.135), 0.128, 0.118, 0.32),  # Mid snout
        ((0.0, -0.06, 0.155), 0.158, 0.138, 0.30),  # Prominent orbital brow hood
        ((0.0, 0.08, 0.142), 0.152, 0.130, 0.26),   # Rear jaw hinge cranium
        ((0.0, 0.16, 0.122), 0.110, 0.098, 0.22),
    ]
    _build_lofted_mold("Rexy_HeadMold", col, skull_st, mat_head, parent=head, uv_axes=("Y", "Z"))

    # Crisp Sculpted Upper Teeth + 1 Detachable Loose Fang!
    tooth_coords = [
        (-0.095, -0.21, 0.028, False), (-0.086, -0.29, 0.032, False), (-0.066, -0.37, 0.038, True),
        (0.066, -0.37, 0.038, False), (0.086, -0.29, 0.032, False), (0.095, -0.21, 0.028, False),
        (-0.032, -0.42, 0.042, False), (0.032, -0.42, 0.042, False),
    ]
    loose_tooth = None
    for ti, (tx, ty, tz, is_loose) in enumerate(tooth_coords):
        t_obj = _add_molded_tooth(
            "TRex_LooseTooth" if is_loose else f"RexyToothU_{ti}",
            col, loc=(tx, ty, tz), radius=0.015, height=0.056, mat=mat_tooth, parent=head, point_down=True,
        )
        if is_loose:
            loose_tooth = t_obj
    assert loose_tooth is not None

    # Hinged Smooth Molded Lower Jaw + Glossy Coral-Pink Tongue + Lower Teeth!
    jaw = _new_empty("TRex_Jaw", col, loc=(0.0, 0.01, 0.035), parent=head)
    jaw_st = [
        ((0.0, -0.41, -0.020), 0.054, 0.034, 0.26),
        ((0.0, -0.30, -0.028), 0.086, 0.046, 0.28),
        ((0.0, -0.14, -0.034), 0.114, 0.054, 0.26),
        ((0.0, 0.02, -0.024), 0.125, 0.058, 0.24),
        ((0.0, 0.09, -0.012), 0.095, 0.046, 0.20),
    ]
    _build_lofted_mold("Rexy_JawMold", col, jaw_st, mat_cream, parent=jaw, uv_axes=("Y", "Z"))
    tongue_st = [
        ((0.0, -0.30, 0.004), 0.036, 0.012, 0.12),
        ((0.0, -0.16, 0.006), 0.058, 0.016, 0.12),
        ((0.0, -0.03, 0.008), 0.062, 0.018, 0.12),
    ]
    _build_lofted_mold("Rexy_Tongue", col, tongue_st, mat_tongue, parent=jaw, subsurf=1)
    for ti, (tx, ty) in enumerate([(-0.072, -0.22), (-0.058, -0.31), (0.058, -0.31), (0.072, -0.22)]):
        _add_molded_tooth(f"RexyToothL_{ti}", col, loc=(tx, ty, 0.018), radius=0.013, height=0.044, mat=mat_tooth, parent=jaw, point_down=False)

    # 4. Expressive Sculpted Brow Ridges (6 Comedy Moods!) + Animated Blink Lids + Pop-Out Cartoon Eyes!
    # The printed yellow vertical-slit eyes are already sharp on Rexy_HeadMold at (~±0.142, -0.065, 0.175);
    # sleek curved molded brow ridges & eyelids animate seamlessly right over the recessed eye sockets!
    expressions: dict[str, list[bpy.types.Object]] = {}
    blink_lids: list[bpy.types.Object] = []

    for sx, tag in ((1, "L"), (-1, "R")):
        bl = _new_empty(f"TRex_Blink_{tag}", col, loc=(sx * 0.146, -0.068, 0.176), parent=head)
        bl.rotation_euler = (0.0, 0.0, math.radians(sx * 14.0))
        bm_l = bmesh.new()
        bmesh.ops.create_cube(bm_l, size=1.0, matrix=Matrix.Diagonal((0.024, 0.088, 0.068, 1.0)))
        me_l = bpy.data.meshes.new(f"RexyBlink_{tag}")
        bm_l.to_mesh(me_l)
        bm_l.free()
        me_l.materials.append(mat_brown)
        lo = bpy.data.objects.new(f"RexyBlink_{tag}", me_l)
        col.objects.link(lo)
        lo.parent = bl
        _add_bevel(lo, width=0.006, segments=2)
        bl.scale = Vector((1.0, 1.0, 0.01))
        blink_lids.append(bl)

    def _make_brow_expr(ekey: str, tilt_l: float, tilt_r: float, dz_l: float, dz_r: float) -> list[bpy.types.Object]:
        grp = _new_empty(f"TRex_Expr_{ekey}", col, loc=(0, 0, 0), parent=head)
        for sx, tag, tilt, dz in ((1, "L", tilt_l, dz_l), (-1, "R", tilt_r, dz_r)):
            bp = _new_empty(f"RexyBrow_{ekey}_{tag}", col, loc=(sx * 0.148, -0.065, 0.228 + dz), parent=grp)
            bp.rotation_euler = (math.radians(tilt), 0.0, math.radians(sx * 12.0))
            bm_b = bmesh.new()
            bmesh.ops.create_cube(bm_b, size=1.0, matrix=Matrix.Diagonal((0.028, 0.105, 0.024, 1.0)))
            me_b = bpy.data.meshes.new(f"RexyBrowMesh_{ekey}_{tag}")
            bm_b.to_mesh(me_b)
            bm_b.free()
            me_b.materials.append(mat_dark)
            bo = bpy.data.objects.new(f"RexyBrowMesh_{ekey}_{tag}", me_b)
            col.objects.link(bo)
            bo.parent = bp
            _add_bevel(bo, width=0.006, segments=2)
        return [grp]

    expressions["fierce"] = _make_brow_expr("fierce", 18.0, 18.0, -0.005, -0.005)
    expressions["confused"] = _make_brow_expr("confused", -16.0, 10.0, 0.014, -0.006)
    expressions["shock"] = _make_brow_expr("shock", -18.0, -18.0, 0.022, 0.022)
    expressions["angry"] = _make_brow_expr("angry", 28.0, 28.0, -0.012, -0.012)
    expressions["smug"] = _make_brow_expr("smug", -10.0, 12.0, 0.010, -0.004)
    expressions["doom"] = _make_brow_expr("doom", -22.0, -22.0, 0.020, 0.020)

    # Hilarious Smooth Molded Cartoon Pop-Out Eyes (for Chase Scene!)
    eye_pops = {}
    for sx, tag in ((1, "L"), (-1, "R")):
        ep = _new_empty(f"TRex_EyePop_{tag}", col, loc=(sx * 0.135, -0.11, 0.178), parent=head)
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=0.056)
        me_e = bpy.data.meshes.new(f"RexyPopBall_{tag}")
        bm_e.to_mesh(me_e)
        bm_e.free()
        _smooth_mesh(me_e)
        me_e.materials.append(mat_white)
        eb = bpy.data.objects.new(f"RexyPopBall_{tag}", me_e)
        eb.scale = Vector((0.85, 1.35, 0.95))
        col.objects.link(eb)
        eb.parent = ep

        bm_p = bmesh.new()
        bmesh.ops.create_uvsphere(bm_p, u_segments=16, v_segments=10, radius=0.022)
        me_p = bpy.data.meshes.new(f"RexyPopPupil_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        _smooth_mesh(me_p)
        me_p.materials.append(mat_claw)
        epup = bpy.data.objects.new(f"RexyPopPupil_{tag}", me_p)
        epup.location = Vector((0.0, -0.068, 0.0))
        col.objects.link(epup)
        epup.parent = ep
        eye_pops[tag] = ep

    # 5. Hilarious Tiny Molded 2-Finger T-Rex Arms (with Circular Shoulder Pin-Sockets!) + LEGO Technic Robot Claws!
    arms, claws = {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        arm_piv = _new_empty(f"TRex_Arm_{tag}", col, loc=(sx * 0.172, -0.22, 0.19), parent=body)
        _add_toy_joint_socket(f"Rexy_ShoulderJoint_{tag}", col, loc=(sx * 0.015, 0.0, 0.0), radius=0.036, depth=0.032, mat_outer=mat_brown, mat_pin=mat_dark, parent=arm_piv, axis="X")
        arm_st = [
            ((0.0, 0.01, 0.0), 0.026, 0.028, 0.16),
            ((0.0, -0.07, -0.02), 0.022, 0.024, 0.18),
            ((0.0, -0.14, -0.025), 0.018, 0.020, 0.18),
        ]
        _build_lofted_mold(f"Rexy_ArmMold_{tag}", col, arm_st, mat_brown, parent=arm_piv, n_ring=10, subsurf=1)
        for fi, fx in enumerate((-0.012, 0.012)):
            _add_molded_tooth(f"Rexy_FingerClaw_{tag}_{fi}", col, loc=(fx, -0.155, -0.028), radius=0.006, height=0.028, mat=mat_claw, parent=arm_piv, point_down=True)
        arms[tag] = arm_piv

        # Official Brick-Built LEGO Technic Grabber Claw attachment (for COD Suit-Up twist!)
        claw_root = _new_empty(f"TRex_RobotClaw_{tag}", col, loc=(0.0, -0.12, -0.01), parent=arm_piv)
        place_brick(col, "brick", "butter_yellow", gx=0, gy=-0.5, gp=-1, sx=2, sy=2, plates=3, studs=True, scale=(0.75, 0.75, 0.78), parent=claw_root, name=f"ClawCuff_{tag}")
        for seg in range(4):
            cn = "metallic_silver" if seg % 2 == 0 else "slate_soft"
            place_brick(col, "brick", cn, gx=0, gy=-2.0 - seg * 1.9, gp=-0.5, sx=1, sy=2, plates=2, studs=True, scale=(0.82, 0.95, 0.82), parent=claw_root, name=f"ClawArmSeg_{tag}_{seg}")
        place_brick(col, "brick", "coral_red", gx=0, gy=-9.8, gp=-1, sx=3, sy=1, plates=3, studs=True, scale=(0.85, 0.85, 0.85), parent=claw_root, name=f"ClawWrist_{tag}")
        place_brick(col, "brick", "butter_yellow", gx=-1.05, gy=-11.2, gp=-1, sx=1, sy=3, plates=2, studs=True, scale=(0.82, 0.90, 0.82), parent=claw_root, name=f"ClawJawOut_{tag}")
        place_brick(col, "brick", "butter_yellow", gx=1.05, gy=-11.2, gp=-1, sx=1, sy=3, plates=2, studs=True, scale=(0.82, 0.90, 0.82), parent=claw_root, name=f"ClawJawIn_{tag}")
        place_brick(col, "cheese", "soft_ivory", gx=-0.70, gy=-12.5, gp=-1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=-90, scale=(0.8, 0.8, 0.8), parent=claw_root, name=f"ClawTipOut_{tag}")
        place_brick(col, "cheese", "soft_ivory", gx=0.70, gy=-12.5, gp=-1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=90, scale=(0.8, 0.8, 0.8), parent=claw_root, name=f"ClawTipIn_{tag}")
        # Apply shiny V4 ABS materials to claw bricks for unified plastic look
        for ch in claw_root.children_recursive:
            if ch.type == "MESH":
                if "Cuff" in ch.name or "Jaw" in ch.name:
                    ch.data.materials[0] = mat_yellow
                elif "Wrist" in ch.name:
                    ch.data.materials[0] = mat_red
                elif "Seg" in ch.name:
                    ch.data.materials[0] = mat_silver
                elif "Tip" in ch.name:
                    ch.data.materials[0] = mat_tooth
        claws[tag] = claw_root

    # 6. Smooth 5-Segment Tapered Molded Dinosaur Tail (+Y)
    tail_segs = []
    t_parent = body
    t_specs = [
        (0.0, 0.30, 0.03, 0.22, 0.125, 0.098),
        (0.0, 0.20, 0.00, 0.21, 0.098, 0.076),
        (0.0, 0.19, 0.00, 0.20, 0.076, 0.056),
        (0.0, 0.18, 0.00, 0.19, 0.056, 0.038),
        (0.0, 0.17, 0.00, 0.19, 0.038, 0.015),
    ]
    for ti, (lx, ly, lz, length, r0, r1) in enumerate(t_specs):
        t_piv = _new_empty(f"TRex_Tail_{ti}", col, loc=(lx, ly, lz), parent=t_parent)
        st_t = [
            ((0.0, -0.02, 0.0), r0 * 0.94, r0, 0.16),
            ((0.0, length * 0.5, 0.01), (r0 + r1) * 0.47, (r0 + r1) * 0.50, 0.16),
            ((0.0, length + 0.02, 0.015), r1 * 0.94, r1, 0.14),
        ]
        _build_lofted_mold(f"Rexy_TailMold_{ti}", col, st_t, mat_body, parent=t_piv, n_ring=14, subsurf=2)
        tail_segs.append(t_piv)
        t_parent = t_piv

    trex = {
        "root": root,
        "body": body,
        "neck": neck,
        "head": head,
        "jaw": jaw,
        "loose_tooth": loose_tooth,
        "arm_l": arms["L"],
        "arm_r": arms["R"],
        "claw_l": claws["L"],
        "claw_r": claws["R"],
        "leg_l": legs["L"],
        "leg_r": legs["R"],
        "knee_l": knees["L"],
        "knee_r": knees["R"],
        "tail_segs": tail_segs,
        "expressions": expressions,
        "blink_lids": blink_lids,
        "eye_pop_l": eye_pops["L"],
        "eye_pop_r": eye_pops["R"],
    }
    set_trex_expression(trex, "fierce")
    _set_vis_recursive(eye_pops["L"], False)
    _set_vis_recursive(eye_pops["R"], False)
    return trex


def _build_raptor_blue_v4(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Official Smooth Molded LEGO Velociraptor 'Blue' (1:1 matched to reference video 12:26!)."""
    mat_body = get_printed_lego_mat("BlueBody", "blue_body_print.png", roughness=0.19, coat=0.32)
    mat_head = get_printed_lego_mat("BlueHead", "blue_head_print.png", roughness=0.18, coat=0.34)
    mat_teal = get_lego_abs_mat("BlueTeal", (0.20, 0.44, 0.41), roughness=0.19, coat=0.30)
    mat_dark_teal = get_lego_abs_mat("BlueDarkTeal", (0.09, 0.24, 0.23), roughness=0.21, coat=0.25)
    mat_cream = get_lego_abs_mat("BlueCream", (0.76, 0.72, 0.56), roughness=0.20, coat=0.28)
    mat_claw = get_lego_abs_mat("ClawBlack", (0.04, 0.04, 0.05), roughness=0.14, coat=0.45)
    mat_tooth = get_lego_abs_mat("ToothIvory", (0.88, 0.86, 0.78), roughness=0.16, coat=0.38)
    mat_shades = get_lego_abs_mat("ShadesBlack", (0.04, 0.04, 0.05), roughness=0.10, coat=0.55)
    mat_glint = get_lego_abs_mat("ShadesGlint", (0.95, 0.96, 0.98), roughness=0.12, coat=0.50)

    root = _new_empty("RaptorBlue_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    hip_z = 0.28
    body = _new_empty("RaptorBlue_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    # 1. Sleek Agile Molded Velociraptor Body (with 1x2 subtle stud socket on back)
    b_st = [
        ((0.0, -0.18, 0.09), 0.062, 0.072, 0.16),
        ((0.0, -0.08, 0.07), 0.088, 0.090, 0.18),
        ((0.0, 0.04, 0.04), 0.092, 0.088, 0.18),
        ((0.0, 0.16, 0.02), 0.068, 0.064, 0.15),
    ]
    _build_lofted_mold("Blue_Torso", col, b_st, mat_body, parent=body, uv_axes=("Y", "Z"))
    _add_back_stud_saddle("Blue_BackStuds", col, body, loc=(0.0, 0.0, 0.135), rot_x_deg=-15.0, cols_x=1, rows_y=2, stud_pitch=0.044, mat=mat_teal)

    # 2. Agile Molded Raptor Legs with Circular Toy Hip Pin-Sockets & Iconic Curved Sickle Claws!
    leg_l = _new_empty("RaptorBlue_LegL", col, loc=(0.092, 0.02, hip_z), parent=root)
    leg_r = _new_empty("RaptorBlue_LegR", col, loc=(-0.092, 0.02, hip_z), parent=root)
    for lp, tag, sx in ((leg_l, "L", 1), (leg_r, "R", -1)):
        _add_toy_joint_socket(f"Blue_HipJoint_{tag}", col, loc=(sx * 0.016, 0.0, 0.0), radius=0.052, depth=0.036, mat_outer=mat_teal, mat_pin=mat_dark_teal, parent=lp, axis="X")
        # Agile Z-bent molded Velociraptor hind legs in clean slate-teal ABS plastic (no blue horizontal knee stripe!)
        l_st = [
            ((0.0, 0.01, 0.045), 0.040, 0.064, 0.22),
            ((0.0, -0.025, -0.055), 0.048, 0.068, 0.24),
            ((0.0, 0.035, -0.165), 0.034, 0.046, 0.24),
            ((0.0, 0.005, -0.260), 0.038, 0.046, 0.26),
        ]
        _build_limb_mold(f"Blue_LegMold_{tag}", col, l_st, mat_teal, parent=lp)
        # Chunky splayed molded Raptor feet + bold black sickle claws resting flush at z = -0.28!
        _add_molded_dino_foot(f"Blue_Foot_{tag}", col, lp, z_base=-0.28, scale=0.68, mat_skin=mat_teal, mat_claw=mat_claw, sickle_inner=True, side_sign=sx)

    # 3. Articulated Molded Raptor Arms with Painted Black Claws (mapped to wing_l / wing_r keys for clean compat!)
    arm_l = _new_empty("RaptorBlue_ArmL", col, loc=(0.088, -0.11, 0.065), parent=body)
    arm_r = _new_empty("RaptorBlue_ArmR", col, loc=(-0.088, -0.11, 0.065), parent=body)
    for ap, tag, sx in ((arm_l, "L", 1), (arm_r, "R", -1)):
        _add_toy_joint_socket(f"Blue_ShJoint_{tag}", col, loc=(sx * 0.010, 0.0, 0.0), radius=0.026, depth=0.024, mat_outer=mat_teal, mat_pin=mat_dark_teal, parent=ap, axis="X")
        a_st = [
            ((0.0, 0.0, 0.0), 0.022, 0.024, 0.18),
            ((0.0, -0.065, -0.045), 0.018, 0.020, 0.20),
            ((0.0, -0.135, -0.040), 0.020, 0.022, 0.22),
        ]
        _build_lofted_mold(f"Blue_ArmMold_{tag}", col, a_st, mat_teal, parent=ap, n_ring=10, subsurf=1)
        for ci, cx_o in enumerate((-0.012, 0.0, 0.012)):
            _add_molded_tooth(f"Blue_HandClaw_{tag}_{ci}", col, loc=(cx_o, -0.148, -0.052), radius=0.006, height=0.032, mat=mat_claw, parent=ap, point_down=True)

    # 4. Sleek Iconic Molded Velociraptor Head + Printed Cobalt-Blue Stripe + Yellow Slit Eyes + Articulated Jaw!
    head = _new_empty("RaptorBlue_Head", col, loc=(0.0, -0.16, 0.11), parent=body)
    # Curved sleek Raptor neck leading cleanly into skull
    rn_st = [
        ((0.0, 0.04, -0.03), 0.056, 0.060, 0.16),
        ((0.0, -0.02, 0.06), 0.052, 0.056, 0.18),
        ((0.0, -0.06, 0.12), 0.054, 0.056, 0.18),
    ]
    _build_lofted_mold("Blue_Neck", col, rn_st, mat_body, parent=head, n_ring=12, subsurf=2)

    rh_st = [
        ((0.0, -0.34, 0.135), 0.038, 0.038, 0.26),  # Sleek tapered Raptor snout
        ((0.0, -0.25, 0.150), 0.058, 0.052, 0.30),
        ((0.0, -0.14, 0.165), 0.074, 0.065, 0.30),  # Sharp beveled brow crest!
        ((0.0, -0.04, 0.158), 0.076, 0.066, 0.26),
        ((0.0, 0.03, 0.142), 0.054, 0.048, 0.20),
    ]
    _build_lofted_mold("Blue_HeadMold", col, rh_st, mat_head, parent=head, uv_axes=("Y", "Z"))

    # Small crisp white upper fangs
    for ti, (tx, ty) in enumerate([(-0.042, -0.18), (-0.036, -0.26), (0.036, -0.26), (0.042, -0.18)]):
        _add_molded_tooth(f"BlueToothU_{ti}", col, loc=(tx, ty, 0.105), radius=0.008, height=0.028, mat=mat_tooth, parent=head, point_down=True)

    beak = _new_empty("RaptorBlue_Jaw", col, loc=(0.0, -0.06, 0.112), parent=head)
    rj_st = [
        ((0.0, -0.25, -0.012), 0.030, 0.018, 0.24),
        ((0.0, -0.14, -0.018), 0.052, 0.024, 0.26),
        ((0.0, 0.02, -0.012), 0.058, 0.026, 0.22),
    ]
    _build_lofted_mold("Blue_JawMold", col, rj_st, mat_cream, parent=beak, n_ring=12, subsurf=2)

    # 5. Long Curved Whip-Like Molded Raptor Tail (+Y)
    tail = _new_empty("RaptorBlue_Tail", col, loc=(0.0, 0.14, 0.02), parent=body)
    rt_st = [
        ((0.0, 0.0, 0.0), 0.064, 0.064, 0.16),
        ((0.0, 0.16, 0.04), 0.046, 0.048, 0.16),
        ((0.0, 0.34, 0.09), 0.028, 0.032, 0.14),
        ((0.0, 0.50, 0.14), 0.012, 0.014, 0.12),
    ]
    _build_lofted_mold("Blue_TailMold", col, rt_st, mat_body, parent=tail, n_ring=12, subsurf=2)

    # Smug brow & Cool Deal-With-It LEGO Sunglasses sitting cleanly OUTSIDE Blue's 0.074-wide molded head!
    eyebrow_smug = _new_empty("RaptorBlue_SmugBrow", col, loc=(0.0, -0.14, 0.210), parent=head)
    shades = _new_empty("RaptorBlue_Shades", col, loc=(0.0, -0.165, 0.172), parent=head)
    for sx, tag in ((-1, "R"), (1, "L")):
        bm_s = bmesh.new()
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Diagonal((0.022, 0.072, 0.044, 1.0)))
        me_s = bpy.data.meshes.new(f"BlueShade_{tag}")
        bm_s.to_mesh(me_s)
        bm_s.free()
        me_s.materials.append(mat_shades)
        so = bpy.data.objects.new(f"BlueShade_{tag}", me_s)
        # Side-mounted sleek wrap-around lenses resting proud at x = ±0.086 right over Blue's lateral reptilian eyes!
        so.location = Vector((sx * 0.086, -0.012, 0.0))
        so.rotation_euler = (0.0, 0.0, math.radians(-sx * 14.0))
        col.objects.link(so)
        so.parent = shades
        _add_bevel(so, width=0.004, segments=2)

        bm_g = bmesh.new()
        bmesh.ops.create_cube(bm_g, size=1.0, matrix=Matrix.Diagonal((0.008, 0.022, 0.014, 1.0)))
        me_g = bpy.data.meshes.new(f"BlueShadeGlint_{tag}")
        bm_g.to_mesh(me_g)
        bm_g.free()
        me_g.materials.append(mat_glint)
        go = bpy.data.objects.new(f"BlueShadeGlint_{tag}", me_g)
        go.location = Vector((sx * 0.011, -0.014, 0.008))
        col.objects.link(go)
        go.parent = so
    # Front bridge bar curving cleanly over Blue's snout nose bridge!
    bm_br = bmesh.new()
    bmesh.ops.create_cube(bm_br, size=1.0, matrix=Matrix.Diagonal((0.172, 0.020, 0.016, 1.0)))
    me_br = bpy.data.meshes.new("BlueShadeBridge")
    bm_br.to_mesh(me_br)
    bm_br.free()
    me_br.materials.append(mat_shades)
    bro = bpy.data.objects.new("BlueShadeBridge", me_br)
    bro.location = Vector((0.0, -0.048, 0.014))
    col.objects.link(bro)
    bro.parent = shades
    _add_bevel(bro, width=0.003, segments=2)
    _set_vis_recursive(shades, False)

    return {
        "root": root,
        "body": body,
        "head": head,
        "beak": beak,
        "tail": tail,
        "wing_l": arm_l,
        "wing_r": arm_r,
        "leg_l": leg_l,
        "leg_r": leg_r,
        "eyebrow_smug": eyebrow_smug,
        "shades": shades,
    }


def _build_lego_ranger_minifig_v4(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Authentic Classic Official LEGO Jurassic Park Ranger Minifigure (Owen-inspired, C-hands, cylindrical head!)."""
    mat_face = get_printed_lego_mat("RangerFace", "ranger_face_print.png", roughness=0.17, coat=0.36)
    mat_torso = get_printed_lego_mat("RangerTorso", "ranger_torso_print.png", roughness=0.18, coat=0.34)
    mat_yellow = get_lego_abs_mat("MinifigYellow", (0.90, 0.68, 0.08), roughness=0.17, coat=0.36)
    mat_shirt = get_lego_abs_mat("RangerShirt", (0.20, 0.34, 0.54), roughness=0.19, coat=0.30)
    mat_pants = get_lego_abs_mat("RangerPants", (0.14, 0.22, 0.34), roughness=0.20, coat=0.28)
    mat_hair = get_lego_abs_mat("RangerHair", (0.22, 0.12, 0.06), roughness=0.24, coat=0.25)
    mat_cap = get_lego_abs_mat("RangerCap", (0.56, 0.08, 0.07), roughness=0.18, coat=0.34)

    root = _new_empty("Noob_Root", col, loc=(0, 0, 0), parent=plateau_parent)

    # Classic Minifigure scale: ~0.68m tall next to 1.32m Rexy (exact official LEGO T-Rex vs Minifig ratio!)
    hip_z = 0.265
    # Hip pelvis block
    hp_bm = bmesh.new()
    bmesh.ops.create_cube(hp_bm, size=1.0, matrix=Matrix.Diagonal((0.228, 0.122, 0.062, 1.0)))
    hp_me = bpy.data.meshes.new("Minifig_Hips")
    hp_bm.to_mesh(hp_me)
    hp_bm.free()
    hp_me.materials.append(mat_pants)
    hips = bpy.data.objects.new("Minifig_Hips", hp_me)
    hips.location = Vector((0.0, 0.0, hip_z - 0.015))
    col.objects.link(hips)
    hips.parent = root
    _add_bevel(hips, width=0.005, segments=2)

    # 2 Classic Articulated LEGO Minifigure Legs (rounded top cylinder hip hinge + crisp beveled rectangular leg + toe!)
    leg_l = _new_empty("Noob_LegL", col, loc=(0.058, 0.0, hip_z - 0.025), parent=root)
    leg_r = _new_empty("Noob_LegR", col, loc=(-0.058, 0.0, hip_z - 0.025), parent=root)
    for lp, tag in ((leg_l, "L"), (leg_r, "R")):
        bm_lg = bmesh.new()
        bmesh.ops.create_cube(bm_lg, size=1.0, matrix=Matrix.Translation((0.0, 0.0, -0.118)) @ Matrix.Diagonal((0.104, 0.116, 0.222, 1.0)))
        bmesh.ops.create_cube(bm_lg, size=1.0, matrix=Matrix.Translation((0.0, -0.024, -0.214)) @ Matrix.Diagonal((0.104, 0.145, 0.044, 1.0)))
        me_lg = bpy.data.meshes.new(f"Minifig_Leg_{tag}")
        bm_lg.to_mesh(me_lg)
        bm_lg.free()
        me_lg.materials.append(mat_pants)
        l_obj = bpy.data.objects.new(f"Minifig_Leg_{tag}", me_lg)
        col.objects.link(l_obj)
        l_obj.parent = lp
        _add_bevel(l_obj, width=0.005, segments=2)

    # Iconic Beveled Trapezoidal LEGO Minifigure Torso with 2K Printed Safari Vest!
    body = _new_empty("Noob_Body", col, loc=(0.0, 0.0, hip_z + 0.015), parent=root)
    bm_t = bmesh.new()
    # Narrower shoulders (0.206) tapering cleanly to wider waist (0.236) -> signature LEGO trapezoid!
    v_b = [
        bm_t.verts.new((-0.118, -0.064, 0.0)), bm_t.verts.new((0.118, -0.064, 0.0)),
        bm_t.verts.new((0.118, 0.064, 0.0)), bm_t.verts.new((-0.118, 0.064, 0.0)),
    ]
    v_u = [
        bm_t.verts.new((-0.098, -0.060, 0.215)), bm_t.verts.new((0.098, -0.060, 0.215)),
        bm_t.verts.new((0.098, 0.060, 0.215)), bm_t.verts.new((-0.098, 0.060, 0.215)),
    ]
    bm_t.faces.new((v_b[0], v_b[1], v_u[1], v_u[0]))  # Front (-Y)
    bm_t.faces.new((v_b[2], v_b[3], v_u[3], v_u[2]))  # Back (+Y)
    bm_t.faces.new((v_b[1], v_b[2], v_u[2], v_u[1]))
    bm_t.faces.new((v_b[3], v_b[0], v_u[0], v_u[3]))
    bm_t.faces.new((v_u[0], v_u[1], v_u[2], v_u[3]))
    bm_t.faces.new((v_b[3], v_b[2], v_b[1], v_b[0]))
    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    _assign_side_uv(bm_t, axis_u="X", axis_v="Z", flip_u=False)
    me_t = bpy.data.meshes.new("Minifig_Torso")
    bm_t.to_mesh(me_t)
    bm_t.free()
    me_t.materials.append(mat_torso)
    t_obj = bpy.data.objects.new("Minifig_Torso", me_t)
    col.objects.link(t_obj)
    t_obj.parent = body
    _add_bevel(t_obj, width=0.007, segments=2)

    # Neck peg cylinder
    bm_nk = bmesh.new()
    bmesh.ops.create_cone(bm_nk, cap_ends=True, cap_tris=False, segments=20, radius1=0.046, radius2=0.046, depth=0.042)
    me_nk = bpy.data.meshes.new("Minifig_Neck")
    bm_nk.to_mesh(me_nk)
    bm_nk.free()
    _smooth_mesh(me_nk)
    me_nk.materials.append(mat_yellow)
    nk = bpy.data.objects.new("Minifig_Neck", me_nk)
    nk.location = Vector((0.0, 0.0, 0.232))
    col.objects.link(nk)
    nk.parent = body

    # Smooth Bent Tubular LEGO Minifigure Arms + Iconic C-Shaped Yellow Claw Hands!
    arm_l = _new_empty("Noob_ArmL", col, loc=(0.125, 0.0, 0.178), parent=body)
    arm_r = _new_empty("Noob_ArmR", col, loc=(-0.125, 0.0, 0.178), parent=body)
    for ap, tag, sx in ((arm_l, "L", 1), (arm_r, "R", -1)):
        a_st = [
            ((0.0, 0.0, 0.02), 0.036, 0.038, 0.10),
            ((sx * 0.015, -0.008, -0.075), 0.034, 0.036, 0.10),
            ((sx * 0.018, -0.036, -0.155), 0.032, 0.034, 0.10),
        ]
        _build_limb_mold(f"Minifig_Arm_{tag}", col, a_st, mat_shirt, parent=ap, n_ring=14, subsurf=1)

        # Classic C-Shaped Curved LEGO Claw Hand (open arc facing forward -Y!)
        bm_c = bmesh.new()
        n_arc = 14
        r_out, r_in, h_w = 0.044, 0.025, 0.036
        # Arc from -130° to +130° around Y (open gap toward -Y!)
        arc_rings = []
        for ai in range(n_arc + 1):
            ang = math.radians(-128.0 + (256.0 * ai / n_arc))
            # Open side points toward -Y (so cos=0, sin=-1 is open gap -> offset by +90°)
            ya = math.cos(ang) * 0.0 + math.sin(ang) * 0.0
            cy = math.cos(ang)  # +1 at +Y (wrist back), -0.62 at tips (-Y)!
            cz = math.sin(ang)
            v0 = bm_c.verts.new((-h_w * 0.5, cy * r_out, cz * r_out))
            v1 = bm_c.verts.new((h_w * 0.5, cy * r_out, cz * r_out))
            v2 = bm_c.verts.new((h_w * 0.5, cy * r_in, cz * r_in))
            v3 = bm_c.verts.new((-h_w * 0.5, cy * r_in, cz * r_in))
            arc_rings.append((v0, v1, v2, v3))
        for ai in range(n_arc):
            a0, a1 = arc_rings[ai], arc_rings[ai + 1]
            for k in range(4):
                nk_i = (k + 1) % 4
                bm_c.faces.new((a0[k], a0[nk_i], a1[nk_i], a1[k]))
        bm_c.faces.new((arc_rings[0][3], arc_rings[0][2], arc_rings[0][1], arc_rings[0][0]))
        bm_c.faces.new((arc_rings[-1][0], arc_rings[-1][1], arc_rings[-1][2], arc_rings[-1][3]))
        bmesh.ops.recalc_face_normals(bm_c, faces=bm_c.faces)
        me_c = bpy.data.meshes.new(f"Minifig_CHand_{tag}")
        bm_c.to_mesh(me_c)
        bm_c.free()
        _smooth_mesh(me_c)
        me_c.materials.append(mat_yellow)
        ch_obj = bpy.data.objects.new(f"Minifig_CHand_{tag}", me_c)
        ch_obj.location = Vector((sx * 0.018, -0.056, -0.192))
        col.objects.link(ch_obj)
        ch_obj.parent = ap

    # Iconic Smooth Cylindrical Yellow LEGO Head with Cylindrical-Wrapped Owen Smile + Top Stud!
    head = _new_empty("Noob_Head", col, loc=(0.0, 0.0, 0.242), parent=body)
    bm_hd = bmesh.new()
    n_seg = 32
    # Beveled LEGO cylinder profile (tapered bottom & top shoulders + straight face barrel)
    h_prof = [
        (0.000, 0.056), (0.016, 0.088), (0.040, 0.094),
        (0.132, 0.094), (0.156, 0.086), (0.172, 0.058),
    ]
    h_rings = []
    for pz, pr in h_prof:
        ring = []
        for i in range(n_seg):
            ang = (i / float(n_seg)) * 2.0 * math.pi
            ring.append(bm_hd.verts.new((math.sin(ang) * pr, math.cos(ang) * pr, pz)))
        h_rings.append(ring)
    for ri in range(len(h_rings) - 1):
        r0, r1 = h_rings[ri], h_rings[ri + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm_hd.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    for end_r, flp in ((h_rings[0], True), (h_rings[-1], False)):
        cv = bm_hd.verts.new((0.0, 0.0, end_r[0].co.z))
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm_hd.faces.new((end_r[ni], end_r[i], cv) if flp else (end_r[i], end_r[ni], cv))
    bmesh.ops.recalc_face_normals(bm_hd, faces=bm_hd.faces)

    # Cylindrical UV wrap centered so u = 0.5 faces straight South (-Y)!
    uv_l = bm_hd.loops.layers.uv.verify()
    for face in bm_hd.faces:
        for loop in face.loops:
            co = loop.vert.co
            ang = math.atan2(co.x, -co.y)  # 0 at -Y (front face!), -pi..+pi
            u = 0.5 + (ang / (2.0 * math.pi))
            v = max(0.0, min(1.0, co.z / 0.172))
            loop[uv_l].uv = (u, v)

    me_hd = bpy.data.meshes.new("Minifig_Head")
    bm_hd.to_mesh(me_hd)
    bm_hd.free()
    _smooth_mesh(me_hd)
    me_hd.materials.append(mat_face)
    hd_obj = bpy.data.objects.new("Minifig_Head", me_hd)
    col.objects.link(hd_obj)
    hd_obj.parent = head

    # Top LEGO head stud
    bm_st = bmesh.new()
    bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=24, radius1=0.044, radius2=0.044, depth=0.032)
    me_st = bpy.data.meshes.new("Minifig_HeadStud")
    bm_st.to_mesh(me_st)
    bm_st.free()
    _smooth_mesh(me_st)
    me_st.materials.append(mat_yellow)
    st_o = bpy.data.objects.new("Minifig_HeadStud", me_st)
    st_o.location = Vector((0.0, 0.0, 0.184))
    col.objects.link(st_o)
    st_o.parent = head

    # Molded LEGO Jurassic Express Courier Cap + Hair Fringe peeking out!
    cap = _new_empty("Noob_Cap", col, loc=(0.0, 0.0, 0.155), parent=head)
    bm_cp = bmesh.new()
    bmesh.ops.create_uvsphere(bm_cp, u_segments=24, v_segments=14, radius=0.102)
    for v in bm_cp.verts:
        if v.co.z < -0.015:
            v.co.z = -0.015
        else:
            v.co.z *= 0.72
    me_cp = bpy.data.meshes.new("Minifig_CapDome")
    bm_cp.to_mesh(me_cp)
    bm_cp.free()
    _smooth_mesh(me_cp)
    me_cp.materials.append(mat_cap)
    cp_o = bpy.data.objects.new("Minifig_CapDome", me_cp)
    col.objects.link(cp_o)
    cp_o.parent = cap

    bm_vs = bmesh.new()
    bmesh.ops.create_cube(bm_vs, size=1.0, matrix=Matrix.Diagonal((0.175, 0.115, 0.018, 1.0)))
    me_vs = bpy.data.meshes.new("Minifig_CapVisor")
    bm_vs.to_mesh(me_vs)
    bm_vs.free()
    me_vs.materials.append(mat_cap)
    vs_o = bpy.data.objects.new("Minifig_CapVisor", me_vs)
    vs_o.location = Vector((0.0, -0.092, -0.004))
    vs_o.rotation_euler = (math.radians(8.0), 0.0, 0.0)
    col.objects.link(vs_o)
    vs_o.parent = cap
    _add_bevel(vs_o, width=0.005, segments=2)

    # Molded brown hair sideburns tucked cleanly under cap back
    bm_hr = bmesh.new()
    bmesh.ops.create_cone(bm_hr, cap_ends=True, cap_tris=False, segments=20, radius1=0.098, radius2=0.100, depth=0.056)
    for v in bm_hr.verts:
        if v.co.y < -0.01:
            v.co.y = -0.01
    me_hr = bpy.data.meshes.new("Minifig_HairBack")
    bm_hr.to_mesh(me_hr)
    bm_hr.free()
    _smooth_mesh(me_hr)
    me_hr.materials.append(mat_hair)
    hr_o = bpy.data.objects.new("Minifig_HairBack", me_hr)
    hr_o.location = Vector((0.0, 0.010, -0.032))
    col.objects.link(hr_o)
    hr_o.parent = cap

    return {"root": root, "body": body, "head": head, "arm_l": arm_l, "arm_r": arm_r, "leg_l": leg_l, "leg_r": leg_r, "cap": cap}


def _build_props_and_animals_v4(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Official Smooth Molded LEGO Apple (33051), Skateboard, COD Crate, Cratered Meteor, Parrots & Frog!"""
    mat_apple = get_lego_abs_mat("AppleRed", (0.76, 0.11, 0.09), roughness=0.13, coat=0.52)
    mat_stem = get_lego_abs_mat("AppleStem", (0.24, 0.14, 0.07), roughness=0.24, coat=0.25)
    mat_leaf = get_lego_abs_mat("AppleLeaf", (0.16, 0.52, 0.16), roughness=0.18, coat=0.36)
    mat_cod = get_printed_lego_mat("CODLabel", "cod_label_print.png", roughness=0.19, coat=0.30)
    mat_crate = get_lego_abs_mat("CODCrate", (0.48, 0.34, 0.19), roughness=0.22, coat=0.24)
    mat_rock = get_lego_abs_mat("MeteorRock", (0.09, 0.08, 0.10), roughness=0.68, coat=0.04)
    mat_amber = get_lego_abs_mat("MeteorAmber", (0.98, 0.46, 0.10), roughness=0.14, coat=0.40, emission_strength=1.4)
    mat_gold = get_lego_abs_mat("MeteorGold", (0.98, 0.76, 0.18), roughness=0.14, coat=0.40, emission_strength=1.2)
    mat_frog = get_lego_abs_mat("FrogGreen", (0.24, 0.56, 0.22), roughness=0.16, coat=0.42)
    mat_claw = get_lego_abs_mat("EyeDark", (0.04, 0.04, 0.05), roughness=0.12, coat=0.50)

    # 1. Official Smooth Glossy Molded LEGO Apple (part 33051!)
    apple = _new_empty("LegoApple_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    bm_a = bmesh.new()
    bmesh.ops.create_uvsphere(bm_a, u_segments=28, v_segments=18, radius=0.086)
    for v in bm_a.verts:
        # Classic plump apple silhouette with recessed top stem dimple & slightly narrower bottom
        r_xy = math.hypot(v.co.x, v.co.y)
        if v.co.z > 0.02:
            v.co.z -= 0.028 * math.exp(-((r_xy / 0.036) ** 2))
        else:
            v.co.x *= 0.88 + 0.12 * (1.0 + v.co.z / 0.086)
            v.co.y *= 0.88 + 0.12 * (1.0 + v.co.z / 0.086)
        v.co.z += 0.082
    me_a = bpy.data.meshes.new("MoldApple_Body")
    bm_a.to_mesh(me_a)
    bm_a.free()
    _smooth_mesh(me_a)
    me_a.materials.append(mat_apple)
    ap_o = bpy.data.objects.new("MoldApple_Body", me_a)
    col.objects.link(ap_o)
    ap_o.parent = apple

    bm_st = bmesh.new()
    bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=12, radius1=0.011, radius2=0.008, depth=0.062)
    me_st = bpy.data.meshes.new("MoldApple_Stem")
    bm_st.to_mesh(me_st)
    bm_st.free()
    _smooth_mesh(me_st)
    me_st.materials.append(mat_stem)
    st_o = bpy.data.objects.new("MoldApple_Stem", me_st)
    st_o.location = Vector((0.0, 0.0, 0.165))
    st_o.rotation_euler = (0.0, math.radians(12.0), 0.0)
    col.objects.link(st_o)
    st_o.parent = apple

    bm_lf = bmesh.new()
    bmesh.ops.create_uvsphere(bm_lf, u_segments=14, v_segments=8, radius=0.038)
    for v in bm_lf.verts:
        v.co.x *= 1.35
        v.co.y *= 0.62
        v.co.z *= 0.24
    me_lf = bpy.data.meshes.new("MoldApple_Leaf")
    bm_lf.to_mesh(me_lf)
    bm_lf.free()
    _smooth_mesh(me_lf)
    me_lf.materials.append(mat_leaf)
    lf_o = bpy.data.objects.new("MoldApple_Leaf", me_lf)
    lf_o.location = Vector((0.044, 0.0, 0.172))
    lf_o.rotation_euler = (0.0, math.radians(-18.0), math.radians(14.0))
    col.objects.link(lf_o)
    lf_o.parent = apple

    # 2. Official Brick-Built LEGO Snap-Build Skateboard (smooth glossy ABS pieces!)
    skate_root = _new_empty("Skateboard_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    w_gp = (P * 0.46) / PLATE_H
    skate_specs = [
        ("wheel", "soft_charcoal", -1.25, -1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_FR"),
        ("wheel", "soft_charcoal", 1.25, -1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_FL"),
        ("wheel", "soft_charcoal", -1.25, 1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_BR"),
        ("wheel", "soft_charcoal", 1.25, 1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_BL"),
        ("brick", "metallic_silver", 0.0, -1.6, 1.1, 2, 1, 1, True, 0.0, "SkateTruck_F"),
        ("brick", "metallic_silver", 0.0, 1.6, 1.1, 2, 1, 1, True, 0.0, "SkateTruck_B"),
        ("brick", "coral_red", 0.0, 0.0, 2.0, 2, 4, 1, True, 0.0, "SkateDeckBase"),
        ("slope45", "butter_yellow", 0.0, -2.5, 2.0, 2, 1, 1, False, 180.0, "SkateNose"),
        ("slope45", "butter_yellow", 0.0, 2.5, 2.0, 2, 1, 1, False, 0.0, "SkateTail"),
        ("tile", "powder_blue", 0.0, 0.0, 3.0, 1, 4, 1, False, 0.0, "SkateStripe"),
        ("round", "butter_yellow", -0.6, -1.5, 3.0, 1, 1, 1, True, 0.0, "SkateStudL"),
        ("round", "butter_yellow", 0.6, 1.5, 3.0, 1, 1, 1, True, 0.0, "SkateStudR"),
    ]
    skate_parts = []
    for kd, cn, gx, gy, gp, sx, sy, pl, st, rz, nm in skate_specs:
        obj = place_brick(col, kd, cn, gx, gy, gp, sx, sy, pl, st, rot_z_deg=rz, parent=skate_root, name=nm)
        obj["assembled_loc"] = list(obj.location)
        obj["assembled_rot"] = list(obj.rotation_euler)
        skate_parts.append(obj)

    # 3. Official Brick-Built LEGO COD Package Crate with Printed "COD JURASSIC EXPRESS" Front Tile!
    cod_box = _new_empty("LegoCODBox_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    bm_bx = bmesh.new()
    bmesh.ops.create_cube(bm_bx, size=1.0, matrix=Matrix.Translation((0, 0, 0.095)) @ Matrix.Diagonal((0.22, 0.22, 0.19, 1.0)))
    me_bx = bpy.data.meshes.new("CODCrate_Body")
    bm_bx.to_mesh(me_bx)
    bm_bx.free()
    me_bx.materials.append(mat_crate)
    bx_o = bpy.data.objects.new("CODCrate_Body", me_bx)
    col.objects.link(bx_o)
    bx_o.parent = cod_box
    _add_bevel(bx_o, width=0.006, segments=2)
    _add_back_stud_saddle("CODCrate_Studs", col, cod_box, loc=(0, 0, 0.192), rot_x_deg=0.0, cols_x=3, rows_y=3, stud_pitch=0.062, mat=mat_crate)

    # Crisp printed COD tile on front face (-Y)
    bm_lb = bmesh.new()
    v0 = bm_lb.verts.new((-0.088, -0.114, 0.022))
    v1 = bm_lb.verts.new((0.088, -0.114, 0.022))
    v2 = bm_lb.verts.new((0.088, -0.114, 0.168))
    v3 = bm_lb.verts.new((-0.088, -0.114, 0.168))
    f_lb = bm_lb.faces.new((v0, v1, v2, v3))
    uv_lb = bm_lb.loops.layers.uv.verify()
    for lp, uv in zip(f_lb.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_lb].uv = uv
    me_lb = bpy.data.meshes.new("CODCrate_Label")
    bm_lb.to_mesh(me_lb)
    bm_lb.free()
    me_lb.materials.append(mat_cod)
    lb_o = bpy.data.objects.new("CODCrate_Label", me_lb)
    col.objects.link(lb_o)
    lb_o.parent = cod_box

    # 4. Official Sculpted Cratered Meteor Capsule (splits cleanly into 2 curved halves!) + Glowing LEGO Flames
    meteor_root = _new_empty("LegoMeteor_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    shell_l = _new_empty("Meteor_ShellL", col, loc=(0, 0, 0), parent=meteor_root)
    shell_r = _new_empty("Meteor_ShellR", col, loc=(0, 0, 0), parent=meteor_root)

    for sh_p, sgn, tag in ((shell_l, 1.0, "L"), (shell_r, -1.0, "R")):
        bm_m = bmesh.new()
        bmesh.ops.create_icosphere(bm_m, subdivisions=3, radius=0.40)
        to_del = [v for v in bm_m.verts if v.co.x * sgn < -0.02]
        bmesh.ops.delete(bm_m, geom=to_del, context="VERTS")
        for v in bm_m.verts:
            if abs(v.co.x) < 0.04:
                v.co.x = 0.0
            else:
                crater = 0.11 * math.sin(v.co.x * 13.0) * math.cos(v.co.y * 12.0) * math.sin(v.co.z * 11.0)
                v.co *= (1.0 + crater)
            v.co.z += 0.36
        me_m = bpy.data.meshes.new(f"MeteorHalf_{tag}")
        bm_m.to_mesh(me_m)
        bm_m.free()
        # Faceted rocky asteroid shading reads dramatically as jagged volcanic meteor rock!
        me_m.materials.append(mat_rock)
        mo = bpy.data.objects.new(f"MeteorHalf_{tag}", me_m)
        col.objects.link(mo)
        mo.parent = sh_p

    fire_root = _new_empty("Meteor_FireTail", col, loc=(0.0, 0.0, 0.68), parent=meteor_root)
    fire_studs = []
    for fi in range(14):
        ang = fi * (2.0 * math.pi / 7.0)
        tier = fi // 7
        r = 0.14 if tier == 0 else 0.24
        bm_f = bmesh.new()
        bmesh.ops.create_cone(bm_f, cap_ends=True, cap_tris=False, segments=12, radius1=0.075, radius2=0.015, depth=0.28)
        me_f = bpy.data.meshes.new(f"MeteorFire_{fi}")
        bm_f.to_mesh(me_f)
        bm_f.free()
        _smooth_mesh(me_f)
        me_f.materials.append(mat_gold if fi % 2 == 0 else mat_amber)
        fo = bpy.data.objects.new(f"MeteorFire_{fi}", me_f)
        fo.location = Vector((r * math.cos(ang), r * math.sin(ang), tier * 0.14 + (fi % 3) * 0.05))
        col.objects.link(fo)
        fo.parent = fire_root
        fire_studs.append(fo)

    # 5. Official Smooth Molded LEGO Tropical Parrots (2) & Official Molded LEGO Frog (33320)!
    birds = []
    for bi, (c1, c2) in enumerate([((0.12, 0.44, 0.80), (0.90, 0.72, 0.14)), ((0.80, 0.16, 0.14), (0.90, 0.72, 0.14))]):
        mb1 = get_lego_abs_mat(f"ParrotMain_{bi}", c1, roughness=0.17, coat=0.38)
        mb2 = get_lego_abs_mat(f"ParrotAccent_{bi}", c2, roughness=0.17, coat=0.38)
        b_root = _new_empty(f"LegoBird_{bi}", col, loc=(0, 0, 0), parent=plateau_parent)
        p_st = [
            ((0.0, -0.05, 0.095), 0.032, 0.034, 0.12),
            ((0.0, 0.0, 0.058), 0.044, 0.046, 0.14),
            ((0.0, 0.08, 0.025), 0.028, 0.026, 0.14),
            ((0.0, 0.15, 0.005), 0.014, 0.010, 0.12),
        ]
        _build_lofted_mold(f"MoldParrot_{bi}", col, p_st, mb1, parent=b_root, n_ring=12, subsurf=1)
        _add_molded_tooth(f"ParrotBeak_{bi}", col, loc=(0, -0.085, 0.090), radius=0.016, height=0.036, mat=mb2, parent=b_root, point_down=True)
        wl = _new_empty(f"BirdWingL_{bi}", col, loc=(0.042, 0.0, 0.065), parent=b_root)
        wr = _new_empty(f"BirdWingR_{bi}", col, loc=(-0.042, 0.0, 0.065), parent=b_root)
        for wp, tag, sx in ((wl, "L", 1), (wr, "R", -1)):
            bm_w = bmesh.new()
            bmesh.ops.create_cube(bm_w, size=1.0, matrix=Matrix.Translation((sx * 0.058, 0.01, 0.0)) @ Matrix.Diagonal((0.115, 0.062, 0.014, 1.0)))
            me_w = bpy.data.meshes.new(f"ParrotWing_{bi}_{tag}")
            bm_w.to_mesh(me_w)
            bm_w.free()
            me_w.materials.append(mb1)
            wo = bpy.data.objects.new(f"ParrotWing_{bi}_{tag}", me_w)
            col.objects.link(wo)
            wo.parent = wp
            _add_bevel(wo, width=0.004, segments=2)
        birds.append({"root": b_root, "wing_l": wl, "wing_r": wr})

    # Official Smooth Molded LEGO Frog (part 33320!)
    f_root = _new_empty("LegoFrog_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    fr_st = [
        ((0.0, -0.075, 0.052), 0.045, 0.034, 0.14),
        ((0.0, 0.0, 0.048), 0.074, 0.048, 0.16),
        ((0.0, 0.078, 0.028), 0.062, 0.032, 0.14),
    ]
    _build_lofted_mold("MoldFrog_Body", col, fr_st, mat_frog, parent=f_root, n_ring=12, subsurf=2)
    for sx, tag in ((-1, "R"), (1, "L")):
        bm_fe = bmesh.new()
        bmesh.ops.create_uvsphere(bm_fe, u_segments=14, v_segments=10, radius=0.020)
        me_fe = bpy.data.meshes.new(f"FrogEye_{tag}")
        bm_fe.to_mesh(me_fe)
        bm_fe.free()
        _smooth_mesh(me_fe)
        me_fe.materials.append(mat_claw)
        feo = bpy.data.objects.new(f"FrogEye_{tag}", me_fe)
        feo.location = Vector((sx * 0.036, -0.058, 0.084))
        col.objects.link(feo)
        feo.parent = f_root

    # Delicate Tropical Butterflies
    butterflies = []
    for fi, wc in enumerate([((0.92, 0.56, 0.16)), ((0.24, 0.66, 0.90))]):
        mw = get_lego_abs_mat(f"BfWing_{fi}", wc, roughness=0.22, coat=0.30)
        bf_root = _new_empty(f"LegoButterfly_{fi}", col, loc=(0, 0, 0), parent=plateau_parent)
        wl = _new_empty(f"BfWingL_{fi}", col, loc=(0.012, 0, 0.01), parent=bf_root)
        wr = _new_empty(f"BfWingR_{fi}", col, loc=(-0.012, 0, 0.01), parent=bf_root)
        for wp, tag, sx in ((wl, "L", 1), (wr, "R", -1)):
            bm_bw = bmesh.new()
            bmesh.ops.create_uvsphere(bm_bw, u_segments=12, v_segments=8, radius=0.048)
            for v in bm_bw.verts:
                v.co.x = v.co.x * 1.1 + sx * 0.045
                v.co.y *= 1.35
                v.co.z *= 0.14
            me_bw = bpy.data.meshes.new(f"BfW_{fi}_{tag}")
            bm_bw.to_mesh(me_bw)
            bm_bw.free()
            _smooth_mesh(me_bw)
            me_bw.materials.append(mw)
            bwo = bpy.data.objects.new(f"BfW_{fi}_{tag}", me_bw)
            col.objects.link(bwo)
            bwo.parent = wp
        butterflies.append({"root": bf_root, "wing_l": wl, "wing_r": wr})

    # 6. Crisp Brick-Built LEGO Comedy Signs (? & !) + LEGO Stud Scatter Pool
    mark_q = _new_empty("Sign_Question", col, loc=(0, 0, 0), parent=plateau_parent)
    for qi, (qx, qz) in enumerate([(0, 0), (0, 2.5), (0.8, 3.5), (1.0, 4.8), (0.2, 5.8), (-0.8, 5.8), (-1.2, 4.8)]):
        place_brick(col, "brick", "butter_yellow", gx=qx, gy=0, gp=qz, sx=1, sy=1, plates=2, studs=True, scale=(0.75, 0.75, 0.75), parent=mark_q, name=f"QBrick_{qi}")

    mark_e = _new_empty("Sign_Exclaim", col, loc=(0, 0, 0), parent=plateau_parent)
    for ei, ez in enumerate([0, 2.4, 4.2, 6.0]):
        place_brick(col, "brick", "coral_red", gx=0, gy=0, gp=ez, sx=1, sy=1, plates=2, studs=True, scale=(0.75, 0.75, 0.75), parent=mark_e, name=f"EBrick_{ei}")

    stud_pool = []
    pool_colors = [
        *["soft_sand", "warm_cream", "soft_ivory", "stone_warm"] * 4,
        *["coral_red", "soft_orange", "butter_yellow"] * 4,
        *["butter_yellow", "coral_red", "sage_green", "powder_blue", "peach_pink", "soft_ivory", "lavender"] * 4,
        *["soft_ivory", "trans_aqua", "trans_clear", "cloud_cream"] * 7,
    ]
    for si, sc in enumerate(pool_colors):
        st = place_brick(col, "round" if si % 4 != 0 else "brick", sc, gx=0, gy=0, gp=-30, sx=1, sy=1, plates=1, studs=True, scale=(0.92, 0.92, 0.92), parent=plateau_parent, name=f"ScatterStud_{si:02d}")
        stud_pool.append(st)

    return {
        "apple": apple,
        "skateboard": {"root": skate_root, "parts": skate_parts},
        "cod_box": cod_box,
        "meteor": {"root": meteor_root, "shell_l": shell_l, "shell_r": shell_r, "fire_root": fire_root, "fire_studs": fire_studs},
        "birds": birds,
        "frog": {"root": f_root},
        "butterflies": butterflies,
        "mark_question": mark_q,
        "mark_exclaim": mark_e,
        "stud_pool": stud_pool,
    }


def build_all_characters_v4(plateau_parent: bpy.types.Object) -> dict:
    """Build Official Smooth Molded LEGO Jurassic Park Cast (Rexy, Velociraptor Blue, Ranger Minifig & Props)."""
    char_col = _new_collection("LEGO_Characters_Props")
    trex = _build_rexy_trex_v4(char_col, plateau_parent)
    raptor_blue = _build_raptor_blue_v4(char_col, plateau_parent)
    ranger = _build_lego_ranger_minifig_v4(char_col, plateau_parent)
    rest = _build_props_and_animals_v4(char_col, plateau_parent)
    return {
        "collection": char_col,
        "trex": trex,
        "chicken": raptor_blue,  # Preserves clean rig key for rival thief choreography!
        "raptor_blue": raptor_blue,
        "noob": ranger,          # Preserves clean rig key for courier choreography!
        "ranger": ranger,
        **rest,
    }
