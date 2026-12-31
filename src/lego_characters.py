"""100% Brick-Built Hero Characters (T-Rex, Chicken, Roblox Noob), Animals, Props & LEGO FX."""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

from src.config import P, PLATE_H
from src.lego_bricks import grid_to_world, place_brick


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
    emp.empty_display_size = 0.16
    emp.location = Vector(loc)
    emp.rotation_mode = "XYZ"
    col.objects.link(emp)
    if parent is not None:
        emp.parent = parent
    return emp


def _set_vis_recursive(obj: bpy.types.Object, visible: bool, frame: int | None = None) -> None:
    hide = not visible
    targets = [obj, *obj.children_recursive]
    for t in targets:
        t.hide_render = hide
        t.hide_viewport = hide
        if frame is not None:
            t.keyframe_insert(data_path="hide_render", frame=frame)
            t.keyframe_insert(data_path="hide_viewport", frame=frame)


def set_trex_expression(trex: dict, expr_name: str, frame: int | None = None) -> None:
    """Activate exactly ONE T-Rex brick face expression (or 'none' when EyePop replaces eyes) and hide all others."""
    exprs: dict[str, list[bpy.types.Object]] = trex["expressions"]
    if expr_name != "none" and expr_name not in exprs:
        raise KeyError(f"Unknown T-Rex expression: {expr_name}")
    for ename, objs in exprs.items():
        vis = (expr_name != "none") and (ename == expr_name)
        for o in objs:
            _set_vis_recursive(o, vis, frame=frame)


