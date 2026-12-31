"""V5 Cinema-Grade Hybrid LEGO Jurassic World Environment: Feathered Ferns, Split-Leaflet Palms, 3D Pebbles/Twigs, Shadow Gobo & Gate."""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from src.lego_jurassic_dinosaurs import _smooth_mesh
from src.lego_jurassic_materials import (
    get_jungle_bark_mat,
    get_jungle_foliage_mat,
    get_jungle_ground_mat,
    get_lego_abs_mat,
)
from src.lego_jurassic_world import (
    _build_bukit_saurus_v4,
    _build_cgi_rock_mesh,
    _build_lego_botanical_plant_mesh,
    _build_lego_jurassic_park_gate,
    _new_collection,
    _new_empty,
)


def _build_feathered_palm_mesh(variant: int = 0) -> bpy.types.Mesh:
    """Build a REAL split-leaflet Jurassic Park tropical palm tree (curved ringed trunk + 11 fronds × 28 individual blades!)."""
    mat_bark = get_jungle_bark_mat("PalmBarkV5", (0.24, 0.16, 0.10))
    mat_frond = get_jungle_foliage_mat(
        f"PalmFrondV5_{variant}",
        (0.11, 0.34, 0.10) if variant % 2 == 0 else (0.14, 0.38, 0.12),
        roughness=0.40,
    )

    bm = bmesh.new()
    h = 2.75 if variant == 0 else (2.40 if variant == 1 else 3.05)
    lean_x = 0.34 if variant == 0 else (-0.28 if variant == 1 else 0.18)
    lean_y = 0.16 if variant == 0 else (-0.12 if variant == 1 else 0.24)

    # 1. Curved organic ringed palm trunk (mat slot 0)
    n_seg, n_ring = 12, 10
    rings = []
    for s in range(n_seg + 1):
        u = s / float(n_seg)
        z = u * h
        cx, cy = lean_x * (u ** 1.65), lean_y * (u ** 1.65)
        rad = (0.14 * (1.0 - 0.50 * u)) * (1.0 + 0.10 * math.sin(s * math.pi))
        rings.append([
            bm.verts.new((cx + math.cos(i * 2 * math.pi / n_ring) * rad, cy + math.sin(i * 2 * math.pi / n_ring) * rad, z))
            for i in range(n_ring)
        ])
    for s in range(n_seg):
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            f = bm.faces.new((rings[s][i], rings[s][ni], rings[s + 1][ni], rings[s + 1][i]))
            f.material_index = 0

    # 2. 11 Arching Feathered Palm Fronds with INDIVIDUAL Split Drooping Leaflets! (mat slot 1)
    top = Vector((lean_x, lean_y, h))
    n_fronds = 11
    for fi in range(n_fronds):
        az = (fi / float(n_fronds)) * 2.0 * math.pi + variant * 0.45
        ca, sa = math.cos(az), math.sin(az)
        fwd = Vector((ca, sa, 0.0))
        side = Vector((-sa, ca, 0.0))
        flen = 1.38 if (fi % 2 == 0) else 1.08
        pitch_h = 0.36 if (fi % 2 == 0) else 0.56

        n_pairs = 13
        prev_stem = None
        for k in range(n_pairs + 1):
            t = k / float(n_pairs)
            dist = t * flen
            dz = math.sin(t * math.pi * 0.82) * 0.46 * pitch_h - (t ** 2.15) * 0.52
            stem_p = top + fwd * dist + Vector((0, 0, dz))
            if prev_stem is not None and 0 < k < n_pairs:
                # Left & right split drooping palm leaflets!
                env = math.sin(t * math.pi)
                blade_len = (0.34 if fi % 2 == 0 else 0.28) * (0.28 + 0.72 * env)
                blade_w = 0.026 * (0.4 + 0.6 * env)
                for sgn in (-1.0, 1.0):
                    p0 = stem_p - fwd * blade_w
                    p1 = stem_p + fwd * blade_w
                    mid = stem_p + side * (sgn * blade_len * 0.55) + fwd * (blade_len * 0.22) + Vector((0, 0, -blade_len * 0.16))
                    tip = stem_p + side * (sgn * blade_len) + fwd * (blade_len * 0.42) + Vector((0, 0, -blade_len * 0.46))
                    v0 = bm.verts.new(p0)
                    v1 = bm.verts.new(p1)
                    vm0 = bm.verts.new(mid - fwd * (blade_w * 0.6))
                    vm1 = bm.verts.new(mid + fwd * (blade_w * 0.6))
                    vt = bm.verts.new(tip)
                    f1 = bm.faces.new((v0, v1, vm1, vm0))
                    f2 = bm.faces.new((vm0, vm1, vt))
                    f1.material_index = 1
                    f2.material_index = 1
            prev_stem = stem_p

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"CGIFeatheredPalm_V{variant}")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_bark)
    me.materials.append(mat_frond)
    return me


