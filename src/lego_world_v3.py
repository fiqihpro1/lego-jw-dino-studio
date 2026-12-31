"""V3 Micro-Brick Realistic World: Sculpted Organic LEGO Trees, Fluffy Cumulus Clouds, Soft Canyon & BUKIT-SAURUS."""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

from src.config import P, PLATE_H
from src.lego_bricks import grid_to_world, place_brick
from src.lego_sculpt import link_sculpt_object, sculpt_part_from_sdf, sdf_capsule, sdf_ellipsoid, smin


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


def _build_micro_tree_mesh(variant: int = 0) -> bpy.types.Mesh:
    """Sculpt a lush, organic, realistic LEGO tree from hundreds of small micro-bricks & studs!"""
    lean_x = 0.08 if variant == 0 else (-0.07 if variant == 1 else 0.04)
    canopy_h = 1.48 if variant == 0 else (1.35 if variant == 1 else 1.62)

    def eval_tree(x: float, y: float, z: float) -> str | None:
        # 1. Curved organic trunk with flared roots (bark_brown / warm_walnut)
        d_trunk = sdf_capsule((x, y, z), (0.0, 0.0, 0.0), (lean_x, 0.03, canopy_h * 0.72), 0.145, 0.095)
        # Flared roots at base
        for r_ang in (0.3, 1.9, 3.5, 5.1):
            rx, ry = 0.22 * math.cos(r_ang), 0.22 * math.sin(r_ang)
            d_root = sdf_capsule((x, y, z), (0.0, 0.0, 0.16), (rx, ry, 0.0), 0.075, 0.045)
            d_trunk = smin(d_trunk, d_root, 0.05)
        # Side branch for birds on variant 0
        if variant == 0:
            d_br = sdf_capsule((x, y, z), (lean_x * 0.7, 0.0, canopy_h * 0.56), (0.42, -0.08, canopy_h * 0.62), 0.055, 0.036)
            d_trunk = smin(d_trunk, d_br, 0.04)

        # 2. Lush layered organic foliage crown made of 6 blended leaf puffs -> sculpted in micro-bricks!
        puffs = [
            (lean_x, 0.0, canopy_h, 0.44, 0.44, 0.30),
            (lean_x - 0.30, -0.18, canopy_h - 0.16, 0.34, 0.32, 0.24),
            (lean_x + 0.32, -0.14, canopy_h - 0.14, 0.36, 0.32, 0.24),
            (lean_x - 0.16, 0.28, canopy_h - 0.12, 0.34, 0.34, 0.25),
            (lean_x + 0.22, 0.26, canopy_h - 0.16, 0.34, 0.32, 0.23),
            (lean_x + 0.04, -0.05, canopy_h + 0.22, 0.32, 0.32, 0.22),
        ]
        d_leaf = 9.9
        for px, py, pz, rx, ry, rz in puffs:
            d_leaf = smin(d_leaf, sdf_ellipsoid((x, y, z), (px, py, pz), (rx, ry, rz)), 0.08)

        if d_leaf <= 0.0:
            # Gentle dappled storybook foliage palette (darker moss underneath, soft meadow/olive on sunny top)
            h_norm = (z - (canopy_h - 0.36)) / 0.72
            n_hash = math.sin(x * 19.0 + y * 13.0 + z * 11.0)
            if h_norm < 0.30:
                return "moss_green"
            if h_norm > 0.72 and n_hash > -0.1:
                return "olive_soft"
            return "meadow_green" if n_hash > 0.15 else "fern_green"

        if d_trunk <= 0.0:
            return "bark_brown" if (int(z * 14 + x * 9) % 3 == 0) else "warm_walnut"
        return None

    me, _ = sculpt_part_from_sdf(
        f"MicroTree_V{variant}",
        (-0.74, -0.68, 0.0),
        (0.78, 0.68, canopy_h + 0.50),
        eval_tree,
        pitch=0.044,
        plate_h=0.032,
        add_studs=True,
        max_run=3,
    )
    return me


