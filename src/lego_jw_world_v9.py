"""V9 Super-Detailed V5-Style Isla Nublar Jungle World + RicksClips Aerial Mist Compositor!

Keeps EVERY signature visual win of V5 (split-leaflet palms, 38 feathered compound ferns,
140+ real 3D pebbles & twigs, dappled palm shadow gobo, glossy LEGO botanical plants, brick-built
JURASSIC PARK Gate & electric paddock fences) — AND upgrades plain round shapes into crisp detailed geometry:
  - Bukit-Saurus V9: faceted armored head crest, brow armor, cheek horns, segmented neck plating,
    beveled rocky plateau armor + jagged rim osteoderms, elephantine knee/ankle parting cuffs, faceted mace tail club!
  - JP Main Gate V9: fluted stone pillars, stepped plinth bases, iron rivets/hinge straps,
    diagonal X-braces on wooden double doors, wrought-iron torch cages, climbing jungle vines!
  - Palms V9: sculpted coconut clusters tucked under crown + thicker central frond stems!
  - Boulders V9: chiseled angular layered limestone boulders (NO smooth round spheres!)
  - Clouds V9: crisp beveled diorama clouds!
  - RicksClips Studio v15 Blender 5.3 compositor_effects Aerial Mist!
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from src.lego_jurassic_dinosaurs import _add_back_stud_saddle, _add_bevel, _smooth_mesh
from src.lego_jurassic_materials import (
    get_jungle_bark_mat,
    get_jungle_foliage_mat,
    get_jungle_ground_mat,
    get_lego_abs_mat,
)
from src.lego_jurassic_world import (
    _build_bukit_saurus_v4,
    _build_lego_botanical_plant_mesh,
    _build_lego_jurassic_park_gate,
    _new_collection,
    _new_empty,
)
from src.lego_jw_models_v9 import _add_beveled_plate, _add_curved_claw, _add_dorsal_scute, _add_parting_collar
from src.lego_jw_world_v5 import (
    _build_3d_pebbles_and_twigs_scatter,
    _build_canopy_shadow_gobo,
    _build_feathered_fern_mesh,
    _build_feathered_palm_mesh,
    setup_v5_jw_cinema_lighting,
)


def _build_chiseled_rock_mesh(name: str = "ChiseledBoulderV9") -> bpy.types.Mesh:
    """Angular faceted layered limestone jungle boulder (replaces smooth round spheres!)."""
    mat_rock = get_jungle_bark_mat("ChiseledRockV9", (0.28, 0.27, 0.23))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.30)
    for i, v in enumerate(bm.verts):
        # Flatten stepped rock strata planes + sharp angular facet shifts!
        v.co.x *= 1.24 + 0.26 * math.sin(v.co.y * 9.0 + 0.6)
        v.co.y *= 0.96 + 0.24 * math.cos(v.co.x * 8.0 - 0.3)
        if v.co.z > 0.14:
            v.co.z = 0.14 + (v.co.z - 0.14) * 0.42  # Flat weathered top shelf!
        else:
            v.co.z *= 0.68
        v.co.z = max(0.0, v.co.z + 0.12)
        if i % 3 == 0:
            v.co *= 0.93
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.008, segments=1, affect="EDGES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False  # Crisp sculpted chiseled rock planes!
    me.materials.append(mat_rock)
    return me


def _upgrade_gate_v9(gate_root: bpy.types.Object, col: bpy.types.Collection) -> None:
    """Add fluted stone plinths, iron hinge straps, diagonal X-braces, torch cages & climbing vines to V5 Gate!"""
    mat_stone_d = get_lego_abs_mat("GatePlinthV9", (0.16, 0.15, 0.14), roughness=0.30, coat=0.18)
    mat_iron = get_lego_abs_mat("GateIronV9", (0.11, 0.12, 0.13), roughness=0.26, coat=0.32, metallic=0.82)
    mat_wood_d = get_lego_abs_mat("GateWoodBraceV9", (0.14, 0.08, 0.04), roughness=0.26, coat=0.22)
    mat_vine = get_jungle_foliage_mat("GateVineV9", (0.10, 0.32, 0.09), roughness=0.45)

    for sx, tag in ((-1, "L"), (1, "R")):
        px = sx * 1.35
        # Stepped armored plinth base + fluted vertical side ribs!
        _add_beveled_plate(f"GatePlinthBase_{tag}", col, gate_root, (0.76, 0.68, 0.24), (px, 0.0, 0.12), mat_stone_d, bevel_w=0.014)
        _add_beveled_plate(f"GateCrownTrim_{tag}", col, gate_root, (0.58, 0.56, 0.12), (px, 0.0, 2.86), mat_stone_d, bevel_w=0.012)
        for rx_o in (-0.28, 0.28):
            _add_beveled_plate(f"GateFlute_{tag}_{rx_o:.2f}", col, gate_root, (0.06, 0.56, 2.48), (px + rx_o, 0.0, 1.48), mat_stone_d, bevel_w=0.008)
        # Iron collar straps & rivets around pillars
        for sz in (0.72, 1.48, 2.24):
            _add_beveled_plate(f"GateStrap_{tag}_{sz:.1f}", col, gate_root, (0.64, 0.58, 0.07), (px, 0.0, sz), mat_iron, bevel_w=0.006)
        # Wrought-iron torch cage bars around brazier flame!
        for ang_d in (0, 90, 180, 270):
            rad = math.radians(ang_d)
            _add_beveled_plate(
                f"TorchCage_{tag}_{ang_d}", col, gate_root,
                (0.022, 0.022, 0.26), (px + 0.11 * math.cos(rad), -0.34 + 0.11 * math.sin(rad), 2.12),
                mat_iron, rot_deg=(0.0, 0.0, ang_d), bevel_w=0.003,
            )
        # Climbing beveled jungle vine wrapping front corner of each pillar!
        for vi in range(7):
            u = vi / 6.0
            vx = px - sx * (0.28 - 0.08 * math.sin(u * math.pi * 2.0))
            vz = 0.28 + u * 2.15
            _add_beveled_plate(f"GateVineLeaf_{tag}_{vi}", col, gate_root, (0.14, 0.07, 0.032), (vx, -0.30, vz), mat_vine, rot_deg=(18.0, sx * 22.0, sx * (25.0 + vi * 14.0)), bevel_w=0.006)

        # Diagonal X-braces + iron hinge brackets on wooden double doors!
        dp = bpy.data.objects.get(f"JurassicGate_DoorPiv_{tag}")
        if dp is not None:
            for ang_y in (36.0, -36.0):
                _add_beveled_plate(f"DoorXBrace_{tag}_{int(ang_y)}", col, dp, (0.98, 0.045, 0.095), (-sx * 0.50, -0.078, 1.05), mat_wood_d, rot_deg=(0.0, ang_y, 0.0), bevel_w=0.008)
            for hz in (0.42, 1.05, 1.68):
                _add_beveled_plate(f"DoorHinge_{tag}_{hz:.1f}", col, dp, (0.34, 0.055, 0.068), (-sx * 0.18, -0.082, hz), mat_iron, bevel_w=0.006)

    # Keystone crest centerpiece above sign!
    _add_beveled_plate("GateKeystone", col, gate_root, (0.38, 0.58, 0.24), (0.0, -0.02, 2.98), mat_stone_d, bevel_w=0.016)


def _upgrade_bukit_saurus_v9(bukit: dict, col: bpy.types.Collection) -> dict:
    """Super-detail V5's Bukit-Saurus (removes plain sphere head & plain cylinder legs -> armored Titan!)."""
    mat_moss = get_lego_abs_mat("BukitMossV9", (0.16, 0.34, 0.14), roughness=0.23, coat=0.28)
    mat_sage = get_lego_abs_mat("BukitSageV9", (0.24, 0.42, 0.20), roughness=0.23, coat=0.28)
    mat_dark = get_lego_abs_mat("BukitDarkV9", (0.09, 0.18, 0.08), roughness=0.28, coat=0.18)
    mat_belly = get_lego_abs_mat("BukitBellyV9", (0.72, 0.66, 0.50), roughness=0.24, coat=0.24)
    mat_claw = get_lego_abs_mat("BukitClawV9", (0.04, 0.04, 0.05), roughness=0.14, coat=0.45)

    head = bukit["head"]
    neck = bukit["neck"]
    tail = bukit["tail"]
    shell = bukit["shell_root"]

    # Angular head armor crest + stepped brow hoods sitting cleanly ABOVE eyes (never blocking BukitEye!)
    _add_beveled_plate("Bukit_HeadCrestV9", col, head, (0.58, 0.36, 0.10), (0.34, 0.0, 0.48), mat_moss, rot_deg=(0.0, 12.0, 0.0), bevel_w=0.028)
    _add_beveled_plate("Bukit_SnoutBridgeV9", col, head, (0.48, 0.24, 0.08), (0.78, 0.0, 0.34), mat_dark, rot_deg=(0.0, 18.0, 0.0), bevel_w=0.020)
    _add_beveled_plate("Bukit_JawBevelV9", col, bukit["jaw"], (0.46, 0.30, 0.09), (0.74, 0.0, -0.14), mat_moss, rot_deg=(0.0, -8.0, 0.0), bevel_w=0.022)
    for sy, tag in ((-1.0, "R"), (1.0, "L")):
        _add_beveled_plate(f"Bukit_BrowArmor_{tag}", col, head, (0.32, 0.16, 0.065), (0.54, sy * 0.46, 0.42), mat_dark, rot_deg=(sy * 14.0, 6.0, 0.0), bevel_w=0.018)
        _add_beveled_plate(f"Bukit_NostrilRim_{tag}", col, head, (0.12, 0.12, 0.07), (1.06, sy * 0.16, 0.21), mat_moss, bevel_w=0.020)
        _add_beveled_plate(f"Bukit_CheekPlate_{tag}", col, head, (0.30, 0.07, 0.16), (0.10, sy * 0.50, 0.12), mat_moss, bevel_w=0.018)
    _add_parting_collar("Bukit_NeckCollarV9", col, neck, (0.86, -1.02, 0.22), 0.40, 0.40, 0.09, mat_dark, rot_deg=(58.0, 42.0, 0.0))
    for ni, (nx, ny, nz) in enumerate([(0.26, -0.32, 0.34), (0.56, -0.68, 0.40)]):
        _add_dorsal_scute(f"Bukit_NeckScute_{ni}", col, neck, (nx, ny, nz), 0.22, 0.30, 0.18, mat_belly, pitch_deg=-15.0)

    # Armored parting knee/ankle cuffs + curved toe claws on all 4 pillar legs!
    for li, lp in enumerate(bukit["legs"]):
        _add_parting_collar(f"Bukit_KneeCuff_{li}", col, lp, (0.0, 0.0, -1.65), 0.44, 0.46, 0.12, mat_dark)
        _add_parting_collar(f"Bukit_AnkleCuff_{li}", col, lp, (0.0, 0.0, -3.10), 0.44, 0.46, 0.12, mat_dark)
        for ci, cy_o in enumerate((-0.26, 0.0, 0.26)):
            _add_curved_claw(f"Bukit_ToeClaw_{li}_{ci}", col, lp, (0.32 if lp.location.x > 0 else -0.32, cy_o, -3.45), 2.1, mat_claw, rot_deg=(0.0, 0.0, -90.0 if lp.location.x > 0 else 90.0))

    # Armored shell rim plates widened to hug expanded clearing (rx=2.76, ry=2.22)!
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0)
        _add_beveled_plate(
            f"Bukit_ShellPlate_{i}", col, shell,
            (0.46, 0.30, 0.16), (2.74 * math.cos(ang), 2.18 * math.sin(ang), -0.14),
            mat_dark if i % 2 == 0 else mat_sage, rot_deg=(0.0, 0.0, math.degrees(ang) + 90.0), bevel_w=0.04,
        )
    for ti in range(3):
        _add_dorsal_scute(f"Bukit_TailScute_{ti}", col, tail, (-0.42 - ti * 0.48, 0.0, 0.26 - ti * 0.05), 0.18, 0.28, 0.20, mat_belly, pitch_deg=0.0)
    for si in range(6):
        ang = si * (2.0 * math.pi / 6.0)
        _add_dorsal_scute(f"Bukit_ClubSpike_{si}", col, tail, (-1.95 + 0.36 * math.cos(ang), 0.36 * math.sin(ang), 0.06), 0.14, 0.22, 0.24, mat_belly, pitch_deg=math.degrees(ang))
    return bukit


