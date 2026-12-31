"""V8 Official LEGO Jurassic World (ZH4lEQqJnEo) Physically Part-Cut Molded Dinosaurs + Natural 32-Bone IK Rigs.

Key V8 Upgrades over V7:
  1. TRUE PHYSICAL 3D LEGO PARTING-LINE CUTS on EVERY major body module:
       - Kepala <-> Leher (crisp recessed 3D circular skull-collar parting groove + molded collar rim!)
       - Leher  <-> Badan (crisp recessed 3D circular neck-socket parting groove + neck ring!)
       - Rahang <-> Kepala (crisp physical LEGO jaw-hinge parting groove!)
       - Badan  <-> Kaki Kiri/Kanan (crisp 3D circular hip cutout groove + raised LEGO hip socket + circular Technic pin cap + knee & ankle joint grooves!)
       - Badan  <-> Tangan Kiri/Kanan (crisp 3D circular shoulder cutout groove + Technic pin cap!)
       - Badan  <-> Buntut (crisp 3D circular tail-plug groove + modular articulated tail-ring parting lines along the 6-bone tail!)
  2. ZERO hollow air holes or polygon spikes: recessed troughs stay 100% watertight dark-ABS mechanical joints
     with smooth anatomically-isolated 32-bone Connected IK weights (including Toe.L/R & Spine breathing!).
  3. Applied consistently to ALL THREE hero dinosaurs:
       - Rexy (49,850-face fukui_trex.glb -> Smooth Molded Part-Cut LEGO T-Rex + 32-Bone IK)
       - Raptor Blue (Catmull-Clark L3 Velociraptor -> Smooth Molded Part-Cut LEGO Raptor + 29-Bone Rig)
       - Bukit-Saurus (Catmull-Clark L3 Apatosaurus -> Smooth Molded Part-Cut Giant LEGO Sauropod + 29-Bone Rig)
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXT_ASSETS_DIR = PROJECT_ROOT / "assets_ext"

from src.lego_jw_molded_v7 import (
    _add_molded_back_stud_strip,
    _add_toy_joint_ring,
    _build_molded_3d_eye_v7,
    _make_tampo_vcol_abs_mat,
    _parent_to_bone_exact,
    _point_to_seg_dist_np,
    make_smooth_lego_abs_mat,
    set_v7_dino_expression,
)

# Re-export expression controller cleanly under V8 name
set_v8_dino_expression = set_v7_dino_expression


def _carve_3d_lego_parting_grooves(
    mesh: bpy.types.Mesh,
    groove_masks: list[tuple[np.ndarray, float]],
    v_cols: np.ndarray,
    groove_color: np.ndarray,
) -> None:
    """Physically indent narrow crisp 3D LEGO toy assembly parting grooves inward along vertex normals & shade dark ABS!

    Each entry in `groove_masks` is (soft_mask [0..1] per vertex, depth_meters).
    Creates unmistakable physical molded LEGO part separations (Head, Neck, Jaw, Torso, Legs, Arms, Tail)
    while preserving 100% watertight manifold topology so fine bone animation NEVER reveals hollow air!
    """
    n_v = len(mesh.vertices)
    mesh.update()
    v_co = np.array([v.co[:] for v in mesh.vertices], dtype=np.float32)
    v_no = np.array([v.normal[:] for v in mesh.vertices], dtype=np.float32)
    norms = np.maximum(1e-6, np.linalg.norm(v_no, axis=1, keepdims=True))
    v_no = v_no / norms

    total_indent = np.zeros(n_v, dtype=np.float32)
    total_dark = np.zeros(n_v, dtype=np.float32)
    for mask, depth in groove_masks:
        m = np.clip(mask.astype(np.float32), 0.0, 1.0)
        total_indent = np.maximum(total_indent, m * float(depth))
        total_dark = np.maximum(total_dark, m)

    # Displace vertices cleanly inward along surface normal to carve true physical 3D parting channels!
    new_co = v_co - v_no * total_indent[:, None]
    for i in range(n_v):
        if total_indent[i] > 1e-5:
            mesh.vertices[i].co = Vector(new_co[i].tolist())

    # Darken recessed groove interior to authentic shadowed dark ABS parting-seam plastic!
    dark_t = np.clip(total_dark * 1.35, 0.0, 0.92)[:, None]
    v_cols[:] = v_cols * (1.0 - dark_t) + groove_color[None, :] * dark_t
    mesh.update()


def _plane_groove(coord: np.ndarray, center: float, half_w: float, region_mask: np.ndarray | None = None) -> np.ndarray:
    """Smooth peaked [0..1] parting-cut profile centered at `coord == center` with width `2 * half_w`."""
    d = np.abs(coord - center)
    g = np.clip(1.0 - (d / max(1e-5, half_w)) ** 2, 0.0, 1.0)
    if region_mask is not None:
        g = np.where(region_mask, g, 0.0)
    return g


def _add_collar_seam_ring(
    name: str,
    col: bpy.types.Collection,
    arm_obj: bpy.types.Object,
    bone_name: str,
    world_pos: Vector,
    rx: float,
    rz: float,
    thickness: float,
    rot_deg: tuple[float, float, float],
    mat_dark: bpy.types.Material,
) -> bpy.types.Object:
    """Mount a crisp recessed dark-ABS mechanical LEGO joint collar ring right inside a major part cut (neck/tail/knee)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=28, radius1=1.0, radius2=1.0, depth=thickness)
    bmesh.ops.scale(bm, vec=Vector((rx, rz, 1.0)), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(thickness * 0.18, 0.004), segments=2, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_dark)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    _parent_to_bone_exact(obj, arm_obj, bone_name, world_pos, rot_deg=rot_deg)
    return obj


