"""V4 Official LEGO Jurassic World Hybrid Cinematic World: CGI Isla Nublar Jungle + Brick-Built JURASSIC PARK Gate + Molded BUKIT-SAURUS."""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from src.config import P, PLATE_H
from src.lego_bricks import grid_to_world, place_brick
from src.lego_jurassic_dinosaurs import (
    _add_back_stud_saddle,
    _add_bevel,
    _add_molded_dino_foot,
    _add_subsurf,
    _add_toy_joint_socket,
    _build_limb_mold,
    _build_lofted_mold,
    _smooth_mesh,
)
from src.lego_jurassic_materials import (
    get_jungle_bark_mat,
    get_jungle_foliage_mat,
    get_jungle_ground_mat,
    get_lego_abs_mat,
    get_printed_lego_mat,
)


def _new_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def _new_empty(
    name: str,
    col: bpy.types.Collection,
    loc: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 0.22
    emp.location = Vector(loc)
    emp.rotation_mode = "XYZ"
    col.objects.link(emp)
    if parent is not None:
        emp.parent = parent
    return emp


def _build_cgi_palm_tree_mesh(variant: int = 0) -> bpy.types.Mesh:
    """Build a graceful curved stylized 3D CGI Jurassic Park tropical palm tree (bark trunk + arching frond crown)."""
    mat_bark = get_jungle_bark_mat("PalmBark", (0.24, 0.16, 0.10))
    mat_frond = get_jungle_foliage_mat(f"PalmFrond_{variant}", (0.12, 0.34, 0.11) if variant % 2 == 0 else (0.15, 0.38, 0.13))

    bm = bmesh.new()
    h = 2.65 if variant == 0 else (2.30 if variant == 1 else 2.95)
    lean_x = 0.34 if variant == 0 else (-0.28 if variant == 1 else 0.18)
    lean_y = 0.16 if variant == 0 else (-0.12 if variant == 1 else 0.24)

    # 1. Curved ringed palm trunk (material slot 0)
    n_seg = 10
    n_ring = 10
    rings = []
    for s in range(n_seg + 1):
        u = s / float(n_seg)
        z = u * h
        cx = lean_x * (u ** 1.65)
        cy = lean_y * (u ** 1.65)
        rad = (0.135 * (1.0 - 0.52 * u)) * (1.0 + 0.08 * math.sin(s * math.pi))
        ring = []
        for i in range(n_ring):
            ang = (i / float(n_ring)) * 2.0 * math.pi
            ring.append(bm.verts.new((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, z)))
        rings.append(ring)

    for s in range(n_seg):
        r0, r1 = rings[s], rings[s + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = 0

    # 2. Lush arching tropical palm fronds radiating from crown (material slot 1)
    top_x, top_y, top_z = lean_x, lean_y, h
    n_fronds = 11
    for fi in range(n_fronds):
        az = (fi / float(n_fronds)) * 2.0 * math.pi + variant * 0.4
        tier_pitch = 0.32 if (fi % 2 == 0) else 0.58
        flen = 1.25 if (fi % 2 == 0) else 0.98
        ca, sa = math.cos(az), math.sin(az)
        px_dir, py_dir = -sa, ca  # perpendicular width axis

        f_steps = 6
        prev_l = prev_m = prev_r = None
        for k in range(f_steps + 1):
            t = k / float(f_steps)
            dist = t * flen
            # Graceful tropical arch: rises near crown then droops gently outward
            dz = math.sin(t * math.pi * 0.85) * 0.42 * tier_pitch - (t ** 2.2) * 0.46
            w_half = 0.20 * math.sin(t * math.pi) + 0.015
            droop_edge = -0.055 * math.sin(t * math.pi)
            mx = top_x + ca * dist
            my = top_y + sa * dist
            mz = top_z + dz
            vm = bm.verts.new((mx, my, mz))
            vl = bm.verts.new((mx + px_dir * w_half, my + py_dir * w_half, mz + droop_edge))
            vr = bm.verts.new((mx - px_dir * w_half, my - py_dir * w_half, mz + droop_edge))
            if prev_m is not None:
                f1 = bm.faces.new((prev_l, prev_m, vm, vl))
                f2 = bm.faces.new((prev_m, prev_r, vr, vm))
                f1.material_index = 1
                f2.material_index = 1
            prev_l, prev_m, prev_r = vl, vm, vr

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"CGIPalmTree_V{variant}")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_bark)
    me.materials.append(mat_frond)
    return me


def _build_cgi_fern_mesh(variant: int = 0) -> bpy.types.Mesh:
    """Build a lush stylized 3D CGI Jurassic Park tropical fern cluster (multiple arching feathery fronds)."""
    mat_fern = get_jungle_foliage_mat(f"JungleFern_{variant}", (0.11, 0.32, 0.09) if variant == 0 else (0.17, 0.38, 0.12))
    bm = bmesh.new()
    n_fronds = 8 if variant == 0 else 6
    for fi in range(n_fronds):
        az = (fi / float(n_fronds)) * 2.0 * math.pi + variant * 0.5
        ca, sa = math.cos(az), math.sin(az)
        px, py = -sa, ca
        flen = 0.48 + 0.08 * (fi % 2)
        prev_l = prev_m = prev_r = None
        for k in range(6):
            t = k / 5.0
            dist = t * flen
            dz = 0.24 * math.sin(t * math.pi * 0.78) + 0.04 * t
            wh = 0.105 * math.sin(t * math.pi) + 0.008
            vm = bm.verts.new((ca * dist, sa * dist, dz))
            vl = bm.verts.new((ca * dist + px * wh, sa * dist + py * wh, dz - 0.02))
            vr = bm.verts.new((ca * dist - px * wh, sa * dist - py * wh, dz - 0.02))
            if prev_m is not None:
                bm.faces.new((prev_l, prev_m, vm, vl))
                bm.faces.new((prev_m, prev_r, vr, vm))
            prev_l, prev_m, prev_r = vl, vm, vr

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"CGIFern_V{variant}")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_fern)
    return me


