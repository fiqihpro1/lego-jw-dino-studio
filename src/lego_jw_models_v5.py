"""V5 Cinema-Grade Hard-Surface Sculpted Official LEGO Jurassic World Characters (Boolean Eye Cavities, 3D Look-At Eyes, 3-Joint Legs!)."""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

from src.config import P, PLATE_H
from src.lego_bricks import place_brick
from src.lego_characters import _new_collection, _new_empty, _set_vis_recursive
from src.lego_jurassic_dinosaurs import (
    _add_back_stud_saddle,
    _add_bevel,
    _add_molded_tooth,
    _add_subsurf,
    _add_toy_joint_socket,
    _assign_side_uv,
    _build_lego_ranger_minifig_v4,
    _build_lofted_mold,
    _build_props_and_animals_v4,
    _smooth_mesh,
)
from src.lego_jurassic_materials import _load_image_cached, get_lego_abs_mat

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_DIR_V5 = PROJECT_ROOT / "textures_v5"


def _get_v5_printed_mat(name: str, filename: str, roughness: float = 0.19, coat: float = 0.34) -> bpy.types.Material:
    """Load a crisp 2K V5 texture onto the official satin-gloss ABS plastic shader (with micro-grain + AO crevices)."""
    key = f"V5_PRINT_{name}"
    existing = bpy.data.materials.get(key)
    if existing is not None:
        return existing

    img = _load_image_cached(TEX_DIR_V5 / filename, colorspace="sRGB")
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (660, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, 120)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-320, 180)
    tex.image = img
    tex.extension = "EXTEND"

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-300, -40)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.055

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (40, 140)
    mix_ao.inputs[0].default_value = 0.32

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-340, -240)
    noise.inputs["Scale"].default_value = 440.0
    noise.inputs["Detail"].default_value = 4.0

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-100, -180)
    mr.inputs["From Min"].default_value = 0.30
    mr.inputs["From Max"].default_value = 0.70
    mr.inputs["To Min"].default_value = max(0.08, roughness - 0.03)
    mr.inputs["To Max"].default_value = min(0.42, roughness + 0.04)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-40, -340)
    bump.inputs["Strength"].default_value = 0.013
    bump.inputs["Distance"].default_value = 0.002

    bsdf.inputs["IOR"].default_value = 1.49
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.025
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.012

    nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _apply_modifiers_on_obj(obj: bpy.types.Object) -> None:
    """Safely evaluate and bake modifier stack (SubSurf + Boolean + Voxel Remesh + Smooth) onto `obj`'s mesh in Blender 5.3."""
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    new_me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=False, depsgraph=deps)
    old_me = obj.data
    obj.modifiers.clear()
    obj.data = new_me
    if old_me and old_me.users == 0:
        bpy.data.meshes.remove(old_me)


def _project_planar_side_uv_on_mesh(me: bpy.types.Mesh, axis_u: str = "Y", axis_v: str = "Z") -> None:
    """Project crisp symmetric side-view planar UVs onto a baked remeshed hard-surface LEGO part."""
    bm = bmesh.new()
    bm.from_mesh(me)
    _assign_side_uv(bm, axis_u=axis_u, axis_v=axis_v, flip_u=False)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)


