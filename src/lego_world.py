"""100% Brick-Built 360-degree LEGO Canyon, Volcano, BUKIT-SAURUS, Trees, Flora, Stream & Clouds."""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

from src.config import P, PLATE_H
from src.lego_bricks import grid_to_world, place_brick


def _new_collection(name: str, parent_col: bpy.types.Collection | None = None) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    if parent_col is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent_col.children.link(col)
    return col


def _new_empty(
    name: str,
    col: bpy.types.Collection,
    loc: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "PLAIN_AXES"
    emp.empty_display_size = 0.25
    emp.location = Vector(loc)
    emp.rotation_mode = "XYZ"
    col.objects.link(emp)
    if parent is not None:
        emp.parent = parent
    return emp


def _build_canyon_and_volcano(canyon_col: bpy.types.Collection) -> None:
    """Build 360-degree static brick canyon floor, terraced cliff ring, and glowing lava volcano."""
    rng = random.Random(101)

    # 1. Stepped canyon floor at z = -2.4m (gp = -75 plates) covering [-16m, +16m]
    floor_gp = -75
    floor_colors = ["dark_tan", "tan", "reddish_brown", "dark_bluish_gray", "light_bluish_gray"]
    # Use 6x6 bricks at scale (3,3,2) for outer floor tiles so full 360° floor has real studs & low object count
    for ix in range(-11, 12):
        for iy in range(-11, 12):
            wx = ix * 1.44  # 18 studs per macro tile
            wy = iy * 1.44
            dist = math.hypot(wx, wy)
            # Slight stepping upward outside central pocket where BUKIT-SAURUS rests
            extra_p = 0 if dist < 4.0 else (3 if dist < 7.5 else 6)
            cname = "dark_tan" if dist < 4.5 else floor_colors[(abs(ix * 7 + iy * 13)) % len(floor_colors)]
            obj = place_brick(
                canyon_col,
                "brick",
                cname,
                gx=wx / P,
                gy=wy / P,
                gp=floor_gp + extra_p,
                sx=6,
                sy=6,
                plates=3,
                studs=True,
                scale=(3.0, 3.0, 2.0),
                name=f"CanyonFloor_{ix}_{iy}",
            )
            _ = obj

    # 2. Inner canyon pocket detail boulders & brick tufts (visible when BUKIT-SAURUS lifts in S08!)
    for i in range(42):
        ang = (i / 42.0) * 2.0 * math.pi + rng.uniform(-0.08, 0.08)
        rad = rng.uniform(3.2, 8.8)
        gx = (rad * math.cos(ang)) / P
        gy = (rad * math.sin(ang)) / P
        gp = floor_gp + (6 if rad < 7.5 else 10)
        cname = rng.choice(["dark_bluish_gray", "light_bluish_gray", "reddish_brown", "dark_tan"])
        place_brick(
            canyon_col,
            rng.choice(["slope45", "brick"]),
            cname,
            gx=gx,
            gy=gy,
            gp=gp,
            sx=4,
            sy=4,
            plates=6,
            studs=True,
            rot_z_deg=rng.choice([0, 90, 180, 270]),
            scale=(1.5, 1.5, 1.5),
            name=f"CanyonBoulder_{i}",
        )
        # Tiny canyon shrubs
        if i % 3 == 0:
            place_brick(
                canyon_col,
                "grass",
                rng.choice(["olive_green", "dark_green", "bright_green"]),
                gx=gx + 3.0,
                gy=gy + 2.0,
                gp=gp,
                plates=4,
                scale=(2.2, 2.2, 2.2),
                name=f"CanyonGrass_{i}",
            )

    # 3. 360-degree stepped LEGO canyon cliff ring enclosing radius 10.5m..16.5m (continuous overlapping slabs!)
    num_cliffs = 48
    for i in range(num_cliffs):
        ang = (i / num_cliffs) * 2.0 * math.pi
        rad = 12.0 + 1.2 * math.sin(i * 1.4)
        rot_z = math.degrees(ang) + 90.0
        tiers = 3 + ((i // 2) % 3)
        for t in range(tiers):
            r_t = rad + t * 0.85
            tx = r_t * math.cos(ang)
            ty = r_t * math.sin(ang)
            gp_t = floor_gp + 6 + t * 22
            is_top = t == tiers - 1
            cname = (
                rng.choice(["bright_green", "dark_green", "lime"])
                if is_top
                else rng.choice(["reddish_brown", "dark_tan", "dark_bluish_gray", "medium_nougat"])
            )
            place_brick(
                canyon_col,
                "brick",
                cname,
                gx=tx / P,
                gy=ty / P,
                gp=gp_t,
                sx=6,
                sy=2,
                plates=6,
                studs=True,
                rot_z_deg=rot_z,
                scale=(5.2, 4.8, 3.8),
                name=f"Cliff_{i}_T{t}",
            )
            # Distant brick tree silhouette on top of north/east/west cliffs
            if is_top and ty > -2.0 and i % 2 == 0:
                tree_gp = gp_t + 24
                place_brick(
                    canyon_col,
                    "cylinder",
                    "reddish_brown",
                    gx=tx / P,
                    gy=ty / P,
                    gp=tree_gp,
                    sx=2,
                    sy=2,
                    plates=6,
                    studs=True,
                    scale=(2.2, 2.2, 3.0),
                    name=f"DistTreeTrunk_{i}",
                )
                place_brick(
                    canyon_col,
                    "brick",
                    rng.choice(["dark_green", "bright_green"]),
                    gx=tx / P,
                    gy=ty / P,
                    gp=tree_gp + 18,
                    sx=4,
                    sy=4,
                    plates=3,
                    studs=True,
                    scale=(3.2, 3.2, 2.4),
                    name=f"DistTreeCanopyA_{i}",
                )
                place_brick(
                    canyon_col,
                    "brick",
                    "lime",
                    gx=tx / P,
                    gy=ty / P,
                    gp=tree_gp + 25,
                    sx=2,
                    sy=2,
                    plates=3,
                    studs=True,
                    scale=(3.4, 3.4, 2.2),
                    name=f"DistTreeCanopyB_{i}",
                )

    # 4. Towering Brick-Built Volcano in North-East backdrop (x=+7.8m, y=+12.0m)
    vx, vy = 7.8, 12.0
    v_base_gp = floor_gp + 10
    vol_layers = [
        (6, 6, 4.8, "dark_bluish_gray"),
        (6, 6, 4.1, "charcoal"),
        (6, 6, 3.4, "dark_bluish_gray"),
        (4, 4, 3.8, "charcoal"),
        (4, 4, 3.0, "dark_bluish_gray"),
        (4, 4, 2.2, "charcoal"),
        (2, 2, 2.8, "dark_bluish_gray"),
    ]
    cur_gp = v_base_gp
    for idx, (sx, sy, sc, cname) in enumerate(vol_layers):
        place_brick(
            canyon_col,
            "brick",
            cname,
            gx=vx / P,
            gy=vy / P,
            gp=cur_gp,
            sx=sx,
            sy=sy,
            plates=6,
            studs=True,
            rot_z_deg=(idx % 2) * 45.0,
            scale=(sc, sc, 3.6),
            name=f"VolcanoLayer_{idx}",
        )
        # Lava drip bricks cascading down upper volcano slopes
        if idx >= 3:
            for d in range(3):
                la = d * 2.1 + idx * 0.6
                lx = vx + math.cos(la) * (sx * P * sc * 0.45)
                ly = vy + math.sin(la) * (sy * P * sc * 0.45)
                place_brick(
                    canyon_col,
                    "slope45",
                    "trans_orange" if d % 2 == 0 else "trans_red",
                    gx=lx / P,
                    gy=ly / P,
                    gp=cur_gp + 4,
                    sx=2,
                    sy=2,
                    plates=3,
                    studs=True,
                    rot_z_deg=math.degrees(la) - 90.0,
                    scale=(2.2, 2.2, 2.6),
                    name=f"VolcanoLava_{idx}_{d}",
                )
        cur_gp += 21

    # Glowing LEGO crater lava studs & brick smoke puff at volcano peak
    for k in range(12):
        a = k * (2.0 * math.pi / 12.0)
        r = 0.25 + (k % 3) * 0.22
        place_brick(
            canyon_col,
            "cone" if k % 2 == 0 else "round",
            rng.choice(["trans_orange", "trans_yellow", "trans_red"]),
            gx=(vx + r * math.cos(a)) / P,
            gy=(vy + r * math.sin(a)) / P,
            gp=cur_gp + (k % 3) * 3,
            sx=1,
            sy=1,
            plates=3,
            studs=True,
            scale=(3.0, 3.0, 3.2),
            name=f"VolcanoCraterFire_{k}",
        )
    # Brick smoke plume above volcano
    for s_idx, (dx, dy, dz, sc) in enumerate([
        (0.0, 0.0, 14, 3.2),
        (0.4, 0.2, 28, 4.0),
        (0.9, 0.1, 42, 4.6),
    ]):
        place_brick(
            canyon_col,
            "brick",
            "light_bluish_gray" if s_idx > 0 else "dark_bluish_gray",
            gx=(vx + dx) / P,
            gy=(vy + dy) / P,
            gp=cur_gp + dz,
            sx=2,
            sy=2,
            plates=3,
            studs=True,
            scale=(sc, sc, sc * 0.7),
            name=f"VolcanoSmoke_{s_idx}",
        )


def _build_brick_tree(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    gx: float,
    gy: float,
    base_gp: float,
    height_bricks: int,
    canopy_radius_studs: int,
    rng: random.Random,
    prefix: str,
    detachable_leaves: list[bpy.types.Object] | None = None,
) -> tuple[float, float, float]:
    """Build a 100% brick-built LEGO tree with cylindrical brick trunk, roots & tiered studded plate canopy."""
    # Root buttress slopes at base
    for rot_deg, (dx, dy) in [(0, (0, 1.5)), (90, (-1.5, 0)), (180, (0, -1.5)), (270, (1.5, 0))]:
        place_brick(
            col,
            "slope45",
            "dark_brown",
            gx=gx + dx,
            gy=gy + dy,
            gp=base_gp,
            sx=2,
            sy=2,
            plates=3,
            studs=True,
            rot_z_deg=rot_deg,
            parent=parent,
            name=f"{prefix}_Root_{rot_deg}",
        )

    # Stacked 2x2 brown cylinder + brick trunk with slight brick-step curve
    cur_gx, cur_gy = gx, gy
    cur_gp = base_gp
    perch_pos = grid_to_world(gx + 3.0, gy - 1.0, base_gp + height_bricks * 3 - 4)
    for b in range(height_bricks):
        if b == height_bricks // 2:
            cur_gx += rng.choice([-0.5, 0.5])
        cname = "reddish_brown" if b % 2 == 0 else "dark_brown"
        kind = "cylinder" if b % 3 != 1 else "brick"
        place_brick(
            col,
            kind,
            cname,
            gx=cur_gx,
            gy=cur_gy,
            gp=cur_gp,
            sx=2,
            sy=2,
            plates=3,
            studs=True,
            parent=parent,
            name=f"{prefix}_Trunk_{b}",
        )
        # Side branch bracket for bird perch on hero tree
        if b == height_bricks - 3:
            place_brick(
                col,
                "inv_slope",
                "reddish_brown",
                gx=cur_gx + 2.0,
                gy=cur_gy - 0.5,
                gp=cur_gp,
                sx=2,
                sy=2,
                plates=3,
                studs=True,
                rot_z_deg=-90.0,
                parent=parent,
                name=f"{prefix}_Branch",
            )
            place_brick(
                col,
                "brick",
                "reddish_brown",
                gx=cur_gx + 3.5,
                gy=cur_gy - 0.5,
                gp=cur_gp + 2,
                sx=2,
                sy=2,
                plates=1,
                studs=True,
                parent=parent,
                name=f"{prefix}_BranchTip",
            )
            perch_pos = grid_to_world(cur_gx + 3.5, cur_gy - 0.5, cur_gp + 3)
        cur_gp += 3

    # Multi-tiered LEGO studded plate & wedge canopy (pure bricks/plates, zero spheres!)
    leaf_palette = ["dark_green", "bright_green", "bright_green", "lime"]
    tiers = [
        (0, canopy_radius_studs, "dark_green"),
        (2, canopy_radius_studs + 1, "bright_green"),
        (4, canopy_radius_studs, "bright_green"),
        (6, max(2, canopy_radius_studs - 2), "lime"),
        (8, max(1, canopy_radius_studs - 3), "bright_green"),
    ]
    for t_idx, (dp, rad, base_col) in enumerate(tiers):
        gp_t = cur_gp - 2 + dp
        # Central brick slab
        core_s = max(2, min(4, rad))
        place_brick(
            col,
            "brick",
            base_col,
            gx=cur_gx,
            gy=cur_gy,
            gp=gp_t,
            sx=core_s,
            sy=core_s,
            plates=2,
            studs=True,
            parent=parent,
            name=f"{prefix}_CanopyCore_{t_idx}",
        )
        # Surrounding overlapping 2x4 plates & wedge_l/wedge_r brick clusters
        n_petals = 8 if rad >= 4 else 6
        for p_i in range(n_petals):
            ang = p_i * (2.0 * math.pi / n_petals) + t_idx * 0.4
            ox = cur_gx + math.cos(ang) * (rad * 0.72)
            oy = cur_gy + math.sin(ang) * (rad * 0.72)
            kind = "wedge_l" if p_i % 3 == 1 else ("wedge_r" if p_i % 3 == 2 else "brick")
            cname = leaf_palette[(p_i + t_idx) % len(leaf_palette)]
            place_brick(
                col,
                kind,
                cname,
                gx=round(ox),
                gy=round(oy),
                gp=gp_t + (p_i % 2),
                sx=2 if kind != "brick" else 3,
                sy=3 if kind != "brick" else 2,
                plates=1 if t_idx % 2 == 0 else 2,
                studs=True,
                rot_z_deg=rng.choice([0, 90, 180, 270]),
                parent=parent,
                name=f"{prefix}_Leaf_{t_idx}_{p_i}",
            )

    # Extra detachable leaf plates hanging beneath hero canopy (for S01 roar shake!)
    if detachable_leaves is not None:
        for li in range(10):
            ang = li * (2.0 * math.pi / 10.0)
            lx = cur_gx + math.cos(ang) * (canopy_radius_studs * 0.85)
            ly = cur_gy + math.sin(ang) * (canopy_radius_studs * 0.85)
            leaf_obj = place_brick(
                col,
                "wedge_l" if li % 2 == 0 else "brick",
                rng.choice(["bright_green", "lime", "dark_green"]),
                gx=lx,
                gy=ly,
                gp=cur_gp - 3 + (li % 3),
                sx=2,
                sy=2,
                plates=1,
                studs=True,
                rot_z_deg=li * 36.0,
                parent=parent,
                name=f"{prefix}_FallingLeaf_{li}",
            )
            detachable_leaves.append(leaf_obj)

    return perch_pos


def _build_brick_cloud(
    col: bpy.types.Collection, cx: float, cy: float, cz: float, scale_k: float, idx: int
) -> bpy.types.Object:
    """Build a 100% brick-built floating LEGO white cloud from stacked bricks, curved slopes & round plates."""
    root = _new_empty(f"Cloud_{idx}", col, loc=(cx, cy, cz))
    # Main stepped white bricks + round studs (pure bright cloud_white LEGO brick clouds!)
    layout = [
        ("brick", 0, 0, 0, 4, 2, 3, True, 0),
        ("brick", -2.5, 0, 0, 2, 2, 2, True, 0),
        ("brick", 2.5, 0, 0, 2, 2, 2, True, 0),
        ("brick", -0.5, 0, 3, 3, 2, 3, True, 0),
        ("brick", 1.5, 0.2, 2, 2, 2, 2, True, 0),
        ("round", -1, 0, 6, 2, 2, 1, True, 0),
        ("round", 1, -0.3, 4, 2, 2, 1, True, 0),
        ("round", 0, 0.3, 6, 1, 1, 1, True, 0),
    ]
    for j, (kind, gx, gy, gp, sx, sy, pl, st, rz) in enumerate(layout):
        place_brick(
            col,
            kind,
            "cloud_white",
            gx=gx * scale_k,
            gy=gy * scale_k,
            gp=gp * scale_k,
            sx=sx,
            sy=sy,
            plates=pl,
            studs=st,
            rot_z_deg=rz,
            parent=root,
            scale=(scale_k, scale_k, scale_k),
            name=f"Cloud_{idx}_P{j}",
        )
    return root


def _build_bukit_saurus(
    col: bpy.types.Collection, plateau_parent: bpy.types.Object
) -> dict:
    """Build BUKIT-SAURUS: Giant Ankylosaurus whose armored brick shell IS the forest hill."""
    shell_root = _new_empty("BukitSaurus_Shell", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)

    # 1. Armored lower hull / deep domed tortoise-ankylo body beneath the z=0 plateau (gp = -28..-1)
    hull_tiers = [
        (-5, 28, 22, "dark_green"),
        (-10, 27, 21, "olive_green"),
        (-15, 25, 19, "dark_green"),
        (-20, 22, 16, "olive_green"),
        (-25, 18, 13, "reddish_brown"),
    ]
    for gp_h, rx, ry, cname in hull_tiers:
        for sign_y in (-1, 1):
            for seg_x in range(-rx + 4, rx, 8):
                place_brick(
                    col,
                    "brick",
                    cname,
                    gx=seg_x,
                    gy=sign_y * ry,
                    gp=gp_h,
                    sx=4,
                    sy=2,
                    plates=6,
                    studs=True,
                    scale=(2.1, 2.1, 0.88),
                    parent=shell_root,
                    name=f"ShellWallNS_{gp_h}_{sign_y}_{seg_x}",
                )
        for sign_x in (-1, 1):
            for seg_y in range(-ry + 4, ry, 8):
                place_brick(
                    col,
                    "brick",
                    cname,
                    gx=sign_x * rx,
                    gy=seg_y,
                    gp=gp_h,
                    sx=2,
                    sy=4,
                    plates=6,
                    studs=True,
                    scale=(2.1, 2.1, 0.88),
                    parent=shell_root,
                    name=f"ShellWallEW_{gp_h}_{sign_x}_{seg_y}",
                )

    # Thick sand-yellow underbelly plastron at gp = -28 so BUKIT-SAURUS looks chunky, not like a thin table!
    for bx in (-9, 0, 9):
        for by in (-6, 6):
            place_brick(
                col,
                "brick",
                "sand_yellow",
                gx=bx,
                gy=by,
                gp=-28,
                sx=4,
                sy=4,
                plates=3,
                studs=True,
                scale=(2.5, 2.5, 1.45),
                parent=shell_root,
                name=f"ShellBelly_{bx}_{by}",
            )

    # Armored Ankylo rim spikes (sand_yellow & dark_green slopes around perimeter)
    for i in range(18):
        ang = i * (2.0 * math.pi / 18.0)
        sx_g = 29.5 * math.cos(ang)
        sy_g = 23.5 * math.sin(ang)
        place_brick(
            col,
            "slope45",
            "sand_yellow" if i % 2 == 0 else "lime",
            gx=sx_g,
            gy=sy_g,
            gp=-5,
            sx=2,
            sy=2,
            plates=3,
            studs=True,
            rot_z_deg=math.degrees(ang) - 90.0,
            scale=(1.6, 1.6, 2.0),
            parent=shell_root,
            name=f"ShellSpike_{i}",
        )

    # 2. Four Colossal Articulated Brick Pillar Legs (FL, FR, BL, BR)
    # Hinged at gp=-14 (-0.448m); 14 segments descend to gp=-129 (-4.128m local -> z=-2.176m world when plateau.z=+2.40m,
    # planting feet flush on the z=-2.174m LEGO canyon floor with zero levitation!)
    leg_specs = [
        ("FL", -18, -14),
        ("FR", 18, -14),
        ("BL", -18, 14),
        ("BR", 18, 14),
    ]
    legs = []
    for lname, lgx, lgy in leg_specs:
        leg_piv = _new_empty(
            f"BukitLeg_{lname}",
            col,
            loc=grid_to_world(lgx, lgy, -14),
            parent=plateau_parent,
        )
        for seg in range(14):
            cname = "dark_green" if seg % 2 == 0 else "olive_green"
            place_brick(
                col,
                "brick",
                cname,
                gx=0,
                gy=0,
                gp=-(seg + 1) * 9,
                sx=4,
                sy=4,
                plates=6,
                studs=True,
                scale=(1.7, 1.7, 1.5),
                parent=leg_piv,
                name=f"BukitLeg_{lname}_Seg{seg}",
            )
        # Wide elephantine foot planted at gp=-129 + 3 giant white brick claws!
        place_brick(
            col,
            "brick",
            "dark_brown",
            gx=0,
            gy=0,
            gp=-129,
            sx=4,
            sy=4,
            plates=3,
            studs=True,
            scale=(2.0, 2.0, 1.6),
            parent=leg_piv,
            name=f"BukitFoot_{lname}",
        )
        for ci, cx_off in enumerate((-2.5, 0.0, 2.5)):
            place_brick(
                col,
                "cheese",
                "white",
                gx=cx_off,
                gy=-4.2,
                gp=-129,
                sx=1,
                sy=1,
                plates=2,
                studs=False,
                rot_z_deg=180.0,
                scale=(1.6, 3.2, 2.2),
                parent=leg_piv,
                name=f"BukitClaw_{lname}_{ci}",
            )
        legs.append(leg_piv)

    # 3. Colossal Sleepy Ankylosaurus Neck & Head (emerging from front-right side angled toward camera!)
    neck_piv = _new_empty(
        "BukitSaurus_Neck",
        col,
        loc=grid_to_world(16, -15, -14),
        parent=plateau_parent,
    )
    # Thick armored brick neck extending forward-right toward camera (-Y/+X)
    for n_i in range(3):
        place_brick(
            col,
            "brick",
            "olive_green" if n_i % 2 == 0 else "dark_green",
            gx=n_i * 3.2,
            gy=-n_i * 4.0,
            gp=n_i * 2.0,
            sx=4,
            sy=4,
            plates=6,
            studs=True,
            scale=(1.6, 1.6, 1.4),
            parent=neck_piv,
            name=f"BukitNeck_{n_i}",
        )
    head_piv = _new_empty(
        "BukitSaurus_Head",
        col,
        loc=grid_to_world(9, -12, 6),
        parent=neck_piv,
    )
    # Massive blocky-sloped LEGO dino head facing front-left/downward toward S08/S09 camera
    # Main cranium & armored brow (consolidated standard brick sizes for VRAM instancing <= 90!)
    place_brick(col, "brick", "dark_green", gx=2, gy=0, gp=0, sx=6, sy=6, plates=6, studs=True, scale=(1.9, 1.8, 1.6), parent=head_piv, name="BukitSkull")
    place_brick(col, "brick", "olive_green", gx=8, gy=-1, gp=-1, sx=4, sy=4, plates=6, studs=True, scale=(1.9, 1.8, 1.25), parent=head_piv, name="BukitSnout")
    place_brick(col, "slope45", "bright_green", gx=10, gy=-1, gp=6, sx=2, sy=2, plates=3, studs=True, rot_z_deg=-90.0, scale=(3.6, 1.8, 1.5), parent=head_piv, name="BukitNoseSlope")
    # Armored head horns (sand_yellow slopes)
    for hy_sign, tag in ((-1, "R"), (1, "L")):
        place_brick(col, "slope45", "sand_yellow", gx=-2, gy=hy_sign * 6.5, gp=6, sx=2, sy=2, plates=3, studs=True, rot_z_deg=90.0 if hy_sign > 0 else -90.0, scale=(1.8, 1.8, 2.2), parent=head_piv, name=f"BukitHorn_{tag}")
    # Giant nostrils
    for ny_off, tag in ((-2.2, "R"), (0.4, "L")):
        place_brick(col, "brick", "charcoal", gx=11.8, gy=ny_off, gp=2.5, sx=1, sy=1, plates=2, studs=True, scale=(1.4, 1.4, 1.4), parent=head_piv, name=f"BukitNostril_{tag}")

    # Giant expressive sleepy eyes (2x2 white round tiles + black pupils + hinged green tile eyelids!)
    eyelids = []
    for ey_sign, tag in ((-1, "R"), (1, "L")):
        ey_pos_y = -1.0 + ey_sign * 5.6
        place_brick(col, "round", "white", gx=4.5, gy=ey_pos_y, gp=5.0, sx=2, sy=2, plates=1, studs=False, rot_x_deg=90.0 * ey_sign, scale=(1.7, 1.7, 1.5), parent=head_piv, name=f"BukitEyeW_{tag}")
        place_brick(col, "round", "black", gx=5.0, gy=ey_pos_y + ey_sign * 0.6, gp=4.8, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90.0 * ey_sign, scale=(1.5, 1.5, 1.5), parent=head_piv, name=f"BukitPupil_{tag}")
        lid_piv = _new_empty(f"BukitEyelid_{tag}", col, loc=grid_to_world(4.5, ey_pos_y + ey_sign * 0.8, 7.2), parent=head_piv)
        place_brick(col, "tile", "bright_green", gx=0, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, rot_x_deg=90.0 * ey_sign, scale=(2.3, 1.4, 2.4), parent=lid_piv, name=f"BukitLidTile_{tag}")
        eyelids.append(lid_piv)

    # Hinged lower jaw for big S09 inhale & sneeze!
    jaw_piv = _new_empty("BukitSaurus_Jaw", col, loc=grid_to_world(2.0, -1.0, -1.0), parent=head_piv)
    place_brick(col, "brick", "sand_yellow", gx=5.5, gy=0.0, gp=-4.0, sx=4, sy=4, plates=3, studs=True, scale=(2.5, 1.6, 1.4), parent=jaw_piv, name="BukitLowerJaw")
    place_brick(col, "tile", "pink", gx=5.0, gy=0.0, gp=-1.0, sx=4, sy=4, plates=1, studs=False, scale=(1.5, 1.05, 1.0), parent=jaw_piv, name="BukitTongue")

    # 4. Giant Spiked Brick Club Tail on left/back side (-X)
    tail_piv = _new_empty("BukitSaurus_Tail", col, loc=grid_to_world(-26, 4, -8), parent=plateau_parent)
    for t_i in range(4):
        place_brick(
            col,
            "brick",
            "dark_green" if t_i % 2 == 0 else "olive_green",
            gx=-t_i * 5.0,
            gy=t_i * 1.2,
            gp=t_i * 0.8,
            sx=4,
            sy=4,
            plates=3,
            studs=True,
            scale=(1.5 - t_i * 0.1, (1.5 - t_i * 0.1) * 0.78, 1.7),
            parent=tail_piv,
            name=f"BukitTailSeg_{t_i}",
        )
    # Huge brick ankylosaur mace club at tail tip
    place_brick(col, "brick", "sand_yellow", gx=-22.0, gy=5.5, gp=1.5, sx=4, sy=4, plates=6, studs=True, scale=(2.0, 2.0, 1.6), parent=tail_piv, name="BukitTailClub")
    for si, (dx, dy, rz) in enumerate([(0, 4.5, 0), (0, -4.5, 180), (-4.5, 0, 90)]):
        place_brick(col, "cone", "white", gx=-22.0 + dx, gy=5.5 + dy, gp=3.5, sx=1, sy=1, plates=3, studs=True, rot_x_deg=90.0, rot_z_deg=rz, scale=(2.0, 2.0, 2.0), parent=tail_piv, name=f"BukitClubSpike_{si}")

    return {
        "root": plateau_parent,
        "shell_root": shell_root,
        "neck": neck_piv,
        "head": head_piv,
        "jaw": jaw_piv,
        "eyelid_r": eyelids[0],
        "eyelid_l": eyelids[1],
        "legs": legs,
        "tail": tail_piv,
    }


def build_world() -> dict:
    """Build the complete 100% brick-built world and return animation/layout handles."""
    rng = random.Random(42)

    canyon_col = _new_collection("Canyon_Static")
    plateau_col = _new_collection("BukitSaurus_Plateau")
    clouds_col = _new_collection("LEGO_Clouds")

    # 1. Static 360-degree LEGO canyon + volcano backdrop
    _build_canyon_and_volcano(canyon_col)

    # 2. Moving plateau parent (BUKIT-SAURUS's forest hill back!)
    plateau_parent = _new_empty("Plateau_Parent", plateau_col, loc=(0.0, 0.0, 0.0))

    # 3. Build BUKIT-SAURUS underbody, legs, head & tail parented to plateau_parent
    bukit_saurus = _build_bukit_saurus(plateau_col, plateau_parent)

    # 4. Top forest hill surface plates (stepped 100% studded LEGO terrain, z=0 on main playable meadow)
    # Main plateau footprint: gx in [-26..+26], gy in [-20..+20] tiled in 4x4 bricks/plates with real seams!
    stream_ripples: list[bpy.types.Object] = []
    for gx in range(-26, 27, 4):
        for gy in range(-20, 21, 4):
            # Round off outer corners to match domed Ankylo shell silhouette
            norm_r = math.hypot(gx / 28.0, gy / 22.0)
            if norm_r > 1.05:
                continue

            # Stream pocket on right-rear meadow: gx in [10..22], gy in [6..16]
            in_stream = (10 <= gx <= 22) and (6 <= gy <= 14)
            # Playable dirt/meadow path across center for T-Rex & Chicken skateboard lane
            in_path = (-12 <= gx <= 16) and (-6 <= gy <= 2)

            if in_stream:
                # Recessed base plate + translucent blue water tiles on top!
                place_brick(
                    plateau_col,
                    "brick",
                    "medium_blue",
                    gx=gx,
                    gy=gy,
                    gp=-2,
                    sx=4,
                    sy=4,
                    plates=1,
                    studs=True,
                    parent=plateau_parent,
                    name=f"StreamBed_{gx}_{gy}",
                )
                water_col = "trans_light_blue" if (gx + gy) % 8 == 0 else "trans_medium_blue"
                place_brick(
                    plateau_col,
                    "tile",
                    water_col,
                    gx=gx,
                    gy=gy,
                    gp=-1,
                    sx=4,
                    sy=4,
                    plates=1,
                    studs=False,
                    parent=plateau_parent,
                    name=f"WaterTile_{gx}_{gy}",
                )
                # Animated trans_clear / white 1x1 ripple studs on water surface
                for rx, ry in ((-1, -1), (1, 1)):
                    rip = place_brick(
                        plateau_col,
                        "round",
                        "trans_clear" if (gx + rx) % 2 == 0 else "white",
                        gx=gx + rx,
                        gy=gy + ry,
                        gp=0,
                        sx=1,
                        sy=1,
                        plates=1,
                        studs=True,
                        parent=plateau_parent,
                        name=f"WaterRipple_{gx}_{gy}_{rx}",
                    )
                    stream_ripples.append(rip)
            else:
                # Gentle terraced hill elevation around back/left/right edges, flat gp=-1 (top at z=0) on center path
                if in_path or (abs(gx) <= 14 and abs(gy) <= 6):
                    gp_top = -1
                    cname = "dark_tan" if (in_path and abs(gy + 2) <= 2 and (gx % 8 != 0)) else (
                        "bright_green" if (gx + gy) % 8 == 0 else "lime"
                    )
                else:
                    # Stepped hill contour (+1 or +2 plates higher on outer ridges)
                    step = 0 if norm_r < 0.72 else (1 if gy > 4 else 0)
                    gp_top = -1 + step
                    cname = rng.choice(["bright_green", "bright_green", "dark_green", "lime"])

                place_brick(
                    plateau_col,
                    "brick",
                    cname,
                    gx=gx,
                    gy=gy,
                    gp=gp_top,
                    sx=4,
                    sy=4,
                    plates=1,
                    studs=True,
                    parent=plateau_parent,
                    name=f"MeadowPlate_{gx}_{gy}",
                )
                # Extra detail accent 2x2 plates & stepped hill mounds near back ridge
                if gy >= 10 and not in_stream and rng.random() < 0.55:
                    place_brick(
                        plateau_col,
                        "brick",
                        rng.choice(["dark_green", "bright_green", "lime"]),
                        gx=gx + rng.choice([-1, 1]),
                        gy=gy + rng.choice([-1, 1]),
                        gp=gp_top + 1,
                        sx=2,
                        sy=2,
                        plates=1,
                        studs=True,
                        parent=plateau_parent,
                        name=f"HillStep_{gx}_{gy}",
                    )

    # 5. Stream rock banks (stepped light & dark bluish gray slopes/bricks around pond)
    bank_coords = [
        (8, 6), (8, 10), (8, 14), (12, 4), (16, 4), (20, 4),
        (24, 8), (24, 12), (12, 16), (16, 16), (20, 16),
    ]
    for bi, (bgx, bgy) in enumerate(bank_coords):
        place_brick(
            plateau_col,
            "slope45" if bi % 2 == 0 else "brick",
            "light_bluish_gray" if bi % 2 == 0 else "dark_bluish_gray",
            gx=bgx,
            gy=bgy,
            gp=0,
            sx=2,
            sy=2,
            plates=2,
            studs=True,
            rot_z_deg=(bi * 90) % 360,
            parent=plateau_parent,
            name=f"StreamRock_{bi}",
        )

    # 6. Apple Stone Pedestal (hero focal prop spot in S02/S03!)
    ped_gx, ped_gy = 8.0, -1.0
    place_brick(plateau_col, "brick", "dark_bluish_gray", gx=ped_gx, gy=ped_gy, gp=0, sx=3, sy=3, plates=1, studs=True, parent=plateau_parent, name="PedestalBase")
    place_brick(plateau_col, "brick", "light_bluish_gray", gx=ped_gx, gy=ped_gy, gp=1, sx=2, sy=2, plates=3, studs=True, parent=plateau_parent, name="PedestalBlock")
    place_brick(plateau_col, "slope45", "light_bluish_gray", gx=ped_gx - 1.5, gy=ped_gy, gp=0, sx=1, sy=2, plates=2, studs=False, rot_z_deg=90.0, parent=plateau_parent, name="PedestalSlopeL")
    place_brick(plateau_col, "slope45", "dark_bluish_gray", gx=ped_gx + 1.5, gy=ped_gy, gp=0, sx=1, sy=2, plates=2, studs=False, rot_z_deg=-90.0, parent=plateau_parent, name="PedestalSlopeR")
    apple_pedestal_world = grid_to_world(ped_gx, ped_gy, 4.0)

    # 7. Seven 100% Brick-Built LEGO Trees framing the clearing (zero camera obstruction from south!)
    falling_leaves: list[bpy.types.Object] = []
    tree_specs = [
        # (gx, gy, base_gp, height_bricks, canopy_rad, name, capture_leaves)
        (-15, 7, 0, 10, 5, "HeroTreeL", True),
        (19, 15, 1, 11, 5, "HeroTreeR", False),
        (-6, 15, 1, 9, 4, "BackTreeL", False),
        (5, 16, 1, 10, 5, "BackTreeR", False),
        (-22, -4, 0, 8, 4, "SideTreeW", False),
        (23, -3, 0, 9, 4, "SideTreeE", False),
        (-17, -14, 0, 7, 3, "ForeTreeSW", False),
    ]
    tree_bird_perch_world = grid_to_world(-11.5, 6.5, 25)
    for tgx, tgy, tgp, th, trad, tname, cap_leaves in tree_specs:
        perch = _build_brick_tree(
            plateau_col,
            plateau_parent,
            gx=tgx,
            gy=tgy,
            base_gp=tgp,
            height_bricks=th,
            canopy_radius_studs=trad,
            rng=rng,
            prefix=tname,
            detachable_leaves=falling_leaves if cap_leaves else None,
        )
        if cap_leaves:
            tree_bird_perch_world = perch

    # 8. Dense LEGO Flora: 90 Grass Stems, 56 5-Petal Flowers, 14 Fern Bushes, 10 Red-White Mushrooms!
    def _is_clear_lane(gx_f: float, gy_f: float) -> bool:
        # Keep main T-Rex / Chicken / Apple / Meteor action clearing unobstructed
        if -9.0 <= gx_f <= 14.0 and -6.5 <= gy_f <= 3.5:
            return True
        if 9.0 <= gx_f <= 23.0 and 5.0 <= gy_f <= 15.0:
            return True
        return False

    grass_count = 0
    for i in range(180):
        if grass_count >= 92:
            break
        gx_f = rng.uniform(-23.0, 23.0)
        gy_f = rng.uniform(-17.0, 17.0)
        if math.hypot(gx_f / 25.0, gy_f / 19.0) > 0.95 or _is_clear_lane(gx_f, gy_f):
            continue
        place_brick(
            plateau_col,
            "grass",
            rng.choice(["bright_green", "lime", "dark_green"]),
            gx=round(gx_f),
            gy=round(gy_f),
            gp=0,
            plates=rng.choice([3, 4]),
            rot_z_deg=rng.uniform(0, 360),
            parent=plateau_parent,
            name=f"LegoGrass_{grass_count}",
        )
        grass_count += 1

    flower_colors = ["bright_yellow", "bright_red", "pink", "bright_blue", "magenta", "white", "bright_orange"]
    flower_count = 0
    for i in range(140):
        if flower_count >= 56:
            break
        gx_f = rng.uniform(-22.0, 22.0)
        gy_f = rng.uniform(-16.0, 16.0)
        if math.hypot(gx_f / 24.0, gy_f / 18.0) > 0.93 or _is_clear_lane(gx_f, gy_f):
            continue
        rx, ry = round(gx_f), round(gy_f)
        # Green stem 1x1 round plate + bright 5-petal LEGO flower on top!
        place_brick(
            plateau_col,
            "round",
            "bright_green",
            gx=rx,
            gy=ry,
            gp=0,
            sx=1,
            sy=1,
            plates=1,
            studs=True,
            parent=plateau_parent,
            name=f"FlowerStem_{flower_count}",
        )
        place_brick(
            plateau_col,
            "flower",
            flower_colors[flower_count % len(flower_colors)],
            gx=rx,
            gy=ry,
            gp=1,
            sx=1,
            sy=1,
            plates=1,
            studs=True,
            rot_z_deg=rng.uniform(0, 72),
            parent=plateau_parent,
            name=f"LegoFlower_{flower_count}",
        )
        flower_count += 1

    # 14 Brick Fern Bushes around clearings (including behind the Chicken's entrance in S03!)
    bush_spots = [
        (13, -6), (15, -5), (-12, -9), (-14, 1), (-11, 11), (2, 12),
        (16, -9), (-19, 3), (-6, -12), (6, -12), (18, 1), (-16, 12),
        (11, 13), (-2, 14),
    ]
    for bi, (bgx, bgy) in enumerate(bush_spots):
        place_brick(plateau_col, "brick", "dark_green", gx=bgx, gy=bgy, gp=0, sx=2, sy=2, plates=2, studs=True, parent=plateau_parent, name=f"BushBase_{bi}")
        place_brick(plateau_col, "wedge_l", "bright_green", gx=bgx - 1, gy=bgy, gp=2, sx=2, sy=2, plates=1, studs=True, rot_z_deg=bi * 90, parent=plateau_parent, name=f"BushTopL_{bi}")
        place_brick(plateau_col, "wedge_r", "lime", gx=bgx + 1, gy=bgy, gp=2, sx=2, sy=2, plates=1, studs=True, rot_z_deg=(bi * 90) + 180, parent=plateau_parent, name=f"BushTopR_{bi}")

    # 10 Brick Mushrooms (white 1x1 cylinder stalk + red 2x2 dome cap + white stud dots)
    mushroom_spots = [
        (-11, 4), (-13, 6), (13, -3), (11, 3), (-8, -9),
        (17, -6), (-18, -1), (4, 10), (19, 12), (-3, 12),
    ]
    for mi, (mgx, mgy) in enumerate(mushroom_spots):
        place_brick(plateau_col, "round", "white", gx=mgx, gy=mgy, gp=0, sx=1, sy=1, plates=2, studs=True, parent=plateau_parent, name=f"MushStalk_{mi}")
        place_brick(plateau_col, "dome", "bright_red" if mi % 3 != 0 else "bright_orange", gx=mgx, gy=mgy, gp=2, sx=2, sy=2, plates=2, studs=True, parent=plateau_parent, name=f"MushCap_{mi}")
        place_brick(plateau_col, "round", "white", gx=mgx, gy=mgy, gp=4, sx=1, sy=1, plates=1, studs=False, scale=(0.65, 0.65, 0.65), parent=plateau_parent, name=f"MushSpot_{mi}")

    # 9. Fourteen 100% Brick-Built Floating White LEGO Clouds across the sky!
    cloud_specs = [
        (-5.5, 9.5, 5.2, 2.2),
        (0.5, 11.0, 5.8, 2.6),
        (6.2, 9.0, 5.4, 2.1),
        (-10.5, 6.5, 6.2, 2.8),
        (10.8, 5.5, 6.4, 2.5),
        (-3.0, 14.5, 7.6, 3.2),
        (4.5, 15.0, 8.2, 3.0),
        (-9.0, 13.0, 7.8, 2.9),
        (12.0, 12.0, 7.4, 2.7),
        (-1.2, 5.5, 6.8, 1.9),
        (2.8, 4.5, 7.2, 1.8),
        (-7.0, -3.5, 7.5, 2.6),
        (7.5, -4.0, 7.8, 2.5),
        (0.0, -8.0, 8.4, 2.8),
    ]
    clouds = [
        _build_brick_cloud(clouds_col, cx, cy, cz, sc, idx)
        for idx, (cx, cy, cz, sc) in enumerate(cloud_specs)
    ]

    frog_spot_world = grid_to_world(12.0, 4.0, 2.0)

    return {
        "canyon_col": canyon_col,
        "plateau_col": plateau_col,
        "clouds_col": clouds_col,
        "plateau_parent": plateau_parent,
        "bukit_saurus": bukit_saurus,
        "falling_leaves": falling_leaves,
        "stream_ripples": stream_ripples,
        "clouds": clouds,
        "apple_pedestal_world": apple_pedestal_world,
        "tree_bird_perch_world": tree_bird_perch_world,
        "frog_spot_world": frog_spot_world,
    }