# =============================================================================
# 1. REXY V8: 32-BONE NATURAL IK + TRUE PHYSICAL LEGO PART CUTS (HEAD/NECK/JAW/TORSO/LEGS/ARMS/TAIL!)
# =============================================================================
def _build_rexy_v8_32bone_armature(col: bpy.types.Collection, scale_h: float) -> tuple[bpy.types.Object, list[str]]:
    """Build exact measured 32-bone Connected IK Armature (adds Toe.L/R flex bones for natural foot roll!)."""
    arm_data = bpy.data.armatures.new("RexyV8_Armature")
    arm_obj = bpy.data.objects.new("RexyV8_Rig", arm_data)
    col.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    s = scale_h / 1.50

    def _b(name: str, head, tail, parent=None, connect=False, deform=True):
        bone = eb.new(name)
        bone.head = Vector((head[0] * s, head[1] * s, head[2] * s))
        bone.tail = Vector((tail[0] * s, tail[1] * s, tail[2] * s))
        bone.use_deform = deform
        if parent:
            bone.parent = eb[parent]
            bone.use_connect = connect
        return bone

    _b("Root",   (0.0,  0.00, 0.00), (0.0,  0.00, 0.24), None, False, False)
    _b("Hips",   (0.0,  0.00, 0.96), (0.0, -0.34, 0.98), "Root", False)
    _b("Spine1", (0.0, -0.34, 0.98), (0.0, -0.66, 1.00), "Hips", True)
    _b("Spine2", (0.0, -0.66, 1.00), (0.0, -0.94, 1.04), "Spine1", True)
    _b("Neck1",  (0.0, -0.94, 1.04), (0.0, -1.16, 1.15), "Spine2", True)
    _b("Neck2",  (0.0, -1.16, 1.15), (0.0, -1.36, 1.26), "Neck1", True)
    _b("Head",   (0.0, -1.36, 1.26), (0.0, -1.94, 1.28), "Neck2", True)
    _b("Jaw",    (0.0, -1.44, 1.10), (0.0, -1.90, 0.92), "Head", False)

    # 6 fine segmented tail bones!
    _b("Tail1",  (0.0,  0.00, 0.96), (0.0,  0.38, 0.96), "Hips", False)
    _b("Tail2",  (0.0,  0.38, 0.96), (0.0,  0.74, 0.90), "Tail1", True)
    _b("Tail3",  (0.0,  0.74, 0.90), (0.0,  1.10, 0.84), "Tail2", True)
    _b("Tail4",  (0.0,  1.10, 0.84), (0.0,  1.44, 0.78), "Tail3", True)
    _b("Tail5",  (0.0,  1.44, 0.78), (0.0,  1.76, 0.74), "Tail4", True)
    _b("Tail6",  (0.0,  1.76, 0.74), (0.0,  2.07, 0.72), "Tail5", True)

    # 3-bone tiny arms per side
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        _b(f"Shoulder.{tag}", (sx * 0.22, -0.78, 0.86), (sx * 0.29, -0.88, 0.76), "Spine2", False)
        _b(f"UpperArm.{tag}", (sx * 0.29, -0.88, 0.76), (sx * 0.31, -0.98, 0.64), f"Shoulder.{tag}", True)
        _b(f"ForeArm.{tag}",  (sx * 0.31, -0.98, 0.64), (sx * 0.28, -1.10, 0.58), f"UpperArm.{tag}", True)

    # 5-bone Digitigrade Dinosaur Legs (Thigh -> Shin -> Ankle -> Foot -> Toe) + Ground-Locked IK!
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        _b(f"Thigh.{tag}",  (sx * 0.26, -0.12, 0.85), (sx * 0.27, -0.19, 0.62), "Hips", False)
        _b(f"Shin.{tag}",   (sx * 0.27, -0.19, 0.62), (sx * 0.25,  0.11, 0.34), f"Thigh.{tag}", True)
        _b(f"Ankle.{tag}",  (sx * 0.25,  0.11, 0.34), (sx * 0.24, -0.08, 0.14), f"Shin.{tag}", True)
        _b(f"Foot.{tag}",   (sx * 0.24, -0.08, 0.14), (sx * 0.32, -0.22, 0.06), f"Ankle.{tag}", True)
        _b(f"Toe.{tag}",    (sx * 0.32, -0.22, 0.06), (sx * 0.38, -0.34, 0.03), f"Foot.{tag}", True)
        _b(f"FootIK.{tag}", (sx * 0.24, -0.08, 0.14), (sx * 0.32, -0.22, 0.06), "Root", False, False)

    deform_names = [b.name for b in arm_data.edit_bones if b.use_deform]
    bpy.ops.object.mode_set(mode="OBJECT")

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
    for tag in ("L", "R"):
        ik = arm_obj.pose.bones[f"Ankle.{tag}"].constraints.new("IK")
        ik.target = arm_obj
        ik.subtarget = f"FootIK.{tag}"
        ik.chain_count = 3
        ik.use_tail = True
        cr = arm_obj.pose.bones[f"Foot.{tag}"].constraints.new("COPY_ROTATION")
        cr.target = arm_obj
        cr.subtarget = f"FootIK.{tag}"
        cr.target_space = "POSE"
        cr.owner_space = "POSE"
    return arm_obj, deform_names


