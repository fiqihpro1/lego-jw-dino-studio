"""V10 Full-Body Curved-Spine Armature Rig Wrapper for V9 Detailed V5+ LEGO Jurassic World Dinosaurs.

Solves stiff cardboard-hinge motion permanently:
  - Keeps ALL crisp V9/V5+ sculpted armor, 2x4 back studs, dorsal scutes, Technic cross-pin sockets,
    12+8 fangs, and 3D rotating eyes intact!
  - Adds a continuous smooth C2-weighted Armature spine (`Pelvis -> Spine1 -> Spine2 -> Chest -> Neck1 -> Neck2 -> Head`)
    plus 5-bone tail (`Tail1..Tail5`) wrapping Torso, Neck, Belly Plates, Back Saddle, Scutes & Tail Segments
    in ONE shared Gaussian-weighted deformation field -> ENTIRE body bends in natural S-curves with ZERO gaps or spikes!
  - Rigid Head/Jaw/Eyes/Claws follow the live curved Neck2->Head bone (`CHILD_OF`/exact local bone matrix) so
    eyes stay perfectly round & teeth stay razor crisp!
  - Legs remain cleanly hip-anchored so feet plant Z=0.000m flush with ZERO rubber-leg stretching!
"""
from __future__ import annotations

import math

import bpy
from mathutils import Euler, Matrix, Vector


def _build_spine_chain_armature(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    spine_pts: list[tuple[str, tuple[float, float, float], tuple[float, float, float], str | None]],
) -> bpy.types.Object:
    """Create an Armature whose bones lie in parent's local coordinate frame (`Z-up, -Y forward`)."""
    arm_data = bpy.data.armatures.new(f"{name}_Data")
    arm_obj = bpy.data.objects.new(name, arm_data)
    col.objects.link(arm_obj)
    arm_obj.parent = parent
    arm_obj.matrix_parent_inverse = Matrix.Identity(4)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    created: dict[str, bpy.types.EditBone] = {}
    for bname, h, t, pname in spine_pts:
        b = eb.new(bname)
        b.head = Vector(h)
        b.tail = Vector(t)
        if pname and pname in created:
            b.parent = created[pname]
            b.use_connect = False
        created[bname] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
    return arm_obj


