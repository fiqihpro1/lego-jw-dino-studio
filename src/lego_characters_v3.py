"""V3 Micro-Brick Realistic Sculpted Characters (Anatomical LEGO T-Rex, Round Chicken, Noob, Animals & Props)."""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

from src.config import P, PLATE_H
from src.lego_bricks import grid_to_world, place_brick
from src.lego_characters import _new_collection, _new_empty, _set_vis_recursive, set_trex_expression
from src.lego_sculpt import link_sculpt_object, sculpt_part_from_sdf, sdf_box, sdf_capsule, sdf_ellipsoid, smin


def _build_trex_v3(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Sculpt REX-03: Realistic anatomical T-Rex built from ~1,000+ small LEGO micro-bricks & micro-studs!"""
    root = _new_empty("TRex_Root", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)
    hip_z = 0.56
    body = _new_empty("TRex_Body", col, loc=(0.0, 0.0, hip_z), parent=root)

    # --- 1. Sculpted Organic Torso (real predatory curved chest, rounded cream belly & dorsal ridges!) ---
    def eval_torso(x: float, y: float, z: float) -> str | None:
        # Teardrop muscular dino torso leaning slightly forward (-Y)
        d_hip = sdf_ellipsoid((x, y, z), (0.0, 0.06, 0.04), (0.20, 0.24, 0.19))
        d_chest = sdf_ellipsoid((x, y, z), (0.0, -0.10, 0.24), (0.19, 0.22, 0.21))
        d_spine = sdf_capsule((x, y, z), (0.0, 0.16, 0.02), (0.0, -0.14, 0.34), 0.15, 0.16)
        d = smin(smin(d_hip, d_chest, 0.10), d_spine, 0.08)
        # Cute sculpted dorsal ridge bumps along back (+Y)
        for rz in (0.04, 0.15, 0.26, 0.36):
            ry = 0.24 - (rz * 0.45)
            d_sp = sdf_ellipsoid((x, y, z), (0.0, ry, rz), (0.038, 0.048, 0.045))
            if d_sp <= 0.0:
                return "moss_green"
        if d <= 0.0:
            # Soft warm_cream ribbed belly along front (-Y)
            if y < -0.14 and abs(x) < 0.13 and -0.06 < z < 0.34:
                return "warm_cream"
            # Subtle mossy dino stripes on upper back
            if y > 0.06 and int(round(z * 16)) % 3 == 0:
                return "moss_green"
            return "sage_green"
        return None

    torso_me, _ = sculpt_part_from_sdf("TRex_Torso_Micro", (-0.24, -0.36, -0.16), (0.24, 0.34, 0.46), eval_torso, pitch=0.028, plate_h=0.022, add_studs=True)
    link_sculpt_object("TRex_Torso_Sculpt", torso_me, col, parent=body)

    # --- 2. Sculpted 2-Joint Muscular Dino Legs (Drumstick Thigh + Curved Knee/Shin + 3-Toe Clawed Foot!) ---
    def eval_thigh(x: float, y: float, z: float) -> str | None:
        d = smin(
            sdf_ellipsoid((x, y, z), (0.0, 0.03, -0.05), (0.105, 0.155, 0.155)),
            sdf_capsule((x, y, z), (0.0, 0.02, -0.02), (0.0, -0.04, -0.22), 0.10, 0.075),
            0.05,
        )
        if d <= 0.0:
            return "moss_green" if z > 0.04 else ("olive_soft" if y < -0.08 else "sage_green")
        return None

    def eval_shin_foot(x: float, y: float, z: float) -> str | None:
        # Curved dino shin + ankle + 3 splayed clawed toes resting flush at z = -0.36!
        d_shin = sdf_capsule((x, y, z), (0.0, -0.01, 0.0), (0.0, 0.05, -0.20), 0.076, 0.060)
        d_ank = sdf_capsule((x, y, z), (0.0, 0.05, -0.20), (0.0, -0.04, -0.32), 0.060, 0.068)
        d_foot = sdf_ellipsoid((x, y, z), (0.0, -0.07, -0.33), (0.095, 0.13, 0.045))
        d = smin(smin(d_shin, d_ank, 0.04), d_foot, 0.04)
        # 3 distinct clawed dino toes spreading forward (-Y)
        for tx_off in (-0.065, 0.0, 0.065):
            d_toe = sdf_capsule((x, y, z), (tx_off * 0.6, -0.10, -0.335), (tx_off, -0.22, -0.345), 0.028, 0.016)
            if d_toe <= 0.0 and z >= -0.365:
                return "soft_ivory" if y < -0.17 else "moss_green"
        if d <= 0.0 and z >= -0.365:
            return "moss_green" if z < -0.28 else "sage_green"
        return None

    thigh_me, _ = sculpt_part_from_sdf("TRex_Thigh_Micro", (-0.13, -0.18, -0.26), (0.13, 0.20, 0.12), eval_thigh, pitch=0.026, plate_h=0.020, add_studs=True)
    shin_me, _ = sculpt_part_from_sdf("TRex_ShinFoot_Micro", (-0.12, -0.25, -0.37), (0.12, 0.14, 0.06), eval_shin_foot, pitch=0.026, plate_h=0.020, add_studs=True)

    legs, knees = {}, {}
    for tag, sx_sign in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(f"TRex_Leg_{tag}", col, loc=(sx_sign * 0.19, 0.03, hip_z), parent=root)
        link_sculpt_object(f"TRex_Thigh_{tag}", thigh_me, col, parent=leg_piv)
        knee_piv = _new_empty(f"TRex_Knee_{tag}", col, loc=(0.0, -0.02, -0.20), parent=leg_piv)
        link_sculpt_object(f"TRex_ShinFoot_{tag}", shin_me, col, parent=knee_piv)
        legs[tag] = leg_piv
        knees[tag] = knee_piv

    # --- 3. Sculpted S-Curve Muscular Neck & REAL Anatomical T-Rex Head (NOT a box!) ---
    neck = _new_empty("TRex_Neck", col, loc=(0.0, -0.14, 0.34), parent=body)

    def eval_neck(x: float, y: float, z: float) -> str | None:
        d = sdf_capsule((x, y, z), (0.0, 0.02, -0.02), (0.0, -0.08, 0.18), 0.135, 0.115)
        if d <= 0.0:
            if y < -0.10 and abs(x) < 0.075:
                return "warm_cream"
            return "moss_green" if y > 0.09 else "sage_green"
        return None

    neck_me, _ = sculpt_part_from_sdf("TRex_Neck_Micro", (-0.16, -0.22, -0.06), (0.16, 0.18, 0.22), eval_neck, pitch=0.026, plate_h=0.020, add_studs=True)
    link_sculpt_object("TRex_Neck_Sculpt", neck_me, col, parent=neck)

    head = _new_empty("TRex_Head", col, loc=(0.0, -0.09, 0.17), parent=neck)

    def eval_head(x: float, y: float, z: float) -> str | None:
        # Real T-Rex cranial proportions: broad rear skull, tapered curved snout, pronounced brow ridges!
        d_skull = sdf_ellipsoid((x, y, z), (0.0, 0.02, 0.11), (0.165, 0.175, 0.145))
        d_snout = sdf_capsule((x, y, z), (0.0, -0.05, 0.095), (0.0, -0.34, 0.085), 0.135, 0.092)
        d_nose_bridge = sdf_ellipsoid((x, y, z), (0.0, -0.24, 0.14), (0.095, 0.17, 0.075))
        d = smin(smin(d_skull, d_snout, 0.07), d_nose_bridge, 0.05)
        # Sculpted brow ridges above eyes
        for sx in (-1.0, 1.0):
            db = sdf_ellipsoid((x, y, z), (sx * 0.105, -0.10, 0.215), (0.055, 0.075, 0.038))
            d = smin(d, db, 0.03)
        # Hollow out lower mouth palate cleanly
        if z < 0.025 and y < -0.06 and abs(x) < 0.105:
            return None
        if d <= 0.0 and z >= 0.005:
            # Tiny sculpted nostrils near snout tip
            if y < -0.38 and 0.032 < abs(x) < 0.068 and 0.10 < z < 0.145:
                return "moss_green"
            # Warm dark mouth roof
            if z < 0.042 and y < -0.08 and abs(x) < 0.09:
                return "terracotta"
            if z > 0.195 or (y > 0.06 and z > 0.14):
                return "moss_green"
            return "sage_green"
        return None

    head_me, _ = sculpt_part_from_sdf("TRex_Head_Micro", (-0.20, -0.46, 0.0), (0.20, 0.22, 0.28), eval_head, pitch=0.024, plate_h=0.019, add_studs=True)
    link_sculpt_object("TRex_Head_Sculpt", head_me, col, parent=head)

    # Crisp Curved Row of Micro-Brick Ivory Teeth + 1 Detachable Loose Tooth!
    tooth_coords = [
        (-0.105, -0.24, False), (-0.092, -0.32, False), (-0.052, -0.39, True),
        (0.052, -0.39, False), (0.092, -0.32, False), (0.105, -0.24, False),
        (0.0, -0.41, False),
    ]
    loose_tooth = None
    for ti, (tx, ty, is_loose) in enumerate(tooth_coords):
        t_obj = place_brick(
            col, "cheese", "soft_ivory", gx=tx / P, gy=ty / P, gp=0.012 / PLATE_H,
            sx=1, sy=1, plates=2, studs=False, rot_x_deg=180.0, scale=(0.36, 0.36, 0.62),
            parent=head, name="TRex_LooseTooth" if is_loose else f"TRexToothU_{ti}",
        )
        if is_loose:
            loose_tooth = t_obj
    assert loose_tooth is not None

    # Hinged Sculpted Lower Jaw + Soft Peach Tongue + Lower Teeth!
    jaw = _new_empty("TRex_Jaw", col, loc=(0.0, -0.02, 0.01), parent=head)

    def eval_jaw(x: float, y: float, z: float) -> str | None:
        d = sdf_capsule((x, y, z), (0.0, -0.02, -0.045), (0.0, -0.32, -0.045), 0.125, 0.075)
        if d <= 0.0 and z <= 0.005:
            if z > -0.025 and abs(x) < 0.068 and -0.29 < y < -0.06:
                return "peach_pink"
            return "warm_cream" if z < -0.075 else "sage_green"
        return None

    jaw_me, _ = sculpt_part_from_sdf("TRex_Jaw_Micro", (-0.16, -0.42, -0.14), (0.16, 0.06, 0.02), eval_jaw, pitch=0.024, plate_h=0.019, add_studs=True)
    link_sculpt_object("TRex_Jaw_Sculpt", jaw_me, col, parent=jaw)
    for ti, (tx, ty) in enumerate([(-0.075, -0.25), (-0.042, -0.34), (0.042, -0.34), (0.075, -0.25)]):
        place_brick(col, "cheese", "soft_ivory", gx=tx / P, gy=ty / P, gp=0.0, sx=1, sy=1, plates=2, studs=False, rot_z_deg=180.0, scale=(0.32, 0.32, 0.52), parent=jaw, name=f"TRexToothL_{ti}")

    # --- 4. Expressive Eyes + Animated Eyelid Blink + 6 Swappable Brow Expressions! ---
    expressions: dict[str, list[bpy.types.Object]] = {}
    blink_lids: list[bpy.types.Object] = []

    # Shared blink eyelids sitting right over eye sockets (scale.z animates 0 -> 1 for natural blinking!)
    for sx_sign, tag in ((1, "L"), (-1, "R")):
        bl = _new_empty(f"TRex_Blink_{tag}", col, loc=(sx_sign * 0.126, -0.145, 0.175), parent=head)
        bl.rotation_euler = (0.0, 0.0, math.radians(sx_sign * 20.0))
        place_brick(col, "tile", "sage_green", gx=0, gy=-0.16, gp=0, sx=2, sy=1, plates=1, studs=False, rot_x_deg=90.0, scale=(0.68, 0.65, 0.8), parent=bl, name=f"BlinkTile_{tag}")
        bl.scale = Vector((1.0, 1.0, 0.01))
        blink_lids.append(bl)

    def _build_eye_pair(expr_key, brow_l, brow_r, bdz_l, bdz_r, esc=1.0, psc=1.0, pdz=0.0, pdx=0.0, lid_drop=0.0, red_tint=False):
        grp = _new_empty(f"TRex_Expr_{expr_key}", col, loc=(0, 0, 0), parent=head)
        for sx_sign, tag, brot, bdz in ((1, "L", brow_l, bdz_l), (-1, "R", brow_r, bdz_r)):
            sock = _new_empty(f"Sock_{expr_key}_{tag}", col, loc=(sx_sign * 0.122, -0.148, 0.172), parent=grp)
            sock.rotation_euler = (0.0, 0.0, math.radians(sx_sign * 20.0))
            place_brick(col, "round", "coral_red" if red_tint else "soft_ivory", gx=0, gy=0, gp=0, sx=2, sy=2, plates=1, studs=False, rot_x_deg=90, scale=(0.64 * esc, 0.64 * esc, 0.8), parent=sock, name=f"EyeW_{expr_key}_{tag}")
            if red_tint:
                place_brick(col, "round", "soft_ivory", gx=0, gy=-0.10, gp=0, sx=2, sy=2, plates=1, studs=False, rot_x_deg=90, scale=(0.50 * esc, 0.50 * esc, 0.8), parent=sock, name=f"EyeInW_{expr_key}_{tag}")
            place_brick(col, "round", "soft_charcoal", gx=pdx * sx_sign, gy=-0.20, gp=pdz, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.66 * psc, 0.66 * psc, 0.9), parent=sock, name=f"Pupil_{expr_key}_{tag}")
            place_brick(col, "round", "soft_ivory", gx=pdx * sx_sign + 0.12, gy=-0.30, gp=pdz + 0.18, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.20, 0.20, 0.7), parent=sock, name=f"Glint_{expr_key}_{tag}")
            if lid_drop > 0.0:
                place_brick(col, "tile", "sage_green", gx=0, gy=-0.24, gp=0.85 - lid_drop, sx=2, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.68, 0.60, 0.85), parent=sock, name=f"SmugLid_{expr_key}_{tag}")
            brow_p = _new_empty(f"Brow_{expr_key}_{tag}", col, loc=(0.0, -0.024, 0.052 + bdz * 0.024), parent=sock)
            brow_p.rotation_euler = (0.0, math.radians(brot), 0.0)
            place_brick(col, "brick", "soft_charcoal", gx=0, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.76, 0.42, 0.8), parent=brow_p, name=f"BrowT_{expr_key}_{tag}")
        return [grp]

    expressions["fierce"] = _build_eye_pair("fierce", -20, 20, -0.1, -0.1, 1.0, 1.05)
    expressions["confused"] = _build_eye_pair("confused", 18, -8, 0.55, -0.2, 1.0, 0.85, pdx=-0.12)
    expressions["shock"] = _build_eye_pair("shock", 18, -18, 0.70, 0.70, 1.18, 0.58)
    expressions["angry"] = _build_eye_pair("angry", -30, 30, -0.3, -0.3, 1.06, 0.82, red_tint=True)
    expressions["smug"] = _build_eye_pair("smug", 14, -6, 0.40, 0.12, 1.0, 0.95, lid_drop=0.52)
    expressions["doom"] = _build_eye_pair("doom", 26, -26, 0.65, 0.65, 1.16, 0.66, pdz=0.35)

    eye_pops = {}
    for sx_sign, tag in ((1, "L"), (-1, "R")):
        ep = _new_empty(f"TRex_EyePop_{tag}", col, loc=(sx_sign * 0.122, -0.18, 0.172), parent=head)
        place_brick(col, "round", "soft_ivory", gx=0, gy=0, gp=0, sx=2, sy=2, plates=2, studs=False, rot_x_deg=90, scale=(0.75, 0.75, 0.9), parent=ep, name=f"EyePopW_{tag}")
        place_brick(col, "round", "soft_charcoal", gx=0, gy=-0.42, gp=0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.52, 0.52, 0.9), parent=ep, name=f"EyePopP_{tag}")
        eye_pops[tag] = ep

    # --- 5. Hilarious Tiny 2-Stud Arms + Detailed LEGO Robot Grabber Claws (S07) ---
    arms, claws = {}, {}
    for tag, sx_sign in (("L", 1), ("R", -1)):
        arm_piv = _new_empty(f"TRex_Arm_{tag}", col, loc=(sx_sign * 0.165, -0.19, 0.21), parent=body)
        place_brick(col, "brick", "moss_green", gx=0, gy=-0.35, gp=-0.5, sx=1, sy=1, plates=2, studs=True, scale=(0.68, 0.68, 0.75), parent=arm_piv, name=f"TRexArmBase_{tag}")
        place_brick(col, "brick", "sage_green", gx=0, gy=-1.05, gp=-0.5, sx=1, sy=2, plates=1, studs=True, scale=(0.62, 0.68, 0.75), parent=arm_piv, name=f"TRexArmFore_{tag}")
        place_brick(col, "cheese", "soft_ivory", gx=-0.20, gy=-1.80, gp=-0.5, sx=1, sy=1, plates=1, studs=False, rot_z_deg=180, scale=(0.35, 0.55, 0.65), parent=arm_piv, name=f"TRexHandClawA_{tag}")
        place_brick(col, "cheese", "soft_ivory", gx=0.20, gy=-1.80, gp=-0.5, sx=1, sy=1, plates=1, studs=False, rot_z_deg=180, scale=(0.35, 0.55, 0.65), parent=arm_piv, name=f"TRexHandClawB_{tag}")
        arms[tag] = arm_piv

        claw_root = _new_empty(f"TRex_RobotClaw_{tag}", col, loc=(0.0, -0.12, -0.01), parent=arm_piv)
        place_brick(col, "brick", "butter_yellow", gx=0, gy=-0.5, gp=-1, sx=2, sy=2, plates=3, studs=True, scale=(0.75, 0.75, 0.78), parent=claw_root, name=f"ClawCuff_{tag}")
        for seg in range(4):
            cn = "metallic_silver" if seg % 2 == 0 else "slate_soft"
            place_brick(col, "brick", cn, gx=0, gy=-2.0 - seg * 1.9, gp=-0.5, sx=1, sy=2, plates=2, studs=True, scale=(0.82, 0.95, 0.82), parent=claw_root, name=f"ClawArmSeg_{tag}_{seg}")
        place_brick(col, "brick", "coral_red", gx=0, gy=-9.8, gp=-1, sx=3, sy=1, plates=3, studs=True, scale=(0.85, 0.85, 0.85), parent=claw_root, name=f"ClawWrist_{tag}")
        place_brick(col, "brick", "butter_yellow", gx=-1.05, gy=-11.2, gp=-1, sx=1, sy=3, plates=2, studs=True, scale=(0.82, 0.90, 0.82), parent=claw_root, name=f"ClawJawOut_{tag}")
        place_brick(col, "brick", "butter_yellow", gx=1.05, gy=-11.2, gp=-1, sx=1, sy=3, plates=2, studs=True, scale=(0.82, 0.90, 0.82), parent=claw_root, name=f"ClawJawIn_{tag}")
        place_brick(col, "cheese", "soft_ivory", gx=-0.70, gy=-12.5, gp=-1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=-90, scale=(0.8, 0.8, 0.8), parent=claw_root, name=f"ClawTipOut_{tag}")
        place_brick(col, "cheese", "soft_ivory", gx=0.70, gy=-12.5, gp=-1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=90, scale=(0.8, 0.8, 0.8), parent=claw_root, name=f"ClawTipIn_{tag}")
        claws[tag] = claw_root

    # --- 6. Sculpted 5-Segment Tapered Organic Dino Tail (+Y) ---
    tail_segs = []
    t_parent = body
    t_specs = [
        (0.0, 0.20, 0.02, 0.20, 0.13, 0.105),
        (0.0, 0.19, 0.00, 0.20, 0.105, 0.082),
        (0.0, 0.19, 0.00, 0.19, 0.082, 0.062),
        (0.0, 0.18, 0.00, 0.18, 0.062, 0.042),
        (0.0, 0.17, 0.00, 0.18, 0.042, 0.022),
    ]
    for ti, (lx, ly, lz, length, r0, r1) in enumerate(t_specs):
        t_piv = _new_empty(f"TRex_Tail_{ti}", col, loc=(lx, ly, lz), parent=t_parent)

        def _make_tail_eval(L: float, ra: float, rb: float):
            def _ev(x: float, y: float, z: float) -> str | None:
                d = sdf_capsule((x, y, z), (0.0, 0.0, 0.0), (0.0, L, 0.01), ra, rb)
                if d <= 0.0:
                    if z < -ra * 0.35:
                        return "warm_cream"
                    if z > ra * 0.55 and abs(x) < 0.032:
                        return "moss_green"
                    return "sage_green"
                return None
            return _ev

        t_me, _ = sculpt_part_from_sdf(
            f"TRex_TailSeg_Micro_{ti}",
            (-r0 - 0.02, -0.02, -r0 - 0.02),
            (r0 + 0.02, length + 0.04, r0 + 0.04),
            _make_tail_eval(length, r0, r1),
            pitch=0.026,
            plate_h=0.020,
            add_studs=True,
        )
        link_sculpt_object(f"TRex_TailMesh_{ti}", t_me, col, parent=t_piv)
        tail_segs.append(t_piv)
        t_parent = t_piv

    trex = {
        "root": root,
        "body": body,
        "neck": neck,
        "head": head,
        "jaw": jaw,
        "loose_tooth": loose_tooth,
        "arm_l": arms["L"],
        "arm_r": arms["R"],
        "claw_l": claws["L"],
        "claw_r": claws["R"],
        "leg_l": legs["L"],
        "leg_r": legs["R"],
        "knee_l": knees["L"],
        "knee_r": knees["R"],
        "tail_segs": tail_segs,
        "expressions": expressions,
        "blink_lids": blink_lids,
        "eye_pop_l": eye_pops["L"],
        "eye_pop_r": eye_pops["R"],
    }
    set_trex_expression(trex, "fierce")
    _set_vis_recursive(eye_pops["L"], False)
    _set_vis_recursive(eye_pops["R"], False)
    return trex


def _build_chicken_v3(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Sculpt an adorable, plump, rounded realistic micro-brick LEGO Chicken + Deal-With-It Shades!"""
    root = _new_empty("Chicken_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    body = _new_empty("Chicken_Body", col, loc=(0.0, 0.0, 0.085), parent=root)

    leg_l = _new_empty("Chicken_LegL", col, loc=(0.042, 0.0, 0.085), parent=root)
    leg_r = _new_empty("Chicken_LegR", col, loc=(-0.042, 0.0, 0.085), parent=root)
    for lp, tag in ((leg_l, "L"), (leg_r, "R")):
        place_brick(col, "round", "soft_orange", gx=0, gy=0, gp=-2.3, sx=1, sy=1, plates=3, studs=False, scale=(0.38, 0.38, 0.85), parent=lp, name=f"ChkLeg_{tag}")
        place_brick(col, "brick", "soft_orange", gx=0, gy=-0.30, gp=-2.7, sx=1, sy=2, plates=1, studs=True, scale=(0.65, 0.72, 0.75), parent=lp, name=f"ChkFoot_{tag}")

    # Rounded plump micro-brick chicken body + upturned tail feathers!
    def eval_chk_body(x: float, y: float, z: float) -> str | None:
        d_b = sdf_ellipsoid((x, y, z), (0.0, 0.01, 0.075), (0.095, 0.135, 0.088))
        d_tail = sdf_capsule((x, y, z), (0.0, 0.10, 0.09), (0.0, 0.19, 0.185), 0.055, 0.024)
        d = smin(d_b, d_tail, 0.04)
        return "soft_ivory" if d <= 0.0 else None

    cb_me, _ = sculpt_part_from_sdf("Chicken_Body_Micro", (-0.12, -0.14, -0.02), (0.12, 0.23, 0.22), eval_chk_body, pitch=0.020, plate_h=0.016, add_studs=True)
    link_sculpt_object("Chicken_Body_Sculpt", cb_me, col, parent=body)

    wing_l = _new_empty("Chicken_WingL", col, loc=(0.092, 0.01, 0.085), parent=body)
    wing_r = _new_empty("Chicken_WingR", col, loc=(-0.092, 0.01, 0.085), parent=body)
    place_brick(col, "tile", "warm_cream", gx=0.15, gy=0.15, gp=-1.0, sx=1, sy=2, plates=2, studs=False, scale=(0.42, 0.85, 0.80), parent=wing_l, name="ChkWingL")
    place_brick(col, "tile", "warm_cream", gx=-0.15, gy=0.15, gp=-1.0, sx=1, sy=2, plates=2, studs=False, scale=(0.42, 0.85, 0.80), parent=wing_r, name="ChkWingR")

    head = _new_empty("Chicken_Head", col, loc=(0.0, -0.095, 0.125), parent=body)

    def eval_chk_head(x: float, y: float, z: float) -> str | None:
        d_h = sdf_ellipsoid((x, y, z), (0.0, 0.0, 0.068), (0.075, 0.078, 0.076))
        # Cute scalloped coral_red comb on top
        d_c1 = sdf_ellipsoid((x, y, z), (0.0, -0.02, 0.155), (0.022, 0.032, 0.034))
        d_c2 = sdf_ellipsoid((x, y, z), (0.0, 0.03, 0.148), (0.020, 0.030, 0.030))
        if min(d_c1, d_c2) <= 0.0:
            return "coral_red"
        # Cute red wattle under beak
        if sdf_ellipsoid((x, y, z), (0.0, -0.085, 0.025), (0.024, 0.022, 0.024)) <= 0.0:
            return "coral_red"
        return "soft_ivory" if d_h <= 0.0 else None

    ch_me, _ = sculpt_part_from_sdf("Chicken_Head_Micro", (-0.09, -0.11, -0.02), (0.09, 0.09, 0.20), eval_chk_head, pitch=0.018, plate_h=0.015, add_studs=True)
    link_sculpt_object("Chicken_Head_Sculpt", ch_me, col, parent=head)

    beak = _new_empty("Chicken_Beak", col, loc=(0.0, -0.078, 0.058), parent=head)
    place_brick(col, "cheese", "butter_yellow", gx=0, gy=-0.42, gp=0.1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=180, scale=(0.68, 0.90, 0.72), parent=beak, name="ChkBeakTop")
    place_brick(col, "tile", "soft_orange", gx=0, gy=-0.38, gp=-0.4, sx=1, sy=1, plates=1, studs=False, scale=(0.58, 0.75, 0.70), parent=beak, name="ChkBeakBot")

    for sx_sign, tag in ((1, "L"), (-1, "R")):
        place_brick(col, "round", "soft_ivory", gx=sx_sign * 0.56, gy=-0.88, gp=2.6, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.62, 0.62, 0.75), parent=head, name=f"ChkEyeW_{tag}")
        place_brick(col, "round", "soft_charcoal", gx=sx_sign * 0.56, gy=-1.00, gp=2.6, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.35, 0.35, 0.85), parent=head, name=f"ChkEyeP_{tag}")

    eyebrow_smug = _new_empty("Chicken_SmugBrow", col, loc=(0.0, -0.088, 0.105), parent=head)
    place_brick(col, "tile", "soft_charcoal", gx=0, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.82, 0.30, 0.80), parent=eyebrow_smug, name="ChkBrowTile")

    shades = _new_empty("Chicken_Shades", col, loc=(0.0, -0.092, 0.082), parent=head)
    place_brick(col, "tile", "soft_charcoal", gx=-0.52, gy=0, gp=0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.78, 0.52, 0.8), parent=shades, name="ChkShadeL")
    place_brick(col, "tile", "soft_charcoal", gx=0.52, gy=0, gp=0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.78, 0.52, 0.8), parent=shades, name="ChkShadeR")
    place_brick(col, "tile", "soft_charcoal", gx=0.0, gy=0, gp=0.08, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.45, 0.22, 0.7), parent=shades, name="ChkShadeBridge")
    place_brick(col, "tile", "soft_ivory", gx=-0.62, gy=-0.06, gp=0.08, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.20, 0.18, 0.65), parent=shades, name="ChkShadeGlintL")
    place_brick(col, "tile", "soft_ivory", gx=0.40, gy=-0.06, gp=0.08, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.20, 0.18, 0.65), parent=shades, name="ChkShadeGlintR")
    _set_vis_recursive(shades, False)

    return {
        "root": root, "body": body, "head": head, "beak": beak,
        "wing_l": wing_l, "wing_r": wing_r, "leg_l": leg_l, "leg_r": leg_r,
        "eyebrow_smug": eyebrow_smug, "shades": shades,
    }


