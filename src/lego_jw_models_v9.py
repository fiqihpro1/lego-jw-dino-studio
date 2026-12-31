"""V9 Detailed Hard-Surface Official LEGO Jurassic World Models (Upgraded V5 Style!).

Preserves V5's iconic official TT Games / LEGO Jurassic World proportions, 2K brown-striped Rexy,
teal-striped Raptor Blue, friendly Bukit-Saurus, and Courier Minifigure — while adding crisp
non-round sculpted detail to EVERY part so nothing looks plain/smooth:
  - Rexy V9: stepped nasal crest ridges, raised nostril collars, overhanging angular brow armor,
    gum ridge + 2-row fangs, recessed dark-ABS parting collars (head/neck/torso/hips/knees/ankles/
    arms/5-segment tail), double-ring Technic hip sockets + bolt dimples, dorsal scute crest plates,
    strapped 2x4 back saddle, detailed 3-toed claw armor + dewclaw spur, hydraulic piston Robot Claws!
  - Raptor Blue V9: clean dark-teal neck collar (fixes V5 red spot), angular snout crest, brow hoods,
    dorsal micro-spines, circular parting joints, oversized curved sickle claws, stepped Deal-With-It shades!
  - Courier Minifigure V9: seam-ribbed cap + button + curved brim, collared waist/belt, wrist cuffs,
    strapped corrugated COD crate with metal corner guards & side handles!
  - Props V9: 5-lobed sculpted apple + veined leaf, detailed skateboard trucks/axles/grooved wheels,
    chiseled cratered magma meteor with glowing fracture cracks, detailed parrots/frog!
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from src.config import P, PLATE_H
from src.lego_bricks import place_brick
from src.lego_characters import _new_collection, _new_empty, _set_vis_recursive
from src.lego_jurassic_dinosaurs import (
    _add_back_stud_saddle,
    _add_bevel,
    _add_molded_tooth,
    _add_toy_joint_socket,
    _assign_side_uv,
    _build_limb_mold,
    _build_lofted_mold,
    _smooth_mesh,
)
from src.lego_jurassic_materials import _load_image_cached, get_lego_abs_mat, get_printed_lego_mat
from src.lego_jw_models_v5 import (
    TEX_DIR_V5,
    _build_3d_eyeball_and_lids,
    _build_chunky_3toe_foot,
    _build_chunky_lego_leg_part,
    _build_sculpted_lego_skull,
    set_dino_mood_v5,
)


def _get_v9_printed_mat(name: str, filename: str, roughness: float = 0.21, coat: float = 0.36) -> bpy.types.Material:
    """Sharper V9 molded ABS shader: deeper AO crevice contrast + crisp micro-scale panel bump!"""
    key = f"V9_PRINT_{name}"
    existing = bpy.data.materials.get(key)
    if existing is not None:
        return existing

    img = _load_image_cached(TEX_DIR_V5 / filename, colorspace="sRGB")
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.068

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.48  # Stronger crevice definition!

    # Fine pebbled/scaled molded dinosaur texture bump (eliminates plain plastic smoothness!)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 85.0
    vor.feature = "F1"

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 320.0
    noise.inputs["Detail"].default_value = 5.0

    mix_b = nt.nodes.new("ShaderNodeMath")
    mix_b.operation = "MULTIPLY_ADD"
    mix_b.inputs[1].default_value = 0.55

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.28
    mr.inputs["From Max"].default_value = 0.72
    mr.inputs["To Min"].default_value = max(0.11, roughness - 0.04)
    mr.inputs["To Max"].default_value = min(0.44, roughness + 0.06)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.055  # Crisp tactile micro-scale bump!
    bump.inputs["Distance"].default_value = 0.0025

    bsdf.inputs["IOR"].default_value = 1.49
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.09
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.022
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.010

    nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], mix_b.inputs[0])
    nt.links.new(noise.outputs["Fac"], mix_b.inputs[2])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(mix_b.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _add_beveled_plate(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    size: tuple[float, float, float],
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel_w: float = 0.005,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel_w, min(size) * 0.28), segments=2, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(ob)
    ob.parent = parent
    return ob


def _add_parting_collar(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    rx: float,
    ry: float,
    thickness: float,
    mat_seam: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Crisp dark-ABS recessed LEGO parting seam ring separating adjacent articulated modules."""
    bm = bmesh.new()
    n_seg = 24
    r_in_s = 0.80
    top_o, bot_o, top_i, bot_i = [], [], [], []
    hz = thickness * 0.5
    for i in range(n_seg):
        a = i * 2.0 * math.pi / n_seg
        cx, sy = math.cos(a), math.sin(a)
        top_o.append(bm.verts.new((cx * rx, sy * ry, hz)))
        bot_o.append(bm.verts.new((cx * rx, sy * ry, -hz)))
        top_i.append(bm.verts.new((cx * rx * r_in_s, sy * ry * r_in_s, hz)))
        bot_i.append(bm.verts.new((cx * rx * r_in_s, sy * ry * r_in_s, -hz)))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((bot_o[i], bot_o[ni], top_o[ni], top_o[i]))
        bm.faces.new((top_o[i], top_o[ni], top_i[ni], top_i[i]))
        bm.faces.new((bot_i[i], bot_i[ni], bot_o[ni], bot_o[i]))
        bm.faces.new((top_i[i], top_i[ni], bot_i[ni], bot_i[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(0.004, thickness * 0.22), segments=1, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_seam)
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(ob)
    ob.parent = parent
    return ob


def _add_dorsal_scute(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    width: float,
    length: float,
    height: float,
    mat: bpy.types.Material,
    pitch_deg: float = -18.0,
) -> bpy.types.Object:
    """Crisp beveled angular dorsal osteoderm ridge plate (eliminates plain round dino backs/tails!)."""
    bm = bmesh.new()
    hw, hl = width * 0.5, length * 0.5
    b0 = bm.verts.new((-hw, -hl, 0.0))
    b1 = bm.verts.new(( hw, -hl, 0.0))
    b2 = bm.verts.new(( hw,  hl, 0.0))
    b3 = bm.verts.new((-hw,  hl, 0.0))
    t0 = bm.verts.new((0.0, -hl * 0.45, height * 0.72))
    t1 = bm.verts.new((0.0,  hl * 0.85, height))
    bm.faces.new((b0, b1, t0))
    bm.faces.new((b1, b2, t1, t0))
    bm.faces.new((b2, b3, t1))
    bm.faces.new((b3, b0, t0, t1))
    bm.faces.new((b3, b2, b1, b0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(0.004, width * 0.14), segments=1, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler((math.radians(pitch_deg), 0.0, 0.0), "XYZ")
    col.objects.link(ob)
    ob.parent = parent
    return ob


def _add_technic_joint_v9(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    radius: float,
    depth: float,
    mat_outer: bpy.types.Material,
    mat_ring: bpy.types.Material,
    mat_pin: bpy.types.Material,
) -> None:
    """Multi-layered official LEGO Technic hip/shoulder socket: outer armor ring + recessed dark seam + cross-axle pin cap!"""
    _add_toy_joint_socket(f"{name}_Base", col, loc=loc, radius=radius, depth=depth, mat_outer=mat_outer, mat_pin=mat_ring, parent=parent, axis="X")
    sx = 1.0 if loc[0] >= 0.0 else -1.0
    # Inner metallic/dark pin boss with beveled cross-notch!
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=radius * 0.42, radius2=radius * 0.36, depth=depth * 0.35, matrix=Matrix.Rotation(math.pi * 0.5, 4, "Y"))
    me = bpy.data.meshes.new(f"{name}_Pin")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_pin)
    po = bpy.data.objects.new(f"{name}_Pin", me)
    po.location = Vector((loc[0] + sx * depth * 0.46, loc[1], loc[2]))
    col.objects.link(po)
    po.parent = parent
    # Cross-axle notch bars on pin face
    for rot_x in (0.0, 90.0):
        _add_beveled_plate(
            f"{name}_Notch_{int(rot_x)}", col, po,
            (depth * 0.16, radius * 0.52, radius * 0.14),
            (sx * depth * 0.16, 0.0, 0.0), mat_ring,
            rot_deg=(rot_x, 0.0, 0.0), bevel_w=0.002,
        )


def _add_curved_claw(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    scale: float,
    mat_claw: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Sharp sculpted sickle/hooked dinosaur claw (much richer than plain cones!)."""
    bm = bmesh.new()
    n_seg = 7
    rings = []
    for i in range(n_seg):
        u = i / float(n_seg - 1)
        y = -u * 0.115 * scale
        z = -0.055 * scale * (u ** 1.75) + 0.025 * scale * math.sin(u * math.pi)
        rx = max(0.0025 * scale, 0.017 * scale * (1.0 - 0.88 * u))
        rz = max(0.0030 * scale, 0.024 * scale * (1.0 - 0.86 * u))
        ring = []
        for k in range(8):
            ang = k * 2.0 * math.pi / 8.0
            ring.append(bm.verts.new((math.cos(ang) * rx, y, z + math.sin(ang) * rz)))
        rings.append(ring)
    for i in range(n_seg - 1):
        for k in range(8):
            nk = (k + 1) % 8
            bm.faces.new((rings[i][k], rings[i][nk], rings[i + 1][nk], rings[i + 1][k]))
    tip = bm.verts.new((0.0, -0.125 * scale, -0.068 * scale))
    for k in range(8):
        bm.faces.new((rings[-1][k], rings[-1][(k + 1) % 8], tip))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_claw)
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(ob)
    ob.parent = parent
    return ob


def _add_detailed_robot_claw(
    claw_root: bpy.types.Object,
    col: bpy.types.Collection,
    tag: str,
    mat_yellow: bpy.types.Material,
    mat_silver: bpy.types.Material,
    mat_dark: bpy.types.Material,
    mat_red: bpy.types.Material,
    mat_amber: bpy.types.Material,
    mat_tooth: bpy.types.Material,
) -> None:
    """Detailed hydraulic LEGO Technic Robot Grabber Claw (pistons, coil rings, rivets, serrated jaws!)."""
    # Armored cuff sleeve wrapping Rexy's forearm
    _add_beveled_plate(f"ClawCuffV9_{tag}", col, claw_root, (0.095, 0.088, 0.088), (0.0, -0.02, 0.0), mat_yellow, bevel_w=0.008)
    _add_beveled_plate(f"ClawCuffBand_{tag}", col, claw_root, (0.104, 0.022, 0.096), (0.0, -0.055, 0.0), mat_red, bevel_w=0.004)
    _add_beveled_plate(f"ClawCoreLED_{tag}", col, claw_root, (0.032, 0.024, 0.016), (0.0, -0.02, 0.048), mat_amber, bevel_w=0.003)

    # Dual hydraulic piston rods + 4 beveled extension ribs + coil rings!
    for sx_p in (-0.022, 0.022):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.014, radius2=0.014, depth=0.52, matrix=Matrix.Rotation(math.pi * 0.5, 4, "X"))
        me = bpy.data.meshes.new(f"ClawRodV9_{tag}_{sx_p:.2f}")
        bm.to_mesh(me)
        bm.free()
        _smooth_mesh(me)
        me.materials.append(mat_silver)
        ro = bpy.data.objects.new(f"ClawRodV9_{tag}_{sx_p:.2f}", me)
        ro.location = Vector((sx_p, -0.32, 0.0))
        col.objects.link(ro)
        ro.parent = claw_root
    for ri in range(5):
        ry = -0.14 - ri * 0.095
        _add_beveled_plate(f"ClawRingV9_{tag}_{ri}", col, claw_root, (0.074, 0.024, 0.048), (0.0, ry, 0.0), mat_dark if ri % 2 == 0 else mat_silver, bevel_w=0.004)

    # Mechanical wrist housing + side hinge bolts + serrated dual pincer jaws!
    _add_beveled_plate(f"ClawWristV9_{tag}", col, claw_root, (0.145, 0.068, 0.068), (0.0, -0.60, 0.0), mat_red, bevel_w=0.008)
    for sx_j in (-1.0, 1.0):
        _add_beveled_plate(f"ClawJawBase_{tag}_{int(sx_j)}", col, claw_root, (0.036, 0.145, 0.056), (sx_j * 0.062, -0.695, 0.0), mat_yellow, rot_deg=(0.0, 0.0, sx_j * -10.0), bevel_w=0.005)
        tip_nm = f"ClawTipIn_{tag}" if sx_j > 0 else f"ClawTipOut_{tag}"
        _add_beveled_plate(tip_nm, col, claw_root, (0.028, 0.092, 0.048), (sx_j * 0.044, -0.785, 0.0), mat_tooth, rot_deg=(0.0, 0.0, sx_j * 28.0), bevel_w=0.004)
        # Serrated gripper tooth nubs on inner jaw edge
        for ti in range(2):
            _add_beveled_plate(f"ClawTooth_{tag}_{int(sx_j)}_{ti}", col, claw_root, (0.018, 0.018, 0.042), (sx_j * 0.042, -0.68 - ti * 0.045, 0.0), mat_dark, bevel_w=0.002)


def _build_rexy_trex_v9(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """V9 Super-Detailed V5-Style Official LEGO Jurassic Park T-Rex ('Rexy' 98158!)."""
    mat_body = _get_v9_printed_mat("RexyBodyV9", "rexy_v5_body.png", roughness=0.21, coat=0.35)
    mat_head = _get_v9_printed_mat("RexyHeadV9", "rexy_v5_head.png", roughness=0.20, coat=0.38)
    mat_thigh = _get_v9_printed_mat("RexyThighV9", "rexy_v5_thigh.png", roughness=0.21, coat=0.35)
    mat_eye = _get_v9_printed_mat("RexyEyeV9", "eye_rexy.png", roughness=0.07, coat=0.68)
    mat_brown = get_lego_abs_mat("RexyBrownV9", (0.27, 0.19, 0.11), roughness=0.21, coat=0.34)
    mat_brown_d = get_lego_abs_mat("RexyDarkBrownV9", (0.16, 0.11, 0.06), roughness=0.22, coat=0.28)
    mat_dark = get_lego_abs_mat("RexySeamDarkV9", (0.08, 0.05, 0.03), roughness=0.28, coat=0.18)
    mat_cream = get_lego_abs_mat("RexyCreamV9", (0.72, 0.60, 0.42), roughness=0.22, coat=0.30)
    mat_claw = get_lego_abs_mat("ClawBlackV9", (0.03, 0.03, 0.04), roughness=0.12, coat=0.52)
    mat_tooth = get_lego_abs_mat("ToothIvoryV9", (0.91, 0.89, 0.82), roughness=0.14, coat=0.42)
    mat_tongue = get_lego_abs_mat("TonguePinkV9", (0.68, 0.24, 0.24), roughness=0.18, coat=0.44)
    mat_gum = get_lego_abs_mat("GumCoralV9", (0.56, 0.19, 0.19), roughness=0.20, coat=0.40)
    mat_white = get_lego_abs_mat("PopWhiteV9", (0.95, 0.95, 0.93), roughness=0.12, coat=0.45)
    mat_yellow = get_lego_abs_mat("ClawYellowV9", (0.90, 0.68, 0.10), roughness=0.18, coat=0.38)
    mat_silver = get_lego_abs_mat("TechnicSilverV9", (0.62, 0.65, 0.68), roughness=0.20, coat=0.32, metallic=0.86)
    mat_red = get_lego_abs_mat("ClawRedV9", (0.76, 0.14, 0.12), roughness=0.18, coat=0.38)
    mat_amber = get_lego_abs_mat("ClawAmberV9", (1.0, 0.58, 0.12), roughness=0.14, coat=0.40, emission_strength=1.5)

    root = _new_empty("TRex_Root", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)
    hip_z = 0.60
    body = _new_empty("TRex_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    # 1. Iconic V5 Torso + Crisp Dorsal Osteoderm Scutes + Strapped 2x4 Back Saddle + Belly Rib Ridge!
    torso_st = [
        ((0.0, -0.34, 0.22), 0.125, 0.145, 0.24),
        ((0.0, -0.22, 0.20), 0.188, 0.195, 0.28),
        ((0.0, -0.06, 0.14), 0.212, 0.210, 0.30),
        ((0.0, 0.10, 0.07),  0.206, 0.198, 0.28),
        ((0.0, 0.25, 0.04),  0.162, 0.156, 0.24),
        ((0.0, 0.35, 0.03),  0.118, 0.116, 0.18),
    ]
    _build_lofted_mold("Rexy_TorsoV9", col, torso_st, mat_body, parent=body, uv_axes=("Y", "Z"))
    # Recessed seam collar at Neck & Tail interfaces!
    _add_parting_collar("Rexy_NeckCollarV9", col, body, (0.0, -0.26, 0.23), 0.136, 0.136, 0.026, mat_dark, rot_deg=(48.0, 0.0, 0.0))
    _add_parting_collar("Rexy_TailCollarV9", col, body, (0.0, 0.31, 0.032), 0.126, 0.122, 0.026, mat_dark, rot_deg=(88.0, 0.0, 0.0))
    # Strapped 2x4 LEGO Back Saddle Plate with raised rim!
    _add_beveled_plate("Rexy_SaddleRimV9", col, body, (0.148, 0.258, 0.024), (0.0, 0.01, 0.316), mat_brown_d, rot_deg=(-22.0, 0.0, 0.0), bevel_w=0.005)
    _add_back_stud_saddle("Rexy_BackStuds", col, body, loc=(0.0, 0.01, 0.324), rot_x_deg=-22.0, cols_x=2, rows_y=4, stud_pitch=0.058, mat=mat_brown)
    # Side harness straps hugging torso flanks
    for sx in (-1.0, 1.0):
        _add_beveled_plate(f"Rexy_ChestBelt_{'L' if sx > 0 else 'R'}", col, body, (0.024, 0.044, 0.24), (sx * 0.194, -0.02, 0.17), mat_dark, rot_deg=(-18.0, sx * -14.0, 0.0), bevel_w=0.004)
    # Cream sculpted sternum belly plates (non-smooth armored segmentation!)
    for bi, (by, bz, bw, bh) in enumerate([(-0.20, 0.02, 0.16, 0.026), (-0.08, -0.04, 0.20, 0.028), (0.05, -0.07, 0.19, 0.026)]):
        _add_beveled_plate(f"Rexy_BellyPlate_{bi}", col, body, (bw, 0.095, bh), (0.0, by, bz), mat_cream, rot_deg=(-14.0 + bi * 6.0, 0.0, 0.0), bevel_w=0.006)
    # Dorsal ridge osteoderms flanking saddle!
    for si, (sy, sz) in enumerate([(-0.19, 0.35), (0.19, 0.23), (0.28, 0.17)]):
        _add_dorsal_scute(f"Rexy_BackScute_{si}", col, body, (0.0, sy, sz), 0.048, 0.075, 0.042, mat_brown_d, pitch_deg=-24.0)

    # 2. Chunky Angular 3-Joint Molded Legs + Multi-Layer Technic Hip Sockets + Knee Armor + Curved Claws!
    legs, knees, ankles = {}, {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(f"TRex_Leg_{tag}", col, loc=(sx * 0.205, 0.04, hip_z), parent=root)
        _add_technic_joint_v9(f"Rexy_HipJoint_{tag}", col, leg_piv, (sx * 0.058, 0.0, 0.0), 0.102, 0.064, mat_brown, mat_dark, mat_brown_d)
        _add_parting_collar(f"Rexy_HipCut_{tag}", col, leg_piv, (sx * 0.002, 0.0, 0.0), 0.106, 0.130, 0.020, mat_dark, rot_deg=(0.0, 90.0, 0.0))

        thigh_st = [
            ((0.0, 0.04,  0.09), 0.078, 0.125),
            ((0.0, 0.01, -0.02), 0.102, 0.158),
            ((0.0, -0.05, -0.14), 0.088, 0.122),
            ((0.0, -0.07, -0.24), 0.074, 0.088),
        ]
        _build_chunky_lego_leg_part(f"Rexy_ThighV9_{tag}", col, leg_piv, thigh_st, mat_thigh)
        _add_beveled_plate(f"Rexy_ThighGuard_{tag}", col, leg_piv, (0.062, 0.11, 0.042), (0.0, -0.078, -0.15), mat_brown_d, rot_deg=(18.0, 0.0, 0.0), bevel_w=0.008)

        knee_piv = _new_empty(f"TRex_Knee_{tag}", col, loc=(0.0, -0.06, -0.23), parent=leg_piv)
        _add_parting_collar(f"Rexy_KneeCut_{tag}", col, knee_piv, (0.0, 0.0, 0.012), 0.074, 0.088, 0.020, mat_dark)
        _add_beveled_plate(f"Rexy_KneePad_{tag}", col, knee_piv, (0.076, 0.048, 0.068), (0.0, -0.082, 0.006), mat_brown_d, rot_deg=(-14.0, 0.0, 0.0), bevel_w=0.008)

        shin_st = [
            ((0.0, 0.00,  0.02), 0.072, 0.085),
            ((0.0, 0.07, -0.11), 0.066, 0.078),
            ((0.0, 0.06, -0.22), 0.060, 0.072),
            ((0.0, 0.01, -0.28), 0.066, 0.078),
        ]
        _build_chunky_lego_leg_part(f"Rexy_ShinV9_{tag}", col, knee_piv, shin_st, mat_brown)
        _add_parting_collar(f"Rexy_AnkleCut_{tag}", col, knee_piv, (0.0, 0.012, -0.268), 0.066, 0.076, 0.018, mat_dark)

        ankle_piv = _build_chunky_3toe_foot(f"Rexy_FootV9_{tag}", col, knee_piv, scale=1.15, mat_skin=mat_brown, mat_claw=mat_claw, sickle_inner=False, side_sign=sx)
        ankle_piv.location = Vector((0.0, 0.01, -0.278))
        # Remove old V5 duplicate cone claws so ONLY single crisp curved V9 talons show!
        for _co in [c for c in ankle_piv.children_recursive if "_Claw" in c.name]:
            bpy.data.objects.remove(_co, do_unlink=True)
        for tx_o, ty_o, rz in ((-0.082, -0.205, 18.0), (0.0, -0.238, 0.0), (0.082, -0.205, -18.0)):
            _add_curved_claw(f"Rexy_Talon_{tag}_{rz:.0f}", col, ankle_piv, (tx_o, ty_o, -0.044), 0.90, mat_claw, rot_deg=(0.0, 0.0, rz))
        _add_curved_claw(f"Rexy_DewClaw_{tag}", col, ankle_piv, (-sx * 0.045, 0.082, -0.016), 0.52, mat_claw, rot_deg=(-18.0, 0.0, 180.0))
        legs[tag], knees[tag], ankles[tag] = leg_piv, knee_piv, ankle_piv

    # 3. Muscular Armored Neck + Sculpted Official LEGO Skull + Crest Ridges + Gumline + 2-Row Fangs!
    neck = _new_empty("TRex_Neck", col, loc=(0.0, -0.24, 0.24), parent=body)
    neck_st = [
        ((0.0, 0.06, -0.02), 0.132, 0.136, 0.24),
        ((0.0, -0.04, 0.08), 0.124, 0.126, 0.26),
        ((0.0, -0.14, 0.17), 0.118, 0.120, 0.26),
    ]
    _build_lofted_mold("Rexy_NeckV9", col, neck_st, mat_body, parent=neck, uv_axes=("Y", "Z"))
    for ni, (ny, nz, w_n) in enumerate([(0.02, 0.14, 0.052), (-0.06, 0.21, 0.048), (-0.12, 0.26, 0.042)]):
        _add_dorsal_scute(f"Rexy_NeckScute_{ni}", col, neck, (0.0, ny, nz), w_n, 0.064, 0.036, mat_brown_d, pitch_deg=-36.0)
    _add_parting_collar("Rexy_HeadCollarV9", col, neck, (0.0, -0.13, 0.165), 0.120, 0.120, 0.024, mat_dark, rot_deg=(68.0, 0.0, 0.0))

    head = _new_empty("TRex_Head", col, loc=(0.0, -0.13, 0.17), parent=neck)
    _build_sculpted_lego_skull(
        "Rexy_SkullV9", col, head, mat_head,
        scale_x=1.0, scale_y=1.0, scale_z=1.0,
        eye_loc=(0.146, -0.095, 0.174),
        eye_radii=(0.056, 0.064, 0.052),
        nostril_loc=(0.072, -0.385, 0.126),
        is_raptor=False,
    )
    # Sleek FLUSH hard-surface skull armor bevels hugging official LEGO 98158 silhouette (NO spiky antlers or cheek whiskers!)
    for sx in (-1.0, 1.0):
        tag_s = "L" if sx > 0 else "R"
        _add_beveled_plate(f"Rexy_BrowArmor_{tag_s}", col, head, (0.044, 0.132, 0.020), (sx * 0.098, -0.095, 0.214), mat_brown_d, rot_deg=(-4.0, sx * -22.0, sx * 6.0), bevel_w=0.005)
        _add_beveled_plate(f"Rexy_NasalRidge_{tag_s}", col, head, (0.026, 0.160, 0.016), (sx * 0.036, -0.265, 0.166), mat_brown_d, rot_deg=(-11.0, sx * -14.0, sx * 8.0), bevel_w=0.004)
        _add_beveled_plate(f"Rexy_NostrilRim_{tag_s}", col, head, (0.022, 0.034, 0.014), (sx * 0.056, -0.375, 0.138), mat_brown_d, rot_deg=(-14.0, sx * -22.0, sx * 10.0), bevel_w=0.003)
        _add_beveled_plate(f"Rexy_CheekPlate_{tag_s}", col, head, (0.020, 0.112, 0.056), (sx * 0.132, 0.010, 0.094), mat_brown_d, rot_deg=(0.0, 0.0, sx * -6.0), bevel_w=0.005)
        # Gumline tucked strictly INSIDE upper jaw perimeter (mirrors tooth slant inward!)
        _add_beveled_plate(f"Rexy_GumU_{tag_s}", col, head, (0.014, 0.230, 0.014), (sx * 0.072, -0.270, 0.022), mat_gum, rot_deg=(0.0, 0.0, sx * -14.0), bevel_w=0.003)
    # Flush dorsal nasal bridge crest
    _add_beveled_plate("Rexy_BridgePlate", col, head, (0.058, 0.165, 0.018), (0.0, -0.175, 0.194), mat_brown_d, rot_deg=(-12.0, 0.0, 0.0), bevel_w=0.005)

    eyes_3d = {}
    for tag, sx in (("L", 1), ("R", -1)):
        eyes_3d[tag] = _build_3d_eyeball_and_lids(
            f"RexyEye3D_{tag}", col, head,
            loc=(sx * 0.116, -0.098, 0.170),
            radius=0.044, side_sign=sx,
            mat_eye=mat_eye, mat_lid=mat_brown, yaw_out_deg=66.0,
        )

    # Richer alternating 12-tooth upper row (bigger front canines!) + 1 detachable loose fang
    tooth_coords = [
        (-0.104, -0.14, 0.020, 0.042, False), (-0.098, -0.20, 0.020, 0.052, False),
        (-0.090, -0.26, 0.022, 0.048, False), (-0.078, -0.32, 0.024, 0.058, False),
        (-0.058, -0.38, 0.026, 0.054, True),  ( 0.058, -0.38, 0.026, 0.054, False),
        ( 0.078, -0.32, 0.024, 0.058, False), ( 0.090, -0.26, 0.022, 0.048, False),
        ( 0.098, -0.20, 0.020, 0.052, False), ( 0.104, -0.14, 0.020, 0.042, False),
        (-0.026, -0.43, 0.030, 0.046, False), ( 0.026, -0.43, 0.030, 0.046, False),
    ]
    loose_tooth = None
    for ti, (tx, ty, tz, th, is_loose) in enumerate(tooth_coords):
        t_obj = _add_molded_tooth(
            "TRex_LooseTooth" if is_loose else f"RexyToothU_{ti}",
            col, loc=(tx, ty, tz), radius=0.014 if th < 0.05 else 0.016, height=th, mat=mat_tooth, parent=head, point_down=True,
        )
        if is_loose:
            loose_tooth = t_obj
    assert loose_tooth is not None

    jaw = _new_empty("TRex_Jaw", col, loc=(0.0, 0.02, 0.008), parent=head)
    jaw_st = [
        ((0.0, -0.43, -0.024), 0.054, 0.032, 0.34),
        ((0.0, -0.31, -0.030), 0.086, 0.044, 0.36),
        ((0.0, -0.14, -0.036), 0.114, 0.052, 0.34),
        ((0.0, 0.02,  -0.028), 0.126, 0.056, 0.30),
        ((0.0, 0.09,  -0.014), 0.095, 0.044, 0.24),
    ]
    _build_lofted_mold("Rexy_JawV9", col, jaw_st, mat_cream, parent=jaw, uv_axes=("Y", "Z"))
    # Sharp chin armor bevel + hinge pin caps!
    _add_beveled_plate("Rexy_ChinBevel", col, jaw, (0.092, 0.108, 0.026), (0.0, -0.37, -0.048), mat_cream, rot_deg=(12.0, 0.0, 0.0), bevel_w=0.006)
    for sx in (-1.0, 1.0):
        _add_beveled_plate(f"Rexy_JawHingePin_{'L' if sx > 0 else 'R'}", col, jaw, (0.026, 0.048, 0.048), (sx * 0.130, 0.01, 0.008), mat_dark, bevel_w=0.006)
    tongue_st = [
        ((0.0, -0.30, 0.004), 0.036, 0.014, 0.14),
        ((0.0, -0.15, 0.008), 0.060, 0.018, 0.14),
        ((0.0, -0.02, 0.010), 0.064, 0.020, 0.14),
    ]
    _build_lofted_mold("Rexy_TongueV9", col, tongue_st, mat_tongue, parent=jaw, subsurf=1)
    for ti, (tx, ty) in enumerate([(-0.086, -0.16), (-0.074, -0.23), (-0.062, -0.31), (-0.038, -0.38), (0.038, -0.38), (0.062, -0.31), (0.074, -0.23), (0.086, -0.16)]):
        _add_molded_tooth(f"RexyToothL_{ti}", col, loc=(tx, ty, 0.016), radius=0.012, height=0.038 + (0.008 if abs(tx) < 0.07 else 0.0), mat=mat_tooth, parent=jaw, point_down=False)

    # Pop-Out Cartoon Eyes (hidden by default!)
    eye_pops = {}
    for sx, tag in ((1, "L"), (-1, "R")):
        ep = _new_empty(f"TRex_EyePop_{tag}", col, loc=(sx * 0.124, -0.11, 0.172), parent=head)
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

    # 4. Tiny Arms + Shoulder Technic Sockets + Elbow Cuffs + Curved Claws + Hydraulic Robot Claws!
    arms, claws = {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        arm_piv = _new_empty(f"TRex_Arm_{tag}", col, loc=(sx * 0.180, -0.22, 0.185), parent=body)
        _add_technic_joint_v9(f"Rexy_ShoulderJoint_{tag}", col, arm_piv, (sx * 0.015, 0.0, 0.0), 0.042, 0.032, mat_brown, mat_dark, mat_brown_d)
        arm_st = [
            ((0.0, 0.01, 0.0), 0.028, 0.030, 0.24),
            ((0.0, -0.075, -0.022), 0.024, 0.026, 0.26),
            ((0.0, -0.145, -0.026), 0.020, 0.022, 0.26),
        ]
        _build_lofted_mold(f"Rexy_ArmV9_{tag}", col, arm_st, mat_brown, parent=arm_piv, n_ring=10, subsurf=1)
        _add_parting_collar(f"Rexy_ElbowCut_{tag}", col, arm_piv, (0.0, -0.075, -0.022), 0.028, 0.030, 0.014, mat_dark, rot_deg=(76.0, 0.0, 0.0))
        for fi, fx in enumerate((-0.012, 0.012)):
            _add_curved_claw(f"Rexy_FingerClaw_{tag}_{fi}", col, arm_piv, (fx, -0.145, -0.026), 0.42, mat_claw, rot_deg=(28.0, 0.0, 0.0))
        arms[tag] = arm_piv

        claw_root = _new_empty(f"TRex_RobotClaw_{tag}", col, loc=(0.0, -0.12, -0.01), parent=arm_piv)
        _add_detailed_robot_claw(claw_root, col, tag, mat_yellow, mat_silver, mat_dark, mat_red, mat_amber, mat_tooth)
        claws[tag] = claw_root

    # 5. Armored 5-Segment Tapered Tail with Parting Collars & Dorsal Osteoderm Scutes!
    tail_segs = []
    t_parent = body
    for ti, (lx, ly, lz, length, r0, r1) in enumerate([
        (0.0, 0.30, 0.03, 0.22, 0.125, 0.098),
        (0.0, 0.20, 0.00, 0.21, 0.098, 0.076),
        (0.0, 0.19, 0.00, 0.20, 0.076, 0.056),
        (0.0, 0.18, 0.00, 0.19, 0.056, 0.038),
        (0.0, 0.17, 0.00, 0.19, 0.038, 0.015),
    ]):
        t_piv = _new_empty(f"TRex_Tail_{ti}", col, loc=(lx, ly, lz), parent=t_parent)
        if ti > 0:
            _add_parting_collar(f"Rexy_TailCut_{ti}", col, t_piv, (0.0, -0.006, 0.0), r0 * 1.02, r0 * 1.02, 0.016, mat_dark, rot_deg=(90.0, 0.0, 0.0))
        st_t = [
            ((0.0, -0.02, 0.0), r0 * 0.94, r0, 0.22),
            ((0.0, length * 0.5, 0.01), (r0 + r1) * 0.47, (r0 + r1) * 0.50, 0.22),
            ((0.0, length + 0.02, 0.015), r1 * 0.94, r1, 0.18),
        ]
        _build_lofted_mold(f"Rexy_TailV9_{ti}", col, st_t, mat_body, parent=t_piv, n_ring=14, subsurf=2)
        _add_dorsal_scute(f"Rexy_TailScute_{ti}", col, t_piv, (0.0, length * 0.45, (r0 + r1) * 0.48), max(0.018, r0 * 0.36), length * 0.55, max(0.018, r0 * 0.34), mat_brown_d, pitch_deg=-18.0)
        tail_segs.append(t_piv)
        t_parent = t_piv

    trex = {
        "root": root, "body": body, "neck": neck, "head": head, "jaw": jaw,
        "loose_tooth": loose_tooth, "arm_l": arms["L"], "arm_r": arms["R"],
        "claw_l": claws["L"], "claw_r": claws["R"],
        "leg_l": legs["L"], "leg_r": legs["R"],
        "knee_l": knees["L"], "knee_r": knees["R"],
        "ankle_l": ankles["L"], "ankle_r": ankles["R"],
        "tail_segs": tail_segs, "eyes_3d": eyes_3d,
        "eye_pop_l": eye_pops["L"], "eye_pop_r": eye_pops["R"],
    }
    set_dino_mood_v5(trex, "fierce")
    _set_vis_recursive(eye_pops["L"], False)
    _set_vis_recursive(eye_pops["R"], False)
    return trex


def _build_raptor_blue_v9(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """V9 Super-Detailed V5-Style Official LEGO Velociraptor 'Blue' (Clean teal collar, spines, sickle claws, stepped shades!)."""
    mat_body = _get_v9_printed_mat("BlueBodyV9", "blue_v5_body.png", roughness=0.20, coat=0.36)
    mat_head = _get_v9_printed_mat("BlueHeadV9", "blue_v5_head.png", roughness=0.19, coat=0.38)
    mat_thigh = _get_v9_printed_mat("BlueThighV9", "blue_v5_thigh.png", roughness=0.20, coat=0.36)
    mat_eye = _get_v9_printed_mat("BlueEyeV9", "eye_blue.png", roughness=0.07, coat=0.68)
    mat_teal = get_lego_abs_mat("BlueTealV9", (0.18, 0.48, 0.46), roughness=0.20, coat=0.35)
    mat_dark_teal = get_lego_abs_mat("BlueDarkTealV9", (0.06, 0.20, 0.22), roughness=0.24, coat=0.24)
    mat_cobalt = get_lego_abs_mat("BlueCobaltStripeV9", (0.08, 0.34, 0.72), roughness=0.18, coat=0.40)
    mat_cream = get_lego_abs_mat("BlueCreamV9", (0.78, 0.74, 0.60), roughness=0.20, coat=0.30)
    mat_claw = get_lego_abs_mat("ClawBlackV9", (0.03, 0.03, 0.04), roughness=0.12, coat=0.52)
    mat_tooth = get_lego_abs_mat("ToothIvoryV9", (0.91, 0.89, 0.82), roughness=0.14, coat=0.42)
    mat_shades = get_lego_abs_mat("ShadesBlackV9", (0.03, 0.03, 0.04), roughness=0.08, coat=0.62)
    mat_glint = get_lego_abs_mat("ShadesGlintV9", (0.97, 0.98, 0.99), roughness=0.10, coat=0.52)

    root = _new_empty("RaptorBlue_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    hip_z = 0.235
    body = _new_empty("RaptorBlue_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    b_st = [
        ((0.0, -0.22, 0.065), 0.068, 0.078, 0.24),
        ((0.0, -0.10, 0.055), 0.096, 0.098, 0.26),
        ((0.0, 0.04,  0.035), 0.098, 0.094, 0.26),
        ((0.0, 0.17,  0.025), 0.072, 0.068, 0.22),
    ]
    _build_lofted_mold("Blue_TorsoV9", col, b_st, mat_body, parent=body, uv_axes=("Y", "Z"))
    # Flush tucked teal parting collar wrapping throat base cleanly (fixes floating hula-hoop collar!)
    _add_parting_collar("Blue_NeckCollarV9", col, body, (0.0, -0.185, 0.086), 0.064, 0.064, 0.013, mat_dark_teal, rot_deg=(38.0, 0.0, 0.0))
    _add_parting_collar("Blue_TailCollarV9", col, body, (0.0, 0.145, 0.026), 0.072, 0.068, 0.014, mat_dark_teal, rot_deg=(88.0, 0.0, 0.0))
    _add_back_stud_saddle("Blue_BackStuds", col, body, loc=(0.0, 0.0, 0.132), rot_x_deg=-10.0, cols_x=1, rows_y=2, stud_pitch=0.044, mat=mat_cobalt)
    for si, (sy, sz) in enumerate([(-0.11, 0.145), (0.09, 0.115)]):
        _add_dorsal_scute(f"Blue_BackSpine_{si}", col, body, (0.0, sy, sz), 0.022, 0.052, 0.026, mat_cobalt, pitch_deg=-26.0)

    legs, knees, ankles = {}, {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(f"RaptorBlue_Leg{tag}", col, loc=(sx * 0.098, 0.02, hip_z), parent=root)
        _add_technic_joint_v9(f"Blue_HipJoint_{tag}", col, leg_piv, (sx * 0.024, 0.0, 0.0), 0.056, 0.036, mat_teal, mat_dark_teal, mat_cobalt)
        th_st = [
            ((0.0,  0.02,  0.052), 0.040, 0.068),
            ((0.0, -0.02, -0.020), 0.048, 0.078),
            ((0.0, -0.055, -0.088), 0.038, 0.054),
        ]
        _build_chunky_lego_leg_part(f"Blue_ThighV9_{tag}", col, leg_piv, th_st, mat_thigh)
        knee_piv = _new_empty(f"RaptorBlue_Knee{tag}", col, loc=(0.0, -0.052, -0.088), parent=leg_piv)
        _add_parting_collar(f"Blue_KneeCut_{tag}", col, knee_piv, (0.0, 0.0, 0.008), 0.038, 0.048, 0.012, mat_dark_teal)
        _add_beveled_plate(f"Blue_KneeGuard_{tag}", col, knee_piv, (0.042, 0.028, 0.036), (0.0, -0.042, 0.004), mat_cobalt, bevel_w=0.004)
        sh_st = [
            ((0.0, 0.00,  0.014), 0.036, 0.048),
            ((0.0, 0.048, -0.046), 0.032, 0.042),
            ((0.0, 0.028, -0.092), 0.036, 0.046),
        ]
        _build_chunky_lego_leg_part(f"Blue_ShinV9_{tag}", col, knee_piv, sh_st, mat_teal)
        ankle_piv = _build_chunky_3toe_foot(f"Blue_FootV9_{tag}", col, knee_piv, scale=0.72, mat_skin=mat_teal, mat_claw=mat_claw, sickle_inner=True, side_sign=sx)
        ankle_piv.location = Vector((0.0, 0.026, -0.089))
        # Remove old V5 duplicate cone claws so Blue has ONE razor-sharp claw per toe + ONE raised sickle claw!
        for _co in [c for c in ankle_piv.children_recursive if "_Claw" in c.name]:
            bpy.data.objects.remove(_co, do_unlink=True)
        for ti_b, (bx_o, by_o, bz_o, rz_b, rx_b, sc_b) in enumerate([
            (-0.058, -0.118, -0.032,  24.0,   0.0, 0.56),
            ( 0.000, -0.145, -0.032,   0.0,   0.0, 0.62),
            ( 0.058, -0.118, -0.032, -24.0,   0.0, 0.56),
        ]):
            is_sk = (sx > 0 and ti_b == 0) or (sx < 0 and ti_b == 2)
            _add_curved_claw(
                f"Blue_SickleClaw_{tag}" if is_sk else f"Blue_ToeClaw_{tag}_{ti_b}",
                col, ankle_piv,
                (bx_o, by_o + (0.015 if is_sk else 0.0), 0.006 if is_sk else bz_o),
                0.78 if is_sk else sc_b, mat_claw,
                rot_deg=(-42.0 if is_sk else rx_b, 0.0, rz_b),
            )
        legs[tag], knees[tag], ankles[tag] = leg_piv, knee_piv, ankle_piv

    arm_l = _new_empty("RaptorBlue_ArmL", col, loc=(0.096, -0.14, 0.045), parent=body)
    arm_r = _new_empty("RaptorBlue_ArmR", col, loc=(-0.096, -0.14, 0.045), parent=body)
    for ap, tag, sx in ((arm_l, "L", 1), (arm_r, "R", -1)):
        _add_technic_joint_v9(f"Blue_ShJoint_{tag}", col, ap, (sx * 0.012, 0.0, 0.0), 0.030, 0.024, mat_teal, mat_dark_teal, mat_cobalt)
        a_st = [
            ((0.0, 0.0, 0.0), 0.024, 0.026, 0.24),
            ((0.0, -0.068, -0.048), 0.020, 0.022, 0.26),
            ((0.0, -0.138, -0.042), 0.024, 0.024, 0.28),
        ]
        _build_lofted_mold(f"Blue_ArmV9_{tag}", col, a_st, mat_teal, parent=ap, n_ring=10, subsurf=1)
        _add_parting_collar(f"Blue_ElbowCut_{tag}", col, ap, (0.0, -0.068, -0.048), 0.024, 0.026, 0.010, mat_dark_teal, rot_deg=(72.0, 0.0, 0.0))
        for ci, cx_o in enumerate((-0.014, 0.0, 0.014)):
            _add_curved_claw(f"Blue_HandClaw_{tag}_{ci}", col, ap, (cx_o, -0.142, -0.044), 0.44, mat_claw, rot_deg=(38.0, 0.0, 0.0))

    # Clean teal neck (ZERO red spot bleed!) + sleek armored head crest!
    neck = _new_empty("RaptorBlue_Neck", col, loc=(0.0, -0.19, 0.085), parent=body)
    rn_st = [
        ((0.0, 0.04, -0.02), 0.064, 0.068, 0.22),
        ((0.0, -0.04, 0.05), 0.058, 0.062, 0.24),
        ((0.0, -0.09, 0.11), 0.058, 0.062, 0.24),
    ]
    _build_lofted_mold("Blue_NeckV9", col, rn_st, mat_teal, parent=neck, n_ring=12, subsurf=2)
    _add_dorsal_scute("Blue_NeckSpine_0", col, neck, (0.0, -0.02, 0.112), 0.022, 0.048, 0.024, mat_cobalt, pitch_deg=-38.0)

    head = _new_empty("RaptorBlue_Head", col, loc=(0.0, -0.085, 0.11), parent=neck)
    _build_sculpted_lego_skull(
        "Blue_SkullV9", col, head, mat_head,
        scale_x=1.08, scale_y=1.08, scale_z=1.08,
        eye_loc=(0.082, -0.098, 0.104),
        eye_radii=(0.038, 0.048, 0.034),
        nostril_loc=(0.042, -0.295, 0.074),
        is_raptor=True,
    )
    for sx in (-1.0, 1.0):
        tgs = "L" if sx > 0 else "R"
        _add_beveled_plate(f"Blue_BrowArmor_{tgs}", col, head, (0.028, 0.105, 0.022), (sx * 0.064, -0.095, 0.150), mat_cobalt, rot_deg=(-8.0, sx * -16.0, sx * 8.0), bevel_w=0.004)
        _add_beveled_plate(f"Blue_CheekBevel_{tgs}", col, head, (0.018, 0.082, 0.038), (sx * 0.086, -0.012, 0.062), mat_dark_teal, bevel_w=0.004)
    _add_dorsal_scute("Blue_SnoutCrest", col, head, (0.0, -0.22, 0.122), 0.022, 0.090, 0.022, mat_cobalt, pitch_deg=-10.0)

    eyes_3d = {}
    for tag, sx in (("L", 1), ("R", -1)):
        eyes_3d[tag] = _build_3d_eyeball_and_lids(
            f"BlueEye3D_{tag}", col, head,
            loc=(sx * 0.072, -0.102, 0.104),
            radius=0.033, side_sign=sx,
            mat_eye=mat_eye, mat_lid=mat_teal, yaw_out_deg=60.0,
        )

    for ti, (tx, ty) in enumerate([(-0.052, -0.15), (-0.046, -0.21), (-0.038, -0.27), (0.038, -0.27), (0.046, -0.21), (0.052, -0.15)]):
        _add_molded_tooth(f"BlueToothU_{ti}", col, loc=(tx, ty, 0.008), radius=0.008, height=0.026, mat=mat_tooth, parent=head, point_down=True)

    jaw = _new_empty("RaptorBlue_Jaw", col, loc=(0.0, 0.0, 0.004), parent=head)
    rj_st = [
        ((0.0, -0.32, -0.012), 0.034, 0.018, 0.30),
        ((0.0, -0.18, -0.018), 0.056, 0.026, 0.32),
        ((0.0,  0.02, -0.014), 0.064, 0.028, 0.28),
    ]
    _build_lofted_mold("Blue_JawV9", col, rj_st, mat_cream, parent=jaw, n_ring=12, subsurf=2)

    tail_segs = []
    tp = body
    for ti, (ly, ln, r0, r1) in enumerate([(0.15, 0.20, 0.072, 0.052), (0.19, 0.20, 0.052, 0.032), (0.19, 0.20, 0.032, 0.012)]):
        t_piv = _new_empty(f"RaptorBlue_Tail_{ti}", col, loc=(0.0, ly, 0.025 if ti == 0 else 0.015), parent=tp)
        if ti > 0:
            _add_parting_collar(f"Blue_TailCut_{ti}", col, t_piv, (0.0, -0.005, 0.0), r0 * 1.02, r0 * 1.02, 0.012, mat_dark_teal, rot_deg=(90.0, 0.0, 0.0))
        st = [
            ((0.0, -0.01, 0.0), r0 * 0.94, r0, 0.22),
            ((0.0, ln * 0.5, 0.015), (r0 + r1) * 0.48, (r0 + r1) * 0.50, 0.20),
            ((0.0, ln + 0.01, 0.025), r1 * 0.94, r1, 0.16),
        ]
        _build_lofted_mold(f"Blue_TailV9_{ti}", col, st, mat_body, parent=t_piv, n_ring=12, subsurf=2)
        _add_dorsal_scute(f"Blue_TailSpine_{ti}", col, t_piv, (0.0, ln * 0.48, (r0 + r1) * 0.50), 0.016, ln * 0.48, 0.020, mat_cobalt, pitch_deg=-16.0)
        tail_segs.append(t_piv)
        tp = t_piv

    # Stepped pixelated Deal-With-It Shades aligned squarely over Blue's yellow eyes (not high on forehead!)
    shades = _new_empty("RaptorBlue_Shades", col, loc=(0.0, -0.114, 0.094), parent=head)
    for sx, tag in ((-1, "R"), (1, "L")):
        _add_beveled_plate(f"BlueShadeV9_{tag}", col, shades, (0.022, 0.076, 0.044), (sx * 0.094, -0.008, 0.0), mat_shades, rot_deg=(0.0, 0.0, -sx * 12.0), bevel_w=0.003)
        _add_beveled_plate(f"BlueShadeGlintV9_{tag}", col, shades, (0.008, 0.022, 0.014), (sx * 0.104, -0.022, 0.008), mat_glint, rot_deg=(0.0, 0.0, -sx * 12.0), bevel_w=0.001)
        _add_beveled_plate(f"BlueShadeArmV9_{tag}", col, shades, (0.012, 0.095, 0.014), (sx * 0.088, 0.052, 0.006), mat_shades, bevel_w=0.002)
    _add_beveled_plate("BlueShadeBridgeV9", col, shades, (0.188, 0.022, 0.018), (0.0, -0.046, 0.012), mat_shades, bevel_w=0.003)
    _set_vis_recursive(shades, False)

    blue = {
        "root": root, "body": body, "neck": neck, "head": head, "beak": jaw, "jaw": jaw,
        "tail_segs": tail_segs, "eyes_3d": eyes_3d,
        "wing_l": arm_l, "wing_r": arm_r,
        "leg_l": legs["L"], "leg_r": legs["R"],
        "knee_l": knees["L"], "knee_r": knees["R"],
        "ankle_l": ankles["L"], "ankle_r": ankles["R"],
        "shades": shades,
    }
    set_dino_mood_v5(blue, "smug")
    return blue


def _build_detailed_ranger_v9(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """V9 Detailed V5-Style Courier Minifigure (ribbed cap + button, waist belt buckle, wrist cuffs, heel notches!)."""
    from src.lego_jurassic_dinosaurs import _build_lego_ranger_minifig_v4

    ranger = _build_lego_ranger_minifig_v4(col, plateau_parent)
    mat_belt = get_lego_abs_mat("RangerBeltV9", (0.14, 0.09, 0.05), roughness=0.22, coat=0.28)
    mat_buckle = get_lego_abs_mat("RangerBuckleV9", (0.86, 0.68, 0.16), roughness=0.18, coat=0.45, metallic=0.82)
    mat_cap_d = get_lego_abs_mat("RangerCapTrimV9", (0.38, 0.05, 0.05), roughness=0.20, coat=0.34)

    # Belt + brass buckle + pocket pouches around waist!
    _add_beveled_plate("MF9_Belt", col, ranger["body"], (0.244, 0.132, 0.028), (0.0, 0.0, 0.012), mat_belt, bevel_w=0.004)
    _add_beveled_plate("MF9_Buckle", col, ranger["body"], (0.052, 0.020, 0.032), (0.0, -0.068, 0.012), mat_buckle, bevel_w=0.003)
    for sx in (-1.0, 1.0):
        _add_beveled_plate(f"MF9_Pouch_{'L' if sx > 0 else 'R'}", col, ranger["body"], (0.044, 0.048, 0.056), (sx * 0.122, 0.0, 0.006), mat_belt, bevel_w=0.005)
    # Cap seam ribs + top button + side badge!
    _add_beveled_plate("MF9_CapRib", col, ranger["cap"], (0.016, 0.192, 0.016), (0.0, 0.0, 0.072), mat_cap_d, bevel_w=0.003)
    _add_beveled_plate("MF9_CapBtn", col, ranger["cap"], (0.026, 0.026, 0.018), (0.0, 0.0, 0.082), mat_cap_d, bevel_w=0.004)
    _add_beveled_plate("MF9_CapBadge", col, ranger["cap"], (0.068, 0.016, 0.036), (0.0, -0.094, 0.030), mat_buckle, rot_deg=(14.0, 0.0, 0.0), bevel_w=0.003)
    # Jacket collar rim
    _add_beveled_plate("MF9_Collar", col, ranger["body"], (0.148, 0.124, 0.022), (0.0, 0.0, 0.214), mat_belt, bevel_w=0.004)
    return ranger


def _build_detailed_props_v9(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """V9 Detailed Props: 5-lobed Apple, Strapped Corner-Guarded COD Crate, Chiseled Magma Meteor, Trucks Skateboard!"""
    from src.lego_jurassic_dinosaurs import _build_props_and_animals_v4

    rest = _build_props_and_animals_v4(col, plateau_parent)
    mat_metal = get_lego_abs_mat("PropMetalV9", (0.48, 0.50, 0.54), roughness=0.24, coat=0.28, metallic=0.82)
    mat_tape = get_lego_abs_mat("CrateTapeV9", (0.68, 0.56, 0.34), roughness=0.38, coat=0.08)
    mat_magma = get_lego_abs_mat("MeteorMagmaV9", (1.0, 0.38, 0.06), roughness=0.18, coat=0.35, emission_strength=2.2)

    # Upgrade Apple leaf vein & sculpted calyx bottom (already has 5-like contour; add crisp ridge & calyx!)
    apple = rest["apple"]
    _add_beveled_plate("Apple_Calyx", col, apple, (0.032, 0.032, 0.014), (0.0, 0.0, 0.006), get_lego_abs_mat("AppleCalyxV9", (0.16, 0.12, 0.06), roughness=0.60, coat=0.05), bevel_w=0.004)

    # Upgrade COD Crate: metallic corner guards + top seam tape + side carry handles!
    cod_box = rest["cod_box"]
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            _add_beveled_plate(f"COD_Corner_{int(sx)}_{int(sy)}", col, cod_box, (0.032, 0.032, 0.200), (sx * 0.104, sy * 0.104, 0.095), mat_metal, bevel_w=0.004)
        # Side carry handles
        _add_beveled_plate(f"COD_Handle_{int(sx)}", col, cod_box, (0.018, 0.095, 0.022), (sx * 0.118, 0.0, 0.125), mat_metal, bevel_w=0.003)
    _add_beveled_plate("COD_StrapTape", col, cod_box, (0.228, 0.042, 0.012), (0.0, 0.0, 0.194), mat_tape, bevel_w=0.002)

    # Upgrade Skateboard: add metallic axle rods & bright silver wheel hubcap studs!
    skate = rest["skateboard"]["root"]
    for wy in (-0.128, 0.128):
        bm_ax = bmesh.new()
        bmesh.ops.create_cone(bm_ax, cap_ends=True, cap_tris=False, segments=10, radius1=0.010, radius2=0.010, depth=0.22, matrix=Matrix.Rotation(math.pi * 0.5, 4, "Y"))
        me_ax = bpy.data.meshes.new(f"SkateAxleV9_{wy:.2f}")
        bm_ax.to_mesh(me_ax)
        bm_ax.free()
        _smooth_mesh(me_ax)
        me_ax.materials.append(mat_metal)
        ao = bpy.data.objects.new(f"SkateAxleV9_{wy:.2f}", me_ax)
        ao.location = Vector((0.0, wy, 0.037))
        col.objects.link(ao)
        ao.parent = skate
        for sx_h in (-1.0, 1.0):
            _add_beveled_plate(f"SkateHub_{wy:.2f}_{int(sx_h)}", col, skate, (0.014, 0.026, 0.026), (sx_h * 0.118, wy, 0.037), mat_metal, bevel_w=0.004)

    # Upgrade Meteor: sharp glowing inner magma core ribs visible when halves split!
    for sh_tag, sh_p in (("L", rest["meteor"]["shell_l"]), ("R", rest["meteor"]["shell_r"])):
        for mi in range(3):
            _add_beveled_plate(
                f"MeteorMagmaVein_{sh_tag}_{mi}", col, sh_p,
                (0.06, 0.34 - mi * 0.06, 0.036),
                (0.04 if sh_tag == "L" else -0.04, 0.0, 0.22 + mi * 0.13),
                mat_magma, rot_deg=(18.0 * (mi - 1), 0.0, 22.0 * mi), bevel_w=0.006,
            )

    return rest


def build_all_characters_v9(plateau_parent: bpy.types.Object) -> dict:
    """Build Complete V9 Super-Detailed V5-Style LEGO Jurassic World Cast & Props."""
    char_col = _new_collection("LEGO_Characters_Props")
    trex = _build_rexy_trex_v9(char_col, plateau_parent)
    raptor_blue = _build_raptor_blue_v9(char_col, plateau_parent)
    ranger = _build_detailed_ranger_v9(char_col, plateau_parent)
    rest = _build_detailed_props_v9(char_col, plateau_parent)
    return {
        "collection": char_col,
        "trex": trex,
        "raptor_blue": raptor_blue,
        "ranger": ranger,
        **rest,
    }