def _build_micro_cloud_mesh(variant: int = 0) -> bpy.types.Mesh:
    """Sculpt a soft, puffy, realistic cumulus cloud entirely out of tiny white LEGO micro-bricks!"""
    puffs = (
        [
            (0.0, 0.0, 0.18, 0.42, 0.26, 0.22),
            (-0.32, 0.02, 0.13, 0.28, 0.22, 0.16),
            (0.34, -0.02, 0.14, 0.30, 0.22, 0.17),
            (-0.14, 0.04, 0.30, 0.26, 0.20, 0.18),
            (0.16, -0.03, 0.28, 0.24, 0.20, 0.16),
        ]
        if variant == 0
        else [
            (0.0, 0.0, 0.16, 0.38, 0.24, 0.18),
            (-0.28, 0.0, 0.12, 0.24, 0.20, 0.14),
            (0.28, 0.02, 0.13, 0.26, 0.20, 0.15),
            (0.02, 0.0, 0.27, 0.25, 0.19, 0.16),
        ]
    )

    def eval_cloud(x: float, y: float, z: float) -> str | None:
        if z < 0.02:
            return None  # Flat cloud base like real cumulus!
        d = 9.9
        for px, py, pz, rx, ry, rz in puffs:
            d = smin(d, sdf_ellipsoid((x, y, z), (px, py, pz), (rx, ry, rz)), 0.07)
        return "cloud_cream" if d <= 0.0 else None

    me, _ = sculpt_part_from_sdf(
        f"MicroCloud_V{variant}",
        (-0.68, -0.34, 0.0),
        (0.68, 0.34, 0.52),
        eval_cloud,
        pitch=0.042,
        plate_h=0.030,
        add_studs=True,
        max_run=3,
    )
    return me


def _build_micro_bush_mesh() -> bpy.types.Mesh:
    """Sculpt a round organic fern bush from tiny LEGO micro-bricks."""
    def eval_bush(x: float, y: float, z: float) -> str | None:
        if z < 0.0:
            return None
        d = smin(
            sdf_ellipsoid((x, y, z), (0.0, 0.0, 0.09), (0.20, 0.18, 0.13)),
            sdf_ellipsoid((x, y, z), (0.12, 0.06, 0.07), (0.13, 0.12, 0.10)),
            0.05,
        )
        d = smin(d, sdf_ellipsoid((x, y, z), (-0.11, -0.05, 0.07), (0.13, 0.12, 0.09)), 0.05)
        if d <= 0.0:
            return "olive_soft" if z > 0.14 else ("meadow_green" if (int((x + y) * 30) % 2 == 0) else "fern_green")
        return None

    me, _ = sculpt_part_from_sdf("MicroBush", (-0.28, -0.24, 0.0), (0.28, 0.24, 0.24), eval_bush, pitch=0.030, plate_h=0.022, add_studs=True)
    return me


def _build_micro_rock_mesh() -> bpy.types.Mesh:
    """Sculpt a natural weathered LEGO boulder from small bricks."""
    def eval_rock(x: float, y: float, z: float) -> str | None:
        if z < 0.0:
            return None
        d = smin(
            sdf_ellipsoid((x, y, z), (0.0, 0.0, 0.08), (0.18, 0.16, 0.13)),
            sdf_ellipsoid((x, y, z), (0.09, -0.06, 0.05), (0.12, 0.11, 0.09)),
            0.04,
        )
        if d <= 0.0:
            return "stone_warm" if z > 0.09 else "slate_soft"
        return None

    me, _ = sculpt_part_from_sdf("MicroRock", (-0.24, -0.22, 0.0), (0.24, 0.22, 0.24), eval_rock, pitch=0.032, plate_h=0.022, add_studs=True)
    return me