def _build_roblox_noob_v3(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Micro-Brick Sculpted Soft Pastel Roblox Noob Courier (uniform fine LEGO scale!)."""
    root = _new_empty("Noob_Root", col, loc=(0, 0, 0), parent=plateau_parent)

    def eval_leg(x: float, y: float, z: float) -> str | None:
        d = sdf_box((x, y, z), (0.0, 0.0, -0.125), (0.056, 0.060, 0.120), rad=0.012)
        if d <= 0.0:
            return "moss_green" if z < -0.21 else "sage_green"
        return None

    def eval_torso(x: float, y: float, z: float) -> str | None:
        d = sdf_box((x, y, z), (0.0, 0.0, 0.130), (0.126, 0.068, 0.125), rad=0.014)
        if d <= 0.0:
            if y < -0.055 and 0.02 < x < 0.08 and 0.14 < z < 0.19:
                return "butter_yellow"
            return "powder_blue"
        return None

    def eval_arm(x: float, y: float, z: float) -> str | None:
        d = sdf_box((x, y, z), (0.0, 0.0, -0.115), (0.044, 0.054, 0.115), rad=0.012)
        return "butter_yellow" if d <= 0.0 else None

    leg_me, _ = sculpt_part_from_sdf("NoobLeg_Micro", (-0.08, -0.08, -0.26), (0.08, 0.08, 0.02), eval_leg, pitch=0.024, plate_h=0.018, add_studs=True)
    tor_me, _ = sculpt_part_from_sdf("NoobTorso_Micro", (-0.15, -0.09, -0.01), (0.15, 0.09, 0.27), eval_torso, pitch=0.024, plate_h=0.018, add_studs=True)
    arm_me, _ = sculpt_part_from_sdf("NoobArm_Micro", (-0.07, -0.08, -0.25), (0.07, 0.08, 0.02), eval_arm, pitch=0.024, plate_h=0.018, add_studs=True)

    leg_l = _new_empty("Noob_LegL", col, loc=(0.068, 0.0, 0.255), parent=root)
    leg_r = _new_empty("Noob_LegR", col, loc=(-0.068, 0.0, 0.255), parent=root)
    link_sculpt_object("NoobLegSculpt_L", leg_me, col, parent=leg_l)
    link_sculpt_object("NoobLegSculpt_R", leg_me, col, parent=leg_r)

    body = _new_empty("Noob_Body", col, loc=(0.0, 0.0, 0.255), parent=root)
    link_sculpt_object("NoobTorsoSculpt", tor_me, col, parent=body)

    arm_l = _new_empty("Noob_ArmL", col, loc=(0.185, 0.0, 0.235), parent=body)
    arm_r = _new_empty("Noob_ArmR", col, loc=(-0.185, 0.0, 0.235), parent=body)
    link_sculpt_object("NoobArmSculpt_L", arm_me, col, parent=arm_l)
    link_sculpt_object("NoobArmSculpt_R", arm_me, col, parent=arm_r)

    # Rounded friendly Roblox LEGO head sculpted from micro-bricks!
    head = _new_empty("Noob_Head", col, loc=(0.0, 0.0, 0.265), parent=body)
    def eval_noob_head(x: float, y: float, z: float) -> str | None:
        d = sdf_box((x, y, z), (0.0, 0.0, 0.095), (0.072, 0.072, 0.072), rad=0.028)
        return "butter_yellow" if d <= 0.0 else None

    nh_me, _ = sculpt_part_from_sdf("NoobHead_Micro", (-0.12, -0.12, 0.0), (0.12, 0.12, 0.21), eval_noob_head, pitch=0.020, plate_h=0.016, add_studs=True)
    link_sculpt_object("NoobHead_Sculpt", nh_me, col, parent=head)
    place_brick(col, "round", "soft_charcoal", gx=-0.46, gy=-1.26, gp=3.8, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.42, 0.42, 0.8), parent=head, name="NoobEyeR")
    place_brick(col, "round", "soft_charcoal", gx=0.46, gy=-1.26, gp=3.8, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.42, 0.42, 0.8), parent=head, name="NoobEyeL")
    place_brick(col, "tile", "soft_charcoal", gx=0, gy=-1.26, gp=1.9, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(1.05, 0.26, 0.8), parent=head, name="NoobSmileMid")
    place_brick(col, "tile", "soft_charcoal", gx=-0.58, gy=-1.26, gp=2.2, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.30, 0.30, 0.8), parent=head, name="NoobSmileR")
    place_brick(col, "tile", "soft_charcoal", gx=0.58, gy=-1.26, gp=2.2, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.30, 0.30, 0.8), parent=head, name="NoobSmileL")

    cap = _new_empty("Noob_Cap", col, loc=(0.0, 0.0, 0.195), parent=head)
    def eval_cap(x: float, y: float, z: float) -> str | None:
        d_cr = sdf_ellipsoid((x, y, z), (0.0, 0.0, 0.025), (0.105, 0.105, 0.055))
        d_vis = sdf_box((x, y, z), (0.0, -0.105, 0.010), (0.088, 0.055, 0.012), rad=0.004)
        if z >= 0.0 and min(d_cr, d_vis) <= 0.0:
            if y < -0.075 and abs(x) < 0.04 and z > 0.025:
                return "soft_ivory"
            return "coral_red"
        return None
    cap_me, _ = sculpt_part_from_sdf("NoobCap_Micro", (-0.12, -0.18, 0.0), (0.12, 0.12, 0.09), eval_cap, pitch=0.020, plate_h=0.016, add_studs=True)
    link_sculpt_object("NoobCap_Sculpt", cap_me, col, parent=cap)

    return {"root": root, "body": body, "head": head, "arm_l": arm_l, "arm_r": arm_r, "leg_l": leg_l, "leg_r": leg_r, "cap": cap}


def _build_props_and_animals_v3(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Realistic Micro-Brick Apple, Skateboard, COD Box, Flaming Meteor, Birds, Frog, Butterflies & Soft Stud Pool."""
    # 1. REAL Rounded Micro-Brick Apple (dimpled top, curved brown stem & green leaf!)
    apple = _new_empty("LegoApple_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    def eval_apple(x: float, y: float, z: float) -> str | None:
        # Stem & cute curved leaf at top
        if sdf_capsule((x, y, z), (0.0, 0.0, 0.125), (0.015, 0.0, 0.175), 0.012, 0.009) <= 0.0:
            return "warm_walnut"
        if sdf_ellipsoid((x, y, z), (0.048, 0.0, 0.158), (0.042, 0.020, 0.014)) <= 0.0:
            return "meadow_green"
        # Classic plump apple silhouette (two subtly lobed sides + top dimple)
        r_xy = math.hypot(x, y)
        dimple = 0.022 * math.exp(-((r_xy / 0.035) ** 2)) if z > 0.08 else 0.0
        d = sdf_ellipsoid((x, y, z + dimple), (0.0, 0.0, 0.072), (0.082, 0.082, 0.074))
        return "coral_red" if (d <= 0.0 and z >= 0.0) else None

    ap_me, _ = sculpt_part_from_sdf("Apple_Micro", (-0.10, -0.10, 0.0), (0.10, 0.10, 0.19), eval_apple, pitch=0.016, plate_h=0.014, add_studs=True)
    link_sculpt_object("Apple_Sculpt", ap_me, col, parent=apple)

    # 2. Snap-Build Skateboard (soft pastel red/yellow/blue + centered wheels!)
    skate_root = _new_empty("Skateboard_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    w_gp = (P * 0.46) / PLATE_H
    skate_specs = [
        ("wheel", "soft_charcoal", -1.25, -1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_FR"),
        ("wheel", "soft_charcoal", 1.25, -1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_FL"),
        ("wheel", "soft_charcoal", -1.25, 1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_BR"),
        ("wheel", "soft_charcoal", 1.25, 1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_BL"),
        ("brick", "metallic_silver", 0.0, -1.6, 1.1, 2, 1, 1, True, 0.0, "SkateTruck_F"),
        ("brick", "metallic_silver", 0.0, 1.6, 1.1, 2, 1, 1, True, 0.0, "SkateTruck_B"),
        ("brick", "coral_red", 0.0, 0.0, 2.0, 2, 4, 1, True, 0.0, "SkateDeckBase"),
        ("slope45", "butter_yellow", 0.0, -2.5, 2.0, 2, 1, 1, False, 180.0, "SkateNose"),
        ("slope45", "butter_yellow", 0.0, 2.5, 2.0, 2, 1, 1, False, 0.0, "SkateTail"),
        ("tile", "powder_blue", 0.0, 0.0, 3.0, 1, 4, 1, False, 0.0, "SkateStripe"),
        ("round", "butter_yellow", -0.6, -1.5, 3.0, 1, 1, 1, True, 0.0, "SkateStudL"),
        ("round", "butter_yellow", 0.6, 1.5, 3.0, 1, 1, 1, True, 0.0, "SkateStudR"),
    ]
    skate_parts = []
    for kd, cn, gx, gy, gp, sx, sy, pl, st, rz, nm in skate_specs:
        obj = place_brick(col, kd, cn, gx, gy, gp, sx, sy, pl, st, rot_z_deg=rz, parent=skate_root, name=nm)
        obj["assembled_loc"] = list(obj.location)
        obj["assembled_rot"] = list(obj.rotation_euler)
        skate_parts.append(obj)

    # 3. COD Package Box (warm sand kraft cardboard + cream tape + coral label!)
    cod_box = _new_empty("LegoCODBox_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    place_brick(col, "brick", "soft_sand", gx=0, gy=0, gp=0, sx=3, sy=3, plates=6, studs=True, parent=cod_box, name="CODBoxMain")
    place_brick(col, "tile", "soft_ivory", gx=0, gy=0, gp=6, sx=1, sy=3, plates=1, studs=False, parent=cod_box, name="CODTapeTop")
    place_brick(col, "tile", "coral_red", gx=-0.6, gy=-1.52, gp=3.5, sx=1, sy=1, plates=2, studs=False, rot_x_deg=90, scale=(0.85, 0.7, 0.8), parent=cod_box, name="CODLabelFront")
    place_brick(col, "tile", "soft_ivory", gx=0.6, gy=-1.52, gp=3.5, sx=1, sy=1, plates=2, studs=False, rot_x_deg=90, scale=(0.85, 0.7, 0.8), parent=cod_box, name="CODBarcode")

    # 4. Sculpted Organic Cratered Micro-Brick Meteor (splits into 2 rounded halves!) + Soft Amber Flames
    meteor_root = _new_empty("LegoMeteor_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    shell_l = _new_empty("Meteor_ShellL", col, loc=(0, 0, 0), parent=meteor_root)
    shell_r = _new_empty("Meteor_ShellR", col, loc=(0, 0, 0), parent=meteor_root)

    def _make_half_meteor(sign_x: float):
        def _ev(x: float, y: float, z: float) -> str | None:
            if x * sign_x < 0.0:
                return None
            # Lumpy rocky asteroid sphere with crater indents
            r = math.hypot(x, y, z - 0.34)
            wob = 0.05 * math.sin(x * 9.0) * math.cos(y * 8.0)
            if r + wob <= 0.40:
                if abs(r - 0.37) < 0.035 and z < 0.25:
                    return "trans_amber"
                return "stone_warm" if (int((x + z) * 16) % 3 == 0) else "slate_soft"
            return None
        return _ev

    ml_me, _ = sculpt_part_from_sdf("MeteorHalfL_Micro", (0.0, -0.46, -0.10), (0.46, 0.46, 0.78), _make_half_meteor(1.0), pitch=0.044, plate_h=0.034, add_studs=True)
    mr_me, _ = sculpt_part_from_sdf("MeteorHalfR_Micro", (-0.46, -0.46, -0.10), (0.0, 0.46, 0.78), _make_half_meteor(-1.0), pitch=0.044, plate_h=0.034, add_studs=True)
    link_sculpt_object("MeteorHalfL_Sculpt", ml_me, col, parent=shell_l)
    link_sculpt_object("MeteorHalfR_Sculpt", mr_me, col, parent=shell_r)

    fire_root = _new_empty("Meteor_FireTail", col, loc=(0.0, 0.0, 0.68), parent=meteor_root)
    fire_studs = []
    for fi in range(16):
        ang = fi * (2.0 * math.pi / 8.0)
        tier = fi // 8
        r = 1.6 if tier == 0 else 2.8
        f_obj = place_brick(col, "cone" if fi % 2 == 0 else "round", "trans_gold" if fi % 2 == 0 else "trans_amber", gx=r * math.cos(ang), gy=r * math.sin(ang), gp=tier * 3.0 + (fi % 3) * 1.5, sx=1, sy=1, plates=3, studs=True, scale=(1.7, 1.7, 2.5), parent=fire_root, name=f"MeteorFire_{fi}")
        fire_studs.append(f_obj)

    # 5. Cute Sculpted Background LEGO Animals (2 Round Birds, 1 Plump Frog, 2 Pastel Butterflies)
    birds = []
    for bi, (mc, bc) in enumerate([("powder_blue", "soft_ivory"), ("coral_red", "butter_yellow")]):
        b_root = _new_empty(f"LegoBird_{bi}", col, loc=(0, 0, 0), parent=plateau_parent)
        def _make_bird(c1: str, c2: str):
            def _ev(x: float, y: float, z: float) -> str | None:
                d = smin(sdf_ellipsoid((x, y, z), (0.0, 0.0, 0.048), (0.046, 0.068, 0.046)), sdf_ellipsoid((x, y, z), (0.0, -0.042, 0.088), (0.036, 0.036, 0.036)), 0.02)
                if d <= 0.0:
                    return c2 if z < 0.04 else c1
                return None
            return _ev
        b_me, _ = sculpt_part_from_sdf(f"Bird_Micro_{bi}", (-0.06, -0.09, 0.0), (0.06, 0.08, 0.13), _make_bird(mc, bc), pitch=0.016, plate_h=0.014, add_studs=True)
        link_sculpt_object(f"BirdSculpt_{bi}", b_me, col, parent=b_root)
        place_brick(col, "cheese", "soft_orange", gx=0, gy=-1.1, gp=2.6, sx=1, sy=1, plates=1, studs=False, rot_z_deg=180, scale=(0.45, 0.65, 0.65), parent=b_root, name=f"BirdBeak_{bi}")
        wl = _new_empty(f"BirdWingL_{bi}", col, loc=(0.045, 0, 0.055), parent=b_root)
        wr = _new_empty(f"BirdWingR_{bi}", col, loc=(-0.045, 0, 0.055), parent=b_root)
        place_brick(col, "tile", mc, gx=0.65, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, scale=(0.8, 0.8, 0.8), parent=wl, name=f"BirdWL_{bi}")
        place_brick(col, "tile", mc, gx=-0.65, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, scale=(0.8, 0.8, 0.8), parent=wr, name=f"BirdWR_{bi}")
        birds.append({"root": b_root, "wing_l": wl, "wing_r": wr})

    # Cute Rounded Frog
    f_root = _new_empty("LegoFrog_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    def eval_frog(x: float, y: float, z: float) -> str | None:
        d = sdf_ellipsoid((x, y, z), (0.0, 0.0, 0.050), (0.088, 0.095, 0.056))
        if d <= 0.0 and z >= 0.0:
            return "warm_cream" if z < 0.025 else "meadow_green"
        return None
    fg_me, _ = sculpt_part_from_sdf("Frog_Micro", (-0.10, -0.11, 0.0), (0.10, 0.11, 0.12), eval_frog, pitch=0.018, plate_h=0.015, add_studs=True)
    link_sculpt_object("Frog_Sculpt", fg_me, col, parent=f_root)
    for sx_s, tag in ((-1, "R"), (1, "L")):
        place_brick(col, "round", "soft_ivory", gx=sx_s * 0.55, gy=-0.55, gp=2.8, sx=1, sy=1, plates=1, studs=True, scale=(0.68, 0.68, 1.0), parent=f_root, name=f"FrogEye_{tag}")
        place_brick(col, "round", "soft_charcoal", gx=sx_s * 0.55, gy=-0.78, gp=3.1, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.32, 0.32, 0.8), parent=f_root, name=f"FrogPupil_{tag}")

    butterflies = []
    for fi, wc in enumerate(["soft_orange", "lavender"]):
        bf_root = _new_empty(f"LegoButterfly_{fi}", col, loc=(0, 0, 0), parent=plateau_parent)
        place_brick(col, "brick", "soft_charcoal", gx=0, gy=0, gp=0, sx=1, sy=2, plates=1, studs=False, scale=(0.40, 0.78, 0.65), parent=bf_root, name=f"BfBody_{fi}")
        wl = _new_empty(f"BfWingL_{fi}", col, loc=(0.015, 0, 0.01), parent=bf_root)
        wr = _new_empty(f"BfWingR_{fi}", col, loc=(-0.015, 0, 0.01), parent=bf_root)
        place_brick(col, "tile", wc, gx=0.65, gy=0, gp=0, sx=1, sy=2, plates=1, studs=False, scale=(0.85, 0.85, 0.8), parent=wl, name=f"BfWL_{fi}")
        place_brick(col, "tile", wc, gx=-0.65, gy=0, gp=0, sx=1, sy=2, plates=1, studs=False, scale=(0.85, 0.85, 0.8), parent=wr, name=f"BfWR_{fi}")
        butterflies.append({"root": bf_root, "wing_l": wl, "wing_r": wr})

    # 6. Soft Pastel 3D Signs (? & !) + Soft Stud Scatter Pool
    mark_q = _new_empty("Sign_Question", col, loc=(0, 0, 0), parent=plateau_parent)
    for qi, (qx, qz) in enumerate([(0, 0), (0, 2.5), (0.8, 3.5), (1.0, 4.8), (0.2, 5.8), (-0.8, 5.8), (-1.2, 4.8)]):
        place_brick(col, "brick", "butter_yellow", gx=qx, gy=0, gp=qz, sx=1, sy=1, plates=2, studs=True, scale=(0.75, 0.75, 0.75), parent=mark_q, name=f"QBrick_{qi}")

    mark_e = _new_empty("Sign_Exclaim", col, loc=(0, 0, 0), parent=plateau_parent)
    for ei, ez in enumerate([0, 2.4, 4.2, 6.0]):
        place_brick(col, "brick", "coral_red", gx=0, gy=0, gp=ez, sx=1, sy=1, plates=2, studs=True, scale=(0.75, 0.75, 0.75), parent=mark_e, name=f"EBrick_{ei}")

    stud_pool = []
    pool_colors = [
        *["soft_sand", "warm_cream", "soft_ivory", "stone_warm"] * 4,
        *["coral_red", "soft_orange", "butter_yellow"] * 4,
        *["butter_yellow", "coral_red", "sage_green", "powder_blue", "peach_pink", "soft_ivory", "lavender"] * 4,
        *["soft_ivory", "trans_aqua", "trans_clear", "cloud_cream"] * 7,
    ]
    for si, sc in enumerate(pool_colors):
        st = place_brick(col, "round" if si % 4 != 0 else "brick", sc, gx=0, gy=0, gp=-30, sx=1, sy=1, plates=1, studs=True, scale=(0.92, 0.92, 0.92), parent=plateau_parent, name=f"ScatterStud_{si:02d}")
        stud_pool.append(st)

    return {
        "apple": apple,
        "skateboard": {"root": skate_root, "parts": skate_parts},
        "cod_box": cod_box,
        "meteor": {"root": meteor_root, "shell_l": shell_l, "shell_r": shell_r, "fire_root": fire_root, "fire_studs": fire_studs},
        "birds": birds,
        "frog": {"root": f_root},
        "butterflies": butterflies,
        "mark_question": mark_q,
        "mark_exclaim": mark_e,
        "stud_pool": stud_pool,
    }


def build_all_characters_v3(plateau_parent: bpy.types.Object) -> dict:
    """Build all V3 Micro-Brick Realistic Sculpted Characters & Props."""
    char_col = _new_collection("LEGO_Characters_Props")
    trex = _build_trex_v3(char_col, plateau_parent)
    chicken = _build_chicken_v3(char_col, plateau_parent)
    noob = _build_roblox_noob_v3(char_col, plateau_parent)
    rest = _build_props_and_animals_v3(char_col, plateau_parent)
    return {"collection": char_col, "trex": trex, "chicken": chicken, "noob": noob, **rest}