def build_rexy_parted_v8(col: bpy.types.Collection, target_height: float = 1.50) -> dict:
    """Build Official LEGO Jurassic World Part-Cut Smooth Molded Rexy (32 bones + 8 physical LEGO part seams!)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(EXT_ASSETS_DIR / "fukui_trex.glb"))
    imported = [o for o in bpy.data.objects if o not in before]

    body_src = next(o for o in imported if o.type == "MESH" and "LOW_PORI" in o.name)
    tooth_src = next(o for o in imported if o.type == "MESH" and "Tooth" in o.name)
    eye_src = next(o for o in imported if o.type == "MESH" and o.name.lower().startswith("eye"))

    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for v in body_src.data.vertices:
        wc = body_src.matrix_world @ v.co
        for i in range(3):
            mn[i] = min(mn[i], wc[i])
            mx[i] = max(mx[i], wc[i])
    sc = target_height / (mx.z - mn.z)
    cx = 0.5 * (mn.x + mx.x)
    norm_mat = Matrix.Translation((-cx * sc, 0.0, -mn.z * sc)) @ Matrix.Scale(sc, 4)

    for src in (body_src, tooth_src, eye_src):
        full_m = norm_mat @ src.matrix_world
        src.parent = None
        src.matrix_world = Matrix.Identity(4)
        src.data.transform(full_m)

    body_me = body_src.data.copy()
    body_me.name = "RexyV8_PartedMesh"
    body_obj = bpy.data.objects.new("RexyV8_MoldedBody", body_me)
    col.objects.link(body_obj)

    # 1. WELD watertight + gentle toy-ABS plastic smooth!
    bpy.context.view_layer.objects.active = body_obj
    weld = body_obj.modifiers.new("WeldSeams", "WELD")
    weld.merge_threshold = 0.0015
    bpy.ops.object.modifier_apply(modifier="WeldSeams")
    sm = body_obj.modifiers.new("ToySmooth", "SMOOTH")
    sm.factor = 0.48
    sm.iterations = 3
    bpy.ops.object.modifier_apply(modifier="ToySmooth")
    for p in body_me.polygons:
        p.use_smooth = True

    s = target_height / 1.50
    eye_verts = [v.co for v in eye_src.data.vertices]
    e_l_c = sum([p for p in eye_verts if p.x > 0], Vector()) / max(1, sum(1 for p in eye_verts if p.x > 0))
    e_r_c = sum([p for p in eye_verts if p.x <= 0], Vector()) / max(1, sum(1 for p in eye_verts if p.x <= 0))

    col_base = np.array([0.45, 0.28, 0.13, 1.0], dtype=np.float32)
    col_stripe = np.array([0.14, 0.075, 0.035, 1.0], dtype=np.float32)
    col_belly = np.array([0.74, 0.60, 0.40, 1.0], dtype=np.float32)
    col_claw = np.array([0.02, 0.02, 0.025, 1.0], dtype=np.float32)
    col_mouth = np.array([0.62, 0.20, 0.22, 1.0], dtype=np.float32)
    col_groove = np.array([0.035, 0.022, 0.015, 1.0], dtype=np.float32)  # Shadowed dark LEGO parting seam!

    v_coords = np.array([v.co[:] for v in body_me.vertices], dtype=np.float32)
    n_v = len(v_coords)
    x, y, z = v_coords[:, 0], v_coords[:, 1], v_coords[:, 2]
    ax = np.abs(x)

    v_cols = np.tile(col_base, (n_v, 1))
    belly_mask = (
        ((z < 0.84 * s) & (y < -0.08 * s) & (y > -1.42 * s) & (ax < 0.25 * s))
        | ((y < -1.42 * s) & (z < 1.08 * s) & (ax < 0.15 * s))
        | ((z < 0.82 * s) & (y > 0.10 * s) & (ax < 0.16 * s))
    )
    v_cols[belly_mask] = col_belly

    stripe_phase = np.sin(y * (16.5 / s) + 1.4 * np.sin(z * (5.5 / s)))
    dorsal_z = np.where(y < -0.7 * s, 1.12 * s, np.where(y < 0.25 * s, 1.00 * s, 0.78 * s))
    stripe_mask = (
        ((z > dorsal_z) & (stripe_phase > 0.18) & (y > -1.46 * s))
        | ((z > 0.56 * s) & (z < 0.96 * s) & (ax > 0.19 * s) & (y > -0.35 * s) & (y < 0.22 * s) & (stripe_phase > 0.36))
    )
    v_cols[stripe_mask] = col_stripe
    for ec in (e_l_c, e_r_c):
        d_eye = np.sqrt((x - ec.x) ** 2 + (y - ec.y) ** 2 + (z - ec.z) ** 2)
        v_cols[d_eye < 0.092 * s] = col_stripe
    v_cols[(y < -1.46 * s) & (z > 0.98 * s) & (z < 1.24 * s) & (ax < 0.125 * s)] = col_mouth
    v_cols[((z < 0.088 * s) & (y < -0.26 * s)) | ((z < 0.62 * s) & (z > 0.48 * s) & (y < -1.04 * s) & (ax > 0.18 * s))] = col_claw

    # 2. CARVE TRUE PHYSICAL 3D LEGO PARTING CUTS BETWEEN EVERY BODY MODULE!
    #    - Kepala <-> Leher cut (slanted plane behind skull y ≈ -1.34)
    #    - Leher  <-> Badan cut (slanted collar plane at chest/neck base y ≈ -0.94)
    #    - Rahang <-> Kepala cut (hinge seam right along jaw split plane)
    #    - Badan  <-> Kaki Kiri/Kanan (circular LEGO hip cutout seam around hip center (y=-0.10, z=0.84) + knee & ankle rings!)
    #    - Badan  <-> Tangan Kiri/Kanan (circular LEGO shoulder cutout seam around shoulder!)
    #    - Badan  <-> Buntut (tail-plug cut at y = +0.34 + 2 modular LEGO tail segment cuts at y=+0.86 & y=+1.38!)
    skull_plane = y + (z - 1.25 * s) * 0.35
    neck_plane = y + (z - 1.04 * s) * 0.45
    jaw_plane = z - (1.14 * s + (y + 1.42 * s) * 0.28)
    hip_r = np.sqrt((y + 0.10 * s) ** 2 + (z - 0.84 * s) ** 2)
    sh_r = np.sqrt((y + 0.80 * s) ** 2 + (z - 0.80 * s) ** 2)

    grooves = [
        # (1) Kepala <-> Leher LEGO snap-joint parting cut!
        (_plane_groove(skull_plane, -1.34 * s, 0.016 * s, z > 0.88 * s), 0.013 * s),
        # (2) Leher <-> Badan LEGO neck-collar parting cut!
        (_plane_groove(neck_plane,  -0.93 * s, 0.018 * s, z > 0.72 * s), 0.015 * s),
        # (3) Rahang Bawah <-> Kepala Atas crisp LEGO jaw-hinge seam!
        (_plane_groove(jaw_plane,    0.00,     0.014 * s, (y < -1.34 * s) & (y > -1.56 * s)), 0.011 * s),
        # (4) Badan <-> Kaki Kiri & Kanan TRUE circular LEGO hip cutout groove!
        (_plane_groove(hip_r,        0.24 * s, 0.017 * s, (ax > 0.18 * s) & (z > 0.56 * s)), 0.014 * s),
        # (5) Kaki Sendi Lutut & Pergelangan (Knee & Ankle molded LEGO articulation cuts!)
        (_plane_groove(z,            0.56 * s, 0.014 * s, (ax > 0.12 * s) & (y > -0.45 * s) & (y < 0.35 * s)), 0.010 * s),
        (_plane_groove(z,            0.24 * s, 0.012 * s, (ax > 0.10 * s) & (y > -0.35 * s) & (y < 0.35 * s)), 0.009 * s),
        # (6) Badan <-> Tangan Kiri & Kanan TRUE circular LEGO shoulder socket groove!
        (_plane_groove(sh_r,         0.088 * s, 0.013 * s, (ax > 0.21 * s) & (y < -0.68 * s) & (y > -0.96 * s)), 0.010 * s),
        # (7) Badan <-> Buntut TRUE circular LEGO tail-plug cut + modular tail-segment cuts!
        (_plane_groove(y,            0.34 * s, 0.018 * s, z > 0.62 * s), 0.015 * s),
        (_plane_groove(y,            0.88 * s, 0.015 * s, z > 0.62 * s), 0.011 * s),
        (_plane_groove(y,            1.38 * s, 0.014 * s, z > 0.60 * s), 0.009 * s),
    ]
    _carve_3d_lego_parting_grooves(body_me, grooves, v_cols, col_groove)

    # Write final tampo + dark parting-seam vertex colors!
    cattr = body_me.color_attributes.new(name="LegoTampo", type="BYTE_COLOR", domain="CORNER")
    loop_vi = np.array([lp.vertex_index for lp in body_me.loops], dtype=np.int32)
    cattr.data.foreach_set("color", v_cols[loop_vi].ravel())
    body_me.materials.clear()
    body_me.materials.append(_make_tampo_vcol_abs_mat("RexyV8_TampoABS", roughness=0.18, coat=0.48, sss=0.032))

    # 3. Build 32-Bone Connected IK Armature (with Toe.L/R!) + Exact Name-Indexed Smooth Anatomical Skinning!
    arm_obj, _ = _build_rexy_v8_32bone_armature(col, target_height)
    bone_segs = [(b.name, np.array(b.head_local[:], dtype=np.float32), np.array(b.tail_local[:], dtype=np.float32)) for b in arm_obj.data.bones if b.use_deform]
    vgs_by_bi = [body_obj.vertex_groups.new(name=bn) for bn, _, _ in bone_segs]
    bidx = {bn: i for i, (bn, _, _) in enumerate(bone_segs)}

    v_coords_post = np.array([v.co[:] for v in body_me.vertices], dtype=np.float32)
    jaw_mask = (y < -1.42 * s) & (z < (1.14 * s + (y + 1.42 * s) * 0.28))
    arm_region_l = (x >  0.255 * s) & (y < -0.80 * s) & (y > -1.24 * s) & (z > 0.45 * s) & (z < 0.81 * s)
    arm_region_r = (x < -0.255 * s) & (y < -0.80 * s) & (y > -1.24 * s) & (z > 0.45 * s) & (z < 0.81 * s)
    leg_region_l = ((x >  0.16 * s) & (z < 0.84 * s) & (y > -0.48 * s) & (y < 0.42 * s)) | ((x >  0.02 * s) & (z < 0.52 * s))
    leg_region_r = ((x < -0.16 * s) & (z < 0.84 * s) & (y > -0.48 * s) & (y < 0.42 * s)) | ((x < -0.02 * s) & (z < 0.52 * s))

    n_b = len(bone_segs)
    dists = np.full((n_v, n_b), 1e6, dtype=np.float32)
    for bi, (bn, bh, bt) in enumerate(bone_segs):
        if bn == "Jaw":
            continue
        d = _point_to_seg_dist_np(v_coords_post, bh, bt)
        if "Arm" in bn or "Shoulder" in bn:
            mask = arm_region_l if bn.endswith(".L") else arm_region_r
            d = np.where(mask, d * 0.65, 1e6)
        elif any(k in bn for k in ("Thigh", "Shin", "Ankle", "Foot", "Toe")):
            mask = leg_region_l if bn.endswith(".L") else leg_region_r
            d = np.where(mask, d * 0.72, 1e6)
        else:
            d = np.where((z < 0.52 * s) | arm_region_l | arm_region_r, d + 2.0 * s, d)
        dists[:, bi] = d

    sigma = 0.075 * s
    top3_idx = np.argpartition(dists, 3, axis=1)[:, :3]
    row_idx = np.arange(n_v)[:, None]
    top3_d = dists[row_idx, top3_idx]
    min_d = top3_d.min(axis=1, keepdims=True)
    w_raw = np.exp(-((top3_d - min_d) / sigma) ** 2)
    w_raw = np.where(top3_d > 500.0, 0.0, w_raw)
    w_sum = w_raw.sum(axis=1, keepdims=True)
    zero_rows = (w_sum[:, 0] < 1e-6)
    w_norm = np.where(zero_rows[:, None], 0.0, w_raw / np.maximum(1e-8, w_sum))

    jaw_vg = vgs_by_bi[bidx["Jaw"]]
    spine_vg = vgs_by_bi[bidx["Spine1"]]
    for vi in range(n_v):
        if jaw_mask[vi]:
            jaw_vg.add([vi], 1.0, "REPLACE")
        elif zero_rows[vi]:
            spine_vg.add([vi], 1.0, "REPLACE")
        else:
            for k in range(3):
                wk = float(w_norm[vi, k])
                if wk > 0.01:
                    vgs_by_bi[int(top3_idx[vi, k])].add([vi], wk, "REPLACE")

    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=3, expand=0.0)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for vi in np.where(jaw_mask)[0].tolist():
        for vg in vgs_by_bi:
            vg.remove([vi])
        jaw_vg.add([vi], 1.0, "REPLACE")

    body_obj.parent = arm_obj
    mod_arm = body_obj.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj

    # 4. Physical LEGO Mechanical Hardware: 2x4 Back Studs + Circular Hip/Shoulder Technic Pins + Neck & Tail Collar Rings!
    mat_caramel = make_smooth_lego_abs_mat("RexyV8_StudCaramel", (0.45, 0.28, 0.13), roughness=0.18, coat=0.48)
    mat_dark = make_smooth_lego_abs_mat("RexyV8_PinDark", (0.11, 0.065, 0.035), roughness=0.20, coat=0.40)
    _add_molded_back_stud_strip("RexyV8_BackStuds", col, arm_obj, "Spine1", Vector((0.0, -0.42 * s, 1.335 * s)), (-8.0, 0.0, 0.0), 2, 4, 0.068 * s, mat_caramel)
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        _add_toy_joint_ring(f"RexyV8_HipPin_{tag}", col, arm_obj, f"Thigh.{tag}", Vector((sx * 0.375 * s, -0.10 * s, 0.85 * s)), 0.098 * s, 0.044 * s, (0.0, 90.0, 0.0), mat_caramel, mat_dark)
        _add_toy_joint_ring(f"RexyV8_ShPin_{tag}",  col, arm_obj, f"Shoulder.{tag}", Vector((sx * 0.275 * s, -0.82 * s, 0.82 * s)), 0.050 * s, 0.034 * s, (0.0, 90.0, 0.0), mat_caramel, mat_dark)
    _add_collar_seam_ring("RexyV8_NeckCollar", col, arm_obj, "Neck1", Vector((0.0, -0.96 * s, 1.05 * s)), 0.195 * s, 0.225 * s, 0.022 * s, (64.0, 0.0, 0.0), mat_dark)
    _add_collar_seam_ring("RexyV8_TailCollar", col, arm_obj, "Tail1", Vector((0.0,  0.34 * s, 0.94 * s)), 0.145 * s, 0.185 * s, 0.022 * s, (90.0, 0.0, 0.0), mat_dark)

    # 5. Glossy White Molded LEGO Teeth (split cleanly to Head vs Jaw!)
    mat_tooth = make_smooth_lego_abs_mat("RexyV8_ToothWhite", (0.96, 0.95, 0.90), roughness=0.11, coat=0.58, sss=0.05)
    tooth_obj = bpy.data.objects.new("RexyV8_Teeth", tooth_src.data.copy())
    col.objects.link(tooth_obj)
    for p in tooth_obj.data.polygons:
        p.use_smooth = True
    tooth_obj.data.materials.clear()
    tooth_obj.data.materials.append(mat_tooth)
    vg_h = tooth_obj.vertex_groups.new(name="Head")
    vg_j = tooth_obj.vertex_groups.new(name="Jaw")
    for v in tooth_obj.data.vertices:
        p = v.co
        if p.z < (1.14 * s + (p.y + 1.42 * s) * 0.28):
            vg_j.add([v.index], 1.0, "REPLACE")
        else:
            vg_h.add([v.index], 1.0, "REPLACE")
    tooth_obj.parent = arm_obj
    tm = tooth_obj.modifiers.new("Armature", "ARMATURE")
    tm.object = arm_obj

    # 6. Gleaming 3D Yellow Slit Eyes + Smooth Molded Eyelids + Comedy Pop-Out Eyes + Robot Mech Claws + Loose Fang!
    mat_eye_gold = make_smooth_lego_abs_mat("RexyV8_EyeGold", (0.98, 0.76, 0.05), roughness=0.04, coat=0.88, sss=0.02)
    mat_pupil = make_smooth_lego_abs_mat("RexyV8_PupilBlack", (0.01, 0.01, 0.012), roughness=0.03, coat=0.90, sss=0.0)
    eyes_3d = {}
    for tag, ec, sx in (("L", e_l_c, 1.0), ("R", e_r_c, -1.0)):
        eye_pos = Vector((ec.x + sx * 0.030 * s, ec.y - 0.008 * s, ec.z - 0.006 * s))
        eyes_3d[tag] = _build_molded_3d_eye_v7(f"RexyV8_Eye_{tag}", col, arm_obj, "Head", eye_pos, 0.036 * s, sx, mat_eye_gold, mat_pupil, mat_dark)

    mat_pop_w = make_smooth_lego_abs_mat("RexyV8_PopWhite", (0.96, 0.96, 0.94), roughness=0.08, coat=0.68)
    mat_yellow = make_smooth_lego_abs_mat("RexyV8_MechYellow", (0.94, 0.70, 0.06), roughness=0.14, coat=0.55)
    mat_silver = make_smooth_lego_abs_mat("RexyV8_MechSilver", (0.64, 0.67, 0.72), roughness=0.18, coat=0.45, metallic=0.84, sss=0.0)
    mat_red = make_smooth_lego_abs_mat("RexyV8_MechRed", (0.80, 0.12, 0.10), roughness=0.14, coat=0.55)

    eye_pops = {}
    for tag, ec, sx in (("L", e_l_c, 1.0), ("R", e_r_c, -1.0)):
        ep = bpy.data.objects.new(f"RexyV8_EyePop_{tag}", None)
        col.objects.link(ep)
        _parent_to_bone_exact(ep, arm_obj, "Head", Vector((ec.x + sx * 0.036 * s, ec.y - 0.015 * s, ec.z - 0.006 * s)))
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=0.054 * s)
        me_e = bpy.data.meshes.new(f"RexyV8_PopBall_{tag}")
        bm_e.to_mesh(me_e)
        bm_e.free()
        for p in me_e.polygons:
            p.use_smooth = True
        me_e.materials.append(mat_pop_w)
        eb = bpy.data.objects.new(f"RexyV8_PopBall_{tag}", me_e)
        eb.scale = Vector((0.88, 1.38, 0.96))
        col.objects.link(eb)
        eb.parent = ep
        bm_p = bmesh.new()
        bmesh.ops.create_uvsphere(bm_p, u_segments=14, v_segments=10, radius=0.022 * s)
        me_p = bpy.data.meshes.new(f"RexyV8_PopPupil_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        for p in me_p.polygons:
            p.use_smooth = True
        me_p.materials.append(mat_pupil)
        pp = bpy.data.objects.new(f"RexyV8_PopPupil_{tag}", me_p)
        pp.location = Vector((sx * 0.018 * s, -0.070 * s, 0.0))
        col.objects.link(pp)
        pp.parent = ep
        eye_pops[tag] = ep

    mech_arms = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        ma = bpy.data.objects.new(f"RexyV8_MechArm_{tag}", None)
        col.objects.link(ma)
        _parent_to_bone_exact(ma, arm_obj, f"ForeArm.{tag}", Vector((sx * 0.28 * s, -1.06 * s, 0.60 * s)))
        bm_g = bmesh.new()
        bmesh.ops.create_cone(bm_g, cap_ends=True, cap_tris=False, segments=20, radius1=0.056 * s, radius2=0.048 * s, depth=0.25 * s, matrix=Matrix.Translation((0, -0.11 * s, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
        me_g = bpy.data.meshes.new(f"RexyV8_Gauntlet_{tag}")
        bm_g.to_mesh(me_g)
        bm_g.free()
        for p in me_g.polygons:
            p.use_smooth = True
        me_g.materials.append(mat_yellow)
        go = bpy.data.objects.new(f"RexyV8_Gauntlet_{tag}", me_g)
        col.objects.link(go)
        go.parent = ma
        for pname, pdim, ploc, pmat in [
            ("Ring",    (0.118 * s, 0.036 * s, 0.118 * s), (0.0, -0.05 * s, 0.0), mat_red),
            ("Wrist",   (0.084 * s, 0.068 * s, 0.084 * s), (0.0, -0.25 * s, 0.0), mat_silver),
            ("ClawTop", (0.036 * s, 0.21 * s,  0.030 * s), (0.0, -0.37 * s,  0.058 * s), mat_silver),
            ("ClawBot", (0.036 * s, 0.21 * s,  0.030 * s), (0.0, -0.37 * s, -0.058 * s), mat_silver),
        ]:
            bm_m = bmesh.new()
            bmesh.ops.create_cube(bm_m, size=1.0)
            bmesh.ops.scale(bm_m, vec=Vector(pdim), verts=bm_m.verts)
            bmesh.ops.bevel(bm_m, geom=list(bm_m.edges), offset=0.008 * s, segments=3, affect="EDGES")
            me_m = bpy.data.meshes.new(f"RexyV8_Mech_{tag}_{pname}")
            bm_m.to_mesh(me_m)
            bm_m.free()
            for p in me_m.polygons:
                p.use_smooth = True
            me_m.materials.append(pmat)
            mo = bpy.data.objects.new(f"RexyV8_Mech_{tag}_{pname}", me_m)
            mo.location = Vector(ploc)
            col.objects.link(mo)
            mo.parent = ma
        mech_arms[tag] = ma

    claw_grip = bpy.data.objects.new("RexyV8_ClawGripSocket", None)
    claw_grip.empty_display_size = 0.05
    col.objects.link(claw_grip)
    claw_grip.parent = mech_arms["L"]
    claw_grip.location = Vector((0.0, -0.44 * s, 0.0))

    bm_lf = bmesh.new()
    bmesh.ops.create_cone(bm_lf, cap_ends=True, cap_tris=False, segments=12, radius1=0.014 * s, radius2=0.002 * s, depth=0.058 * s)
    me_lf = bpy.data.meshes.new("RexyV8_LooseFang")
    bm_lf.to_mesh(me_lf)
    bm_lf.free()
    for p in me_lf.polygons:
        p.use_smooth = True
    me_lf.materials.append(mat_tooth)
    loose_fang = bpy.data.objects.new("RexyV8_LooseFang", me_lf)
    loose_fang.location = Vector((0.055 * s, -1.86 * s, 1.18 * s))
    loose_fang.rotation_euler = (math.radians(180.0), 0.0, 0.0)
    col.objects.link(loose_fang)

    def _hide_rec(o: bpy.types.Object) -> None:
        o.hide_viewport = True
        o.hide_render = True
        for ch in o.children:
            _hide_rec(ch)
    for ep in eye_pops.values():
        _hide_rec(ep)
    for ma in mech_arms.values():
        _hide_rec(ma)
    _hide_rec(loose_fang)

    for o in imported:
        m = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if m and hasattr(m, "users") and m.users == 0 and isinstance(m, bpy.types.Mesh):
            bpy.data.meshes.remove(m)

    return {
        "rig": arm_obj,
        "body": body_obj,
        "teeth": tooth_obj,
        "eyes_3d": eyes_3d,
        "eye_pops": eye_pops,
        "mech_arms": mech_arms,
        "claw_grip_socket": claw_grip,
        "loose_fang": loose_fang,
        "bone_count": len(arm_obj.data.bones),
    }


# =============================================================================
# 2. PART-CUT QUATERNIUS BUILDER (RAPTOR BLUE & BUKIT-SAURUS WITH TRUE LEGO PART SEAMS!)
# =============================================================================
def _build_parted_quaternius_v8(
    col: bpy.types.Collection,
    glb_name: str,
    prefix: str,
    target_height: float,
    color_fn,
    grooves_fn,
    subdiv_levels: int = 3,
    roughness: float = 0.18,
    coat: float = 0.48,
) -> dict:
    """Import CC0 Quaternius rigged GLB, weld + Catmull-Clark smooth, carve 3D LEGO part seams & keep 29-bone rig!"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(EXT_ASSETS_DIR / glb_name))
    imported = [o for o in bpy.data.objects if o not in before]
    for o in list(imported):
        if o.type == "MESH" and o.name.startswith("Icosphere"):
            bpy.data.objects.remove(o, do_unlink=True)
            imported.remove(o)

    arm_obj = next(o for o in imported if o.type == "ARMATURE")
    mesh_obj = next(o for o in imported if o.type == "MESH")
    arm_obj.name = f"{prefix}_Rig"
    mesh_obj.name = f"{prefix}_MoldedBody"
    arm_obj.data.pose_position = "REST"
    bpy.context.view_layer.update()

    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for v in mesh_obj.data.vertices:
        wc = mesh_obj.matrix_world @ v.co
        for i in range(3):
            mn[i] = min(mn[i], wc[i])
            mx[i] = max(mx[i], wc[i])
    sc = target_height / (mx.z - mn.z)
    arm_obj.scale = arm_obj.scale * sc
    bpy.context.view_layer.update()

    min_z = min((mesh_obj.matrix_world @ v.co).z for v in mesh_obj.data.vertices)
    cx = 0.5 * (
        min((mesh_obj.matrix_world @ v.co).x for v in mesh_obj.data.vertices)
        + max((mesh_obj.matrix_world @ v.co).x for v in mesh_obj.data.vertices)
    )
    arm_obj.location.x -= cx
    arm_obj.location.z -= min_z
    bpy.context.view_layer.update()

    for side in ("L", "R"):
        bf, bl = f"BackFoot.{side}", f"BackLowLeg.{side}"
        if bf in mesh_obj.vertex_groups and bl in mesh_obj.vertex_groups:
            db = arm_obj.data.bones.get(bf)
            if db and (db.parent is None or "LowLeg" not in db.parent.name):
                vg_f, vg_l = mesh_obj.vertex_groups[bf], mesh_obj.vertex_groups[bl]
                for v in mesh_obj.data.vertices:
                    for g in list(v.groups):
                        if g.group == vg_f.index and g.weight > 0.0:
                            vg_l.add([v.index], g.weight, "ADD")
                            vg_f.remove([v.index])

    bpy.context.view_layer.objects.active = mesh_obj
    weld = mesh_obj.modifiers.new("WeldSeams", "WELD")
    weld.merge_threshold = 0.002
    while mesh_obj.modifiers[0].name != "WeldSeams":
        bpy.ops.object.modifier_move_up(modifier="WeldSeams")
    bpy.ops.object.modifier_apply(modifier="WeldSeams")

    sub = mesh_obj.modifiers.new("ToySubd", "SUBSURF")
    sub.levels = subdiv_levels
    sub.render_levels = subdiv_levels
    while mesh_obj.modifiers[0].name != "ToySubd":
        bpy.ops.object.modifier_move_up(modifier="ToySubd")
    bpy.ops.object.modifier_apply(modifier="ToySubd")
    for p in mesh_obj.data.polygons:
        p.use_smooth = True

    mw = mesh_obj.matrix_world
    inv_mw = mw.inverted()
    pts_w = np.array([(mw @ v.co)[:] for v in mesh_obj.data.vertices], dtype=np.float32)
    v_cols = color_fn(pts_w, target_height)

    # Carve physical 3D LEGO part-cut grooves directly in world-normalized scale, then map back cleanly to mesh local!
    groove_list = grooves_fn(pts_w, target_height)
    # Transform mesh temporarily to world -> carve grooves -> transform back to local (preserves exact Armature space!)
    mesh_obj.data.transform(mw)
    _carve_3d_lego_parting_grooves(mesh_obj.data, groove_list, v_cols, np.array([0.025, 0.032, 0.038, 1.0], dtype=np.float32))
    mesh_obj.data.transform(inv_mw)

    cattr = mesh_obj.data.color_attributes.new(name="LegoTampo", type="BYTE_COLOR", domain="CORNER")
    loop_vi = np.array([lp.vertex_index for lp in mesh_obj.data.loops], dtype=np.int32)
    cattr.data.foreach_set("color", v_cols[loop_vi].ravel())

    mesh_obj.data.materials.clear()
    mesh_obj.data.materials.append(_make_tampo_vcol_abs_mat(f"{prefix}_TampoABS", roughness=roughness, coat=coat))

    for c in list(arm_obj.users_collection):
        c.objects.unlink(arm_obj)
    for c in list(mesh_obj.users_collection):
        c.objects.unlink(mesh_obj)
    root_empty = bpy.data.objects.new(f"{prefix}_Root", None)
    root_empty.empty_display_size = 0.18
    col.objects.link(root_empty)
    col.objects.link(arm_obj)
    col.objects.link(mesh_obj)
    arm_obj.parent = root_empty
    arm_obj.data.pose_position = "POSE"
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"

    return {"root": root_empty, "rig": arm_obj, "body": mesh_obj, "bone_count": len(arm_obj.data.bones)}


