"""V13 Cinema-Detail Cross-Theme LEGO Jurassic World Cast, Side Characters, Environments & Props Catalog.

Zero plain/flat surfaces anywhere:
  - 6 Molded Dinosaurs : rexy, blue, spino, trike, stego, ankylo — ALL use Voronoi reptile scales +
    diagonal organic stripes + AO crevice shading + bump + nasal/brow/belly/collar/knee armor!
  - 5 Side Characters  : chef, ranger, scientist, mechanic, explorer — UV-printed torso uniforms +
    pouches, badges, goggles, headlamp hardhats, pleated toques & tools (ZERO plain colored boxes!).
  - 6 3D Environments  : undulating terrain, 360-degree distant peak silhouettes, faceted sky clouds /
    ash plumes / embers / aurora, 90+ scattered 3D boulders & pebbles, multi-part detailed architecture!
  - 6 Prop Stations    : brick seams, striped/corrugated roofs, glowing oven/console/amber, mini props!
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from src.config import PROJECT_ROOT
from src.dino_rig_v10 import _attach_via_aligned_bone_socket, _bind_mesh_to_spine_smooth, _build_spine_chain_armature, attach_curved_spine_v10
from src.lego_characters import _new_collection, _new_empty
from src.lego_jurassic_dinosaurs import _add_back_stud_saddle, _add_molded_tooth, _build_lofted_mold, _smooth_mesh
from src.lego_jurassic_materials import get_lego_abs_mat
from src.lego_jw_models_v9 import (
    _add_beveled_plate,
    _add_curved_claw,
    _add_dorsal_scute,
    _add_parting_collar,
    _add_technic_joint_v9,
    _build_detailed_ranger_v9,
    _build_raptor_blue_v9,
    _build_rexy_trex_v9,
)
from src.v13_detail_materials import (
    build_displaced_ground,
    build_sky_atmosphere,
    make_detailed_dino_mat,
    make_detailed_terrain_mat,
    make_printed_uniform_mat,
    make_stratified_rock_mat,
    scatter_ground_details,
)

TEX_V12 = PROJECT_ROOT / "textures_v12"


def _make_sign_texture(slug: str, top_line: str, bot_line: str, bg: tuple[int, int, int], border: tuple[int, int, int], fg: tuple[int, int, int]) -> bpy.types.Material:
    mname = f"V12_SIGN_{slug}"
    if mname in bpy.data.materials:
        return bpy.data.materials[mname]
    p = TEX_V12 / f"{slug}.png"
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    if p.exists():
        img = bpy.data.images.load(str(p), check_existing=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
        if "Emission Color" in bs.inputs:
            nt.links.new(tex.outputs["Color"], bs.inputs["Emission Color"])
            bs.inputs["Emission Strength"].default_value = 0.14
    else:
        bs.inputs["Base Color"].default_value = (bg[0] / 255.0, bg[1] / 255.0, bg[2] / 255.0, 1.0)
    bs.inputs["Roughness"].default_value = 0.22
    return mat


def _build_plaque(name: str, col: bpy.types.Collection, parent: bpy.types.Object, w: float, h: float, loc: tuple[float, float, float], mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    hw, hh = w * 0.5, h * 0.5
    f = bm.faces.new((bm.verts.new((-hw, 0, -hh)), bm.verts.new((hw, 0, -hh)), bm.verts.new((hw, 0, hh)), bm.verts.new((-hw, 0, hh))))
    uv = bm.loops.layers.uv.verify()
    for lp, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv].uv = c
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); ob.location = Vector(loc); col.objects.link(ob); ob.parent = parent
    return ob


def _make_emission_mat(name: str, rgb: tuple[float, float, float], strength: float) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0); em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def _build_vertical_leg_mold(
    name: str,
    col: bpy.types.Collection,
    stations: list[tuple[tuple[float, float, float], float, float, float]],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    n_ring: int = 16,
    subsurf: int = 1,
) -> bpy.types.Object:
    """Build a solid vertical LEGO-JW leg column (cross-sections in XY plane stacked along Z — never collapses!)."""
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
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
    for end_ring, flip in ((rings[0], False), (rings[-1], True)):
        ctr = sum((v.co for v in end_ring), Vector((0, 0, 0))) / len(end_ring)
        cv = bm.verts.new(ctr)
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((end_ring[ni], end_ring[i], cv) if flip else (end_ring[i], end_ring[ni], cv))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.verify()
    zs = [v.co.z for v in bm.verts]
    z0, z1 = min(zs), max(zs)
    dz = max(1e-5, z1 - z0)
    for face in bm.faces:
        for lp in face.loops:
            ang = math.atan2(lp.vert.co.y, lp.vert.co.x)
            lp[uv_layer].uv = ((ang + math.pi) / (2.0 * math.pi), (lp.vert.co.z - z0) / dz)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); _smooth_mesh(me); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); col.objects.link(ob)
    if parent is not None: ob.parent = parent
    if subsurf > 0:
        md = ob.modifiers.new("Subsurf", "SUBSURF"); md.levels = subsurf; md.render_levels = subsurf
    return ob


def _make_dino_eye_pair(prefix: str, col: bpy.types.Collection, head: bpy.types.Object, x_off: float, y_off: float, z_off: float, radius: float, mat_iris: bpy.types.Material, mat_dark: bpy.types.Material, mat_lid: bpy.types.Material) -> None:
    for sx, tag in ((1.0, "L"), (-1.0, "R")):
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=radius)
        me = bpy.data.meshes.new(f"{prefix}_Eye_{tag}"); bm.to_mesh(me); bm.free(); _smooth_mesh(me); me.materials.append(mat_iris)
        eo = bpy.data.objects.new(f"{prefix}_Eye_{tag}", me); eo.location = Vector((sx * x_off, y_off, z_off)); col.objects.link(eo); eo.parent = head

        bm_p = bmesh.new(); bmesh.ops.create_uvsphere(bm_p, u_segments=10, v_segments=8, radius=radius * 0.45)
        me_p = bpy.data.meshes.new(f"{prefix}_Pupil_{tag}"); bm_p.to_mesh(me_p); bm_p.free(); _smooth_mesh(me_p); me_p.materials.append(mat_dark)
        po = bpy.data.objects.new(f"{prefix}_Pupil_{tag}", me_p); po.location = Vector((sx * (x_off + radius * 0.62), y_off - radius * 0.30, z_off)); col.objects.link(po); po.parent = head

        _add_beveled_plate(f"{prefix}_Brow_{tag}", col, head, (radius * 1.25, radius * 2.3, radius * 0.52), (sx * (x_off + 0.008), y_off, z_off + radius * 0.85), mat_lid, rot_deg=(-12.0, sx * -16.0, 0.0), bevel_w=0.006)


def _build_spino_v12(col: bpy.types.Collection, parent: bpy.types.Object, prefix: str) -> dict:
    """V13 Detailed Scaled & Striped LEGO-JW Spinosaurus (layered crimson-gold sail + nasal/brow armor + belly plates!)."""
    mat_body = make_detailed_dino_mat("SpinoTeal", (0.08, 0.38, 0.33), (0.03, 0.14, 0.16), roughness=0.22, stripe_scale=11.0, vor_scale=88.0)
    mat_dark = make_detailed_dino_mat("SpinoDark", (0.04, 0.15, 0.14), (0.02, 0.08, 0.08), roughness=0.26, stripe_scale=8.0, vor_scale=95.0)
    mat_sail = make_detailed_dino_mat("SpinoSail", (0.80, 0.16, 0.10), (0.28, 0.05, 0.04), roughness=0.20, stripe_scale=14.0, vor_scale=64.0)
    mat_sail_rim = get_lego_abs_mat("V13_SpinoSailGold", (0.94, 0.68, 0.14), roughness=0.18, coat=0.40)
    mat_cream = make_detailed_dino_mat("SpinoCream", (0.78, 0.72, 0.56), (0.58, 0.50, 0.36), roughness=0.24, stripe_scale=12.0, vor_scale=72.0)
    mat_eye = get_lego_abs_mat("V12_DinoEyeY", (0.96, 0.78, 0.10), roughness=0.08, coat=0.70)
    mat_claw = get_lego_abs_mat("V12_ClawBlk", (0.04, 0.04, 0.05), roughness=0.12, coat=0.52)
    mat_tooth = get_lego_abs_mat("V12_Tooth", (0.92, 0.90, 0.82), roughness=0.14, coat=0.44)

    root = _new_empty(f"{prefix}_Root", col, loc=(0, 0, 0), parent=parent)
    hip_z = 0.56
    body = _new_empty(f"{prefix}_Body", col, loc=(0, 0, hip_z), parent=root)
    _build_lofted_mold(f"{prefix}_Torso", col, [
        ((0.0, -0.34, 0.18), 0.115, 0.135, 0.24),
        ((0.0, -0.16, 0.15), 0.175, 0.182, 0.28),
        ((0.0,  0.04, 0.10), 0.188, 0.185, 0.28),
        ((0.0,  0.24, 0.06), 0.150, 0.142, 0.24),
        ((0.0,  0.38, 0.04), 0.108, 0.102, 0.18),
    ], mat_body, parent=body, uv_axes=("Y", "Z"))
    # Segmented armored belly ribs + parting collars!
    for bi, (by, bz, bw) in enumerate(((-0.20, 0.01, 0.15), (-0.06, -0.04, 0.19), (0.08, -0.05, 0.18), (0.22, -0.03, 0.14))):
        _add_beveled_plate(f"{prefix}_BellyPlate_{bi}", col, body, (bw, 0.10, 0.028), (0.0, by, bz), mat_cream, rot_deg=(-10.0 + bi * 5.0, 0, 0), bevel_w=0.006)
    _add_parting_collar(f"{prefix}_NeckCollar", col, body, (0, -0.26, 0.21), 0.118, 0.122, 0.022, mat_dark, rot_deg=(48, 0, 0))
    _add_parting_collar(f"{prefix}_TailCollar", col, body, (0, 0.34, 0.04), 0.112, 0.108, 0.022, mat_dark, rot_deg=(88, 0, 0))
    for si in range(7):
        u = si / 6.0; sy = -0.22 + u * 0.52
        sh = 0.16 + 0.34 * math.sin(u * math.pi * 0.92 + 0.12)
        _add_beveled_plate(f"{prefix}_SailWeb_{si}", col, body, (0.032, 0.088, sh), (0.0, sy, 0.24 + sh * 0.44), mat_sail if si % 2 == 0 else mat_sail_rim, bevel_w=0.006)
        _add_beveled_plate(f"{prefix}_SailSpine_{si}", col, body, (0.046, 0.026, sh * 1.06), (0.0, sy, 0.25 + sh * 0.45), mat_dark, bevel_w=0.004)
        _add_beveled_plate(f"{prefix}_SailCap_{si}", col, body, (0.052, 0.040, 0.028), (0.0, sy, 0.26 + sh * 0.96), mat_sail_rim, bevel_w=0.005)

    legs, knees, ankles = {}, {}, {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        lp = _new_empty(f"{prefix}_Leg_{tag}", col, loc=(sx * 0.185, 0.04, hip_z), parent=root)
        _add_technic_joint_v9(f"{prefix}_Hip_{tag}", col, lp, (sx * 0.042, 0, 0), 0.088, 0.052, mat_body, mat_dark, mat_sail_rim)
        _build_vertical_leg_mold(f"{prefix}_Thigh_{tag}", col, [((0, 0.02, 0.07), 0.078, 0.115, 0.24), ((0, -0.04, -0.13), 0.072, 0.095, 0.24), ((0, -0.05, -0.24), 0.064, 0.076, 0.22)], mat_body, parent=lp)
        _add_beveled_plate(f"{prefix}_ThighGuard_{tag}", col, lp, (0.058, 0.10, 0.038), (0, -0.065, -0.14), mat_dark, rot_deg=(16, 0, 0), bevel_w=0.007)
        kp = _new_empty(f"{prefix}_Knee_{tag}", col, loc=(0, -0.05, -0.22), parent=lp)
        _add_beveled_plate(f"{prefix}_KneePad_{tag}", col, kp, (0.068, 0.042, 0.056), (0, -0.068, 0.006), mat_dark, bevel_w=0.007)
        _build_vertical_leg_mold(f"{prefix}_Shin_{tag}", col, [((0, 0, 0.02), 0.062, 0.072, 0.24), ((0, 0.04, -0.12), 0.056, 0.064, 0.24), ((0, 0.01, -0.27), 0.062, 0.070, 0.26)], mat_body, parent=kp)
        ap = _new_empty(f"{prefix}_Ankle_{tag}", col, loc=(0, 0.01, -0.27), parent=kp)
        _add_beveled_plate(f"{prefix}_Foot_{tag}", col, ap, (0.16, 0.22, 0.068), (0, -0.05, -0.034), mat_body, bevel_w=0.010)
        for tx, rz in ((-0.068, 18.0), (0.0, 0.0), (0.068, -18.0)):
            _add_curved_claw(f"{prefix}_Talon_{tag}_{rz:.0f}", col, ap, (tx, -0.16, -0.038), 0.78, mat_claw, rot_deg=(0, 0, rz))
        legs[tag], knees[tag], ankles[tag] = lp, kp, ap

    neck = _new_empty(f"{prefix}_Neck", col, loc=(0, -0.24, 0.22), parent=body)
    _build_lofted_mold(f"{prefix}_NeckMesh", col, [((0, 0.06, -0.02), 0.11, 0.115, 0.22), ((0, -0.12, 0.16), 0.095, 0.10, 0.24)], mat_body, parent=neck)
    for ni in range(3):
        _add_dorsal_scute(f"{prefix}_NeckScute_{ni}", col, neck, (0, 0.02 - ni * 0.055, 0.12 + ni * 0.055), 0.042, 0.056, 0.042, mat_sail_rim, pitch_deg=-32)
    head = _new_empty(f"{prefix}_Head", col, loc=(0, -0.12, 0.16), parent=neck)
    _build_lofted_mold(f"{prefix}_Skull", col, [((0, 0.10, 0.09), 0.108, 0.092, 0.26), ((0, -0.08, 0.11), 0.115, 0.095, 0.28), ((0, -0.32, 0.08), 0.070, 0.066, 0.30), ((0, -0.52, 0.06), 0.052, 0.048, 0.30)], mat_body, parent=head, uv_axes=("Y", "Z"))
    _add_dorsal_scute(f"{prefix}_HeadCrest", col, head, (0, -0.22, 0.175), 0.038, 0.17, 0.078, mat_sail, pitch_deg=-8.0)
    for sx in (-1.0, 1.0):
        _add_beveled_plate(f"{prefix}_NasalRidge_{sx:.0f}", col, head, (0.022, 0.24, 0.016), (sx * 0.030, -0.34, 0.132), mat_dark, rot_deg=(-8, sx * -12, 0), bevel_w=0.003)
    _make_dino_eye_pair(prefix, col, head, 0.098, -0.08, 0.135, 0.036, mat_eye, mat_claw, mat_dark)
    for ti, ty in enumerate((-0.18, -0.28, -0.38, -0.46)):
        for sx in (-1.0, 1.0):
            _add_molded_tooth(f"{prefix}_TU_{ti}_{sx:.0f}", col, (sx * 0.048, ty, 0.022), 0.011, 0.042, mat_tooth, parent=head, point_down=True)
    jaw = _new_empty(f"{prefix}_Jaw", col, loc=(0, 0.02, 0.016), parent=head)
    _build_lofted_mold(f"{prefix}_JawMesh", col, [((0, 0.04, -0.02), 0.092, 0.042, 0.24), ((0, -0.48, -0.02), 0.044, 0.026, 0.26)], mat_cream, parent=jaw)

    arms = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        ap = _new_empty(f"{prefix}_Arm_{tag}", col, loc=(sx * 0.165, -0.24, 0.14), parent=body)
        _add_technic_joint_v9(f"{prefix}_Sh_{tag}", col, ap, (sx * 0.014, 0, 0), 0.042, 0.030, mat_body, mat_dark, mat_sail_rim)
        _build_lofted_mold(f"{prefix}_ArmMesh_{tag}", col, [((0, 0, 0), 0.032, 0.034, 0.22), ((0, -0.14, -0.08), 0.026, 0.028, 0.24)], mat_body, parent=ap)
        for fx in (-0.016, 0.0, 0.016):
            _add_curved_claw(f"{prefix}_HandClaw_{tag}_{fx:.2f}", col, ap, (fx, -0.145, -0.082), 0.56, mat_claw, rot_deg=(28, 0, 0))
        arms[tag] = ap

    tail_segs, tp = [], body
    for ti, (ly, ln, r0, r1) in enumerate(((0.32, 0.28, 0.112, 0.084), (0.26, 0.28, 0.084, 0.056), (0.26, 0.28, 0.056, 0.022))):
        tv = _new_empty(f"{prefix}_Tail_{ti}", col, loc=(0, ly, 0.02 if ti == 0 else 0.0), parent=tp)
        _build_lofted_mold(f"{prefix}_TailMesh_{ti}", col, [((0, -0.02, 0), r0 * 0.72, r0 * 1.18, 0.22), ((0, ln, 0.01), r1 * 0.72, r1 * 1.18, 0.20)], mat_body, parent=tv)
        _add_beveled_plate(f"{prefix}_TailFin_{ti}", col, tv, (0.024, ln * 0.78, r0 * 1.10), (0, ln * 0.45, r0 * 0.90), mat_sail, bevel_w=0.004)
        tail_segs.append(tv); tp = tv

    spine_defs = [
        ("Pelvis", (0, 0.14, hip_z + 0.08), (0, -0.04, hip_z + 0.12), None),
        ("Spine1", (0, -0.04, hip_z + 0.12), (0, -0.20, hip_z + 0.17), "Pelvis"),
        ("Chest",  (0, -0.20, hip_z + 0.17), (0, -0.29, hip_z + 0.24), "Spine1"),
        ("Neck1",  (0, -0.29, hip_z + 0.24), (0, -0.36, hip_z + 0.34), "Chest"),
        ("Neck2",  (0, -0.36, hip_z + 0.34), (0, -0.39, hip_z + 0.40), "Neck1"),
        ("Tail1",  (0, 0.14, hip_z + 0.08), (0, 0.40, hip_z + 0.05), "Pelvis"),
        ("Tail2",  (0, 0.40, hip_z + 0.05), (0, 0.68, hip_z + 0.05), "Tail1"),
        ("Tail3",  (0, 0.68, hip_z + 0.05), (0, 0.96, hip_z + 0.06), "Tail2"),
    ]
    arm = _build_spine_chain_armature(f"{prefix}_SpineArm", col, root, spine_defs)
    bnames = [s[0] for s in spine_defs]
    for ch in list(root.children_recursive):
        if ch.type == "MESH" and any(k in ch.name for k in ("Torso", "BellyPlate", "NeckCollar", "TailCollar", "Sail", "NeckMesh", "NeckScute", "TailMesh", "TailFin")):
            _bind_mesh_to_spine_smooth(ch, arm, bnames, sigma_factor=0.92)
    _attach_via_aligned_bone_socket(head, arm, "Neck2", col)
    _attach_via_aligned_bone_socket(arms["L"], arm, "Chest", col)
    _attach_via_aligned_bone_socket(arms["R"], arm, "Chest", col)

    return {
        "kind": "spino", "gait": "biped", "root": root, "body": body, "neck": neck, "head": head, "jaw": jaw,
        "arm_l": arms["L"], "arm_r": arms["R"], "leg_l": legs["L"], "leg_r": legs["R"],
        "knee_l": knees["L"], "knee_r": knees["R"], "ankle_l": ankles["L"], "ankle_r": ankles["R"],
        "tail_segs": tail_segs, "spine_arm": arm, "spine_bones": bnames, "kind_v10": "spino",
    }


def _build_quadruped_dino_v12(kind: str, col: bpy.types.Collection, parent: bpy.types.Object, prefix: str) -> dict:
    """V13 Scaled, Striped, Armored Quadrupeds (`trike`, `stego`, `ankylo`) with ZERO plain plastic!"""
    pal = {
        "trike":  ((0.68, 0.30, 0.14), (0.34, 0.12, 0.06), (0.90, 0.64, 0.22), (0.94, 0.90, 0.80)),
        "stego":  ((0.20, 0.42, 0.16), (0.08, 0.18, 0.07), (0.94, 0.42, 0.08), (0.86, 0.78, 0.60)),
        "ankylo": ((0.22, 0.34, 0.28), (0.08, 0.14, 0.12), (0.64, 0.56, 0.42), (0.90, 0.86, 0.76)),
    }[kind]
    mat_body = make_detailed_dino_mat(f"{kind}_Body", pal[0], pal[1], roughness=0.23, stripe_scale=9.5, vor_scale=84.0)
    mat_dark = make_detailed_dino_mat(f"{kind}_Dark", pal[1], (0.05, 0.04, 0.04), roughness=0.28, stripe_scale=7.0, vor_scale=96.0)
    mat_acc = make_detailed_dino_mat(f"{kind}_Acc", pal[2], pal[1], roughness=0.20, stripe_scale=12.0, vor_scale=72.0)
    mat_horn = get_lego_abs_mat(f"V12_{kind}_Horn", pal[3], roughness=0.14, coat=0.45)
    mat_eye = get_lego_abs_mat("V12_DinoEyeY", (0.96, 0.78, 0.10), roughness=0.08, coat=0.70)
    mat_claw = get_lego_abs_mat("V12_ClawBlk", (0.04, 0.04, 0.05), roughness=0.12, coat=0.52)

    root = _new_empty(f"{prefix}_Root", col, loc=(0, 0, 0), parent=parent)
    hip_z = 0.40
    body = _new_empty(f"{prefix}_Body", col, loc=(0, 0, hip_z), parent=root)
    _build_lofted_mold(f"{prefix}_Torso", col, [
        ((0, -0.34, 0.08), 0.17, 0.18, 0.28),
        ((0, -0.06, 0.14), 0.24 if kind != "ankylo" else 0.28, 0.21, 0.30),
        ((0,  0.22, 0.10), 0.20 if kind != "ankylo" else 0.24, 0.18, 0.28),
        ((0,  0.40, 0.04), 0.12, 0.11, 0.22),
    ], mat_body, parent=body, uv_axes=("Y", "Z"))
    # Segmented armored belly plates on ALL quadrupeds!
    for bi in range(4):
        _add_beveled_plate(f"{prefix}_BellyPlate_{bi}", col, body, (0.28, 0.13, 0.032), (0, -0.22 + bi * 0.16, -0.03), mat_horn, bevel_w=0.008)

    if kind == "stego":
        for pi in range(6):
            sy = -0.26 + pi * 0.12; sc = 0.65 + 0.55 * math.sin((pi / 5.0) * math.pi)
            _add_dorsal_scute(f"{prefix}_Plate_{pi}", col, body, (0.048 if pi % 2 == 0 else -0.048, sy, 0.30), 0.040, 0.135 * sc, 0.23 * sc, mat_acc, pitch_deg=-8.0)
    elif kind == "ankylo":
        _add_beveled_plate(f"{prefix}_Carapace", col, body, (0.58, 0.66, 0.12), (0, 0.02, 0.25), mat_dark, bevel_w=0.04)
        for ri in range(4):
            for sx in (-1.0, 1.0):
                _add_dorsal_scute(f"{prefix}_Spike_{ri}_{sx:.0f}", col, body, (sx * 0.29, -0.22 + ri * 0.16, 0.20), 0.055, 0.075, 0.085, mat_horn, pitch_deg=0.0)
            for cx in (-0.12, 0.0, 0.12):
                _add_dorsal_scute(f"{prefix}_Scute_{ri}_{cx:.2f}", col, body, (cx, -0.20 + ri * 0.15, 0.30), 0.065, 0.065, 0.045, mat_acc, pitch_deg=0.0)
    else:
        _add_back_stud_saddle(f"{prefix}_Studs", col, body, (0, 0.02, 0.32), rot_x_deg=0.0, cols_x=2, rows_y=3, stud_pitch=0.06, mat=mat_acc)
        for ri in range(3):
            _add_dorsal_scute(f"{prefix}_BackRidge_{ri}", col, body, (0, -0.18 + ri * 0.18, 0.33), 0.048, 0.068, 0.036, mat_dark, pitch_deg=-12.0)

    legs = {}
    for ltag, lx, ly in (("FL", 0.20, -0.24), ("FR", -0.20, -0.24), ("BL", 0.20, 0.22), ("BR", -0.20, 0.22)):
        lp = _new_empty(f"{prefix}_Leg_{ltag}", col, loc=(lx, ly, hip_z), parent=root)
        _add_technic_joint_v9(f"{prefix}_Hip_{ltag}", col, lp, (0.04 if lx > 0 else -0.04, 0, 0), 0.076, 0.045, mat_body, mat_dark, mat_acc)
        _build_vertical_leg_mold(f"{prefix}_LegMesh_{ltag}", col, [((0, 0, 0.06), 0.094, 0.100, 0.24), ((0, 0, -0.16), 0.082, 0.088, 0.24), ((0, 0, -0.34), 0.080, 0.086, 0.28)], mat_body, parent=lp)
        _add_parting_collar(f"{prefix}_FootCuff_{ltag}", col, lp, (0, 0, -0.33), 0.082, 0.086, 0.022, mat_dark)
        _add_beveled_plate(f"{prefix}_KneeGuard_{ltag}", col, lp, (0.080, 0.040, 0.056), (0, -0.086, -0.16), mat_dark, bevel_w=0.008)
        _add_beveled_plate(f"{prefix}_Foot_{ltag}", col, lp, (0.156, 0.180, 0.068), (0, -0.02, -0.366), mat_dark, bevel_w=0.012)
        for tx in (-0.045, 0.0, 0.045):
            _add_curved_claw(f"{prefix}_Claw_{ltag}_{tx:.2f}", col, lp, (tx, -0.10, -0.372), 0.42, mat_claw)
        legs[ltag] = lp

    neck = _new_empty(f"{prefix}_Neck", col, loc=(0, -0.30, 0.08), parent=body)
    head = _new_empty(f"{prefix}_Head", col, loc=(0, -0.12, 0.04), parent=neck)
    if kind == "trike":
        _build_lofted_mold(f"{prefix}_Skull", col, [((0, 0.06, 0.08), 0.16, 0.14, 0.28), ((0, -0.18, 0.04), 0.11, 0.10, 0.28), ((0, -0.32, 0.0), 0.07, 0.06, 0.28)], mat_body, parent=head)
        _add_beveled_plate(f"{prefix}_Frill", col, head, (0.48, 0.068, 0.36), (0, 0.08, 0.18), mat_acc, rot_deg=(24.0, 0, 0), bevel_w=0.068)
        # War-painted inner frill panels + scalloped horn rim knobs!
        for sx in (-1.0, 1.0):
            _add_beveled_plate(f"{prefix}_FrillPanel_{sx:.0f}", col, head, (0.14, 0.022, 0.16), (sx * 0.13, 0.048, 0.21), mat_dark, rot_deg=(24.0, 0, 0), bevel_w=0.022)
        for fi, ang in enumerate((-1.2, -0.6, 0.0, 0.6, 1.2)):
            _add_dorsal_scute(f"{prefix}_FrillKnob_{fi}", col, head, (0.21 * math.sin(ang), 0.14, 0.22 + 0.15 * math.cos(ang)), 0.055, 0.055, 0.055, mat_horn, pitch_deg=-32.0)
        for sx in (-1.0, 1.0):
            _add_curved_claw(f"{prefix}_BrowHorn_{sx:.0f}", col, head, (sx * 0.125, -0.05, 0.20), 2.15, mat_horn, rot_deg=(-22.0, 0.0, sx * -10.0))
        _add_curved_claw(f"{prefix}_NoseHorn", col, head, (0, -0.26, 0.115), 1.15, mat_horn, rot_deg=(-72.0, 0, 0))
        _make_dino_eye_pair(prefix, col, head, 0.135, -0.08, 0.095, 0.036, mat_eye, mat_claw, mat_dark)
    elif kind == "stego":
        _build_lofted_mold(f"{prefix}_Skull", col, [((0, 0.04, 0.04), 0.095, 0.085, 0.26), ((0, -0.22, 0.0), 0.056, 0.052, 0.26)], mat_body, parent=head)
        _make_dino_eye_pair(prefix, col, head, 0.082, -0.06, 0.055, 0.028, mat_eye, mat_claw, mat_dark)
    else:
        _build_lofted_mold(f"{prefix}_Skull", col, [((0, 0.06, 0.06), 0.15, 0.11, 0.28), ((0, -0.22, 0.02), 0.10, 0.08, 0.28)], mat_body, parent=head)
        for sx in (-1.0, 1.0):
            _add_dorsal_scute(f"{prefix}_CheekHorn_{sx:.0f}", col, head, (sx * 0.16, 0.04, 0.06), 0.06, 0.12, 0.09, mat_horn, pitch_deg=18.0)
        _make_dino_eye_pair(prefix, col, head, 0.132, -0.06, 0.075, 0.032, mat_eye, mat_claw, mat_dark)

    jaw = _new_empty(f"{prefix}_Jaw", col, loc=(0, 0.0, -0.03), parent=head)
    _add_beveled_plate(f"{prefix}_JawPlate", col, jaw, (0.14 if kind != "stego" else 0.09, 0.20, 0.042), (0, -0.10, -0.02), mat_dark, bevel_w=0.008)

    tail_segs, tp = [], body
    for ti, (ly, ln, r0, r1) in enumerate(((0.38, 0.24, 0.11, 0.08), (0.22, 0.24, 0.08, 0.045))):
        tv = _new_empty(f"{prefix}_Tail_{ti}", col, loc=(0, ly, 0.04 if ti == 0 else 0.0), parent=tp)
        _build_lofted_mold(f"{prefix}_TailMesh_{ti}", col, [((0, -0.02, 0), r0, r0, 0.22), ((0, ln, 0.02), r1, r1, 0.20)], mat_body, parent=tv)
        _add_dorsal_scute(f"{prefix}_TailRidge_{ti}", col, tv, (0, ln * 0.45, r0 * 0.90), 0.032, 0.085, 0.042, mat_acc if kind != "ankylo" else mat_dark, pitch_deg=-14)
        if ti == 1 and kind == "stego":
            for sx in (-1.0, 1.0):
                for yo in (0.12, 0.22):
                    _add_curved_claw(f"{prefix}_Thag_{sx:.0f}_{yo:.2f}", col, tv, (sx * 0.06, yo, 0.04), 1.35, mat_horn, rot_deg=(-35.0, sx * 42.0, sx * -45.0))
        elif ti == 1 and kind == "ankylo":
            _add_beveled_plate(f"{prefix}_MaceClub", col, tv, (0.28, 0.24, 0.18), (0, ln + 0.04, 0.04), mat_horn, bevel_w=0.055)
        tail_segs.append(tv); tp = tv

    spine_defs = [
        ("Pelvis", (0, 0.16, hip_z + 0.08), (0, -0.08, hip_z + 0.10), None),
        ("Spine1", (0, -0.08, hip_z + 0.10), (0, -0.28, hip_z + 0.09), "Pelvis"),
        ("Neck1",  (0, -0.28, hip_z + 0.09), (0, -0.40, hip_z + 0.12), "Spine1"),
        ("Tail1",  (0, 0.16, hip_z + 0.08), (0, 0.44, hip_z + 0.06), "Pelvis"),
        ("Tail2",  (0, 0.44, hip_z + 0.06), (0, 0.72, hip_z + 0.06), "Tail1"),
    ]
    arm = _build_spine_chain_armature(f"{prefix}_SpineArm", col, root, spine_defs)
    bnames = [s[0] for s in spine_defs]
    for ch in list(root.children_recursive):
        if ch.type == "MESH" and any(k in ch.name for k in ("Torso", "BellyPlate", "Plate_", "BackRidge", "Carapace", "Spike_", "Scute_", "TailMesh", "TailRidge", "MaceClub", "Thag_")):
            _bind_mesh_to_spine_smooth(ch, arm, bnames, sigma_factor=0.95)
    _attach_via_aligned_bone_socket(head, arm, "Neck1", col)

    return {
        "kind": kind, "gait": "quadruped", "root": root, "body": body, "neck": neck, "head": head, "jaw": jaw,
        "legs_quad": legs, "tail_segs": tail_segs, "spine_arm": arm, "spine_bones": bnames, "kind_v10": kind,
    }


def build_dino_v12(kind: str, col: bpy.types.Collection, parent: bpy.types.Object, role: str = "Lead") -> dict:
    k = kind.lower().strip()
    if k == "rexy":
        d = attach_curved_spine_v10(_build_rexy_trex_v9(col, parent), col, kind="rexy")
        d["kind"] = "rexy"; d["gait"] = "biped"; return d
    if k == "blue":
        d = attach_curved_spine_v10(_build_raptor_blue_v9(col, parent), col, kind="blue")
        d["kind"] = "blue"; d["gait"] = "biped"; return d
    if k == "spino":
        return _build_spino_v12(col, parent, f"{role}_Spino")
    if k in ("trike", "stego", "ankylo"):
        return _build_quadruped_dino_v12(k, col, parent, f"{role}_{k.title()}")
    raise ValueError(f"Unknown dinosaur kind: {kind}")


def build_side_char_v12(kind: str, col: bpy.types.Collection, parent: bpy.types.Object) -> dict:
    """V13 Minifigures with UV-printed detailed uniforms (pockets, zipper, badge, tie, stains) — ZERO plain slabs!"""
    r = _build_detailed_ranger_v9(col, parent)
    k = kind.lower().strip()
    head, body = r["head"], r["body"]
    mat_white = get_lego_abs_mat("V12_MFWhite", (0.95, 0.95, 0.93), roughness=0.20, coat=0.28)
    mat_red = get_lego_abs_mat("V12_MFRed", (0.78, 0.14, 0.12), roughness=0.22, coat=0.30)
    mat_yellow = get_lego_abs_mat("V12_MFYellow", (0.96, 0.78, 0.08), roughness=0.18, coat=0.38)
    mat_cyan = get_lego_abs_mat("V12_MFCyan", (0.16, 0.76, 0.88), roughness=0.10, coat=0.65)
    mat_tan = get_lego_abs_mat("V12_MFTan", (0.76, 0.64, 0.42), roughness=0.24, coat=0.24)
    mat_steel = get_lego_abs_mat("V12_MFSteel", (0.68, 0.70, 0.74), roughness=0.18, coat=0.45, metallic=0.88)
    mat_glow = _make_emission_mat("V13_Headlamp", (1.0, 0.94, 0.68), 2.8)

    hidden_names: list[str] = []
    if k != "ranger":
        hidden_names.extend(["Noob_Cap", "Minifig_CapDome", "Minifig_CapVisor", "MF9_CapRib", "MF9_CapBtn", "MF9_CapBadge"])
        for nm in hidden_names:
            ob = bpy.data.objects.get(nm)
            if ob: ob.hide_render = True; ob.hide_viewport = True

    # Apply crisp printed uniform directly onto Minifig_Torso!
    torso_ob = bpy.data.objects.get("Minifig_Torso")
    if torso_ob and torso_ob.type == "MESH" and k in ("mechanic", "scientist", "explorer", "chef"):
        fb = {"mechanic": (0.12, 0.34, 0.68), "scientist": (0.92, 0.93, 0.95), "explorer": (0.28, 0.36, 0.18), "chef": (0.94, 0.94, 0.92)}[k]
        mat_u = make_printed_uniform_mat(k, fb)
        torso_ob.data.materials.clear()
        torso_ob.data.materials.append(mat_u)

    if k == "chef":
        hat = _new_empty("ChefHat_V12", col, loc=(0, 0, 0.155), parent=head)
        _add_parting_collar("ChefBand_V12", col, hat, (0, 0, 0.025), 0.100, 0.100, 0.068, mat_white)
        for pi in range(6):
            ang = pi * math.pi / 3.0
            bm_p = bmesh.new(); bmesh.ops.create_icosphere(bm_p, subdivisions=1, radius=0.060)
            me_p = bpy.data.meshes.new(f"ChefPuffV12_{pi}"); bm_p.to_mesh(me_p); bm_p.free(); _smooth_mesh(me_p); me_p.materials.append(mat_white)
            po = bpy.data.objects.new(f"ChefPuffV12_{pi}", me_p); po.location = Vector((0.052 * math.cos(ang), 0.052 * math.sin(ang), 0.092))
            col.objects.link(po); po.parent = hat
        _add_beveled_plate("ChefTie_V12", col, body, (0.214, 0.016, 0.018), (0, -0.070, 0.044), mat_red, bevel_w=0.003)
    elif k == "mechanic":
        hat = _new_empty("Hardhat_V12", col, loc=(0, 0, 0.155), parent=head)
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=0.106)
        for v in bm.verts:
            if v.co.z < -0.01: v.co.z = -0.01
            else: v.co.z *= 0.80
        me = bpy.data.meshes.new("HardhatDome"); bm.to_mesh(me); bm.free(); _smooth_mesh(me); me.materials.append(mat_yellow)
        ho = bpy.data.objects.new("HardhatDome", me); col.objects.link(ho); ho.parent = hat
        _add_beveled_plate("HardhatBrim", col, hat, (0.205, 0.245, 0.016), (0, -0.018, 0.002), mat_yellow, bevel_w=0.004)
        _add_beveled_plate("HardhatRib", col, hat, (0.028, 0.175, 0.026), (0, 0, 0.082), mat_yellow, bevel_w=0.005)
        _add_beveled_plate("HardhatLamp", col, hat, (0.052, 0.024, 0.036), (0, -0.104, 0.034), mat_glow, bevel_w=0.006)
        _add_beveled_plate("HardhatBand", col, hat, (0.216, 0.216, 0.014), (0, 0, 0.020), mat_red, bevel_w=0.003)
        _add_beveled_plate("MechWrench", col, r["arm_r"], (0.024, 0.024, 0.22), (0, -0.08, -0.14), mat_steel, rot_deg=(48, 0, 0), bevel_w=0.004)
        _add_beveled_plate("MechWrenchJaw", col, r["arm_r"], (0.068, 0.028, 0.044), (0, -0.16, -0.22), mat_steel, rot_deg=(48, 0, 0), bevel_w=0.005)
    elif k == "scientist":
        _add_beveled_plate("SciGoggleFrame", col, head, (0.194, 0.034, 0.056), (0, -0.094, 0.106), mat_steel, bevel_w=0.008)
        for sx in (-1.0, 1.0):
            _add_beveled_plate(f"SciLens_{sx:.0f}", col, head, (0.066, 0.022, 0.038), (sx * 0.046, -0.106, 0.106), mat_cyan, bevel_w=0.006)
        _add_beveled_plate("SciHairCap", col, head, (0.198, 0.198, 0.072), (0, 0.008, 0.168), mat_white, bevel_w=0.024)
    elif k == "explorer":
        hat = _new_empty("PithHat_V12", col, loc=(0, 0, 0.155), parent=head)
        _add_parting_collar("PithBrim", col, hat, (0, 0, 0.0), 0.152, 0.164, 0.018, mat_tan)
        _add_parting_collar("PithBand", col, hat, (0, 0, 0.016), 0.108, 0.112, 0.022, mat_red)
        _add_beveled_plate("PithCrown", col, hat, (0.175, 0.185, 0.088), (0, 0, 0.045), mat_tan, bevel_w=0.028)
        _add_beveled_plate("ExpPack", col, body, (0.180, 0.088, 0.175), (0, 0.105, 0.108), mat_tan, bevel_w=0.014)

    r["side_kind"] = k; r["hidden_cap_names"] = hidden_names
    return r


def _set_sky_gradient(scene: bpy.types.Scene, horizon: tuple[float, float, float], zenith: tuple[float, float, float], strength: float = 1.05) -> None:
    world = scene.world or bpy.data.worlds.new("V12_World")
    scene.world = world
    nt = world.node_tree
    if nt is None: world.use_nodes = True; nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (*horizon, 1.0)
    ramp.color_ramp.elements[1].position = 0.52; ramp.color_ramp.elements[1].color = (*zenith, 1.0)
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"]); nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def build_environment_v12(env_kind: str, scene: bpy.types.Scene, lrig: dict) -> dict:
    """V13 Rich Multi-Layered Detailed Environments (textured displaced terrain + sky peaks + clouds + 90+ 3D scatter!)."""
    k = env_kind.lower().strip()
    if k == "jungle_gate":
        from src.lego_jw_world_v9 import build_world_v9
        w = build_world_v9()
        return {"env_kind": k, "plateau_parent": w["plateau_parent"], "trees": w["trees"], "clouds": w["clouds"]}

    env_col = _new_collection(f"V13_Env_{k}")
    root = _new_empty("Plateau_Parent", env_col, loc=(0, 0, 0))
    sun, rim, fill = lrig["sun"], lrig["rim"], lrig["fill"]
    rng = random.Random(hash(k) & 0xFFFF)

    themes = {
        "volcano_lava":   ((0.95, 0.28, 0.04), (0.08, 0.04, 0.14), (0.11, 0.09, 0.10), (0.24, 0.19, 0.18), (0.05, 0.04, 0.05), 4.6, (1.0, 0.68, 0.34), 225.0, (1.0, 0.32, 0.06)),
        "arctic_glacier": ((0.76, 0.92, 1.00), (0.06, 0.24, 0.68), (0.82, 0.91, 0.98), (0.94, 0.97, 1.00), (0.48, 0.68, 0.86), 4.8, (0.94, 0.98, 1.0), 195.0, (0.48, 0.82, 1.0)),
        "desert_canyon":  ((0.98, 0.60, 0.26), (0.22, 0.42, 0.82), (0.68, 0.34, 0.16), (0.86, 0.52, 0.28), (0.36, 0.16, 0.08), 5.2, (1.0, 0.86, 0.64), 175.0, (0.68, 0.84, 1.0)),
        "harbor_dock":    ((0.68, 0.88, 0.98), (0.08, 0.34, 0.80), (0.30, 0.19, 0.10), (0.44, 0.30, 0.18), (0.14, 0.09, 0.05), 4.8, (1.0, 0.95, 0.84), 185.0, (0.62, 0.88, 1.0)),
        "dino_lab":       ((0.16, 0.24, 0.32), (0.04, 0.07, 0.15), (0.18, 0.21, 0.25), (0.28, 0.32, 0.38), (0.08, 0.09, 0.12), 3.8, (0.88, 0.96, 1.0), 235.0, (0.24, 0.88, 1.0)),
    }
    hor, zen, g1, g2, gcr, sun_e, sun_c, rim_e, rim_c = themes.get(k, themes["desert_canyon"])
    _set_sky_gradient(scene, hor, zen, strength=1.08)
    sun.data.energy = sun_e; sun.data.color = sun_c
    rim.data.energy = rim_e; rim.data.color = rim_c
    fill.data.energy = 42.0

    mat_gnd = make_detailed_terrain_mat(k, g1, g2, gcr, vor_scale=20.0 if k != "dino_lab" else 10.0, bump_strength=0.28 if k != "dino_lab" else 0.14)
    build_displaced_ground(f"V13_Terrain_{k}", env_col, mat_gnd, size=14.0, bump_outer=1.65)
    clouds = build_sky_atmosphere(k, env_col, root)
    scatter_ground_details(k, env_col, root, seed=130 + (hash(k) & 0xFF))

    if k == "volcano_lava":
        mat_lava = _make_emission_mat("V12_MagmaGlow", (1.0, 0.22, 0.005), 3.1)
        mat_lava_h = _make_emission_mat("V13_MagmaHot", (1.0, 0.56, 0.02), 3.8)
        mat_basalt = make_stratified_rock_mat("VolcBasalt", (0.10, 0.09, 0.11), (0.26, 0.22, 0.20), crack_glow_rgb=(1.0, 0.18, 0.005), glow_strength=2.2)
        _add_beveled_plate("LavaRiver_Main", env_col, root, (18.0, 2.0, 0.05), (0, 2.50, 0.005), mat_lava, bevel_w=0.01)
        _add_beveled_plate("LavaRiver_HotCore", env_col, root, (18.0, 0.55, 0.06), (0, 2.55, 0.008), mat_lava_h, bevel_w=0.01)
        _add_beveled_plate("LavaCrack_L", env_col, root, (0.38, 5.2, 0.04), (-2.35, 0.2, 0.008), mat_lava, rot_deg=(0, 0, 18), bevel_w=0.01)
        _add_beveled_plate("LavaCrack_R", env_col, root, (0.34, 4.8, 0.04), (2.40, 0.2, 0.008), mat_lava, rot_deg=(0, 0, -14), bevel_w=0.01)
        # Stepped hexagonal basalt pillar clusters with glowing magma cracks!
        for ci in range(12):
            ang = math.pi * 0.08 + (ci / 11.0) * math.pi * 0.84
            r = 4.3 + (ci % 3) * 0.85
            h = 1.9 + rng.uniform(0.4, 3.2)
            bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.52, radius2=0.46, depth=h)
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=1, affect="EDGES")
            me = bpy.data.meshes.new(f"BasaltHex_{ci}"); bm.to_mesh(me); bm.free()
            for p in me.polygons: p.use_smooth = False
            me.materials.append(mat_basalt)
            co = bpy.data.objects.new(f"BasaltHex_{ci}", me); co.location = Vector((r * math.cos(ang), r * math.sin(ang) + 0.9, h * 0.48))
            env_col.objects.link(co); co.parent = root
    elif k == "arctic_glacier":
        mat_ice = make_stratified_rock_mat("ArcIce", (0.24, 0.48, 0.74), (0.64, 0.82, 0.96))
        mat_snow = get_lego_abs_mat("V13_Snow", (0.88, 0.93, 0.98), roughness=0.60, coat=0.12)
        mat_bark = make_stratified_rock_mat("ArcBark", (0.16, 0.11, 0.07), (0.28, 0.19, 0.12))
        mat_pine = get_lego_abs_mat("V12_FrostPine", (0.08, 0.26, 0.20), roughness=0.58, coat=0.06)
        for ii in range(10):
            x = -4.2 + ii * 0.95; y = 3.4 + (ii % 3) * 1.0; h = 1.6 + rng.uniform(0.5, 2.5)
            _add_beveled_plate(f"Iceberg_{ii}", env_col, root, (1.05, 0.72, h), (x, y, h * 0.42), mat_ice, rot_deg=(rng.uniform(-6, 6), rng.uniform(-10, 10), rng.uniform(-18, 18)), bevel_w=0.14)
            _add_beveled_plate(f"IceCap_{ii}", env_col, root, (0.86, 0.56, 0.34), (x, y, h * 0.88), mat_snow, rot_deg=(rng.uniform(-6, 6), rng.uniform(-8, 8), rng.uniform(-14, 14)), bevel_w=0.10)
        # Multi-tiered snow-capped pine trees (never plain single cones!)
        for ti, (tx, ty) in enumerate(((-2.6, 1.5), (2.6, 1.4), (-2.1, 2.3), (2.2, 2.2))):
            _add_beveled_plate(f"PineTrunk_{ti}", env_col, root, (0.22, 0.22, 0.85), (tx, ty, 0.42), mat_bark, bevel_w=0.04)
            for tier, (z_t, r1, ht) in enumerate(((0.95, 0.72, 0.85), (1.48, 0.56, 0.76), (1.96, 0.38, 0.68))):
                bm_p = bmesh.new(); bmesh.ops.create_cone(bm_p, cap_ends=True, segments=8, radius1=r1, radius2=0.06, depth=ht)
                me_p = bpy.data.meshes.new(f"FrostPine_{ti}_{tier}"); bm_p.to_mesh(me_p); bm_p.free(); me_p.materials.append(mat_pine)
                po = bpy.data.objects.new(f"FrostPine_{ti}_{tier}", me_p); po.location = Vector((tx, ty, z_t)); env_col.objects.link(po); po.parent = root
    elif k == "desert_canyon":
        mat_mesa = make_stratified_rock_mat("DesMesa", (0.48, 0.18, 0.08), (0.82, 0.44, 0.22))
        mat_cactus = make_detailed_dino_mat("CactusSkin", (0.14, 0.44, 0.16), (0.08, 0.26, 0.10), roughness=0.44, stripe_scale=16.0, vor_scale=64.0)
        for mi, (mx, my, mw, mh) in enumerate(((-3.2, 3.8, 2.6, 2.5), (0.0, 5.2, 3.8, 3.4), (3.4, 3.6, 2.4, 2.3))):
            _add_beveled_plate(f"DesertMesaBase_{mi}", env_col, root, (mw, 1.9, mh * 0.55), (mx, my, mh * 0.27), mat_mesa, bevel_w=0.14)
            _add_beveled_plate(f"DesertMesaCap_{mi}", env_col, root, (mw * 0.80, 1.55, mh * 0.48), (mx, my, mh * 0.72), mat_mesa, bevel_w=0.12)
        for ci, (cx, cy) in enumerate(((-2.3, 1.2), (2.3, 1.1), (-1.7, 2.4), (1.8, 2.2))):
            _add_beveled_plate(f"CactusTrunk_{ci}", env_col, root, (0.24, 0.24, 1.40), (cx, cy, 0.70), mat_cactus, bevel_w=0.07)
            sgn = 1.0 if ci % 2 else -1.0
            _add_beveled_plate(f"CactusArmH_{ci}", env_col, root, (0.46, 0.16, 0.16), (cx + sgn * 0.24, cy, 0.82), mat_cactus, bevel_w=0.05)
            _add_beveled_plate(f"CactusArmV_{ci}", env_col, root, (0.16, 0.16, 0.48), (cx + sgn * 0.40, cy, 1.04), mat_cactus, bevel_w=0.05)
    elif k == "harbor_dock":
        mat_sea = get_lego_abs_mat("V12_Sea", (0.05, 0.40, 0.62), roughness=0.08, coat=0.75)
        mat_plank = make_stratified_rock_mat("PierWood", (0.28, 0.17, 0.09), (0.46, 0.30, 0.16))
        mat_c1 = get_lego_abs_mat("V12_ContRed", (0.72, 0.14, 0.12), roughness=0.28, coat=0.28)
        mat_c2 = get_lego_abs_mat("V12_ContBlu", (0.12, 0.36, 0.72), roughness=0.28, coat=0.28)
        _add_beveled_plate("HarborWater", env_col, root, (24.0, 8.0, 0.04), (0, 5.2, -0.02), mat_sea, bevel_w=0.01)
        for pi in range(12):
            _add_beveled_plate(f"PierPlank_{pi}", env_col, root, (5.8, 0.26, 0.06), (0, -1.6 + pi * 0.30, 0.01), mat_plank, bevel_w=0.008)
        for bi, (bx, bm_m) in enumerate(((-2.6, mat_c1), (2.6, mat_c2), (-1.8, mat_c2))):
            _add_beveled_plate(f"Container_{bi}", env_col, root, (1.65, 0.92, 1.15), (bx, 2.35 + (bi // 2) * 1.1, 0.57 + (bi // 2) * 1.15), bm_m, bevel_w=0.03)
            for ri in range(6):
                _add_beveled_plate(f"ContRib_{bi}_{ri}", env_col, root, (0.08, 0.96, 1.06), (bx - 0.65 + ri * 0.26, 2.35 + (bi // 2) * 1.1, 0.57 + (bi // 2) * 1.15), bm_m, bevel_w=0.01)
    elif k == "dino_lab":
        mat_steel = make_stratified_rock_mat("LabSteel", (0.24, 0.28, 0.34), (0.44, 0.48, 0.54))
        mat_glow = _make_emission_mat("V12_LabCyan", (0.10, 0.82, 1.0), 1.9)
        mat_warn = _make_emission_mat("V13_LabAmber", (1.0, 0.44, 0.02), 2.1)
        for gx in (-2.4, 2.4):
            _add_beveled_plate(f"LabPillar_{gx:.1f}", env_col, root, (0.36, 0.36, 3.6), (gx, 2.0, 1.8), mat_steel, bevel_w=0.02)
            _add_beveled_plate(f"LabStrip_{gx:.1f}", env_col, root, (0.09, 0.09, 2.9), (gx, 1.79, 1.6), mat_glow, bevel_w=0.01)
            for bz in (0.6, 1.4, 2.2, 3.0):
                _add_beveled_plate(f"LabBrace_{gx:.1f}_{bz:.1f}", env_col, root, (0.44, 0.44, 0.08), (gx, 2.0, bz), mat_steel, bevel_w=0.01)
        _add_beveled_plate("LabBeamTop", env_col, root, (5.4, 0.44, 0.44), (0, 2.0, 3.4), mat_steel, bevel_w=0.02)
        _add_beveled_plate("LabBannerGlow", env_col, root, (3.2, 0.08, 0.14), (0, 1.74, 3.4), mat_glow, bevel_w=0.01)
        _add_beveled_plate("LabBeacon", env_col, root, (0.28, 0.28, 0.18), (0, 2.0, 3.72), mat_warn, bevel_w=0.04)

    return {"env_kind": k, "plateau_parent": root, "trees": [], "clouds": clouds}


def build_prop_station_v12(theme: str, col: bpy.types.Collection, parent: bpy.types.Object) -> dict:
    """V13 Detailed Multi-Part Brick-Built Hero Prop Stations (striped roofs, glowing ovens, side props!)."""
    k = theme.lower().strip()
    if k == "bakso_cart":
        from src.ep02_bakso_props import build_bakso_cart_v9, build_bakso_bowl_hero
        c = build_bakso_cart_v9(col, parent)
        b = build_bakso_bowl_hero(col, c["root"])
        return {"root": c["root"], "counter_z": c["counter_z"], "hero_prop": b["giant_meatball"]}

    meta = {
        "pizza_stand":     ("PIZZA LAVA", "PANGGANG 10 DETIK!", (128, 24, 18), (252, 214, 72), (255, 255, 255), (0.70, 0.16, 0.11), (0.94, 0.72, 0.18)),
        "fossil_dig":      ("POS FOSIL", "AWAS PECAH!", (88, 56, 32), (242, 198, 96), (255, 248, 224), (0.52, 0.34, 0.18), (0.78, 0.62, 0.32)),
        "racing_kart":     ("PIT STOP", "TURBO ES LICIN!", (22, 58, 118), (92, 226, 255), (255, 255, 255), (0.14, 0.38, 0.78), (0.96, 0.80, 0.14)),
        "meteor_crate":    ("METEOR LAB", "JANGAN PENCET!", (28, 32, 42), (255, 86, 68), (255, 232, 92), (0.20, 0.24, 0.30), (0.92, 0.24, 0.16)),
        "ice_cream_truck": ("ES KRIM", "ANTI JATUH LAUT!", (168, 52, 112), (255, 244, 178), (255, 255, 255), (0.86, 0.42, 0.64), (0.96, 0.94, 0.90)),
    }[k]
    top_t, bot_t, bg, bdr, fg, c_main, c_acc = meta
    mat_main = make_stratified_rock_mat(f"Prop_{k}_M", (c_main[0] * 0.7, c_main[1] * 0.7, c_main[2] * 0.7), c_main)
    mat_acc = get_lego_abs_mat(f"V12_Prop_{k}_A", c_acc, roughness=0.20, coat=0.40)
    mat_cream = get_lego_abs_mat("V13_PropCream", (0.94, 0.92, 0.84), roughness=0.24, coat=0.30)
    mat_wood = make_stratified_rock_mat("V13_PropWood", (0.24, 0.14, 0.06), (0.44, 0.26, 0.12))
    mat_sign = _make_sign_texture(k, top_t, bot_t, bg, bdr, fg)
    mat_fire = _make_emission_mat("V13_OvenFire", (1.0, 0.36, 0.02), 2.8)

    root = _new_empty(f"PropStation_{k}", col, loc=(0.0, 0.26, 0.0), parent=parent)
    cz = 0.72
    _add_beveled_plate(f"{k}_Base", col, root, (1.24, 0.62, 0.68), (0, 0, 0.34), mat_main, bevel_w=0.018)
    # Corner trim pillars & bottom kickboard trim
    for sx in (-0.61, 0.61):
        _add_beveled_plate(f"{k}_Corner_{sx:.2f}", col, root, (0.07, 0.66, 0.70), (sx, 0, 0.35), mat_wood, bevel_w=0.010)
    _add_beveled_plate(f"{k}_KickTrim", col, root, (1.28, 0.66, 0.06), (0, 0, 0.04), mat_acc, bevel_w=0.008)
    _add_beveled_plate(f"{k}_Top", col, root, (1.32, 0.70, 0.06), (0, 0, cz - 0.02), mat_wood, bevel_w=0.012)
    _add_back_stud_saddle(f"{k}_Studs", col, root, loc=(0.48, -0.22, cz + 0.012), rot_x_deg=0.0, cols_x=2, rows_y=2, stud_pitch=0.06, mat=mat_acc)
    for px in (-0.56, 0.56):
        _add_beveled_plate(f"{k}_Post_{px:.2f}", col, root, (0.06, 0.06, 0.72), (px, 0.24, cz + 0.34), mat_wood, bevel_w=0.008)
    # Striped corrugated awning roof (NOT flat slab!)
    for si in range(9):
        sx = -0.58 + si * 0.145
        _add_beveled_plate(f"{k}_Awning_{si}", col, root, (0.145, 0.78, 0.055), (sx, 0.0, cz + 0.72), mat_acc if si % 2 == 0 else mat_cream, rot_deg=(8.0, 0, 0), bevel_w=0.008)
    _build_plaque(f"{k}_FrontSign", col, root, 1.06, 0.36, (0, -0.322, 0.38), mat_sign)
    _build_plaque(f"{k}_TopSign", col, root, 1.10, 0.30, (0, -0.36, cz + 0.86), mat_sign)

    # Theme-specific signature mini-props on counter!
    if k == "pizza_stand":
        # Glowing stone brick oven dome + chimney + stacked pizza boxes!
        _add_beveled_plate("OvenBody", col, root, (0.36, 0.32, 0.26), (0.38, 0.08, cz + 0.14), mat_main, bevel_w=0.04)
        _add_beveled_plate("OvenFireCore", col, root, (0.20, 0.08, 0.12), (0.38, -0.07, cz + 0.10), mat_fire, bevel_w=0.02)
        _add_beveled_plate("OvenChimney", col, root, (0.10, 0.10, 0.36), (0.38, 0.10, cz + 0.42), mat_wood, bevel_w=0.014)
        for bi in range(3):
            _add_beveled_plate(f"PizzaBox_{bi}", col, root, (0.24, 0.22, 0.032), (-0.42, 0.06, cz + 0.03 + bi * 0.034), mat_cream, rot_deg=(0, 0, bi * 8.0), bevel_w=0.004)
    elif k == "meteor_crate":
        _add_beveled_plate("LabConsoleGlow", col, root, (0.34, 0.12, 0.22), (0.40, 0.10, cz + 0.14), _make_emission_mat("V13_ConGlow", (0.12, 0.86, 1.0), 2.0), bevel_w=0.01)

    hero = _new_empty(f"{k}_HeroProp", col, loc=(0.0, -0.06, cz + 0.014), parent=root)
    if k == "pizza_stand":
        _add_parting_collar("PizzaCrust", col, hero, (0, 0, 0.016), 0.19, 0.19, 0.032, mat_wood)
        _add_beveled_plate("PizzaCheese", col, hero, (0.28, 0.28, 0.028), (0, 0, 0.026), mat_acc, bevel_w=0.012)
        for pi in range(5):
            ang = pi * 2 * math.pi / 5.0
            _add_beveled_plate(f"Pepperoni_{pi}", col, hero, (0.06, 0.06, 0.018), (0.09 * math.cos(ang), 0.09 * math.sin(ang), 0.044), mat_main, bevel_w=0.006)
    elif k == "meteor_crate":
        _add_beveled_plate("MeteorBox", col, hero, (0.28, 0.28, 0.24), (0, 0, 0.08), mat_acc, bevel_w=0.02)
    elif k == "racing_kart":
        mat_nitro = get_lego_abs_mat("V13_NitroBlue", (0.04, 0.54, 0.96), roughness=0.10, coat=0.80, metallic=0.35)
        mat_cyan_glow = _make_emission_mat("V13_NitroGlow", (0.12, 0.90, 1.0), 2.8)
        mat_steel = get_lego_abs_mat("V13_NitroSteel", (0.72, 0.75, 0.80), roughness=0.18, coat=0.45, metallic=0.90)
        mat_red = get_lego_abs_mat("V13_NitroRed", (0.86, 0.14, 0.10), roughness=0.18, coat=0.45)
        # Cradle base + wheels on side so it reads clearly as a LEGO Pit-Stop Nitro Turbo Booster!
        _add_beveled_plate("NitroCradle", col, hero, (0.34, 0.22, 0.04), (0, 0, 0.022), mat_steel, bevel_w=0.008)
        for sx in (-0.075, 0.075):
            _build_vertical_leg_mold(f"NitroTank_{sx:.2f}", col, [((sx, 0, 0.04), 0.058, 0.058, 0.10), ((sx, 0, 0.22), 0.058, 0.058, 0.10), ((sx, 0, 0.28), 0.036, 0.036, 0.10)], mat_nitro, parent=hero)
            _add_parting_collar(f"NitroBand_{sx:.2f}", col, hero, (sx, 0, 0.14), 0.062, 0.062, 0.022, mat_steel)
            _add_beveled_plate(f"NitroGlowRing_{sx:.2f}", col, hero, (0.122, 0.122, 0.026), (sx, 0, 0.19), mat_cyan_glow, bevel_w=0.008)
            _add_parting_collar(f"NitroNozzle_{sx:.2f}", col, hero, (sx, 0, 0.295), 0.028, 0.036, 0.038, mat_red)
        # Top bridge valve + pressure dial + rear yellow spoiler fin!
        _add_beveled_plate("NitroBridge", col, hero, (0.20, 0.048, 0.034), (0, 0, 0.275), mat_steel, bevel_w=0.008)
        _add_beveled_plate("NitroDial", col, hero, (0.066, 0.032, 0.066), (0, -0.042, 0.24), mat_cream, bevel_w=0.024)
        _add_beveled_plate("NitroDialRed", col, hero, (0.032, 0.016, 0.032), (0, -0.060, 0.24), mat_red, bevel_w=0.008)
        _add_beveled_plate("NitroSpoiler", col, hero, (0.36, 0.08, 0.024), (0, 0.09, 0.15), mat_acc, rot_deg=(24, 0, 0), bevel_w=0.006)
    else:
        _add_beveled_plate("HeroObj", col, hero, (0.28, 0.24, 0.18), (0, 0, 0.06), mat_acc, bevel_w=0.03)
    return {"root": root, "counter_z": cz, "hero_prop": hero}
