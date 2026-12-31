"""Episode 02 Detailed V9 LEGO Bakso Props & Textures (Gerobak Bakso Jurassic, Bowl, Level 100 Chili, Chef Hat, Fire!)."""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from src.lego_characters import _new_empty
from src.lego_jurassic_dinosaurs import _add_back_stud_saddle, _smooth_mesh
from src.lego_jurassic_materials import _load_image_cached, get_lego_abs_mat
from src.lego_jw_models_v9 import _add_beveled_plate, _add_parting_collar

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_EP02 = PROJECT_ROOT / "textures_ep02"


def _make_tex_mat(name: str, img_path: Path, roughness: float = 0.22, coat: float = 0.32, emit: float = 0.08) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    img = _load_image_cached(img_path, colorspace="sRGB")
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
    if emit > 0 and "Emission Color" in bs.inputs:
        nt.links.new(tex.outputs["Color"], bs.inputs["Emission Color"])
        bs.inputs["Emission Strength"].default_value = emit
    return mat


def _build_plane_plaque(name: str, col: bpy.types.Collection, parent: bpy.types.Object, width: float, height: float, loc: tuple[float, float, float], mat: bpy.types.Material, rot_deg=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, 0.0, -hh))
    v1 = bm.verts.new(( hw, 0.0, -hh))
    v2 = bm.verts.new(( hw, 0.0,  hh))
    v3 = bm.verts.new((-hw, 0.0,  hh))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_l = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_l].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ")
    col.objects.link(ob)
    ob.parent = parent
    return ob


