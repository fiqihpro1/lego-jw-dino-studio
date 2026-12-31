"""V6 Hybrid LEGO Batman (2026) Isla Nublar World, Precision Brick Props & Exact Contact Sockets.

Key guarantees:
  - Hero clearing (r <= 3.8m) is mathematically flat at Z = 0.000m so feet & skateboard wheels NEVER sink or float!
  - Signature LEGO Batman (2026) warm-key vs cool-teal-rim lighting (AgX - Base Contrast, comfortable for kids' eyes!)
  - All hero props (Apple, Skateboard, Deal-With-It Shades, COD Crate + Courier Minifigure, Meteor, Gate) built from
    beveled LEGO ABS plastic with exact local Z=0 bottoms and exact bone/hand sockets!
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

from src.lego_brickifier_v6 import make_lego_batman_abs_mat
from src.lego_jw_world_v5 import (
    _build_canopy_shadow_gobo,
    _build_feathered_fern_mesh,
    _build_feathered_palm_mesh,
)


def _new_empty(name: str, col: bpy.types.Collection, loc=(0, 0, 0), rot_deg=(0, 0, 0), parent=None) -> bpy.types.Object:
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.08
    o.location = Vector(loc)
    o.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(o)
    if parent:
        o.parent = parent
    return o


def _make_beveled_brick(
    name: str,
    col: bpy.types.Collection,
    dim: tuple[float, float, float],
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    studs_xy: tuple[int, int] = (0, 0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0025,
) -> bpy.types.Object:
    """Create a crisp chamfered LEGO brick/plate with optional exact cylindrical top studs."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(dim), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(dim) * 0.16), segments=2, affect="EDGES")

    sx, sy = studs_xy
    if sx > 0 and sy > 0:
        px = dim[0] / sx
        py = dim[1] / sy
        sr = min(px, py) * 0.305
        sh = min(px, py) * 0.215
        for ix in range(sx):
            for iy in range(sy):
                cx = -dim[0] * 0.5 + (ix + 0.5) * px
                cy = -dim[1] * 0.5 + (iy + 0.5) * py
                bmesh.ops.create_cone(
                    bm, cap_ends=True, cap_tris=False, segments=14,
                    radius1=sr, radius2=sr * 0.94, depth=sh,
                    matrix=Matrix.Translation((cx, cy, dim[2] * 0.5 + sh * 0.5)),
                )

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(obj)
    if parent:
        obj.parent = parent
    return obj


def _make_image_mat(name: str, img_path: Path, roughness: float = 0.20, coat: float = 0.35) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if img_path.exists():
        img = bpy.data.images.load(str(img_path), check_existing=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.78, 0.62, 0.20, 1.0)
    return mat


