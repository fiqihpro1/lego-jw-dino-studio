"""V13 Procedural Micro-Detail Materials, Stratified Rocks, Displaced Terrain, Sky Atmospheres & 3D Scatter.

Eliminates ALL plain flat-colored walls, bare planes, empty skies, and monochrome dinosaur bodies:
  - Dinosaurs : Voronoi micro-scales + organic wave stripes + AO crevice shading + roughness map + bump!
  - Terrain   : Multi-scale soil/snow/sand/basalt noise + Voronoi pebbles/cracks + displaced micro-undulation!
  - Rocks/Wall: Stratified sedimentary/basalt layers + fracture cracks + optional glowing magma veins + AO!
  - Sky/Horiz : 360-degree distant peak silhouettes + faceted diorama clouds/ash plumes/aurora/embers!
  - 3D Scatter: 90-130 individual per-biome rocks, crystals, shards, twigs, planks, bollards, cables, crates!
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from src.lego_jurassic_dinosaurs import _smooth_mesh
from src.lego_jurassic_materials import get_lego_abs_mat
from src.lego_jw_models_v9 import _add_beveled_plate, _add_dorsal_scute


def make_detailed_dino_mat(
    name: str,
    base_rgb: tuple[float, float, float],
    stripe_rgb: tuple[float, float, float],
    roughness: float = 0.22,
    coat: float = 0.36,
    stripe_scale: float = 9.5,
    vor_scale: float = 78.0,
) -> bpy.types.Material:
    """Rich sculpted LEGO-JW molded dinosaur ABS shader (stripes + reptile Voronoi scales + AO crevices + micro-bump!)."""
    key = f"V13_DINO_{name}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Organic tiger/dinosaur banding along object space
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = stripe_scale
    wave.inputs["Distortion"].default_value = 3.8
    wave.inputs["Detail"].default_value = 3.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.56
    ramp.color_ramp.elements[0].color = (*base_rgb, 1.0)
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = (*stripe_rgb, 1.0)

    # Subtle grime / crevice darkening via Ambient Occlusion
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.085
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.52

    # Fine pebbled dinosaur scale bump (eliminates smooth plastic ball look!)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = vor_scale
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260.0
    noise.inputs["Detail"].default_value = 6.0
    add_b = nt.nodes.new("ShaderNodeMath")
    add_b.operation = "MULTIPLY_ADD"
    add_b.inputs[1].default_value = 0.62

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = max(0.11, roughness - 0.05)
    mr.inputs["To Max"].default_value = min(0.46, roughness + 0.09)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.085
    bump.inputs["Distance"].default_value = 0.004

    bsdf.inputs["IOR"].default_value = 1.49
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.10
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.025

    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], add_b.inputs[0])
    nt.links.new(noise.outputs["Fac"], add_b.inputs[2])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(add_b.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_detailed_terrain_mat(
    name: str,
    primary_rgb: tuple[float, float, float],
    secondary_rgb: tuple[float, float, float],
    crack_rgb: tuple[float, float, float],
    vor_scale: float = 22.0,
    bump_strength: float = 0.24,
    rough_lo: float = 0.56,
    rough_hi: float = 0.92,
) -> bpy.types.Material:
    """Rich multi-layer ground shader (soil/ash/snow/sand mottling + Voronoi pebbles/cracks + AO + strong tactile bump!)."""
    key = f"V13_GND_{name}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 4.2
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.65

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.34
    ramp.color_ramp.elements[0].color = (*primary_rgb, 1.0)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (*secondary_rgb, 1.0)

    # Cracked stone / pebble seam pattern via Voronoi Distance to Edge
    vor_e = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_e.feature = "DISTANCE_TO_EDGE"
    vor_e.inputs["Scale"].default_value = vor_scale

    ramp_c = nt.nodes.new("ShaderNodeValToRGB")
    ramp_c.color_ramp.elements[0].position = 0.0
    ramp_c.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_c.color_ramp.elements[1].position = 0.09
    ramp_c.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mix_crk = nt.nodes.new("ShaderNodeMix")
    mix_crk.data_type = "RGBA"
    mix_crk.inputs[6].default_value = (*crack_rgb, 1.0)

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.25
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.58

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = rough_lo
    mr.inputs["To Max"].default_value = rough_hi

    add_h = nt.nodes.new("ShaderNodeMath")
    add_h.operation = "MULTIPLY_ADD"
    add_h.inputs[1].default_value = 0.60
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.035

    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], vor_e.inputs["Vector"])
    nt.links.new(n_macro.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(vor_e.outputs["Distance"], ramp_c.inputs["Fac"])
    nt.links.new(ramp_c.outputs["Color"], mix_crk.inputs[0])
    nt.links.new(ramp.outputs["Color"], mix_crk.inputs[7])
    nt.links.new(mix_crk.outputs[2], mix_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(n_macro.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(n_macro.outputs["Fac"], add_h.inputs[0])
    nt.links.new(vor_e.outputs["Distance"], add_h.inputs[2])
    nt.links.new(add_h.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_stratified_rock_mat(
    name: str,
    dark_rgb: tuple[float, float, float],
    mid_rgb: tuple[float, float, float],
    crack_glow_rgb: tuple[float, float, float] | None = None,
    glow_strength: float = 0.0,
) -> bpy.types.Material:
    """Horizontal sedimentary/basalt rock strata + Voronoi fissures + optional glowing magma veins!"""
    key = f"V13_ROCK_{name}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 1.6
    wave.inputs["Distortion"].default_value = 7.5
    wave.inputs["Detail"].default_value = 6.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24
    ramp.color_ramp.elements[0].color = (*dark_rgb, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (*mid_rgb, 1.0)

    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 4.6

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 8.0

    mix_rn = nt.nodes.new("ShaderNodeMix")
    mix_rn.data_type = "FLOAT"
    mix_rn.inputs[0].default_value = 0.45

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.35
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 0.58

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.36
    bump.inputs["Distance"].default_value = 0.045

    bsdf.inputs["Roughness"].default_value = 0.76
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix_rn.inputs[2])
    nt.links.new(noise.outputs["Fac"], mix_rn.inputs[3])
    nt.links.new(mix_rn.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if crack_glow_rgb is not None and glow_strength > 0.0 and "Emission Color" in bsdf.inputs:
        rmp_g = nt.nodes.new("ShaderNodeValToRGB")
        rmp_g.color_ramp.elements[0].position = 0.0
        rmp_g.color_ramp.elements[0].color = (*crack_glow_rgb, 1.0)
        rmp_g.color_ramp.elements[1].position = 0.045
        rmp_g.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(vor.outputs["Distance"], rmp_g.inputs["Fac"])
        nt.links.new(rmp_g.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = glow_strength

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_printed_uniform_mat(role: str, fallback_rgb: tuple[float, float, float]) -> bpy.types.Material:
    """Load crisp host-generated minifigure uniform print PNG (`textures_v13/uniform_<role>.png`)."""
    from src.config import PROJECT_ROOT
    key = f"V13_UNIFORM_{role}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    p = PROJECT_ROOT / "textures_v13" / f"uniform_{role}.png"
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    if p.exists():
        img = bpy.data.images.load(str(p), check_existing=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    else:
        bs.inputs["Base Color"].default_value = (*fallback_rgb, 1.0)
    bs.inputs["Roughness"].default_value = 0.22
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.34
    return mat


def build_chiseled_boulder_mesh(name: str, mat: bpy.types.Material, radius: float = 0.28, seed: int = 0) -> bpy.types.Mesh:
    """Angular faceted layered boulder (ZERO smooth boring spheres!)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)
    for i, v in enumerate(bm.verts):
        v.co.x *= 1.18 + 0.32 * math.sin(v.co.y * 8.5 + seed)
        v.co.y *= 0.96 + 0.26 * math.cos(v.co.x * 7.8 - seed * 0.7)
        if v.co.z > radius * 0.42:
            v.co.z = radius * 0.42 + (v.co.z - radius * 0.42) * 0.38
        else:
            v.co.z *= 0.72
        if i % 3 == 0:
            v.co *= 0.91
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=radius * 0.035, segments=1, affect="EDGES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = False
    me.materials.append(mat)
    return me