def _bind_mesh_to_spine_smooth(
    obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    bone_names: list[str],
    sigma_factor: float = 0.85,
) -> None:
    """Bind `obj` vertices smoothly to `bone_names` using normalized Gaussian distance weights in armature space!"""
    if obj.type != "MESH" or not obj.data.vertices:
        return
    # Ensure world -> armature transform maps vertex positions cleanly even if obj sits under child Empty pivots!
    arm_inv = arm_obj.matrix_world.inverted()
    me = obj.data
    bpy.context.view_layer.update()

    # Precompute bone segments in armature local space
    segs = []
    for bn in bone_names:
        db = arm_obj.data.bones[bn]
        segs.append((bn, db.head_local.copy(), db.tail_local.copy()))

    # Clear any old armature modifiers/groups on this mesh
    for m in list(obj.modifiers):
        if m.type == "ARMATURE":
            obj.modifiers.remove(m)
    obj.vertex_groups.clear()
    vgs = [obj.vertex_groups.new(name=bn) for bn, _, _ in segs]

    # Compute smooth Gaussian sigma from average segment length -> continuous soft C2 bend across entire body!
    avg_len = sum((t - h).length for _, h, t in segs) / max(1, len(segs))
    sigma = max(0.08, avg_len * sigma_factor)
    inv_2s2 = 1.0 / (2.0 * sigma * sigma)

    to_arm = arm_inv @ obj.matrix_world
    for vi, v in enumerate(me.vertices):
        p = to_arm @ v.co
        ws = []
        for _, h, t in segs:
            ab = t - h
            ab_l2 = ab.length_squared
            u = 0.0 if ab_l2 < 1e-8 else max(0.0, min(1.0, (p - h).dot(ab) / ab_l2))
            d2 = (p - (h + ab * u)).length_squared
            w = math.exp(-d2 * inv_2s2)
            ws.append(w)
        # Keep top 4 bones for crisp fast GPU/Cycles evaluation & normalized weights!
        ranked = sorted(enumerate(ws), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in ranked)
        if tot < 1e-8:
            vgs[ranked[0][0]].add([vi], 1.0, "REPLACE")
        else:
            for bi, w in ranked:
                if w / tot > 0.004:
                    vgs[bi].add([vi], w / tot, "REPLACE")

    # Apply armature modifier directly on obj (object stays in hierarchy -> zero double transform if bone-reparented!)
    mod = obj.modifiers.new("V10_SpineCurve", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True


def _reparent_keep_transform(obj: bpy.types.Object, new_parent: bpy.types.Object, bone_name: str | None = None) -> None:
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = new_parent
    if bone_name is not None:
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        # Blender BONE parent uses bone TAIL matrix -> account automatically via matrix_world!
    else:
        obj.parent_type = "OBJECT"
    bpy.context.view_layer.update()
    obj.matrix_world = mw


def _attach_via_aligned_bone_socket(
    obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    bone_name: str,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    """Attach `obj` to `arm_obj[bone_name]` through an intermediate socket Empty whose local axes
    EXACTLY match `obj`'s original body frame (`Z-up, -Y forward`)!
    Solves the BONE-parent rotation_euler hijack bug permanently: setting `obj.rotation_euler = (rx, ry, rz)`
    now ALWAYS rotates anatomically (+X pitches Rexy arms/claws & Blue chopsticks FORWARD, never backwards!).
    """
    bpy.context.view_layer.update()
    mw_orig = obj.matrix_world.copy()
    sock = bpy.data.objects.new(f"{obj.name}_BoneSocket", None)
    sock.empty_display_type = "PLAIN_AXES"
    sock.empty_display_size = 0.08
    col.objects.link(sock)
    sock.parent = arm_obj
    sock.parent_type = "BONE"
    sock.parent_bone = bone_name
    bpy.context.view_layer.update()
    sock.matrix_world = mw_orig

    obj.parent = sock
    obj.parent_type = "OBJECT"
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.location = Vector((0.0, 0.0, 0.0))
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
    obj.scale = Vector((1.0, 1.0, 1.0))
    bpy.context.view_layer.update()
    return sock


def attach_curved_spine_v10(dino: dict, col: bpy.types.Collection, kind: str = "rexy") -> dict:
    """Upgrade a V9 dino dict in-place with a smooth continuous curved-spine Armature!
    Supports `kind='rexy'` (10 spine/neck/tail bones!) and `kind='blue'` (8 spine/neck/tail bones!).
    """
    bpy.context.view_layer.update()
    root = dino["root"]
    body = dino["body"]
    neck = dino["neck"]
    head = dino["head"]
    hip_z = float(body.location.z)

    if kind == "rexy":
        # Continuous anatomical spline inside `root` local frame (forward = -Y, up = +Z)
        spine_defs = [
            ("Pelvis", (0.0,  0.14, hip_z + 0.07), (0.0, -0.02, hip_z + 0.12), None),
            ("Spine1", (0.0, -0.02, hip_z + 0.12), (0.0, -0.18, hip_z + 0.18), "Pelvis"),
            ("Chest",  (0.0, -0.18, hip_z + 0.18), (0.0, -0.28, hip_z + 0.26), "Spine1"),
            ("Neck1",  (0.0, -0.28, hip_z + 0.26), (0.0, -0.34, hip_z + 0.34), "Chest"),
            ("Neck2",  (0.0, -0.34, hip_z + 0.34), (0.0, -0.38, hip_z + 0.42), "Neck1"),
            ("Tail1",  (0.0,  0.14, hip_z + 0.07), (0.0,  0.34, hip_z + 0.04), "Pelvis"),
            ("Tail2",  (0.0,  0.34, hip_z + 0.04), (0.0,  0.54, hip_z + 0.04), "Tail1"),
            ("Tail3",  (0.0,  0.54, hip_z + 0.04), (0.0,  0.74, hip_z + 0.04), "Tail2"),
            ("Tail4",  (0.0,  0.74, hip_z + 0.04), (0.0,  0.93, hip_z + 0.04), "Tail3"),
            ("Tail5",  (0.0,  0.93, hip_z + 0.04), (0.0,  1.12, hip_z + 0.05), "Tail4"),
        ]
        arm_name = "RexyV10_SpineArm"
        torso_mesh_prefixes = ("Rexy_Torso", "Rexy_NeckV9", "Rexy_BellyPlate", "Rexy_BackScute", "Rexy_NeckScute", "Rexy_NeckCollar", "Rexy_TailCollar", "Rexy_HeadCollar", "Rexy_SaddleRim", "Rexy_BackStuds", "Rexy_ChestBelt", "Rexy_TailV9", "Rexy_TailScute", "Rexy_TailCut")
        sigma_f = 0.90
        neck_tip_bone = "Neck2"
        chest_bone = "Chest"
    else:
        spine_defs = [
            ("Pelvis", (0.0,  0.07, hip_z + 0.03), (0.0, -0.05, hip_z + 0.05), None),
            ("Spine1", (0.0, -0.05, hip_z + 0.05), (0.0, -0.17, hip_z + 0.08), "Pelvis"),
            ("Neck1",  (0.0, -0.17, hip_z + 0.08), (0.0, -0.24, hip_z + 0.14), "Spine1"),
            ("Neck2",  (0.0, -0.24, hip_z + 0.14), (0.0, -0.28, hip_z + 0.20), "Neck1"),
            ("Tail1",  (0.0,  0.07, hip_z + 0.03), (0.0,  0.24, hip_z + 0.03), "Pelvis"),
            ("Tail2",  (0.0,  0.24, hip_z + 0.03), (0.0,  0.43, hip_z + 0.04), "Tail1"),
            ("Tail3",  (0.0,  0.43, hip_z + 0.04), (0.0,  0.63, hip_z + 0.05), "Tail2"),
            ("Tail4",  (0.0,  0.63, hip_z + 0.05), (0.0,  0.78, hip_z + 0.06), "Tail3"),
        ]
        arm_name = "BlueV10_SpineArm"
        torso_mesh_prefixes = ("Blue_Torso", "Blue_NeckV9", "Blue_BackStuds", "Blue_BackSpine", "Blue_NeckSpine", "Blue_NeckCollar", "Blue_TailCollar", "Blue_TailV9", "Blue_TailSpine", "Blue_TailCut")
        sigma_f = 0.92
        neck_tip_bone = "Neck2"
        chest_bone = "Spine1"

    arm = _build_spine_chain_armature(arm_name, col, root, spine_defs)
    bnames = [sd[0] for sd in spine_defs]

    # Bind ALL torso/neck/tail/scute/saddle meshes to the single smooth spine Armature!
    # Reparent them directly under `root` (keeping world transform) so old Empty rotations don't double-apply!
    bound = []
    for ch in list(root.children_recursive):
        if ch.type == "MESH" and ch.name.startswith(torso_mesh_prefixes):
            _reparent_keep_transform(ch, root, bone_name=None)
            _bind_mesh_to_spine_smooth(ch, arm, bnames, sigma_factor=sigma_f)
            bound.append(ch.name)

    # Reparent rigid sculpted HEAD & ARMS through Z-up/-Y-forward aligned bone sockets!
    # Zero bone-axis hijack -> arms/RobotClaws/Chopsticks ALWAYS rotate cleanly forward!
    head_sock = _attach_via_aligned_bone_socket(head, arm, neck_tip_bone, col)
    arm_l_key = "arm_l" if "arm_l" in dino else "wing_l"
    arm_r_key = "arm_r" if "arm_r" in dino else "wing_r"
    arm_l_sock = _attach_via_aligned_bone_socket(dino[arm_l_key], arm, chest_bone, col)
    arm_r_sock = _attach_via_aligned_bone_socket(dino[arm_r_key], arm, chest_bone, col)

    dino["spine_arm"] = arm
    dino["head_socket"] = head_sock
    dino["arm_l_socket"] = arm_l_sock
    dino["arm_r_socket"] = arm_r_sock
    dino["spine_bones"] = bnames
    dino["bound_meshes"] = bound
    dino["kind_v10"] = kind
    return dino


def pose_curved_body_v10(
    dino: dict,
    frame: int,
    t_s: float,
    arch_pitch: float = 0.0,
    side_curve_yaw: float = 0.0,
    twist_roll: float = 0.0,
    breath_amp: float = 2.6,
    tail_wave_amp: float = 11.0,
    tail_wave_freq: float = 5.2,
    head_yaw_lead: float = 0.0,
    head_pitch_lead: float = 0.0,
) -> None:
    """Apply natural C2-smooth organic S-curve bending across Pelvis -> Spine -> Chest -> Neck -> Tail!
    Positive `arch_pitch` bends chest/neck downward (crouch/lunge); negative arches up (roar/proud!).
    Positive `side_curve_yaw` sweeps the entire torso, neck & tail cleanly in one continuous S-wave!
    """
    arm = dino["spine_arm"]
    is_rexy = dino.get("kind_v10") == "rexy"
    breath = math.sin(t_s * 3.1) * breath_amp

    def _kb(bn: str, rx: float, ry: float, rz: float) -> None:
        pb = arm.pose.bones[bn]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)

    if is_rexy:
        # Smooth organic bend distribution across torso + neck (NO hinge break!)
        _kb("Pelvis", arch_pitch * 0.22 + breath * 0.35, twist_roll * 0.20, side_curve_yaw * 0.14)
        _kb("Spine1", arch_pitch * 0.28 + breath * 0.45, twist_roll * 0.30, side_curve_yaw * 0.24)
        _kb("Chest",  arch_pitch * 0.26 + breath * 0.55, twist_roll * 0.35, side_curve_yaw * 0.28)
        _kb("Neck1",  arch_pitch * 0.28 + head_pitch_lead * 0.45 - breath * 0.35, twist_roll * 0.15, side_curve_yaw * 0.24 + head_yaw_lead * 0.42)
        _kb("Neck2",  arch_pitch * 0.24 + head_pitch_lead * 0.55 - breath * 0.25, 0.0, side_curve_yaw * 0.18 + head_yaw_lead * 0.58)
        # Travelling sinusoidal counter-wave down 5 tail bones!
        for ti in range(1, 6):
            phase = t_s * tail_wave_freq - ti * 0.72
            yaw_t = -side_curve_yaw * (0.20 + 0.08 * ti) + (tail_wave_amp * (0.55 + 0.18 * ti)) * math.sin(phase)
            pit_t = -arch_pitch * 0.12 + (tail_wave_amp * 0.28) * math.cos(phase * 0.85)
            _kb(f"Tail{ti}", pit_t, 0.0, yaw_t)
    else:
        _kb("Pelvis", arch_pitch * 0.24 + breath * 0.4, twist_roll * 0.25, side_curve_yaw * 0.18)
        _kb("Spine1", arch_pitch * 0.32 + breath * 0.5, twist_roll * 0.35, side_curve_yaw * 0.28)
        _kb("Neck1",  arch_pitch * 0.28 + head_pitch_lead * 0.48, twist_roll * 0.2, side_curve_yaw * 0.26 + head_yaw_lead * 0.44)
        _kb("Neck2",  arch_pitch * 0.22 + head_pitch_lead * 0.52, 0.0, side_curve_yaw * 0.18 + head_yaw_lead * 0.56)
        for ti in range(1, 5):
            phase = t_s * (tail_wave_freq * 1.25) - ti * 0.78
            yaw_t = -side_curve_yaw * (0.22 + 0.10 * ti) + (tail_wave_amp * (0.65 + 0.22 * ti)) * math.sin(phase)
            pit_t = -arch_pitch * 0.14 + (tail_wave_amp * 0.30) * math.cos(phase * 0.8)
            _kb(f"Tail{ti}", pit_t, 0.0, yaw_t)


def attach_curved_neck_bukit_v10(bukit: dict, col: bpy.types.Collection) -> dict:
    """Add a 3-bone curved neck spine to Bukit-Saurus using an aligned head socket (zero shear/disconnect!)."""
    bpy.context.view_layer.update()
    neck_piv = bukit["neck"]
    spine_defs = [
        ("BN1", (0.00,  0.00, 0.00), (0.29, -0.34, 0.07), None),
        ("BN2", (0.29, -0.34, 0.07), (0.58, -0.68, 0.15), "BN1"),
        ("BN3", (0.58, -0.68, 0.15), (0.86, -1.02, 0.22), "BN2"),
    ]
    arm = _build_spine_chain_armature("BukitV10_NeckArm", col, neck_piv, spine_defs)
    bnames = [sd[0] for sd in spine_defs]
    for ch in list(neck_piv.children_recursive):
        if ch.type == "MESH" and ch.name.startswith(("BukitNeck", "Bukit_NeckScute", "Bukit_NeckCollar")):
            _bind_mesh_to_spine_smooth(ch, arm, bnames, sigma_factor=0.95)
    head_sock = _attach_via_aligned_bone_socket(bukit["head"], arm, "BN3", col)
    bukit["neck_arm"] = arm
    bukit["head_socket"] = head_sock
    return bukit