def _build_lego_botanical_plant_mesh() -> bpy.types.Mesh:
    """Build official glossy dark-green molded LEGO botanical stem/leaf piece with hollow studs (like 12:26 top-left!)."""
    mat_lego_leaf = get_lego_abs_mat("LegoBotanicalGreen", (0.05, 0.28, 0.08), roughness=0.18, coat=0.35)
    bm = bmesh.new()
    # 3 radiating smooth molded LEGO plant stalks with signature circular hollow top studs!
    for ang_deg in (0.0, 120.0, 240.0):
        rad = math.radians(ang_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        # Connecting stem bar
        rot = Matrix.Rotation(rad, 4, "Z")
        bmesh.ops.create_cube(bm, size=1.0, matrix=rot @ Matrix.Translation((0.045, 0.0, 0.012)) @ Matrix.Diagonal((0.09, 0.024, 0.016, 1.0)))
        # Raised LEGO botanical stud tip
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18, radius1=0.026, radius2=0.025, depth=0.036, matrix=Matrix.Translation((ca * 0.088, sa * 0.088, 0.020)))
    # Center stud hub
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18, radius1=0.028, radius2=0.027, depth=0.042, matrix=Matrix.Translation((0.0, 0.0, 0.022)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("OfficialLegoPlantPiece")
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_lego_leaf)
    return me


def _build_cgi_rock_mesh(name: str = "JungleBoulder") -> bpy.types.Mesh:
    """Build a natural smooth mossy jungle boulder."""
    mat_rock = get_jungle_bark_mat("JungleRock", (0.28, 0.27, 0.24))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.22)
    for v in bm.verts:
        n = 1.0 + 0.16 * math.sin(v.co.x * 13.0) * math.cos(v.co.y * 11.0) + 0.10 * math.sin(v.co.z * 9.0)
        v.co.x *= 1.15 * n
        v.co.y *= 1.02 * n
        v.co.z = max(0.0, (v.co.z * 0.72 + 0.11) * n)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    _smooth_mesh(me)
    me.materials.append(mat_rock)
    return me