def _build_trex(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build REX-01: 90+ brick LEGO Roblox T-Rex facing -Y with tiny 2-stud arms & 6 swappable faces."""
    root = _new_empty("TRex_Root", col, loc=(0.0, 0.0, 0.0), parent=plateau_parent)

    # Hip / body pivot at z = 18 plates (0.576m above feet)
    body = _new_empty("TRex_Body", col, loc=grid_to_world(0, 0, 18), parent=root)

    # --- 1. Muscular Articulated 2-Joint Legs (Hip -> Thigh -> Knee -> Shin/Foot) for LEGO Batman fluidity! ---
    legs = {}
    knees = {}
    for tag, sx_sign in (("L", 1), ("R", -1)):
        leg_piv = _new_empty(
            f"TRex_Leg_{tag}",
            col,
            loc=grid_to_world(sx_sign * 2.55, 0.4, 18.0),
            parent=root,
        )
        # Upper chunky brick thigh (gp = -6 .. +2)
        place_brick(col, "brick", "bright_green", gx=0, gy=0.2, gp=-5, sx=2, sy=3, plates=3, studs=True, scale=(1.05, 1.05, 1.9), parent=leg_piv, name=f"TRexThighA_{tag}")
        place_brick(col, "slope45", "dark_green", gx=0, gy=1.2, gp=1, sx=2, sy=2, plates=2, studs=True, parent=leg_piv, name=f"TRexThighTop_{tag}")
        place_brick(col, "slope45", "lime", gx=0, gy=-1.1, gp=-4, sx=2, sy=2, plates=2, studs=True, rot_z_deg=180.0, parent=leg_piv, name=f"TRexThighFront_{tag}")

        # Articulated Knee Joint at gp = -6 (relative to hip -> 12 plates above ground!)
        knee_piv = _new_empty(
            f"TRex_Knee_{tag}",
            col,
            loc=grid_to_world(0, -0.3, -6.0),
            parent=leg_piv,
        )
        place_brick(col, "brick", "lime", gx=0, gy=-0.2, gp=-1, sx=2, sy=2, plates=2, studs=True, parent=knee_piv, name=f"TRexKneeCap_{tag}")
        # Shin & ankle (gp = -9 .. -1 relative to knee)
        place_brick(col, "brick", "bright_green", gx=0, gy=0.6, gp=-6, sx=2, sy=2, plates=6, studs=True, parent=knee_piv, name=f"TRexShin_{tag}")
        place_brick(col, "brick", "dark_green", gx=0, gy=0.4, gp=-9, sx=2, sy=2, plates=3, studs=True, parent=knee_piv, name=f"TRexAnkle_{tag}")
        # Wide brick foot (gp = -12 .. -9 relative to knee -> sits flush at z=0!) + 3 white cheese claws!
        place_brick(col, "brick", "dark_green", gx=0, gy=-0.2, gp=-12, sx=2, sy=3, plates=2, studs=True, parent=knee_piv, name=f"TRexFootBase_{tag}")
        place_brick(col, "brick", "bright_green", gx=0, gy=0.0, gp=-10, sx=2, sy=2, plates=1, studs=True, parent=knee_piv, name=f"TRexFootTop_{tag}")
        for ci, cx in enumerate((-0.7, 0.0, 0.7)):
            place_brick(
                col, "cheese", "white", gx=cx, gy=-2.0, gp=-12, sx=1, sy=1, plates=2,
                studs=False, rot_z_deg=180.0, scale=(0.7, 1.0, 1.0), parent=knee_piv, name=f"TRexClaw_{tag}_{ci}"
            )
        legs[tag] = leg_piv
        knees[tag] = knee_piv

    # --- 2. Chunky Studded Torso + Sand-Yellow Belly + Dark-Green Back Spines ---
    torso_bricks = [
        ("brick", "bright_green", 0, 0.5, -3, 4, 4, 3, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "sand_yellow", 0, -1.5, -2, 3, 2, 3, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "bright_green", 0, -0.2, 0, 4, 4, 3, True, 0, (1.0, 1.25, 1.33)),
        ("brick", "bright_green", 0, -0.8, 4, 4, 4, 3, True, 0, (1.0, 1.25, 1.33)),
        ("brick", "bright_green", 0, -1.4, 8, 4, 4, 3, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "sand_yellow", 0, -2.6, 1, 3, 1, 3, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "sand_yellow", 0, -3.0, 4, 3, 1, 3, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "sand_yellow", 0, -3.0, 7, 3, 1, 2, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "lime", 2.0, -1.2, 8, 1, 2, 2, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "lime", -2.0, -1.2, 8, 1, 2, 2, True, 0, (1.0, 1.0, 1.0)),
        ("slope45", "dark_green", 0, 2.2, 1, 2, 2, 3, True, 0, (1.0, 1.0, 1.0)),
        ("slope45", "dark_green", 0, 1.8, 4, 2, 2, 3, True, 0, (1.0, 1.0, 1.0)),
        ("slope45", "dark_green", 0, 1.2, 7, 2, 2, 3, True, 0, (1.0, 1.0, 1.0)),
        ("cheese", "dark_green", 0, 0.8, 10, 1, 1, 2, False, 0, (1.9, 1.0, 1.0)),
    ]
    for i, (kd, cn, gx, gy, gp, sx, sy, pl, st, rz, sc) in enumerate(torso_bricks):
        place_brick(col, kd, cn, gx, gy, gp, sx, sy, pl, st, rot_z_deg=rz, scale=sc, parent=body, name=f"TRexTorso_{i}")

    # --- 3. Hilariously Tiny 2-Stud T-Rex Arms + Hidden Giant Robot Grabber Claws (S07!) ---
    arms = {}
    claws = {}
    for tag, sx_sign in (("L", 1), ("R", -1)):
        arm_piv = _new_empty(
            f"TRex_Arm_{tag}",
            col,
            loc=grid_to_world(sx_sign * 2.2, -2.5, 6.2),
            parent=body,
        )
        # Tiny 2-stud brick arm!
        place_brick(col, "brick", "dark_green", gx=0, gy=-0.4, gp=-1, sx=1, sy=1, plates=2, studs=True, parent=arm_piv, name=f"TRexArmBase_{tag}")
        place_brick(col, "brick", "bright_green", gx=0, gy=-1.3, gp=-1, sx=1, sy=2, plates=1, studs=True, parent=arm_piv, name=f"TRexArmFore_{tag}")
        place_brick(col, "cheese", "white", gx=-0.25, gy=-2.3, gp=-1, sx=1, sy=1, plates=1, studs=False, rot_z_deg=180, scale=(0.45, 0.7, 0.8), parent=arm_piv, name=f"TRexHandClawA_{tag}")
        place_brick(col, "cheese", "white", gx=0.25, gy=-2.3, gp=-1, sx=1, sy=1, plates=1, studs=False, rot_z_deg=180, scale=(0.45, 0.7, 0.8), parent=arm_piv, name=f"TRexHandClawB_{tag}")
        arms[tag] = arm_piv

        # Giant LEGO Robot Extender Grabber Claw (parented to arm, shown only in S07-S09!)
        claw_root = _new_empty(f"TRex_RobotClaw_{tag}", col, loc=grid_to_world(0, -1.8, -0.5), parent=arm_piv)
        # Yellow cuff + metallic silver segmented telescopic arm (10 studs long!)
        place_brick(col, "brick", "bright_yellow", gx=0, gy=-0.5, gp=-1, sx=2, sy=2, plates=3, studs=True, parent=claw_root, name=f"ClawCuff_{tag}")
        for seg in range(4):
            cn = "metallic_silver" if seg % 2 == 0 else "dark_bluish_gray"
            place_brick(col, "brick", cn, gx=0, gy=-2.2 - seg * 2.0, gp=-0.5, sx=1, sy=2, plates=2, studs=True, parent=claw_root, name=f"ClawArmSeg_{tag}_{seg}")
        # Giant bright-red & yellow robot pincer jaws at tip (gy = -10.5)
        place_brick(col, "brick", "bright_red", gx=0, gy=-10.2, gp=-1, sx=3, sy=1, plates=3, studs=True, parent=claw_root, name=f"ClawWrist_{tag}")
        place_brick(col, "brick", "bright_yellow", gx=-1.2, gy=-11.8, gp=-1, sx=1, sy=3, plates=2, studs=True, parent=claw_root, name=f"ClawJawOut_{tag}")
        place_brick(col, "brick", "bright_yellow", gx=1.2, gy=-11.8, gp=-1, sx=1, sy=3, plates=2, studs=True, parent=claw_root, name=f"ClawJawIn_{tag}")
        place_brick(col, "cheese", "white", gx=-0.8, gy=-13.3, gp=-1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=-90, parent=claw_root, name=f"ClawTipOut_{tag}")
        place_brick(col, "cheese", "white", gx=0.8, gy=-13.3, gp=-1, sx=1, sy=1, plates=2, studs=False, rot_z_deg=90, parent=claw_root, name=f"ClawTipIn_{tag}")
        claws[tag] = claw_root

    # --- 4. 5-Segment Articulated Tapered Tail (+Y) for ultra-fluid overlapping wave motion! ---
    tail_segs = []
    t_parent = body
    t_specs = [
        (0, 2.5, 0.5, 3, 3, 3, 1.35),
        (0, 3.0, 0.2, 2, 3, 3, 1.05),
        (0, 2.8, 0.2, 2, 2, 2, 1.05),
        (0, 2.2, 0.1, 1, 2, 2, 0.95),
        (0, 1.9, 0.0, 1, 2, 1, 1.05),
    ]
    for ti, (gx, gy, gp, sx, sy, pl, sz) in enumerate(t_specs):
        t_piv = _new_empty(f"TRex_Tail_{ti}", col, loc=grid_to_world(gx, gy, gp), parent=t_parent)
        place_brick(col, "brick", "bright_green", gx=0, gy=sy * 0.5, gp=-pl * 0.5, sx=sx, sy=sy, plates=pl, studs=True, scale=(1.0, 1.0, sz), parent=t_piv, name=f"TRexTailBlk_{ti}")
        place_brick(col, "brick", "sand_yellow", gx=0, gy=sy * 0.5, gp=-pl * 0.5 - 1, sx=max(1, sx - 1), sy=sy, plates=1, studs=True, parent=t_piv, name=f"TRexTailBelly_{ti}")
        place_brick(col, "cheese", "dark_green", gx=0, gy=sy * 0.5, gp=pl * 0.5, sx=1, sy=1, plates=2, studs=False, rot_z_deg=0, parent=t_piv, name=f"TRexTailSpine_{ti}")
        tail_segs.append(t_piv)
        t_parent = t_piv

    # --- 5. Neck & Big Expressive Brick Head (-Y) ---
    neck = _new_empty("TRex_Neck", col, loc=grid_to_world(0, -1.6, 10.5), parent=body)
    place_brick(col, "brick", "bright_green", gx=0, gy=-0.3, gp=0, sx=3, sy=3, plates=3, studs=True, scale=(1.0, 1.0, 1.33), parent=neck, name="TRexNeckBase")
    place_brick(col, "brick", "sand_yellow", gx=0, gy=-1.7, gp=0, sx=2, sy=1, plates=3, studs=True, parent=neck, name="TRexThroat")
    place_brick(col, "slope45", "dark_green", gx=0, gy=1.2, gp=1, sx=2, sy=2, plates=3, studs=True, parent=neck, name="TRexNeckSpine")

    head = _new_empty("TRex_Head", col, loc=grid_to_world(0, -0.8, 4.0), parent=neck)
    # Upper cranium + wide studded brow + blocky-sloped snout (consolidated standard brick sizes!)
    head_bricks = [
        ("brick", "bright_green", 0, 0.2, 0, 4, 4, 3, True, 0, (1.0, 1.0, 1.65)),
        ("brick", "dark_green", 0, 0.4, 5, 4, 4, 1, True, 0, (1.0, 0.75, 1.0)),
        ("brick", "bright_green", 0, -3.2, 1, 4, 4, 3, True, 0, (1.0, 1.0, 1.0)),
        ("brick", "bright_green", 0, -3.0, 4, 3, 3, 2, True, 0, (1.0, 1.0, 1.0)),
        ("slope45", "bright_green", 0, -5.0, 4, 2, 2, 2, True, 180, (1.5, 1.0, 1.0)),
        ("slope45", "dark_green", 0, -0.8, 6, 2, 2, 2, True, 180, (1.5, 1.0, 1.0)),
        ("brick", "lime", 2.0, -2.5, 1, 1, 2, 2, True, 0, (1.0, 1.5, 1.0)),
        ("brick", "lime", -2.0, -2.5, 1, 1, 2, 2, True, 0, (1.0, 1.5, 1.0)),
        ("tile", "dark_red", 0, -3.0, 0.5, 2, 2, 1, False, 0, (1.5, 1.5, 1.0)),
    ]
    for i, (kd, cn, gx, gy, gp, sx, sy, pl, st, rz, sc) in enumerate(head_bricks):
        place_brick(col, kd, cn, gx, gy, gp, sx, sy, pl, st, rot_z_deg=rz, scale=sc, parent=head, name=f"TRexHead_{i}")

    # Crisp tiny LEGO stud nostrils at front snout tip (won't be mistaken for eyes!)
    for sx_n, tag in ((-0.85, "R"), (0.85, "L")):
        place_brick(
            col, "round", "dark_green", gx=sx_n, gy=-5.22, gp=3.35,
            sx=1, sy=1, plates=1, studs=False, rot_x_deg=90.0,
            scale=(0.38, 0.38, 0.45), parent=head, name=f"TRexNostril_{tag}"
        )

    # Upper Teeth Row (white cheese slopes pointing down!) + 1 detachable loose_tooth!
    tooth_coords = [
        (-1.5, -4.6, False),
        (-0.5, -4.9, True),   # <- LOOSE TOOTH that pops out in S03!
        (0.5, -4.9, False),
        (1.5, -4.6, False),
        (-1.7, -3.4, False),
        (1.7, -3.4, False),
    ]
    loose_tooth = None
    for ti, (tgx, tgy, is_loose) in enumerate(tooth_coords):
        t_obj = place_brick(
            col,
            "cheese",
            "white",
            gx=tgx,
            gy=tgy,
            gp=1.1,
            sx=1,
            sy=1,
            plates=2,
            studs=False,
            rot_x_deg=180.0,
            scale=(0.62, 0.62, 0.85),
            parent=head,
            name="TRex_LooseTooth" if is_loose else f"TRexToothU_{ti}",
        )
        if is_loose:
            loose_tooth = t_obj
    assert loose_tooth is not None

    # Hinged Lower Jaw (rot_x > 0 opens wide downward!)
    jaw = _new_empty("TRex_Jaw", col, loc=grid_to_world(0, -0.5, 0.2), parent=head)
    place_brick(col, "brick", "bright_green", gx=0, gy=-2.2, gp=-2.2, sx=4, sy=4, plates=2, studs=True, parent=jaw, name="TRexJawMain")
    place_brick(col, "inv_slope", "sand_yellow", gx=0, gy=-2.8, gp=-3.8, sx=3, sy=3, plates=2, studs=False, rot_z_deg=180, parent=jaw, name="TRexChin")
    place_brick(col, "tile", "pink", gx=0, gy=-2.4, gp=-0.2, sx=2, sy=3, plates=1, studs=False, parent=jaw, name="TRexTongue")
    for ti, (tgx, tgy) in enumerate([(-1.3, -3.8), (-0.4, -4.0), (0.4, -4.0), (1.3, -3.8)]):
        place_brick(
            col, "cheese", "white", gx=tgx, gy=tgy, gp=-0.2, sx=1, sy=1, plates=2,
            studs=False, rot_z_deg=180.0, scale=(0.55, 0.55, 0.72), parent=jaw, name=f"TRexToothL_{ti}"
        )

    # --- 6. Six Swappable Expressive Brick Face Groups (angled front-3/4 so readable from front & side!) ---
    # Eye sockets sit at left (+X) & right (-X) upper brow corners facing -Y with slight outward yaw (±24°)
    expressions: dict[str, list[bpy.types.Object]] = {}

    def _build_eye_pair(
        expr_key: str,
        brow_rot_l: float,
        brow_rot_r: float,
        brow_dz_l: float,
        brow_dz_r: float,
        eye_scale: float = 1.0,
        pupil_scale: float = 1.0,
        pupil_dz: float = 0.0,
        pupil_dx: float = 0.0,
        lid_drop: float = 0.0,
        red_tint: bool = False,
    ) -> list[bpy.types.Object]:
        grp_root = _new_empty(f"TRex_Expr_{expr_key}", col, loc=(0, 0, 0), parent=head)
        for sx_sign, tag, brot, bdz in ((1, "L", brow_rot_l, brow_dz_l), (-1, "R", brow_rot_r, brow_dz_r)):
            sock = _new_empty(
                f"Sock_{expr_key}_{tag}",
                col,
                loc=grid_to_world(sx_sign * 1.48, -2.75, 5.55),
                parent=grp_root,
            )
            sock.rotation_euler = (0.0, 0.0, math.radians(sx_sign * 14.0))
            # White eye backing tile facing -Y (rot_x=90 makes top face point toward -Y!)
            place_brick(
                col,
                "round",
                "bright_red" if red_tint else "white",
                gx=0,
                gy=0,
                gp=0,
                sx=2,
                sy=2,
                plates=1,
                studs=False,
                rot_x_deg=90.0,
                scale=(0.82 * eye_scale, 0.82 * eye_scale, 0.9),
                parent=sock,
                name=f"EyeW_{expr_key}_{tag}",
            )
            # Inner white sclera ring if red_tint (angry bloodshot comic look)
            if red_tint:
                place_brick(
                    col, "round", "white", gx=0, gy=-0.12, gp=0, sx=2, sy=2, plates=1,
                    studs=False, rot_x_deg=90.0, scale=(0.66 * eye_scale, 0.66 * eye_scale, 0.8),
                    parent=sock, name=f"EyeInnerW_{expr_key}_{tag}"
                )
            # Black stud pupil
            place_brick(
                col,
                "round",
                "black",
                gx=pupil_dx * sx_sign,
                gy=-0.26,
                gp=pupil_dz,
                sx=1,
                sy=1,
                plates=1,
                studs=False,
                rot_x_deg=90.0,
                scale=(0.85 * pupil_scale, 0.85 * pupil_scale, 1.0),
                parent=sock,
                name=f"Pupil_{expr_key}_{tag}",
            )
            # Tiny glossy white specular highlight stud on pupil!
            place_brick(
                col, "round", "white", gx=pupil_dx * sx_sign + 0.16, gy=-0.38, gp=pupil_dz + 0.25,
                sx=1, sy=1, plates=1, studs=False, rot_x_deg=90.0, scale=(0.25, 0.25, 0.7),
                parent=sock, name=f"EyeGlint_{expr_key}_{tag}"
            )
            # Optional smug half-closed eyelid tile
            if lid_drop > 0.0:
                place_brick(
                    col, "tile", "bright_green", gx=0, gy=-0.30, gp=1.0 - lid_drop,
                    sx=2, sy=1, plates=1, studs=False, rot_x_deg=90.0, scale=(0.88, 0.75, 0.9),
                    parent=sock, name=f"SmugLid_{expr_key}_{tag}"
                )
            # Expressive thick black LEGO eyebrow tile!
            brow_piv = _new_empty(f"Brow_{expr_key}_{tag}", col, loc=grid_to_world(0, -0.34, 1.9 + bdz), parent=sock)
            brow_piv.rotation_euler = (0.0, math.radians(brot), 0.0)
            place_brick(
                col,
                "brick",
                "black",
                gx=0,
                gy=0,
                gp=0,
                sx=2,
                sy=1,
                plates=1,
                studs=False,
                rot_x_deg=90.0,
                scale=(1.02, 0.55, 0.95),
                parent=brow_piv,
                name=f"BrowTile_{expr_key}_{tag}",
            )
        return [grp_root]

    expressions["fierce"] = _build_eye_pair("fierce", brow_rot_l=-22, brow_rot_r=22, brow_dz_l=-0.1, brow_dz_r=-0.1, eye_scale=1.0, pupil_scale=1.05)
    expressions["confused"] = _build_eye_pair("confused", brow_rot_l=18, brow_rot_r=-8, brow_dz_l=0.65, brow_dz_r=-0.25, eye_scale=1.0, pupil_scale=0.85, pupil_dx=-0.15)
    expressions["shock"] = _build_eye_pair("shock", brow_rot_l=18, brow_rot_r=-18, brow_dz_l=0.85, brow_dz_r=0.85, eye_scale=1.22, pupil_scale=0.58)
    expressions["angry"] = _build_eye_pair("angry", brow_rot_l=-32, brow_rot_r=32, brow_dz_l=-0.35, brow_dz_r=-0.35, eye_scale=1.08, pupil_scale=0.82, red_tint=True)
    expressions["smug"] = _build_eye_pair("smug", brow_rot_l=14, brow_rot_r=-6, brow_dz_l=0.45, brow_dz_r=0.15, eye_scale=1.0, pupil_scale=0.95, lid_drop=0.62)
    expressions["doom"] = _build_eye_pair("doom", brow_rot_l=28, brow_rot_r=-28, brow_dz_l=0.75, brow_dz_r=0.75, eye_scale=1.18, pupil_scale=0.68, pupil_dz=0.45)

    # Extra pop-out cartoon eyeball tiles for S04 extreme shock gag (hidden by default!)
    eye_pops = {}
    for sx_sign, tag in ((1, "L"), (-1, "R")):
        ep = _new_empty(f"TRex_EyePop_{tag}", col, loc=grid_to_world(sx_sign * 1.65, -2.5, 5.2), parent=head)
        place_brick(col, "round", "white", gx=0, gy=0, gp=0, sx=2, sy=2, plates=2, studs=False, rot_x_deg=90.0, scale=(0.95, 0.95, 1.0), parent=ep, name=f"EyePopW_{tag}")
        place_brick(col, "round", "black", gx=0, gy=-0.5, gp=0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90.0, scale=(0.65, 0.65, 1.0), parent=ep, name=f"EyePopP_{tag}")
        eye_pops[tag] = ep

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
        "eye_pop_l": eye_pops["L"],
        "eye_pop_r": eye_pops["R"],
    }
    set_trex_expression(trex, "fierce")
    _set_vis_recursive(eye_pops["L"], False)
    _set_vis_recursive(eye_pops["R"], False)
    return trex


def _build_chicken(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build 16-brick hilarious smug LEGO Chicken facing -Y."""
    root = _new_empty("Chicken_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    body = _new_empty("Chicken_Body", col, loc=grid_to_world(0, 0, 3.0), parent=root)

    # Legs (yellow/orange plates & feet, z=0..3p)
    leg_l = _new_empty("Chicken_LegL", col, loc=grid_to_world(0.55, 0, 3.0), parent=root)
    leg_r = _new_empty("Chicken_LegR", col, loc=grid_to_world(-0.55, 0, 3.0), parent=root)
    for lp, tag in ((leg_l, "L"), (leg_r, "R")):
        place_brick(col, "round", "bright_orange", gx=0, gy=0, gp=-2.5, sx=1, sy=1, plates=3, studs=False, scale=(0.45, 0.45, 0.9), parent=lp, name=f"ChkLeg_{tag}")
        place_brick(col, "brick", "bright_orange", gx=0, gy=-0.35, gp=-3.0, sx=1, sy=2, plates=1, studs=True, scale=(0.7, 0.8, 0.8), parent=lp, name=f"ChkFoot_{tag}")

    # Plump white LEGO brick chicken body + stepped tail feathers
    place_brick(col, "brick", "white", gx=0, gy=0.2, gp=0, sx=2, sy=3, plates=3, studs=True, parent=body, name="ChkTorso")
    place_brick(col, "slope45", "white", gx=0, gy=1.8, gp=2, sx=2, sy=2, plates=2, studs=True, rot_z_deg=0, parent=body, name="ChkTailA")
    place_brick(col, "cheese", "white", gx=0, gy=2.3, gp=4, sx=1, sy=1, plates=2, studs=False, rot_z_deg=0, parent=body, name="ChkTailTip")

    # Hinged wings
    wing_l = _new_empty("Chicken_WingL", col, loc=grid_to_world(1.1, 0.2, 2.0), parent=body)
    wing_r = _new_empty("Chicken_WingR", col, loc=grid_to_world(-1.1, 0.2, 2.0), parent=body)
    place_brick(col, "tile", "white", gx=0.2, gy=0.2, gp=-1.2, sx=1, sy=2, plates=2, studs=False, scale=(0.5, 0.95, 0.9), parent=wing_l, name="ChkWingTileL")
    place_brick(col, "tile", "white", gx=-0.2, gy=0.2, gp=-1.2, sx=1, sy=2, plates=2, studs=False, scale=(0.5, 0.95, 0.9), parent=wing_r, name="ChkWingTileR")

    # Head + giant red comb + sharp yellow beak + eyes + smug tilted eyebrow!
    head = _new_empty("Chicken_Head", col, loc=grid_to_world(0, -1.0, 3.0), parent=body)
    place_brick(col, "brick", "white", gx=0, gy=0, gp=0, sx=2, sy=2, plates=3, studs=True, parent=head, name="ChkHeadBlock")
    # Red LEGO comb on top of head
    place_brick(col, "brick", "bright_red", gx=0, gy=0.0, gp=3, sx=1, sy=2, plates=2, studs=True, parent=head, name="ChkCombBase")
    place_brick(col, "cheese", "bright_red", gx=0, gy=-0.5, gp=5, sx=1, sy=1, plates=2, studs=False, rot_z_deg=180, parent=head, name="ChkCombFront")
    place_brick(col, "round", "bright_red", gx=0, gy=-1.1, gp=-0.2, sx=1, sy=1, plates=1, studs=False, scale=(0.55, 0.55, 0.8), parent=head, name="ChkWattle")
    # Beak pivot (holds the stolen red apple!)
    beak = _new_empty("Chicken_Beak", col, loc=grid_to_world(0, -1.1, 1.0), parent=head)
    place_brick(col, "cheese", "bright_yellow", gx=0, gy=-0.5, gp=0.2, sx=1, sy=1, plates=2, studs=False, rot_z_deg=180, scale=(0.85, 1.1, 0.85), parent=beak, name="ChkBeakTop")
    place_brick(col, "tile", "bright_orange", gx=0, gy=-0.45, gp=-0.5, sx=1, sy=1, plates=1, studs=False, scale=(0.75, 0.9, 0.8), parent=beak, name="ChkBeakBot")
    # Big comedic stud eyes
    for sx_sign, tag in ((1, "L"), (-1, "R")):
        place_brick(col, "round", "white", gx=sx_sign * 0.65, gy=-1.05, gp=2.0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.72, 0.72, 0.8), parent=head, name=f"ChkEyeW_{tag}")
        place_brick(col, "round", "black", gx=sx_sign * 0.65, gy=-1.20, gp=2.0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.40, 0.40, 0.9), parent=head, name=f"ChkEyeP_{tag}")
    # Tiltable smug unibrow tile!
    eyebrow_smug = _new_empty("Chicken_SmugBrow", col, loc=grid_to_world(0, -1.24, 2.7), parent=head)
    place_brick(col, "tile", "black", gx=0, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.95, 0.35, 0.9), parent=eyebrow_smug, name="ChkBrowTile")

    # Cool LEGO Brick "Deal With It" Sunglasses that drop onto Chicken in S04 Skateboard escape!
    shades = _new_empty("Chicken_Shades", col, loc=grid_to_world(0, -1.28, 2.0), parent=head)
    place_brick(col, "tile", "black", gx=-0.62, gy=0, gp=0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.92, 0.62, 0.9), parent=shades, name="ChkShadeL")
    place_brick(col, "tile", "black", gx=0.62, gy=0, gp=0, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.92, 0.62, 0.9), parent=shades, name="ChkShadeR")
    place_brick(col, "tile", "black", gx=0.0, gy=0, gp=0.12, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.55, 0.25, 0.8), parent=shades, name="ChkShadeBridge")
    place_brick(col, "tile", "white", gx=-0.75, gy=-0.08, gp=0.10, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.24, 0.20, 0.7), parent=shades, name="ChkShadeGlintL")
    place_brick(col, "tile", "white", gx=0.48, gy=-0.08, gp=0.10, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.24, 0.20, 0.7), parent=shades, name="ChkShadeGlintR")
    _set_vis_recursive(shades, False)

    return {
        "root": root,
        "body": body,
        "head": head,
        "beak": beak,
        "wing_l": wing_l,
        "wing_r": wing_r,
        "leg_l": leg_l,
        "leg_r": leg_r,
        "eyebrow_smug": eyebrow_smug,
        "shades": shades,
    }