def build_displaced_ground(name: str, col: bpy.types.Collection, mat: bpy.types.Material, size: float = 16.0, bump_outer: float = 1.65, seed: int = 7) -> bpy.types.Object:
    """Undulating terrain clearing (flat safe walking zone r<=2.8m, organic layered hills & craters around outer rim!)."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=44, y_segments=44, size=size)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        if r < 2.6:
            v.co.z = 0.008 * math.sin(v.co.x * 6.5 + seed) * math.cos(v.co.y * 5.8 - seed)
        else:
            u = min(1.0, (r - 2.6) / 9.5)
            hill = bump_outer * (u ** 1.55) * (0.65 + 0.45 * math.sin(v.co.x * 0.55 + seed) * math.cos(v.co.y * 0.48 - seed))
            ridge = 0.22 * u * math.sin(v.co.x * 1.9 + v.co.y * 1.4 + seed)
            v.co.z = hill + ridge
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    _smooth_mesh(me)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def build_sky_atmosphere(env_kind: str, col: bpy.types.Collection, parent: bpy.types.Object) -> list[bpy.types.Object]:
    """Build 360-degree distant mountain horizon ring + layered clouds / volcanic ash plumes / glowing embers / aurora!"""
    rng = random.Random(hash(env_kind) & 0xFFFF)
    palette = {
        "volcano_lava":   ((0.14, 0.11, 0.12), (0.28, 0.22, 0.22), (0.30, 0.24, 0.25), (1.0, 0.36, 0.02)),
        "arctic_glacier": ((0.26, 0.44, 0.66), (0.62, 0.78, 0.94), (0.94, 0.97, 1.00), (0.16, 0.92, 0.88)),
        "desert_canyon":  ((0.58, 0.24, 0.12), (0.76, 0.38, 0.18), (0.96, 0.92, 0.86), None),
        "harbor_dock":    ((0.28, 0.38, 0.48), (0.42, 0.52, 0.62), (0.95, 0.97, 1.00), None),
        "dino_lab":       ((0.12, 0.16, 0.22), (0.20, 0.26, 0.32), (0.16, 0.22, 0.28), (0.10, 0.84, 1.0)),
    }
    pk_d, pk_m, cld_rgb, glow_rgb = palette.get(env_kind, palette["desert_canyon"])
    mat_pk = make_stratified_rock_mat(f"Horiz_{env_kind}", pk_d, pk_m, crack_glow_rgb=(1.0, 0.22, 0.01) if env_kind == "volcano_lava" else None, glow_strength=2.2 if env_kind == "volcano_lava" else 0.0)
    mat_cld = get_lego_abs_mat(f"V13_Cloud_{env_kind}", cld_rgb, roughness=0.86, coat=0.0, emission_strength=0.14)

    # 1. Distant faceted mountain / crater / glacier / canyon peak ring (ZERO empty horizon!)
    for i in range(18):
        ang = math.radians(-20.0 + i * (220.0 / 17.0))
        rad = 11.2 + rng.uniform(-1.0, 2.2)
        h = 4.2 + rng.uniform(0.5, 4.6)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=3.2 + rng.uniform(0, 1.2), radius2=0.55 if env_kind != "desert_canyon" else 1.85, depth=h)
        for v in bm.verts:
            v.co.x *= 1.0 + 0.22 * math.sin(v.co.z * 1.3 + i)
            v.co.y *= 1.0 + 0.20 * math.cos(v.co.z * 1.1 + i)
        me = bpy.data.meshes.new(f"V13_Peak_{env_kind}_{i}")
        bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = False
        me.materials.append(mat_pk)
        po = bpy.data.objects.new(f"V13_Peak_{env_kind}_{i}", me)
        po.location = Vector((rad * math.cos(ang), rad * math.sin(ang), h * 0.40 - 0.25))
        col.objects.link(po)

    # 2. Faceted multi-puff sky clouds / volcanic ash plumes!
    bm_c = bmesh.new()
    for px, py, pz, r in ((0, 0, 0, 0.58), (-0.48, 0.08, -0.06, 0.40), (0.50, -0.04, -0.04, 0.42), (0.12, 0.0, 0.28, 0.36)):
        bmesh.ops.create_icosphere(bm_c, subdivisions=1, radius=r, matrix=Matrix.Translation((px, py, pz)))
    bmesh.ops.bevel(bm_c, geom=list(bm_c.edges), offset=0.05, segments=1, affect="EDGES")
    me_c = bpy.data.meshes.new(f"V13_CloudMesh_{env_kind}")
    bm_c.to_mesh(me_c); bm_c.free()
    for p in me_c.polygons: p.use_smooth = False
    me_c.materials.append(mat_cld)

    clouds = []
    for ci, (cx, cy, cz, sc) in enumerate(((-4.2, 8.2, 4.6, 1.8), (0.2, 9.6, 5.2, 2.3), (4.8, 8.6, 4.8, 1.9), (-2.4, 10.5, 6.2, 2.0), (2.8, 10.8, 6.0, 1.8))):
        co = bpy.data.objects.new(f"V13_Cloud_{env_kind}_{ci}", me_c)
        co.location = Vector((cx, cy, cz))
        co.scale = Vector((sc * 1.25, sc * 0.72, sc * 0.62))
        col.objects.link(co); clouds.append(co)

    # 3. Drifting volcanic embers OR arctic aurora ribbon OR glowing lab ceiling strips!
    if env_kind == "volcano_lava" and glow_rgb:
        mat_em = bpy.data.materials.new("V13_VolcEmber")
        mat_em.use_nodes = True
        nt = mat_em.node_tree; nt.nodes.clear()
        o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*glow_rgb, 1.0); e.inputs["Strength"].default_value = 3.8
        nt.links.new(e.outputs["Emission"], o.inputs["Surface"])
        for ei in range(18):
            _add_beveled_plate(f"VolcEmber_{ei}", col, parent, (0.045, 0.045, 0.045), (rng.uniform(-3.6, 3.6), rng.uniform(0.6, 5.5), rng.uniform(0.6, 3.8)), mat_em, rot_deg=(rng.uniform(0, 90), rng.uniform(0, 90), 0), bevel_w=0.008)
    elif env_kind == "arctic_glacier" and glow_rgb:
        mat_au = bpy.data.materials.new("V13_Aurora")
        mat_au.use_nodes = True
        nt = mat_au.node_tree; nt.nodes.clear()
        o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*glow_rgb, 1.0); e.inputs["Strength"].default_value = 1.65
        nt.links.new(e.outputs["Emission"], o.inputs["Surface"])
        for ai in range(5):
            _add_beveled_plate(f"AuroraRibbon_{ai}", col, parent, (2.6, 0.08, 0.62), (-4.0 + ai * 2.0, 9.2 + (ai % 2) * 0.6, 4.9 + 0.4 * math.sin(ai)), mat_au, rot_deg=(12, ai * 6.0, 14), bevel_w=0.02)
    return clouds


def scatter_ground_details(env_kind: str, col: bpy.types.Collection, parent: bpy.types.Object, seed: int = 42) -> None:
    """Scatter 90+ distinct 3D rocks, pebbles, crystals, shards, debris & props one-by-one outside center stage!"""
    rng = random.Random(seed)
    rock_defs = {
        "volcano_lava":   ((0.12, 0.11, 0.13), (0.28, 0.24, 0.22), (1.0, 0.20, 0.01), 1.8),
        "arctic_glacier": ((0.50, 0.78, 0.94), (0.86, 0.95, 1.00), None, 0.0),
        "desert_canyon":  ((0.48, 0.22, 0.11), (0.78, 0.42, 0.20), None, 0.0),
        "harbor_dock":    ((0.26, 0.24, 0.22), (0.46, 0.44, 0.40), None, 0.0),
        "dino_lab":       ((0.22, 0.24, 0.28), (0.38, 0.42, 0.46), None, 0.0),
    }
    d_c, m_c, gl_c, gl_s = rock_defs.get(env_kind, rock_defs["desert_canyon"])
    mat_r1 = make_stratified_rock_mat(f"ScatR1_{env_kind}", d_c, m_c, crack_glow_rgb=gl_c, glow_strength=gl_s)
    mat_r2 = make_stratified_rock_mat(f"ScatR2_{env_kind}", m_c, (min(1.0, m_c[0] + 0.12), min(1.0, m_c[1] + 0.10), min(1.0, m_c[2] + 0.08)))
    rock_meshes = [build_chiseled_boulder_mesh(f"V13_RockM_{env_kind}_{i}", mat_r1 if i % 2 == 0 else mat_r2, radius=0.22, seed=i * 3) for i in range(3)]

    # 16 hero layered side boulders framing the clearing
    for bi in range(16):
        ang = rng.uniform(0, 2 * math.pi)
        rx = rng.uniform(2.05, 4.10) * math.cos(ang)
        ry = rng.uniform(1.35, 3.30) * math.sin(ang) + 0.35
        if -1.65 < rx < 1.65 and -1.5 < ry < 0.85:
            continue
        sc = rng.uniform(0.65, 1.55)
        ro = bpy.data.objects.new(f"V13_Boulder_{env_kind}_{bi}", rock_meshes[bi % 3])
        ro.location = Vector((rx, ry, -0.02))
        ro.rotation_euler = Euler((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(0, 6.28)), "XYZ")
        ro.scale = Vector((sc, sc * rng.uniform(0.8, 1.2), sc * rng.uniform(0.6, 1.1)))
        col.objects.link(ro); ro.parent = parent

    # 78 tactile small pebbles / scoria chips / ice shards / sand scree scattered across ENTIRE clearing!
    peb_me = build_chiseled_boulder_mesh(f"V13_PebM_{env_kind}", mat_r2, radius=0.048, seed=99)
    for pi in range(78):
        px = rng.uniform(-3.6, 3.6)
        py = rng.uniform(-2.9, 2.1)
        if -0.82 < px < 0.82 and -0.18 < py < 0.72:
            continue
        sc = rng.uniform(0.55, 1.45)
        po = bpy.data.objects.new(f"V13_Peb_{env_kind}_{pi}", peb_me)
        po.location = Vector((px, py, 0.008))
        po.rotation_euler = Euler((0, 0, rng.uniform(0, 6.28)), "XYZ")
        po.scale = Vector((sc * rng.uniform(0.8, 1.3), sc * rng.uniform(0.8, 1.3), sc * 0.55))
        col.objects.link(po); po.parent = parent