def _build_lego_jurassic_park_gate(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> bpy.types.Object:
    """Build the Iconic Brick-Built Official LEGO JURASSIC PARK Main Gate (stone pillars, double doors, torches & sign!)."""
    mat_stone = get_lego_abs_mat("GateStone", (0.24, 0.23, 0.21), roughness=0.26, coat=0.20)
    mat_stone_lt = get_lego_abs_mat("GateStoneLt", (0.34, 0.32, 0.28), roughness=0.26, coat=0.20)
    mat_wood = get_lego_abs_mat("GateWood", (0.20, 0.12, 0.06), roughness=0.24, coat=0.24)
    mat_gold = get_lego_abs_mat("GateGold", (0.88, 0.64, 0.12), roughness=0.18, coat=0.38)
    mat_fire = get_lego_abs_mat("GateTorchFire", (1.0, 0.56, 0.12), roughness=0.15, coat=0.30, emission_strength=2.6)
    mat_sign = get_printed_lego_mat("JPGateSign", "jp_gate_sign.png", roughness=0.18, coat=0.34, emission_strength=0.12)
    mat_fence = get_lego_abs_mat("FenceGrey", (0.16, 0.17, 0.19), roughness=0.24, coat=0.26, metallic=0.55)

    gate_root = _new_empty("JurassicGate_Root", col, loc=(0.0, 1.48, 0.0), parent=plateau_parent)

    # 1. Two Towering Stone Brick LEGO Gate Pillars (x = ±1.35m, height = 2.85m)
    for sx, tag in ((-1, "L"), (1, "R")):
        px = sx * 1.35
        for tier in range(8):
            w_t = 0.62 - tier * 0.022
            h_t = 0.36
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((w_t, 0.54, h_t, 1.0)))
            me = bpy.data.meshes.new(f"JurassicGate_Pillar_{tag}_{tier}")
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mat_stone if tier % 2 == 0 else mat_stone_lt)
            po = bpy.data.objects.new(f"JurassicGate_Pillar_{tag}_{tier}", me)
            po.location = Vector((px, 0.0, tier * h_t + h_t * 0.5))
            col.objects.link(po)
            po.parent = gate_root
            _add_bevel(po, width=0.014, segments=2)

        # Embossed LEGO studs capping each stone pillar!
        _add_back_stud_saddle(f"JurassicGate_TopStuds_{tag}", col, gate_root, loc=(px, 0.0, 2.90), rot_x_deg=0.0, cols_x=3, rows_y=3, stud_pitch=0.13, mat=mat_stone_lt)

        # Flaming LEGO Torch Brazier mounted prominently on front of each pillar!
        bm_t = bmesh.new()
        bmesh.ops.create_cone(bm_t, cap_ends=True, cap_tris=False, segments=14, radius1=0.08, radius2=0.15, depth=0.22)
        me_t = bpy.data.meshes.new(f"JurassicGate_Brazier_{tag}")
        bm_t.to_mesh(me_t)
        bm_t.free()
        _smooth_mesh(me_t)
        me_t.materials.append(mat_fence)
        bo = bpy.data.objects.new(f"JurassicGate_Brazier_{tag}", me_t)
        bo.location = Vector((px, -0.34, 1.92))
        col.objects.link(bo)
        bo.parent = gate_root

        # Glowing translucent LEGO flame tongue!
        for fl_i, (dx, dz, sc) in enumerate([(0.0, 0.24, 1.0), (0.05, 0.18, 0.65), (-0.05, 0.18, 0.65)]):
            bm_fl = bmesh.new()
            bmesh.ops.create_cone(bm_fl, cap_ends=True, cap_tris=False, segments=12, radius1=0.085 * sc, radius2=0.012, depth=0.34 * sc)
            me_fl = bpy.data.meshes.new(f"JurassicGate_Flame_{tag}_{fl_i}")
            bm_fl.to_mesh(me_fl)
            bm_fl.free()
            _smooth_mesh(me_fl)
            me_fl.materials.append(mat_fire)
            fo = bpy.data.objects.new(f"JurassicGate_Flame_{tag}_{fl_i}", me_fl)
            fo.location = Vector((px + dx, -0.34, 1.92 + dz))
            col.objects.link(fo)
            fo.parent = gate_root

        # Heavy Brick-Built Wooden Double Gate Doors (ajar ±22°!) with iconic horizontal crossbar beams!
        door_piv = _new_empty(f"JurassicGate_DoorPiv_{tag}", col, loc=(sx * 1.04, 0.0, 0.0), parent=gate_root)
        door_piv.rotation_euler = (0.0, 0.0, math.radians(-sx * 24.0))
        bm_d = bmesh.new()
        bmesh.ops.create_cube(bm_d, size=1.0, matrix=Matrix.Translation((-sx * 0.50, 0.0, 1.05)) @ Matrix.Diagonal((0.98, 0.14, 2.08, 1.0)))
        for bar_z in (0.35, 1.05, 1.75):
            bmesh.ops.create_cube(bm_d, size=1.0, matrix=Matrix.Translation((-sx * 0.50, -0.08, bar_z)) @ Matrix.Diagonal((0.96, 0.05, 0.14, 1.0)))
        me_d = bpy.data.meshes.new(f"JurassicGate_Door_{tag}")
        bm_d.to_mesh(me_d)
        bm_d.free()
        me_d.materials.append(mat_wood)
        do = bpy.data.objects.new(f"JurassicGate_Door_{tag}", me_d)
        col.objects.link(do)
        do.parent = door_piv
        _add_bevel(do, width=0.012, segments=2)

    # 2. Spanning Arch Beam + Iconic Printed "JURASSIC PARK" LEGO Sign Board!
    bm_a = bmesh.new()
    bmesh.ops.create_cube(bm_a, size=1.0, matrix=Matrix.Diagonal((3.28, 0.50, 0.56, 1.0)))
    me_a = bpy.data.meshes.new("JurassicGate_ArchBeam")
    bm_a.to_mesh(me_a)
    bm_a.free()
    me_a.materials.append(mat_stone)
    ao = bpy.data.objects.new("JurassicGate_ArchBeam", me_a)
    ao.location = Vector((0.0, 0.0, 2.68))
    col.objects.link(ao)
    ao.parent = gate_root
    _add_bevel(ao, width=0.016, segments=2)
    _add_back_stud_saddle("JurassicGate_ArchStuds", col, gate_root, loc=(0.0, 0.0, 2.97), rot_x_deg=0.0, cols_x=14, rows_y=2, stud_pitch=0.18, mat=mat_stone_lt)

    # Printed "JURASSIC PARK" plaque on front face (-Y) of the arch!
    bm_sg = bmesh.new()
    v0 = bm_sg.verts.new((-1.15, -0.27, 2.44))
    v1 = bm_sg.verts.new((1.15, -0.27, 2.44))
    v2 = bm_sg.verts.new((1.15, -0.27, 2.92))
    v3 = bm_sg.verts.new((-1.15, -0.27, 2.92))
    f_sg = bm_sg.faces.new((v0, v1, v2, v3))
    uv_sg = bm_sg.loops.layers.uv.verify()
    for lp, uv in zip(f_sg.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_sg].uv = uv
    me_sg = bpy.data.meshes.new("JurassicGate_SignPlaque")
    bm_sg.to_mesh(me_sg)
    bm_sg.free()
    me_sg.materials.append(mat_sign)
    sgo = bpy.data.objects.new("JurassicGate_SignPlaque", me_sg)
    col.objects.link(sgo)
    sgo.parent = gate_root

    # 3. Single snug Brick-Built Electric Paddock Fence bay per side strictly INSIDE plateau edge!
    for sx, tag in ((-1, "L"), (1, "R")):
        for fi in range(1):
            fx = sx * 2.02
            fy = -0.18
            bm_p = bmesh.new()
            bmesh.ops.create_cube(bm_p, size=1.0, matrix=Matrix.Diagonal((0.16, 0.16, 1.48, 1.0)))
            me_p = bpy.data.meshes.new(f"FencePost_{tag}_{fi}")
            bm_p.to_mesh(me_p)
            bm_p.free()
            me_p.materials.append(mat_fence)
            po = bpy.data.objects.new(f"FencePost_{tag}_{fi}", me_p)
            po.location = Vector((fx, fy, 0.74))
            col.objects.link(po)
            po.parent = gate_root
            _add_bevel(po, width=0.008, segments=2)

            # Yellow-black Jurassic hazard warning tile on post!
            bm_hz = bmesh.new()
            bmesh.ops.create_cube(bm_hz, size=1.0, matrix=Matrix.Diagonal((0.18, 0.18, 0.16, 1.0)))
            me_hz = bpy.data.meshes.new(f"FenceHazard_{tag}_{fi}")
            bm_hz.to_mesh(me_hz)
            bm_hz.free()
            me_hz.materials.append(mat_gold)
            hzo = bpy.data.objects.new(f"FenceHazard_{tag}_{fi}", me_hz)
            hzo.location = Vector((fx, fy, 1.26))
            col.objects.link(hzo)
            hzo.parent = gate_root

            # 3 horizontal LEGO Technic electric barrier bars connecting gate pillar -> fence post!
            for bz in (0.40, 0.80, 1.18):
                bm_b = bmesh.new()
                bmesh.ops.create_cone(bm_b, cap_ends=True, cap_tris=False, segments=12, radius1=0.020, radius2=0.020, depth=0.72, matrix=Matrix.Rotation(math.pi * 0.5, 4, "Y"))
                me_b = bpy.data.meshes.new(f"FenceBar_{tag}_{fi}_{bz:.1f}")
                bm_b.to_mesh(me_b)
                bm_b.free()
                _smooth_mesh(me_b)
                me_b.materials.append(mat_fence)
                bo = bpy.data.objects.new(f"FenceBar_{tag}_{fi}_{bz:.1f}", me_b)
                bo.location = Vector((fx - sx * 0.34, fy + 0.09, bz))
                bo.rotation_euler = (0.0, 0.0, math.radians(sx * -18.0))
                col.objects.link(bo)
                bo.parent = gate_root

    return gate_root