def _make_cutter_ellipsoid(name: str, loc: tuple[float, float, float], radii: tuple[float, float, float], rot_deg=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=1.0)
    for v in bm.verts:
        v.co.x *= radii[0]
        v.co.y *= radii[1]
        v.co.z *= radii[2]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(loc)
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _build_sculpted_lego_skull(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mat_skin: bpy.types.Material,
    scale_x: float,
    scale_y: float,
    scale_z: float,
    eye_loc: tuple[float, float, float],
    eye_radii: tuple[float, float, float],
    nostril_loc: tuple[float, float, float],
    is_raptor: bool = False,
) -> bpy.types.Object:
    """Build a TRUE sculpted official LEGO Jurassic World dinosaur upper skull!
    Features: flat-topped stepped nasal bridge, overhanging supraorbital brow hoods,
    crisp flat mouth parting plane, Boolean-carved concave 3D eye sockets & nostril pits,
    and smooth injection-molded plastic fillets via Voxel Remesh + Smooth!
    """
    bm = bmesh.new()
    # Sculpted 8-point octagonal cross-sections (flat top bridge, crisp upper brow ridge bevel,
    # sloped cheek plane, flat mouth seam bottom!) — NOT a round sausage!
    # Station = (y_pos, half_w_top, half_w_mid, half_w_bot, z_bot, z_mid, z_top)
    if is_raptor:
        # Sleek, agile, wedge-faceted LEGO Velociraptor Blue skull (matching 12:26 screenshot!)
        stations = [
            (-0.34, 0.018, 0.036, 0.030, 0.012, 0.042, 0.068),  # Rounded wedge snout tip
            (-0.27, 0.028, 0.056, 0.048, 0.004, 0.052, 0.095),  # Nostril bridge
            (-0.18, 0.038, 0.072, 0.064, 0.002, 0.065, 0.118),  # Pre-orbital slope
            (-0.09, 0.056, 0.088, 0.074, 0.002, 0.082, 0.146),  # Prominent overhanging brow hood!
            (-0.01, 0.054, 0.086, 0.076, 0.004, 0.078, 0.140),  # Rear orbital cranium
            (0.06,  0.038, 0.068, 0.060, 0.010, 0.064, 0.116),  # Neck transition dome
        ]
    else:
        # Iconic bold angular LEGO Jurassic Park T-Rex (98158) skull!
        stations = [
            (-0.46, 0.042, 0.068, 0.060, 0.018, 0.074, 0.125),  # Broad blunt T-Rex snout tip
            (-0.37, 0.058, 0.098, 0.088, 0.004, 0.092, 0.165),  # Stepped nasal bridge + nostrils
            (-0.22, 0.072, 0.122, 0.112, 0.002, 0.106, 0.192),  # Mid-snout flat cheek plane
            (-0.08, 0.102, 0.156, 0.136, 0.002, 0.126, 0.242),  # Prominent flared T-Rex brow ridge!
            (0.06,  0.098, 0.152, 0.138, 0.006, 0.120, 0.228),  # Muscular rear skull
            (0.16,  0.068, 0.116, 0.104, 0.016, 0.096, 0.184),  # Occipital dome
        ]

    rings = []
    for y_p, wt, wm, wb, zb, zm, zt in stations:
        y = y_p * scale_y
        # 8-vertex symmetric faceted toy profile (clockwise from top-right)
        pts = [
            (wt * scale_x, y, zt * scale_z),          # 0: top-right nasal ridge
            (wm * scale_x, y, (zm + zt) * 0.52 * scale_z),  # 1: upper-right brow flare
            (wm * scale_x, y, zm * scale_z),          # 2: mid-right cheek
            (wb * scale_x, y, zb * scale_z),          # 3: bottom-right jaw rim
            (-wb * scale_x, y, zb * scale_z),         # 4: bottom-left jaw rim
            (-wm * scale_x, y, zm * scale_z),         # 5: mid-left cheek
            (-wm * scale_x, y, (zm + zt) * 0.52 * scale_z), # 6: upper-left brow flare
            (-wt * scale_x, y, zt * scale_z),         # 7: top-left nasal ridge
        ]
        rings.append([bm.verts.new(p) for p in pts])

    for si in range(len(rings) - 1):
        r0, r1 = rings[si], rings[si + 1]
        for i in range(8):
            ni = (i + 1) % 8
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    # Close front snout & rear cranium caps cleanly
    for end_r, flp in ((rings[0], True), (rings[-1], False)):
        ctr = sum((v.co for v in end_r), Vector((0, 0, 0))) / len(end_r)
        ctr.y += (-0.025 if flp else 0.025) * scale_y
        cv = bm.verts.new(ctr)
        for i in range(8):
            ni = (i + 1) % 8
            bm.faces.new((end_r[ni], end_r[i], cv) if flp else (end_r[i], end_r[ni], cv))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)

    # 1. Subdivide cage smoothly first while keeping crisp angular brow & jaw flats
    sub = obj.modifiers.new("Sub", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    _apply_modifiers_on_obj(obj)

    # 2. Carve TRUE deep concave 3D Eye Sockets, Nostril Pits, and Upper Mouth Palate via Boolean!
    cutters = []
    ex, ey, ez = eye_loc
    erx, ery, erz = eye_radii
    for sgn, tag in ((1.0, "L"), (-1.0, "R")):
        # Deep slanted orbital cavity right under overhanging brow ridge!
        c_eye = _make_cutter_ellipsoid(
            f"_CutEye_{name}_{tag}",
            (sgn * ex, ey, ez),
            (erx, ery, erz),
            rot_deg=(12.0, 0.0, sgn * 16.0),
        )
        cutters.append(c_eye)
        # Concave nostril pit near snout tip
        nx, ny, nz = nostril_loc
        c_nos = _make_cutter_ellipsoid(
            f"_CutNos_{name}_{tag}",
            (sgn * nx, ny, nz),
            (0.020 * scale_x, 0.026 * scale_y, 0.016 * scale_z),
            rot_deg=(0.0, 0.0, sgn * 18.0),
        )
        cutters.append(c_nos)

    # Concave upper mouth palate hollow so open mouth shows deep interior depth!
    c_pal = _make_cutter_ellipsoid(
        f"_CutPal_{name}",
        (0.0, -0.22 * scale_y if not is_raptor else -0.15 * scale_y, -0.012 * scale_z),
        (0.095 * scale_x if not is_raptor else 0.050 * scale_x, 0.22 * scale_y if not is_raptor else 0.16 * scale_y, 0.058 * scale_z if not is_raptor else 0.036 * scale_z),
    )
    cutters.append(c_pal)

    for ci, cut in enumerate(cutters):
        bm_mod = obj.modifiers.new(f"Bool_{ci}", "BOOLEAN")
        bm_mod.operation = "DIFFERENCE"
        bm_mod.solver = "EXACT"
        bm_mod.object = cut
    _apply_modifiers_on_obj(obj)

    for cut in cutters:
        cm = cut.data
        bpy.data.objects.remove(cut, do_unlink=True)
        if cm and cm.users == 0:
            bpy.data.meshes.remove(cm)

    # 3. Injection-molded plastic fillet pass: Voxel Remesh + Smooth gives studio-grade rounded socket rims!
    rm = obj.modifiers.new("Remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = 0.0046 if is_raptor else 0.0062
    rm.use_smooth_shade = True
    sm = obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.55
    sm.iterations = 4
    _apply_modifiers_on_obj(obj)

    # 4. Crisp symmetric side-projected UV map & satin ABS material!
    _project_planar_side_uv_on_mesh(obj.data, axis_u="Y", axis_v="Z")
    obj.data.materials.clear()
    obj.data.materials.append(mat_skin)
    obj.parent = parent
    return obj


def _build_3d_eyeball_and_lids(
    prefix: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    radius: float,
    side_sign: int,
    mat_eye: bpy.types.Material,
    mat_lid: bpy.types.Material,
    yaw_out_deg: float = 68.0,
) -> dict:
    """Seat a REAL 3D rotating glossy reptilian eyeball + curved 3D upper & lower eyelids inside the carved socket!"""
    socket = _new_empty(f"{prefix}_Socket", col, loc=loc, parent=parent)
    # Default outward glance angle (faces forward-and-outward ~68° from -Y!)
    socket.rotation_euler = (0.0, 0.0, math.radians(side_sign * yaw_out_deg))

    # Rotating 3D Eyeball pivot (animates independently for eye-leads-head acting!)
    eye_piv = _new_empty(f"{prefix}_BallPiv", col, loc=(0, 0, 0), parent=socket)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=radius)
    # Spherical equirectangular UV centered so u=0.5, v=0.5 faces straight -Y (forward out of socket!)
    uv_l = bm.loops.layers.uv.verify()
    for face in bm.faces:
        for lp in face.loops:
            co = lp.vert.co
            r_len = max(1e-6, co.length)
            ang_h = math.atan2(co.x, -co.y)
            ang_v = math.asin(max(-1.0, min(1.0, co.z / r_len)))
            lp[uv_l].uv = (0.5 + ang_h / (2.0 * math.pi), 0.5 + ang_v / math.pi)
    me = bpy.data.meshes.new(f"{prefix}_Eyeball")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_eye)
    ball = bpy.data.objects.new(f"{prefix}_Eyeball", me)
    col.objects.link(ball)
    ball.parent = eye_piv

    # Curved 3D Upper & Lower Eyelid Shells wrapping cleanly around eyeball (rotate around X to blink/squint/widen!)
    def _make_hemisphere_lid(lname: str, is_upper: bool) -> bpy.types.Object:
        lpiv = _new_empty(lname, col, loc=(0, 0, 0), parent=socket)
        bm_l = bmesh.new()
        bmesh.ops.create_uvsphere(bm_l, u_segments=20, v_segments=12, radius=radius * 1.13)
        to_del = [v for v in bm_l.verts if (v.co.z < -0.002 if is_upper else v.co.z > 0.002)]
        bmesh.ops.delete(bm_l, geom=to_del, context="VERTS")
        me_l = bpy.data.meshes.new(f"{lname}_Mesh")
        bm_l.to_mesh(me_l)
        bm_l.free()
        _smooth_mesh(me_l)
        me_l.materials.append(mat_lid)
        lo = bpy.data.objects.new(f"{lname}_Mesh", me_l)
        col.objects.link(lo)
        lo.parent = lpiv
        sol = lo.modifiers.new("Solid", "SOLIDIFY")
        sol.thickness = radius * 0.14
        return lpiv

    lid_u = _make_hemisphere_lid(f"{prefix}_LidU", is_upper=True)
    lid_d = _make_hemisphere_lid(f"{prefix}_LidD", is_upper=False)
    # Default alert resting eyelid angles: upper tilted back (-34°), lower tilted down (+44°) -> crisp reptilian eye opening!
    lid_u.rotation_euler = (math.radians(-34.0), 0.0, 0.0)
    lid_d.rotation_euler = (math.radians(44.0), 0.0, 0.0)
    return {"socket": socket, "ball": eye_piv, "lid_u": lid_u, "lid_d": lid_d}