def _build_feathered_fern_mesh(variant: int = 0) -> bpy.types.Mesh:
    """Build a TRUE compound pinnate tropical fern rosette (8 arching stems × 20 serrated leaflets — ZERO flat paddles!)."""
    mat_fern = get_jungle_foliage_mat(
        f"FeatheredFernV5_{variant}",
        (0.10, 0.30, 0.08) if variant == 0 else (0.16, 0.36, 0.11),
        roughness=0.42,
    )
    bm = bmesh.new()
    n_fronds = 8 if variant == 0 else 7
    for fi in range(n_fronds):
        az = (fi / float(n_fronds)) * 2.0 * math.pi + variant * 0.38
        ca, sa = math.cos(az), math.sin(az)
        fwd = Vector((ca, sa, 0.0))
        side = Vector((-sa, ca, 0.0))
        flen = 0.54 + 0.10 * (fi % 2)
        n_pinnae = 11
        for k in range(1, n_pinnae):
            t = k / float(n_pinnae)
            dist = t * flen
            dz = 0.25 * math.sin(t * math.pi * 0.78) + 0.03 * t
            stem_p = fwd * dist + Vector((0, 0, dz))
            env = math.sin(t * math.pi)
            plen = 0.145 * (0.25 + 0.75 * env)
            pw = 0.018 * (0.4 + 0.6 * env)
            for sgn in (-1.0, 1.0):
                v0 = bm.verts.new(stem_p - fwd * pw)
                v1 = bm.verts.new(stem_p + fwd * pw)
                vt = bm.verts.new(stem_p + side * (sgn * plen) + fwd * (plen * 0.25) + Vector((0, 0, -plen * 0.18)))
                bm.faces.new((v0, v1, vt))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"CGIFeatheredFern_V{variant}")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_fern)
    return me


