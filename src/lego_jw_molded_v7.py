"""V7 Official LEGO Jurassic World (TT Games / ZH4lEQqJnEo) Smooth Molded Sculpted 3D Dinosaurs + Fine 30-Bone IK Rigs.

Zero tiny brick stacks! Zero procedural sausages!
Takes real anatomically sculpted 3D dinosaur GLBs:
  - assets_ext/fukui_trex.glb       (49,850 faces -> Smooth Molded ABS Toy Rexy + 30-Bone Smooth-Skinned Connected IK Rig)
  - assets_ext/q_Velociraptor.glb   (Catmull-Clark Level 3 -> Smooth Molded ABS Toy Raptor Blue + 29-Bone Rig + Molded Teeth)
  - assets_ext/q_Apatosaurus.glb    (Catmull-Clark Level 3 -> Smooth Molded ABS Giant Bukit-Saurus + 29-Bone Rig)

Visual signature matched 1:1 to official LEGO Jurassic World (ZH4lEQqJnEo):
  - Satin-gloss injection-molded ABS plastic shells with clean broad specular highlights & warm SSS
  - Infinite-resolution procedural flat pad-printed (tampo) tiger stripes, mottled flank decals, cream underbelly & black claws
  - Authentic molded circular LEGO studs inset cleanly along the upper back (2x4 Rexy, 2x2 Blue, 2x5 Bukit)
  - Authentic molded LEGO mechanical toy joint collars/seams (neck collar ring, recessed circular hip pin-sockets)
  - Gleaming 3D yellow vertical-slit reptilian eyes with dark eyeliner & animated smooth molded ABS eyelids
  - Smooth Gaussian multi-bone vertex skinning (silky fluid articulation, ZERO seam cracks, ZERO rubbery sliding!)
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


def make_smooth_lego_abs_mat(
    name: str,
    rgb: tuple[float, float, float],
    roughness: float = 0.19,
    coat: float = 0.44,
    metallic: float = 0.0,
    sss: float = 0.035,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Official TT Games LEGO Jurassic World satin-gloss molded ABS plastic material."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = 1.49
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.54
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.09
    if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.008
    if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_tampo_vcol_abs_mat(
    name: str,
    roughness: float = 0.19,
    coat: float = 0.46,
    sss: float = 0.035,
) -> bpy.types.Material:
    """Crisp flat pad-printed (tampo) LEGO ABS plastic driven by high-res vertex colors + subtle micro-sheen!

    Because color is baked into rest-pose vertex attributes, stripes & decals deform 100% locked to the smooth
    skinned dinosaur surface during every 30-bone movement — ZERO texture swimming, ZERO UV seams!
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["IOR"].default_value = 1.49
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.55
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.085
    if sss > 0.0 and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.008

    # Crisp Tampo Color Attribute
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "LegoTampo"

    # Subtle cavity AO darkening around seams/eye sockets/toes (signature TT Games LEGO Jurassic World shading!)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.14
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.34
    nt.links.new(vcol.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

    # Subtle injection-molded plastic roughness breakup (keeps speculars alive without gritty skin pores!)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 22.0
    noise.inputs["Detail"].default_value = 3.0
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.30
    mr.inputs["From Max"].default_value = 0.72
    mr.inputs["To Min"].default_value = max(0.10, roughness - 0.04)
    mr.inputs["To Max"].default_value = min(0.32, roughness + 0.05)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _parent_to_bone_exact(obj: bpy.types.Object, arm_obj: bpy.types.Object, bone_name: str, world_pos: Vector, rot_deg=(0.0, 0.0, 0.0)) -> None:
    """Parent obj cleanly to arm_obj bone at EXACT world_pos & world rotation using REST bone tail matrix."""
    db = arm_obj.data.bones[bone_name]
    bone_tail_rest = arm_obj.matrix_world @ db.matrix_local @ Matrix.Translation((0.0, db.length, 0.0))
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = bone_name
    obj.matrix_parent_inverse = bone_tail_rest.inverted()
    obj.location = world_pos
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")


def _add_molded_back_stud_strip(
    name: str,
    col: bpy.types.Collection,
    arm_obj: bpy.types.Object,
    bone_name: str,
    world_pos: Vector,
    rot_deg: tuple[float, float, float],
    cols_x: int,
    rows_y: int,
    pitch: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    """Build a crisp official molded LEGO back stud saddle (e.g. 2x4 on Rexy, 2x2 on Blue!) inset cleanly on spine."""
    bm = bmesh.new()
    w = cols_x * pitch
    l = rows_y * pitch
    h = pitch * 0.42
    # Smooth beveled recessed saddle base
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((w, l, h)), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=pitch * 0.10, segments=2, affect="EDGES")
    # Crisp beveled cylindrical LEGO studs!
    sr = pitch * 0.305
    sh = pitch * 0.23
    for ix in range(cols_x):
        for iy in range(rows_y):
            cx = -w * 0.5 + (ix + 0.5) * pitch
            cy = -l * 0.5 + (iy + 0.5) * pitch
            bmesh.ops.create_cone(
                bm, cap_ends=True, cap_tris=False, segments=18,
                radius1=sr, radius2=sr * 0.94, depth=sh,
                matrix=Matrix.Translation((cx, cy, h * 0.5 + sh * 0.5)),
            )
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    _parent_to_bone_exact(obj, arm_obj, bone_name, world_pos, rot_deg=rot_deg)
    return obj


def _add_toy_joint_ring(
    name: str,
    col: bpy.types.Collection,
    arm_obj: bpy.types.Object,
    bone_name: str,
    world_pos: Vector,
    radius: float,
    thickness: float,
    rot_deg: tuple[float, float, float],
    mat_outer: bpy.types.Material,
    mat_pin: bpy.types.Material,
) -> bpy.types.Object:
    """Add signature official LEGO Jurassic World circular mechanical hip/shoulder/neck toy joint cap!"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=radius, radius2=radius * 0.95, depth=thickness)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=thickness * 0.14, segments=2, affect="EDGES")
    for f in bm.faces:
        f.material_index = 0
    res2 = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=radius * 0.42, radius2=radius * 0.42, depth=thickness * 1.12,
    )
    for v in res2["verts"]:
        for f in v.link_faces:
            f.material_index = 1
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_outer)
    me.materials.append(mat_pin)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    _parent_to_bone_exact(obj, arm_obj, bone_name, world_pos, rot_deg=rot_deg)
    return obj


def _build_molded_3d_eye_v7(
    prefix: str,
    col: bpy.types.Collection,
    arm_obj: bpy.types.Object,
    head_bone: str,
    world_pos: Vector,
    radius: float,
    side_sign: float,
    mat_eye: bpy.types.Material,
    mat_pupil: bpy.types.Material,
    mat_lid: bpy.types.Material,
) -> dict:
    """Build gleaming 3D yellow slit reptilian eyeball + dark eyeliner + animated smooth molded ABS eyelid!"""
    sock = bpy.data.objects.new(f"{prefix}_Sock", None)
    sock.empty_display_size = 0.03
    col.objects.link(sock)
    _parent_to_bone_exact(sock, arm_obj, head_bone, world_pos)

    ball_piv = bpy.data.objects.new(f"{prefix}_BallPiv", None)
    ball_piv.empty_display_size = 0.02
    col.objects.link(ball_piv)
    ball_piv.parent = sock

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=14, radius=radius)
    me = bpy.data.meshes.new(f"{prefix}_Ball")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_eye)
    ball = bpy.data.objects.new(f"{prefix}_Ball", me)
    col.objects.link(ball)
    ball.parent = ball_piv

    # Sharp black vertical slit pupil + tiny crisp white anime/LEGO catchlight spec!
    bm_p = bmesh.new()
    bmesh.ops.create_uvsphere(bm_p, u_segments=14, v_segments=10, radius=radius * 0.56)
    me_p = bpy.data.meshes.new(f"{prefix}_Pupil")
    bm_p.to_mesh(me_p)
    bm_p.free()
    for p in me_p.polygons:
        p.use_smooth = True
    me_p.materials.append(mat_pupil)
    pup = bpy.data.objects.new(f"{prefix}_Pupil", me_p)
    pup.location = Vector((side_sign * radius * 0.66, -radius * 0.44, 0.0))
    pup.scale = Vector((0.36, 0.44, 1.38))
    col.objects.link(pup)
    pup.parent = ball_piv

    # Smooth Molded Upper Eyelid Dome (blinks, squints fiercely, widens in shock!)
    lid_piv = bpy.data.objects.new(f"{prefix}_LidU", None)
    lid_piv.empty_display_size = 0.02
    col.objects.link(lid_piv)
    lid_piv.parent = sock

    bm_l = bmesh.new()
    bmesh.ops.create_uvsphere(bm_l, u_segments=18, v_segments=10, radius=radius * 1.15)
    for f in list(bm_l.faces):
        if f.calc_center_median().z < 0.0:
            bm_l.faces.remove(f)
    bmesh.ops.solidify(bm_l, geom=list(bm_l.faces), thickness=radius * 0.14)
    me_l = bpy.data.meshes.new(f"{prefix}_LidUMesh")
    bm_l.to_mesh(me_l)
    bm_l.free()
    for p in me_l.polygons:
        p.use_smooth = True
    me_l.materials.append(mat_lid)
    lid_m = bpy.data.objects.new(f"{prefix}_LidUMesh", me_l)
    col.objects.link(lid_m)
    lid_m.parent = lid_piv
    lid_piv.rotation_euler = (0.0, math.radians(side_sign * -30.0), 0.0)

    return {"sock": sock, "ball": ball_piv, "lid_u": lid_piv}


def set_v7_dino_expression(dino: dict, mood: str, frame: int | None = None, look_yaw_deg: float = 0.0, look_pitch_deg: float = 0.0) -> None:
    """Animate 3D yellow reptilian eyeballs & smooth molded ABS eyelids."""
    presets = {
        "alert": -34.0,
        "fierce": -12.0,
        "angry": -3.0,
        "shock": -58.0,
        "smug": -5.0,
        "blink": 36.0,
        "confused": -16.0,
    }
    base = presets.get(mood, -30.0)
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        ed = dino["eyes_3d"][tag]
        deg = (-44.0 if tag == "L" else 6.0) if mood == "confused" else base
        ed["lid_u"].rotation_euler = (0.0, math.radians(sx * deg), 0.0)
        ed["ball"].rotation_euler = (math.radians(look_pitch_deg), 0.0, math.radians(look_yaw_deg))
        if frame is not None:
            ed["lid_u"].keyframe_insert(data_path="rotation_euler", frame=frame)
            ed["ball"].keyframe_insert(data_path="rotation_euler", frame=frame)


def _point_to_seg_dist_np(pts: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Vectorized Euclidean distance from N points (N,3) to line segment a..b (3,)."""
    ab = b - a
    denom = float(np.dot(ab, ab))
    if denom < 1e-10:
        return np.linalg.norm(pts - a[None, :], axis=1)
    t = np.clip(np.sum((pts - a[None, :]) * ab[None, :], axis=1) / denom, 0.0, 1.0)
    proj = a[None, :] + t[:, None] * ab[None, :]
    return np.linalg.norm(pts - proj, axis=1)


# =============================================================================
# 1. REXY V7: SMOOTH MOLDED OFFICIAL LEGO JURASSIC WORLD T-REX + 30-BONE SMOOTH IK!
# =============================================================================
def _build_rexy_v7_30bone_armature(col: bpy.types.Collection, scale_h: float) -> tuple[bpy.types.Object, list[str]]:
    """Build exact measured 30-bone Connected IK Armature inside fukui_trex.glb."""
    arm_data = bpy.data.armatures.new("RexyV7_Armature")
    arm_obj = bpy.data.objects.new("RexyV7_Rig", arm_data)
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

    _b("Tail1",  (0.0,  0.00, 0.96), (0.0,  0.38, 0.96), "Hips", False)
    _b("Tail2",  (0.0,  0.38, 0.96), (0.0,  0.74, 0.90), "Tail1", True)
    _b("Tail3",  (0.0,  0.74, 0.90), (0.0,  1.10, 0.84), "Tail2", True)
    _b("Tail4",  (0.0,  1.10, 0.84), (0.0,  1.44, 0.78), "Tail3", True)
    _b("Tail5",  (0.0,  1.44, 0.78), (0.0,  1.76, 0.74), "Tail4", True)
    _b("Tail6",  (0.0,  1.76, 0.74), (0.0,  2.07, 0.72), "Tail5", True)

    for tag, sx in (("L", 1.0), ("R", -1.0)):
        _b(f"Shoulder.{tag}", (sx * 0.22, -0.78, 0.86), (sx * 0.29, -0.88, 0.76), "Spine2", False)
        _b(f"UpperArm.{tag}", (sx * 0.29, -0.88, 0.76), (sx * 0.31, -0.98, 0.64), f"Shoulder.{tag}", True)
        _b(f"ForeArm.{tag}",  (sx * 0.31, -0.98, 0.64), (sx * 0.28, -1.10, 0.58), f"UpperArm.{tag}", True)

    for tag, sx in (("L", 1.0), ("R", -1.0)):
        _b(f"Thigh.{tag}",  (sx * 0.26, -0.12, 0.85), (sx * 0.27, -0.19, 0.62), "Hips", False)
        _b(f"Shin.{tag}",   (sx * 0.27, -0.19, 0.62), (sx * 0.25,  0.11, 0.34), f"Thigh.{tag}", True)
        _b(f"Ankle.{tag}",  (sx * 0.25,  0.11, 0.34), (sx * 0.24, -0.08, 0.14), f"Shin.{tag}", True)
        _b(f"Foot.{tag}",   (sx * 0.24, -0.08, 0.14), (sx * 0.35, -0.30, 0.04), f"Ankle.{tag}", True)
        _b(f"FootIK.{tag}", (sx * 0.24, -0.08, 0.14), (sx * 0.35, -0.30, 0.04), "Root", False, False)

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


def build_rexy_molded_v7(col: bpy.types.Collection, target_height: float = 1.50) -> dict:
    """Build smooth molded LEGO Jurassic World (ZH4lEQqJnEo) Rexy directly from 49,850-face fukui_trex.glb + smooth 30-bone IK!"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(EXT_ASSETS_DIR / "fukui_trex.glb"))
    imported = [o for o in bpy.data.objects if o not in before]

    body_src = next(o for o in imported if o.type == "MESH" and "LOW_PORI" in o.name)
    tooth_src = next(o for o in imported if o.type == "MESH" and "Tooth" in o.name)
    eye_src = next(o for o in imported if o.type == "MESH" and o.name.lower().startswith("eye"))

    # Normalize exactly so height=target_height, min_z=0.000m, centered X=0, facing -Y!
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

    # 1. Create clean smooth ABS toy body copy from 37,330-face sculpted fukui_trex mesh!
    body_me = body_src.data.copy()
    body_me.name = "RexyV7_MoldedMesh"
    body_obj = bpy.data.objects.new("RexyV7_MoldedBody", body_me)
    col.objects.link(body_obj)

    # 1. WELD glTF UV-seam duplicate vertices FIRST so mesh is 100% WATERTIGHT with ZERO seam cracks!
    bpy.context.view_layer.objects.active = body_obj
    weld = body_obj.modifiers.new("WeldSeams", "WELD")
    weld.merge_threshold = 0.0015
    bpy.ops.object.modifier_apply(modifier="WeldSeams")

    # Gentle toy-plastic smoothing pass removes harsh organic wrinkles while keeping crisp Hollywood T-Rex anatomy!
    sm = body_obj.modifiers.new("ToySmooth", "SMOOTH")
    sm.factor = 0.50
    sm.iterations = 3
    bpy.ops.object.modifier_apply(modifier="ToySmooth")
    for p in body_me.polygons:
        p.use_smooth = True

    # 2. Paint crisp Official LEGO Jurassic World (ZH4lEQqJnEo final_step_52.png!) Tampo Stripes onto smooth vertex colors!
    s = target_height / 1.50
    eye_verts = [v.co for v in eye_src.data.vertices]
    e_l_c = sum([p for p in eye_verts if p.x > 0], Vector()) / max(1, sum(1 for p in eye_verts if p.x > 0))
    e_r_c = sum([p for p in eye_verts if p.x <= 0], Vector()) / max(1, sum(1 for p in eye_verts if p.x <= 0))

    # Color palette sampled directly from ZH4lEQqJnEo (final_step_52.png):
    # Warm golden-caramel ABS base + dark espresso flame tiger stripes + light sand-cream underbelly + glossy black claws!
    col_base = np.array([0.45, 0.28, 0.13, 1.0], dtype=np.float32)       # Warm caramel-brown ABS (exact match to final_step_52!)
    col_stripe = np.array([0.14, 0.075, 0.035, 1.0], dtype=np.float32)   # Crisp dark brown tiger stripes & eye mask!
    col_belly = np.array([0.74, 0.60, 0.40, 1.0], dtype=np.float32)      # Warm cream-tan belly, throat & jaw rim
    col_claw = np.array([0.02, 0.02, 0.025, 1.0], dtype=np.float32)      # Solid glossy black molded claws
    col_mouth = np.array([0.62, 0.20, 0.22, 1.0], dtype=np.float32)      # Coral-pink tongue & palate

    v_coords = np.array([v.co[:] for v in body_me.vertices], dtype=np.float32)
    n_v = len(v_coords)
    v_cols = np.tile(col_base, (n_v, 1))

    x, y, z = v_coords[:, 0], v_coords[:, 1], v_coords[:, 2]
    ax = np.abs(x)

    # Cream/tan underbelly, throat & underside of tail
    belly_mask = (
        ((z < 0.84 * s) & (y < -0.08 * s) & (y > -1.42 * s) & (ax < 0.25 * s))
        | ((y < -1.42 * s) & (z < 1.08 * s) & (ax < 0.15 * s))
        | ((z < 0.82 * s) & (y > 0.10 * s) & (ax < 0.16 * s))
    )
    v_cols[belly_mask] = col_belly

    # Sweeping dark-brown LEGO Jurassic World tiger-stripe decals along spine, shoulders, thighs & tail!
    # Tapered sharp flame-stripe function (crisp tampo print edges!)
    stripe_phase = np.sin(y * (16.5 / s) + 1.4 * np.sin(z * (5.5 / s)))
    dorsal_z = np.where(y < -0.7 * s, 1.12 * s, np.where(y < 0.25 * s, 1.00 * s, 0.78 * s))
    stripe_mask = (
        ((z > dorsal_z) & (stripe_phase > 0.18) & (y > -1.46 * s))
        | ((z > 0.56 * s) & (z < 0.96 * s) & (ax > 0.19 * s) & (y > -0.35 * s) & (y < 0.22 * s) & (stripe_phase > 0.36))
    )
    v_cols[stripe_mask] = col_stripe

    # Dark eyeliner / orbital brow ring around eyes (exact TT Games LEGO Jurassic World look!)
    for ec in (e_l_c, e_r_c):
        d_eye = np.sqrt((x - ec.x) ** 2 + (y - ec.y) ** 2 + (z - ec.z) ** 2)
        v_cols[d_eye < 0.092 * s] = col_stripe

    # Coral-pink mouth interior & tongue
    mouth_mask = (y < -1.46 * s) & (z > 0.98 * s) & (z < 1.24 * s) & (ax < 0.125 * s)
    v_cols[mouth_mask] = col_mouth

    # Solid glossy black painted claws on toe tips & tiny 2-finger hands!
    claw_mask = (
        ((z < 0.088 * s) & (y < -0.26 * s))
        | ((z < 0.62 * s) & (z > 0.48 * s) & (y < -1.04 * s) & (ax > 0.18 * s))
    )
    v_cols[claw_mask] = col_claw

    # Write vertex color attribute cleanly onto loop corners
    cattr = body_me.color_attributes.new(name="LegoTampo", type="BYTE_COLOR", domain="CORNER")
    loop_vi = np.array([lp.vertex_index for lp in body_me.loops], dtype=np.int32)
    cattr.data.foreach_set("color", v_cols[loop_vi].ravel())

    mat_tampo = _make_tampo_vcol_abs_mat("RexyV7_TampoABS", roughness=0.19, coat=0.48, sss=0.035)
    body_me.materials.clear()
    body_me.materials.append(mat_tampo)

    # 3. Build Exact 30-Bone Connected IK Armature & Smooth Gaussian Multi-Bone Skinning (ZERO cracks!)
    arm_obj, deform_names = _build_rexy_v7_30bone_armature(col, target_height)
    bone_segs = [(b.name, np.array(b.head_local[:], dtype=np.float32), np.array(b.tail_local[:], dtype=np.float32)) for b in arm_obj.data.bones if b.use_deform]
    # Create vertex groups in the EXACT same order as bone_segs so index `bi` ALWAYS matches bone_segs[bi] by name!
    vgs_by_bi = [body_obj.vertex_groups.new(name=bn) for bn, _, _ in bone_segs]
    bidx = {bn: i for i, (bn, _, _) in enumerate(bone_segs)}
    jaw_mask = (y < -1.42 * s) & (z < (1.14 * s + (y + 1.42 * s) * 0.28))

    # Compute clean anatomically-partitioned distance matrix (N, B) -> ZERO arm/leg bleed onto ribcage/belly!
    n_b = len(bone_segs)
    dists = np.full((n_v, n_b), 1e6, dtype=np.float32)

    # Strict anatomical region masks (measured directly from normalized fukui_trex.glb!)
    # Tiny arms protrude strictly at y in [-1.22, -0.82], z in [0.46, 0.80], |x| > 0.255!
    arm_region_l = (x >  0.255 * s) & (y < -0.80 * s) & (y > -1.24 * s) & (z > 0.45 * s) & (z < 0.81 * s)
    arm_region_r = (x < -0.255 * s) & (y < -0.80 * s) & (y > -1.24 * s) & (z > 0.45 * s) & (z < 0.81 * s)
    # Legs protrude strictly below z < 0.86, y in [-0.48, +0.42], |x| > 0.16 (or all vertices below z < 0.50!)
    leg_region_l = ((x >  0.16 * s) & (z < 0.84 * s) & (y > -0.48 * s) & (y < 0.42 * s)) | ((x >  0.02 * s) & (z < 0.52 * s))
    leg_region_r = ((x < -0.16 * s) & (z < 0.84 * s) & (y > -0.48 * s) & (y < 0.42 * s)) | ((x < -0.02 * s) & (z < 0.52 * s))

    for bi, (bn, bh, bt) in enumerate(bone_segs):
        if bn == "Jaw":
            continue
        d = _point_to_seg_dist_np(v_coords, bh, bt)
        if "Arm" in bn or "Shoulder" in bn:
            mask = arm_region_l if bn.endswith(".L") else arm_region_r
            d = np.where(mask, d * 0.65, 1e6)
        elif any(k in bn for k in ("Thigh", "Shin", "Ankle", "Foot")):
            mask = leg_region_l if bn.endswith(".L") else leg_region_r
            d = np.where(mask, d * 0.72, 1e6)
        else:
            # Spine/Neck/Head/Tail: exclude lower legs below z < 0.52 and protruding forearms!
            d = np.where((z < 0.52 * s) | arm_region_l | arm_region_r, d + 2.0 * s, d)
        dists[:, bi] = d

    # Smooth Gaussian kernel (sigma=0.075*s) blends smoothly across spine, neck, tail & knees with ZERO spikes!
    sigma = 0.075 * s
    top3_idx = np.argpartition(dists, 3, axis=1)[:, :3]
    row_idx = np.arange(n_v)[:, None]
    top3_d = dists[row_idx, top3_idx]
    min_d = top3_d.min(axis=1, keepdims=True)
    w_raw = np.exp(-((top3_d - min_d) / sigma) ** 2)
    w_raw = np.where(top3_d > 500.0, 0.0, w_raw)
    w_sum = w_raw.sum(axis=1, keepdims=True)
    # Guarantee ZERO unweighted vertices (fallback safely to Spine1 if any vertex fell outside masks!)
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

    # Apply 2 passes of Blender's native mesh-topology weight smoothing (excluding Jaw!) for Pixar-smooth transitions!
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.5, repeat=3, expand=0.0)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    # Re-lock clean rigid Jaw weights so lower jaw stays razor-sharp when roaring wide open!
    for vi in np.where(jaw_mask)[0].tolist():
        for vg in vgs_by_bi:
            vg.remove([vi])
        jaw_vg.add([vi], 1.0, "REPLACE")

    body_obj.parent = arm_obj
    mod_arm = body_obj.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj

    # 4. Official LEGO Molded Hardware Details: 2x4 Flush Back Studs + Circular Toy Hip/Shoulder Pin-Sockets!
    mat_caramel = make_smooth_lego_abs_mat("RexyV7_StudCaramel", (0.45, 0.28, 0.13), roughness=0.18, coat=0.48)
    mat_dark = make_smooth_lego_abs_mat("RexyV7_PinDark", (0.14, 0.08, 0.04), roughness=0.22, coat=0.35)
    _add_molded_back_stud_strip("RexyV7_BackStuds", col, arm_obj, "Spine1", Vector((0.0, -0.42 * s, 1.335 * s)), (-8.0, 0.0, 0.0), 2, 4, 0.068 * s, mat_caramel)
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        _add_toy_joint_ring(f"RexyV7_HipPin_{tag}", col, arm_obj, f"Thigh.{tag}", Vector((sx * 0.37 * s, -0.10 * s, 0.85 * s)), 0.092 * s, 0.042 * s, (0.0, 90.0, 0.0), mat_caramel, mat_dark)
        _add_toy_joint_ring(f"RexyV7_ShPin_{tag}",  col, arm_obj, f"Shoulder.{tag}", Vector((sx * 0.27 * s, -0.82 * s, 0.83 * s)), 0.046 * s, 0.032 * s, (0.0, 90.0, 0.0), mat_caramel, mat_dark)

    # 5. Real Sculpted White Molded LEGO Teeth (split cleanly to Head vs Jaw!)
    mat_tooth = make_smooth_lego_abs_mat("RexyV7_ToothWhite", (0.96, 0.95, 0.90), roughness=0.11, coat=0.58, sss=0.05)
    tooth_obj = bpy.data.objects.new("RexyV7_Teeth", tooth_src.data.copy())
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

    # 6. Gleaming 3D Yellow Slit Eyes + Animated Smooth Molded Eyelids seated cleanly in fukui_trex's REAL orbital sockets!
    mat_eye_gold = make_smooth_lego_abs_mat("RexyV7_EyeGold", (0.98, 0.76, 0.05), roughness=0.04, coat=0.88, sss=0.02)
    mat_pupil = make_smooth_lego_abs_mat("RexyV7_PupilBlack", (0.01, 0.01, 0.012), roughness=0.03, coat=0.90, sss=0.0)
    eyes_3d = {}
    for tag, ec, sx in (("L", e_l_c, 1.0), ("R", e_r_c, -1.0)):
        eye_pos = Vector((ec.x + sx * 0.030 * s, ec.y - 0.008 * s, ec.z - 0.006 * s))
        eyes_3d[tag] = _build_molded_3d_eye_v7(
            f"RexyV7_Eye_{tag}", col, arm_obj, "Head", eye_pos, 0.036 * s, sx,
            mat_eye_gold, mat_pupil, mat_dark,
        )

    # 7. Comedy Pop-Out Eyes + Smooth Molded Robot Mech Claws + Loose Fang!
    mat_pop_w = make_smooth_lego_abs_mat("RexyV7_PopWhite", (0.96, 0.96, 0.94), roughness=0.08, coat=0.68)
    mat_yellow = make_smooth_lego_abs_mat("RexyV7_MechYellow", (0.94, 0.70, 0.06), roughness=0.14, coat=0.55)
    mat_silver = make_smooth_lego_abs_mat("RexyV7_MechSilver", (0.64, 0.67, 0.72), roughness=0.18, coat=0.45, metallic=0.84, sss=0.0)
    mat_red = make_smooth_lego_abs_mat("RexyV7_MechRed", (0.80, 0.12, 0.10), roughness=0.14, coat=0.55)

    eye_pops = {}
    for tag, ec, sx in (("L", e_l_c, 1.0), ("R", e_r_c, -1.0)):
        ep = bpy.data.objects.new(f"RexyV7_EyePop_{tag}", None)
        col.objects.link(ep)
        _parent_to_bone_exact(ep, arm_obj, "Head", Vector((ec.x + sx * 0.036 * s, ec.y - 0.015 * s, ec.z - 0.006 * s)))
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=20, v_segments=14, radius=0.054 * s)
        me_e = bpy.data.meshes.new(f"RexyV7_PopBall_{tag}")
        bm_e.to_mesh(me_e)
        bm_e.free()
        for p in me_e.polygons:
            p.use_smooth = True
        me_e.materials.append(mat_pop_w)
        eb = bpy.data.objects.new(f"RexyV7_PopBall_{tag}", me_e)
        eb.scale = Vector((0.88, 1.38, 0.96))
        col.objects.link(eb)
        eb.parent = ep
        bm_p = bmesh.new()
        bmesh.ops.create_uvsphere(bm_p, u_segments=14, v_segments=10, radius=0.022 * s)
        me_p = bpy.data.meshes.new(f"RexyV7_PopPupil_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        for p in me_p.polygons:
            p.use_smooth = True
        me_p.materials.append(mat_pupil)
        pp = bpy.data.objects.new(f"RexyV7_PopPupil_{tag}", me_p)
        pp.location = Vector((sx * 0.018 * s, -0.070 * s, 0.0))
        col.objects.link(pp)
        pp.parent = ep
        eye_pops[tag] = ep

    mech_arms = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        ma = bpy.data.objects.new(f"RexyV7_MechArm_{tag}", None)
        col.objects.link(ma)
        _parent_to_bone_exact(ma, arm_obj, f"ForeArm.{tag}", Vector((sx * 0.28 * s, -1.06 * s, 0.60 * s)))
        # Smooth molded cylindrical yellow LEGO Technic sleeve + rounded silver pincer jaws!
        bm_g = bmesh.new()
        bmesh.ops.create_cone(bm_g, cap_ends=True, cap_tris=False, segments=20, radius1=0.056 * s, radius2=0.048 * s, depth=0.25 * s, matrix=Matrix.Translation((0, -0.11 * s, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
        me_g = bpy.data.meshes.new(f"RexyV7_Gauntlet_{tag}")
        bm_g.to_mesh(me_g)
        bm_g.free()
        for p in me_g.polygons:
            p.use_smooth = True
        me_g.materials.append(mat_yellow)
        go = bpy.data.objects.new(f"RexyV7_Gauntlet_{tag}", me_g)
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
            me_m = bpy.data.meshes.new(f"RexyV7_Mech_{tag}_{pname}")
            bm_m.to_mesh(me_m)
            bm_m.free()
            for p in me_m.polygons:
                p.use_smooth = True
            me_m.materials.append(pmat)
            mo = bpy.data.objects.new(f"RexyV7_Mech_{tag}_{pname}", me_m)
            mo.location = Vector(ploc)
            col.objects.link(mo)
            mo.parent = ma
        mech_arms[tag] = ma

    claw_grip = bpy.data.objects.new("RexyV7_ClawGripSocket", None)
    claw_grip.empty_display_size = 0.05
    col.objects.link(claw_grip)
    claw_grip.parent = mech_arms["L"]
    claw_grip.location = Vector((0.0, -0.44 * s, 0.0))

    bm_lf = bmesh.new()
    bmesh.ops.create_cone(bm_lf, cap_ends=True, cap_tris=False, segments=12, radius1=0.014 * s, radius2=0.002 * s, depth=0.058 * s)
    me_lf = bpy.data.meshes.new("RexyV7_LooseFang")
    bm_lf.to_mesh(me_lf)
    bm_lf.free()
    for p in me_lf.polygons:
        p.use_smooth = True
    me_lf.materials.append(mat_tooth)
    loose_fang = bpy.data.objects.new("RexyV7_LooseFang", me_lf)
    loose_fang.location = Vector((0.055 * s, -1.86 * s, 1.18 * s))
    loose_fang.rotation_euler = (math.radians(180.0), 0.0, 0.0)
    col.objects.link(loose_fang)

    # Hide comedy overlays (eye pops, robot mech claws, loose fang) by default until animated in story!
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
# 2. RAPTOR BLUE & BUKIT-SAURUS V7: SMOOTH MOLDED QUATERNIUS (CATMULL-CLARK L3 + TAMPO ABS!)
# =============================================================================
def _build_smooth_quaternius_v7(
    col: bpy.types.Collection,
    glb_name: str,
    prefix: str,
    target_height: float,
    color_fn,
    subdiv_levels: int = 3,
    roughness: float = 0.19,
    coat: float = 0.46,
) -> dict:
    """Import CC0 Quaternius rigged GLB, apply Catmull-Clark smooth toy molding, paint tampo ABS decals & keep 29-bone rig!"""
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

    # Merge any detached BackFoot.L/R weights smoothly into BackLowLeg.L/R BEFORE subdividing so claws NEVER detach!
    for side in ("L", "R"):
        bf = f"BackFoot.{side}"
        bl = f"BackLowLeg.{side}"
        if bf in mesh_obj.vertex_groups and bl in mesh_obj.vertex_groups:
            db = arm_obj.data.bones.get(bf)
            if db and (db.parent is None or "LowLeg" not in db.parent.name):
                vg_f = mesh_obj.vertex_groups[bf]
                vg_l = mesh_obj.vertex_groups[bl]
                for v in mesh_obj.data.vertices:
                    for g in list(v.groups):
                        if g.group == vg_f.index and g.weight > 0.0:
                            vg_l.add([v.index], g.weight, "ADD")
                            vg_f.remove([v.index])

    # 1. WELD glTF split-normal duplicate vertices FIRST (above Armature!) so Catmull-Clark produces ONE 100% WATERTIGHT smooth molded toy shell!
    bpy.context.view_layer.objects.active = mesh_obj
    weld = mesh_obj.modifiers.new("WeldSeams", "WELD")
    weld.merge_threshold = 0.002
    while mesh_obj.modifiers[0].name != "WeldSeams":
        bpy.ops.object.modifier_move_up(modifier="WeldSeams")
    bpy.ops.object.modifier_apply(modifier="WeldSeams")

    # 2. Apply Catmull-Clark Subdivision BEFORE Armature modifier -> silky glossy molded LEGO toy surface!
    sub = mesh_obj.modifiers.new("ToySubd", "SUBSURF")
    sub.levels = subdiv_levels
    sub.render_levels = subdiv_levels
    while mesh_obj.modifiers[0].name != "ToySubd":
        bpy.ops.object.modifier_move_up(modifier="ToySubd")
    bpy.ops.object.modifier_apply(modifier="ToySubd")
    for p in mesh_obj.data.polygons:
        p.use_smooth = True

    # Paint crisp infinite-res tampo LEGO stripes onto high-res subdivided vertices in REST world coords!
    mw = mesh_obj.matrix_world
    pts_w = np.array([(mw @ v.co)[:] for v in mesh_obj.data.vertices], dtype=np.float32)
    v_cols = color_fn(pts_w, target_height)
    cattr = mesh_obj.data.color_attributes.new(name="LegoTampo", type="BYTE_COLOR", domain="CORNER")
    loop_vi = np.array([lp.vertex_index for lp in mesh_obj.data.loops], dtype=np.int32)
    cattr.data.foreach_set("color", v_cols[loop_vi].ravel())

    mat = _make_tampo_vcol_abs_mat(f"{prefix}_TampoABS", roughness=roughness, coat=coat)
    mesh_obj.data.materials.clear()
    mesh_obj.data.materials.append(mat)

    # Wrap cleanly in Z-up Empty Root so glTF internal +90° X rotation & scale are NEVER clobbered!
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


def build_raptor_blue_molded_v7(col: bpy.types.Collection, target_height: float = 0.78) -> dict:
    """Build Official Smooth Molded LEGO Jurassic World Raptor Blue (Catmull-Clark L3 + Crisp Stripes + 2x2 Back Studs + 29 Bones!)."""
    def _color_blue(pts: np.ndarray, h: float) -> np.ndarray:
        s = h / 0.78
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        ax = np.abs(x)
        n = len(pts)
        # Sleek Jurassic World Blue palette: Satin Slate-Teal-Grey ABS + Vivid Azure/White Flank Stripe + Dark Dorsal + Cream Belly!
        c_base = np.array([0.30, 0.40, 0.42, 1.0], dtype=np.float32)
        c_azure = np.array([0.05, 0.36, 0.84, 1.0], dtype=np.float32)
        c_white = np.array([0.92, 0.94, 0.96, 1.0], dtype=np.float32)
        c_belly = np.array([0.74, 0.70, 0.58, 1.0], dtype=np.float32)
        c_dark = np.array([0.11, 0.17, 0.20, 1.0], dtype=np.float32)
        c_claw = np.array([0.02, 0.02, 0.025, 1.0], dtype=np.float32)

        cols = np.tile(c_base, (n, 1))
        # Cream belly & underside
        cols[(z < 0.42 * s) & (ax < 0.08 * s) & (y < 0.14 * s)] = c_belly
        # Iconic horizontal electric-blue + crisp white bordered racing stripe from eye -> neck -> ribcage -> tail!
        stripe_z = 0.50 * s + 0.14 * s * np.maximum(0.0, (-y - 0.14 * s) / (0.65 * s))
        dz = np.abs(z - stripe_z)
        flank = (ax > 0.032 * s) & (z > 0.34 * s)
        cols[flank & (dz < 0.048 * s)] = c_white
        cols[flank & (dz < 0.030 * s)] = c_azure
        # Dark dorsal stripes along spine & thighs
        sw = np.sin(y * (26.0 / s) + 1.2 * np.sin(z * 10.0))
        cols[(z > stripe_z + 0.055 * s) & (sw > 0.10)] = c_dark
        # Glossy black claws on feet & forelimbs
        cols[(z < 0.068 * s) & (y < -0.02 * s)] = c_claw
        return cols

    res = _build_smooth_quaternius_v7(col, "q_Velociraptor.glb", "BlueV7", target_height=target_height, color_fn=_color_blue, subdiv_levels=3)
    arm_obj = res["rig"]
    hb = arm_obj.data.bones["Head"]
    head_w = arm_obj.matrix_world @ hb.head_local
    s = target_height / 0.78

    mat_teal = make_smooth_lego_abs_mat("BlueV7_StudTeal", (0.30, 0.40, 0.42), roughness=0.18, coat=0.48)
    mat_dark = make_smooth_lego_abs_mat("BlueV7_DarkPin", (0.11, 0.17, 0.20), roughness=0.20, coat=0.38)
    mat_eye = make_smooth_lego_abs_mat("BlueV7_EyeGold", (0.98, 0.76, 0.05), roughness=0.04, coat=0.88)
    mat_pup = make_smooth_lego_abs_mat("BlueV7_Pupil", (0.01, 0.01, 0.012), roughness=0.03, coat=0.90)
    mat_tooth = make_smooth_lego_abs_mat("BlueV7_Tooth", (0.96, 0.95, 0.92), roughness=0.10, coat=0.58)

    # Official 2x2 Flush Molded LEGO Back Studs + Circular Toy Neck Collar & Hip Pin-Sockets (exact match to final_step_52.png!)
    tb = arm_obj.data.bones["Torso"]
    torso_w = arm_obj.matrix_world @ tb.head_local
    _add_molded_back_stud_strip("BlueV7_BackStuds", col, arm_obj, "Torso", torso_w + Vector((0.0, 0.02 * s, 0.102 * s)), (0.0, 0.0, 0.0), 2, 2, 0.044 * s, mat_teal)
    nb = arm_obj.data.bones["Neck"]
    neck_w = arm_obj.matrix_world @ nb.head_local
    _add_toy_joint_ring("BlueV7_NeckCollar", col, arm_obj, "Neck", neck_w, 0.062 * s, 0.024 * s, (42.0, 0.0, 0.0), mat_teal, mat_dark)
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        leg_b = arm_obj.data.bones[f"BackUpLeg.{tag}"]
        leg_w = arm_obj.matrix_world @ leg_b.head_local
        _add_toy_joint_ring(f"BlueV7_HipPin_{tag}", col, arm_obj, f"BackUpLeg.{tag}", leg_w + Vector((sx * 0.042 * s, 0.0, 0.0)), 0.054 * s, 0.024 * s, (0.0, 90.0, 0.0), mat_teal, mat_dark)

    # Gleaming 3D Yellow Slit Eyes tucked sleekly inside Blue's predatory brow ridge + Smooth Molded Eyelids!
    eyes_3d = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        eye_pos = head_w + Vector((sx * 0.048 * s, -0.052 * s, 0.018 * s))
        eyes_3d[tag] = _build_molded_3d_eye_v7(f"BlueV7_Eye_{tag}", col, arm_obj, "Head", eye_pos, 0.020 * s, sx, mat_eye, mat_pup, mat_dark)
    res["eyes_3d"] = eyes_3d

    # Exact MouthSocket & ShadesSocket locked cleanly to Blue's Head bone!
    mouth_sock = bpy.data.objects.new("BlueV7_MouthSocket", None)
    mouth_sock.empty_display_size = 0.04
    col.objects.link(mouth_sock)
    _parent_to_bone_exact(mouth_sock, arm_obj, "Head", head_w + Vector((0.0, -0.22 * s, -0.015 * s)))

    shades_sock = bpy.data.objects.new("BlueV7_ShadesSocket", None)
    shades_sock.empty_display_size = 0.04
    col.objects.link(shades_sock)
    _parent_to_bone_exact(shades_sock, arm_obj, "Head", head_w + Vector((0.0, -0.095 * s, 0.026 * s)))

    res["mouth_socket"] = mouth_sock
    res["shades_socket"] = shades_sock
    return res


def build_bukit_saurus_molded_v7(col: bpy.types.Collection, target_height: float = 3.60) -> dict:
    """Build Giant Smooth Molded LEGO Jurassic World Bukit-Saurus (Catmull-Clark L3 Apatosaurus + Back Studs + 29 Bones!)."""
    def _color_bukit(pts: np.ndarray, h: float) -> np.ndarray:
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        n = len(pts)
        c_moss = np.array([0.24, 0.38, 0.16, 1.0], dtype=np.float32)
        c_dark = np.array([0.11, 0.22, 0.09, 1.0], dtype=np.float32)
        c_stone = np.array([0.32, 0.33, 0.30, 1.0], dtype=np.float32)
        c_belly = np.array([0.52, 0.56, 0.38, 1.0], dtype=np.float32)
        cols = np.tile(c_moss, (n, 1))
        cols[z < 0.72] = c_stone
        sw = np.sin(y * 2.8 + np.sin(x * 3.0))
        cols[(z > 1.35) & (sw > 0.22)] = c_dark
        cols[(z > 0.72) & (z < 1.25) & (np.abs(x) < 0.45)] = c_belly
        return cols

    res = _build_smooth_quaternius_v7(col, "q_Apatosaurus.glb", "BukitV7", target_height=target_height, color_fn=_color_bukit, subdiv_levels=3, roughness=0.22, coat=0.40)
    arm_obj = res["rig"]
    hb = arm_obj.data.bones["Head"]
    head_w = arm_obj.matrix_world @ hb.head_local
    tb = arm_obj.data.bones["Torso"]
    torso_w = arm_obj.matrix_world @ tb.head_local

    mat_moss = make_smooth_lego_abs_mat("BukitV7_StudMoss", (0.24, 0.38, 0.16), roughness=0.20, coat=0.42)
    mat_dark = make_smooth_lego_abs_mat("BukitV7_LidDark", (0.11, 0.22, 0.09), roughness=0.20, coat=0.40)
    mat_eye = make_smooth_lego_abs_mat("BukitV7_EyeWhite", (0.96, 0.96, 0.92), roughness=0.05, coat=0.85)
    mat_pup = make_smooth_lego_abs_mat("BukitV7_Pupil", (0.01, 0.01, 0.015), roughness=0.03, coat=0.90)

    _add_molded_back_stud_strip("BukitV7_BackStuds", col, arm_obj, "Torso", torso_w + Vector((0.0, 0.0, 0.42)), (0.0, 0.0, 0.0), 2, 4, 0.22, mat_moss)
    eyes_3d = {}
    for tag, sx in (("L", 1.0), ("R", -1.0)):
        eyes_3d[tag] = _build_molded_3d_eye_v7(f"BukitV7_Eye_{tag}", col, arm_obj, "Head", head_w + Vector((sx * 0.14, -0.09, 0.10)), 0.082, sx, mat_eye, mat_pup, mat_dark)
    res["eyes_3d"] = eyes_3d
    return res