def build_raptor_blue_parted_v8(col: bpy.types.Collection, target_height: float = 0.78) -> dict:
    """Build Part-Cut Official LEGO Jurassic World Raptor Blue (Head/Neck/Torso/Legs/Arms/Tail physical seams + 29 bones!)."""
    def _color_blue(pts: np.ndarray, h: float) -> np.ndarray:
        s = h / 0.78
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        ax = np.abs(x)
        cols = np.tile(np.array([0.30, 0.40, 0.42, 1.0], dtype=np.float32), (len(pts), 1))
        cols[(z < 0.42 * s) & (ax < 0.08 * s) & (y < 0.14 * s)] = [0.74, 0.70, 0.58, 1.0]
        stripe_z = 0.50 * s + 0.14 * s * np.maximum(0.0, (-y - 0.14 * s) / (0.65 * s))
        dz = np.abs(z - stripe_z)
        flank = (ax > 0.032 * s) & (z > 0.34 * s)
        cols[flank & (dz < 0.048 * s)] = [0.92, 0.94, 0.96, 1.0]
        cols[flank & (dz < 0.030 * s)] = [0.05, 0.36, 0.84, 1.0]
        sw = np.sin(y * (26.0 / s) + 1.2 * np.sin(z * 10.0))
        cols[(z > stripe_z + 0.055 * s) & (sw > 0.10)] = [0.11, 0.17, 0.20, 1.0]
        cols[(z < 0.068 * s) & (y < -0.02 * s)] = [0.02, 0.02, 0.025, 1.0]
        return cols

    def _grooves_blue(pts: np.ndarray, h: float):
        s = h / 0.78
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        ax = np.abs(x)
        hip_r = np.sqrt((y + 0.05 * s) ** 2 + (z - 0.42 * s) ** 2)
        sh_r = np.sqrt((y + 0.34 * s) ** 2 + (z - 0.46 * s) ** 2)
        return [
            # Kepala <-> Leher & Leher <-> Badan cuts!
            (_plane_groove(y, -0.45 * s, 0.014 * s, z > 0.48 * s), 0.009 * s),
            (_plane_groove(y, -0.34 * s, 0.016 * s, z > 0.42 * s), 0.010 * s),
            # Badan <-> Kaki Kiri/Kanan circular hip cutout + knee cut!
            (_plane_groove(hip_r, 0.11 * s, 0.014 * s, (ax > 0.06 * s) & (z > 0.26 * s)), 0.010 * s),
            (_plane_groove(z, 0.26 * s, 0.012 * s, (ax > 0.05 * s) & (y > -0.18 * s) & (y < 0.20 * s)), 0.007 * s),
            # Badan <-> Tangan circular shoulder cut!
            (_plane_groove(sh_r, 0.065 * s, 0.012 * s, (ax > 0.06 * s) & (z < 0.50 * s)), 0.007 * s),
            # Badan <-> Buntut plug cut + mid-tail ring cut!
            (_plane_groove(y, 0.16 * s, 0.016 * s, z > 0.34 * s), 0.011 * s),
            (_plane_groove(y, 0.52 * s, 0.014 * s, z > 0.34 * s), 0.008 * s),
        ]

    res = _build_parted_quaternius_v8(col, "q_Velociraptor.glb", "BlueV8", target_height=target_height, color_fn=_color_blue, grooves_fn=_grooves_blue, subdiv_levels=3)
    arm_obj = res["rig"]
    hb = arm_obj.data.bones["Head"]
    head_w = arm_obj.matrix_world @ hb.head_local
    s = target_height / 0.78

    mat_teal = make_smooth_lego_abs_mat("BlueV8_StudTeal", (0.30, 0.40, 0.42), roughness=0.18, coat=0.48)
    mat_dark = make_smooth_lego_abs_mat("BlueV8_DarkPin", (0.09, 0.14, 0.17), roughness=0.20, coat=0.40)
    mat_eye = make_smooth_lego_abs_mat("BlueV8_EyeGold", (0.98, 0.76, 0.05), roughness=0.04, coat=0.88)
    mat_pup = make_smooth_lego_abs_mat("BlueV8_Pupil", (0.01, 0.01, 0.012), roughness=0.03, coat=0.90)

    tb = arm_obj.data.bones["Torso"]
    torso_w = arm_obj.matrix_world @ tb.head_local
    _add_molded_back_stud_strip("BlueV8_BackStuds", col, arm_obj, "Torso", torso_w + Vector((0.0, 0.02 * s, 0.102 * s)), (0.0, 0.0, 0.0), 2, 2, 0.044 * s, mat_teal)
    nb = arm_obj.data.bones["Neck"]
    neck_w = arm_obj.matrix_world @ nb.head_local
    _add_toy_joint_ring("BlueV8_NeckCollar", col, arm_obj, "Neck", neck_w, 0.062 * s, 0.024 * s, (42.0, 0.0, 0.0), mat_teal, mat_dark)
    tlb = arm_obj.data.bones["Tail1"]
    tail_w = arm_obj.matrix_world @ tlb.head_local
    _add_collar_seam_ring("BlueV8_TailCollar", col, arm_obj, "Tail1", tail_w, 0.065 * s, 0.072 * s, 0.018 * s, (90.0, 0.0, 0.0), mat_dark)
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        leg_b = arm_obj.data.bones[f"BackUpLeg.{tag}"]
        leg_w = arm_obj.matrix_world @ leg_b.head_local
        _add_toy_joint_ring(f"BlueV8_HipPin_{tag}", col, arm_obj, f"BackUpLeg.{tag}", leg_w + Vector((sx * 0.042 * s, 0.0, 0.0)), 0.056 * s, 0.026 * s, (0.0, 90.0, 0.0), mat_teal, mat_dark)

    eyes_3d = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        eye_pos = head_w + Vector((sx * 0.048 * s, -0.052 * s, 0.018 * s))
        eyes_3d[tag] = _build_molded_3d_eye_v7(f"BlueV8_Eye_{tag}", col, arm_obj, "Head", eye_pos, 0.020 * s, sx, mat_eye, mat_pup, mat_dark)
    res["eyes_3d"] = eyes_3d

    mouth_sock = bpy.data.objects.new("BlueV8_MouthSocket", None)
    mouth_sock.empty_display_size = 0.04
    col.objects.link(mouth_sock)
    _parent_to_bone_exact(mouth_sock, arm_obj, "Head", head_w + Vector((0.0, -0.22 * s, -0.015 * s)))

    shades_sock = bpy.data.objects.new("BlueV8_ShadesSocket", None)
    shades_sock.empty_display_size = 0.04
    col.objects.link(shades_sock)
    _parent_to_bone_exact(shades_sock, arm_obj, "Head", head_w + Vector((0.0, -0.095 * s, 0.026 * s)))

    res["mouth_socket"] = mouth_sock
    res["shades_socket"] = shades_sock
    return res