def _build_3d_pebbles_and_twigs_scatter(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> bpy.types.Object:
    """Build 140+ real 3D pebbles & twigs resting physically on the dirt clearing (signature 12:26 macro ground detail!)."""
    mat_peb_lt = get_jungle_bark_mat("PebbleLightV5", (0.38, 0.34, 0.27))
    mat_peb_dk = get_jungle_bark_mat("PebbleDarkV5", (0.22, 0.18, 0.14))
    mat_twig = get_jungle_bark_mat("ForestTwigV5", (0.26, 0.18, 0.11))

    rng = random.Random(2030)
    bm = bmesh.new()

    # 115 small irregular 3D pebbles scattered across the clearing
    for i in range(115):
        ang = rng.uniform(0, 2.0 * math.pi)
        rad = math.sqrt(rng.uniform(0.02, 1.0)) * 2.15
        px, py = rad * math.cos(ang), rad * math.sin(ang) * 0.80
        rx = rng.uniform(0.012, 0.036)
        ry = rx * rng.uniform(0.7, 1.3)
        rz = rx * rng.uniform(0.45, 0.72)
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z")
        mat_x = Matrix.Translation((px, py, rz * 0.45)) @ rot @ Matrix.Diagonal((rx, ry, rz, 1.0))
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=mat_x)
        mi = 0 if (i % 2 == 0) else 1
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mi

    # 35 thin fallen jungle twigs resting cleanly on soil
    for i in range(35):
        ang = rng.uniform(0, 2.0 * math.pi)
        rad = math.sqrt(rng.uniform(0.06, 1.0)) * 2.05
        px, py = rad * math.cos(ang), rad * math.sin(ang) * 0.80
        tlen = rng.uniform(0.08, 0.24)
        trad = rng.uniform(0.004, 0.008)
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
        mat_x = Matrix.Translation((px, py, trad * 0.8)) @ rot
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=trad, radius2=trad * 0.7, depth=tlen, matrix=mat_x)
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("JungleClearing_PebblesTwigs")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_peb_lt)
    me.materials.append(mat_peb_dk)
    me.materials.append(mat_twig)
    obj = bpy.data.objects.new("JungleClearing_PebblesTwigs", me)
    col.objects.link(obj)
    obj.parent = plateau_parent
    return obj


def _build_canopy_shadow_gobo(col: bpy.types.Collection) -> bpy.types.Object:
    """Create invisible overhead jungle leaf shadow gobo casting authentic dappled outdoor shadows on ground!"""
    bm = bmesh.new()
    rng = random.Random(909)
    # Place organic leaf shadow blockers around the perimeter of sun ray path (keeping center clearing sunlit!)
    for i in range(18):
        ang = (i / 18.0) * 2.0 * math.pi + rng.uniform(-0.15, 0.15)
        r = rng.uniform(2.6, 5.4)
        cx, cy = r * math.cos(ang) + 2.2, r * math.sin(ang) - 1.6
        sx, sy = rng.uniform(0.65, 1.35), rng.uniform(0.35, 0.75)
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z")
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0, matrix=Matrix.Translation((cx, cy, 6.8)) @ rot @ Matrix.Diagonal((sx, sy, 1.0, 1.0)))
    me = bpy.data.meshes.new("Canopy_ShadowGobo")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Canopy_ShadowGobo", me)
    obj.visible_camera = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    obj.visible_transmission = False
    obj.visible_shadow = True
    col.objects.link(obj)
    return obj


def setup_v5_jw_cinema_lighting(scene: bpy.types.Scene) -> dict:
    """Official LEGO Jurassic World Outdoor Cinema Lighting (1.4° Crisp Sun + Dark Grounded Shadows + Soft Bounce)."""
    from src.scene_setup import setup_v3_kid_friendly_lighting

    light_rig = setup_v3_kid_friendly_lighting(scene)
    # Crisp outdoor Isla Nublar sunlight (1.4° creates sharp dark contact shadows right under claws like 12:26!)
    light_rig["sun"].data.energy = 4.6
    light_rig["sun"].data.angle = math.radians(1.4)
    light_rig["sun"].data.color = (1.0, 0.96, 0.88)
    light_rig["sun"].rotation_euler = (math.radians(46.0), math.radians(12.0), math.radians(-38.0))
    # Subtle jungle bounce fill (keeps contrast rich & sculptural instead of washed-out flat!)
    light_rig["fill"].data.energy = 20.0
    light_rig["fill"].data.color = (0.90, 0.96, 0.88)
    # Clean plastic edge highlight rim
    light_rig["rim"].data.energy = 128.0
    light_rig["rim"].data.color = (0.86, 0.94, 1.0)
    light_rig["bg_node"].inputs["Strength"].default_value = 0.95

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.04
    return light_rig