def _make_v6_hybrid_ground_mat() -> bpy.types.Material:
    """Realistic damp-pebbled Isla Nublar jungle soil with soft sheen (matches LEGO Batman 2026 hybrid ground!)."""
    name = "IslaNublarGroundV6"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["IOR"].default_value = 1.42
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.14  # Subtle rainforest damp sheen!
        bsdf.inputs["Coat Roughness"].default_value = 0.32

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 4.8
    n1.inputs["Detail"].default_value = 10.0
    n1.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.30
    cr.color_ramp.elements[0].color = (0.09, 0.068, 0.048, 1.0)  # Deep damp rainforest soil
    e_mid = cr.color_ramp.elements.new(0.54)
    e_mid.color = (0.18, 0.135, 0.092, 1.0)                       # Warm earth gravel
    cr.color_ramp.elements[1].position = 0.74
    cr.color_ramp.elements[1].color = (0.09, 0.19, 0.075, 1.0)    # Rich moss patches
    nt.links.new(n1.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])

    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 36.0
    n2.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = 0.42
    mr.inputs["To Max"].default_value = 0.85
    nt.links.new(n2.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.42
    bump.inputs["Distance"].default_value = 0.018
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


# =============================================================================
# 1. LEGO BATMAN (2026) CINEMA LIGHTING RIG (WARM KEY + COOL TEAL RIM + TORCHES)
# =============================================================================
def setup_v6_lego_batman_lighting(scene: bpy.types.Scene) -> dict:
    """Warm golden-tropical daylight paired with signature LEGO Batman (2026) teal rim & comfortable AgX grading!"""
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.08

    world = bpy.data.worlds.new("IslaNublarV6World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.05

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.05
    mr.inputs["From Max"].default_value = 0.55
    cr = nt.nodes.new("ShaderNodeValToRGB")
    # Horizon warm atmospheric mist -> cool LEGO Batman teal-sky zenith!
    cr.color_ramp.elements[0].position = 0.0
    cr.color_ramp.elements[0].color = (0.42, 0.52, 0.54, 1.0)
    e1 = cr.color_ramp.elements.new(0.45)
    e1.color = (0.20, 0.38, 0.52, 1.0)
    cr.color_ramp.elements[1].position = 1.0
    cr.color_ramp.elements[1].color = (0.10, 0.22, 0.36, 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 1. Crisp Golden Tropical Sunlight (angle=1.8° casts sharp leaf shadows & gleamy brick highlights!)
    sd = bpy.data.lights.new("V6_SunKey", "SUN")
    sd.energy = 3.8
    sd.color = (1.0, 0.91, 0.78)
    sd.angle = math.radians(1.8)
    sun = bpy.data.objects.new("V6_SunKey", sd)
    scene.collection.objects.link(sun)
    sun.rotation_euler = Euler((math.radians(46.0), math.radians(8.0), math.radians(-38.0)), "XYZ")

    # 2. Signature LEGO Batman (2026) Cool Teal-Cyan Rim Light (traces EVERY chamfered brick silhouette!)
    rd = bpy.data.lights.new("V6_TealRim", "AREA")
    rd.energy = 380.0
    rd.color = (0.42, 0.78, 1.0)
    rd.size = 4.5
    rim = bpy.data.objects.new("V6_TealRim", rd)
    scene.collection.objects.link(rim)
    rim.location = Vector((-4.2, 3.6, 3.4))
    rim.rotation_euler = (Vector((0.0, 0.0, 0.9)) - rim.location).to_track_quat("-Z", "Y").to_euler()

    # 3. Soft Warm Front-Left Fill (keeps shadowed brick seams legible for kids' eyes!)
    fd = bpy.data.lights.new("V6_SoftFill", "AREA")
    fd.energy = 110.0
    fd.color = (0.92, 0.95, 1.0)
    fd.size = 5.0
    fill = bpy.data.objects.new("V6_SoftFill", fd)
    scene.collection.objects.link(fill)
    fill.location = Vector((-2.8, -4.6, 2.4))
    fill.rotation_euler = (Vector((0.0, 0.0, 0.8)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    # 4. Dynamic Meteor / Impact FX Light (starts at 0W)
    fxd = bpy.data.lights.new("V6_FxLight", "POINT")
    fxd.energy = 0.0
    fxd.color = (1.0, 0.52, 0.16)
    fxd.shadow_soft_size = 0.35
    fx = bpy.data.objects.new("V6_FxLight", fxd)
    scene.collection.objects.link(fx)
    fx.location = Vector((0.0, 0.0, 3.0))

    return {"world": world, "bg": bg, "sun": sun, "rim": rim, "fill": fill, "fx_light": fx}


# =============================================================================
# 2. BUILD HYBRID ISLA NUBLAR WORLD + BRICK-BUILT JURASSIC PARK MAIN GATE
# =============================================================================
def build_v6_isla_nublar_world(scene: bpy.types.Scene) -> dict:
    """Build hybrid realistic-terrain + LEGO brick-built Jurassic Park Main Gate & tropical LEGO jungle."""
    env_col = bpy.data.collections.new("V6_Environment")
    scene.collection.children.link(env_col)
    plateau_root = _new_empty("Plateau_Root", env_col, loc=(0.0, 0.0, 0.0))

    # 1. Exact Flat Hero Ground Clearing (r <= 3.8m -> Z=0.000 EXACT!) + sculpted outer hills beyond r > 4.2m!
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=64, y_segments=64, size=24.0)
    rng = random.Random(606)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        if r <= 3.9:
            v.co.z = 0.0  # MATHEMATICALLY FLAT HERO CONTACT ZONE!
        else:
            t = min(1.0, (r - 3.9) / 14.0)
            hill = (t ** 1.6) * (1.8 + 0.9 * math.sin(v.co.x * 0.45) * math.cos(v.co.y * 0.42))
            v.co.z = hill + rng.uniform(-0.04, 0.04) * t
    me_g = bpy.data.meshes.new("IslaNublar_ClearingV6")
    bm.to_mesh(me_g)
    bm.free()
    for p in me_g.polygons:
        p.use_smooth = True
    me_g.materials.append(_make_v6_hybrid_ground_mat())
    ground = bpy.data.objects.new("IslaNublar_ClearingV6", me_g)
    env_col.objects.link(ground)
    ground.parent = plateau_root

    # 2. Invisible Overhead Jungle Canopy Shadow Gobo (casts dappled leaf shadows across Gate & dirt!)
    _build_canopy_shadow_gobo(env_col)

    # 3. Brick-Built JURASSIC PARK Main Gate (chamfered stone bricks, wood doors, flaming torches!)
    mat_stone = make_lego_batman_abs_mat("GateStoneV6", (0.34, 0.34, 0.32), roughness=0.22, coat=0.35, sss=0.01)
    mat_stone_d = make_lego_batman_abs_mat("GateStoneDarkV6", (0.20, 0.21, 0.20), roughness=0.24, coat=0.32, sss=0.01)
    mat_wood = make_lego_batman_abs_mat("GateWoodV6", (0.28, 0.17, 0.09), roughness=0.22, coat=0.34, sss=0.02)
    mat_gold = make_lego_batman_abs_mat("GateGoldV6", (0.86, 0.64, 0.12), roughness=0.16, coat=0.52, metallic=0.35)
    mat_flame = make_lego_batman_abs_mat("GateFlameV6", (1.0, 0.50, 0.08), roughness=0.12, coat=0.45, emission_strength=4.5)
    mat_black = make_lego_batman_abs_mat("GateIronV6", (0.04, 0.04, 0.045), roughness=0.16, coat=0.50)

    gate_root = _new_empty("JP_MainGateV6", env_col, loc=(0.0, 3.05, 0.0), parent=plateau_root)
    # Left & Right stacked beveled LEGO masonry columns!
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        px = sx * 1.48
        for zi in range(8):
            m = mat_stone if zi % 2 == 0 else mat_stone_d
            w = 0.68 - zi * 0.025
            _make_beveled_brick(f"GateCol_{tag}_{zi}", env_col, (w, 0.56, 0.34), (px, 0.0, 0.17 + zi * 0.34), m, gate_root, studs_xy=(2, 2))
        # Iconic Brick-Built Flaming Stone Torch mounted on front of each column!
        _make_beveled_brick(f"TorchBracket_{tag}", env_col, (0.14, 0.24, 0.14), (px * 0.86, -0.34, 1.82), mat_black, gate_root, studs_xy=(1, 1))
        _make_beveled_brick(f"TorchBowl_{tag}", env_col, (0.28, 0.28, 0.14), (px * 0.86, -0.44, 1.96), mat_stone_d, gate_root, studs_xy=(2, 2))
        bm_f = bmesh.new()
        bmesh.ops.create_cone(bm_f, cap_ends=True, cap_tris=False, segments=8, radius1=0.11, radius2=0.01, depth=0.34)
        me_f = bpy.data.meshes.new(f"TorchFlame_{tag}")
        bm_f.to_mesh(me_f)
        bm_f.free()
        me_f.materials.append(mat_flame)
        fo = bpy.data.objects.new(f"TorchFlame_{tag}", me_f)
        fo.location = Vector((px * 0.86, -0.44, 2.20))
        env_col.objects.link(fo)
        fo.parent = gate_root
        # Real warm flickering torch point light (LEGO Batman 2026 firelight gleam!)
        td = bpy.data.lights.new(f"TorchLight_{tag}", "POINT")
        td.energy = 65.0
        td.color = (1.0, 0.54, 0.16)
        td.shadow_soft_size = 0.16
        to = bpy.data.objects.new(f"TorchLight_{tag}", td)
        to.location = Vector((px * 0.86, -0.52, 2.28))
        env_col.objects.link(to)
        to.parent = gate_root

    # Top lintel beam + crisp JURASSIC PARK sign plaque!
    _make_beveled_brick("GateLintel_Bot", env_col, (3.76, 0.62, 0.22), (0.0, 0.0, 2.82), mat_stone_d, gate_root, studs_xy=(8, 2))
    _make_beveled_brick("GateLintel_Top", env_col, (3.92, 0.68, 0.18), (0.0, 0.0, 3.44), mat_gold, gate_root, studs_xy=(8, 2))
    _make_beveled_brick("GateSignBack", env_col, (2.68, 0.18, 0.48), (0.0, -0.24, 3.12), mat_black, gate_root)

    # UV-mapped front JURASSIC PARK plaque
    bm_s = bmesh.new()
    v0 = bm_s.verts.new((-1.28, -0.34, 2.90))
    v1 = bm_s.verts.new(( 1.28, -0.34, 2.90))
    v2 = bm_s.verts.new(( 1.28, -0.34, 3.34))
    v3 = bm_s.verts.new((-1.28, -0.34, 3.34))
    f_s = bm_s.faces.new((v0, v1, v2, v3))
    uv_l = bm_s.loops.layers.uv.verify()
    for lp, uv in zip(f_s.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_l].uv = uv
    me_s = bpy.data.meshes.new("JP_SignFrontV6")
    bm_s.to_mesh(me_s)
    bm_s.free()
    me_s.materials.append(_make_image_mat("JPSignMatV6", TEX_V4_DIR / "jp_gate_sign.png", roughness=0.18, coat=0.45))
    sign_o = bpy.data.objects.new("JP_SignFrontV6", me_s)
    env_col.objects.link(sign_o)
    sign_o.parent = gate_root

    # Hinged Wooden Plank Doors (open cleanly in S01!)
    door_l = _new_empty("GateDoor_L", env_col, loc=(-1.12, 0.0, 0.0), rot_deg=(0, 0, -48.0), parent=gate_root)
    door_r = _new_empty("GateDoor_R", env_col, loc=( 1.12, 0.0, 0.0), rot_deg=(0, 0,  48.0), parent=gate_root)
    for d_piv, sx, tag in ((door_l, 1.0, "L"), (door_r, -1.0, "R")):
        for pi in range(5):
            _make_beveled_brick(f"DoorPlank_{tag}_{pi}", env_col, (1.06, 0.12, 0.48), (sx * 0.54, 0.0, 0.25 + pi * 0.50), mat_wood, d_piv, studs_xy=(4, 1))
        _make_beveled_brick(f"DoorBrace_{tag}", env_col, (1.04, 0.16, 0.12), (sx * 0.54, -0.02, 1.30), mat_black, d_piv)

    # 4. Hybrid Tropical Foliage: Feathered Ferns + Split-Leaflet Palms + Foreground Molded LEGO Botanical Pieces!
    # Keep strictly outside r >= 1.95m (or behind gate) so ZERO leaves ever clip Rexy/Blue/Skateboard!
    mat_lego_leaf = make_lego_batman_abs_mat("LegoBotanLeafV6", (0.09, 0.34, 0.11), roughness=0.15, coat=0.52, sss=0.04)
    mat_lego_lime = make_lego_batman_abs_mat("LegoBotanLimeV6", (0.28, 0.56, 0.10), roughness=0.15, coat=0.52, sss=0.05)
    mat_lego_flower = make_lego_batman_abs_mat("LegoBotanFlowerV6", (0.86, 0.18, 0.44), roughness=0.14, coat=0.55, sss=0.05)
    mat_pebble = make_lego_batman_abs_mat("StonePebbleV6", (0.24, 0.23, 0.21), roughness=0.42, coat=0.15)

    fern_meshes = [_build_feathered_fern_mesh(0), _build_feathered_fern_mesh(1)]
    fern_coords = [
        (-2.25, 1.85, 0.0, 1.05), (2.25, 1.85, 0.0, 1.05),
        (-2.55, 0.55, 0.0, 0.92), (2.60, 0.45, 0.0, 0.95),
        (-2.15, -1.65, 0.0, 0.85), (2.35, -1.45, 0.0, 0.88),
        (-1.45, 2.35, 0.0, 0.95), (1.45, 2.35, 0.0, 0.95),
        (-3.20, 2.95, 0.0, 1.25), (3.25, 2.95, 0.0, 1.25),
        (-3.55, -0.85, 0.0, 1.15), (3.55, -0.75, 0.0, 1.15),
    ]
    for fi, (fx, fy, fz, fsc) in enumerate(fern_coords):
        fo = bpy.data.objects.new(f"JungleFernV6_{fi}", fern_meshes[fi % 2])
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
    falling_leaves = []
    for pi, (px, py, pz, psc) in enumerate(palm_coords):
        po = bpy.data.objects.new(f"JunglePalmV6_{pi}", palm_meshes[pi % 3])
        po.location = Vector((px, py, pz))
        po.scale = Vector((psc, psc, psc))
        po.rotation_euler = Euler((0.0, 0.0, pi * 0.72), "XYZ")
        env_col.objects.link(po)
        po.parent = plateau_root

    # Molded LEGO Botanical Flowers & Bush Clusters along clearing border (signature LEGO Batman 2026 Poison Ivy touch!)
    for bi in range(16):
        ang = bi * (2.0 * math.pi / 16.0) + 0.15
        rad = rng.uniform(2.15, 3.35)
        bx, by = rad * math.cos(ang), rad * math.sin(ang)
        if abs(bx) < 1.2 and by > 2.2:
            continue  # Keep Gate entrance clear!
        bush = _make_beveled_brick(f"LegoBotanBush_{bi}", env_col, (0.24, 0.24, 0.10), (bx, by, 0.05), mat_lego_leaf if bi % 2 == 0 else mat_lego_lime, plateau_root, studs_xy=(2, 2))
        _make_beveled_brick(f"LegoBotanTop_{bi}", env_col, (0.14, 0.14, 0.08), (0.0, 0.0, 0.09), mat_lego_flower if bi % 3 == 0 else mat_lego_lime, bush, studs_xy=(1, 1))

    # Ground pebbles ONLY outside central action lane or ultra-low (<0.014m) so ZERO pebbles clip claws/wheels!
    for ki in range(42):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = rng.uniform(1.85, 3.70)
        rx, ry = rad * math.cos(ang), rad * math.sin(ang)
        ps = rng.uniform(0.03, 0.07)
        _make_beveled_brick(f"LegoPebble_{ki}", env_col, (ps, ps * 0.8, ps * 0.42), (rx, ry, ps * 0.21), mat_pebble, plateau_root, rot_deg=(0, 0, rng.uniform(0, 90)), bevel=0.004)

    # Startled LEGO falling leaves (used in S02 roar!)
    for li in range(8):
        lf = _make_beveled_brick(f"HeroTreeL_FallingLeaf_{li}", env_col, (0.12, 0.06, 0.018), (-1.4 + li * 0.35, 1.2, 2.4 + (li % 3) * 0.25), mat_lego_lime, plateau_root, studs_xy=(2, 1))
        falling_leaves.append(lf)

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
# 3. PRECISION BRICK-BUILT PROPS WITH EXACT CONTACT SOCKETS (ZERO CLIPPING!)
# =============================================================================
def build_v6_exact_props(scene: bpy.types.Scene, plateau_root: bpy.types.Object) -> dict:
    """Build all LEGO Batman (2026) grade hero props with exact Z=0 bottoms and exact grip/mount sockets!"""
    prop_col = bpy.data.collections.new("V6_Props")
    scene.collection.children.link(prop_col)

    mat_red = make_lego_batman_abs_mat("PropRedV6", (0.82, 0.07, 0.06), roughness=0.11, coat=0.62, sss=0.04)
    mat_green = make_lego_batman_abs_mat("PropGreenV6", (0.12, 0.56, 0.14), roughness=0.14, coat=0.52, sss=0.04)
    mat_brown = make_lego_batman_abs_mat("PropBrownV6", (0.26, 0.14, 0.07), roughness=0.18, coat=0.42)
    mat_yellow = make_lego_batman_abs_mat("PropYellowV6", (0.95, 0.74, 0.06), roughness=0.14, coat=0.55, sss=0.04)
    mat_blue = make_lego_batman_abs_mat("PropBlueV6", (0.08, 0.36, 0.80), roughness=0.14, coat=0.55, sss=0.02)
    mat_black = make_lego_batman_abs_mat("PropBlackV6", (0.025, 0.025, 0.03), roughness=0.09, coat=0.68)
    mat_white = make_lego_batman_abs_mat("PropWhiteV6", (0.94, 0.94, 0.92), roughness=0.12, coat=0.55, sss=0.04)
    mat_rock = make_lego_batman_abs_mat("MeteorRockV6", (0.12, 0.11, 0.12), roughness=0.28, coat=0.25)
    mat_lava = make_lego_batman_abs_mat("MeteorLavaV6", (1.0, 0.38, 0.05), roughness=0.15, coat=0.40, emission_strength=5.5)
    mat_cardboard = _make_image_mat("CODCrateMatV6", TEX_V4_DIR / "cod_label.png", roughness=0.30, coat=0.22)
    mat_tan = make_lego_batman_abs_mat("CrateTanV6", (0.64, 0.48, 0.28), roughness=0.24, coat=0.30)

    # 1. BRICK-BUILT GLOSSY RED LEGO APPLE (EXACT bottom at local_z = 0.000!)
    apple = _new_empty("HeroApple_V6", prop_col, loc=(0.65, -0.45, 0.0), parent=plateau_root)
    _make_beveled_brick("Apple_Bot", prop_col, (0.11, 0.11, 0.045), (0.0, 0.0, 0.0225), mat_red, apple, studs_xy=(0, 0), bevel=0.006)
    _make_beveled_brick("Apple_Mid", prop_col, (0.155, 0.155, 0.075), (0.0, 0.0, 0.0825), mat_red, apple, studs_xy=(0, 0), bevel=0.008)
    _make_beveled_brick("Apple_Top", prop_col, (0.12, 0.12, 0.040), (0.0, 0.0, 0.140), mat_red, apple, studs_xy=(2, 2), bevel=0.006)
    _make_beveled_brick("Apple_Stem", prop_col, (0.024, 0.024, 0.052), (0.0, 0.0, 0.184), mat_brown, apple, bevel=0.003)
    _make_beveled_brick("Apple_Leaf", prop_col, (0.075, 0.040, 0.014), (0.042, 0.0, 0.190), mat_green, apple, rot_deg=(0, -24, 15), bevel=0.002)

    # 2. BRICK-BUILT LEGO SKATEBOARD (EXACT wheels bottom at local_z = 0.000, DeckTop_Socket at Z = 0.112m!)
    skate_root = _new_empty("Skateboard_V6", prop_col, loc=(0.60, -0.65, 0.0), parent=plateau_root)
    skate_parts = []
    # Deck spans along Y (forward=-Y, length=0.72m, width=0.28m -> fits Raptor Blue's feet completely with room to spare!)
    deck_specs = [
        ("Deck_Main",  (0.28, 0.50, 0.036), (0.0,  0.00, 0.094), mat_red,    (3, 5), (0, 0, 0)),
        ("Deck_Nose",  (0.26, 0.14, 0.032), (0.0, -0.30, 0.106), mat_yellow, (3, 1), (-14, 0, 0)),
        ("Deck_Tail",  (0.26, 0.14, 0.032), (0.0,  0.30, 0.106), mat_yellow, (3, 1), ( 14, 0, 0)),
        ("Deck_Stripe",(0.12, 0.46, 0.014), (0.0,  0.00, 0.114), mat_blue,   (1, 5), (0, 0, 0)),
        ("Truck_F",    (0.24, 0.05, 0.036), (0.0, -0.20, 0.058), mat_black,  (0, 0), (0, 0, 0)),
        ("Truck_R",    (0.24, 0.05, 0.036), (0.0,  0.20, 0.058), mat_black,  (0, 0), (0, 0, 0)),
    ]
    for pname, dim, loc, mat, sxy, rdeg in deck_specs:
        po = _make_beveled_brick(f"SkateV6_{pname}", prop_col, dim, loc, mat, skate_root, studs_xy=sxy, rot_deg=rdeg)
        po["assembled_loc"] = list(loc)
        po["assembled_rot"] = [math.radians(a) for a in rdeg]
        skate_parts.append(po)

    # 4 Authentic Cylindrical LEGO Wheels (radius=0.044m centered at z=0.044m -> exact wheel bottom at Z = 0.000m!)
    wheel_r = 0.044
    for wi, (wx, wy) in enumerate([(-0.145, -0.20), (0.145, -0.20), (-0.145, 0.20), (0.145, 0.20)]):
        bm_w = bmesh.new()
        bmesh.ops.create_cone(bm_w, cap_ends=True, cap_tris=False, segments=20, radius1=wheel_r, radius2=wheel_r, depth=0.042)
        bmesh.ops.rotate(bm_w, cent=(0, 0, 0), matrix=Euler((0, math.radians(90.0), 0), "XYZ").to_matrix(), verts=bm_w.verts)
        bmesh.ops.bevel(bm_w, geom=list(bm_w.edges), offset=0.004, segments=2, affect="EDGES")
        me_w = bpy.data.meshes.new(f"SkateV6_Wheel_{wi}")
        bm_w.to_mesh(me_w)
        bm_w.free()
        me_w.materials.append(mat_black)
        wo = bpy.data.objects.new(f"SkateV6_Wheel_{wi}", me_w)
        wo.location = Vector((wx, wy, wheel_r))
        prop_col.objects.link(wo)
        wo.parent = skate_root
        wo["assembled_loc"] = [wx, wy, wheel_r]
        wo["assembled_rot"] = [0.0, 0.0, 0.0]
        skate_parts.append(wo)

    # Exact DeckTop Socket at z = 0.118m (flush on top of studs -> Blue's feet lock right onto this!)
    deck_sock = _new_empty("Skateboard_DeckTop", prop_col, loc=(0.0, 0.02, 0.118), parent=skate_root)

    # 3. DEAL-WITH-IT LEGO SUNGLASSES (sized precisely to Blue's snout width = 0.15m!)
    shades = _new_empty("DealWithIt_ShadesV6", prop_col, loc=(0, 0, 0), parent=plateau_root)
    _make_beveled_brick("Shades_Bridge", prop_col, (0.165, 0.022, 0.022), (0.0, 0.0, 0.012), mat_black, shades, bevel=0.002)
    for sx, tag in ((-1.0, "R"), (1.0, "L")):
        _make_beveled_brick(f"Shades_Lens_{tag}", prop_col, (0.062, 0.024, 0.044), (sx * 0.052, -0.006, 0.0), mat_black, shades, bevel=0.002)
        _make_beveled_brick(f"Shades_Shine_{tag}", prop_col, (0.018, 0.008, 0.018), (sx * 0.042, -0.019, 0.008), mat_white, shades, bevel=0.001)
        _make_beveled_brick(f"Shades_Arm_{tag}", prop_col, (0.016, 0.095, 0.018), (sx * 0.078, 0.045, 0.010), mat_black, shades, bevel=0.002)

    # 4. PRECISION LEGO BATMAN (2026) COURIER MINIFIGURE + EXACT C-HAND GRIPPED COD CRATE!
    courier_root = _new_empty("CourierMinifig_V6", prop_col, loc=(0.70, -0.10, 0.0), parent=plateau_root)
    # Exact bottom of feet at Z = 0.000m (total minifig height ~ 0.62m -> reads super clearly beside 1.5m Rexy!)
    _make_beveled_brick("MF_LegL", prop_col, (0.092, 0.105, 0.22), ( 0.052, 0.0, 0.11), mat_blue, courier_root, bevel=0.005)
    _make_beveled_brick("MF_LegR", prop_col, (0.092, 0.105, 0.22), (-0.052, 0.0, 0.11), mat_blue, courier_root, bevel=0.005)
    _make_beveled_brick("MF_Hips", prop_col, (0.20, 0.11, 0.055), (0.0, 0.0, 0.245), mat_blue, courier_root, bevel=0.004)
    _make_beveled_brick("MF_Torso", prop_col, (0.21, 0.115, 0.21), (0.0, 0.0, 0.375), mat_brown, courier_root, bevel=0.006)
    _make_beveled_brick("MF_Shirt", prop_col, (0.08, 0.122, 0.18), (0.0, -0.002, 0.375), mat_tan, courier_root, bevel=0.003)

    # Cylindrical LEGO Minifigure Head + Top Stud + Smiling Face + Red Delivery Cap!
    bm_h = bmesh.new()
    bmesh.ops.create_cone(bm_h, cap_ends=True, cap_tris=False, segments=24, radius1=0.086, radius2=0.086, depth=0.145)
    bmesh.ops.bevel(bm_h, geom=list(bm_h.edges), offset=0.016, segments=3, affect="EDGES")
    me_h = bpy.data.meshes.new("MF_Head")
    bm_h.to_mesh(me_h)
    bm_h.free()
    for p in me_h.polygons:
        p.use_smooth = True
    me_h.materials.append(mat_yellow)
    mf_head = bpy.data.objects.new("MF_Head", me_h)
    mf_head.location = Vector((0.0, 0.0, 0.555))
    prop_col.objects.link(mf_head)
    mf_head.parent = courier_root

    # Crisp Tampo Eyes + Happy Smile mounted proud on front of cylinder head!
    for sx, tag in ((-1.0, "R"), (1.0, "L")):
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=12, v_segments=8, radius=0.013)
        me_e = bpy.data.meshes.new(f"MF_Eye_{tag}")
        bm_e.to_mesh(me_e)
        bm_e.free()
        me_e.materials.append(mat_black)
        eo = bpy.data.objects.new(f"MF_Eye_{tag}", me_e)
        eo.location = Vector((sx * 0.032, -0.084, 0.018))
        eo.scale = Vector((1.0, 0.4, 1.15))
        prop_col.objects.link(eo)
        eo.parent = mf_head
    _make_beveled_brick("MF_Smile", prop_col, (0.048, 0.008, 0.012), (0.0, -0.085, -0.022), mat_black, mf_head, bevel=0.002)
    # Red Delivery Cap
    _make_beveled_brick("MF_CapDome", prop_col, (0.185, 0.190, 0.065), (0.0, 0.004, 0.080), mat_red, mf_head, studs_xy=(1, 1), bevel=0.016)
    _make_beveled_brick("MF_CapBrim", prop_col, (0.175, 0.095, 0.022), (0.0, -0.105, 0.052), mat_red, mf_head, rot_deg=(8, 0, 0), bevel=0.005)

    # Articulated Arms reaching cleanly FORWARD (-Y!) to grip COD Crate side edges with ZERO clipping!
    # Right-hand rule around +X: rotating a -Z downward sleeve by -78° swings it toward -Y (FORWARD)!
    arm_l = _new_empty("MF_Arm_L", prop_col, loc=( 0.125, 0.0, 0.435), rot_deg=(-78.0, 0.0, 0.0), parent=courier_root)
    arm_r = _new_empty("MF_Arm_R", prop_col, loc=(-0.125, 0.0, 0.435), rot_deg=(-78.0, 0.0, 0.0), parent=courier_root)
    for ap, sx, tag in ((arm_l, 1.0, "L"), (arm_r, -1.0, "R")):
        _make_beveled_brick(f"MF_Sleeve_{tag}", prop_col, (0.056, 0.060, 0.165), (sx * 0.012, 0.0, -0.078), mat_brown, ap, bevel=0.008)
        _make_beveled_brick(f"MF_Hand_{tag}", prop_col, (0.044, 0.062, 0.052), (sx * 0.008, 0.0, -0.175), mat_yellow, ap, bevel=0.006)

    # COD JURASSIC EXPRESS Brick Crate parented directly to Courier_CrateSocket right BETWEEN the two yellow hands!
    crate_sock = _new_empty("Courier_CrateSocket", prop_col, loc=(0.0, -0.195, 0.395), parent=courier_root)
    cod_crate = _make_beveled_brick("COD_CrateV6", prop_col, (0.23, 0.18, 0.19), (0.0, 0.0, 0.0), mat_tan, crate_sock, studs_xy=(2, 2), bevel=0.005)
    # Front label tile (facing -Y cleanly + bold red/white brick border if texture missing!)
    bm_lb = bmesh.new()
    v0 = bm_lb.verts.new((-0.102, -0.094, -0.078))
    v1 = bm_lb.verts.new(( 0.102, -0.094, -0.078))
    v2 = bm_lb.verts.new(( 0.102, -0.094,  0.078))
    v3 = bm_lb.verts.new((-0.102, -0.094,  0.078))
    flb = bm_lb.faces.new((v0, v1, v2, v3))
    uv_lb = bm_lb.loops.layers.uv.verify()
    for lp, uv in zip(flb.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_lb].uv = uv
    me_lb = bpy.data.meshes.new("COD_LabelFrontV6")
    bm_lb.to_mesh(me_lb)
    bm_lb.free()
    cod_tex = TEX_V4_DIR / "cod_label_print.png"
    me_lb.materials.append(_make_image_mat("CODCrateMatV6_Img", cod_tex, roughness=0.22, coat=0.35))
    lb_o = bpy.data.objects.new("COD_LabelFrontV6", me_lb)
    prop_col.objects.link(lb_o)
    lb_o.parent = cod_crate

    # 5. BRICK-BUILT FLAMING CRAGGY METEOR (2 splitting rocky half-shells + glowing lava brick flames!)
    meteor_root = _new_empty("MeteorV6_Root", prop_col, loc=(2.0, 2.0, 5.0), parent=plateau_root)
    shell_l = _new_empty("MeteorV6_ShellL", prop_col, loc=(0, 0, 0), parent=meteor_root)
    shell_r = _new_empty("MeteorV6_ShellR", prop_col, loc=(0, 0, 0), parent=meteor_root)
    for sh, sx, tag in ((shell_l, -1.0, "L"), (shell_r, 1.0, "R")):
        _make_beveled_brick(f"MeteorCore_{tag}", prop_col, (0.28, 0.48, 0.46), (sx * 0.14, 0.0, 0.0), mat_rock, sh, studs_xy=(2, 3), bevel=0.015)
        _make_beveled_brick(f"MeteorRidge_{tag}", prop_col, (0.22, 0.36, 0.28), (sx * 0.22, 0.04, 0.14), mat_rock, sh, studs_xy=(2, 2), bevel=0.012)
        _make_beveled_brick(f"MeteorGlow_{tag}", prop_col, (0.14, 0.28, 0.16), (sx * 0.16, -0.06, -0.14), mat_lava, sh, studs_xy=(1, 2), bevel=0.008)
    fire_studs = []
    for fi in range(6):
        ang = fi * (2.0 * math.pi / 6.0)
        fs = _make_beveled_brick(f"MeteorFire_{fi}", prop_col, (0.10, 0.10, 0.32), (0.24 * math.cos(ang), 0.24 * math.sin(ang), 0.32), mat_lava, meteor_root, bevel=0.008)
        fire_studs.append(fs)

    # 6. Flying LEGO Studs Pool (36 crisp round LEGO 1x1 studs for dust/rage/impact/sneeze cascades!)
    stud_mats = [mat_yellow, mat_red, mat_blue, mat_green, mat_tan, mat_white]
    stud_pool = []
    for si in range(36):
        bm_st = bmesh.new()
        bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=14, radius1=0.032, radius2=0.032, depth=0.024)
        bmesh.ops.create_cone(bm_st, cap_ends=True, cap_tris=False, segments=14, radius1=0.019, radius2=0.018, depth=0.014, matrix=Matrix.Translation((0, 0, 0.018)))
        me_st = bpy.data.meshes.new(f"LegoStudV6_{si}")
        bm_st.to_mesh(me_st)
        bm_st.free()
        me_st.materials.append(stud_mats[si % len(stud_mats)])
        so = bpy.data.objects.new(f"LegoStudV6_{si}", me_st)
        so.location = Vector((0.0, 0.0, -5.0))
        prop_col.objects.link(so)
        so.parent = plateau_root
        stud_pool.append(so)

    # 7. Brick-Built Startled Tropical Parrots (S02 Roar!)
    parrots = []
    for bi in range(3):
        pr = _new_empty(f"LegoParrotV6_{bi}", prop_col, loc=(-1.2 + bi * 0.22, 1.8, 2.3), parent=plateau_root)
        _make_beveled_brick(f"ParrotBody_{bi}", prop_col, (0.08, 0.14, 0.09), (0, 0, 0), mat_red if bi % 2 == 0 else mat_blue, pr, studs_xy=(1, 2))
        _make_beveled_brick(f"ParrotBeak_{bi}", prop_col, (0.04, 0.06, 0.04), (0, -0.09, 0.02), mat_yellow, pr)
        wl = _new_empty(f"ParrotWL_{bi}", prop_col, loc=( 0.04, 0, 0.02), parent=pr)
        wr = _new_empty(f"ParrotWR_{bi}", prop_col, loc=(-0.04, 0, 0.02), parent=pr)
        _make_beveled_brick(f"ParrotWingM_L_{bi}", prop_col, (0.14, 0.09, 0.016), ( 0.07, 0, 0), mat_yellow, wl)
        _make_beveled_brick(f"ParrotWingM_R_{bi}", prop_col, (0.14, 0.09, 0.016), (-0.07, 0, 0), mat_yellow, wr)
        parrots.append({"root": pr, "wing_l": wl, "wing_r": wr})

    # 8. Comic Brick `!` Marker (S08 Rage!)
    mark_e = _new_empty("ComicBangV6", prop_col, loc=(0, 0, -5.0), parent=plateau_root)
    _make_beveled_brick("BangBar", prop_col, (0.065, 0.065, 0.22), (0, 0, 0.18), mat_yellow, mark_e, studs_xy=(1, 1))
    _make_beveled_brick("BangDot", prop_col, (0.065, 0.065, 0.065), (0, 0, 0.0), mat_red, mark_e, studs_xy=(1, 1))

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