def _build_skateboard(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build a 12-part snap-build LEGO Skateboard (wheels centered on axle at gp=1.15 -> bottom rim z=0!)."""
    root = _new_empty("Skateboard_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    w_gp = (P * 0.46) / PLATE_H  # 1.15 plates: wheel axle height so tire rests flush on z=0 while spinning!
    parts_spec = [
        # 4 grooved LEGO wheels centered on axle
        ("wheel", "charcoal", -1.25, -1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_FR"),
        ("wheel", "charcoal", 1.25, -1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_FL"),
        ("wheel", "charcoal", -1.25, 1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_BR"),
        ("wheel", "charcoal", 1.25, 1.6, w_gp, 1, 1, 2, False, 0.0, "SkateWheel_BL"),
        # 2 metallic axle trucks
        ("brick", "metallic_silver", 0.0, -1.6, 1.1, 2, 1, 1, True, 0.0, "SkateTruck_F"),
        ("brick", "metallic_silver", 0.0, 1.6, 1.1, 2, 1, 1, True, 0.0, "SkateTruck_B"),
        # Colorful layered LEGO deck
        ("brick", "bright_red", 0.0, 0.0, 2.0, 2, 4, 1, True, 0.0, "SkateDeckBase"),
        ("slope45", "bright_yellow", 0.0, -2.5, 2.0, 2, 1, 1, False, 180.0, "SkateNose"),
        ("slope45", "bright_yellow", 0.0, 2.5, 2.0, 2, 1, 1, False, 0.0, "SkateTail"),
        ("tile", "bright_blue", 0.0, 0.0, 3.0, 1, 4, 1, False, 0.0, "SkateStripe"),
        ("round", "bright_yellow", -0.6, -1.5, 3.0, 1, 1, 1, True, 0.0, "SkateStudL"),
        ("round", "bright_yellow", 0.6, 1.5, 3.0, 1, 1, 1, True, 0.0, "SkateStudR"),
    ]
    parts = []
    for kd, cn, gx, gy, gp, sx, sy, pl, st, rz, nm in parts_spec:
        obj = place_brick(col, kd, cn, gx, gy, gp, sx, sy, pl, st, rot_z_deg=rz, parent=root, name=nm)
        obj["assembled_loc"] = list(obj.location)
        obj["assembled_rot"] = list(obj.rotation_euler)
        parts.append(obj)
    return {"root": root, "parts": parts}


def _build_roblox_noob(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build 24+ brick classic R6 blocky Roblox Noob LEGO courier facing -Y with prominent studs!"""
    root = _new_empty("Noob_Root", col, loc=(0, 0, 0), parent=plateau_parent)

    # Legs (bright_green classic Roblox R6 brick pillars, gp = 0..8)
    leg_l = _new_empty("Noob_LegL", col, loc=grid_to_world(0.95, 0, 8.0), parent=root)
    leg_r = _new_empty("Noob_LegR", col, loc=grid_to_world(-0.95, 0, 8.0), parent=root)
    for lp, tag in ((leg_l, "L"), (leg_r, "R")):
        place_brick(col, "brick", "lime", gx=0, gy=0, gp=-8, sx=2, sy=2, plates=3, studs=True, scale=(0.88, 0.88, 1.0), parent=lp, name=f"NoobLegBot_{tag}")
        place_brick(col, "brick", "lime", gx=0, gy=0, gp=-5, sx=2, sy=2, plates=3, studs=True, scale=(0.88, 0.88, 1.0), parent=lp, name=f"NoobLegMid_{tag}")
        place_brick(col, "brick", "lime", gx=0, gy=0, gp=-2, sx=2, sy=2, plates=2, studs=True, scale=(0.88, 0.88, 1.0), parent=lp, name=f"NoobLegTop_{tag}")
        place_brick(col, "tile", "dark_green", gx=0, gy=-0.15, gp=-8.2, sx=2, sy=2, plates=1, studs=False, scale=(0.90, 0.96, 0.6), parent=lp, name=f"NoobShoe_{tag}")

    # Blue blocky R6 Torso (gp = 8..16)
    body = _new_empty("Noob_Body", col, loc=grid_to_world(0, 0, 8.0), parent=root)
    place_brick(col, "brick", "bright_blue", gx=0, gy=0, gp=0, sx=4, sy=2, plates=3, studs=True, scale=(0.92, 0.92, 1.0), parent=body, name="NoobTorsoA")
    place_brick(col, "brick", "bright_blue", gx=0, gy=0, gp=3, sx=4, sy=2, plates=3, studs=True, scale=(0.92, 0.92, 1.0), parent=body, name="NoobTorsoB")
    place_brick(col, "brick", "bright_blue", gx=0, gy=0, gp=6, sx=4, sy=2, plates=2, studs=True, scale=(0.92, 0.92, 1.0), parent=body, name="NoobTorsoC")
    # Courier badge tile on chest!
    place_brick(col, "tile", "bright_yellow", gx=0.8, gy=-0.95, gp=5.2, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.7, 0.6, 0.8), parent=body, name="NoobCourierBadge")

    # Yellow R6 blocky Arms (with shoulder studs!)
    arm_l = _new_empty("Noob_ArmL", col, loc=grid_to_world(2.4, 0, 7.2), parent=body)
    arm_r = _new_empty("Noob_ArmR", col, loc=grid_to_world(-2.4, 0, 7.2), parent=body)
    for ap, tag in ((arm_l, "L"), (arm_r, "R")):
        place_brick(col, "brick", "bright_yellow", gx=0, gy=0, gp=-2.5, sx=1, sy=2, plates=3, studs=True, scale=(1.1, 0.88, 1.0), parent=ap, name=f"NoobArmUp_{tag}")
        place_brick(col, "brick", "bright_yellow", gx=0, gy=0, gp=-5.5, sx=1, sy=2, plates=3, studs=True, scale=(1.1, 0.88, 1.0), parent=ap, name=f"NoobArmLo_{tag}")
        place_brick(col, "brick", "bright_yellow", gx=0, gy=0, gp=-7.2, sx=1, sy=2, plates=2, studs=True, scale=(1.05, 0.85, 0.9), parent=ap, name=f"NoobHand_{tag}")

    # Iconic Yellow Roblox/LEGO Head + Cheerful Classic Face + Red/White Brick Courier Cap!
    head = _new_empty("Noob_Head", col, loc=grid_to_world(0, 0, 8.2), parent=body)
    place_brick(col, "brick", "bright_yellow", gx=0, gy=0, gp=0, sx=2, sy=2, plates=3, studs=True, scale=(1.15, 1.15, 1.05), parent=head, name="NoobHeadA")
    place_brick(col, "brick", "bright_yellow", gx=0, gy=0, gp=3.1, sx=2, sy=2, plates=3, studs=True, scale=(1.15, 1.15, 1.05), parent=head, name="NoobHeadB")
    # Classic Roblox ":)" brick face (2 stud eyes + blocky smile tiles)
    place_brick(col, "round", "black", gx=-0.48, gy=-1.18, gp=3.8, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.45, 0.45, 0.8), parent=head, name="NoobEyeR")
    place_brick(col, "round", "black", gx=0.48, gy=-1.18, gp=3.8, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.45, 0.45, 0.8), parent=head, name="NoobEyeL")
    place_brick(col, "tile", "black", gx=0, gy=-1.18, gp=1.8, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(1.15, 0.28, 0.8), parent=head, name="NoobSmileMid")
    place_brick(col, "tile", "black", gx=-0.65, gy=-1.18, gp=2.1, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.35, 0.35, 0.8), parent=head, name="NoobSmileR")
    place_brick(col, "tile", "black", gx=0.65, gy=-1.18, gp=2.1, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.35, 0.35, 0.8), parent=head, name="NoobSmileL")

    # Red & White Brick Courier Cap with prominent top stud!
    cap = _new_empty("Noob_Cap", col, loc=grid_to_world(0, 0, 6.2), parent=head)
    place_brick(col, "brick", "bright_red", gx=0, gy=0, gp=0, sx=2, sy=2, plates=2, studs=True, scale=(1.22, 1.22, 1.0), parent=cap, name="NoobCapCrown")
    place_brick(col, "tile", "white", gx=0, gy=-0.9, gp=0.5, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(1.0, 0.7, 0.8), parent=cap, name="NoobCapLogo")
    place_brick(col, "brick", "bright_red", gx=0, gy=-1.55, gp=0, sx=2, sy=1, plates=1, studs=True, scale=(1.18, 1.2, 0.9), parent=cap, name="NoobCapVisor")

    return {
        "root": root,
        "body": body,
        "head": head,
        "arm_l": arm_l,
        "arm_r": arm_r,
        "leg_l": leg_l,
        "leg_r": leg_r,
        "cap": cap,
    }