def _build_chunky_lego_leg_part(
    name: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    stations: list[tuple[tuple[float, float, float], float, float]],
    mat: bpy.types.Material,
    flat_outer_x: float = 0.0,
) -> bpy.types.Object:
    """Build an angular, beveled, muscular official LEGO dinosaur thigh/shin piece (NOT a round tube!)."""
    bm = bmesh.new()
    rings = []
    # 8-vertex beveled-box cross section with sharp flat side planes (authentic LEGO molded limb geometry!)
    for (cx, cy, cz), rx, ry in stations:
        pts = [
            (cx + rx * 0.85, cy - ry, cz),
            (cx + rx,        cy - ry * 0.68, cz),
            (cx + rx,        cy + ry * 0.68, cz),
            (cx + rx * 0.85, cy + ry, cz),
            (cx - rx * 0.85, cy + ry, cz),
            (cx - rx,        cy + ry * 0.68, cz),
            (cx - rx,        cy - ry * 0.68, cz),
            (cx - rx * 0.85, cy - ry, cz),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    for si in range(len(rings) - 1):
        r0, r1 = rings[si], rings[si + 1]
        for i in range(8):
            ni = (i + 1) % 8
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    for end_r, flp in ((rings[0], True), (rings[-1], False)):
        ctr = sum((v.co for v in end_r), Vector((0, 0, 0))) / len(end_r)
        cv = bm.verts.new(ctr)
        for i in range(8):
            ni = (i + 1) % 8
            bm.faces.new((end_r[ni], end_r[i], cv) if flp else (end_r[i], end_r[ni], cv))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _assign_side_uv(bm, axis_u="Y", axis_v="Z")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.parent = parent
    _add_subsurf(obj, levels=2)
    return obj


def _build_chunky_3toe_foot(
    prefix: str,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    scale: float,
    mat_skin: bpy.types.Material,
    mat_claw: bpy.types.Material,
    sickle_inner: bool = False,
    side_sign: int = 1,
) -> bpy.types.Object:
    """Build official LEGO Jurassic World chunky splayed 3-toed foot (origin at ankle joint, sole flush at z = -0.08*scale!)."""
    ankle_piv = _new_empty(f"{prefix}_Ankle", col, loc=(0, 0, 0), parent=parent)

    # Chunky beveled heel + ankle joint block (sole at z = -0.08 * scale)
    bm_h = bmesh.new()
    bmesh.ops.create_cube(bm_h, size=1.0, matrix=Matrix.Translation((0, -0.015 * scale, -0.036 * scale)) @ Matrix.Diagonal((0.155 * scale, 0.175 * scale, 0.084 * scale, 1.0)))
    me_h = bpy.data.meshes.new(f"{prefix}_Heel")
    bm_h.to_mesh(me_h)
    bm_h.free()
    me_h.materials.append(mat_skin)
    ho = bpy.data.objects.new(f"{prefix}_Heel", me_h)
    col.objects.link(ho)
    ho.parent = ankle_piv
    _add_bevel(ho, width=0.012 * scale, segments=2)

    # 3 bold sculpted LEGO toes splayed cleanly with clear gaps + thick curved glossy black claws (matching 12:26!)
    toes = [
        (-0.072 * scale, -0.118 * scale, 26.0, 0.048 * scale, 0.145 * scale),
        (0.0,            -0.142 * scale, 0.0,  0.056 * scale, 0.170 * scale),
        (0.072 * scale,  -0.118 * scale, -26.0, 0.048 * scale, 0.145 * scale),
    ]
    for ti, (tx, ty, yaw, tw, tl) in enumerate(toes):
        is_sickle = sickle_inner and ((side_sign > 0 and ti == 0) or (side_sign < 0 and ti == 2))
        bm_t = bmesh.new()
        bmesh.ops.create_cube(bm_t, size=1.0, matrix=Matrix.Diagonal((tw, tl, 0.062 * scale, 1.0)))
        me_t = bpy.data.meshes.new(f"{prefix}_Toe{ti}")
        bm_t.to_mesh(me_t)
        bm_t.free()
        me_t.materials.append(mat_skin)
        to = bpy.data.objects.new(f"{prefix}_Toe{ti}", me_t)
        to.location = Vector((tx, ty, -0.048 * scale + (0.022 * scale if is_sickle else 0.0)))
        to.rotation_euler = (math.radians(-22.0 if is_sickle else 0.0), 0.0, math.radians(yaw))
        col.objects.link(to)
        to.parent = ankle_piv
        _add_bevel(to, width=0.009 * scale, segments=2)

        # Bold curved wedge glossy black claw sitting seamlessly on toe tip!
        bm_c = bmesh.new()
        bmesh.ops.create_cone(
            bm_c, cap_ends=True, cap_tris=False, segments=12,
            radius1=tw * 0.54, radius2=tw * 0.08,
            depth=(0.105 if is_sickle else 0.076) * scale,
            matrix=Matrix.Rotation(math.radians(-70.0 if not is_sickle else -46.0), 4, "X"),
        )
        me_c = bpy.data.meshes.new(f"{prefix}_Claw{ti}")
        bm_c.to_mesh(me_c)
        bm_c.free()
        _smooth_mesh(me_c)
        me_c.materials.append(mat_claw)
        co = bpy.data.objects.new(f"{prefix}_Claw{ti}", me_c)
        co.location = Vector((0.0, -tl * 0.54, -0.008 * scale + (0.022 * scale if is_sickle else 0.0)))
        col.objects.link(co)
        co.parent = to

    return ankle_piv


def set_dino_mood_v5(dino: dict, mood: str, frame: int | None = None, look_yaw_deg: float = 0.0, look_pitch_deg: float = 0.0) -> None:
    """Drive REAL 3D eyelids & rotating 3D reptilian eyeballs for natural Pixar / LEGO-movie facial acting!"""
    # (upper_lid_rot_x, lower_lid_rot_x) -> more negative upper = wider open; positive upper = squint/close!
    presets = {
        "fierce": (-24.0, 38.0),
        "alert": (-42.0, 48.0),
        "confused": (-18.0, 42.0),   # asymmetric applied below!
        "shock": (-60.0, 62.0),
        "angry": (-14.0, 26.0),
        "smug": (-12.0, 28.0),
        "doom": (-62.0, 60.0),
        "blink": (6.0, 4.0),
        "none": (-64.0, 64.0),
    }
    u_base, d_base = presets.get(mood, (-34.0, 44.0))
    for tag, sgn in (("L", 1), ("R", -1)):
        ed = dino["eyes_3d"][tag]
        ul = u_base + (-18.0 if (mood == "confused" and tag == "L") else (10.0 if (mood == "confused" and tag == "R") else 0.0))
        dl = d_base
        ed["lid_u"].rotation_euler = (math.radians(ul), 0.0, 0.0)
        ed["lid_d"].rotation_euler = (math.radians(dl), 0.0, 0.0)
        ed["ball"].rotation_euler = (math.radians(look_pitch_deg), 0.0, math.radians(look_yaw_deg))
        if frame is not None:
            ed["lid_u"].keyframe_insert(data_path="rotation_euler", frame=frame)
            ed["lid_d"].keyframe_insert(data_path="rotation_euler", frame=frame)
            ed["ball"].keyframe_insert(data_path="rotation_euler", frame=frame)


def _build_rexy_trex_v5(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Cinema-Grade Official Sculpted LEGO Jurassic Park T-Rex ('Rexy' 98158 with 3D Eye Cavities & 3-Joint Legs!)."""
    mat_body = _get_v5_printed_mat("RexyBodyV5", "rexy_v5_body.png", roughness=0.20, coat=0.32)
    mat_head = _get_v5_printed_mat("RexyHeadV5", "rexy_v5_head.png", roughness=0.19, coat=0.34)
    mat_thigh = _get_v5_printed_mat("RexyThighV5", "rexy_v5_thigh.png", roughness=0.20, coat=0.32)
    mat_eye = _get_v5_printed_mat("RexyEyeV5", "eye_rexy.png", roughness=0.07, coat=0.65)
    mat_brown = get_lego_abs_mat("RexyBrownV5", (0.27, 0.19, 0.11), roughness=0.20, coat=0.32)
    mat_dark = get_lego_abs_mat("RexyDarkV5", (0.12, 0.08, 0.05), roughness=0.22, coat=0.24)
    mat_cream = get_lego_abs_mat("RexyCreamV5", (0.70, 0.58, 0.40), roughness=0.21, coat=0.28)
    mat_claw = get_lego_abs_mat("ClawBlackV5", (0.03, 0.03, 0.04), roughness=0.12, coat=0.50)
    mat_tooth = get_lego_abs_mat("ToothIvoryV5", (0.90, 0.88, 0.80), roughness=0.15, coat=0.40)
    mat_tongue = get_lego_abs_mat("TonguePinkV5", (0.68, 0.24, 0.24), roughness=0.20, coat=0.42)
    mat_white = get_lego_abs_mat("PopWhiteV5", (0.94, 0.94, 0.92), roughness=0.12, coat=0.45)
    mat_yellow = get_lego_abs_mat("ClawYellowV5", (0.88, 0.66, 0.10), roughness=0.18, coat=0.36)
    mat_silver = get_lego_abs_mat("TechnicSilverV5", (0.58, 0.60, 0.64), roughness=0.22, coat=0.28, metallic=0.84)
    mat_red = get_lego_abs_mat("ClawRedV5", (0.74, 0.14, 0.12), roughness=0.18, coat=0.36)

    root = _new_empty("TRex_Root", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)
    hip_z = 0.60
    body = _new_empty("TRex_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    # 1. Sculpted Official LEGO T-Rex Torso (broad flat upper back with recessed 2x4 stud saddle + keel chest!)
    torso_st = [
        ((0.0, -0.34, 0.22), 0.125, 0.145, 0.24),
        ((0.0, -0.22, 0.20), 0.188, 0.195, 0.28),
        ((0.0, -0.06, 0.14), 0.212, 0.210, 0.30),
        ((0.0, 0.10, 0.07),  0.206, 0.198, 0.28),
        ((0.0, 0.25, 0.04),  0.162, 0.156, 0.24),
        ((0.0, 0.35, 0.03),  0.118, 0.116, 0.18),
    ]
    _build_lofted_mold("Rexy_TorsoV5", col, torso_st, mat_body, parent=body, uv_axes=("Y", "Z"))
    _add_back_stud_saddle("Rexy_BackStuds", col, body, loc=(0.0, 0.01, 0.32), rot_x_deg=-22.0, cols_x=2, rows_y=4, stud_pitch=0.058, mat=mat_brown)

    # 2. Chunky Angular 3-Joint Molded Dinosaur Legs (Hip -> Knee -> Ankle -> Chunky 3-Toed Foot!)
    # Exact grounding check: hip_z(0.60) + knee(-0.23) + ankle(-0.278) + foot_sole(-0.092) = 0.000m FLUSH!
    legs, knees, ankles = {}, {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(f"TRex_Leg_{tag}", col, loc=(sx * 0.205, 0.04, hip_z), parent=root)
        _add_toy_joint_socket(f"Rexy_HipJoint_{tag}", col, loc=(sx * 0.058, 0.0, 0.0), radius=0.098, depth=0.062, mat_outer=mat_brown, mat_pin=mat_dark, parent=leg_piv, axis="X")

        thigh_st = [
            ((0.0, 0.04,  0.09), 0.078, 0.125),
            ((0.0, 0.01, -0.02), 0.102, 0.158),
            ((0.0, -0.05, -0.14), 0.088, 0.122),
            ((0.0, -0.07, -0.24), 0.074, 0.088),
        ]
        _build_chunky_lego_leg_part(f"Rexy_ThighV5_{tag}", col, leg_piv, thigh_st, mat_thigh)

        knee_piv = _new_empty(f"TRex_Knee_{tag}", col, loc=(0.0, -0.06, -0.23), parent=leg_piv)
        shin_st = [
            ((0.0, 0.00,  0.02), 0.072, 0.085),
            ((0.0, 0.07, -0.11), 0.066, 0.078),
            ((0.0, 0.06, -0.22), 0.060, 0.072),
            ((0.0, 0.01, -0.28), 0.066, 0.078),
        ]
        _build_chunky_lego_leg_part(f"Rexy_ShinV5_{tag}", col, knee_piv, shin_st, mat_brown)

        ankle_piv = _build_chunky_3toe_foot(f"Rexy_FootV5_{tag}", col, knee_piv, scale=1.15, mat_skin=mat_brown, mat_claw=mat_claw, sickle_inner=False, side_sign=sx)
        ankle_piv.location = Vector((0.0, 0.01, -0.278))
        legs[tag], knees[tag], ankles[tag] = leg_piv, knee_piv, ankle_piv

    # 3. Sculpted Muscular Neck + TRUE Hard-Surface Boolean-Socketed LEGO Rexy Skull!
    neck = _new_empty("TRex_Neck", col, loc=(0.0, -0.24, 0.24), parent=body)
    neck_st = [
        ((0.0, 0.06, -0.02), 0.132, 0.136, 0.24),
        ((0.0, -0.04, 0.08), 0.124, 0.126, 0.26),
        ((0.0, -0.14, 0.17), 0.118, 0.120, 0.26),
    ]
    _build_lofted_mold("Rexy_NeckV5", col, neck_st, mat_body, parent=neck, uv_axes=("Y", "Z"))

    head = _new_empty("TRex_Head", col, loc=(0.0, -0.13, 0.17), parent=neck)
    _build_sculpted_lego_skull(
        "Rexy_SkullV5", col, head, mat_head,
        scale_x=1.0, scale_y=1.0, scale_z=1.0,
        eye_loc=(0.146, -0.095, 0.174),
        eye_radii=(0.056, 0.064, 0.052),
        nostril_loc=(0.072, -0.385, 0.126),
        is_raptor=False,
    )

    # Real 3D Rotating Glossy Yellow Slit Eyeballs + Animated 3D Eyelids seated inside carved sockets!
    eyes_3d = {}
    for tag, sx in (("L", 1), ("R", -1)):
        eyes_3d[tag] = _build_3d_eyeball_and_lids(
            f"RexyEye3D_{tag}", col, head,
            loc=(sx * 0.116, -0.098, 0.170),
            radius=0.044, side_sign=sx,
            mat_eye=mat_eye, mat_lid=mat_brown, yaw_out_deg=66.0,
        )

    # Crisp Sculpted Upper Teeth Row (tucked cleanly into gumline!) + 1 Detachable Loose Fang!
    tooth_coords = [
        (-0.098, -0.18, 0.020, False), (-0.092, -0.25, 0.022, False), (-0.080, -0.32, 0.024, False),
        (-0.060, -0.38, 0.026, True),  (0.060, -0.38, 0.026, False), (0.080, -0.32, 0.024, False),
        (0.092, -0.25, 0.022, False),  (0.098, -0.18, 0.020, False),
        (-0.028, -0.43, 0.030, False), (0.028, -0.43, 0.030, False),
    ]
    loose_tooth = None
    for ti, (tx, ty, tz, is_loose) in enumerate(tooth_coords):
        t_obj = _add_molded_tooth(
            "TRex_LooseTooth" if is_loose else f"RexyToothU_{ti}",
            col, loc=(tx, ty, tz), radius=0.015, height=0.052, mat=mat_tooth, parent=head, point_down=True,
        )
        if is_loose:
            loose_tooth = t_obj
    assert loose_tooth is not None

    # Hinged Sculpted Flat-Rim Lower Jaw + Glossy Coral-Pink Tongue + Lower Fangs!
    jaw = _new_empty("TRex_Jaw", col, loc=(0.0, 0.02, 0.008), parent=head)
    jaw_st = [
        ((0.0, -0.43, -0.024), 0.054, 0.032, 0.34),
        ((0.0, -0.31, -0.030), 0.086, 0.044, 0.36),
        ((0.0, -0.14, -0.036), 0.114, 0.052, 0.34),
        ((0.0, 0.02,  -0.028), 0.126, 0.056, 0.30),
        ((0.0, 0.09,  -0.014), 0.095, 0.044, 0.24),
    ]
    _build_lofted_mold("Rexy_JawV5", col, jaw_st, mat_cream, parent=jaw, uv_axes=("Y", "Z"))
    tongue_st = [
        ((0.0, -0.30, 0.004), 0.036, 0.014, 0.14),
        ((0.0, -0.15, 0.008), 0.060, 0.018, 0.14),
        ((0.0, -0.02, 0.010), 0.064, 0.020, 0.14),
    ]
    _build_lofted_mold("Rexy_TongueV5", col, tongue_st, mat_tongue, parent=jaw, subsurf=1)
    for ti, (tx, ty) in enumerate([(-0.074, -0.22), (-0.058, -0.32), (0.058, -0.32), (0.074, -0.22)]):
        _add_molded_tooth(f"RexyToothL_{ti}", col, loc=(tx, ty, 0.016), radius=0.013, height=0.040, mat=mat_tooth, parent=jaw, point_down=False)

    # Hilarious Cartoon Pop-Out Eyes for Chase Scene (hidden by default!)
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

    # 4. Tiny Molded 2-Finger Arms + Circular Shoulder Pin-Sockets + LEGO Technic Robot Grabber Claws!
    arms, claws = {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        arm_piv = _new_empty(f"TRex_Arm_{tag}", col, loc=(sx * 0.180, -0.22, 0.185), parent=body)
        _add_toy_joint_socket(f"Rexy_ShoulderJoint_{tag}", col, loc=(sx * 0.015, 0.0, 0.0), radius=0.038, depth=0.032, mat_outer=mat_brown, mat_pin=mat_dark, parent=arm_piv, axis="X")
        arm_st = [
            ((0.0, 0.01, 0.0), 0.028, 0.030, 0.24),
            ((0.0, -0.075, -0.022), 0.024, 0.026, 0.26),
            ((0.0, -0.145, -0.026), 0.020, 0.022, 0.26),
        ]
        _build_lofted_mold(f"Rexy_ArmV5_{tag}", col, arm_st, mat_brown, parent=arm_piv, n_ring=10, subsurf=1)
        for fi, fx in enumerate((-0.012, 0.012)):
            _add_molded_tooth(f"Rexy_FingerClaw_{tag}_{fi}", col, loc=(fx, -0.162, -0.030), radius=0.007, height=0.032, mat=mat_claw, parent=arm_piv, point_down=True)
        arms[tag] = arm_piv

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

    # 5. Smooth 5-Segment Tapered Banded Tail (+Y)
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
        st_t = [
            ((0.0, -0.02, 0.0), r0 * 0.94, r0, 0.22),
            ((0.0, length * 0.5, 0.01), (r0 + r1) * 0.47, (r0 + r1) * 0.50, 0.22),
            ((0.0, length + 0.02, 0.015), r1 * 0.94, r1, 0.18),
        ]
        _build_lofted_mold(f"Rexy_TailV5_{ti}", col, st_t, mat_body, parent=t_piv, n_ring=14, subsurf=2)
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


def _build_raptor_blue_v5(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build 1:1 Reference-Faithful Official Sculpted LEGO Velociraptor 'Blue' (Low Predatory Crouched Stance, Boolean Eye Sockets, 3D Look-At Eyes, Chunky 3-Toed Sickle Feet!)."""
    mat_body = _get_v5_printed_mat("BlueBodyV5", "blue_v5_body.png", roughness=0.19, coat=0.34)
    mat_head = _get_v5_printed_mat("BlueHeadV5", "blue_v5_head.png", roughness=0.18, coat=0.36)
    mat_thigh = _get_v5_printed_mat("BlueThighV5", "blue_v5_thigh.png", roughness=0.19, coat=0.34)
    mat_eye = _get_v5_printed_mat("BlueEyeV5", "eye_blue.png", roughness=0.07, coat=0.65)
    mat_teal = get_lego_abs_mat("BlueTealV5", (0.20, 0.48, 0.44), roughness=0.19, coat=0.34)
    mat_dark_teal = get_lego_abs_mat("BlueDarkTealV5", (0.08, 0.24, 0.22), roughness=0.21, coat=0.26)
    mat_cream = get_lego_abs_mat("BlueCreamV5", (0.78, 0.74, 0.58), roughness=0.20, coat=0.28)
    mat_claw = get_lego_abs_mat("ClawBlackV5", (0.03, 0.03, 0.04), roughness=0.12, coat=0.50)
    mat_tooth = get_lego_abs_mat("ToothIvoryV5", (0.90, 0.88, 0.80), roughness=0.15, coat=0.40)
    mat_shades = get_lego_abs_mat("ShadesBlackV5", (0.03, 0.03, 0.04), roughness=0.09, coat=0.58)
    mat_glint = get_lego_abs_mat("ShadesGlintV5", (0.96, 0.97, 0.98), roughness=0.10, coat=0.50)

    root = _new_empty("RaptorBlue_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    # Compact, low-slung predatory Raptor height (hip_z = 0.235m -> authentic 12:26 crouched proportions!)
    hip_z = 0.235
    body = _new_empty("RaptorBlue_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    # 1. Compact Horizontal Predatory Raptor Torso with Broad Cream Keel Chest & Back Studs!
    b_st = [
        ((0.0, -0.22, 0.065), 0.068, 0.078, 0.24),
        ((0.0, -0.10, 0.055), 0.096, 0.098, 0.26),
        ((0.0, 0.04,  0.035), 0.098, 0.094, 0.26),
        ((0.0, 0.17,  0.025), 0.072, 0.068, 0.22),
    ]
    _build_lofted_mold("Blue_TorsoV5", col, b_st, mat_body, parent=body, uv_axes=("Y", "Z"))
    _add_back_stud_saddle("Blue_BackStuds", col, body, loc=(0.0, 0.0, 0.132), rot_x_deg=-10.0, cols_x=1, rows_y=2, stud_pitch=0.044, mat=mat_teal)

    # 2. Chunky Muscular Crouched 3-Joint Raptor Legs (Hip -> Knee -> Ankle -> Big Splayed Sickle-Clawed Feet!)
    # Grounding math: hip_z(0.235) + knee(-0.088) + ankle(-0.089) + sole(-0.058) = 0.000m FLUSH!
    legs, knees, ankles = {}, {}, {}
    for tag, sx in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(f"RaptorBlue_Leg{tag}", col, loc=(sx * 0.098, 0.02, hip_z), parent=root)
        _add_toy_joint_socket(f"Blue_HipJoint_{tag}", col, loc=(sx * 0.024, 0.0, 0.0), radius=0.054, depth=0.034, mat_outer=mat_teal, mat_pin=mat_dark_teal, parent=leg_piv, axis="X")

        th_st = [
            ((0.0,  0.02,  0.052), 0.040, 0.068),
            ((0.0, -0.02, -0.020), 0.048, 0.078),
            ((0.0, -0.055, -0.088), 0.038, 0.054),
        ]
        _build_chunky_lego_leg_part(f"Blue_ThighV5_{tag}", col, leg_piv, th_st, mat_thigh)

        knee_piv = _new_empty(f"RaptorBlue_Knee{tag}", col, loc=(0.0, -0.052, -0.088), parent=leg_piv)
        sh_st = [
            ((0.0, 0.00,  0.014), 0.036, 0.048),
            ((0.0, 0.048, -0.046), 0.032, 0.042),
            ((0.0, 0.028, -0.092), 0.036, 0.046),
        ]
        _build_chunky_lego_leg_part(f"Blue_ShinV5_{tag}", col, knee_piv, sh_st, mat_teal)

        ankle_piv = _build_chunky_3toe_foot(f"Blue_FootV5_{tag}", col, knee_piv, scale=0.72, mat_skin=mat_teal, mat_claw=mat_claw, sickle_inner=True, side_sign=sx)
        ankle_piv.location = Vector((0.0, 0.026, -0.089))
        legs[tag], knees[tag], ankles[tag] = leg_piv, knee_piv, ankle_piv

    # 3. Sculpted Muscular 3-Fingered Raptor Forearms tucked naturally under chest!
    arm_l = _new_empty("RaptorBlue_ArmL", col, loc=(0.096, -0.14, 0.045), parent=body)
    arm_r = _new_empty("RaptorBlue_ArmR", col, loc=(-0.096, -0.14, 0.045), parent=body)
    for ap, tag, sx in ((arm_l, "L", 1), (arm_r, "R", -1)):
        _add_toy_joint_socket(f"Blue_ShJoint_{tag}", col, loc=(sx * 0.012, 0.0, 0.0), radius=0.028, depth=0.024, mat_outer=mat_teal, mat_pin=mat_dark_teal, parent=ap, axis="X")
        a_st = [
            ((0.0, 0.0, 0.0), 0.024, 0.026, 0.24),
            ((0.0, -0.068, -0.048), 0.020, 0.022, 0.26),
            ((0.0, -0.138, -0.042), 0.024, 0.024, 0.28),
        ]
        _build_lofted_mold(f"Blue_ArmV5_{tag}", col, a_st, mat_teal, parent=ap, n_ring=10, subsurf=1)
        for ci, cx_o in enumerate((-0.014, 0.0, 0.014)):
            _add_molded_tooth(f"Blue_HandClaw_{tag}_{ci}", col, loc=(cx_o, -0.155, -0.052), radius=0.007, height=0.036, mat=mat_claw, parent=ap, point_down=True)

    # 4. Bold Expressive Sculpted Raptor Neck + TRUE Boolean-Socketed Official LEGO Blue Skull (1:1 to 12:26!)
    neck = _new_empty("RaptorBlue_Neck", col, loc=(0.0, -0.19, 0.085), parent=body)
    rn_st = [
        ((0.0, 0.04, -0.02), 0.064, 0.068, 0.22),
        ((0.0, -0.04, 0.05), 0.058, 0.062, 0.24),
        ((0.0, -0.09, 0.11), 0.058, 0.062, 0.24),
    ]
    _build_lofted_mold("Blue_NeckV5", col, rn_st, mat_body, parent=neck, n_ring=12, subsurf=2)

    head = _new_empty("RaptorBlue_Head", col, loc=(0.0, -0.085, 0.11), parent=neck)
    _build_sculpted_lego_skull(
        "Blue_SkullV5", col, head, mat_head,
        scale_x=1.08, scale_y=1.08, scale_z=1.08,
        eye_loc=(0.082, -0.098, 0.104),
        eye_radii=(0.038, 0.048, 0.034),
        nostril_loc=(0.042, -0.295, 0.074),
        is_raptor=True,
    )

    # Real 3D Rotating Glossy Yellow Slit Eyeballs + Animated 3D Eyelids inside Blue's carved brow sockets!
    eyes_3d = {}
    for tag, sx in (("L", 1), ("R", -1)):
        eyes_3d[tag] = _build_3d_eyeball_and_lids(
            f"BlueEye3D_{tag}", col, head,
            loc=(sx * 0.064, -0.102, 0.102),
            radius=0.030, side_sign=sx,
            mat_eye=mat_eye, mat_lid=mat_teal, yaw_out_deg=62.0,
        )

    for ti, (tx, ty) in enumerate([(-0.048, -0.17), (-0.040, -0.25), (0.040, -0.25), (0.048, -0.17)]):
        _add_molded_tooth(f"BlueToothU_{ti}", col, loc=(tx, ty, 0.008), radius=0.008, height=0.026, mat=mat_tooth, parent=head, point_down=True)

    jaw = _new_empty("RaptorBlue_Jaw", col, loc=(0.0, 0.0, 0.004), parent=head)
    rj_st = [
        ((0.0, -0.32, -0.012), 0.034, 0.018, 0.30),
        ((0.0, -0.18, -0.018), 0.056, 0.026, 0.32),
        ((0.0,  0.02, -0.014), 0.064, 0.028, 0.28),
    ]
    _build_lofted_mold("Blue_JawV5", col, rj_st, mat_cream, parent=jaw, n_ring=12, subsurf=2)

    # 5. Thick 3-Segment Whipping Banded Raptor Tail (+Y) for fluid counter-balance motion!
    tail_segs = []
    tp = body
    for ti, (ly, ln, r0, r1) in enumerate([(0.15, 0.20, 0.072, 0.052), (0.19, 0.20, 0.052, 0.032), (0.19, 0.20, 0.032, 0.012)]):
        t_piv = _new_empty(f"RaptorBlue_Tail_{ti}", col, loc=(0.0, ly, 0.025 if ti == 0 else 0.015), parent=tp)
        st = [
            ((0.0, -0.01, 0.0), r0 * 0.94, r0, 0.22),
            ((0.0, ln * 0.5, 0.015), (r0 + r1) * 0.48, (r0 + r1) * 0.50, 0.20),
            ((0.0, ln + 0.01, 0.025), r1 * 0.94, r1, 0.16),
        ]
        _build_lofted_mold(f"Blue_TailV5_{ti}", col, st, mat_body, parent=t_piv, n_ring=12, subsurf=2)
        tail_segs.append(t_piv)
        tp = t_piv

    # Cool Glossy Black Deal-With-It LEGO Sunglasses fitted precisely OUTSIDE Blue's sculpted V5 brow!
    shades = _new_empty("RaptorBlue_Shades", col, loc=(0.0, -0.108, 0.106), parent=head)
    for sx, tag in ((-1, "R"), (1, "L")):
        bm_s = bmesh.new()
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Diagonal((0.022, 0.074, 0.044, 1.0)))
        me_s = bpy.data.meshes.new(f"BlueShadeV5_{tag}")
        bm_s.to_mesh(me_s)
        bm_s.free()
        me_s.materials.append(mat_shades)
        so = bpy.data.objects.new(f"BlueShadeV5_{tag}", me_s)
        so.location = Vector((sx * 0.098, -0.008, 0.0))
        so.rotation_euler = (0.0, 0.0, math.radians(-sx * 14.0))
        col.objects.link(so)
        so.parent = shades
        _add_bevel(so, width=0.004, segments=2)

        bm_g = bmesh.new()
        bmesh.ops.create_cube(bm_g, size=1.0, matrix=Matrix.Diagonal((0.008, 0.022, 0.014, 1.0)))
        me_g = bpy.data.meshes.new(f"BlueShadeGlintV5_{tag}")
        bm_g.to_mesh(me_g)
        bm_g.free()
        me_g.materials.append(mat_glint)
        go = bpy.data.objects.new(f"BlueShadeGlintV5_{tag}", me_g)
        go.location = Vector((sx * 0.011, -0.014, 0.008))
        col.objects.link(go)
        go.parent = so
    bm_br = bmesh.new()
    bmesh.ops.create_cube(bm_br, size=1.0, matrix=Matrix.Diagonal((0.194, 0.020, 0.016, 1.0)))
    me_br = bpy.data.meshes.new("BlueShadeBridgeV5")
    bm_br.to_mesh(me_br)
    bm_br.free()
    me_br.materials.append(mat_shades)
    bro = bpy.data.objects.new("BlueShadeBridgeV5", me_br)
    bro.location = Vector((0.0, -0.044, 0.018))
    col.objects.link(bro)
    bro.parent = shades
    _add_bevel(bro, width=0.003, segments=2)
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


def build_all_characters_v5(plateau_parent: bpy.types.Object) -> dict:
    """Build V5 Cinema-Grade Sculpted LEGO Jurassic World Cast."""
    char_col = _new_collection("LEGO_Characters_Props")
    trex = _build_rexy_trex_v5(char_col, plateau_parent)
    raptor_blue = _build_raptor_blue_v5(char_col, plateau_parent)
    ranger = _build_lego_ranger_minifig_v4(char_col, plateau_parent)
    rest = _build_props_and_animals_v4(char_col, plateau_parent)
    return {
        "collection": char_col,
        "trex": trex,
        "raptor_blue": raptor_blue,
        "ranger": ranger,
        **rest,
    }
