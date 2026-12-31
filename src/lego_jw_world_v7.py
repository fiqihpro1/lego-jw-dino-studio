"""V7 Official LEGO Jurassic World (ZH4lEQqJnEo) Smooth Hybrid Environment & Smooth Molded LEGO Props.

ZERO stacked tiny voxel bricks anywhere!
  - Hybrid Isla Nublar terrain (flat Z=0.000m hero contact lane + smooth sunlit dirt/moss + feathered ferns & split palms
    + smooth molded glossy LEGO botanical 5-petal flowers & leaf stems around edges!)
  - Smooth sculpted architectural JURASSIC PARK Main Gate (monolithic tapered stone arches, smooth timber plank doors,
    golden crest sign, sculpted stone torches with warm smooth flames!)
  - Smooth single-piece molded LEGO Props with EXACT Z=0 bottoms & grip sockets:
      * Smooth sculpted glossy red LEGO Apple (real apple dimples + curved green leaf + stem)
      * Official smooth single-piece molded LEGO Skateboard (curved capsule deck, upturned kicktails, 4 studs, smooth tires)
      * Smooth curved Deal-With-It LEGO Sunglasses
      * Official smooth curved TT Games LEGO Courier Minifigure (tapered torso, rounded arms & curved C-hands gripping smooth COD crate!)
      * Smooth sculpted craggy volcanic Meteor (2 organic rocky half-shells + magma veins + smooth flame trails)
      * Smooth molded LEGO Parrots + shiny collectible TT Games round LEGO Studs!
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_V4_DIR = PROJECT_ROOT / "textures_v4"

from src.lego_jw_molded_v7 import make_smooth_lego_abs_mat
from src.lego_jw_world_v5 import (
    _build_canopy_shadow_gobo,
    _build_feathered_fern_mesh,
    _build_feathered_palm_mesh,
)
from src.lego_v6_world import _make_image_mat, _make_v6_hybrid_ground_mat, _new_empty


def _make_smooth_box(
    name: str,
    col: bpy.types.Collection,
    dim: tuple[float, float, float],
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    rot_deg=(0.0, 0.0, 0.0),
    bevel: float = 0.008,
) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dim), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(dim) * 0.22), segments=3, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj


# =============================================================================
# 1. OFFICIAL LEGO JURASSIC WORLD (ZH4lEQqJnEo) SUNLIT CINEMA LIGHTING
# =============================================================================
def setup_v7_jw_lighting(scene: bpy.types.Scene) -> dict:
    """Warm golden sunlit Isla Nublar daylight + soft sky bounce + clean plastic specular rim (exact ZH4lEQqJnEo mood!)."""
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.08

    world = bpy.data.worlds.new("IslaNublarV7World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.08

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.05
    mr.inputs["From Max"].default_value = 0.55
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.0
    cr.color_ramp.elements[0].color = (0.52, 0.62, 0.64, 1.0)
    e1 = cr.color_ramp.elements.new(0.45)
    e1.color = (0.28, 0.50, 0.68, 1.0)
    cr.color_ramp.elements[1].position = 1.0
    cr.color_ramp.elements[1].color = (0.14, 0.30, 0.50, 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Warm Golden Tropical Sunlight (matches bright warm speculars in ZH4lEQqJnEo!)
    sd = bpy.data.lights.new("V7_SunKey", "SUN")
    sd.energy = 4.0
    sd.color = (1.0, 0.93, 0.80)
    sd.angle = math.radians(1.8)
    sun = bpy.data.objects.new("V7_SunKey", sd)
    scene.collection.objects.link(sun)
    sun.rotation_euler = Euler((math.radians(46.0), math.radians(8.0), math.radians(-38.0)), "XYZ")

    # Clean Cool Plastic Edge Rim Light
    rd = bpy.data.lights.new("V7_SkyRim", "AREA")
    rd.energy = 320.0
    rd.color = (0.58, 0.84, 1.0)
    rd.size = 4.6
    rim = bpy.data.objects.new("V7_SkyRim", rd)
    scene.collection.objects.link(rim)
    rim.location = Vector((-4.2, 3.6, 3.4))
    rim.rotation_euler = (Vector((0.0, 0.0, 0.9)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    # Soft Warm Front-Left Fill (keeps plastic glossy & kids-friendly!)
    fd = bpy.data.lights.new("V7_SoftFill", "AREA")
    fd.energy = 115.0
    fd.color = (0.96, 0.96, 0.92)
    fd.size = 5.2
    fill = bpy.data.objects.new("V7_SoftFill", fd)
    scene.collection.objects.link(fill)
    fill.location = Vector((-2.8, -4.6, 2.4))
    fill.rotation_euler = (Vector((0.0, 0.0, 0.8)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    # Dynamic Meteor / Impact FX Light
    fxd = bpy.data.lights.new("V7_FxLight", "POINT")
    fxd.energy = 0.0
    fxd.color = (1.0, 0.52, 0.16)
    fxd.shadow_soft_size = 0.35
    fx = bpy.data.objects.new("V7_FxLight", fxd)
    scene.collection.objects.link(fx)
    fx.location = Vector((0.0, 0.0, 3.0))

    return {"world": world, "bg": bg, "sun": sun, "rim": rim, "fill": fill, "fx_light": fx}


# =============================================================================
# 2. SMOOTH HYBRID ISLA NUBLAR WORLD + MONOLITHIC SCULPTED JURASSIC PARK GATE
# =============================================================================
def _build_molded_lego_flower_cluster(name: str, col: bpy.types.Collection, loc, mat_stem, mat_petal, mat_center, parent) -> bpy.types.Object:
    """Build an authentic smooth molded LEGO 5-petal botanical flower + curved leaf sprig (ZERO blocky cubes!)."""
    root = _new_empty(name, col, loc=loc, parent=parent)
    bm = bmesh.new()
    # Smooth curved green stem + 3 curved leaf blades (mat 0)
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=0.018, radius2=0.014, depth=0.14, matrix=Matrix.Translation((0, 0, 0.07)))
    for li in range(3):
        ang = li * (2.0 * math.pi / 3.0)
        rot = Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(math.radians(52.0), 4, "X")
        bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0, matrix=Matrix.Translation((0, 0, 0.05)) @ rot @ Matrix.Translation((0, 0.08, 0)) @ Matrix.Diagonal((0.045, 0.095, 0.014, 1.0)))
    for f in bm.faces:
        f.material_index = 0
    # 5 smooth glossy molded flower petals (mat 1)
    for pi in range(5):
        ang = pi * (2.0 * math.pi / 5.0)
        m = Matrix.Translation((0.042 * math.cos(ang), 0.042 * math.sin(ang), 0.145)) @ Matrix.Diagonal((0.032, 0.032, 0.014, 1.0))
        res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0, matrix=m)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = 1
    # Yellow center stud (mat 2)
    res_c = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.022, radius2=0.020, depth=0.022, matrix=Matrix.Translation((0, 0, 0.155)))
    for v in res_c["verts"]:
        for f in v.link_faces:
            f.material_index = 2

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat_stem)
    me.materials.append(mat_petal)
    me.materials.append(mat_center)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    o.parent = root
    return root


def build_v7_isla_nublar_world(scene: bpy.types.Scene) -> dict:
    """Build Official LEGO Jurassic World (ZH4lEQqJnEo) Hybrid Isla Nublar World (ZERO stacked brick blocks!)."""
    env_col = bpy.data.collections.new("V6_Environment")  # Keep collection name for frustum_cull compatibility!
    scene.collection.children.link(env_col)
    plateau_root = _new_empty("Plateau_Root", env_col, loc=(0.0, 0.0, 0.0))

    # 1. Exact Flat Hero Contact Clearing (r <= 3.9m -> Z=0.000m!) + sculpted lush hills beyond!
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=64, y_segments=64, size=24.0)
    rng = random.Random(707)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        if r <= 3.9:
            v.co.z = 0.0
        else:
            t = min(1.0, (r - 3.9) / 14.0)
            v.co.z = (t ** 1.6) * (1.85 + 0.9 * math.sin(v.co.x * 0.45) * math.cos(v.co.y * 0.42)) + rng.uniform(-0.04, 0.04) * t
    me_g = bpy.data.meshes.new("IslaNublar_ClearingV6")
    bm.to_mesh(me_g)
    bm.free()
    for p in me_g.polygons:
        p.use_smooth = True
    me_g.materials.append(_make_v6_hybrid_ground_mat())
    ground = bpy.data.objects.new("IslaNublar_ClearingV6", me_g)
    env_col.objects.link(ground)
    ground.parent = plateau_root

    _build_canopy_shadow_gobo(env_col)

    # 2. Smooth Sculpted Architectural JURASSIC PARK Main Gate (NOT stacked cubes!)
    mat_stone = make_smooth_lego_abs_mat("GateStoneV7", (0.36, 0.35, 0.32), roughness=0.44, coat=0.14)
    mat_stone_d = make_smooth_lego_abs_mat("GateStoneDarkV7", (0.22, 0.22, 0.20), roughness=0.48, coat=0.12)
    mat_wood = make_smooth_lego_abs_mat("GateWoodV7", (0.30, 0.18, 0.095), roughness=0.38, coat=0.18)
    mat_gold = make_smooth_lego_abs_mat("GateGoldV7", (0.86, 0.65, 0.14), roughness=0.22, coat=0.45, metallic=0.35)
    mat_flame = make_smooth_lego_abs_mat("GateFlameV7", (1.0, 0.52, 0.09), roughness=0.12, coat=0.40, emission_strength=4.8)
    mat_iron = make_smooth_lego_abs_mat("GateIronV7", (0.06, 0.06, 0.065), roughness=0.28, coat=0.35, metallic=0.70)

    gate_root = _new_empty("JP_MainGateV7", env_col, loc=(0.0, 3.05, 0.0), parent=plateau_root)
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        px = sx * 1.48
        # Smooth tapered monolithic stone arch pillar!
        bm_p = bmesh.new()
        bmesh.ops.create_cone(bm_p, cap_ends=True, cap_tris=False, segments=4, radius1=0.52, radius2=0.38, depth=2.76, matrix=Matrix.Translation((0, 0, 1.38)) @ Matrix.Rotation(math.pi * 0.25, 4, "Z"))
        bmesh.ops.bevel(bm_p, geom=list(bm_p.edges), offset=0.035, segments=3, affect="EDGES")
        me_p = bpy.data.meshes.new(f"GatePillarV7_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        for p in me_p.polygons:
            p.use_smooth = True
        me_p.materials.append(mat_stone)
        po = bpy.data.objects.new(f"GatePillarV7_{tag}", me_p)
        po.location = Vector((px, 0.0, 0.0))
        env_col.objects.link(po)
        po.parent = gate_root

        # Smooth stone pedestal plinth & cap molding
        _make_smooth_box(f"GateBase_{tag}", env_col, (0.82, 0.72, 0.24), (px, 0.0, 0.12), mat_stone_d, gate_root, bevel=0.025)
        _make_smooth_box(f"GateCap_{tag}",  env_col, (0.68, 0.62, 0.18), (px, 0.0, 2.74), mat_stone_d, gate_root, bevel=0.022)

        # Sculpted Flaming Brazier Torch (curved iron bracket + rounded stone bowl + teardrop smooth flame!)
        _make_smooth_box(f"TorchArm_{tag}", env_col, (0.10, 0.28, 0.10), (px * 0.85, -0.34, 1.82), mat_iron, gate_root, bevel=0.02)
        bm_b = bmesh.new()
        bmesh.ops.create_cone(bm_b, cap_ends=True, cap_tris=False, segments=20, radius1=0.10, radius2=0.18, depth=0.18)
        me_b = bpy.data.meshes.new(f"TorchBowlV7_{tag}")
        bm_b.to_mesh(me_b)
        bm_b.free()
        for p in me_b.polygons:
            p.use_smooth = True
        me_b.materials.append(mat_stone_d)
        bo = bpy.data.objects.new(f"TorchBowlV7_{tag}", me_b)
        bo.location = Vector((px * 0.85, -0.46, 1.94))
        env_col.objects.link(bo)
        bo.parent = gate_root

        bm_f = bmesh.new()
        bmesh.ops.create_uvsphere(bm_f, u_segments=16, v_segments=12, radius=1.0)
        for v in bm_f.verts:
            t = (v.co.z + 1.0) * 0.5
            v.co.x *= 0.11 * (1.0 - 0.72 * t)
            v.co.y *= 0.11 * (1.0 - 0.72 * t)
            v.co.z = (v.co.z + 1.0) * 0.19
        me_f = bpy.data.meshes.new(f"TorchFlameV7_{tag}")
        bm_f.to_mesh(me_f)
        bm_f.free()
        for p in me_f.polygons:
            p.use_smooth = True
        me_f.materials.append(mat_flame)
        fo = bpy.data.objects.new(f"TorchFlameV7_{tag}", me_f)
        fo.location = Vector((px * 0.85, -0.46, 2.00))
        env_col.objects.link(fo)
        fo.parent = gate_root

        td = bpy.data.lights.new(f"TorchLightV7_{tag}", "POINT")
        td.energy = 68.0
        td.color = (1.0, 0.55, 0.16)
        td.shadow_soft_size = 0.18
        to = bpy.data.objects.new(f"TorchLightV7_{tag}", td)
        to.location = Vector((px * 0.85, -0.54, 2.26))
        env_col.objects.link(to)
        to.parent = gate_root

    # Smooth Architectural Lintel & Golden JURASSIC PARK Crest Plaque!
    _make_smooth_box("GateLintelBotV7", env_col, (3.76, 0.62, 0.22), (0.0, 0.0, 2.86), mat_stone_d, gate_root, bevel=0.025)
    _make_smooth_box("GateLintelTopV7", env_col, (3.94, 0.68, 0.18), (0.0, 0.0, 3.44), mat_gold, gate_root, bevel=0.028)
    _make_smooth_box("GateSignFrameV7", env_col, (2.72, 0.20, 0.50), (0.0, -0.22, 3.14), mat_iron, gate_root, bevel=0.022)

    bm_s = bmesh.new()
    v0 = bm_s.verts.new((-1.28, -0.33, 2.91))
    v1 = bm_s.verts.new(( 1.28, -0.33, 2.91))
    v2 = bm_s.verts.new(( 1.28, -0.33, 3.36))
    v3 = bm_s.verts.new((-1.28, -0.33, 3.36))
    fs = bm_s.faces.new((v0, v1, v2, v3))
    uv_s = bm_s.loops.layers.uv.verify()
    for lp, uv in zip(fs.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_s].uv = uv
    me_s = bpy.data.meshes.new("JP_SignFrontV7")
    bm_s.to_mesh(me_s)
    bm_s.free()
    me_s.materials.append(_make_image_mat("JPSignMatV7", TEX_V4_DIR / "jp_gate_sign.png", roughness=0.20, coat=0.40))
    so = bpy.data.objects.new("JP_SignFrontV7", me_s)
    env_col.objects.link(so)
    so.parent = gate_root

    # Smooth Hinged Timber Gate Doors with Iron Braces
    door_l = _new_empty("GateDoor_L", env_col, loc=(-1.12, 0.0, 0.0), rot_deg=(0, 0, -48.0), parent=gate_root)
    door_r = _new_empty("GateDoor_R", env_col, loc=( 1.12, 0.0, 0.0), rot_deg=(0, 0,  48.0), parent=gate_root)
    for dp, sx, tag in ((door_l, 1.0, "L"), (door_r, -1.0, "R")):
        _make_smooth_box(f"DoorPanelV7_{tag}", env_col, (1.08, 0.12, 2.52), (sx * 0.54, 0.0, 1.28), mat_wood, dp, bevel=0.018)
        _make_smooth_box(f"DoorIron1_{tag}", env_col, (1.06, 0.15, 0.11), (sx * 0.54, 0.0, 0.68), mat_iron, dp, bevel=0.012)
        _make_smooth_box(f"DoorIron2_{tag}", env_col, (1.06, 0.15, 0.11), (sx * 0.54, 0.0, 1.88), mat_iron, dp, bevel=0.012)

    # 3. Hybrid Foliage: Realistic Feathered Ferns + Split-Leaflet Palms + Smooth Molded LEGO 5-Petal Flowers!
    fern_meshes = [_build_feathered_fern_mesh(0), _build_feathered_fern_mesh(1)]
    fern_coords = [
        (-2.15, 1.80, 0.0, 1.05), (2.15, 1.80, 0.0, 1.05),
        (-2.45, 0.50, 0.0, 0.94), (2.50, 0.45, 0.0, 0.96),
        (-2.05, -1.60, 0.0, 0.88), (2.25, -1.45, 0.0, 0.90),
        (-1.45, 2.35, 0.0, 0.95), (1.45, 2.35, 0.0, 0.95),
        (-3.20, 2.95, 0.0, 1.25), (3.25, 2.95, 0.0, 1.25),
        (-3.55, -0.85, 0.0, 1.15), (3.55, -0.75, 0.0, 1.15),
    ]
    for fi, (fx, fy, fz, fsc) in enumerate(fern_coords):
        fo = bpy.data.objects.new(f"JungleFernV7_{fi}", fern_meshes[fi % 2])
        fo.location = Vector((fx, fy, fz))
        fo.scale = Vector((fsc, fsc, fsc))
        fo.rotation_euler = Euler((0.0, 0.0, fi * 0.85), "XYZ")
        env_col.objects.link(fo)
        fo.parent = plateau_root

    palm_meshes = [_build_feathered_palm_mesh(0), _build_feathered_palm_mesh(1), _build_feathered_palm_mesh(2)]
    palm_coords = [
        (-3.1, 3.6, 0.0, 1.20), (3.2, 3.5, 0.0, 1.18),
        (-4.4, 1.4, 0.0, 1.25), (4.5, 1.2, 0.0, 1.22),
        (-4.2, -2.4, 0.0, 1.15), (4.3, -2.2, 0.0, 1.15),
        (-1.6, 5.2, 0.0, 1.35), (1.8, 5.1, 0.0, 1.35),
        (0.0, 6.2, 0.0, 1.42), (-5.2, 4.8, 0.0, 1.30), (5.2, 4.8, 0.0, 1.30),
    ]
    for pi, (px, py, pz, psc) in enumerate(palm_coords):
        po = bpy.data.objects.new(f"JunglePalmV7_{pi}", palm_meshes[pi % 3])
        po.location = Vector((px, py, pz))
        po.scale = Vector((psc, psc, psc))
        po.rotation_euler = Euler((0.0, 0.0, pi * 0.72), "XYZ")
        env_col.objects.link(po)
        po.parent = plateau_root

    # Smooth Molded Glossy LEGO Botanical 5-Petal Flowers & Rounded River Stones around clearing edges!
    mat_stem = make_smooth_lego_abs_mat("LegoFlowerStemV7", (0.10, 0.40, 0.12), roughness=0.16, coat=0.50)
    mat_pet_pink = make_smooth_lego_abs_mat("LegoFlowerPinkV7", (0.88, 0.22, 0.48), roughness=0.14, coat=0.54)
    mat_pet_gold = make_smooth_lego_abs_mat("LegoFlowerGoldV7", (0.95, 0.74, 0.08), roughness=0.14, coat=0.54)
    mat_center = make_smooth_lego_abs_mat("LegoFlowerCenterV7", (0.96, 0.84, 0.18), roughness=0.14, coat=0.52)
    mat_peb = make_smooth_lego_abs_mat("RiverStoneV7", (0.28, 0.26, 0.23), roughness=0.55, coat=0.10)

    for bi in range(14):
        ang = bi * (2.0 * math.pi / 14.0) + 0.20
        rad = rng.uniform(2.05, 3.25)
        bx, by = rad * math.cos(ang), rad * math.sin(ang)
        if abs(bx) < 1.25 and by > 2.0:
            continue
        _build_molded_lego_flower_cluster(f"LegoFlowerV7_{bi}", env_col, (bx, by, 0.0), mat_stem, mat_pet_pink if bi % 2 == 0 else mat_pet_gold, mat_center, plateau_root)

    # Smooth rounded organic pebbles outside central action lane!
    for ki in range(36):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = rng.uniform(1.85, 3.70)
        rx, ry = rad * math.cos(ang), rad * math.sin(ang)
        ps = rng.uniform(0.025, 0.055)
        bm_r = bmesh.new()
        bmesh.ops.create_icosphere(bm_r, subdivisions=2, radius=1.0, matrix=Matrix.Diagonal((ps, ps * 0.82, ps * 0.45, 1.0)))
        me_r = bpy.data.meshes.new(f"RiverPebbleV7_{ki}")
        bm_r.to_mesh(me_r)
        bm_r.free()
        for p in me_r.polygons:
            p.use_smooth = True
        me_r.materials.append(mat_peb)
        ro = bpy.data.objects.new(f"RiverPebbleV7_{ki}", me_r)
        ro.location = Vector((rx, ry, ps * 0.22))
        ro.rotation_euler = Euler((0, 0, rng.uniform(0, 6.28)), "XYZ")
        env_col.objects.link(ro)
        ro.parent = plateau_root

    # Smooth molded falling tropical leaves (S02 Roar!)
    falling_leaves = []
    for li in range(8):
        bm_lf = bmesh.new()
        bmesh.ops.create_uvsphere(bm_lf, u_segments=10, v_segments=6, radius=1.0, matrix=Matrix.Diagonal((0.08, 0.04, 0.008, 1.0)))
        me_lf = bpy.data.meshes.new(f"HeroTreeL_FallingLeaf_{li}")
        bm_lf.to_mesh(me_lf)
        bm_lf.free()
        for p in me_lf.polygons:
            p.use_smooth = True
        me_lf.materials.append(mat_stem)
        lfo = bpy.data.objects.new(f"HeroTreeL_FallingLeaf_{li}", me_lf)
        lfo.location = Vector((-1.3 + li * 0.35, 1.1, 2.3 + (li % 3) * 0.25))
        env_col.objects.link(lfo)
        lfo.parent = plateau_root
        falling_leaves.append(lfo)

    return {
        "env_col": env_col,
        "plateau_root": plateau_root,
        "ground": ground,
        "gate_root": gate_root,
        "door_l": door_l,
        "door_r": door_r,
        "falling_leaves": falling_leaves,
    }


# =============================================================================
# 3. SMOOTH SINGLE-PIECE MOLDED LEGO PROPS WITH EXACT CONTACT SOCKETS!
# =============================================================================
def build_v7_smooth_molded_props(scene: bpy.types.Scene, plateau_root: bpy.types.Object) -> dict:
    """Build smooth official molded LEGO Jurassic World props (ZERO blocky brick stacks!) + exact Z=0 / grip sockets!"""
    prop_col = bpy.data.collections.new("V7_Props")
    scene.collection.children.link(prop_col)

    mat_red = make_smooth_lego_abs_mat("PropRedV7", (0.84, 0.07, 0.06), roughness=0.10, coat=0.68, sss=0.05)
    mat_green = make_smooth_lego_abs_mat("PropGreenV7", (0.12, 0.56, 0.14), roughness=0.14, coat=0.52, sss=0.04)
    mat_brown = make_smooth_lego_abs_mat("PropBrownV7", (0.28, 0.15, 0.07), roughness=0.18, coat=0.42)
    mat_yellow = make_smooth_lego_abs_mat("PropYellowV7", (0.96, 0.76, 0.06), roughness=0.14, coat=0.56, sss=0.04)
    mat_blue = make_smooth_lego_abs_mat("PropBlueV7", (0.08, 0.36, 0.80), roughness=0.14, coat=0.55)
    mat_black = make_smooth_lego_abs_mat("PropBlackV7", (0.025, 0.025, 0.03), roughness=0.09, coat=0.68)
    mat_white = make_smooth_lego_abs_mat("PropWhiteV7", (0.95, 0.95, 0.93), roughness=0.12, coat=0.55)
    mat_tan = make_smooth_lego_abs_mat("CrateTanV7", (0.68, 0.52, 0.30), roughness=0.22, coat=0.35)
    mat_rock = make_smooth_lego_abs_mat("MeteorRockV7", (0.13, 0.12, 0.12), roughness=0.45, coat=0.12)
    mat_lava = make_smooth_lego_abs_mat("MeteorLavaV7", (1.0, 0.40, 0.05), roughness=0.14, coat=0.40, emission_strength=5.8)

    # 1. SMOOTH SCULPTED MOLDED GLOSSY RED LEGO APPLE (real organic apple contour + dimple + curved leaf! Exact bottom Z=0.000!)
    apple = _new_empty("HeroApple_V7", prop_col, loc=(0.48, -0.58, 0.0), parent=plateau_root)
    bm_a = bmesh.new()
    bmesh.ops.create_uvsphere(bm_a, u_segments=28, v_segments=20, radius=1.0)
    for v in bm_a.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        r_xy = math.hypot(nx, ny)
        # Authentic plump red apple silhouette: wider shoulders (+z), gently tapered base (-z), top & bottom dimple!
        shoulder = 1.0 + 0.14 * nz - 0.10 * (nz ** 2)
        dimple = -0.22 * math.exp(-(r_xy / 0.36) ** 2) * (1.0 if nz > 0 else -0.65)
        v.co.x = nx * 0.088 * shoulder
        v.co.y = ny * 0.088 * shoulder
        v.co.z = (nz * 0.084 + dimple * 0.065) + 0.086
    min_az = min(v.co.z for v in bm_a.verts)
    for v in bm_a.verts:
        v.co.z -= min_az  # EXACT Z = 0.000m FLUSH!
    me_a = bpy.data.meshes.new("HeroApple_BodyV7")
    bm_a.to_mesh(me_a)
    bm_a.free()
    for p in me_a.polygons:
        p.use_smooth = True
    me_a.materials.append(mat_red)
    ao = bpy.data.objects.new("HeroApple_BodyV7", me_a)
    prop_col.objects.link(ao)
    ao.parent = apple

    # Curved brown stem + smooth curved green LEGO leaf
    bm_st = bmesh.new()
    bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=12, radius1=0.009, radius2=0.013, depth=0.052, matrix=Matrix.Translation((0, 0, 0.168)) @ Matrix.Rotation(math.radians(12.0), 4, "Y"))
    me_st = bpy.data.meshes.new("HeroApple_StemV7")
    bm_st.to_mesh(me_st)
    bm_st.free()
    for p in me_st.polygons:
        p.use_smooth = True
    me_st.materials.append(mat_brown)
    sto = bpy.data.objects.new("HeroApple_StemV7", me_st)
    prop_col.objects.link(sto)
    sto.parent = apple

    bm_al = bmesh.new()
    bmesh.ops.create_uvsphere(bm_al, u_segments=14, v_segments=10, radius=1.0, matrix=Matrix.Translation((0.042, 0.0, 0.178)) @ Matrix.Rotation(math.radians(-22.0), 4, "Y") @ Matrix.Diagonal((0.048, 0.024, 0.008, 1.0)))
    me_al = bpy.data.meshes.new("HeroApple_LeafV7")
    bm_al.to_mesh(me_al)
    bm_al.free()
    for p in me_al.polygons:
        p.use_smooth = True
    me_al.materials.append(mat_green)
    alo = bpy.data.objects.new("HeroApple_LeafV7", me_al)
    prop_col.objects.link(alo)
    alo.parent = apple

    # 2. OFFICIAL SMOOTH SINGLE-PIECE MOLDED LEGO SKATEBOARD (curved capsule deck + upturned kicktails + 4 studs + smooth tires!)
    skate_root = _new_empty("Skateboard_V7", prop_col, loc=(0.65, -0.58, 0.0), parent=plateau_root)
    skate_parts = []

    # Smooth sculpted stadium/capsule skateboard deck with upturned curved nose & tail!
    bm_d = bmesh.new()
    bmesh.ops.create_uvsphere(bm_d, u_segments=32, v_segments=16, radius=1.0)
    for v in bm_d.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Elongated skateboard deck along Y (-0.38..+0.38), width X (-0.145..+0.145), thin crisp profile!
        px = nx * 0.145
        py = ny * 0.39
        kick = max(0.0, abs(py) - 0.24) * 0.26
        pz = nz * 0.017 + 0.098 + kick
        v.co = Vector((px, py, pz))
    # Add 4 sleek official molded top studs along center!
    for sy in (-0.15, -0.05, 0.05, 0.15):
        for sx in (-0.048, 0.048):
            bmesh.ops.create_cone(bm_d, cap_ends=True, cap_tris=False, segments=14, radius1=0.022, radius2=0.021, depth=0.014, matrix=Matrix.Translation((sx, sy, 0.118)))
    me_d = bpy.data.meshes.new("SkateV7_MoldedDeck")
    bm_d.to_mesh(me_d)
    bm_d.free()
    for p in me_d.polygons:
        p.use_smooth = True
    me_d.materials.append(mat_red)
    deck_o = bpy.data.objects.new("SkateV7_MoldedDeck", me_d)
    prop_col.objects.link(deck_o)
    deck_o.parent = skate_root
    deck_o["assembled_loc"] = [0.0, 0.0, 0.0]
    deck_o["assembled_rot"] = [0.0, 0.0, 0.0]
    skate_parts.append(deck_o)

    # Molded blue racing stripe decal on deck + 2 smooth black wheel trucks
    for pname, dim, loc, mat in [
        ("Stripe", (0.095, 0.44, 0.010), (0.0, 0.0, 0.112), mat_blue),
        ("TruckF", (0.24, 0.045, 0.036), (0.0, -0.20, 0.060), mat_black),
        ("TruckR", (0.24, 0.045, 0.036), (0.0,  0.20, 0.060), mat_black),
    ]:
        po = _make_smooth_box(f"SkateV7_{pname}", prop_col, dim, loc, mat, skate_root, bevel=0.008)
        po["assembled_loc"] = list(loc)
        po["assembled_rot"] = [0.0, 0.0, 0.0]
        skate_parts.append(po)

    # 4 Smooth Spinning Rubber-Rim Skateboard Wheels (radius=0.044 -> exact Z=0.000m flush!)
    wheel_r = 0.044
    for wi, (wx, wy) in enumerate([(-0.142, -0.20), (0.142, -0.20), (-0.142, 0.20), (0.142, 0.20)]):
        bm_w = bmesh.new()
        bmesh.ops.create_cone(bm_w, cap_ends=True, cap_tris=False, segments=24, radius1=wheel_r, radius2=wheel_r, depth=0.042)
        bmesh.ops.rotate(bm_w, cent=(0, 0, 0), matrix=Euler((0, math.radians(90.0), 0), "XYZ").to_matrix(), verts=bm_w.verts)
        bmesh.ops.bevel(bm_w, geom=list(bm_w.edges), offset=0.008, segments=3, affect="EDGES")
        me_w = bpy.data.meshes.new(f"SkateV7_Wheel_{wi}")
        bm_w.to_mesh(me_w)
        bm_w.free()
        for p in me_w.polygons:
            p.use_smooth = True
        me_w.materials.append(mat_black)
        wo = bpy.data.objects.new(f"SkateV7_Wheel_{wi}", me_w)
        wo.location = Vector((wx, wy, wheel_r))
        prop_col.objects.link(wo)
        wo.parent = skate_root
        wo["assembled_loc"] = [wx, wy, wheel_r]
        wo["assembled_rot"] = [0.0, 0.0, 0.0]
        skate_parts.append(wo)

    deck_sock = _new_empty("Skateboard_DeckTop", prop_col, loc=(0.0, 0.02, 0.118), parent=skate_root)

    # 3. SMOOTH MOLDED COOL SUNGLASSES (curved glossy black lenses!)
    shades = _new_empty("DealWithIt_ShadesV7", prop_col, loc=(0, 0, 0), parent=plateau_root)
    _make_smooth_box("ShadesBridgeV7", prop_col, (0.155, 0.018, 0.016), (0.0, 0.0, 0.010), mat_black, shades, bevel=0.004)
    for sx, tag in ((-1.0, "R"), (1.0, "L")):
        _make_smooth_box(f"ShadesLensV7_{tag}", prop_col, (0.058, 0.018, 0.040), (sx * 0.046, -0.006, 0.0), mat_black, shades, bevel=0.006)
        _make_smooth_box(f"ShadesGlintV7_{tag}", prop_col, (0.016, 0.006, 0.014), (sx * 0.036, -0.015, 0.007), mat_white, shades, bevel=0.002)
        _make_smooth_box(f"ShadesArmV7_{tag}", prop_col, (0.012, 0.088, 0.014), (sx * 0.070, 0.042, 0.008), mat_black, shades, bevel=0.003)

    # 4. OFFICIAL SMOOTH TT GAMES LEGO COURIER MINIFIGURE (tapered torso, rounded cylindrical arms, C-hands, curved cap!)
    courier_root = _new_empty("CourierMinifig_V7", prop_col, loc=(0.85, -0.35, 0.0), parent=plateau_root)
    # Smooth rounded LEGO legs (exact bottom Z=0.000m!)
    _make_smooth_box("MF7_LegL", prop_col, (0.090, 0.105, 0.22), ( 0.052, 0.0, 0.11), mat_blue, courier_root, bevel=0.012)
    _make_smooth_box("MF7_LegR", prop_col, (0.090, 0.105, 0.22), (-0.052, 0.0, 0.11), mat_blue, courier_root, bevel=0.012)
    _make_smooth_box("MF7_Hips", prop_col, (0.198, 0.108, 0.055), (0.0, 0.0, 0.245), mat_blue, courier_root, bevel=0.010)
    # Authentic tapered trapezoid LEGO Minifigure torso!
    bm_t = bmesh.new()
    bmesh.ops.create_cube(bm_t, size=1.0)
    for v in bm_t.verts:
        taper = 0.80 if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * 0.215 * taper, v.co.y * 0.115, v.co.z * 0.215))
    bmesh.ops.bevel(bm_t, geom=list(bm_t.edges), offset=0.014, segments=3, affect="EDGES")
    me_t = bpy.data.meshes.new("MF7_Torso")
    bm_t.to_mesh(me_t)
    bm_t.free()
    for p in me_t.polygons:
        p.use_smooth = True
    me_t.materials.append(mat_brown)
    to = bpy.data.objects.new("MF7_Torso", me_t)
    to.location = Vector((0.0, 0.0, 0.375))
    prop_col.objects.link(to)
    to.parent = courier_root
    _make_smooth_box("MF7_Shirt", prop_col, (0.075, 0.120, 0.175), (0.0, -0.002, 0.375), mat_tan, courier_root, bevel=0.008)

    # Smooth Cylindrical LEGO Minifigure Head (superellipsoid cylinder -> ZERO vertical shading bands!)
    bm_h = bmesh.new()
    bmesh.ops.create_uvsphere(bm_h, u_segments=32, v_segments=20, radius=1.0)
    for v in bm_h.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Superellipsoid p=6 along Z creates an exact injection-molded rounded-rim LEGO Minifigure head!
        r_xy = max(1e-6, math.hypot(nx, ny))
        az = abs(nz)
        denom = (r_xy ** 6 + az ** 6) ** (1.0 / 6.0)
        v.co = Vector((nx / denom * 0.086, ny / denom * 0.086, nz / denom * 0.075))
    me_h = bpy.data.meshes.new("MF7_Head")
    bm_h.to_mesh(me_h)
    bm_h.free()
    for p in me_h.polygons:
        p.use_smooth = True
    me_h.materials.append(mat_yellow)
    mf_head = bpy.data.objects.new("MF7_Head", me_h)
    mf_head.location = Vector((0.0, 0.0, 0.555))
    prop_col.objects.link(mf_head)
    mf_head.parent = courier_root

    for sx, tag in ((-1.0, "R"), (1.0, "L")):
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=14, v_segments=10, radius=0.013)
        me_e = bpy.data.meshes.new(f"MF7_Eye_{tag}")
        bm_e.to_mesh(me_e)
        bm_e.free()
        for p in me_e.polygons:
            p.use_smooth = True
        me_e.materials.append(mat_black)
        eo = bpy.data.objects.new(f"MF7_Eye_{tag}", me_e)
        eo.location = Vector((sx * 0.032, -0.084, 0.018))
        eo.scale = Vector((1.0, 0.4, 1.15))
        prop_col.objects.link(eo)
        eo.parent = mf_head
    _make_smooth_box("MF7_Smile", prop_col, (0.048, 0.010, 0.012), (0.0, -0.085, -0.022), mat_black, mf_head, bevel=0.004)

    # Smooth Domed Red LEGO Cap + Curved Visor Brim!
    bm_c = bmesh.new()
    bmesh.ops.create_uvsphere(bm_c, u_segments=24, v_segments=14, radius=0.095)
    for f in list(bm_c.faces):
        if f.calc_center_median().z < -0.01:
            bm_c.faces.remove(f)
    me_c = bpy.data.meshes.new("MF7_CapDome")
    bm_c.to_mesh(me_c)
    bm_c.free()
    for p in me_c.polygons:
        p.use_smooth = True
    me_c.materials.append(mat_red)
    co = bpy.data.objects.new("MF7_CapDome", me_c)
    co.location = Vector((0.0, 0.0, 0.056))
    prop_col.objects.link(co)
    co.parent = mf_head
    _make_smooth_box("MF7_CapBrim", prop_col, (0.165, 0.095, 0.018), (0.0, -0.102, 0.054), mat_red, mf_head, rot_deg=(8, 0, 0), bevel=0.008)

    # Smooth Cylindrical Curved Arms + Authentic Curved Yellow C-Hands gripping COD Crate!
    arm_l = _new_empty("MF7_Arm_L", prop_col, loc=( 0.118, 0.0, 0.435), rot_deg=(-78.0, 0.0, 0.0), parent=courier_root)
    arm_r = _new_empty("MF7_Arm_R", prop_col, loc=(-0.118, 0.0, 0.435), rot_deg=(-78.0, 0.0, 0.0), parent=courier_root)
    for ap, sx, tag in ((arm_l, 1.0, "L"), (arm_r, -1.0, "R")):
        bm_sl = bmesh.new()
        bmesh.ops.create_cone(bm_sl, cap_ends=True, cap_tris=False, segments=16, radius1=0.028, radius2=0.024, depth=0.165, matrix=Matrix.Translation((sx * 0.012, 0.0, -0.078)))
        me_sl = bpy.data.meshes.new(f"MF7_Sleeve_{tag}")
        bm_sl.to_mesh(me_sl)
        bm_sl.free()
        for p in me_sl.polygons:
            p.use_smooth = True
        me_sl.materials.append(mat_brown)
        slo = bpy.data.objects.new(f"MF7_Sleeve_{tag}", me_sl)
        prop_col.objects.link(slo)
        slo.parent = ap

        # Authentic Yellow Curved C-Claw LEGO Hand!
        bm_ch = bmesh.new()
        bmesh.ops.create_cone(bm_ch, cap_ends=True, cap_tris=False, segments=16, radius1=0.028, radius2=0.028, depth=0.044, matrix=Matrix.Translation((sx * 0.008, 0.0, -0.175)) @ Matrix.Rotation(math.pi * 0.5, 4, "Y"))
        me_ch = bpy.data.meshes.new(f"MF7_Hand_{tag}")
        bm_ch.to_mesh(me_ch)
        bm_ch.free()
        for p in me_ch.polygons:
            p.use_smooth = True
        me_ch.materials.append(mat_yellow)
        cho = bpy.data.objects.new(f"MF7_Hand_{tag}", me_ch)
        prop_col.objects.link(cho)
        cho.parent = ap

    # Smooth Molded COD JURASSIC EXPRESS Cargo Crate locked straight into Courier_CrateSocket!
    crate_sock = _new_empty("Courier_CrateSocket", prop_col, loc=(0.0, -0.195, 0.395), parent=courier_root)
    cod_crate = _make_smooth_box("COD_CrateV7", prop_col, (0.23, 0.18, 0.19), (0.0, 0.0, 0.0), mat_tan, crate_sock, bevel=0.012)
    bm_lb = bmesh.new()
    v0 = bm_lb.verts.new((-0.100, -0.093, -0.076))
    v1 = bm_lb.verts.new(( 0.100, -0.093, -0.076))
    v2 = bm_lb.verts.new(( 0.100, -0.093,  0.076))
    v3 = bm_lb.verts.new((-0.100, -0.093,  0.076))
    flb = bm_lb.faces.new((v0, v1, v2, v3))
    uv_lb = bm_lb.loops.layers.uv.verify()
    for lp, uv in zip(flb.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_lb].uv = uv
    me_lb = bpy.data.meshes.new("COD_LabelFrontV7")
    bm_lb.to_mesh(me_lb)
    bm_lb.free()
    me_lb.materials.append(_make_image_mat("CODCrateMatV7_Img", TEX_V4_DIR / "cod_label_print.png", roughness=0.22, coat=0.35))
    lbo = bpy.data.objects.new("COD_LabelFrontV7", me_lb)
    prop_col.objects.link(lbo)
    lbo.parent = cod_crate

    # 5. SMOOTH SCULPTED CRAGGY VOLCANIC METEOR (2 organic sculpted rock halves + glowing magma veins + smooth flame plumes!)
    meteor_root = _new_empty("MeteorV7_Root", prop_col, loc=(2.0, 2.0, 5.0), parent=plateau_root)
    shell_l = _new_empty("MeteorV7_ShellL", prop_col, loc=(0, 0, 0), parent=meteor_root)
    shell_r = _new_empty("MeteorV7_ShellR", prop_col, loc=(0, 0, 0), parent=meteor_root)
    rng_m = random.Random(77)
    for sh, sx, tag in ((shell_l, -1.0, "L"), (shell_r, 1.0, "R")):
        bm_mr = bmesh.new()
        bmesh.ops.create_icosphere(bm_mr, subdivisions=3, radius=0.38)
        for v in bm_mr.verts:
            if sx * v.co.x < -0.04:
                v.co.x = -sx * 0.04
            n = 1.0 + 0.18 * math.sin(v.co.x * 11.0 + v.co.y * 9.0) * math.cos(v.co.z * 10.0)
            v.co *= n
        me_mr = bpy.data.meshes.new(f"MeteorShellV7_{tag}")
        bm_mr.to_mesh(me_mr)
        bm_mr.free()
        for p in me_mr.polygons:
            p.use_smooth = True
        me_mr.materials.append(mat_rock)
        mro = bpy.data.objects.new(f"MeteorShellV7_{tag}", me_mr)
        prop_col.objects.link(mro)
        mro.parent = sh
        # Glowing molten inner magma core
        bm_lv = bmesh.new()
        bmesh.ops.create_icosphere(bm_lv, subdivisions=2, radius=0.26, matrix=Matrix.Translation((sx * 0.08, 0.0, 0.0)))
        me_lv = bpy.data.meshes.new(f"MeteorLavaV7_{tag}")
        bm_lv.to_mesh(me_lv)
        bm_lv.free()
        for p in me_lv.polygons:
            p.use_smooth = True
        me_lv.materials.append(mat_lava)
        lvo = bpy.data.objects.new(f"MeteorLavaV7_{tag}", me_lv)
        prop_col.objects.link(lvo)
        lvo.parent = sh

    fire_studs = []
    for fi in range(6):
        ang = fi * (2.0 * math.pi / 6.0)
        bm_ft = bmesh.new()
        bmesh.ops.create_cone(bm_ft, cap_ends=True, cap_tris=False, segments=14, radius1=0.09, radius2=0.008, depth=0.45)
        me_ft = bpy.data.meshes.new(f"MeteorFlameV7_{fi}")
        bm_ft.to_mesh(me_ft)
        bm_ft.free()
        for p in me_ft.polygons:
            p.use_smooth = True
        me_ft.materials.append(mat_lava)
        fto = bpy.data.objects.new(f"MeteorFlameV7_{fi}", me_ft)
        fto.location = Vector((0.22 * math.cos(ang), 0.22 * math.sin(ang), 0.36))
        prop_col.objects.link(fto)
        fto.parent = meteor_root
        fire_studs.append(fto)

    # 6. Shiny Collectible TT Games Round LEGO Studs Pool (iconic silver, gold, blue studs!)
    mat_stud_gold = make_smooth_lego_abs_mat("StudGoldV7", (0.96, 0.76, 0.14), roughness=0.12, coat=0.65, metallic=0.65)
    mat_stud_silver = make_smooth_lego_abs_mat("StudSilverV7", (0.76, 0.80, 0.84), roughness=0.14, coat=0.60, metallic=0.72)
    stud_mats = [mat_stud_gold, mat_stud_silver, mat_blue, mat_red, mat_yellow, mat_green]
    stud_pool = []
    for si in range(36):
        bm_st = bmesh.new()
        bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=18, radius1=0.032, radius2=0.032, depth=0.022)
        bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=18, radius1=0.019, radius2=0.018, depth=0.014, matrix=Matrix.Translation((0, 0, 0.016)))
        me_st = bpy.data.meshes.new(f"LegoStudV7_{si}")
        bm_st.to_mesh(me_st)
        bm_st.free()
        for p in me_st.polygons:
            p.use_smooth = True
        me_st.materials.append(stud_mats[si % len(stud_mats)])
        so = bpy.data.objects.new(f"LegoStudV7_{si}", me_st)
        so.location = Vector((0.0, 0.0, -5.0))
        prop_col.objects.link(so)
        so.parent = plateau_root
        stud_pool.append(so)

    # 7. Smooth Molded LEGO Tropical Parrots (S02 Roar!)
    parrots = []
    for bi in range(3):
        pr = _new_empty(f"LegoParrotV7_{bi}", prop_col, loc=(-1.2 + bi * 0.22, 1.8, 2.3), parent=plateau_root)
        bm_pb = bmesh.new()
        bmesh.ops.create_uvsphere(bm_pb, u_segments=14, v_segments=10, radius=1.0, matrix=Matrix.Diagonal((0.045, 0.085, 0.052, 1.0)))
        me_pb = bpy.data.meshes.new(f"ParrotBodyV7_{bi}")
        bm_pb.to_mesh(me_pb)
        bm_pb.free()
        for p in me_pb.polygons:
            p.use_smooth = True
        me_pb.materials.append(mat_red if bi % 2 == 0 else mat_blue)
        pbo = bpy.data.objects.new(f"ParrotBodyV7_{bi}", me_pb)
        prop_col.objects.link(pbo)
        pbo.parent = pr

        bm_bk = bmesh.new()
        bmesh.ops.create_cone(bm_bk, cap_ends=True, cap_tris=False, segments=10, radius1=0.022, radius2=0.004, depth=0.055, matrix=Matrix.Translation((0, -0.095, 0.015)) @ Matrix.Rotation(math.radians(-90.0), 4, "X"))
        me_bk = bpy.data.meshes.new(f"ParrotBeakV7_{bi}")
        bm_bk.to_mesh(me_bk)
        bm_bk.free()
        for p in me_bk.polygons:
            p.use_smooth = True
        me_bk.materials.append(mat_yellow)
        bko = bpy.data.objects.new(f"ParrotBeakV7_{bi}", me_bk)
        prop_col.objects.link(bko)
        bko.parent = pr

        wl = _new_empty(f"ParrotWL7_{bi}", prop_col, loc=( 0.04, 0, 0.02), parent=pr)
        wr = _new_empty(f"ParrotWR7_{bi}", prop_col, loc=(-0.04, 0, 0.02), parent=pr)
        for wp, sx, tag in ((wl, 1.0, "L"), (wr, -1.0, "R")):
            bm_w = bmesh.new()
            bmesh.ops.create_uvsphere(bm_w, u_segments=12, v_segments=8, radius=1.0, matrix=Matrix.Translation((sx * 0.075, 0, 0)) @ Matrix.Diagonal((0.080, 0.048, 0.010, 1.0)))
            me_w = bpy.data.meshes.new(f"ParrotWingV7_{tag}_{bi}")
            bm_w.to_mesh(me_w)
            bm_w.free()
            for p in me_w.polygons:
                p.use_smooth = True
            me_w.materials.append(mat_yellow)
            wo = bpy.data.objects.new(f"ParrotWingV7_{tag}_{bi}", me_w)
            prop_col.objects.link(wo)
            wo.parent = wp
        parrots.append({"root": pr, "wing_l": wl, "wing_r": wr})

    # 8. Smooth Rounded Comic `!` Marker (S08 Rage!)
    mark_e = _new_empty("ComicBangV7", prop_col, loc=(0, 0, -5.0), parent=plateau_root)
    bm_bg = bmesh.new()
    bmesh.ops.create_cone(bm_bg, cap_ends=True, cap_tris=False, segments=16, radius1=0.026, radius2=0.042, depth=0.22, matrix=Matrix.Translation((0, 0, 0.19)))
    me_bg = bpy.data.meshes.new("BangBarV7")
    bm_bg.to_mesh(me_bg)
    bm_bg.free()
    for p in me_bg.polygons:
        p.use_smooth = True
    me_bg.materials.append(mat_yellow)
    bgo = bpy.data.objects.new("BangBarV7", me_bg)
    prop_col.objects.link(bgo)
    bgo.parent = mark_e

    bm_bd = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bd, u_segments=16, v_segments=12, radius=0.036)
    me_bd = bpy.data.meshes.new("BangDotV7")
    bm_bd.to_mesh(me_bd)
    bm_bd.free()
    for p in me_bd.polygons:
        p.use_smooth = True
    me_bd.materials.append(mat_red)
    bdo = bpy.data.objects.new("BangDotV7", me_bd)
    prop_col.objects.link(bdo)
    bdo.parent = mark_e

    return {
        "prop_col": prop_col,
        "apple": apple,
        "skate": {"root": skate_root, "parts": skate_parts, "deck_socket": deck_sock},
        "shades": shades,
        "courier": {"root": courier_root, "arm_l": arm_l, "arm_r": arm_r, "crate_socket": crate_sock, "crate": cod_crate},
        "meteor": {"root": meteor_root, "shell_l": shell_l, "shell_r": shell_r, "fire_studs": fire_studs},
        "stud_pool": stud_pool,
        "parrots": parrots,
        "mark_e": mark_e,
    }