def _build_background_animals(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> tuple[list, dict, list]:
    """Build 100% LEGO Birds (x2), Stream Frog (x1), and Butterflies (x2)."""
    birds = []
    for bi, (main_c, belly_c) in enumerate([("bright_blue", "white"), ("bright_red", "bright_yellow")]):
        b_root = _new_empty(f"LegoBird_{bi}", col, loc=(0, 0, 0), parent=plateau_parent)
        place_brick(col, "brick", main_c, gx=0, gy=0, gp=0, sx=1, sy=2, plates=2, studs=True, parent=b_root, name=f"BirdBody_{bi}")
        place_brick(col, "brick", belly_c, gx=0, gy=-0.5, gp=2, sx=1, sy=1, plates=2, studs=True, parent=b_root, name=f"BirdHead_{bi}")
        place_brick(col, "cheese", "bright_orange", gx=0, gy=-1.3, gp=2, sx=1, sy=1, plates=1, studs=False, rot_z_deg=180, scale=(0.6, 0.8, 0.8), parent=b_root, name=f"BirdBeak_{bi}")
        wl = _new_empty(f"BirdWingL_{bi}", col, loc=grid_to_world(0.5, 0, 1.5), parent=b_root)
        wr = _new_empty(f"BirdWingR_{bi}", col, loc=grid_to_world(-0.5, 0, 1.5), parent=b_root)
        place_brick(col, "tile", main_c, gx=0.8, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, parent=wl, name=f"BirdWL_{bi}")
        place_brick(col, "tile", main_c, gx=-0.8, gy=0, gp=0, sx=2, sy=1, plates=1, studs=False, parent=wr, name=f"BirdWR_{bi}")
        birds.append({"root": b_root, "wing_l": wl, "wing_r": wr})

    # Cute 6-brick LEGO Frog by the stream
    f_root = _new_empty("LegoFrog_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    place_brick(col, "brick", "lime", gx=0, gy=0, gp=0, sx=2, sy=2, plates=2, studs=True, parent=f_root, name="FrogBody")
    place_brick(col, "slope45", "bright_green", gx=0, gy=0.6, gp=2, sx=2, sy=1, plates=1, studs=False, parent=f_root, name="FrogBack")
    place_brick(col, "round", "white", gx=-0.6, gy=-0.6, gp=2, sx=1, sy=1, plates=1, studs=True, scale=(0.75, 0.75, 1.1), parent=f_root, name="FrogEyeR")
    place_brick(col, "round", "white", gx=0.6, gy=-0.6, gp=2, sx=1, sy=1, plates=1, studs=True, scale=(0.75, 0.75, 1.1), parent=f_root, name="FrogEyeL")
    place_brick(col, "round", "black", gx=-0.6, gy=-0.85, gp=2.3, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.35, 0.35, 0.8), parent=f_root, name="FrogPupilR")
    place_brick(col, "round", "black", gx=0.6, gy=-0.85, gp=2.3, sx=1, sy=1, plates=1, studs=False, rot_x_deg=90, scale=(0.35, 0.35, 0.8), parent=f_root, name="FrogPupilL")
    frog = {"root": f_root}

    # 2 Brick Butterflies
    butterflies = []
    for fi, wc in enumerate(["bright_orange", "magenta"]):
        bf_root = _new_empty(f"LegoButterfly_{fi}", col, loc=(0, 0, 0), parent=plateau_parent)
        place_brick(col, "brick", "black", gx=0, gy=0, gp=0, sx=1, sy=2, plates=1, studs=False, scale=(0.45, 0.85, 0.7), parent=bf_root, name=f"BfBody_{fi}")
        wl = _new_empty(f"BfWingL_{fi}", col, loc=grid_to_world(0.2, 0, 0.3), parent=bf_root)
        wr = _new_empty(f"BfWingR_{fi}", col, loc=grid_to_world(-0.2, 0, 0.3), parent=bf_root)
        place_brick(col, "tile", wc, gx=0.7, gy=0, gp=0, sx=1, sy=2, plates=1, studs=False, parent=wl, name=f"BfWL_{fi}")
        place_brick(col, "tile", wc, gx=-0.7, gy=0, gp=0, sx=1, sy=2, plates=1, studs=False, parent=wr, name=f"BfWR_{fi}")
        butterflies.append({"root": bf_root, "wing_l": wl, "wing_r": wr})

    return birds, frog, butterflies


def _build_props_and_fx(col: bpy.types.Collection, plateau_parent: bpy.types.Object) -> dict:
    """Build Apple, COD Package Box, Giant Flaming Brick Meteor, ?/! Signs & 84 Scatter Studs."""
    # 1. Glossy Red Brick Apple + Green Stem & Leaf
    apple = _new_empty("LegoApple_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    place_brick(col, "round", "bright_red", gx=0, gy=0, gp=0, sx=2, sy=2, plates=2, studs=True, parent=apple, name="AppleBase")
    place_brick(col, "dome", "bright_red", gx=0, gy=0, gp=2, sx=2, sy=2, plates=2, studs=True, parent=apple, name="AppleTop")
    place_brick(col, "round", "reddish_brown", gx=0, gy=0, gp=4, sx=1, sy=1, plates=2, studs=False, scale=(0.4, 0.4, 0.9), parent=apple, name="AppleStem")
    place_brick(col, "cheese", "bright_green", gx=0.6, gy=0, gp=4.2, sx=1, sy=1, plates=1, studs=False, rot_z_deg=-90, scale=(0.75, 0.85, 0.75), parent=apple, name="AppleLeaf")

    # 2. Brick COD Package Box (medium_nougat cardboard + white tape + bright red COD tag!)
    cod_box = _new_empty("LegoCODBox_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    place_brick(col, "brick", "medium_nougat", gx=0, gy=0, gp=0, sx=3, sy=3, plates=6, studs=True, parent=cod_box, name="CODBoxMain")
    place_brick(col, "tile", "white", gx=0, gy=0, gp=6, sx=1, sy=3, plates=1, studs=False, parent=cod_box, name="CODTapeTop")
    place_brick(col, "tile", "bright_red", gx=-0.6, gy=-1.52, gp=3.5, sx=1, sy=1, plates=2, studs=False, rot_x_deg=90, scale=(0.85, 0.7, 0.8), parent=cod_box, name="CODLabelFront")
    place_brick(col, "tile", "white", gx=0.6, gy=-1.52, gp=3.5, sx=1, sy=1, plates=2, studs=False, rot_x_deg=90, scale=(0.85, 0.7, 0.8), parent=cod_box, name="CODBarcode")

    # 3. Giant Flaming Brick Meteor (splits into shell_l & shell_r in S06 to reveal Roblox Noob!)
    meteor_root = _new_empty("LegoMeteor_Root", col, loc=(0, 0, 0), parent=plateau_parent)
    shell_l = _new_empty("Meteor_ShellL", col, loc=grid_to_world(0, 0, 0), parent=meteor_root)
    shell_r = _new_empty("Meteor_ShellR", col, loc=grid_to_world(0, 0, 0), parent=meteor_root)
    for sh, sx_sign, tag in ((shell_l, 1, "L"), (shell_r, -1, "R")):
        place_brick(col, "brick", "dark_bluish_gray", gx=sx_sign * 2.5, gy=0, gp=0, sx=4, sy=4, plates=6, studs=True, scale=(1.2, 1.8, 1.6), parent=sh, name=f"MetCore_{tag}")
        place_brick(col, "brick", "charcoal", gx=sx_sign * 3.8, gy=0.5, gp=2, sx=4, sy=4, plates=6, studs=True, scale=(0.9, 1.2, 1.2), parent=sh, name=f"MetSide_{tag}")
        place_brick(col, "slope45", "dark_bluish_gray", gx=sx_sign * 2.0, gy=0, gp=9.5, sx=4, sy=4, plates=6, studs=True, rot_z_deg=90 * sx_sign, scale=(1.2, 1.2, 0.8), parent=sh, name=f"MetTop_{tag}")
        place_brick(col, "inv_slope", "charcoal", gx=sx_sign * 2.0, gy=0, gp=-3.5, sx=2, sy=2, plates=3, studs=True, rot_z_deg=90 * sx_sign, scale=(2.4, 2.4, 1.2), parent=sh, name=f"MetBot_{tag}")
        place_brick(col, "round", "trans_orange", gx=sx_sign * 4.5, gy=-2.2, gp=4.5, sx=2, sy=2, plates=1, studs=True, rot_x_deg=90, parent=sh, name=f"MetGlow_{tag}")

    fire_root = _new_empty("Meteor_FireTail", col, loc=grid_to_world(0, 0, 12.0), parent=meteor_root)
    fire_studs = []
    fire_colors = ["trans_yellow", "trans_orange", "trans_red"]
    for fi in range(18):
        ang = fi * (2.0 * math.pi / 9.0)
        tier = fi // 9
        r = 1.8 if tier == 0 else 3.2
        f_obj = place_brick(
            col,
            "cone" if fi % 2 == 0 else "round",
            fire_colors[fi % len(fire_colors)],
            gx=r * math.cos(ang),
            gy=r * math.sin(ang),
            gp=tier * 3.5 + (fi % 3) * 1.8,
            sx=1,
            sy=1,
            plates=3,
            studs=True,
            scale=(2.0, 2.0, 3.0),
            parent=fire_root,
            name=f"MeteorFire_{fi}",
        )
        fire_studs.append(f_obj)

    # 4. 3D Brick Comedy Signs (? and !)
    mark_q = _new_empty("Sign_Question", col, loc=(0, 0, 0), parent=plateau_parent)
    q_pts = [
        (0, 0), (0, 2.5), (0.8, 3.5), (1.0, 4.8), (0.2, 5.8), (-0.8, 5.8), (-1.2, 4.8)
    ]
    for qi, (qx, qz) in enumerate(q_pts):
        place_brick(col, "brick", "bright_yellow", gx=qx, gy=0, gp=qz, sx=1, sy=1, plates=2, studs=True, parent=mark_q, name=f"QBrick_{qi}")

    mark_e = _new_empty("Sign_Exclaim", col, loc=(0, 0, 0), parent=plateau_parent)
    for ei, ez in enumerate([0, 2.4, 4.2, 6.0]):
        place_brick(col, "brick", "bright_red", gx=0, gy=0, gp=ez, sx=1, sy=1, plates=2, studs=True, parent=mark_e, name=f"EBrick_{ei}")

    # 5. Pool of 84 LEGO Scatter Studs (for footstep dust, angry red steam, meteor blast, and giant sneeze!)
    stud_pool = []
    pool_colors = [
        # 0..15: tan/brown footstep dust & dirt
        *["tan", "dark_tan", "white", "light_bluish_gray"] * 4,
        # 16..27: angry red/orange/yellow steam studs for S04
        *["bright_red", "trans_orange", "bright_yellow"] * 4,
        # 28..55: colorful explosion studs for S06 meteor hit
        *["bright_yellow", "bright_red", "bright_green", "bright_blue", "trans_orange", "white", "dark_bluish_gray"] * 4,
        # 56..83: sneeze spray white + trans_light_blue + trans_clear studs for S09!
        *["white", "trans_light_blue", "trans_clear", "white"] * 7,
    ]
    for si, sc in enumerate(pool_colors):
        st = place_brick(
            col,
            "round" if si % 4 != 0 else "brick",
            sc,
            gx=0,
            gy=0,
            gp=-30,
            sx=1,
            sy=1,
            plates=1,
            studs=True,
            scale=(1.15, 1.15, 1.15),
            parent=plateau_parent,
            name=f"ScatterStud_{si:02d}",
        )
        stud_pool.append(st)

    return {
        "apple": apple,
        "cod_box": cod_box,
        "meteor": {"root": meteor_root, "shell_l": shell_l, "shell_r": shell_r, "fire_root": fire_root, "fire_studs": fire_studs},
        "mark_question": mark_q,
        "mark_exclaim": mark_e,
        "stud_pool": stud_pool,
    }


def build_all_characters_and_props(plateau_parent: bpy.types.Object) -> dict:
    """Build all 100% brick-built characters, animals, props, and LEGO FX."""
    char_col = _new_collection("LEGO_Characters_Props")
    trex = _build_trex(char_col, plateau_parent)
    chicken = _build_chicken(char_col, plateau_parent)
    skateboard = _build_skateboard(char_col, plateau_parent)
    noob = _build_roblox_noob(char_col, plateau_parent)
    birds, frog, butterflies = _build_background_animals(char_col, plateau_parent)
    props = _build_props_and_fx(char_col, plateau_parent)

    return {
        "collection": char_col,
        "trex": trex,
        "chicken": chicken,
        "skateboard": skateboard,
        "noob": noob,
        "birds": birds,
        "frog": frog,
        "butterflies": butterflies,
        **props,
    }
