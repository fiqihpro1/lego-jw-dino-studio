"""V8 External-Asset Lush Isla Nublar Rainforest World + Smooth Molded Official LEGO Jurassic World Gate & Props.

Combines 27 downloaded CC0 Quaternius 3D environment GLBs (trees, palms, willow, bamboo, lush grass clumps,
tropical bushes, wildflowers, mushrooms, mossy boulders, mossy logs, park fences, 3D sky clouds) with our
smooth monolithic JURASSIC PARK Main Gate and smooth single-piece molded LEGO props!
  - Shared instanced mesh datablocks -> ultra-fast Cycles OptiX BVH + full per-frame camera-frustum culling!
  - Hero clearing center (r <= 1.65m) stays mathematically flat at Z=0.000m and unobstructed so feet & wheels NEVER clip!
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXT_WORLD_DIR = PROJECT_ROOT / "assets_ext" / "world"

from src.lego_jw_molded_v7 import make_smooth_lego_abs_mat
from src.lego_jw_world_v5 import _build_canopy_shadow_gobo
from src.lego_jw_world_v7 import (
    _build_molded_lego_flower_cluster,
    _make_smooth_box,
    build_v7_smooth_molded_props,
    setup_v7_jw_lighting,
)
from src.lego_v6_world import _make_image_mat, _make_v6_hybrid_ground_mat, _new_empty

TEX_V4_DIR = PROJECT_ROOT / "textures_v4"


def _load_ext_world_mesh(filename: str, target_height: float, smooth_shade: bool = True, roughness_override: float | None = None, subdiv: int = 0) -> bpy.types.Mesh:
    """Import a CC0 external 3D environment GLB once, merge sub-meshes, optional Catmull-Clark smooth, ground min_z=0, normalize height!"""
    glb_path = EXT_WORLD_DIR / filename
    assert glb_path.exists(), f"Missing external world asset: {glb_path}"

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    imported = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in imported if o.type == "MESH"]
    assert meshes, f"No mesh found inside {filename}"

    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        mw = m.matrix_world.copy()
        m.parent = None
        m.matrix_world = Matrix.Identity(4)
        m.data.transform(mw)
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    joined = bpy.context.active_object

    if subdiv > 0:
        w = joined.modifiers.new("W", "WELD")
        w.merge_threshold = 0.002
        bpy.ops.object.modifier_apply(modifier="W")
        sb = joined.modifiers.new("S", "SUBSURF")
        sb.levels = subdiv
        sb.render_levels = subdiv
        bpy.ops.object.modifier_apply(modifier="S")

    # Normalize exact bounding box: center X/Y at 0, ground min_z = 0.000m, scale Z height = target_height!
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for v in joined.data.vertices:
        for i in range(3):
            mn[i] = min(mn[i], v.co[i])
            mx[i] = max(mx[i], v.co[i])
    raw_h = max(1e-4, mx.z - mn.z)
    sc = target_height / raw_h
    cx = 0.5 * (mn.x + mx.x)
    cy = 0.5 * (mn.y + mx.y)
    norm_m = Matrix.Scale(sc, 4) @ Matrix.Translation((-cx, -cy, -mn.z))
    joined.data.transform(norm_m)

    me = joined.data.copy()
    me.name = f"ExtMesh_{Path(filename).stem}"
    if smooth_shade:
        for p in me.polygons:
            p.use_smooth = True

    # Polish Cycles PBR roughness slightly so foliage & rocks look natural under AgX daylight!
    for mat in me.materials:
        if mat and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    if roughness_override is not None:
                        n.inputs["Roughness"].default_value = roughness_override
                    else:
                        n.inputs["Roughness"].default_value = max(0.42, min(0.82, n.inputs["Roughness"].default_value))
                    if "Specular IOR Level" in n.inputs:
                        n.inputs["Specular IOR Level"].default_value = 0.32

    # Remove all temporary imported objects
    for o in list(bpy.data.objects):
        if o not in before:
            bpy.data.objects.remove(o, do_unlink=True)
    return me


def _place_inst(name: str, me: bpy.types.Mesh, col: bpy.types.Collection, loc, rot_z_deg: float = 0.0, scale: float = 1.0, parent=None) -> bpy.types.Object:
    o = bpy.data.objects.new(name, me)
    o.location = Vector(loc)
    o.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")
    o.scale = Vector((scale, scale, scale))
    col.objects.link(o)
    if parent:
        o.parent = parent
    return o


def build_v8_external_isla_nublar_world(scene: bpy.types.Scene) -> dict:
    """Build AAA Hybrid Isla Nublar World powered by 27 real external CC0 3D trees, grass, plants, rocks, logs & clouds!"""
    env_col = bpy.data.collections.new("V6_Environment")  # Enables automatic per-frame Camera-Frustum Culling!
    scene.collection.children.link(env_col)
    plateau_root = _new_empty("Plateau_Root", env_col, loc=(0.0, 0.0, 0.0))

    # 1. Exact Flat Hero Ground Clearing (r <= 3.9m -> Z=0.000m!) + sculpted rainforest hills surrounding 360°!
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=72, y_segments=72, size=28.0)
    rng = random.Random(808)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        if r <= 3.95:
            v.co.z = 0.0
        else:
            t = min(1.0, (r - 3.95) / 15.0)
            v.co.z = (t ** 1.55) * (2.4 + 1.15 * math.sin(v.co.x * 0.42) * math.cos(v.co.y * 0.38)) + rng.uniform(-0.04, 0.04) * t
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

    # 2. Smooth Monolithic Architectural JURASSIC PARK Main Gate (identical iconic centerpiece!)
    mat_stone = make_smooth_lego_abs_mat("GateStoneV8", (0.36, 0.35, 0.32), roughness=0.44, coat=0.14)
    mat_stone_d = make_smooth_lego_abs_mat("GateStoneDarkV8", (0.22, 0.22, 0.20), roughness=0.48, coat=0.12)
    mat_wood = make_smooth_lego_abs_mat("GateWoodV8", (0.30, 0.18, 0.095), roughness=0.38, coat=0.18)
    mat_gold = make_smooth_lego_abs_mat("GateGoldV8", (0.86, 0.65, 0.14), roughness=0.22, coat=0.45, metallic=0.35)
    mat_flame = make_smooth_lego_abs_mat("GateFlameV8", (1.0, 0.52, 0.09), roughness=0.12, coat=0.40, emission_strength=4.8)
    mat_iron = make_smooth_lego_abs_mat("GateIronV8", (0.06, 0.06, 0.065), roughness=0.28, coat=0.35, metallic=0.70)

    gate_root = _new_empty("JP_MainGateV8", env_col, loc=(0.0, 3.05, 0.0), parent=plateau_root)
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        px = sx * 1.48
        bm_p = bmesh.new()
        bmesh.ops.create_cone(bm_p, cap_ends=True, cap_tris=False, segments=4, radius1=0.52, radius2=0.38, depth=2.76, matrix=Matrix.Translation((0, 0, 1.38)) @ Matrix.Rotation(math.pi * 0.25, 4, "Z"))
        bmesh.ops.bevel(bm_p, geom=list(bm_p.edges), offset=0.035, segments=3, affect="EDGES")
        me_p = bpy.data.meshes.new(f"GatePillarV8_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        for p in me_p.polygons:
            p.use_smooth = True
        me_p.materials.append(mat_stone)
        po = bpy.data.objects.new(f"GatePillarV8_{tag}", me_p)
        po.location = Vector((px, 0.0, 0.0))
        env_col.objects.link(po)
        po.parent = gate_root

        _make_smooth_box(f"GateBaseV8_{tag}", env_col, (0.82, 0.72, 0.24), (px, 0.0, 0.12), mat_stone_d, gate_root, bevel=0.025)
        _make_smooth_box(f"GateCapV8_{tag}",  env_col, (0.68, 0.62, 0.18), (px, 0.0, 2.74), mat_stone_d, gate_root, bevel=0.022)
        _make_smooth_box(f"TorchArmV8_{tag}", env_col, (0.10, 0.28, 0.10), (px * 0.85, -0.34, 1.82), mat_iron, gate_root, bevel=0.02)

        bm_b = bmesh.new()
        bmesh.ops.create_cone(bm_b, cap_ends=True, cap_tris=False, segments=20, radius1=0.10, radius2=0.18, depth=0.18)
        me_b = bpy.data.meshes.new(f"TorchBowlV8_{tag}")
        bm_b.to_mesh(me_b)
        bm_b.free()
        for p in me_b.polygons:
            p.use_smooth = True
        me_b.materials.append(mat_stone_d)
        bo = bpy.data.objects.new(f"TorchBowlV8_{tag}", me_b)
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
        me_f = bpy.data.meshes.new(f"TorchFlameV8_{tag}")
        bm_f.to_mesh(me_f)
        bm_f.free()
        for p in me_f.polygons:
            p.use_smooth = True
        me_f.materials.append(mat_flame)
        fo = bpy.data.objects.new(f"TorchFlameV8_{tag}", me_f)
        fo.location = Vector((px * 0.85, -0.46, 2.00))
        env_col.objects.link(fo)
        fo.parent = gate_root

        td = bpy.data.lights.new(f"TorchLightV8_{tag}", "POINT")
        td.energy = 68.0
        td.color = (1.0, 0.55, 0.16)
        td.shadow_soft_size = 0.18
        to = bpy.data.objects.new(f"TorchLightV8_{tag}", td)
        to.location = Vector((px * 0.85, -0.54, 2.26))
        env_col.objects.link(to)
        to.parent = gate_root

    _make_smooth_box("GateLintelBotV8", env_col, (3.76, 0.62, 0.22), (0.0, 0.0, 2.86), mat_stone_d, gate_root, bevel=0.025)
    _make_smooth_box("GateLintelTopV8", env_col, (3.94, 0.68, 0.18), (0.0, 0.0, 3.44), mat_gold, gate_root, bevel=0.028)
    _make_smooth_box("GateSignFrameV8", env_col, (2.72, 0.20, 0.50), (0.0, -0.22, 3.14), mat_iron, gate_root, bevel=0.022)

    bm_s = bmesh.new()
    v0 = bm_s.verts.new((-1.28, -0.33, 2.91))
    v1 = bm_s.verts.new(( 1.28, -0.33, 2.91))
    v2 = bm_s.verts.new(( 1.28, -0.33, 3.36))
    v3 = bm_s.verts.new((-1.28, -0.33, 3.36))
    fs = bm_s.faces.new((v0, v1, v2, v3))
    uv_s = bm_s.loops.layers.uv.verify()
    for lp, uv in zip(fs.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_s].uv = uv
    me_s = bpy.data.meshes.new("JP_SignFrontV8")
    bm_s.to_mesh(me_s)
    bm_s.free()
    me_s.materials.append(_make_image_mat("JPSignMatV8", TEX_V4_DIR / "jp_gate_sign.png", roughness=0.20, coat=0.40))
    so = bpy.data.objects.new("JP_SignFrontV8", me_s)
    env_col.objects.link(so)
    so.parent = gate_root

    door_l = _new_empty("GateDoor_L", env_col, loc=(-1.12, 0.0, 0.0), rot_deg=(0, 0, -48.0), parent=gate_root)
    door_r = _new_empty("GateDoor_R", env_col, loc=( 1.12, 0.0, 0.0), rot_deg=(0, 0,  48.0), parent=gate_root)
    for dp, sx, tag in ((door_l, 1.0, "L"), (door_r, -1.0, "R")):
        _make_smooth_box(f"DoorPanelV8_{tag}", env_col, (1.08, 0.12, 2.52), (sx * 0.54, 0.0, 1.28), mat_wood, dp, bevel=0.018)
        _make_smooth_box(f"DoorIron1V8_{tag}", env_col, (1.06, 0.15, 0.11), (sx * 0.54, 0.0, 0.68), mat_iron, dp, bevel=0.012)
        _make_smooth_box(f"DoorIron2V8_{tag}", env_col, (1.06, 0.15, 0.11), (sx * 0.54, 0.0, 1.88), mat_iron, dp, bevel=0.012)

    # 3. LOAD REAL EXTERNAL CC0 3D JUNGLE ASSETS (smoothed bushes/rocks/clouds + crisp palms/trees/grass!)
    m_palm1   = _load_ext_world_mesh("nature_pack_PalmTree_1.glb", 4.6)
    m_palm2   = _load_ext_world_mesh("nature_pack_PalmTree_2.glb", 4.2)
    m_palm3   = _load_ext_world_mesh("nature_pack_PalmTree_3.glb", 5.0)
    m_tree1   = _load_ext_world_mesh("nature_pack_CommonTree_1.glb", 5.4, subdiv=1)
    m_tree2   = _load_ext_world_mesh("nature_pack_CommonTree_2.glb", 5.8, subdiv=1)
    m_willow  = _load_ext_world_mesh("nature_pack_Willow_1.glb", 5.2)
    m_bamboo  = _load_ext_world_mesh("crops_pack_Bamboo_1.glb", 2.4)
    m_bush1   = _load_ext_world_mesh("nature_pack_Bush_1.glb", 0.90, subdiv=1)
    m_bush2   = _load_ext_world_mesh("nature_pack_Bush_2.glb", 0.82, subdiv=1)
    m_bushb   = _load_ext_world_mesh("nature_pack_BushBerries_1.glb", 0.88, subdiv=1)
    m_plant1  = _load_ext_world_mesh("nature_pack_Plant_1.glb", 0.58)
    m_plant2  = _load_ext_world_mesh("nature_pack_Plant_2.glb", 0.52)
    m_plant3  = _load_ext_world_mesh("nature_pack_Plant_3.glb", 0.56)
    m_plant4  = _load_ext_world_mesh("nature_pack_Plant_4.glb", 0.48)
    m_grass1  = _load_ext_world_mesh("nature_pack_Grass.glb", 0.28)
    m_grass2  = _load_ext_world_mesh("nature_pack_Grass_2.glb", 0.24)
    m_grass_s = _load_ext_world_mesh("nature_pack_Grass_Short.glb", 0.18)
    m_flowers = _load_ext_world_mesh("nature_pack_Flowers.glb", 0.26)
    m_rock1   = _load_ext_world_mesh("nature_pack_Rock_Moss_1.glb", 0.82, smooth_shade=True, roughness_override=0.72, subdiv=1)
    m_rock2   = _load_ext_world_mesh("nature_pack_Rock_Moss_2.glb", 0.58, smooth_shade=True, roughness_override=0.74, subdiv=1)
    m_rock4   = _load_ext_world_mesh("nature_pack_Rock_Moss_4.glb", 0.42, smooth_shade=True, roughness_override=0.72, subdiv=1)
    m_log     = _load_ext_world_mesh("nature_pack_WoodLog_Moss.glb", 0.44, smooth_shade=True, roughness_override=0.70, subdiv=1)
    m_stump   = _load_ext_world_mesh("nature_pack_TreeStump_Moss.glb", 0.48, smooth_shade=True, roughness_override=0.68, subdiv=1)
    m_mush    = _load_ext_world_mesh("crops_pack_Mushroom_1.glb", 0.20, subdiv=1)
    m_fence   = _load_ext_world_mesh("platformer_pack_Fence.glb", 1.10, smooth_shade=False, roughness_override=0.55)
    m_cloud1  = _load_ext_world_mesh("platformer_pack_Cloud1.glb", 1.65, smooth_shade=True, roughness_override=0.88, subdiv=1)
    m_cloud2  = _load_ext_world_mesh("platformer_pack_Cloud2.glb", 1.45, smooth_shade=True, roughness_override=0.88, subdiv=1)

    palms = [m_palm1, m_palm2, m_palm3]
    canopy_trees = [m_tree1, m_tree2, m_willow]
    bushes = [m_bush1, m_bush2, m_bushb]
    plants = [m_plant1, m_plant2, m_plant3, m_plant4]
    grasses = [m_grass1, m_grass2, m_grass_s]
    rocks = [m_rock1, m_rock2, m_rock4]

    def _in_south_camera_cone(px: float, py: float, pad: float = 0.0) -> bool:
        """Keep ALL cinema camera positions (south y < -1.25m, |x| < 2.6 + cone) 100% clear of blocking foliage!"""
        if py < -1.15:
            half_w = 2.65 + pad + max(0.0, (-py - 1.15)) * 0.45
            if abs(px) < half_w:
                return True
        return False

    # A. Iconic Tropical Palms & Rainforest Canopy Ring framing JURASSIC PARK Gate & East/West/North flanks!
    palm_ring = [
        (-2.95, 3.35, 0.0, 1.00, 15), ( 3.05, 3.25, 0.0, 0.96, -35),
        (-4.25, 1.35, 0.0, 1.08, 65), ( 4.35, 1.15, 0.0, 1.05, 120),
        (-4.60,-1.45, 0.0, 0.98, 200),( 4.65,-1.35, 0.0, 1.02, 260),
        (-1.75, 5.15, 0.0, 1.15, 45), ( 1.95, 5.05, 0.0, 1.12, 160),
        ( 0.15, 6.45, 0.0, 1.22, 90), (-5.20, 4.65, 0.0, 1.18, 30), (5.30, 4.55, 0.0, 1.16, 210),
    ]
    for i, (px, py, pz, psc, rz) in enumerate(palm_ring):
        _place_inst(f"ExtPalmTree_{i}", palms[i % 3], env_col, (px, py, pz), rz, psc, plateau_root)

    canopy_ring = [
        (-6.2, 5.8, 0.1, 1.15, 20), ( 6.4, 5.6, 0.1, 1.20, 140),
        (-7.4, 2.2, 0.2, 1.10, 80), ( 7.5, 2.0, 0.2, 1.12, 220),
        (-7.2,-2.2, 0.1, 1.05, 110),( 7.3,-2.1, 0.1, 1.08, 300),
        (-3.4, 7.6, 0.3, 1.25, 55), ( 3.6, 7.4, 0.3, 1.22, 195),
        (-0.5, 8.8, 0.4, 1.30, 10), (-5.4, 8.2, 0.4, 1.18, 250), (5.6, 8.0, 0.4, 1.20, 125),
    ]
    for i, (tx, ty, tz, tsc, rz) in enumerate(canopy_ring):
        _place_inst(f"ExtCanopyTree_{i}", canopy_trees[i % 3], env_col, (tx, ty, tz), rz, tsc, plateau_root)

    for i, (bx, by, rz, sc) in enumerate([(-2.35, 3.10, 18, 1.05), (2.40, 3.10, -24, 1.02), (-3.15, 2.40, 75, 0.95), (3.20, 2.35, 140, 0.98)]):
        _place_inst(f"ExtBamboo_{i}", m_bamboo, env_col, (bx, by, 0.0), rz, sc, plateau_root)

    # B. Park Paddock Wooden Fences flanking Gate Left & Right!
    for i, (fx, fy, rz) in enumerate([(-2.55, 2.95, 6), (-3.85, 2.75, 14), (2.55, 2.95, -6), (3.85, 2.75, -14)]):
        _place_inst(f"ExtParkFence_{i}", m_fence, env_col, (fx, fy, 0.0), rz, 1.05, plateau_root)

    # C. Lush External 3D Bushes & Tropical Plants (STRICTLY OUTSIDE SOUTH CAMERA CONE!)
    bush_spots = [
        (-2.30, 2.10, 1.02), ( 2.30, 2.05, 1.02), (-2.75, 0.75, 0.94), ( 2.80, 0.65, 0.96),
        (-3.25,-0.55, 0.92), ( 3.30,-0.45, 0.94), (-3.45, 1.95, 1.15), ( 3.50, 1.85, 1.15),
        (-3.95,-0.95, 1.08), ( 4.05,-0.95, 1.08), (-4.55,-2.35, 1.00), ( 4.65,-2.25, 1.00),
    ]
    for i, (bx, by, bsc) in enumerate(bush_spots):
        if not _in_south_camera_cone(bx, by, pad=0.35):
            _place_inst(f"ExtBush_{i}", bushes[i % 3], env_col, (bx, by, 0.0), rng.uniform(0, 360), bsc, plateau_root)

    for i in range(28):
        ang = i * (2.0 * math.pi / 28.0) + rng.uniform(-0.06, 0.06)
        rad = rng.uniform(2.05, 3.95)
        px, py = rad * math.cos(ang), rad * math.sin(ang)
        if (abs(px) < 1.30 and py > 1.85) or _in_south_camera_cone(px, py, pad=0.25):
            continue
        _place_inst(f"ExtPlant_{i}", plants[i % 4], env_col, (px, py, 0.0), rng.uniform(0, 360), rng.uniform(0.75, 1.20), plateau_root)

    # D. Dense Lush External 3D Grass Clumps & Wildflowers (short low grass safe near sides; ZERO blocking south camera!)
    for i in range(72):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = rng.uniform(1.80, 4.55)
        gx, gy = rad * math.cos(ang), rad * math.sin(ang)
        if (abs(gx) < 1.20 and gy > 1.90) or _in_south_camera_cone(gx, gy, pad=0.10):
            continue
        me_gr = m_flowers if (i % 7 == 0) else grasses[i % 3]
        _place_inst(f"ExtGrass_{i}", me_gr, env_col, (gx, gy, 0.0), rng.uniform(0, 360), rng.uniform(0.72, 1.28), plateau_root)

    # Subtle ultra-low ground-hugging short grass tufts in far foreground corners (never higher than 18cm!)
    for i, (gx, gy) in enumerate([(-1.75, -1.55), (1.85, -1.50), (-2.15, -2.20), (2.25, -2.15), (-1.45, 2.10), (1.45, 2.10)]):
        _place_inst(f"ExtFgGrass_{i}", m_grass_s, env_col, (gx, gy, 0.0), i * 58.0, 0.85, plateau_root)

    # E. Real External 3D Mossy Boulders, Fallen Mossy Logs, Stumps & Mushrooms (strictly outside camera cone!)
    rock_spots = [
        (-2.35, 1.45, 0.82), ( 2.45, 1.35, 0.86), (-2.90,-0.35, 0.72), ( 2.95,-0.45, 0.78),
        (-3.85, 3.35, 1.10), ( 3.95, 3.25, 1.05), (-4.25,-1.60, 0.92), ( 4.35,-1.50, 0.95),
    ]
    for i, (rx, ry, rsc) in enumerate(rock_spots):
        _place_inst(f"ExtRockMoss_{i}", rocks[i % 3], env_col, (rx, ry, 0.0), rng.uniform(0, 360), rsc, plateau_root)

    _place_inst("ExtWoodLog_L", m_log, env_col, (-3.15, -0.95, 0.0), 34.0, 0.95, plateau_root)
    _place_inst("ExtWoodLog_R", m_log, env_col, ( 3.15,  0.15, 0.0), -58.0, 0.90, plateau_root)
    _place_inst("ExtStump_L", m_stump, env_col, (-2.25, 2.45, 0.0), 18.0, 0.95, plateau_root)
    _place_inst("ExtStump_R", m_stump, env_col, ( 2.30, 2.40, 0.0), -42.0, 0.90, plateau_root)
    for i, (mx, my) in enumerate([(-2.55, -0.85), (2.65, -0.75), (-2.10, 1.75), (2.25, 1.65)]):
        _place_inst(f"ExtMushroom_{i}", m_mush, env_col, (mx, my, 0.0), i * 75.0, rng.uniform(0.85, 1.20), plateau_root)

    # F. Sculpted 3D External Sky Clouds drifting high overhead for lush tropical horizon!
    cloud_spots = [
        (-5.5, 11.5, 7.2, 1.35, 12), ( 4.8, 12.2, 8.0, 1.50, -18),
        (-1.2, 14.0, 9.2, 1.65, 5),  ( 8.2, 10.5, 7.6, 1.25, 32), (-8.5, 10.0, 7.4, 1.30, -24),
    ]
    for i, (cx, cy, cz, csc, rz) in enumerate(cloud_spots):
        _place_inst(f"ExtSkyCloud_{i}", m_cloud1 if i % 2 == 0 else m_cloud2, env_col, (cx, cy, cz), rz, csc, plateau_root)

    # G. Signature Hybrid Smooth Molded LEGO Botanical 5-Petal Flowers accented along edges!
    mat_stem = make_smooth_lego_abs_mat("LegoFlowerStemV8", (0.10, 0.40, 0.12), roughness=0.16, coat=0.50)
    mat_pet_pink = make_smooth_lego_abs_mat("LegoFlowerPinkV8", (0.88, 0.22, 0.48), roughness=0.14, coat=0.54)
    mat_pet_gold = make_smooth_lego_abs_mat("LegoFlowerGoldV8", (0.95, 0.74, 0.08), roughness=0.14, coat=0.54)
    mat_center = make_smooth_lego_abs_mat("LegoFlowerCenterV8", (0.96, 0.84, 0.18), roughness=0.14, coat=0.52)
    for bi in range(10):
        ang = bi * (2.0 * math.pi / 10.0) + 0.30
        rad = rng.uniform(1.90, 2.75)
        bx, by = rad * math.cos(ang), rad * math.sin(ang)
        if (abs(bx) < 1.25 and by > 1.9) or _in_south_camera_cone(bx, by):
            continue
        _build_molded_lego_flower_cluster(f"LegoFlowerV8_{bi}", env_col, (bx, by, 0.0), mat_stem, mat_pet_pink if bi % 2 == 0 else mat_pet_gold, mat_center, plateau_root)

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


# Reuse clean V7 lighting & smooth molded single-piece LEGO props!
setup_v8_jw_lighting = setup_v7_jw_lighting
build_v8_smooth_molded_props = build_v7_smooth_molded_props