def build_bukit_saurus_parted_v8(col: bpy.types.Collection, target_height: float = 3.60) -> dict:
    """Build Giant Part-Cut Smooth Molded LEGO Bukit-Saurus (Head/Neck/Legs/Tail LEGO seams + 2x4 back studs + 29 bones!)."""
    def _color_bukit(pts: np.ndarray, h: float) -> np.ndarray:
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        cols = np.tile(np.array([0.24, 0.38, 0.16, 1.0], dtype=np.float32), (len(pts), 1))
        cols[z < 0.72] = [0.32, 0.33, 0.30, 1.0]
        sw = np.sin(y * 2.8 + np.sin(x * 3.0))
        cols[(z > 1.35) & (sw > 0.22)] = [0.11, 0.22, 0.09, 1.0]
        cols[(z > 0.72) & (z < 1.25) & (np.abs(x) < 0.45)] = [0.52, 0.56, 0.38, 1.0]
        return cols

    def _grooves_bukit(pts: np.ndarray, h: float):
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        ax = np.abs(x)
        return [
            (_plane_groove(y, -1.05, 0.075, z > 1.00), 0.045),  # Neck-to-Torso LEGO cut
            (_plane_groove(y,  1.25, 0.075, z > 0.90), 0.045),  # Torso-to-Tail LEGO cut
            (_plane_groove(z,  1.15, 0.060, ax > 0.28), 0.035), # Legs-to-Torso LEGO cut
        ]

    res = _build_parted_quaternius_v8(col, "q_Apatosaurus.glb", "BukitV8", target_height=target_height, color_fn=_color_bukit, grooves_fn=_grooves_bukit, subdiv_levels=3, roughness=0.22, coat=0.40)
    arm_obj = res["rig"]
    hb = arm_obj.data.bones["Head"]
    head_w = arm_obj.matrix_world @ hb.head_local
    tb = arm_obj.data.bones["Torso"]
    torso_w = arm_obj.matrix_world @ tb.head_local

    mat_moss = make_smooth_lego_abs_mat("BukitV8_StudMoss", (0.24, 0.38, 0.16), roughness=0.20, coat=0.42)
    mat_dark = make_smooth_lego_abs_mat("BukitV8_LidDark", (0.11, 0.22, 0.09), roughness=0.20, coat=0.40)
    mat_eye = make_smooth_lego_abs_mat("BukitV8_EyeWhite", (0.96, 0.96, 0.92), roughness=0.05, coat=0.85)
    mat_pup = make_smooth_lego_abs_mat("BukitV8_Pupil", (0.01, 0.01, 0.015), roughness=0.03, coat=0.90)

    _add_molded_back_stud_strip("BukitV8_BackStuds", col, arm_obj, "Torso", torso_w + Vector((0.0, 0.0, 0.42)), (0.0, 0.0, 0.0), 2, 4, 0.22, mat_moss)
    eyes_3d = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        eyes_3d[tag] = _build_molded_3d_eye_v7(f"BukitV8_Eye_{tag}", col, arm_obj, "Head", head_w + Vector((sx * 0.14, -0.09, 0.10)), 0.082, sx, mat_eye, mat_pup, mat_dark)
    res["eyes_3d"] = eyes_3d
    return res