def _build_bukit_saurus_v4(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Giant Official Smooth-Molded LEGO Island Titan 'BUKIT-SAURUS' (deep molded shell, chunky legs & sleepy giant head!)."""
    mat_moss = get_lego_abs_mat("BukitMoss", (0.18, 0.34, 0.16), roughness=0.22, coat=0.28)
    mat_sage = get_lego_abs_mat("BukitSage", (0.26, 0.42, 0.22), roughness=0.22, coat=0.28)
    mat_belly = get_lego_abs_mat("BukitBelly", (0.72, 0.66, 0.50), roughness=0.24, coat=0.24)
    mat_claw = get_lego_abs_mat("BukitClaw", (0.04, 0.04, 0.05), roughness=0.14, coat=0.45)
    mat_tongue = get_lego_abs_mat("BukitTongue", (0.76, 0.34, 0.38), roughness=0.22, coat=0.38)
    mat_eye_y = get_lego_abs_mat("BukitEyeYellow", (0.94, 0.78, 0.16), roughness=0.14, coat=0.45)

    shell_root = _new_empty("BukitSaurus_Shell", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)

    # 1. Deep Smooth Molded Tortoise-Dino Under-Shell widened to support ALL trees & fence cleanly!
    bm_sh = bmesh.new()
    bmesh.ops.create_uvsphere(bm_sh, u_segments=28, v_segments=16, radius=1.0)
    for v in bm_sh.verts:
        v.co.x *= 2.86
        v.co.y *= 2.28
        if v.co.z > 0.0:
            v.co.z = -0.06
        else:
            v.co.z = v.co.z * 1.44 - 0.06
    me_sh = bpy.data.meshes.new("BukitSaurus_ShellMold")
    bm_sh.to_mesh(me_sh)
    bm_sh.free()
    _smooth_mesh(me_sh)
    me_sh.materials.append(mat_moss)
    sh_o = bpy.data.objects.new("BukitSaurus_ShellMold", me_sh)
    col.objects.link(sh_o)
    sh_o.parent = shell_root

    # Cream underbelly armor plate + decorative smooth LEGO armor spikes around shell rim
    bm_bl = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bl, u_segments=20, v_segments=10, radius=1.0)
    for v in bm_bl.verts:
        v.co.x *= 1.85
        v.co.y *= 1.42
        v.co.z = v.co.z * 0.42 - 1.28
    me_bl = bpy.data.meshes.new("BukitSaurus_Belly")
    bm_bl.to_mesh(me_bl)
    bm_bl.free()
    _smooth_mesh(me_bl)
    me_bl.materials.append(mat_belly)
    bl_o = bpy.data.objects.new("BukitSaurus_Belly", me_bl)
    col.objects.link(bl_o)
    bl_o.parent = shell_root

    for i in range(16):
        ang = i * (2.0 * math.pi / 16.0)
        bm_sp = bmesh.new()
        bmesh.ops.create_cone(bm_sp, cap_ends=True, cap_tris=False, segments=12, radius1=0.14, radius2=0.02, depth=0.34, matrix=Matrix.Rotation(math.pi * 0.5, 4, "Y") @ Matrix.Rotation(ang, 4, "Z"))
        me_sp = bpy.data.meshes.new(f"ShellSpike_{i}")
        bm_sp.to_mesh(me_sp)
        bm_sp.free()
        _smooth_mesh(me_sp)
        me_sp.materials.append(mat_belly)
        spo = bpy.data.objects.new(f"ShellSpike_{i}", me_sp)
        spo.location = Vector((2.88 * math.cos(ang), 2.30 * math.sin(ang), -0.18))
        spo.rotation_euler = (0.0, 0.0, ang)
        col.objects.link(spo)
        spo.parent = shell_root

    # 2. Four Thick Smooth-Molded Dinosaur Pillar Legs with Circular Toy Hip Sockets & Glossy Black Claws!
    # Feet plant flush on CanyonFloor (z = -2.20m) when plateau rises to z = +1.85m!
    legs = []
    for lname, lx, ly in (("FL", -1.42, -1.08), ("FR", 1.42, -1.08), ("BL", -1.42, 1.08), ("BR", 1.42, 1.08)):
        leg_piv = _new_empty(f"BukitLeg_{lname}", col, loc=(lx, ly, -0.45), parent=plateau_parent)
        _add_toy_joint_socket(f"BukitHip_{lname}", col, loc=(0.38 if lx > 0 else -0.38, 0.0, -0.12), radius=0.34, depth=0.26, mat_outer=mat_moss, mat_pin=mat_sage, parent=leg_piv, axis="X")
        l_st = [
            ((0.0, 0.0, 0.10), 0.42, 0.44, 0.22),
            ((0.0, 0.0, -1.20), 0.40, 0.42, 0.24),
            ((0.0, 0.0, -2.50), 0.36, 0.38, 0.24),
            ((0.0, 0.0, -3.45), 0.42, 0.44, 0.26),
        ]
        _build_limb_mold(f"BukitLegMold_{lname}", col, l_st, mat_moss, parent=leg_piv, n_ring=14, subsurf=1)
        # Foot base at -3.60 -> world z = 1.85 - 0.45 - 3.60 = -2.20m (exact canyon floor!)
        _add_molded_dino_foot(f"BukitFoot_{lname}", col, leg_piv, z_base=-3.60, scale=2.75, mat_skin=mat_sage, mat_claw=mat_claw, sickle_inner=False, side_sign=1)
        legs.append(leg_piv)

    # 3. Huge Friendly Smooth-Molded Giant Dinosaur Head extending cleanly PAST legs (zero jaw-leg clip!)
    neck_piv = _new_empty("BukitSaurus_Neck", col, loc=(1.42, -1.32, -0.52), parent=plateau_parent)
    nk_st = [
        ((0.0, 0.0, 0.0), 0.44, 0.42, 0.18),
        ((0.43, -0.51, 0.11), 0.40, 0.38, 0.18),
        ((0.86, -1.02, 0.22), 0.38, 0.36, 0.18),
    ]
    _build_lofted_mold("BukitNeck_Mold", col, nk_st, mat_moss, parent=neck_piv, n_ring=14, subsurf=2)

    head_piv = _new_empty("BukitSaurus_Head", col, loc=(0.86, -1.02, 0.22), parent=neck_piv)
    head_piv.scale = Vector((1.22, 1.22, 1.22))

    # Giant rounded smooth-molded friendly tortoise-dino skull extending along +X!
    bm_bh = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bh, u_segments=24, v_segments=16, radius=1.0)
    for v in bm_bh.verts:
        v.co.x = v.co.x * 0.72 + 0.48
        v.co.y *= 0.56
        if v.co.z < 0.0:
            v.co.z *= 0.10
        else:
            v.co.z = v.co.z * 0.48 + 0.04
    me_bh = bpy.data.meshes.new("BukitHead_Mold")
    bm_bh.to_mesh(me_bh)
    bm_bh.free()
    _smooth_mesh(me_bh)
    me_bh.materials.append(mat_sage)
    bho = bpy.data.objects.new("BukitHead_Mold", me_bh)
    col.objects.link(bho)
    bho.parent = head_piv

    # Giant cute sleepy yellow eyes + eyelids + sculpted cheek horns + nostrils!
    for sy, tag in ((-1, "R"), (1, "L")):
        # Sleepy yellow eye orb
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=16, v_segments=12, radius=0.13)
        me_e = bpy.data.meshes.new(f"BukitEye_{tag}")
        bm_e.to_mesh(me_e)
        bm_e.free()
        _smooth_mesh(me_e)
        me_e.materials.append(mat_eye_y)
        eo = bpy.data.objects.new(f"BukitEye_{tag}", me_e)
        eo.location = Vector((0.56, sy * 0.50, 0.27))
        col.objects.link(eo)
        eo.parent = head_piv

        bm_p = bmesh.new()
        bmesh.ops.create_uvsphere(bm_p, u_segments=12, v_segments=8, radius=0.058)
        me_p = bpy.data.meshes.new(f"BukitPupil_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        _smooth_mesh(me_p)
        me_p.materials.append(mat_claw)
        po = bpy.data.objects.new(f"BukitPupil_{tag}", me_p)
        po.location = Vector((0.62, sy * 0.61, 0.26))
        col.objects.link(po)
        po.parent = head_piv

        # Heavy sleepy upper eyelid resting cleanly ABOVE outward eye orb!
        bm_ld = bmesh.new()
        bmesh.ops.create_cube(bm_ld, size=1.0, matrix=Matrix.Diagonal((0.26, 0.13, 0.09, 1.0)))
        me_ld = bpy.data.meshes.new(f"BukitLid_{tag}")
        bm_ld.to_mesh(me_ld)
        bm_ld.free()
        me_ld.materials.append(mat_moss)
        ldo = bpy.data.objects.new(f"BukitLid_{tag}", me_ld)
        ldo.location = Vector((0.56, sy * 0.53, 0.36))
        col.objects.link(ldo)
        ldo.parent = head_piv
        _add_bevel(ldo, width=0.02, segments=2)

        # Nostril + cute cream cheek horn
        bm_n = bmesh.new()
        bmesh.ops.create_uvsphere(bm_n, u_segments=12, v_segments=8, radius=0.052)
        me_n = bpy.data.meshes.new(f"BukitNose_{tag}")
        bm_n.to_mesh(me_n)
        bm_n.free()
        _smooth_mesh(me_n)
        me_n.materials.append(mat_claw)
        no = bpy.data.objects.new(f"BukitNose_{tag}", me_n)
        no.location = Vector((1.10, sy * 0.16, 0.20))
        col.objects.link(no)
        no.parent = head_piv

        bm_h = bmesh.new()
        bmesh.ops.create_cone(bm_h, cap_ends=True, cap_tris=False, segments=12, radius1=0.11, radius2=0.02, depth=0.34, matrix=Matrix.Rotation(math.radians(-68.0), 4, "Y"))
        me_h = bpy.data.meshes.new(f"BukitHorn_{tag}")
        bm_h.to_mesh(me_h)
        bm_h.free()
        _smooth_mesh(me_h)
        me_h.materials.append(mat_belly)
        ho = bpy.data.objects.new(f"BukitHorn_{tag}", me_h)
        ho.location = Vector((-0.14, sy * 0.48, 0.34))
        col.objects.link(ho)
        ho.parent = head_piv

    # Hinged Giant Lower Jaw + Smooth Coral-Pink Tongue (opens along rot_y!)
    jaw_piv = _new_empty("BukitSaurus_Jaw", col, loc=(0.15, 0.0, 0.0), parent=head_piv)
    bm_bj = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bj, u_segments=22, v_segments=12, radius=1.0)
    for v in bm_bj.verts:
        v.co.x = v.co.x * 0.62 + 0.44
        v.co.y *= 0.46
        v.co.z = v.co.z * 0.15 - 0.10
    me_bj = bpy.data.meshes.new("BukitJaw_Mold")
    bm_bj.to_mesh(me_bj)
    bm_bj.free()
    _smooth_mesh(me_bj)
    me_bj.materials.append(mat_belly)
    bjo = bpy.data.objects.new("BukitJaw_Mold", me_bj)
    col.objects.link(bjo)
    bjo.parent = jaw_piv

    bm_bt = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bt, u_segments=16, v_segments=10, radius=1.0)
    for v in bm_bt.verts:
        v.co.x = v.co.x * 0.42 + 0.42
        v.co.y *= 0.28
        v.co.z = v.co.z * 0.06 + 0.02
    me_bt = bpy.data.meshes.new("BukitTongue_Mold")
    bm_bt.to_mesh(me_bt)
    bm_bt.free()
    _smooth_mesh(me_bt)
    me_bt.materials.append(mat_tongue)
    bto = bpy.data.objects.new("BukitTongue_Mold", me_bt)
    col.objects.link(bto)
    bto.parent = jaw_piv

    # 4. Smooth Molded Armored Club Tail
    tail_piv = _new_empty("BukitSaurus_Tail", col, loc=(-2.20, 0.30, -0.35), parent=plateau_parent)
    bm_tl = bmesh.new()
    bmesh.ops.create_cone(bm_tl, cap_ends=True, cap_tris=False, segments=16, radius1=0.38, radius2=0.18, depth=1.95, matrix=Matrix.Rotation(math.pi * 0.5, 4, "Y"))
    me_tl = bpy.data.meshes.new("BukitTail_Mold")
    bm_tl.to_mesh(me_tl)
    bm_tl.free()
    _smooth_mesh(me_tl)
    me_tl.materials.append(mat_moss)
    tlo = bpy.data.objects.new("BukitTail_Mold", me_tl)
    tlo.location = Vector((-0.95, 0.0, 0.0))
    col.objects.link(tlo)
    tlo.parent = tail_piv

    bm_cl = bmesh.new()
    bmesh.ops.create_uvsphere(bm_cl, u_segments=16, v_segments=12, radius=0.42)
    me_cl = bpy.data.meshes.new("BukitTailClub_Mold")
    bm_cl.to_mesh(me_cl)
    bm_cl.free()
    _smooth_mesh(me_cl)
    me_cl.materials.append(mat_belly)
    clo = bpy.data.objects.new("BukitTailClub_Mold", me_cl)
    clo.location = Vector((-1.95, 0.0, 0.05))
    col.objects.link(clo)
    clo.parent = tail_piv

    return {
        "root": plateau_parent,
        "shell_root": shell_root,
        "neck": neck_piv,
        "head": head_piv,
        "jaw": jaw_piv,
        "legs": legs,
        "tail": tail_piv,
    }


def build_world_v4() -> dict:
    """Build Official LEGO Jurassic World Hybrid Cinematic World (CGI Isla Nublar + Brick JURASSIC PARK Gate + BUKIT-SAURUS)."""
    rng = random.Random(1993)  # Original Jurassic Park year!
    canyon_col = _new_collection("Canyon_Static")
    plateau_col = _new_collection("BukitSaurus_Plateau")
    clouds_col = _new_collection("LEGO_Clouds")

    mat_ground = get_jungle_ground_mat()
    mat_ridge = get_jungle_foliage_mat("DistantJungleRidge", (0.09, 0.22, 0.09), roughness=0.72)
    mat_volcano = get_jungle_bark_mat("IslaVolcano", (0.16, 0.19, 0.20))
    mat_cloud = get_lego_abs_mat("SoftSkyCloud", (0.94, 0.95, 0.96), roughness=0.82, coat=0.0, emission_strength=0.14)

    # 1. Surrounding Isla Nublar Canyon Floor (z = -2.20m) + 360° Misty Lush Jungle Hills & Distant Volcano!
    bm_fl = bmesh.new()
    bmesh.ops.create_grid(bm_fl, x_segments=28, y_segments=28, size=18.0)
    uv_fl = bm_fl.loops.layers.uv.verify()
    for v in bm_fl.verts:
        r = math.hypot(v.co.x, v.co.y)
        # Keep inner landing canyon flat at z = -2.20m for grounded BUKIT-SAURUS feet; gently rise outer hills!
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
    fl_o = bpy.data.objects.new("IslaNublar_CanyonFloor", me_fl)
    canyon_col.objects.link(fl_o)

    # 360° Lush Jungle Mountain Ring surrounding the valley (no empty horizon!)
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

    # 2. Moving Plateau Parent (Isla Nublar Clearing atop Giant BUKIT-SAURUS!)
    plateau_parent = _new_empty("Plateau_Parent", plateau_col, loc=(0.0, 0.0, 0.0))
    bukit_saurus = _build_bukit_saurus_v4(plateau_col, plateau_parent)

    # Sculpted Organic Realistic Dirt/Pebble/Moss Clearing Disc (z = 0.00m flat center for crisp footprints & grounding!)
    bm_cl = bmesh.new()
    bmesh.ops.create_grid(bm_cl, x_segments=32, y_segments=32, size=2.65)
    uv_cl = bm_cl.loops.layers.uv.verify()
    for v in bm_cl.verts:
        nx = v.co.x / 2.55
        ny = v.co.y / 2.05
        nr = math.hypot(nx, ny)
        if nr > 1.0:
            v.co.x /= nr
            v.co.y /= nr
            nr = 1.0
        # Flat central performance clearing (nr < 0.72), gentle mossy rim lip tapering cleanly onto BUKIT-SAURUS shell!
        if nr < 0.72:
            v.co.z = 0.004 * math.sin(v.co.x * 4.0) * math.cos(v.co.y * 4.0)
        else:
            edge_u = (nr - 0.72) / 0.28
            v.co.z = 0.08 * math.sin(edge_u * math.pi * 0.75) - 0.14 * (edge_u ** 2.2)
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

    # 3. Iconic Brick-Built Official LEGO JURASSIC PARK Main Gate & Electric Paddock Fence!
    _build_lego_jurassic_park_gate(plateau_col, plateau_parent)

    # 4. Mossy Jungle Pedestal Rock for Glossy LEGO Apple + Scattered Natural Boulders
    rock_me = _build_cgi_rock_mesh("JungleBoulder")
    ped_x, ped_y = 0.64, -0.08
    ped_o = bpy.data.objects.new("PedestalRock", rock_me)
    ped_o.location = Vector((ped_x, ped_y, -0.02))
    ped_o.scale = Vector((0.88, 0.88, 0.68))
    plateau_col.objects.link(ped_o)
    ped_o.parent = plateau_parent
    apple_pedestal_world = (ped_x, ped_y, 0.155)

    for bi, (rx, ry, sc) in enumerate([(1.35, 0.85, 1.1), (-1.45, 0.55, 1.25), (1.75, -0.55, 0.95), (-1.65, -0.95, 1.05), (0.95, 1.25, 0.9)]):
        ro = bpy.data.objects.new(f"JungleRock_{bi}", rock_me)
        ro.location = Vector((rx, ry, -0.03))
        ro.rotation_euler = (0.0, 0.0, bi * 1.1)
        ro.scale = Vector((sc, sc, sc * 0.8))
        plateau_col.objects.link(ro)
        ro.parent = plateau_parent

    # 5. Lush Stylized 3D CGI Jurassic Park Tropical Palm Trees (10) & Ferns (34) + Official Dark-Green LEGO Plants (18)!
    palm_meshes = [_build_cgi_palm_tree_mesh(v) for v in (0, 1, 2)]
    tree_objs: list[bpy.types.Object] = []
    # Positioned carefully to frame the JURASSIC PARK Gate & clearing WITHOUT obstructing sign or camera sightlines!
    palm_specs = [
        (-2.28, 1.05, 0, 1.02, "HeroTreeL"),
        (2.22, 1.15, 2, 1.06, "HeroTreeR"),
        (-2.30, 0.15, 1, 0.96, "SidePalmW"),
        (2.30, 0.05, 0, 1.02, "SidePalmE"),
        (-2.20, 1.95, 2, 1.16, "GatePalmL"),
        (2.20, 1.90, 1, 1.14, "GatePalmR"),
        (-1.15, 2.65, 0, 1.22, "BackPalmL"),
        (1.25, 2.65, 2, 1.18, "BackPalmR"),
    ]
    for tx, ty, var, sc, tname in palm_specs:
        to = bpy.data.objects.new(tname, palm_meshes[var])
        to.location = Vector((tx, ty, -0.05))
        to.rotation_euler = (0.0, 0.0, var * 1.2 + tx * 0.4)
        to.scale = Vector((sc, sc, sc))
        plateau_col.objects.link(to)
        to.parent = plateau_parent
        tree_objs.append(to)

    tree_bird_perch_world = (-1.15, 0.88, 1.38)

    # 10 falling tropical leaf blades under HeroTreeL for S01 roar wind gust!
    mat_leaf_fall = get_jungle_foliage_mat("FallLeaf", (0.18, 0.44, 0.14))
    bm_flf = bmesh.new()
    bmesh.ops.create_uvsphere(bm_flf, u_segments=8, v_segments=6, radius=0.065)
    for v in bm_flf.verts:
        v.co.x *= 1.65
        v.co.y *= 0.65
        v.co.z *= 0.12
    me_flf = bpy.data.meshes.new("FallingTropicalLeaf")
    bm_flf.to_mesh(me_flf)
    bm_flf.free()
    _smooth_mesh(me_flf)
    me_flf.materials.append(mat_leaf_fall)
    falling_leaves = []
    for li in range(10):
        ang = li * (2.0 * math.pi / 10.0)
        lo = bpy.data.objects.new(f"HeroTreeL_FallingLeaf_{li}", me_flf)
        lo.location = Vector((-1.32 + 0.42 * math.cos(ang), 0.92 + 0.36 * math.sin(ang), 1.65 + (li % 3) * 0.15))
        plateau_col.objects.link(lo)
        lo.parent = plateau_parent
        falling_leaves.append(lo)

    # 34 Lush Stylized CGI Jungle Ferns ringing the clearing!
    fern_meshes = [_build_cgi_fern_mesh(0), _build_cgi_fern_mesh(1)]
    fern_count = 0
    for _ in range(120):
        if fern_count >= 34:
            break
        fx, fy = rng.uniform(-2.15, 2.15), rng.uniform(-1.55, 1.75)
        if math.hypot(fx / 2.30, fy / 1.80) > 0.94:
            continue
        # Keep main performance stage lane & central foreground camera corridor completely clear!
        if -1.15 <= fx <= 1.25 and -1.65 <= fy <= 0.65:
            continue
        fo = bpy.data.objects.new(f"JungleFern_{fern_count}", fern_meshes[fern_count % 2])
        fo.location = Vector((fx, fy, -0.02))
        fo.rotation_euler = (0.0, 0.0, rng.uniform(0, 6.28))
        fsc = rng.uniform(0.75, 1.28)
        fo.scale = Vector((fsc, fsc, fsc))
        plateau_col.objects.link(fo)
        fo.parent = plateau_parent
        fern_count += 1

    # 18 Official Dark-Green Molded LEGO Botanical Plant Pieces with Studs scattered on dirt clearing (12:26 signature detail!)
    lego_plant_me = _build_lego_botanical_plant_mesh()
    for pi in range(18):
        ang = pi * (2.0 * math.pi / 18.0) + rng.uniform(-0.15, 0.15)
        rad_x = rng.uniform(0.95, 1.95)
        rad_y = rng.uniform(0.72, 1.42)
        px, py = rad_x * math.cos(ang), rad_y * math.sin(ang)
        if -0.80 <= px <= 0.95 and -0.95 <= py <= 0.35:
            continue
        lpo = bpy.data.objects.new(f"OfficialLegoPlant_{pi}", lego_plant_me)
        lpo.location = Vector((px, py, 0.0))
        lpo.rotation_euler = (0.0, 0.0, rng.uniform(0, 6.28))
        sc = rng.uniform(0.95, 1.35)
        lpo.scale = Vector((sc, sc, sc))
        plateau_col.objects.link(lpo)
        lpo.parent = plateau_parent

    # 6. Soft Stylized CGI Cumulus Clouds floating in warm Isla Nublar sky!
    bm_cld = bmesh.new()
    for px, py, pz, r in [(0, 0, 0.2, 0.45), (-0.38, 0.04, 0.14, 0.32), (0.40, -0.02, 0.15, 0.34), (-0.16, 0.02, 0.36, 0.30), (0.18, -0.02, 0.32, 0.28)]:
        bmesh.ops.create_uvsphere(bm_cld, u_segments=14, v_segments=10, radius=r, matrix=Matrix.Translation((px, py, pz)))
    me_cld = bpy.data.meshes.new("CGISoftCloud")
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
        "stream_ripples": [],
        "clouds": clouds,
        "apple_pedestal_world": apple_pedestal_world,
        "tree_bird_perch_world": tree_bird_perch_world,
        "frog_spot_world": (0.86, 0.34, 0.01),
    }