def _build_bukit_saurus_v3(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build V3 Micro-Brick Sculpted BUKIT-SAURUS (deep organic tortoise-dino belly, chunky grounded legs & big head)."""
    shell_root = _new_empty("BukitSaurus_Shell", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)

    # 1. Deep rounded giant tortoise-dino body/shell beneath the forest hill (gp = -46..-1 -> ~1.45m chunky hull!)
    hull_tiers = [
        (-5, 28, 22, "fern_green"),
        (-11, 27, 21, "moss_green"),
        (-17, 26, 20, "sage_green"),
        (-23, 24, 18, "moss_green"),
        (-29, 22, 16, "fern_green"),
        (-35, 19, 14, "sage_green"),
        (-41, 16, 12, "warm_cream"),
    ]
    for gp_h, rx, ry, cname in hull_tiers:
        for sign_y in (-1, 1):
            for seg_x in range(-rx + 4, rx, 8):
                place_brick(col, "brick", cname, gx=seg_x, gy=sign_y * ry, gp=gp_h, sx=4, sy=2, plates=6, studs=True, scale=(2.15, 2.2, 1.05), parent=shell_root, name=f"ShellWallNS_{gp_h}_{sign_y}_{seg_x}")
        for sign_x in (-1, 1):
            for seg_y in range(-ry + 4, ry, 8):
                place_brick(col, "brick", cname, gx=sign_x * rx, gy=seg_y, gp=gp_h, sx=2, sy=4, plates=6, studs=True, scale=(2.2, 2.15, 1.05), parent=shell_root, name=f"ShellWallEW_{gp_h}_{sign_x}_{seg_y}")

    for bx in (-9, 0, 9):
        for by in (-6, 6):
            place_brick(col, "brick", "warm_cream", gx=bx, gy=by, gp=-45, sx=4, sy=4, plates=3, studs=True, scale=(2.6, 2.6, 1.65), parent=shell_root, name=f"ShellBelly_{bx}_{by}")

    for i in range(18):
        ang = i * (2.0 * math.pi / 18.0)
        place_brick(col, "slope45", "warm_cream" if i % 2 == 0 else "olive_soft", gx=29.5 * math.cos(ang), gy=23.5 * math.sin(ang), gp=-5, sx=2, sy=2, plates=3, studs=True, rot_z_deg=math.degrees(ang) - 90.0, scale=(1.7, 1.7, 2.1), parent=shell_root, name=f"ShellSpike_{i}")

    # 2. Four Chunky Stocky Dinosaur Pillar Legs (feet plant flush at z=-2.21m on canyon floor when plateau.z=+1.85m!)
    legs = []
    for lname, lgx, lgy in (("FL", -17, -13), ("FR", 17, -13), ("BL", -17, 13), ("BR", 17, 13)):
        leg_piv = _new_empty(f"BukitLeg_{lname}", col, loc=grid_to_world(lgx, lgy, -14), parent=plateau_parent)
        for seg in range(12):
            cname = "moss_green" if seg % 2 == 0 else "fern_green"
            # Taper gracefully from broad muscular thigh (2.85x) to sturdy ankle (2.35x)
            w_sc = 2.85 - (seg * 0.04)
            place_brick(col, "brick", cname, gx=0, gy=0, gp=-(seg + 1) * 9, sx=4, sy=4, plates=6, studs=True, scale=(w_sc, w_sc, 1.5), parent=leg_piv, name=f"BukitLeg_{lname}_Seg{seg}")
        place_brick(col, "brick", "bark_brown", gx=0, gy=0, gp=-113, sx=4, sy=4, plates=3, studs=True, scale=(2.85, 2.85, 1.6), parent=leg_piv, name=f"BukitFoot_{lname}")
        for ci, cx_off in enumerate((-3.4, 0.0, 3.4)):
            place_brick(col, "cheese", "soft_ivory", gx=cx_off, gy=-5.6, gp=-113, sx=1, sy=1, plates=2, studs=False, rot_z_deg=180.0, scale=(2.0, 3.8, 2.4), parent=leg_piv, name=f"BukitClaw_{lname}_{ci}")
        legs.append(leg_piv)

    # 3. Sculpted Micro-Brick Friendly Giant Ankylosaurus Head + Yawning Lower Jaw (bold 1.25x hero scale!)
    neck_piv = _new_empty("BukitSaurus_Neck", col, loc=grid_to_world(16, -15, -18), parent=plateau_parent)
    for n_i in range(3):
        place_brick(col, "brick", "sage_green" if n_i % 2 == 0 else "moss_green", gx=n_i * 3.2, gy=-n_i * 4.0, gp=n_i * 2.0, sx=4, sy=4, plates=6, studs=True, scale=(1.95, 1.95, 1.55), parent=neck_piv, name=f"BukitNeck_{n_i}")

    head_piv = _new_empty("BukitSaurus_Head", col, loc=grid_to_world(9, -12, 4), parent=neck_piv)
    head_piv.scale = Vector((1.25, 1.25, 1.25))

    def eval_bukit_head(x: float, y: float, z: float) -> str | None:
        # Rounded friendly giant dino skull extending along +X
        d_cr = sdf_ellipsoid((x, y, z), (0.20, 0.0, 0.22), (0.58, 0.52, 0.36))
        d_sn = sdf_ellipsoid((x, y, z), (0.72, 0.0, 0.14), (0.48, 0.42, 0.26))
        d = smin(d_cr, d_sn, 0.14)
        # Cute rounded cheek horns
        for sy in (-1.0, 1.0):
            dh = sdf_capsule((x, y, z), (-0.18, sy * 0.44, 0.26), (-0.36, sy * 0.62, 0.36), 0.12, 0.05)
            if dh <= 0.0:
                return "warm_cream"
        if d <= 0.0 and z >= -0.02:
            # Cute dark nostrils on front of rounded snout
            if x > 1.08 and abs(z - 0.18) < 0.07 and 0.09 < abs(y) < 0.24:
                return "soft_charcoal"
            # Gentle sleepy eyes on sides-front
            if 0.36 < x < 0.64 and abs(y) > 0.38 and 0.16 < z < 0.38:
                if z > 0.30:
                    return "moss_green"  # sleepy upper eyelid!
                if 0.44 < x < 0.56 and 0.20 < z < 0.29:
                    return "soft_charcoal"
                return "soft_ivory"
            return "moss_green" if z > 0.38 else "sage_green"
        return None

    bh_me, _ = sculpt_part_from_sdf("BukitHead_MicroSculpt", (-0.45, -0.72, -0.05), (1.26, 0.72, 0.62), eval_bukit_head, pitch=0.055, plate_h=0.042, add_studs=True)
    link_sculpt_object("BukitHead_Sculpt", bh_me, col, parent=head_piv)

    # Hinged lower jaw for giant yawn & sneeze!
    jaw_piv = _new_empty("BukitSaurus_Jaw", col, loc=(0.15, 0.0, -0.02), parent=head_piv)

    def eval_bukit_jaw(x: float, y: float, z: float) -> str | None:
        d = sdf_ellipsoid((x, y, z), (0.42, 0.0, -0.08), (0.56, 0.38, 0.14))
        if d <= 0.0:
            if z > -0.03 and abs(y) < 0.24 and x < 0.78:
                return "peach_pink"
            return "warm_cream"
        return None

    bj_me, _ = sculpt_part_from_sdf("BukitJaw_MicroSculpt", (-0.18, -0.42, -0.26), (1.02, 0.42, 0.06), eval_bukit_jaw, pitch=0.055, plate_h=0.042, add_studs=True)
    link_sculpt_object("BukitJaw_Sculpt", bj_me, col, parent=jaw_piv)

    # 4. Armored Brick Club Tail
    tail_piv = _new_empty("BukitSaurus_Tail", col, loc=grid_to_world(-26, 4, -8), parent=plateau_parent)
    for t_i in range(4):
        place_brick(col, "brick", "moss_green" if t_i % 2 == 0 else "sage_green", gx=-t_i * 5.0, gy=t_i * 1.2, gp=t_i * 0.8, sx=4, sy=4, plates=3, studs=True, scale=(1.5 - t_i * 0.1, (1.5 - t_i * 0.1) * 0.78, 1.7), parent=tail_piv, name=f"BukitTailSeg_{t_i}")
    place_brick(col, "brick", "warm_cream", gx=-22.0, gy=5.5, gp=1.5, sx=4, sy=4, plates=6, studs=True, scale=(2.0, 2.0, 1.6), parent=tail_piv, name="BukitTailClub")

    return {
        "root": plateau_parent,
        "shell_root": shell_root,
        "neck": neck_piv,
        "head": head_piv,
        "jaw": jaw_piv,
        "legs": legs,
        "tail": tail_piv,
    }


def build_world_v3() -> dict:
    """Build the V3 Micro-Brick Realistic & Soft Kid-Friendly 360-degree LEGO World."""
    rng = random.Random(42)
    canyon_col = _new_collection("Canyon_Static")
    plateau_col = _new_collection("BukitSaurus_Plateau")
    clouds_col = _new_collection("LEGO_Clouds")

    # 1. Soft Warm 360-degree LEGO Canyon Floor, Cliffs & Gentle Volcano
    floor_gp = -75
    floor_cols = ["soft_sand", "warm_cream", "warm_walnut", "stone_warm", "slate_soft"]
    for ix in range(-11, 12):
        for iy in range(-11, 12):
            wx, wy = ix * 1.44, iy * 1.44
            dist = math.hypot(wx, wy)
            extra_p = 0 if dist < 4.0 else (3 if dist < 7.5 else 6)
            cname = "soft_sand" if dist < 4.5 else floor_cols[(abs(ix * 7 + iy * 13)) % len(floor_cols)]
            place_brick(canyon_col, "brick", cname, gx=wx / P, gy=wy / P, gp=floor_gp + extra_p, sx=6, sy=6, plates=3, studs=True, scale=(3.0, 3.0, 2.0), name=f"CanyonFloor_{ix}_{iy}")

    # 360-degree gentle terraced LEGO canyon walls
    num_cliffs = 48
    for i in range(num_cliffs):
        ang = (i / num_cliffs) * 2.0 * math.pi
        rad = 12.0 + 1.2 * math.sin(i * 1.4)
        rot_z = math.degrees(ang) + 90.0
        tiers = 3 + ((i // 2) % 3)
        for t in range(tiers):
            r_t = rad + t * 0.85
            tx, ty = r_t * math.cos(ang), r_t * math.sin(ang)
            gp_t = floor_gp + 6 + t * 22
            is_top = t == tiers - 1
            cname = rng.choice(["sage_green", "meadow_green", "olive_soft"]) if is_top else rng.choice(["warm_walnut", "soft_sand", "stone_warm", "terracotta"])
            place_brick(canyon_col, "brick", cname, gx=tx / P, gy=ty / P, gp=gp_t, sx=6, sy=2, plates=6, studs=True, rot_z_deg=rot_z, scale=(5.2, 4.8, 3.8), name=f"Cliff_{i}_T{t}")

    # Gentle Volcano backdrop (soft slate + warm amber/gold lava studs)
    vx, vy = 7.8, 12.0
    cur_gp = floor_gp + 10
    for idx, (sx, sy, sc, cname) in enumerate([
        (6, 6, 4.8, "slate_soft"), (6, 6, 4.1, "stone_warm"), (6, 6, 3.4, "slate_soft"),
        (4, 4, 3.8, "stone_warm"), (4, 4, 3.0, "slate_soft"), (4, 4, 2.2, "stone_warm"),
    ]):
        place_brick(canyon_col, "brick", cname, gx=vx / P, gy=vy / P, gp=cur_gp, sx=sx, sy=sy, plates=6, studs=True, rot_z_deg=(idx % 2) * 45.0, scale=(sc, sc, 3.6), name=f"VolcanoLayer_{idx}")
        cur_gp += 21
    for k in range(10):
        a = k * (2.0 * math.pi / 10.0)
        r = 0.25 + (k % 3) * 0.22
        place_brick(canyon_col, "cone" if k % 2 == 0 else "round", "trans_amber" if k % 2 == 0 else "trans_gold", gx=(vx + r * math.cos(a)) / P, gy=(vy + r * math.sin(a)) / P, gp=cur_gp + (k % 3) * 3, sx=1, sy=1, plates=3, studs=True, scale=(3.0, 3.0, 3.2), name=f"VolcanoCraterFire_{k}")

    # 2. Moving Plateau Parent + Micro-Brick BUKIT-SAURUS
    plateau_parent = _new_empty("Plateau_Parent", plateau_col, loc=(0.0, 0.0, 0.0))
    bukit_saurus = _build_bukit_saurus_v3(plateau_col, plateau_parent)

    # 3. Soft Storybook Meadow Surface Plates + Translucent Aqua Stream
    stream_ripples: list[bpy.types.Object] = []
    for gx in range(-26, 27, 4):
        for gy in range(-20, 21, 4):
            norm_r = math.hypot(gx / 28.0, gy / 22.0)
            if norm_r > 1.05:
                continue
            in_stream = (10 <= gx <= 22) and (6 <= gy <= 14)
            in_path = (-12 <= gx <= 16) and (-6 <= gy <= 2)
            if in_stream:
                place_brick(plateau_col, "brick", "powder_blue", gx=gx, gy=gy, gp=-2, sx=4, sy=4, plates=1, studs=True, parent=plateau_parent, name=f"StreamBed_{gx}_{gy}")
                place_brick(plateau_col, "tile", "trans_aqua", gx=gx, gy=gy, gp=-1, sx=4, sy=4, plates=1, studs=False, parent=plateau_parent, name=f"WaterTile_{gx}_{gy}")
                for rx, ry in ((-1, -1), (1, 1)):
                    rip = place_brick(plateau_col, "round", "trans_clear" if (gx + rx) % 2 == 0 else "soft_ivory", gx=gx + rx, gy=gy + ry, gp=0, sx=1, sy=1, plates=1, studs=True, parent=plateau_parent, name=f"WaterRipple_{gx}_{gy}_{rx}")
                    stream_ripples.append(rip)
            else:
                if in_path or (abs(gx) <= 14 and abs(gy) <= 6):
                    gp_top = -1
                    cname = "soft_sand" if (in_path and abs(gy + 2) <= 2 and (gx % 8 != 0)) else ("meadow_green" if (gx + gy) % 8 == 0 else "sage_green")
                else:
                    step = 0 if norm_r < 0.72 else (1 if gy > 4 else 0)
                    gp_top = -1 + step
                    cname = rng.choice(["sage_green", "meadow_green", "fern_green", "olive_soft"])
                place_brick(plateau_col, "brick", cname, gx=gx, gy=gy, gp=gp_top, sx=4, sy=4, plates=1, studs=True, parent=plateau_parent, name=f"MeadowPlate_{gx}_{gy}")

    # 4. Sculpted Micro-Brick Rocks & Apple Pedestal
    rock_me = _build_micro_rock_mesh()
    for bi, (bgx, bgy) in enumerate([(8, 6), (8, 12), (12, 4), (18, 4), (24, 10), (16, 16)]):
        link_sculpt_object(f"StreamRock_{bi}", rock_me, plateau_col, loc=grid_to_world(bgx, bgy, 0), rot_deg=(0, 0, bi * 58), parent=plateau_parent, scale=(1.1, 1.1, 1.0))

    ped_gx, ped_gy = 8.0, -1.0
    link_sculpt_object("PedestalRock", rock_me, plateau_col, loc=grid_to_world(ped_gx, ped_gy, 0), rot_deg=(0, 0, 22), parent=plateau_parent, scale=(1.15, 1.15, 0.82))
    apple_pedestal_world = (ped_gx * P, ped_gy * P, 0.195)

    # 5. Seven Lush Organic Micro-Brick Sculpted LEGO Trees (instanced from 3 sculpted variants!)
    tree_meshes = [_build_micro_tree_mesh(v) for v in (0, 1, 2)]
    tree_objs: list[bpy.types.Object] = []
    tree_specs = [
        (-15, 7, 0, 0, 1.15, "HeroTreeL"),
        (19, 15, 1, 2, 1.18, "HeroTreeR"),
        (-6, 15, 1, 1, 1.05, "BackTreeL"),
        (6, 16, 1, 2, 1.12, "BackTreeR"),
        (-22, -4, 0, 1, 0.98, "SideTreeW"),
        (23, -3, 0, 0, 1.05, "SideTreeE"),
        (-17, -14, 0, 1, 0.90, "ForeTreeSW"),
    ]
    for tgx, tgy, tgp, var, sc, tname in tree_specs:
        t_obj = link_sculpt_object(tname, tree_meshes[var], plateau_col, loc=grid_to_world(tgx, tgy, tgp), rot_deg=(0, 0, var * 37), parent=plateau_parent, scale=(sc, sc, sc))
        tree_objs.append(t_obj)

    tree_bird_perch_world = (-15 * P + 0.42, 7 * P - 0.08, 1.06)

    # 10 detachable soft leaf plates under HeroTreeL for S01 shake!
    falling_leaves = []
    for li in range(10):
        ang = li * (2.0 * math.pi / 10.0)
        lf = place_brick(plateau_col, "wedge_l" if li % 2 == 0 else "brick", rng.choice(["meadow_green", "olive_soft", "sage_green"]), gx=-15 + math.cos(ang) * 4.5, gy=7 + math.sin(ang) * 4.5, gp=42 + (li % 3) * 2, sx=2, sy=2, plates=1, studs=True, rot_z_deg=li * 36, scale=(0.65, 0.65, 0.65), parent=plateau_parent, name=f"HeroTreeL_FallingLeaf_{li}")
        falling_leaves.append(lf)

    # 6. Soft Storybook Grass, Pastel Flowers, Organic Micro-Brick Bushes & Cute Mushrooms
    bush_me = _build_micro_bush_mesh()
    for bi, (bgx, bgy) in enumerate([(13, -6), (15, -5), (-12, -9), (-14, 1), (-11, 11), (2, 12), (16, -9), (-19, 3), (-6, -12), (6, -12)]):
        link_sculpt_object(f"MicroBush_{bi}", bush_me, plateau_col, loc=grid_to_world(bgx, bgy, 0), rot_deg=(0, 0, bi * 42), parent=plateau_parent, scale=(1.1, 1.1, 1.1))

    def _is_clear_lane(gx_f: float, gy_f: float) -> bool:
        if -9.5 <= gx_f <= 14.5 and -6.5 <= gy_f <= 3.5:
            return True
        if 9.0 <= gx_f <= 23.0 and 5.0 <= gy_f <= 15.0:
            return True
        return False

    grass_count = 0
    for _ in range(180):
        if grass_count >= 90:
            break
        gx_f, gy_f = rng.uniform(-23.0, 23.0), rng.uniform(-17.0, 17.0)
        if math.hypot(gx_f / 25.0, gy_f / 19.0) > 0.95 or _is_clear_lane(gx_f, gy_f):
            continue
        place_brick(plateau_col, "grass", rng.choice(["sage_green", "meadow_green", "fern_green", "olive_soft"]), gx=round(gx_f), gy=round(gy_f), gp=0, plates=rng.choice([3, 4]), rot_z_deg=rng.uniform(0, 360), scale=(0.82, 0.82, 0.85), parent=plateau_parent, name=f"LegoGrass_{grass_count}")
        grass_count += 1

    flower_cols = ["butter_yellow", "coral_red", "peach_pink", "lavender", "powder_blue", "soft_ivory", "soft_orange"]
    flower_count = 0
    for _ in range(140):
        if flower_count >= 56:
            break
        gx_f, gy_f = rng.uniform(-22.0, 22.0), rng.uniform(-16.0, 16.0)
        if math.hypot(gx_f / 24.0, gy_f / 18.0) > 0.93 or _is_clear_lane(gx_f, gy_f):
            continue
        rx, ry = round(gx_f), round(gy_f)
        place_brick(plateau_col, "round", "fern_green", gx=rx, gy=ry, gp=0, sx=1, sy=1, plates=1, studs=True, scale=(0.75, 0.75, 0.85), parent=plateau_parent, name=f"FlowerStem_{flower_count}")
        place_brick(plateau_col, "flower", flower_cols[flower_count % len(flower_cols)], gx=rx, gy=ry, gp=1, sx=1, sy=1, plates=1, studs=True, rot_z_deg=rng.uniform(0, 72), scale=(0.85, 0.85, 0.85), parent=plateau_parent, name=f"LegoFlower_{flower_count}")
        flower_count += 1

    for mi, (mgx, mgy) in enumerate([(-11, 4), (-13, 6), (13, -3), (11, 3), (-8, -9), (17, -6), (-18, -1), (4, 10)]):
        place_brick(plateau_col, "round", "soft_ivory", gx=mgx, gy=mgy, gp=0, sx=1, sy=1, plates=2, studs=True, scale=(0.78, 0.78, 0.85), parent=plateau_parent, name=f"MushStalk_{mi}")
        place_brick(plateau_col, "dome", "coral_red" if mi % 2 == 0 else "soft_orange", gx=mgx, gy=mgy, gp=2, sx=2, sy=2, plates=2, studs=True, scale=(0.82, 0.82, 0.85), parent=plateau_parent, name=f"MushCap_{mi}")
        place_brick(plateau_col, "round", "soft_ivory", gx=mgx, gy=mgy, gp=4, sx=1, sy=1, plates=1, studs=False, scale=(0.50, 0.50, 0.50), parent=plateau_parent, name=f"MushSpot_{mi}")

    # 7. Fourteen Fluffy Realistic Micro-Brick Cumulus Clouds!
    cloud_meshes = [_build_micro_cloud_mesh(0), _build_micro_cloud_mesh(1)]
    cloud_specs = [
        (-5.5, 9.5, 5.2, 2.0), (0.5, 11.0, 5.8, 2.4), (6.2, 9.0, 5.4, 2.0),
        (-10.5, 6.5, 6.2, 2.5), (10.8, 5.5, 6.4, 2.3), (-3.0, 14.5, 7.6, 2.8),
        (4.5, 15.0, 8.2, 2.7), (-9.0, 13.0, 7.8, 2.6), (12.0, 12.0, 7.4, 2.5),
        (-1.2, 5.5, 6.8, 1.8), (2.8, 4.5, 7.2, 1.7), (-7.0, -3.5, 7.5, 2.3),
        (7.5, -4.0, 7.8, 2.2), (0.0, -8.0, 8.4, 2.5),
    ]
    clouds = [
        link_sculpt_object(f"Cloud_{idx}", cloud_meshes[idx % 2], clouds_col, loc=(cx, cy, cz), rot_deg=(0, 0, (idx * 25) % 40 - 20), scale=(sc, sc, sc))
        for idx, (cx, cy, cz, sc) in enumerate(cloud_specs)
    ]

    return {
        "canyon_col": canyon_col,
        "plateau_col": plateau_col,
        "clouds_col": clouds_col,
        "plateau_parent": plateau_parent,
        "bukit_saurus": bukit_saurus,
        "trees": tree_objs,
        "falling_leaves": falling_leaves,
        "stream_ripples": stream_ripples,
        "clouds": clouds,
        "apple_pedestal_world": apple_pedestal_world,
        "tree_bird_perch_world": tree_bird_perch_world,
        "frog_spot_world": grid_to_world(12.0, 4.0, 2.0),
    }
