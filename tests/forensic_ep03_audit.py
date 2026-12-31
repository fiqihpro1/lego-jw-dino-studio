"""Forensic 3D Audit of scenes/ep03_bakso_story_v10.blend:
Checks EVERY body-part attachment gap, ground contact, bone parenting error, prop alignment,
and root-movement range (proving whether characters actually travel freely vs stand stuck in place!).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_DIR, QA_DIR, SCENES_DIR


def _bbox_world(obj: bpy.types.Object, dg):
    eo = obj.evaluated_get(dg)
    if eo.type != "MESH":
        return None
    pts = [eo.matrix_world @ Vector(c) for c in eo.bound_box]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))


def _min_z_group(objs: list[bpy.types.Object], dg) -> float:
    mz = 999.0
    for o in objs:
        b = _bbox_world(o, dg)
        if b and not o.hide_render:
            mz = min(mz, b[4])
    return mz


def _gap_between_objs(a: bpy.types.Object, b: bpy.types.Object, dg) -> float:
    ba, bb = _bbox_world(a, dg), _bbox_world(b, dg)
    if not ba or not bb:
        return -1.0
    dx = max(0.0, max(ba[0] - bb[1], bb[0] - ba[1]))
    dy = max(0.0, max(ba[2] - bb[3], bb[2] - ba[3]))
    dz = max(0.0, max(ba[4] - bb[5], bb[4] - ba[5]))
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def main() -> None:
    tl = json.loads((DATA_DIR / "ep03_bakso_story_v10_timeline.json").read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(SCENES_DIR / "ep03_bakso_story_v10.blend"))
    scene = bpy.context.scene

    print("=== 1. PARENTING & TRANSFORM CHECK ===")
    for nm in (
        "TRex_Head", "TRex_Arm_L", "TRex_Arm_R", "TRex_RobotClaw_L", "TRex_RobotClaw_R",
        "Rexy_TorsoV9", "Rexy_NeckV9", "Rexy_BackStuds", "Rexy_HipJoint_L_Base",
        "RaptorBlue_Head", "RaptorBlue_ArmL", "RaptorBlue_ArmR", "Blue_TorsoV9",
        "RaptorBlue_Shades", "Blue_Chopsticks", "ChefHat_Root", "ChefApronV9",
        "BukitSaurus_Head", "BaksoCart_Root", "BaksoBowl_Hero", "SambalBottle_Hero",
    ):
        ob = bpy.data.objects.get(nm)
        if ob:
            print(f"  {nm:24s} parent={ob.parent.name if ob.parent else None:20s} type={ob.parent_type:6s} bone={ob.parent_bone:8s} hide={ob.hide_render}")

    print("\n=== 2. PART ATTACHMENT & GROUND CONTACT AUDIT ACROSS KEY SHOTS ===")
    check_frames = [
        ("S01_HookSlam",      tl["shots"][0]["start_frame"] + 15),
        ("S02_BlueMock",      tl["shots"][1]["start_frame"] + 15),
        ("S04_TinyArms",      tl["shots"][3]["start_frame"] + 15),
        ("S07_BlueFlex",      tl["shots"][6]["start_frame"] + 15),
        ("S09_RobotClaws",    tl["shots"][8]["start_frame"] + 25),
        ("S10_LiftMeatball",  tl["shots"][9]["start_frame"] + 25),
        ("S12_ChefSmirk",     tl["shots"][11]["start_frame"] + 20),
        ("S16_FireBlast",     tl["shots"][15]["start_frame"] + 22),
        ("S19_Punchline",     tl["shots"][18]["start_frame"] + 20),
    ]
    rexy_feet = [o for o in bpy.data.objects if o.type == "MESH" and ("Rexy_FootV9" in o.name or "Rexy_Talon" in o.name or "Rexy_Toe" in o.name or "Rexy_Pad" in o.name)]
    blue_feet = [o for o in bpy.data.objects if o.type == "MESH" and ("Blue_FootV9" in o.name or "Blue_Toe" in o.name or "Blue_Sickle" in o.name)]
    chef_legs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Minifig_Leg_")]
    cart_wheels = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("CartWheel_")]

    for lbl, fr in check_frames:
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        rz = _min_z_group(rexy_feet, dg)
        bz = _min_z_group(blue_feet, dg)
        cz = _min_z_group(chef_legs, dg)
        wz = _min_z_group(cart_wheels, dg)
        # Check torso <-> thigh gap, neck <-> skull gap, arm <-> torso gap!
        g_rh = _gap_between_objs(bpy.data.objects["Rexy_SkullV9"], bpy.data.objects["Rexy_NeckV9"], dg)
        g_ra = _gap_between_objs(bpy.data.objects["Rexy_ArmV9_L"], bpy.data.objects["Rexy_TorsoV9"], dg)
        g_rt = _gap_between_objs(bpy.data.objects["Rexy_ThighV9_L"], bpy.data.objects["Rexy_TorsoV9"], dg)
        g_bh = _gap_between_objs(bpy.data.objects["Blue_SkullV9"], bpy.data.objects["Blue_NeckV9"], dg)
        g_ba = _gap_between_objs(bpy.data.objects["Blue_ArmV9_L"], bpy.data.objects["Blue_TorsoV9"], dg)
        g_bt = _gap_between_objs(bpy.data.objects["Blue_ThighV9_L"], bpy.data.objects["Blue_TorsoV9"], dg)
        # Bowl on counter Z
        b_bowl = _bbox_world(bpy.data.objects["BaksoBowlBody"], dg)
        b_cnt = _bbox_world(bpy.data.objects["CartCounterTop"], dg)
        b_samb = _bbox_world(bpy.data.objects["SambalBottleBody"], dg)
        bowl_gap = (b_bowl[4] - b_cnt[5]) if (b_bowl and b_cnt) else -99
        samb_gap = (b_samb[4] - b_cnt[5]) if (b_samb and b_cnt) else -99
        # Check Rexy torso Z vs Hip joint Z!
        rh_pos = bpy.data.objects["Rexy_HipJoint_L_Base"].evaluated_get(dg).matrix_world.translation
        r_tor_b = _bbox_world(bpy.data.objects["Rexy_TorsoV9"], dg)
        print(
            f"  [{lbl:16s} f={fr:03d}] gnd(R={rz:+.3f} B={bz:+.3f} C={cz:+.3f} Cart={wz:+.3f}) "
            f"| gap(R_hd={g_rh:.3f} R_arm={g_ra:.3f} R_leg={g_rt:.3f} B_hd={g_bh:.3f} B_arm={g_ba:.3f} B_leg={g_bt:.3f}) "
            f"| prop(bowl={bowl_gap:+.3f} samb={samb_gap:+.3f}) | hip_z={rh_pos.z:.3f} tor_z=[{r_tor_b[4]:.3f},{r_tor_b[5]:.3f}]"
        )

    print("\n=== 3. FREE MOVEMENT / LOCOMOTION RANGE AUDIT (TOTAL FRAMES) ===")
    for nm in ("TRex_Root", "RaptorBlue_Root", "Noob_Root"):
        ob = bpy.data.objects[nm]
        xs, ys = [], []
        for f in range(0, tl["total_frames"] - 100, 10):
            scene.frame_set(f)
            p = ob.matrix_world.translation
            xs.append(p.x); ys.append(p.y)
        print(f"  {nm:18s} X_range=[{min(xs):+.2f}, {max(xs):+.2f}] (span={max(xs)-min(xs):.2f}m)  Y_range=[{min(ys):+.2f}, {max(ys):+.2f}] (span={max(ys)-min(ys):.2f}m)")

    print("\n=== 4. CHECKING REXY_BACKSTUDS & LEGACY PARENT OFFSET ===")
    for nm in ("Rexy_BackStuds", "Blue_BackStuds", "Rexy_NeckV9", "Rexy_TailV9_0", "Rexy_TailV9_4", "ChefHat_Root", "ChefApronV9", "Blue_Chopsticks"):
        ob = bpy.data.objects.get(nm)
        if ob:
            for f in (10, 190, 680):
                scene.frame_set(f); bpy.context.view_layer.update()
                dg = bpy.context.evaluated_depsgraph_get()
                b = _bbox_world(ob, dg)
                print(f"  {nm:18s} f={f:03d} pos={tuple(round(v, 3) for v in ob.evaluated_get(dg).matrix_world.translation)} bbox_z={None if not b else (round(b[4],3), round(b[5],3))}")

    print("\n=== 5. RENDERING 4 ORTHO/CLOSE-UP DIAGNOSTIC STILLS ===")
    diag_dir = QA_DIR / "ep03_forensic"
    diag_dir.mkdir(parents=True, exist_ok=True)
    cam_d = bpy.data.cameras.new("DiagCam")
    cam = bpy.data.objects.new("DiagCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 12
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100

    shots_d = [
        ("D0_S04_RexySide",  tl["shots"][3]["start_frame"] + 15, (-0.76, -2.15, 0.80), (-0.76, -0.18, 0.65), 34.0),
        ("D1_S09_ClawsSide", tl["shots"][8]["start_frame"] + 25, ( 0.45, -1.95, 0.90), (-0.62, -0.22, 0.68), 34.0),
        ("D2_S07_BlueClose", tl["shots"][6]["start_frame"] + 15, ( 0.40, -1.65, 0.48), ( 0.40, -0.44, 0.30), 42.0),
        ("D3_S12_ChefClose", tl["shots"][11]["start_frame"] + 20, ( 0.72, -1.55, 0.56), ( 0.26, -0.44, 0.36), 42.0),
        ("D4_S01_WideTop",   tl["shots"][0]["start_frame"] + 15, ( 0.00, -3.60, 2.85), ( 0.00,  0.10, 0.45), 26.0),
        ("D5_S19_BukitSide", tl["shots"][18]["start_frame"] + 20, ( 4.20, -4.50, 1.85), ( 1.40, -1.10, 0.60), 28.0),
    ]
    for nm, fr, p, t, l in shots_d:
        scene.frame_set(fr)
        cam.location = Vector(p)
        cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler("XYZ")
        cam_d.lens = l
        scene.render.filepath = str(diag_dir / f"{nm}.png")
        bpy.ops.render.render(write_still=True)
    print("FORENSIC AUDIT COMPLETE!")


if __name__ == "__main__":
    main()