def build_bakso_cart_v9(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Detailed Indonesian Gerobak Bakso LEGO Jurassic Park (wooden frame, awning, wheels, cauldron, glass showcase, condiments!)."""
    mat_wood = get_lego_abs_mat("BaksoWoodV9", (0.34, 0.19, 0.09), roughness=0.28, coat=0.24)
    mat_wood_d = get_lego_abs_mat("BaksoWoodDV9", (0.20, 0.11, 0.05), roughness=0.30, coat=0.20)
    mat_cyan = get_lego_abs_mat("BaksoCyanV9", (0.08, 0.46, 0.56), roughness=0.20, coat=0.36)
    mat_cream = get_lego_abs_mat("BaksoCreamV9", (0.90, 0.85, 0.72), roughness=0.22, coat=0.30)
    mat_red = get_lego_abs_mat("BaksoRedV9", (0.76, 0.12, 0.10), roughness=0.18, coat=0.40)
    mat_steel = get_lego_abs_mat("BaksoSteelV9", (0.72, 0.74, 0.78), roughness=0.16, coat=0.42, metallic=0.90)
    mat_iron = get_lego_abs_mat("BaksoIronV9", (0.14, 0.14, 0.16), roughness=0.26, coat=0.28, metallic=0.80)
    mat_broth = get_lego_abs_mat("BaksoBrothV9", (0.68, 0.44, 0.16), roughness=0.08, coat=0.65)
    mat_glass = bpy.data.materials.new("BaksoGlassV9")
    mat_glass.use_nodes = True
    bs_g = mat_glass.node_tree.nodes.get("Principled BSDF")
    bs_g.inputs["Base Color"].default_value = (0.90, 0.96, 1.0, 1.0)
    bs_g.inputs["Roughness"].default_value = 0.04
    bs_g.inputs["Alpha"].default_value = 0.24
    if "Transmission Weight" in bs_g.inputs:
        bs_g.inputs["Transmission Weight"].default_value = 0.88

    mat_sign = _make_tex_mat("BaksoSignMatV9", TEX_EP02 / "bakso_sign.png", roughness=0.18, coat=0.36, emit=0.06)
    menu_p = TEX_EP02 / "bakso_menu.png"
    mat_menu = _make_tex_mat("BaksoMenuMatV10", menu_p, roughness=0.22, coat=0.24, emit=0.04) if menu_p.exists() else mat_cyan
    mat_sambal = _make_tex_mat("SambalLabelMatV9", TEX_EP02 / "sambal_label.png", roughness=0.18, coat=0.38, emit=0.05)

    root = _new_empty("BaksoCart_Root", col, loc=(0.0, 0.25, 0.0), parent=plateau_parent)

    # 1. Undercarriage chassis + 4 Detailed Spoked Wheels (bottom flush at Z=0.000m!)
    wheel_r = 0.165
    for wx, wy, tag in ((-0.46, -0.26, "FL"), (0.46, -0.26, "FR"), (-0.46, 0.26, "BL"), (0.46, 0.26, "BR")):
        bm_w = bmesh.new()
        bmesh.ops.create_cone(bm_w, cap_ends=True, cap_tris=False, segments=20, radius1=wheel_r, radius2=wheel_r, depth=0.048, matrix=Matrix.Rotation(math.pi * 0.5, 4, "X"))
        me_w = bpy.data.meshes.new(f"CartWheel_{tag}")
        bm_w.to_mesh(me_w)
        bm_w.free()
        _smooth_mesh(me_w)
        me_w.materials.append(mat_iron)
        wo = bpy.data.objects.new(f"CartWheel_{tag}", me_w)
        wo.location = Vector((wx, wy, wheel_r))
        col.objects.link(wo)
        wo.parent = root
        _add_beveled_plate(f"CartHub_{tag}", col, wo, (0.045, 0.068, 0.045), (0.0, 0.0, 0.0), mat_steel, bevel_w=0.006)
        for sp_a in (0, 45, 90, 135):
            _add_beveled_plate(f"CartSpoke_{tag}_{sp_a}", col, wo, (wheel_r * 1.72, 0.056, 0.022), (0.0, 0.0, 0.0), mat_wood_d, rot_deg=(0.0, sp_a, 0.0), bevel_w=0.003)

    # 2. Lower Cabinet Body (cyan Indonesian street-cart painted wood + cream trim + plank bevels!)
    _add_beveled_plate("CartChassis", col, root, (1.16, 0.58, 0.06), (0.0, 0.0, wheel_r + 0.02), mat_wood_d, bevel_w=0.010)
    _add_beveled_plate("CartBodyMain", col, root, (1.10, 0.54, 0.44), (0.0, 0.0, wheel_r + 0.27), mat_cyan, bevel_w=0.012)
    _add_beveled_plate("CartTrimBot", col, root, (1.15, 0.58, 0.045), (0.0, 0.0, wheel_r + 0.075), mat_cream, bevel_w=0.008)
    _add_beveled_plate("CartCounterTop", col, root, (1.22, 0.64, 0.055), (0.0, 0.0, wheel_r + 0.515), mat_wood, bevel_w=0.010)
    # Embossed side studs & push handle bars!
    _add_back_stud_saddle("CartCounterStuds", col, root, loc=(0.48, -0.22, wheel_r + 0.548), rot_x_deg=0.0, cols_x=2, rows_y=2, stud_pitch=0.06, mat=mat_wood)
    for hy_s in (-0.20, 0.20):
        _add_beveled_plate(f"CartHandle_{hy_s:.2f}", col, root, (0.20, 0.036, 0.036), (-0.68, hy_s, wheel_r + 0.48), mat_steel, bevel_w=0.005)
    _add_beveled_plate("CartHandleBar", col, root, (0.038, 0.46, 0.038), (-0.77, 0.0, wheel_r + 0.48), mat_wood_d, bevel_w=0.006)

    # Authentic lower Indonesian Menu Board (eliminates duplicate upper/lower signboard!)
    _build_plane_plaque("CartSignPlaque", col, root, 0.96, 0.34, (0.0, -0.278, wheel_r + 0.28), mat_menu)

    # 3. Four Corner Posts + Glass Display Showcase + Hanging Sign Header + Striped Awning Roof!
    top_z = wheel_r + 1.18
    for px in (-0.52, 0.52):
        for py in (-0.25, 0.25):
            _add_beveled_plate(f"CartPost_{px:.2f}_{py:.2f}", col, root, (0.052, 0.052, 0.66), (px, py, wheel_r + 0.85), mat_wood_d, bevel_w=0.006)
    # Glass display box shifted cleanly left so hero Bakso Bowl & Sambal Bottle sit unobstructed in front!
    _add_beveled_plate("CartGlassFront", col, root, (0.34, 0.014, 0.36), (-0.34, -0.22, wheel_r + 0.72), mat_glass, bevel_w=0.002)
    _add_beveled_plate("CartGlassFrame", col, root, (0.38, 0.36, 0.024), (-0.34, -0.05, wheel_r + 0.90), mat_steel, bevel_w=0.004)
    # Mini meatballs displayed inside glass box
    mat_meat = get_lego_abs_mat("MeatballV9", (0.42, 0.31, 0.22), roughness=0.38, coat=0.14)
    for mi in range(5):
        bm_m = bmesh.new()
        bmesh.ops.create_icosphere(bm_m, subdivisions=2, radius=0.036)
        me_m = bpy.data.meshes.new(f"DispMeat_{mi}")
        bm_m.to_mesh(me_m)
        bm_m.free()
        _smooth_mesh(me_m)
        me_m.materials.append(mat_meat)
        mo = bpy.data.objects.new(f"DispMeat_{mi}", me_m)
        mo.location = Vector((-0.44 + (mi % 3) * 0.095, -0.06 + (mi // 3) * 0.08, wheel_r + 0.58))
        col.objects.link(mo)
        mo.parent = root

    # Striped red-and-cream corrugated awning roof!
    for si in range(9):
        sx = -0.56 + si * 0.14
        _add_beveled_plate(
            f"CartRoofStripe_{si}", col, root,
            (0.145, 0.78, 0.055), (sx, -0.02, top_z + 0.06),
            mat_red if si % 2 == 0 else mat_cream,
            rot_deg=(8.0, 0.0, 0.0), bevel_w=0.008,
        )
    # Upper sign header board
    _build_plane_plaque("CartTopSign", col, root, 0.98, 0.26, (0.0, -0.34, top_z + 0.19), mat_sign)

    # 4. Stainless Steel Soup Cauldron + Boiling Broth + Ladle (right side of counter!)
    bm_c = bmesh.new()
    bmesh.ops.create_cone(bm_c, cap_ends=True, cap_tris=False, segments=22, radius1=0.165, radius2=0.185, depth=0.19)
    me_c = bpy.data.meshes.new("BaksoCauldron")
    bm_c.to_mesh(me_c)
    bm_c.free()
    _smooth_mesh(me_c)
    me_c.materials.append(mat_steel)
    co = bpy.data.objects.new("BaksoCauldron", me_c)
    co.location = Vector((0.28, -0.02, wheel_r + 0.62))
    col.objects.link(co)
    co.parent = root

    bm_br = bmesh.new()
    bmesh.ops.create_cone(bm_br, cap_ends=True, cap_tris=False, segments=20, radius1=0.165, radius2=0.165, depth=0.015)
    me_br = bpy.data.meshes.new("BaksoCauldronBroth")
    bm_br.to_mesh(me_br)
    bm_br.free()
    me_br.materials.append(mat_broth)
    bro = bpy.data.objects.new("BaksoCauldronBroth", me_br)
    bro.location = Vector((0.28, -0.02, wheel_r + 0.718))
    col.objects.link(bro)
    bro.parent = root

    # Soup ladle handle sticking out
    _add_beveled_plate("BaksoLadle", col, root, (0.020, 0.020, 0.28), (0.36, -0.10, wheel_r + 0.80), mat_steel, rot_deg=(24.0, 20.0, 0.0), bevel_w=0.004)

    # 5. Hero "LEVEL 100!" Red Chili Bottle standing prominently on counter!
    sambal_root = _new_empty("SambalBottle_Hero", col, loc=(0.02, -0.20, wheel_r + 0.548), parent=root)
    bm_sb = bmesh.new()
    bmesh.ops.create_cone(bm_sb, cap_ends=True, cap_tris=False, segments=16, radius1=0.036, radius2=0.034, depth=0.15)
    me_sb = bpy.data.meshes.new("SambalBottleBody")
    bm_sb.to_mesh(me_sb)
    bm_sb.free()
    _smooth_mesh(me_sb)
    me_sb.materials.append(mat_red)
    sbo = bpy.data.objects.new("SambalBottleBody", me_sb)
    sbo.location = Vector((0.0, 0.0, 0.075))
    col.objects.link(sbo)
    sbo.parent = sambal_root
    bm_cap = bmesh.new()
    bmesh.ops.create_cone(bm_cap, cap_ends=True, cap_tris=False, segments=12, radius1=0.022, radius2=0.012, depth=0.048)
    me_cap = bpy.data.meshes.new("SambalCap")
    bm_cap.to_mesh(me_cap)
    bm_cap.free()
    _smooth_mesh(me_cap)
    me_cap.materials.append(get_lego_abs_mat("SambalCapY", (0.98, 0.82, 0.10), roughness=0.18, coat=0.40))
    sc_o = bpy.data.objects.new("SambalCap", me_cap)
    sc_o.location = Vector((0.0, 0.0, 0.172))
    col.objects.link(sc_o)
    sc_o.parent = sambal_root
    _build_plane_plaque("SambalLabel", col, sambal_root, 0.068, 0.088, (0.0, -0.038, 0.075), mat_sambal)

    return {"root": root, "counter_z": wheel_r + 0.548, "sambal": sambal_root}


def build_bakso_bowl_hero(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Glossy Porcelain Indonesian Bakso Bowl (3 textured meatballs, wavy noodles, green scallions, chili slices, spoon!)."""
    mat_bowl = get_lego_abs_mat("PorcelainBowlV9", (0.96, 0.96, 0.95), roughness=0.10, coat=0.68)
    mat_rim = get_lego_abs_mat("BowlBlueRimV9", (0.10, 0.34, 0.78), roughness=0.12, coat=0.60)
    mat_broth = get_lego_abs_mat("HeroBrothV9", (0.72, 0.44, 0.12), roughness=0.06, coat=0.75)
    mat_meat = get_lego_abs_mat("HeroMeatV9", (0.44, 0.32, 0.22), roughness=0.40, coat=0.16)
    mat_noodle = get_lego_abs_mat("HeroNoodleV9", (0.94, 0.80, 0.32), roughness=0.28, coat=0.24)
    mat_scallion = get_lego_abs_mat("HeroScallionV9", (0.14, 0.58, 0.18), roughness=0.30, coat=0.20)
    mat_chili = get_lego_abs_mat("HeroChiliV9", (0.92, 0.10, 0.06), roughness=0.18, coat=0.45, emission_strength=0.20)
    mat_steel = get_lego_abs_mat("HeroSpoonV9", (0.78, 0.80, 0.84), roughness=0.14, coat=0.48, metallic=0.92)

    root = _new_empty("BaksoBowl_Hero", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)
    bm = bmesh.new()
    prof = [(0.00, 0.00), (0.062, 0.00), (0.072, 0.018), (0.126, 0.078), (0.142, 0.118), (0.130, 0.118), (0.112, 0.078), (0.062, 0.022), (0.00, 0.020)]
    n = 24
    rings = [[bm.verts.new((r * math.cos(i * 2 * math.pi / n), r * math.sin(i * 2 * math.pi / n), z)) for i in range(n)] for r, z in prof]
    for k in range(len(rings) - 1):
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new((rings[k][i], rings[k][ni], rings[k + 1][ni], rings[k + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("BaksoBowlBody")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_bowl)
    bo = bpy.data.objects.new("BaksoBowlBody", me)
    col.objects.link(bo)
    bo.parent = root
    _add_parting_collar("BowlBlueStripe", col, root, (0.0, 0.0, 0.104), 0.140, 0.140, 0.014, mat_rim)

    # Golden broth disc
    bm_br = bmesh.new()
    bmesh.ops.create_cone(bm_br, cap_ends=True, cap_tris=False, segments=22, radius1=0.124, radius2=0.124, depth=0.012)
    me_br = bpy.data.meshes.new("BowlBroth")
    bm_br.to_mesh(me_br)
    bm_br.free()
    me_br.materials.append(mat_broth)
    bro = bpy.data.objects.new("BowlBroth", me_br)
    bro.location = Vector((0.0, 0.0, 0.092))
    col.objects.link(bro)
    bro.parent = root

    # 3 Plump Dimpled Meatballs (one hero giant meatball in center!)
    giant_mb = None
    for mi, (mx, my, mz, mr) in enumerate([(0.0, 0.0, 0.118, 0.048), (-0.058, 0.042, 0.105, 0.036), (0.056, 0.038, 0.105, 0.036)]):
        bm_m = bmesh.new()
        bmesh.ops.create_icosphere(bm_m, subdivisions=2, radius=mr)
        for vi, v in enumerate(bm_m.verts):
            v.co *= 0.94 + 0.10 * math.sin(vi * 2.7 + mi)
        me_m = bpy.data.meshes.new(f"HeroMeatball_{mi}")
        bm_m.to_mesh(me_m)
        bm_m.free()
        _smooth_mesh(me_m)
        me_m.materials.append(mat_meat)
        mo = bpy.data.objects.new(f"HeroMeatball_{mi}", me_m)
        mo.location = Vector((mx, my, mz))
        col.objects.link(mo)
        mo.parent = root
        if mi == 0:
            giant_mb = mo

    # Curly yellow noodles + green scallions + fiery red chili rings!
    for ni in range(6):
        ang = ni * math.pi / 3.0
        _add_beveled_plate(f"BowlNoodle_{ni}", col, root, (0.068, 0.016, 0.012), (0.070 * math.cos(ang), 0.070 * math.sin(ang), 0.100), mat_noodle, rot_deg=(0.0, 0.0, math.degrees(ang) + 28.0), bevel_w=0.004)
    for si in range(6):
        ang = si * math.pi / 3.0 + 0.35
        _add_beveled_plate(f"BowlScallion_{si}", col, root, (0.018, 0.018, 0.008), (0.055 * math.cos(ang), 0.055 * math.sin(ang), 0.106), mat_scallion, bevel_w=0.002)
    for ci in range(5):
        ang = ci * 2 * math.pi / 5.0
        _add_beveled_plate(f"BowlChili_{ci}", col, root, (0.022, 0.018, 0.009), (0.082 * math.cos(ang), 0.082 * math.sin(ang), 0.107), mat_chili, rot_deg=(0.0, 0.0, ci * 42.0), bevel_w=0.003)

    # Separate bouncing metal spoon!
    spoon = _new_empty("BaksoSpoon_Hero", col, loc=(0.09, -0.04, 0.14), parent=plateau_parent)
    _add_beveled_plate("SpoonHandle", col, spoon, (0.016, 0.18, 0.008), (0.0, 0.0, 0.0), mat_steel, rot_deg=(-22.0, 0.0, 0.0), bevel_w=0.003)
    bm_sp = bmesh.new()
    bmesh.ops.create_uvsphere(bm_sp, u_segments=12, v_segments=8, radius=0.028, matrix=Matrix.Diagonal((0.95, 1.35, 0.38, 1.0)))
    me_sp = bpy.data.meshes.new("SpoonBowl")
    bm_sp.to_mesh(me_sp)
    bm_sp.free()
    _smooth_mesh(me_sp)
    me_sp.materials.append(mat_steel)
    spo = bpy.data.objects.new("SpoonBowl", me_sp)
    spo.location = Vector((0.0, -0.095, -0.036))
    col.objects.link(spo)
    spo.parent = spoon

    return {"root": root, "giant_meatball": giant_mb, "spoon": spoon}


def build_ep02_extra_props(col: bpy.types.Collection, cast: dict) -> dict:
    """Chef Hat & Apron on Minifig, Blue's Turbo Chopsticks, Cartoon Dragon Fire Breath & Comic Burst!"""
    mat_white = get_lego_abs_mat("ChefWhiteV9", (0.96, 0.96, 0.94), roughness=0.22, coat=0.24)
    mat_bamboo = get_lego_abs_mat("BambooChopV9", (0.82, 0.64, 0.34), roughness=0.28, coat=0.24)
    mat_fire_y = get_lego_abs_mat("DragonFireY", (1.0, 0.72, 0.04), roughness=0.22, coat=0.0, emission_strength=1.9)
    mat_fire_o = get_lego_abs_mat("DragonFireO", (1.0, 0.24, 0.01), roughness=0.22, coat=0.0, emission_strength=1.35)
    mat_fire_r = get_lego_abs_mat("DragonFireR", (0.85, 0.08, 0.01), roughness=0.28, coat=0.0, emission_strength=0.90)

    # Hide ALL cap sub-parts & trims cleanly (including parent empty!) so ONLY tall white Chef Hat shows!
    ranger = cast["ranger"]
    ranger["cap"].hide_render = True
    ranger["cap"].hide_viewport = True
    for obj in list(ranger["cap"].children_recursive):
        obj.hide_render = True
        obj.hide_viewport = True
    for ob_nm in ("Minifig_CapDome", "Minifig_CapVisor", "Minifig_HairBack", "MF9_CapRib", "MF9_CapBtn", "MF9_CapBadge"):
        o_c = bpy.data.objects.get(ob_nm)
        if o_c is not None:
            o_c.hide_render = True
            o_c.hide_viewport = True
    chef_hat = _new_empty("ChefHat_Root", col, loc=(0.0, 0.0, 0.155), parent=ranger["head"])
    _add_parting_collar("ChefHatBand", col, chef_hat, (0.0, 0.0, 0.025), 0.100, 0.100, 0.068, mat_white)
    for pi in range(6):
        ang = pi * 2.0 * math.pi / 6.0
        bm_p = bmesh.new()
        bmesh.ops.create_icosphere(bm_p, subdivisions=1, radius=0.062)
        me_p = bpy.data.meshes.new(f"ChefPuff_{pi}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        _smooth_mesh(me_p)
        me_p.materials.append(mat_white)
        po = bpy.data.objects.new(f"ChefPuff_{pi}", me_p)
        po.location = Vector((0.052 * math.cos(ang), 0.052 * math.sin(ang), 0.095))
        col.objects.link(po)
        po.parent = chef_hat
    # Sleek tapered trapezoidal cloth apron hugging Minifig_Torso flush (ZERO floating box overhang!)
    bm_ap = bmesh.new()
    # Bottom sits right at belt top (z=0.028, width=0.204, y=-0.068), top bib fits chest (z=0.195, width=0.136, y=-0.063)!
    vf = [
        bm_ap.verts.new((-0.102, -0.071, 0.026)), bm_ap.verts.new(( 0.102, -0.071, 0.026)),
        bm_ap.verts.new(( 0.068, -0.066, 0.192)), bm_ap.verts.new((-0.068, -0.066, 0.192)),
    ]
    vb = [
        bm_ap.verts.new((-0.102, -0.061, 0.026)), bm_ap.verts.new(( 0.102, -0.061, 0.026)),
        bm_ap.verts.new(( 0.068, -0.056, 0.192)), bm_ap.verts.new((-0.068, -0.056, 0.192)),
    ]
    bm_ap.faces.new((vf[0], vf[1], vf[2], vf[3]))
    bm_ap.faces.new((vb[3], vb[2], vb[1], vb[0]))
    for i in range(4):
        ni = (i + 1) % 4
        bm_ap.faces.new((vf[i], vb[i], vb[ni], vf[ni]))
    bmesh.ops.recalc_face_normals(bm_ap, faces=bm_ap.faces)
    bmesh.ops.bevel(bm_ap, geom=list(bm_ap.edges), offset=0.0025, segments=1, affect="EDGES")
    me_ap = bpy.data.meshes.new("ChefApronV9")
    bm_ap.to_mesh(me_ap)
    bm_ap.free()
    _smooth_mesh(me_ap)
    me_ap.materials.append(mat_white)
    ap_o = bpy.data.objects.new("ChefApronV9", me_ap)
    col.objects.link(ap_o)
    ap_o.parent = ranger["body"]
    # Cute crimson neck tie accent & waist tie band on front of apron!
    mat_ap_red = get_lego_abs_mat("ChefTieRedV11", (0.78, 0.14, 0.12), roughness=0.26, coat=0.24)
    for sx_s in (-1.0, 1.0):
        _add_beveled_plate(f"ChefStrap_{int(sx_s)}", col, ranger["body"], (0.016, 0.010, 0.036), (sx_s * 0.054, -0.062, 0.204), mat_ap_red, rot_deg=(0.0, sx_s * 12.0, 0.0), bevel_w=0.002)
    _add_beveled_plate("ChefWaistTie", col, ranger["body"], (0.214, 0.014, 0.018), (0.0, -0.070, 0.044), mat_ap_red, bevel_w=0.003)

    # Raptor Blue Turbo Chopsticks held cleanly FORWARD in Blue's right claw (never sticking up like antennae!)
    chops = _new_empty("Blue_Chopsticks", col, loc=(0.0, -0.142, -0.042), parent=cast["raptor_blue"]["wing_r"])
    for ci, ang_z in enumerate((-7.0, 7.0)):
        _add_beveled_plate(f"BlueChop_{ci}", col, chops, (0.010, 0.24, 0.010), (ci * 0.016 - 0.008, -0.085, 0.0), mat_bamboo, rot_deg=(-12.0, 0.0, ang_z), bevel_w=0.002)

    # Stylized Multi-Layer Cartoon Dragon Fire Jet (rich golden-orange flame jet — ZERO pale pink cone!)
    fire_root = _new_empty("Rexy_FireBreath", col, loc=(0.0, -0.34, 0.04), parent=cast["trex"]["head"])
    layers = []
    for tag, r1, r2, ln, mat_f in (
        ("Core", 0.05, 0.14, 0.92, mat_fire_y),
        ("Mid",  0.08, 0.22, 1.15, mat_fire_o),
        ("Out",  0.11, 0.29, 1.32, mat_fire_r),
    ):
        bm_f = bmesh.new()
        bmesh.ops.create_cone(bm_f, cap_ends=True, cap_tris=False, segments=12, radius1=r1, radius2=r2, depth=ln, matrix=Matrix.Translation((0, -ln * 0.5, 0)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"))
        for vi, v in enumerate(bm_f.verts):
            if abs(v.co.y) > 0.25:
                v.co.x *= 0.85 + 0.30 * abs(math.sin(vi * 2.1))
                v.co.z *= 0.85 + 0.30 * abs(math.cos(vi * 1.9))
        me_f = bpy.data.meshes.new(f"DragonFire_{tag}")
        bm_f.to_mesh(me_f)
        bm_f.free()
        for p in me_f.polygons:
            p.use_smooth = False  # Crisp faceted anime/cartoon fire!
        me_f.materials.append(mat_f)
        fo = bpy.data.objects.new(f"DragonFire_{tag}", me_f)
        col.objects.link(fo)
        fo.parent = fire_root
        layers.append(fo)

    return {"chef_hat": chef_hat, "chopsticks": chops, "fire_root": fire_root, "fire_layers": layers}