def setup_v9_ricks_aerial_mist_and_lighting(scene: bpy.types.Scene) -> dict:
    """V5 Crisp Dappled Sunlight + RicksClips Studio v15 Aerial Mist Depth Separation + Soft Bokeh!"""
    light_rig = setup_v5_jw_cinema_lighting(scene)
    # Slightly richer golden key + gentle cool sky rim so bevels, scutes & dappled shadows sparkle!
    light_rig["sun"].data.energy = 4.95
    light_rig["sun"].data.angle = math.radians(1.8)  # Keeps crisp dappled palm shadows!
    light_rig["sun"].data.color = (1.0, 0.94, 0.82)
    light_rig["sun"].rotation_euler = (math.radians(52.0), math.radians(10.0), math.radians(-38.0))
    light_rig["fill"].data.energy = 32.0
    light_rig["fill"].data.color = (0.78, 0.90, 1.0)
    light_rig["rim"].data.energy = 195.0
    light_rig["rim"].data.color = (0.64, 0.86, 1.0)
    light_rig["bg_node"].inputs["Strength"].default_value = 1.08

    # Blender 5.3+ compositor_effects Aerial Mist (gracefully skipped on Blender 4.x LTS)
    world = scene.world
    world.mist_settings.use_mist = True
    world.mist_settings.start = 4.8
    world.mist_settings.depth = 26.0
    world.mist_settings.falloff = "QUADRATIC"
    scene.view_layers[0].use_pass_mist = True

    if hasattr(scene, "compositor_effects"):
        fx = scene.compositor_effects.new("V9_AerialMist")
        fx.enable_for_render = True
        ng = bpy.data.node_groups.new("V9AerialMistTree", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        fx.node_group = ng
        nt, lk = ng.nodes, ng.links
        gi = nt.new("NodeGroupInput")
        go = nt.new("NodeGroupOutput")
        rl = nt.new("CompositorNodeRLayers")
        mul = nt.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 0.24
        mix = nt.new("ShaderNodeMix")
        mix.name = "AerialMistMix"
        mix.data_type = "RGBA"
        mix.blend_type = "MIX"
        mix.clamp_factor = True
        mix.inputs[7].default_value = (0.50, 0.74, 0.96, 1.0)
        lk.new(rl.outputs["Mist"], mul.inputs[0])
        lk.new(mul.outputs["Value"], mix.inputs[0])
        lk.new(gi.outputs["Image"], mix.inputs[6])
        lk.new(mix.outputs[2], go.inputs["Image"])

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.12
    return light_rig


def build_world_v9() -> dict:
    """Build Complete V9 Super-Detailed V5-Style Jungle World!"""
    rng = random.Random(1993)
    canyon_col = _new_collection("Canyon_Static")
    plateau_col = _new_collection("BukitSaurus_Plateau")
    clouds_col = _new_collection("LEGO_Clouds")

    mat_ground = get_jungle_ground_mat()
    mat_ridge = get_jungle_foliage_mat("DistantJungleRidgeV9", (0.08, 0.21, 0.08), roughness=0.72)
    mat_volcano = get_jungle_bark_mat("IslaVolcanoV9", (0.14, 0.16, 0.18))
    mat_cloud = get_lego_abs_mat("StylizedCloudV9", (0.94, 0.95, 0.97), roughness=0.82, coat=0.0, emission_strength=0.14)
    mat_coconut = get_jungle_bark_mat("CoconutV9", (0.20, 0.12, 0.06))

    # 1. Valley floor + faceted stepped jungle mountain peaks + overhead dappled leaf shadow gobo
    bm_fl = bmesh.new()
    bmesh.ops.create_grid(bm_fl, x_segments=28, y_segments=28, size=18.0)
    uv_fl = bm_fl.loops.layers.uv.verify()
    for v in bm_fl.verts:
        r = math.hypot(v.co.x, v.co.y)
        hill = max(0.0, (r - 6.2) * 0.42) + (0.35 * math.sin(v.co.x * 0.45) * math.cos(v.co.y * 0.45) if r > 6.5 else 0.0)
        v.co.z = -2.20 + hill
    for face in bm_fl.faces:
        for lp in face.loops:
            lp[uv_fl].uv = ((lp.vert.co.x + 18.0) / 36.0, (lp.vert.co.y + 18.0) / 36.0)
    me_fl = bpy.data.meshes.new("IslaNublar_CanyonFloor")
    bm_fl.to_mesh(me_fl)
    bm_fl.free()
    _smooth_mesh(me_fl)
    me_fl.materials.append(mat_ground)
    canyon_col.objects.link(bpy.data.objects.new("IslaNublar_CanyonFloor", me_fl))

    for i in range(28):
        ang = (i / 28.0) * 2.0 * math.pi
        rad = 15.5 + 2.0 * math.sin(i * 1.7)
        h_peak = 5.5 + 3.2 * ((i * 7) % 4) / 3.0
        bm_mt = bmesh.new()
        bmesh.ops.create_cone(bm_mt, cap_ends=True, cap_tris=False, segments=8, radius1=4.8, radius2=0.85, depth=h_peak)
        for v in bm_mt.verts:
            v.co.x *= 1.0 + 0.18 * math.sin(v.co.z * 1.4 + i)
            v.co.y *= 1.0 + 0.18 * math.cos(v.co.z * 1.2 + i)
        me_mt = bpy.data.meshes.new(f"IslaJunglePeak_{i}")
        bm_mt.to_mesh(me_mt)
        bm_mt.free()
        for p in me_mt.polygons:
            p.use_smooth = False  # Crisp chiseled mountain ridges!
        me_mt.materials.append(mat_volcano if i % 5 == 0 else mat_ridge)
        mto = bpy.data.objects.new(f"IslaJunglePeak_{i}", me_mt)
        mto.location = Vector((rad * math.cos(ang), rad * math.sin(ang), -2.2 + h_peak * 0.45))
        canyon_col.objects.link(mto)

    _build_canopy_shadow_gobo(canyon_col)

    # 2. Moving Plateau + Super-Detailed Armored Bukit-Saurus V9
    plateau_parent = _new_empty("Plateau_Parent", plateau_col, loc=(0.0, 0.0, 0.0))
    bukit_saurus = _build_bukit_saurus_v4(plateau_col, plateau_parent)
    _upgrade_bukit_saurus_v9(bukit_saurus, plateau_col)

    bm_cl = bmesh.new()
    bmesh.ops.create_grid(bm_cl, x_segments=44, y_segments=44, size=3.05)
    uv_cl = bm_cl.loops.layers.uv.verify()
    for v in bm_cl.verts:
        nx, ny = v.co.x / 2.95, v.co.y / 2.40
        nr = math.hypot(nx, ny)
        if nr > 1.0:
            v.co.x /= nr
            v.co.y /= nr
            nr = 1.0
        micro = 0.008 * math.sin(v.co.x * 11.0) * math.cos(v.co.y * 9.5)
        if nr < 0.78:
            v.co.z = micro * 0.45
        else:
            edge_u = (nr - 0.78) / 0.22
            v.co.z = 0.08 * math.sin(edge_u * math.pi * 0.75) - 0.14 * (edge_u ** 2.2) + micro
    for face in bm_cl.faces:
        for lp in face.loops:
            lp[uv_cl].uv = ((lp.vert.co.x + 3.05) / 6.10, (lp.vert.co.y + 3.05) / 6.10)
    me_cl = bpy.data.meshes.new("JungleClearing_Ground")
    bm_cl.to_mesh(me_cl)
    bm_cl.free()
    _smooth_mesh(me_cl)
    me_cl.materials.append(mat_ground)
    cl_o = bpy.data.objects.new("JungleClearing_Ground", me_cl)
    plateau_col.objects.link(cl_o)
    cl_o.parent = plateau_parent

    _build_3d_pebbles_and_twigs_scatter(plateau_col, plateau_parent)

    # 3. Upgraded Brick-Built LEGO JURASSIC PARK Main Gate (fluted pillars, X-braces, torch cages, vines!)
    gate_root = _build_lego_jurassic_park_gate(plateau_col, plateau_parent)
    _upgrade_gate_v9(gate_root, plateau_col)

    # 4. Chiseled Angular Layered Limestone Boulders (NO round smooth balls!)
    rock_me = _build_chiseled_rock_mesh("ChiseledBoulderV9")
    ped_x, ped_y = 0.64, -0.08
    ped_o = bpy.data.objects.new("PedestalRock", rock_me)
    ped_o.location = Vector((ped_x, ped_y, -0.02))
    ped_o.scale = Vector((0.88, 0.88, 0.68))
    plateau_col.objects.link(ped_o)
    ped_o.parent = plateau_parent
    apple_pedestal_world = (ped_x, ped_y, 0.155)

    for bi, (rx, ry, sc) in enumerate([(1.38, 0.88, 1.12), (-1.48, 0.58, 1.25), (1.78, -0.55, 0.95), (-1.68, -0.95, 1.05), (0.98, 1.28, 0.92)]):
        ro = bpy.data.objects.new(f"JungleRock_{bi}", rock_me)
        ro.location = Vector((rx, ry, -0.03))
        ro.rotation_euler = (0.0, 0.0, bi * 1.1)
        ro.scale = Vector((sc, sc, sc * 0.8))
        plateau_col.objects.link(ro)
        ro.parent = plateau_parent

    # 5. Split-Leaflet Jurassic Park Palm Trees (+ Coconut Clusters!) & Compound Pinnate Feathered Ferns!
    palm_meshes = [_build_feathered_palm_mesh(v) for v in (0, 1, 2)]
    palm_tops = [(0.34, 0.16, 2.75), (-0.28, -0.12, 2.40), (0.18, 0.24, 3.05)]
    tree_objs: list[bpy.types.Object] = []
    # ALL palms strictly tucked INSIDE Bukit-Saurus's solid dirt plateau (ZERO floating trunks!)
    palm_specs = [
        (-2.12, 0.92, 0, 1.02, "HeroTreeL"),
        ( 2.08, 0.98, 2, 1.06, "HeroTreeR"),
        (-2.22, 0.05, 1, 0.96, "SidePalmW"),
        ( 2.22, 0.05, 0, 1.02, "SidePalmE"),
        (-1.82, 1.48, 2, 1.12, "GatePalmL"),
        ( 1.82, 1.48, 1, 1.10, "GatePalmR"),
        (-1.05, 1.88, 0, 1.16, "BackPalmL"),
        ( 1.08, 1.88, 2, 1.14, "BackPalmR"),
    ]
    for tx, ty, var, sc, tname in palm_specs:
        to = bpy.data.objects.new(tname, palm_meshes[var])
        to.location = Vector((tx, ty, -0.05))
        to.rotation_euler = (0.0, 0.0, var * 1.2 + tx * 0.4)
        to.scale = Vector((sc, sc, sc))
        plateau_col.objects.link(to)
        to.parent = plateau_parent
        # Add 3 coconuts tucked under palm frond crown!
        top_p = palm_tops[var]
        for ci in range(3):
            ca = ci * 2.0 * math.pi / 3.0
            bm_c = bmesh.new()
            bmesh.ops.create_icosphere(bm_c, subdivisions=1, radius=0.078)
            me_c = bpy.data.meshes.new(f"{tname}_Nut_{ci}")
            bm_c.to_mesh(me_c)
            bm_c.free()
            _smooth_mesh(me_c)
            me_c.materials.append(mat_coconut)
            co = bpy.data.objects.new(f"{tname}_Nut_{ci}", me_c)
            co.location = Vector((top_p[0] + 0.11 * math.cos(ca), top_p[1] + 0.11 * math.sin(ca), top_p[2] - 0.14))
            plateau_col.objects.link(co)
            co.parent = to
        tree_objs.append(to)

    tree_bird_perch_world = (-1.35, 0.90, 1.48)

    mat_leaf_fall = get_jungle_foliage_mat("FallLeafV9", (0.16, 0.42, 0.12))
    bm_flf = bmesh.new()
    bmesh.ops.create_uvsphere(bm_flf, u_segments=8, v_segments=6, radius=0.062)
    for v in bm_flf.verts:
        v.co.x *= 1.65
        v.co.y *= 0.60
        v.co.z *= 0.12
    me_flf = bpy.data.meshes.new("FallingTropicalLeafV9")
    bm_flf.to_mesh(me_flf)
    bm_flf.free()
    _smooth_mesh(me_flf)
    me_flf.materials.append(mat_leaf_fall)
    falling_leaves = []
    for li in range(10):
        ang = li * (2.0 * math.pi / 10.0)
        lo = bpy.data.objects.new(f"HeroTreeL_FallingLeaf_{li}", me_flf)
        lo.location = Vector((-1.42 + 0.42 * math.cos(ang), 0.92 + 0.36 * math.sin(ang), 1.68 + (li % 3) * 0.15))
        plateau_col.objects.link(lo)
        lo.parent = plateau_parent
        falling_leaves.append(lo)

    fern_meshes = [_build_feathered_fern_mesh(0), _build_feathered_fern_mesh(1)]
    fern_count = 0
    for _ in range(140):
        if fern_count >= 38:
            break
        fx, fy = rng.uniform(-2.20, 2.20), rng.uniform(-1.60, 1.80)
        if math.hypot(fx / 2.32, fy / 1.82) > 0.94:
            continue
        if -1.18 <= fx <= 1.28 and -1.70 <= fy <= 0.68:
            continue
        fo = bpy.data.objects.new(f"JungleFern_{fern_count}", fern_meshes[fern_count % 2])
        fo.location = Vector((fx, fy, -0.02))
        fo.rotation_euler = (0.0, 0.0, rng.uniform(0, 6.28))
        fsc = rng.uniform(0.78, 1.25)
        fo.scale = Vector((fsc, fsc, fsc))
        plateau_col.objects.link(fo)
        fo.parent = plateau_parent
        fern_count += 1

    lego_plant_me = _build_lego_botanical_plant_mesh()
    for pi in range(18):
        ang = pi * (2.0 * math.pi / 18.0) + rng.uniform(-0.14, 0.14)
        rad_x, rad_y = rng.uniform(1.05, 1.98), rng.uniform(0.75, 1.44)
        px, py = rad_x * math.cos(ang), rad_y * math.sin(ang)
        if -0.95 <= px <= 1.05 and py < 0.45:
            continue
        lpo = bpy.data.objects.new(f"OfficialLegoPlant_{pi}", lego_plant_me)
        lpo.location = Vector((px, py, 0.0))
        lpo.rotation_euler = (0.0, 0.0, rng.uniform(0, 6.28))
        sc = rng.uniform(0.95, 1.38)
        lpo.scale = Vector((sc, sc, sc))
        plateau_col.objects.link(lpo)
        lpo.parent = plateau_parent

    # 6. Faceted Beveled Diorama Sky Clouds (replaces plain smooth ball clouds!)
    bm_cld = bmesh.new()
    for px, py, pz, r in [(0, 0, 0.2, 0.45), (-0.38, 0.04, 0.14, 0.32), (0.40, -0.02, 0.15, 0.34), (-0.16, 0.02, 0.36, 0.30), (0.18, -0.02, 0.32, 0.28)]:
        bmesh.ops.create_icosphere(bm_cld, subdivisions=1, radius=r, matrix=Matrix.Translation((px, py, pz)))
    bmesh.ops.bevel(bm_cld, geom=list(bm_cld.edges), offset=0.045, segments=1, affect="EDGES")
    me_cld = bpy.data.meshes.new("DioramaCloudV9")
    bm_cld.to_mesh(me_cld)
    bm_cld.free()
    for p in me_cld.polygons:
        p.use_smooth = False
    me_cld.materials.append(mat_cloud)

    cloud_specs = [
        (-5.5, 9.5, 5.4, 2.2), (0.8, 11.2, 6.0, 2.5), (6.4, 9.2, 5.5, 2.1),
        (-10.5, 6.8, 6.4, 2.6), (10.8, 5.8, 6.5, 2.4), (-3.0, 14.5, 7.6, 2.9),
        (4.5, 15.0, 8.2, 2.8), (-9.0, 13.0, 7.8, 2.7), (12.0, 12.0, 7.4, 2.6),
    ]
    clouds = []
    for idx, (cx, cy, cz, sc) in enumerate(cloud_specs):
        co = bpy.data.objects.new(f"Cloud_{idx}", me_cld)
        co.location = Vector((cx, cy, cz))
        co.scale = Vector((sc * 1.15, sc * 0.85, sc * 0.72))
        clouds_col.objects.link(co)
        clouds.append(co)

    return {
        "canyon_col": canyon_col,
        "plateau_col": plateau_col,
        "clouds_col": clouds_col,
        "plateau_parent": plateau_parent,
        "bukit_saurus": bukit_saurus,
        "trees": tree_objs,
        "falling_leaves": falling_leaves,
        "clouds": clouds,
        "apple_pedestal_world": apple_pedestal_world,
        "tree_bird_perch_world": tree_bird_perch_world,
        "frog_spot_world": (0.86, 0.34, 0.01),
    }
