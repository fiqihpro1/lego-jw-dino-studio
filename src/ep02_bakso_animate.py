"""Episode 02 ('T-Rex Disuruh Makan Bakso!'): Full 10-Shot V9 Detailed V5+ & RicksClips Animation Builder.

Saves scenes/ep02_bakso_trex.blend + verifies 3D camera smoothness (peaks <= 1) + renders 10-shot Stage 2 audit grid!
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.animate_v5_cinema import (
    _apply_natural_eye_acting,
    _apply_overlapping_tail,
    _apply_weighted_3joint_crouch,
    _apply_weighted_3joint_walk,
    _ease_out_back,
    _key_camera,
    _key_fx_light,
    _key_pose,
    _lerp,
    _lerp3,
    _set_v5_sky,
    _smootherstep,
)
from src.config import DATA_DIR, FPS, QA_DIR, SCENES_DIR
from src.ep02_bakso_props import build_bakso_cart_v9, build_bakso_bowl_hero, build_ep02_extra_props
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.lego_characters import _set_vis_recursive
from src.lego_jw_models_v5 import set_dino_mood_v5
from src.lego_jw_models_v9 import build_all_characters_v9
from src.lego_jw_world_v9 import build_world_v9, setup_v9_ricks_aerial_mist_and_lighting
from src.preview_v9_ricks import (
    _bell_alive,
    _key_fx_burst_puff,
    _make_impact_star,
    _make_puff_mat,
    _make_sweat_drop,
    _make_yutapon_puff,
)
from src.scene_setup import configure_cycles_optix

REXY_HIP_Z = 0.60
BLUE_HIP_Z = 0.235
OUT_BLEND = SCENES_DIR / "ep02_bakso_trex.blend"


def build_ep02_scene() -> Path:
    t0 = time.time()
    tl = json.loads((DATA_DIR / "ep02_timeline.json").read_text(encoding="utf-8"))
    total_frames = int(tl["total_frames"])
    shots = {s["shot_id"]: s for s in tl["shots"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=14)
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 75

    lrig = setup_v9_ricks_aerial_mist_and_lighting(scene)
    cam = lrig["camera"]
    focus = lrig["focus_target"]
    fx_light = lrig["fx_light"]
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 3.2

    world = build_world_v9()
    plateau = world["plateau_parent"]
    bs = world["bukit_saurus"]
    cast = build_all_characters_v9(plateau)

    trex = cast["trex"]
    blue = cast["raptor_blue"]
    ranger = cast["ranger"]
    mark_e = cast["mark_exclaim"]
    mark_q = cast["mark_question"]

    # Move PedestalRock aside so Blue & Chef stand on flat soil with ZERO clipping!
    ped = bpy.data.objects.get("PedestalRock")
    if ped is not None:
        ped.location = Vector((1.58, 0.55, -0.02))

    # Build EP02 Detailed Bakso Props
    prop_col = bpy.data.collections.new("EP02_BaksoProps")
    scene.collection.children.link(prop_col)
    cart = build_bakso_cart_v9(prop_col, plateau)
    bowl = build_bakso_bowl_hero(prop_col, plateau)
    extra = build_ep02_extra_props(prop_col, cast)
    cz = float(cart["counter_z"])

    # Hide unused EP01 props cleanly
    for ob in (
        cast["apple"], cast["skateboard"]["root"], cast["cod_box"], cast["meteor"]["root"],
        cast["frog"]["root"], mark_e, mark_q,
        trex["claw_l"], trex["claw_r"], trex["eye_pop_l"], trex["eye_pop_r"],
        blue["shades"], extra["chopsticks"], extra["fire_root"],
    ):
        _set_vis_recursive(ob, False, 0)
    for st in cast["stud_pool"]:
        _set_vis_recursive(st, False, 0)
    for bd in cast["birds"]:
        _set_vis_recursive(bd["root"], False, 0)

    # Stylized Yutapon VFX pool
    fx_col = bpy.data.collections.new("EP02_YutaponFX")
    scene.collection.children.link(fx_col)
    mat_steam = _make_puff_mat("EP02_Steam", (0.96, 0.96, 0.94), emit=0.22, rough=0.82)
    mat_soot = _make_puff_mat("EP02_Soot", (0.14, 0.13, 0.15), emit=0.02, rough=0.92)
    mat_red_steam = _make_puff_mat("EP02_RedSteam", (1.0, 0.30, 0.14), emit=0.55, rough=0.76)
    mat_star = _make_puff_mat("EP02_Star100", (1.0, 0.56, 0.08), emit=0.95, rough=0.45)
    mat_sweat = _make_puff_mat("EP02_Sweat", (0.42, 0.84, 1.0), emit=0.22, rough=0.08)

    steam_puffs = [_make_yutapon_puff(f"EP02_Steam_{i}", fx_col, mat_steam, radius=0.065, seed=i) for i in range(6)]
    ear_steams = [_make_yutapon_puff(f"EP02_EarSteam_{i}", fx_col, mat_red_steam if i % 2 else mat_steam, radius=0.08, seed=10 + i) for i in range(6)]
    soot_puffs = [_make_yutapon_puff(f"EP02_Soot_{i}", fx_col, mat_soot, radius=0.14 + (i % 3) * 0.04, seed=20 + i) for i in range(10)]
    sweats = [_make_sweat_drop(f"EP02_Sweat_{i}", fx_col, mat_sweat) for i in range(3)]
    star_100 = _make_impact_star("EP02_Star100", fx_col, mat_star, outer_r=0.52, inner_r=0.26, pts=10)
    # Stylized fire burst + rich orange-red glow!
    mat_fire_puff = _make_puff_mat("EP02_FirePuff", (1.0, 0.28, 0.02), emit=1.35, rough=0.72)
    fire_puffs = [_make_yutapon_puff(f"EP02_FirePuff_{i}", fx_col, mat_fire_puff, radius=0.14 + (i % 2) * 0.05, seed=60 + i) for i in range(6)]
    for ob in ear_steams + soot_puffs + fire_puffs + sweats + [star_100]:
        _set_vis_recursive(ob, False, 0)

    # Ambient living world across entire video (steam curling up from boiling cauldron + drifting clouds + gentle palm sway!)
    cloud_x0 = [float(cl.location.x) for cl in world["clouds"]]
    for f in range(0, total_frames):
        t_s = f / float(FPS)
        for ci, cl in enumerate(world["clouds"]):
            cl.location.x = cloud_x0[ci] + 0.05 * t_s * (1.0 if ci % 2 == 0 else -0.8)
            cl.keyframe_insert(data_path="location", frame=f)
        for ti, tr in enumerate(world["trees"]):
            if f % 8 == 0:
                tr.rotation_euler.x = math.radians(1.4 * math.sin(t_s * 1.4 + ti))
                tr.keyframe_insert(data_path="rotation_euler", frame=f)
        for si, ob in enumerate(steam_puffs):
            cy = (t_s * 0.72 + si / len(steam_puffs)) % 1.0
            sx = 0.28 + 0.08 * math.sin(cy * 6.0 + si)
            sz = cz + 0.20 + cy * 0.58
            sc = max(0.05, math.sin(cy * math.pi) * (0.7 + 0.5 * cy))
            _key_pose(ob, f, loc=(sx, 0.22, sz), rot_deg=(cy * 90.0, si * 40.0, cy * 65.0), scale=(sc, sc, sc))

    # Default cart position: hero front-center beneath JURASSIC PARK Gate!
    _key_pose(cart["root"], 0, loc=(0.0, 0.28, 0.0), rot_deg=(0, 0, 0))
    _key_pose(plateau, 0, loc=(0.0, 0.0, 0.0), rot_deg=(0, 0, 0))
    _set_v5_sky(lrig, "daylight", 0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 2.2), 0.0)

    # =========================================================================
    # S01_SlamCartMock: Frame 0 MID-ACTION! Rexy slams table + Blue laughs mocking!
    # =========================================================================
    sh = shots["S01_SlamCartMock"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(bowl["root"], True, f0); _set_vis_recursive(bowl["spoon"], True, f0)
    _set_vis_recursive(blue["root"], True, f0); _set_vis_recursive(ranger["root"], True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        slam = math.sin(min(1.0, u * 3.0) * math.pi) if u < 0.34 else 0.0
        _key_pose(cart["root"], f, loc=(0.0, 0.28, 0.0), rot_deg=(2.8 * slam * math.sin(t_s * 28.0), 0.0, 0.0))
        _key_pose(bowl["root"], f, loc=(-0.18, 0.05, cz + 0.03 * slam), rot_deg=(0, 0, 0))
        _key_pose(bowl["spoon"], f, loc=(-0.09, 0.01, cz + 0.14 + 0.05 * slam), rot_deg=(12.0 * slam, 0, 0))

        dz = _apply_weighted_3joint_crouch(trex, f, 0.34 * slam + 0.10)
        _key_pose(trex["root"], f, loc=(-0.82, -0.18, dz), rot_deg=(0, 0, 58.0))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(14.0 + 10.0 * slam, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(6.0 + 6.0 * math.sin(t_s * 5.0), 0, 0))
        _key_pose(trex["head"], f, rot_deg=(-4.0 + 5.0 * slam, 0, -10.0))
        _key_pose(trex["jaw"], f, rot_deg=(18.0 + 8.0 * abs(math.sin(t_s * 6.0)), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(36.0, 0, 14.0)); _key_pose(trex["arm_r"], f, rot_deg=(36.0, 0, -14.0))
        _apply_overlapping_tail(trex, f, t_s, amp=13.0, freq=5.5)
        _apply_natural_eye_acting(trex, f, "fierce", look_yaw=16.0, look_pitch=-10.0, allow_blink=True)

        # Blue smirking & laughing on right side!
        _key_pose(blue["root"], f, loc=(0.86, -0.22, 0.0), rot_deg=(0, 0, -64.0))
        _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(12.0 + 6.0 * math.sin(t_s * 11.0), 0, 0))
        _key_pose(blue["head"], f, rot_deg=(-10.0 - 8.0 * math.sin(t_s * 11.0), 10.0, 12.0))
        _key_pose(blue["jaw"], f, rot_deg=(20.0 + 10.0 * abs(math.sin(t_s * 11.0)), 0, 0))
        _apply_overlapping_tail(blue, f, t_s, amp=14.0, freq=7.0)
        set_dino_mood_v5(blue, "smug", frame=f, look_yaw_deg=-12.0)

        _key_pose(ranger["root"], f, loc=(0.82, 0.26, 0.0), rot_deg=(0, 0, -24.0))
        _key_pose(ranger["arm_l"], f, rot_deg=(-125.0 + 14.0 * math.sin(t_s * 8.0), 0, 0))
        _key_pose(ranger["arm_r"], f, rot_deg=(-45.0, 0, 0))
        _key_camera(cam, focus, f, _lerp3((0.26, -3.55, 1.32), (-0.18, -2.72, 1.04), bu), _lerp3((0.0, 0.25, 0.96), (-0.06, 0.12, 0.84), bu), lens_mm=_lerp(31.0, 38.0, bu), fstop=3.4)

    # =========================================================================
    # S02_SpoonFailBounce: Rexy tiny arms miss & metal spoon boings into sky!
    # =========================================================================
    sh = shots["S02_SpoonFailBounce"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        lunge = math.sin(min(1.0, u * 2.2) * math.pi)
        dz = _apply_weighted_3joint_crouch(trex, f, 0.28 + 0.25 * lunge)
        _key_pose(trex["root"], f, loc=(-0.78 + 0.14 * lunge, -0.18, dz), rot_deg=(0, 0, 74.0))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(22.0 + 8.0 * lunge, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(50.0 + 22.0 * math.sin(t_s * 24.0), 0, 14.0))
        _key_pose(trex["arm_r"], f, rot_deg=(50.0 - 22.0 * math.sin(t_s * 24.0), 0, -14.0))
        _key_pose(trex["head"], f, rot_deg=(8.0, 14.0 * math.sin(u * math.pi * 2.0), -10.0))
        _key_pose(trex["jaw"], f, rot_deg=(16.0 + 12.0 * lunge, 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=15.0, freq=6.6)
        _apply_natural_eye_acting(trex, f, "confused", look_yaw=8.0, look_pitch=-22.0, allow_blink=True)
        if u < 0.42:
            _key_pose(bowl["spoon"], f, loc=(-0.09, 0.01, cz + 0.14), rot_deg=(12.0 * math.sin(t_s * 18.0), 0, 0))
        else:
            su = (u - 0.42) / 0.58
            _key_pose(bowl["spoon"], f, loc=(-0.09 + 0.65 * su, 0.01 - 0.45 * su, cz + 0.14 + 1.05 * math.sin(su * math.pi)), rot_deg=(su * 720.0, su * 360.0, 0))
        for si, ob in enumerate(sweats):
            _key_fx_burst_puff(ob, f, f0 + 14 + si * 15, 16, (-0.34 + si * 0.04, -0.30, 0.98), (-0.18 + si * 0.08, -0.52, 0.68), max_s=1.08)
        _key_camera(cam, focus, f, _lerp3((-0.42, -2.55, 0.96), (0.34, -2.22, 0.84), bu), _lerp3((-0.26, -0.04, 0.78), (-0.18, -0.04, 0.72), bu), lens_mm=_lerp(36.0, 42.5, bu), fstop=2.9)

    # =========================================================================
    # S03_BlueChopstickFlex: Blue puts on shades & flexes turbo chopsticks (FULL unobstructed frame!)
    # =========================================================================
    sh = shots["S03_BlueChopstickFlex"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(blue["shades"], True, f0); _set_vis_recursive(extra["chopsticks"], True, f0)
    _set_vis_recursive(bowl["spoon"], False, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.26)
        _key_pose(blue["root"], f, loc=(0.38, -0.44, 0.05 * abs(math.sin(t_s * 7.0))), rot_deg=(0, 0, -28.0 + 10.0 * math.sin(t_s * 3.5)))
        _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(10.0, 8.0 * math.sin(t_s * 6.0), 0))
        _key_pose(blue["wing_r"], f, rot_deg=(48.0 + 34.0 * math.sin(t_s * 22.0), 0, -14.0))
        _key_pose(blue["wing_l"], f, rot_deg=(24.0, 0, 14.0))
        _key_pose(blue["head"], f, rot_deg=(-8.0, 10.0 * math.sin(t_s * 4.5), 14.0))
        _apply_overlapping_tail(blue, f, t_s, amp=15.0, freq=7.5)
        set_dino_mood_v5(blue, "smug", frame=f)
        _key_camera(cam, focus, f, _lerp3((0.88, -2.18, 0.62), (0.12, -1.92, 0.54), bu), (0.38, -0.44, 0.34), lens_mm=_lerp(35.0, 41.0, bu), fstop=2.8)
    _set_vis_recursive(extra["chopsticks"], False, f1)

    # =========================================================================
    # S04_ChefSecretOffer: Detailed Chef Minifig steps forward w/ confident grin (Blue parked aside!)
    # =========================================================================
    sh = shots["S04_ChefSecretOffer"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.26)
        nu = _smootherstep(min(1.0, u * 1.4))
        wlk = math.sin(nu * math.pi * 3.0) if nu < 1.0 else 0.0
        _key_pose(blue["root"], f, loc=(1.12, -0.25, 0.0), rot_deg=(0, 0, -78.0))
        _key_pose(ranger["root"], f, loc=(_lerp(0.65, 0.26, nu), _lerp(0.18, -0.46, nu), 0.03 * abs(wlk)), rot_deg=(0, 0, -14.0))
        _key_pose(ranger["leg_l"], f, rot_deg=(-22.0 * wlk, 0, 0)); _key_pose(ranger["leg_r"], f, rot_deg=(22.0 * wlk, 0, 0))
        _key_pose(ranger["arm_l"], f, rot_deg=(-112.0 + 18.0 * math.sin(t_s * 10.0), 12.0, 0))
        _key_pose(ranger["arm_r"], f, rot_deg=(-84.0, 0, 0))
        _key_pose(ranger["head"], f, rot_deg=(4.0 * math.sin(t_s * 6.0), 8.0 * math.sin(t_s * 4.2), 0))
        _key_camera(cam, focus, f, _lerp3((-0.02, -2.18, 0.70), (0.44, -1.72, 0.58), bu), (0.26, -0.36, 0.42), lens_mm=_lerp(38.0, 44.0, bu), fstop=2.8)

    # =========================================================================
    # S05_RobotClawEquip: Hydraulic Piston Robot Claws snap onto Rexy!
    # =========================================================================
    sh = shots["S05_RobotClawEquip"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(trex["claw_l"], True, f0); _set_vis_recursive(trex["claw_r"], True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        sc = max(0.08, _ease_out_back(min(1.0, u / 0.36), overshoot=1.3))
        _key_pose(trex["claw_l"], f, scale=(sc, sc, sc)); _key_pose(trex["claw_r"], f, scale=(sc, sc, sc))
        _apply_weighted_3joint_crouch(trex, f, 0.14 * (1.0 - min(1.0, u * 2.0)))
        _key_pose(trex["root"], f, loc=(-0.74, -0.18, 0.0), rot_deg=(0, 0, 38.0))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(-6.0 + 4.0 * math.sin(t_s * 5.0), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(12.0 + 18.0 * math.sin(u * math.pi), 0, 10.0))
        _key_pose(trex["arm_r"], f, rot_deg=(12.0 + 18.0 * math.sin(u * math.pi), 0, -10.0))
        _key_pose(trex["jaw"], f, rot_deg=(24.0 + 8.0 * math.sin(t_s * 8.0), 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=14.0, freq=6.0)
        _apply_natural_eye_acting(trex, f, "fierce", look_yaw=0.0, look_pitch=-6.0)
        _key_camera(cam, focus, f, _lerp3((-0.18, -2.55, 0.94), (-0.52, -2.02, 0.82), bu), (-0.58, -0.26, 0.72), lens_mm=_lerp(36.0, 44.0, bu), fstop=3.0)

    # =========================================================================
    # S06_MeatballLiftTension: Giant Meatball rises smoothly toward Rexy's jaws!
    # =========================================================================
    sh = shots["S06_MeatballLiftTension"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    mb = bowl["giant_meatball"]
    mb_orig = tuple(mb.location)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        lu = _smootherstep(u)
        _key_pose(mb, f, loc=(mb_orig[0], mb_orig[1], mb_orig[2] + 0.42 * lu))
        _key_pose(trex["root"], f, loc=(-0.74, -0.18, 0.0), rot_deg=(0, 0, 56.0))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(12.0 - 14.0 * lu, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(_lerp(36.0, -18.0, lu), 0, 8.0))
        _key_pose(trex["arm_r"], f, rot_deg=(_lerp(36.0, -18.0, lu), 0, -8.0))
        _key_pose(trex["jaw"], f, rot_deg=(_lerp(12.0, 32.0, lu), 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=10.0, freq=4.8)
        _apply_natural_eye_acting(trex, f, "alert", look_yaw=10.0, look_pitch=-4.0)
        _key_camera(cam, focus, f, _lerp3((0.28, -2.35, 0.92), (-0.18, -1.96, 1.02), bu), (-0.28, -0.02, 0.86 + 0.14 * lu), lens_mm=_lerp(36.0, 44.0, bu), fstop=2.8)

    # =========================================================================
    # S07_Level100Twist: Dramatic clean zoom onto Red "CABAI LEVEL 100!" Bottle (Rexy clear!)
    # =========================================================================
    sh = shots["S07_Level100Twist"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        pop = _ease_out_back(min(1.0, u * 2.6))
        _key_pose(trex["root"], f, loc=(-1.12, -0.18, 0.0), rot_deg=(0, 0, 56.0))
        _key_pose(trex["arm_l"], f, rot_deg=(48.0, 0, 8.0)); _key_pose(trex["arm_r"], f, rot_deg=(48.0, 0, -8.0))
        _set_vis_recursive(star_100, True, f)
        _key_pose(star_100, f, loc=(0.02, 0.14, cz + 0.14), rot_deg=(90.0, t_s * 65.0, 0.0), scale=(0.95 * pop, 0.95 * pop, 1.0))
        _key_pose(cart["sambal"], f, scale=(1.0 + 0.28 * pop, 1.0 + 0.28 * pop, 1.0 + 0.28 * pop), rot_deg=(0, 0, 8.0 * math.sin(t_s * 12.0)))
        _key_camera(cam, focus, f, _lerp3((0.26, -1.62, cz + 0.22), (-0.14, -1.04, cz + 0.16), bu), (0.02, 0.08, cz + 0.10), lens_mm=_lerp(42.0, 56.0, bu), fstop=2.4)
    _set_vis_recursive(star_100, False, f1)
    _key_pose(cart["sambal"], f1, scale=(1, 1, 1), rot_deg=(0, 0, 0))

    # =========================================================================
    # S08_SteamEarsPanic: Red heat mood + shaking head + twin red steam ear jets (arms lowered clear!)
    # =========================================================================
    sh = shots["S08_SteamEarsPanic"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        _set_v5_sky(lrig, "meteor_dusk", f)
        _key_fx_light(fx_light, f, (-0.52, -0.35, 1.25), 260.0 * u, (1.0, 0.24, 0.06))
        _key_pose(mb, f, scale=(max(0.01, 1.0 - u * 3.0),) * 3)
        shv = 12.0 * math.sin(t_s * 34.0) * u
        _key_pose(trex["root"], f, loc=(-0.74, -0.18, 0.0), rot_deg=(0, 0, 28.0 + shv * 0.4))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(-8.0 - 8.0 * u, shv * 0.3, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(48.0, 0, 26.0)); _key_pose(trex["arm_r"], f, rot_deg=(48.0, 0, -26.0))
        _key_pose(trex["head"], f, rot_deg=(-12.0 * u, shv * 0.6, 0))
        _key_pose(trex["jaw"], f, rot_deg=(12.0 + 20.0 * u, 0, 0))
        _apply_natural_eye_acting(trex, f, "shock", allow_blink=False)
        for ei, ob in enumerate(ear_steams):
            sgn = -1.0 if ei % 2 == 0 else 1.0
            cy = (u * 2.8 + ei / len(ear_steams)) % 1.0
            _set_vis_recursive(ob, True, f)
            sc = max(0.05, math.sin(cy * math.pi) * (0.85 + 0.65 * cy))
            _key_pose(ob, f, loc=(-0.56 + sgn * (0.18 + 0.48 * cy), -0.26, 1.06 + 0.44 * cy), rot_deg=(cy * 120.0, ei * 35.0, 0), scale=(sc, sc, sc))
        _key_camera(cam, focus, f, _lerp3((-0.18, -2.35, 1.04), (-0.42, -1.78, 1.02), bu), (-0.54, -0.22, 0.94), lens_mm=_lerp(36.0, 44.0, bu), fstop=2.8)
    for ob in ear_steams:
        _set_vis_recursive(ob, False, f1)

    # =========================================================================
    # S09_DragonFireBlast: BLAAAAR! Cartoon Dragon Fire + Sooty Smoke Clouds!
    # =========================================================================
    sh = shots["S09_DragonFireBlast"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(extra["fire_root"], True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.25)
        _set_v5_sky(lrig, "soft_spark", f)
        blast = min(1.0, u * 4.5) * (1.0 - max(0.0, (u - 0.80) / 0.20) * 0.4)
        _key_fx_light(fx_light, f, (0.15, -0.28, 1.05), 680.0 * blast, (1.0, 0.46, 0.10))
        _key_pose(trex["root"], f, loc=(-0.74, -0.18, 0.0), rot_deg=(0, 0, 74.0))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(8.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(6.0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(-4.0 + 3.0 * math.sin(t_s * 24.0), 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(38.0, 0, 0))
        _key_pose(extra["fire_root"], f, scale=(0.85 + 0.35 * math.sin(t_s * 30.0), max(0.1, blast * 1.15), 0.85 + 0.35 * math.cos(t_s * 26.0)))
        _apply_natural_eye_acting(trex, f, "shock", allow_blink=False)

        # Blue leaps backward in panic while soot clouds burst around cart & Blue!
        _key_pose(blue["root"], f, loc=(_lerp(0.56, 1.28, _smootherstep(u)), -0.22, 0.45 * math.sin(min(1.0, u * 1.4) * math.pi)), rot_deg=(-25.0 * u, 18.0 * math.sin(t_s * 16.0), -64.0))
        _apply_natural_eye_acting(blue, f, "shock", allow_blink=False)
        for pi, ob in enumerate(fire_puffs):
            cy = (u * 3.2 + pi / len(fire_puffs)) % 1.0
            _set_vis_recursive(ob, True, f)
            sc = max(0.08, math.sin(cy * math.pi) * (0.85 + 0.75 * cy))
            _key_pose(ob, f, loc=(-0.18 + 1.15 * cy, -0.22 + 0.14 * math.sin(cy * 9.0 + pi), 0.92 + 0.16 * math.cos(cy * 7.0 + pi)), rot_deg=(cy * 180.0, pi * 55.0, 0), scale=(sc, sc, sc))
        for pi, ob in enumerate(soot_puffs):
            ang = pi * 2.0 * math.pi / len(soot_puffs)
            _key_fx_burst_puff(ob, f, f0 + 4, 48, (0.38, 0.18, 0.48), (0.38 + 1.15 * math.cos(ang), 0.18 + 0.65 * math.sin(ang), 0.88 + 0.45 * math.sin(ang * 2.0)), max_s=1.35)
        _key_camera(cam, focus, f, _lerp3((0.42, -3.65, 1.12), (-0.12, -3.22, 1.02), bu), (0.08, 0.05, 0.78), lens_mm=_lerp(30.0, 34.5, bu), fstop=3.4)
    _set_vis_recursive(extra["fire_root"], False, f1)
    for ob in soot_puffs + fire_puffs:
        _set_vis_recursive(ob, False, f1)

    # =========================================================================
    # S10_BukitPunchlineLoop: Bukit-Saurus rises calmly! Deadpan punchline!
    # =========================================================================
    sh = shots["S10_BukitPunchlineLoop"]; f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1); t_s = f / float(FPS); bu = _bell_alive(u, 0.24)
        _set_v5_sky(lrig, "daylight", f)
        _key_fx_light(fx_light, f, (0.0, 0.0, 2.0), 0.0)
        ru = _smootherstep(min(1.0, u / 0.58))
        _key_pose(plateau, f, loc=(0.0, 0.0, _lerp(0.0, 1.85, ru)), rot_deg=(1.2 * math.sin(t_s * 14.0) * (1.0 - ru), 0.0, 0.0))
        _key_pose(bs["head"], f, rot_deg=(0.0, -8.0 * math.sin(t_s * 3.0), -22.0 * ru))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 14.0 + 12.0 * max(0.0, math.sin((u - 0.55) * 14.0)) if u > 0.55 else 4.0, 0.0))
        _key_pose(trex["root"], f, loc=(-0.74, -0.18, 0.0), rot_deg=(0, 0, -14.0))
        _key_pose(trex["jaw"], f, rot_deg=(28.0, 0, 0))
        _key_pose(blue["root"], f, loc=(1.10, -0.22, 0.0), rot_deg=(0, 0, -45.0))
        _key_camera(cam, focus, f, _lerp3((0.18, -3.55, 1.18), (2.45, -7.85, 1.82), bu), _lerp3((0.0, 0.15, 0.92), (0.35, -0.25, 0.92), bu), lens_mm=_lerp(31.0, 25.5, bu), fstop=4.2)

    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Verify 3D Camera Smoothness across ALL 10 shots!
    for sid, sh in shots.items():
        a, b = sh["start_frame"], sh["end_frame"] - 1
        ds, dl = [], []
        prev = None
        for f in range(a, b + 1):
            scene.frame_set(f); p = cam.location.copy(); l = cam.data.lens
            if prev is not None:
                ds.append((p - prev[0]).length); dl.append(abs(l - prev[1]))
            prev = (p, l)
        pks = sum(1 for i in range(1, len(ds) - 1) if ds[i] > ds[i - 1] and ds[i] > ds[i + 1])
        print(f"[EP02 CAM3D] {sid}: peaks={pks} min_dp={min(ds):.4f} max_dp={max(ds):.4f} max_dl={max(dl):.4f}", flush=True)

    # Render crisp 10-shot Stage 2 Audit Tiles (exact 360x640)!
    QA_DIR.mkdir(parents=True, exist_ok=True)
    configure_cycles_optix(scene, samples=10)
    scene.render.resolution_x = 360; scene.render.resolution_y = 640; scene.render.resolution_percentage = 100
    cull_cands = collect_cullable_environment_objects()
    for idx, (sid, sh) in enumerate(shots.items()):
        fr = int(sh["start_frame"] + (sh["end_frame"] - sh["start_frame"]) * 0.52)
        if sid == "S01_SlamCartMock":
            fr = sh["start_frame"] + 12
        elif sid == "S09_DragonFireBlast":
            fr = sh["start_frame"] + 26
        elif sid == "S10_BukitPunchlineLoop":
            fr = sh["end_frame"] - 12
        scene.frame_set(fr); bpy.context.view_layer.update()
        apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        scene.render.filepath = str(QA_DIR / f"ep02_s2_{idx:02d}.png")
        bpy.ops.render.render(write_still=True)

    print(f"[EP02 BUILD + STAGE2 DONE] {OUT_BLEND} ({total_frames}f) in {time.time()-t0:.1f}s", flush=True)
    return OUT_BLEND


if __name__ == "__main__":
    build_ep02_scene()