def build_world_v5() -> dict:
    """Build V5 Cinema-Grade Hybrid LEGO Jurassic World Environment."""
    rng = random.Random(1993)
    canyon_col = _new_collection("Canyon_Static")
    plateau_col = _new_collection("BukitSaurus_Plateau")
    clouds_col = _new_collection("LEGO_Clouds")

    mat_ground = get_jungle_ground_mat()
    mat_ridge = get_jungle_foliage_mat("DistantJungleRidgeV5", (0.08, 0.21, 0.08), roughness=0.74)
    mat_volcano = get_jungle_bark_mat("IslaVolcanoV5", (0.15, 0.18, 0.19))
    mat_cloud = get_lego_abs_mat("SoftSkyCloudV5", (0.94, 0.95, 0.96), roughness=0.84, coat=0.0, emission_strength=0.12)

    # 1. Surrounding Isla Nublar Valley + 360° Jungle Peaks + Invisible Shadow Gobo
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
        bmesh.ops.create_cone(bm_mt, cap_ends=True, cap_tris=False, segments=10, radius1=4.8, radius2=0.9, depth=h_peak)
        for v in bm_mt.verts:
            v.co.x *= 1.0 + 0.16 * math.sin(v.co.z * 1.4 + i)
            v.co.y *= 1.0 + 0.16 * math.cos(v.co.z * 1.2 + i)
        me_mt = bpy.data.meshes.new(f"IslaJunglePeak_{i}")
        bm_mt.to_mesh(me_mt)
        bm_mt.free()
        _smooth_mesh(me_mt)
        me_mt.materials.append(mat_volcano if i % 5 == 0 else mat_ridge)
        mto = bpy.data.objects.new(f"IslaJunglePeak_{i}", me_mt)
        mto.location = Vector((rad * math.cos(ang), rad * math.sin(ang), -2.2 + h_peak * 0.45))
        canyon_col.objects.link(mto)

    _build_canopy_shadow_gobo(canyon_col)

    # 2. Moving Plateau Parent + Giant Smooth-Molded BUKIT-SAURUS
    plateau_parent = _new_empty("Plateau_Parent", plateau_col, loc=(0.0, 0.0, 0.0))
    bukit_saurus = _build_bukit_saurus_v4(plateau_col, plateau_parent)

    # Displaced Realistic Dirt/Pebble/Moss Clearing + 140+ real 3D pebbles & twigs!
    bm_cl = bmesh.new()
    bmesh.ops.create_grid(bm_cl, x_segments=42, y_segments=42, size=2.65)
    uv_cl = bm_cl.loops.layers.uv.verify()
    for v in bm_cl.verts:
        nx, ny = v.co.x / 2.55, v.co.y / 2.05
        nr = math.hypot(nx, ny)
        if nr > 1.0:
            v.co.x /= nr
            v.co.y /= nr
            nr = 1.0
        micro = 0.008 * math.sin(v.co.x * 11.0) * math.cos(v.co.y * 9.5)
        if nr < 0.72:
            v.co.z = micro * 0.45
        else:
            edge_u = (nr - 0.72) / 0.28
            v.co.z = 0.08 * math.sin(edge_u * math.pi * 0.75) - 0.14 * (edge_u ** 2.2) + micro
    for face in bm_cl.faces:
        for lp in face.loops:
            lp[uv_cl].uv = ((lp.vert.co.x + 2.65) / 5.30, (lp.vert.co.y + 2.65) / 5.30)
    me_cl = bpy.data.meshes.new("JungleClearing_Ground")
    bm_cl.to_mesh(me_cl)
    bm_cl.free()
    _smooth_mesh(me_cl)
    me_cl.materials.append(mat_ground)
    cl_o = bpy.data.objects.new("JungleClearing_Ground", me_cl)
    plateau_col.objects.link(cl_o)
    cl_o.parent = plateau_parent

    _build_3d_pebbles_and_twigs_scatter(plateau_col, plateau_parent)

    # 3. Iconic Brick-Built Official LEGO JURASSIC PARK Main Gate & Paddock Fences!
    _build_lego_jurassic_park_gate(plateau_col, plateau_parent)

    # 4. Mossy Pedestal Rock & Scattered Natural Boulders
    rock_me = _build_cgi_rock_mesh("JungleBoulderV5")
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

    # 5. Split-Leaflet Jurassic Park Palm Trees & Compound Pinnate Feathered Ferns!
    palm_meshes = [_build_feathered_palm_mesh(v) for v in (0, 1, 2)]
    tree_objs: list[bpy.types.Object] = []
    palm_specs = [
        (-2.32, 1.05, 0, 1.02, "HeroTreeL"),
        (2.26, 1.15, 2, 1.06, "HeroTreeR"),
        (-2.32, 0.15, 1, 0.96, "SidePalmW"),
        (2.32, 0.05, 0, 1.02, "SidePalmE"),
        (-2.22, 1.95, 2, 1.16, "GatePalmL"),
        (2.22, 1.90, 1, 1.14, "GatePalmR"),
        (-1.18, 2.68, 0, 1.22, "BackPalmL"),
        (1.26, 2.68, 2, 1.18, "BackPalmR"),
    ]
    for tx, ty, var, sc, tname in palm_specs:
        to = bpy.data.objects.new(tname, palm_meshes[var])
        to.location = Vector((tx, ty, -0.05))
        to.rotation_euler = (0.0, 0.0, var * 1.2 + tx * 0.4)
        to.scale = Vector((sc, sc, sc))
        plateau_col.objects.link(to)
        to.parent = plateau_parent
        tree_objs.append(to)

    tree_bird_perch_world = (-1.35, 0.90, 1.48)

    mat_leaf_fall = get_jungle_foliage_mat("FallLeafV5", (0.16, 0.42, 0.12))
    bm_flf = bmesh.new()
    bmesh.ops.create_uvsphere(bm_flf, u_segments=8, v_segments=6, radius=0.062)
    for v in bm_flf.verts:
        v.co.x *= 1.65
        v.co.y *= 0.60
        v.co.z *= 0.12
    me_flf = bpy.data.meshes.new("FallingTropicalLeafV5")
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

    # 18 Official Glossy Dark-Green Molded LEGO Botanical Plant Pieces tucked along left/right clearing edges (like 12:26 top-left!)
    lego_plant_me = _build_lego_botanical_plant_mesh()
    for pi in range(18):
        ang = pi * (2.0 * math.pi / 18.0) + rng.uniform(-0.14, 0.14)
        rad_x = rng.uniform(1.05, 1.98)
        rad_y = rng.uniform(0.75, 1.44)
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

    # 6. Soft Stylized CGI Cumulus Clouds
    bm_cld = bmesh.new()
    for px, py, pz, r in [(0, 0, 0.2, 0.45), (-0.38, 0.04, 0.14, 0.32), (0.40, -0.02, 0.15, 0.34), (-0.16, 0.02, 0.36, 0.30), (0.18, -0.02, 0.32, 0.28)]:
        bmesh.ops.create_uvsphere(bm_cld, u_segments=14, v_segments=10, radius=r, matrix=Matrix.Translation((px, py, pz)))
    me_cld = bpy.data.meshes.new("CGISoftCloudV5")
    bm_cld.to_mesh(me_cld)
    bm_cld.free()
    _smooth_mesh(me_cld)
    me_cld.materials.append(mat_cloud)

    cloud_specs = [
        (-5.5, 9.5, 5.4, 2.2), (0.8, 11.2, 6.0, 2.5), (6.4, 9.2, 5.5, 2.1),
        (-10.5, 6.8, 6.4, 2.6), (10.8, 5.8, 6.5, 2.4), (-3.0, 14.5, 7.6, 2.9),
        (4.5, 15.0, 8.2, 2.8), (-9.0, 13.0, 7.8, 2.7), (12.0, 12.0, 7.4, 2.6),
        (-6.8, -3.5, 7.5, 2.4), (7.5, -4.0, 7.8, 2.3), (0.0, -8.2, 8.4, 2.6),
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
