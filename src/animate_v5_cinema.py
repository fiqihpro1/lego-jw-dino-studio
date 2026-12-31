"""V5 Fluid Cinema LEGO Jurassic World Animation (3-Joint Grounded Walks, Weight Shift, 3D Eye-Leads-Head, Follow-Through & 13 Calm Level-Horizon Shots!)."""
from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy
from bpy_extras import anim_utils
from mathutils import Vector

from src.config import DATA_DIR, FPS, QA_DIR, SCENES_DIR
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.lego_bricks import clear_mesh_cache
from src.lego_characters import _set_vis_recursive
from src.lego_jurassic_materials import clear_v4_material_cache
from src.lego_jw_models_v5 import build_all_characters_v5, set_dino_mood_v5
from src.lego_jw_world_v5 import build_world_v5, setup_v5_jw_cinema_lighting
from src.lego_materials import clear_material_cache
from src.scene_setup import configure_cycles_optix, point_camera_at

REXY_HIP_Z = 0.60
BLUE_HIP_Z = 0.235


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


def _smootherstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _ease_out_back(t: float, overshoot: float = 1.35) -> float:
    t = max(0.0, min(1.0, t))
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + overshoot * ((t - 1.0) ** 2)


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def _key_pose(obj: bpy.types.Object, frame: int, loc=None, rot_deg=None, scale=None) -> None:
    if loc is not None:
        obj.location = Vector(loc)
        obj.keyframe_insert(data_path="location", frame=frame)
    if rot_deg is not None:
        obj.rotation_mode = "XYZ"
        obj.rotation_euler = (
            math.radians(rot_deg[0]),
            math.radians(rot_deg[1]),
            math.radians(rot_deg[2]),
        )
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    if scale is not None:
        obj.scale = Vector(scale)
        obj.keyframe_insert(data_path="scale", frame=frame)


def _key_camera(
    cam: bpy.types.Object,
    focus: bpy.types.Object,
    frame: int,
    cam_loc: tuple[float, float, float],
    tgt_loc: tuple[float, float, float],
    lens_mm: float = 42.0,
    fstop: float = 3.5,
    roll_deg: float = 0.0,
) -> None:
    """Calm, level-horizon cinema camera key (default roll=0° so viewers' eyes stay comfortable!)."""
    point_camera_at(cam, focus, cam_loc, tgt_loc, roll_deg=roll_deg)
    cam.keyframe_insert(data_path="location", frame=frame)
    cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    focus.keyframe_insert(data_path="location", frame=frame)
    cam.data.lens = lens_mm
    cam.data.keyframe_insert(data_path="lens", frame=frame)
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.keyframe_insert(data_path="aperture_fstop", frame=frame)


def _key_fx_light(fx_light: bpy.types.Object, frame: int, loc: tuple[float, float, float], energy: float, color=(1.0, 0.65, 0.35)) -> None:
    fx_light.location = Vector(loc)
    fx_light.keyframe_insert(data_path="location", frame=frame)
    fx_light.data.energy = energy
    fx_light.data.color = color
    fx_light.data.keyframe_insert(data_path="energy", frame=frame)
    fx_light.data.keyframe_insert(data_path="color", frame=frame)


def _set_v5_sky(light_rig: dict, mood: str, frame: int | None = None) -> None:
    """Crisp sunlit LEGO Jurassic World outdoor light <-> gentle twilight storm dusk (zero harsh strobe!)."""
    sun_d = light_rig["sun"].data
    rim_d = light_rig["rim"].data
    bg = light_rig["bg_node"]
    mix_mood = light_rig["mood_mix"]

    if mood == "meteor_dusk":
        mix_mood.inputs[0].default_value = 0.80
        bg.inputs["Strength"].default_value = 0.82
        sun_d.energy = 2.10
        sun_d.color = (1.0, 0.72, 0.48)
        rim_d.energy = 155.0
    elif mood == "soft_spark":
        mix_mood.inputs[0].default_value = 0.46
        bg.inputs["Strength"].default_value = 1.15
        sun_d.energy = 3.10
        sun_d.color = (0.94, 0.93, 1.0)
        rim_d.energy = 180.0
    else:
        mix_mood.inputs[0].default_value = 0.0
        bg.inputs["Strength"].default_value = 0.95
        sun_d.energy = 4.6
        sun_d.color = (1.0, 0.96, 0.88)
        rim_d.energy = 128.0

    if frame is not None:
        mix_mood.inputs[0].keyframe_insert("default_value", frame=frame)
        bg.inputs["Strength"].keyframe_insert("default_value", frame=frame)
        sun_d.keyframe_insert("energy", frame=frame)
        sun_d.keyframe_insert("color", frame=frame)
        rim_d.keyframe_insert("energy", frame=frame)


def _apply_weighted_3joint_walk(
    dino: dict,
    frame: int,
    phase: float,
    stride_deg: float = 24.0,
    knee_lift_deg: float = 34.0,
    bounce_m: float = 0.036,
    weight_shift_m: float = 0.032,
) -> tuple[float, float, float, float]:
    """Fluid Pixar-style 3-joint dinosaur stride with lateral pelvic weight shift & flat-planted ankle counter-rotation!
    Returns (dz_bounce, lateral_pelvis_shift_x, hip_roll_y_deg, spine_counter_yaw_z_deg).
    """
    s_l = math.sin(phase)
    s_r = math.sin(phase + math.pi)
    lift_l = max(0.0, math.cos(phase))
    lift_r = max(0.0, math.cos(phase + math.pi))

    # Hip swing & natural passing knee fold
    hip_l = -stride_deg * s_l
    knee_l = knee_lift_deg * (lift_l ** 0.85)
    hip_r = -stride_deg * s_r
    knee_r = knee_lift_deg * (lift_r ** 0.85)

    # CRITICAL ANTI-SKATING: During stance phase (lift == 0), ankle EXACTLY counter-rotates -(hip + knee)
    # so the 3-toed foot stays 100% FLAT on the dirt! During swing phase, toes gently trail downward!
    ank_l = -(hip_l + knee_l) * (1.0 - 0.65 * lift_l) + 12.0 * lift_l
    ank_r = -(hip_r + knee_r) * (1.0 - 0.65 * lift_r) + 12.0 * lift_r

    _key_pose(dino["leg_l"], frame, rot_deg=(hip_l, 0.0, 0.0))
    _key_pose(dino["knee_l"], frame, rot_deg=(knee_l, 0.0, 0.0))
    _key_pose(dino["ankle_l"], frame, rot_deg=(ank_l, 0.0, 0.0))

    _key_pose(dino["leg_r"], frame, rot_deg=(hip_r, 0.0, 0.0))
    _key_pose(dino["knee_r"], frame, rot_deg=(knee_r, 0.0, 0.0))
    _key_pose(dino["ankle_r"], frame, rot_deg=(ank_r, 0.0, 0.0))

    # True contact-down-passing-up dinosaur weight cycle (sinks on contact, rises on passing!)
    dz = bounce_m * (0.5 - 0.5 * math.cos(2.0 * phase - 0.5))
    shift_x = -weight_shift_m * math.cos(phase)  # Shifts torso mass over standing foot!
    hip_roll_y = 6.2 * math.cos(phase)
    spine_yaw_z = -5.5 * s_l
    return dz, shift_x, hip_roll_y, spine_yaw_z


def _apply_weighted_3joint_crouch(dino: dict, frame: int, crouch_01: float, lean_bias: float = 0.0) -> float:
    """Grounded anticipation crouch keeping BOTH 3-toed feet planted 100% FLAT on the dirt via ankle compensation!"""
    c = max(0.0, min(1.0, crouch_01))
    hip_x = -26.0 * c + lean_bias
    knee_x = 50.0 * c
    ank_x = -(hip_x + knee_x)  # Exact flat sole lock!
    for tag in ("l", "r"):
        _key_pose(dino[f"leg_{tag}"], frame, rot_deg=(hip_x, 0.0, 0.0))
        _key_pose(dino[f"knee_{tag}"], frame, rot_deg=(knee_x, 0.0, 0.0))
        _key_pose(dino[f"ankle_{tag}"], frame, rot_deg=(ank_x, 0.0, 0.0))
    return -0.082 * c


def _apply_overlapping_tail(dino: dict, frame: int, t_s: float, amp: float = 10.0, freq: float = 4.6, pitch_bias: float = 0.0) -> None:
    """Fluid multi-segment phase-delayed overlapping tail counter-balance (zero stiff sine sticks!)."""
    for ti, tseg in enumerate(dino["tail_segs"]):
        delay = ti * 0.14  # Real physical wave propagation down tail!
        phase = (t_s - delay) * freq
        yaw = (amp + ti * 3.0) * math.sin(phase)
        pitch = pitch_bias + (2.6 + ti * 0.8) * math.cos(phase * 0.8)
        _key_pose(tseg, frame, rot_deg=(pitch, 0.0, yaw))


def _apply_natural_eye_acting(
    dino: dict,
    frame: int,
    mood: str,
    look_yaw: float = 0.0,
    look_pitch: float = 0.0,
    allow_blink: bool = True,
    blink_period: int = 58,
) -> None:
    """Natural periodic 3D eyelid blinking + live 3D eyeball look-at tracking!"""
    if allow_blink:
        cy = frame % blink_period
        if cy in (49, 50):
            set_dino_mood_v5(dino, "blink", frame=frame, look_yaw_deg=look_yaw, look_pitch_deg=look_pitch)
            return
    set_dino_mood_v5(dino, mood, frame=frame, look_yaw_deg=look_yaw, look_pitch_deg=look_pitch)


def _finalize_curves_v5(scene: bpy.types.Scene, cut_frames: set[int]) -> None:
    """Use smooth BEZIER (AUTO_CLAMPED) curves on all character motion, while keeping visibility & hard camera cuts crisp!"""
    for obj in bpy.data.objects:
        ad = getattr(obj, "animation_data", None)
        if ad is None or ad.action is None or ad.action_slot is None:
            continue
        cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
        for fc in cb.fcurves:
            is_vis = fc.data_path in ("hide_render", "hide_viewport")
            is_cam = obj.name in ("Main_Camera", "Focus_Target")
            for kp in fc.keyframe_points:
                f_int = int(round(kp.co.x))
                if is_vis or (is_cam and (f_int + 1 in cut_frames)):
                    kp.interpolation = "CONSTANT"
                else:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"
    for id_blk in [scene.world.node_tree if scene.world else None, *[o.data for o in bpy.data.objects if o.type == "LIGHT"]]:
        ad = getattr(id_blk, "animation_data", None) if id_blk else None
        if ad and ad.action and ad.action_slot:
            cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


def animate_v5_cinema_movie(timeline_path: Path, save_blend_path: Path) -> dict:
    """Build V5 Cinema-Grade LEGO Jurassic World Short (13 calm breathing shots, fluid 3-joint animation, 3D eye acting!)."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}
    cut_frames = {int(sh["start_frame"]) for sh in timeline["shots"] if int(sh["start_frame"]) > 0}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()
    clear_v4_material_cache()

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    configure_cycles_optix(scene, samples=18)
    light_rig = setup_v5_jw_cinema_lighting(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]
    fx_light = light_rig["fx_light"]

    world = build_world_v5()
    cast = build_all_characters_v5(world["plateau_parent"])

    plateau = world["plateau_parent"]
    bs = world["bukit_saurus"]
    trex = cast["trex"]
    blue = cast["raptor_blue"]
    skate = cast["skateboard"]
    ranger = cast["ranger"]
    apple = cast["apple"]
    cod_box = cast["cod_box"]
    meteor = cast["meteor"]
    birds = cast["birds"]
    frog = cast["frog"]
    butterflies = cast["butterflies"]
    mark_q = cast["mark_question"]
    mark_e = cast["mark_exclaim"]
    stud_pool = cast["stud_pool"]

    ped_x, ped_y, ped_z = world["apple_pedestal_world"]
    perch_x, perch_y, perch_z = world["tree_bird_perch_world"]
    frog_x, frog_y, frog_z = world["frog_spot_world"]

    leaf_starts = [tuple(lf.location) for lf in world["falling_leaves"]]
    cloud_starts = [tuple(cl.location) for cl in world["clouds"]]
    tree_base_rz = [math.degrees(tr.rotation_euler.z) for tr in world["trees"]]
    rng = random.Random(1993)

    # --- 1. AMBIENT LIVING ISLA NUBLAR WORLD (Gentle Palm Breeze, Drifting Clouds, Butterflies) ---
    s2 = shots["S02_RexyHeroRoar"]
    s10 = shots["S10_ImpactRangerCOD"]
    s13 = shots["S13_MegaSneezeFinale"]
    for f in range(total_frames):
        t_s = f / float(FPS)
        gust = 1.0
        if s2["start_frame"] + 6 <= f <= s2["end_frame"]:
            gust = 2.2
        elif s10["start_frame"] <= f <= s10["start_frame"] + 22:
            gust = 2.6
        elif s13["start_frame"] <= f < total_frames:
            gust = 3.2

        for ti, tr in enumerate(world["trees"]):
            sw_x = 1.4 * gust * math.sin(t_s * 1.45 + ti * 1.15)
            sw_y = 1.1 * gust * math.cos(t_s * 1.20 + ti * 0.90)
            _key_pose(tr, f, rot_deg=(sw_x, sw_y, tree_base_rz[ti]))

        for ci, cl in enumerate(world["clouds"]):
            cx, cy, cz = cloud_starts[ci]
            drift = t_s * (0.08 + 0.02 * (ci % 3)) * (1.0 if ci % 2 == 0 else -1.0)
            bob = 0.045 * math.sin(t_s * 1.0 + ci)
            _key_pose(cl, f, loc=(cx + drift, cy, cz + bob))

        for fi, bf in enumerate(butterflies):
            ang = t_s * 1.8 + fi * math.pi
            bx = -0.85 + fi * 1.70 + 0.34 * math.cos(ang)
            by = 0.38 + 0.25 * math.sin(ang * 1.4)
            bz = 0.66 + 0.14 * math.sin(ang * 2.2)
            flap = 48.0 * math.sin(t_s * 24.0 + fi)
            _key_pose(bf["root"], f, loc=(bx, by, bz), rot_deg=(0, 0, math.degrees(ang) + 90))
            _key_pose(bf["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(bf["wing_r"], f, rot_deg=(0, -flap, 0))

    # --- INITIAL STATE @ FRAME 0 ---
    _set_v5_sky(light_rig, "daylight", frame=0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 2.5), 0.0)
    _key_pose(plateau, 0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    for leg in bs["legs"]:
        _set_vis_recursive(leg, False, frame=0)
        _key_pose(leg, 0, rot_deg=(0, 0, 0))
    _key_pose(bs["neck"], 0, loc=(1.10, -0.70, -0.95), rot_deg=(0, 0, 12))
    _key_pose(bs["head"], 0, rot_deg=(0, 0, -55), scale=(1.22, 1.22, 1.22))
    _key_pose(bs["jaw"], 0, rot_deg=(0, 0, 0))
    _key_pose(bs["tail"], 0, rot_deg=(0, 0, 0))
    _key_pose(blue["shades"], 0, loc=(0.0, -0.108, 0.245))

    for obj in [
        trex["claw_l"], trex["claw_r"], trex["eye_pop_l"], trex["eye_pop_r"],
        blue["root"], blue["shades"], skate["root"], ranger["root"], cod_box,
        meteor["root"], mark_q, mark_e, *stud_pool,
    ]:
        _set_vis_recursive(obj, False, frame=0)
    _set_vis_recursive(apple, True, frame=0)
    _key_pose(apple, 0, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
    _key_pose(frog["root"], 0, loc=(frog_x, frog_y, frog_z), rot_deg=(0, 0, -35))

    # =========================================================================
    # S01_GateEstablish: Calm Slow Push-In through Feathered Palms to JURASSIC PARK Gate & Living Breathing Rexy!
    # =========================================================================
    sh = shots["S01_GateEstablish"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for b in birds:
        _set_vis_recursive(b["root"], True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        breath = math.sin(t_s * 3.0)
        # Eye-leads-head curious glance: 3D eyes look right toward apple at u=0.45, head follows 5 frames later!
        eye_yaw = _lerp(-10.0, 22.0, _smootherstep(max(0.0, (u - 0.35) / 0.35)))
        head_yaw = _lerp(-6.0, 18.0, _smootherstep(max(0.0, (u - 0.45) / 0.42)))
        dz = _apply_weighted_3joint_crouch(trex, f, 0.06 + 0.03 * breath)

        _key_pose(trex["root"], f, loc=(-0.22, -0.10, dz), rot_deg=(0, 0, -14.0), scale=(1.0, 1.0, 1.0 + 0.012 * breath))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(5.0 + 1.8 * breath, 1.5 * math.sin(t_s * 1.5), 0))
        _key_pose(trex["neck"], f, rot_deg=(-4.0 - 1.2 * breath, 0, head_yaw * 0.45))
        _key_pose(trex["head"], f, rot_deg=(-3.0, 3.0 * math.sin(u * math.pi), head_yaw * 0.70))
        _key_pose(trex["jaw"], f, rot_deg=(5.0 + 2.5 * breath, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-14.0 + 4.0 * breath, 0, 12.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-14.0 + 4.0 * breath, 0, -12.0))
        _apply_overlapping_tail(trex, f, t_s, amp=8.5, freq=3.6)
        _apply_natural_eye_acting(trex, f, "alert", look_yaw=eye_yaw, look_pitch=-4.0, allow_blink=True)

        for bi, b in enumerate(birds):
            _key_pose(b["root"], f, loc=(perch_x + bi * 0.18, perch_y, perch_z), rot_deg=(0, 0, -52.0 + 8.0 * math.sin(t_s * 3.0 + bi)))
            _key_pose(b["wing_l"], f, rot_deg=(0, 8.0 * math.sin(t_s * 5.0 + bi), 0))
            _key_pose(b["wing_r"], f, rot_deg=(0, -8.0 * math.sin(t_s * 5.0 + bi), 0))

        # CALM, LEVEL-HORIZON SLOW PUSH-IN framing full JURASSIC PARK Gate + Rexy + Apple!
        su = _smootherstep(u)
        cpos = _lerp3((-0.10, -4.15, 1.55), (-0.18, -3.15, 1.15), su)
        tgt = _lerp3((0.0, 0.75, 1.32), (-0.10, 0.15, 0.96), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(30.0, 36.0, su), fstop=3.8, roll_deg=0.0)

    # =========================================================================
    # S02_RexyHeroRoar: Stately Calm Hero Medium Close-Up — Anticipation Inhale -> Mighty Roar -> Follow-Through Settle!
    # =========================================================================
    sh = shots["S02_RexyHeroRoar"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # True 3-phase animation: Anticipation dip (0..0.22) -> Explosive Roar arc (0.22..0.72) -> Organic Settle (0.72..1.0)!
        if u < 0.22:
            au = _smootherstep(u / 0.22)
            dz = _apply_weighted_3joint_crouch(trex, f, 0.10 + 0.58 * au)
            body_p = _lerp(5.0, 22.0, au)
            neck_p = _lerp(-4.0, 12.0, au)
            head_p = _lerp(-3.0, 8.0, au)
            jaw_o = _lerp(6.0, 10.0, au)
            mood = "fierce"
        elif u < 0.76:
            ru = (u - 0.22) / 0.54
            pop = _ease_out_back(min(1.0, ru * 2.2), overshoot=0.9)
            dz = _apply_weighted_3joint_crouch(trex, f, max(0.0, 0.68 * (1.0 - min(1.0, ru * 2.8))))
            vib = math.sin(ru * math.pi * 8.0) * math.exp(-ru * 1.4)
            body_p = _lerp(22.0, -8.0, min(1.0, pop)) - 2.0 * vib
            neck_p = _lerp(12.0, -14.0, min(1.0, pop))
            head_p = _lerp(8.0, -10.0, min(1.0, pop))
            jaw_o = _lerp(10.0, 38.0, min(1.0, pop)) + 4.5 * vib
            mood = "fierce"
        else:
            su_s = _smootherstep((u - 0.76) / 0.24)
            dz = _apply_weighted_3joint_crouch(trex, f, 0.08 * su_s)
            body_p = _lerp(-8.0, 6.0, su_s)
            neck_p = _lerp(-14.0, -2.0, su_s)
            head_p = _lerp(-10.0, 2.0, su_s)
            jaw_o = _lerp(36.0, 10.0, su_s)
            mood = "alert"

        _key_pose(trex["root"], f, loc=(-0.22, -0.10, dz), rot_deg=(0, 0, -16.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(body_p, 2.0 * math.sin(t_s * 4.5), 0))
        _key_pose(trex["neck"], f, rot_deg=(neck_p, 0, 3.0 * math.sin(t_s * 6.0)))
        _key_pose(trex["head"], f, rot_deg=(head_p, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(jaw_o, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-18.0 + 12.0 * math.sin(t_s * 10.0), 0, 14.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-18.0 - 12.0 * math.sin(t_s * 10.0), 0, -14.0))
        _apply_overlapping_tail(trex, f, t_s, amp=13.0, freq=5.5)
        _apply_natural_eye_acting(trex, f, mood, look_yaw=-4.0, look_pitch=0.0, allow_blink=(u > 0.78))

        # Falling jungle leaves & startled LEGO parrots launch cleanly on roar!
        for li, lf in enumerate(world["falling_leaves"]):
            lx, ly, lz = leaf_starts[li]
            du = max(0.0, (u - 0.28 - (li % 4) * 0.05) / 0.65)
            if du > 0.0:
                td = min(1.0, du)
                nz = max(0.03, lz * (1.0 - _ease_in_out_cubic(td)))
                _key_pose(lf, f, loc=(lx + 0.25 * math.sin(td * 9.0 + li), ly + 0.12 * td, nz), rot_deg=(td * 300, td * 180, li * 36))
            else:
                _key_pose(lf, f, loc=(lx, ly, lz), rot_deg=(0, 0, li * 36))

        for bi, b in enumerate(birds):
            bu = max(0.0, (u - 0.30 - bi * 0.06) / 0.65)
            es = _smootherstep(min(1.0, bu))
            bx = perch_x + bi * 0.18 + es * (2.6 + bi * 0.4)
            by = perch_y + es * 0.85
            bz = perch_z + es * (1.40 + bi * 0.25) + 0.08 * math.sin(bu * 16.0)
            flap = 54.0 * math.sin(t_s * 30.0 + bi * 1.4)
            _key_pose(b["root"], f, loc=(bx, by, bz), rot_deg=(-18.0 * es, 0, -68.0))
            _key_pose(b["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(b["wing_r"], f, rot_deg=(0, -flap, 0))

        # Calm stately slight push-in (level horizon roll=0°!) keeping Rexy's eyes steady on upper third!
        su = _smootherstep(u)
        cpos = _lerp3((0.28, -2.35, 0.86), (-0.08, -2.02, 0.94), su)
        _key_camera(cam, focus, f, cpos, (-0.22, -0.10, 0.88), lens_mm=_lerp(40.0, 46.0, su), fstop=3.4, roll_deg=0.0)

    for b in birds:
        _set_vis_recursive(b["root"], False, frame=f1)

    # =========================================================================
    # S03_WalkToApple: Fluid 3-Joint Weighted Dinosaur Walk (Flat Ankle Lock, Pelvis Weight Shift, Eyes Lock Apple!)
    # =========================================================================
    sh = shots["S03_WalkToApple"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool[:6]:
        _set_vis_recursive(st, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        walk_u = _smootherstep(min(1.0, u / 0.78))
        tx = _lerp(-0.96, -0.06, walk_u)

        if u < 0.78:
            # 3 weighted heavy dinosaur steps (exact step stride matches ground travel -> ZERO foot sliding!)
            ph = walk_u * math.pi * 3.0
            dz, shx, h_roll, sp_yaw = _apply_weighted_3joint_walk(trex, f, ph, stride_deg=24.0, knee_lift_deg=36.0, bounce_m=0.042, weight_shift_m=0.036)
            body_p = 10.0 + 3.5 * math.sin(2.0 * ph - 0.6)
            neck_p = 4.0 - 2.8 * math.sin(2.0 * ph - 1.1)  # Phase-delayed head bob!
            arm_p = 18.0 + 6.0 * math.sin(ph)
            mood = "alert"
        else:
            # Smooth weighted braking settle & eager forward lean toward red apple!
            lu = _smootherstep((u - 0.78) / 0.22)
            dz = _apply_weighted_3joint_crouch(trex, f, lu * 0.38)
            shx, h_roll, sp_yaw = 0.0, 0.0, 0.0
            body_p = _lerp(10.0, 26.0, lu)
            neck_p = _lerp(4.0, 10.0, lu)
            arm_p = _lerp(18.0, 42.0, lu)
            mood = "alert"

        _key_pose(trex["root"], f, loc=(tx, -0.08 + shx, dz), rot_deg=(0, 0, 82.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(body_p, h_roll, sp_yaw))
        _key_pose(trex["neck"], f, rot_deg=(neck_p, -h_roll * 0.45, -sp_yaw * 0.6))
        _key_pose(trex["head"], f, rot_deg=(10.0, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(7.0 + 5.0 * math.sin(t_s * 4.0), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(arm_p, 0, 8.0))
        _key_pose(trex["arm_r"], f, rot_deg=(arm_p, 0, -8.0))
        _apply_overlapping_tail(trex, f, t_s, amp=11.0, freq=5.2)
        _apply_natural_eye_acting(trex, f, mood, look_yaw=0.0, look_pitch=-16.0, allow_blink=True)

        for si in range(6):
            ang = si * (2.0 * math.pi / 6.0)
            hop = abs(math.sin(walk_u * math.pi * 3.0 + si * 0.5)) * (1.0 if u < 0.76 else 0.0)
            _key_pose(stud_pool[si], f, loc=(tx + 0.22 * math.cos(ang), -0.08 + 0.20 * math.sin(ang), 0.015 + 0.10 * hop), rot_deg=(f * 12, f * 8, si * 50))

        # Calm, smooth side-tracking dolly (level horizon roll=0°!) framing Rexy & glossy red Apple together!
        su = _smootherstep(u)
        cpos = _lerp3((-0.42, -2.55, 0.76), (0.28, -2.42, 0.76), su)
        tgt = _lerp3((tx + 0.24, -0.08, 0.62), (0.26, -0.08, 0.54), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=40.0, fstop=3.4, roll_deg=0.0)

    for st in stud_pool[:6]:
        _set_vis_recursive(st, False, frame=f1)

    # =========================================================================
    # S04_TinyArmsFail: Steady Medium Two-Shot — Eye-Glance Down -> Double Blink -> Weighted Squash-Stretch Hops!
    # =========================================================================
    sh = shots["S04_TinyArmsFail"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(mark_q, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        if u < 0.34:
            # Beat 1 (0..0.34): Comedic stillness — 3D eyes glance down at tiny 2-finger arms -> DOUBLE BLINK -> head tilts!
            dz = _apply_weighted_3joint_crouch(trex, f, 0.38)
            air_z, sq_z = dz, 1.0
            body_p = 26.0
            head_roll = 14.0 * _smootherstep(min(1.0, u / 0.28))
            flail = 0.25 * math.sin(t_s * 12.0)
            # Deliberate comedic double-blink at u=0.14 & u=0.24!
            is_dbl = (0.12 <= u <= 0.16) or (0.21 <= u <= 0.25)
            set_dino_mood_v5(trex, "blink" if is_dbl else "confused", frame=f, look_yaw_deg=-8.0, look_pitch_deg=-26.0)
        else:
            # Beat 2 (0.34..1.0): 2 weighted anticipation-crouch + elastic squash-stretch hops trying to reach apple!
            hu = (u - 0.34) / 0.66
            hop_ph = hu * math.pi * 4.0
            s_h = math.sin(hop_ph)
            air_z = max(0.0, s_h) * 0.16
            crouch = max(0.0, -s_h) * 0.58
            dz = _apply_weighted_3joint_crouch(trex, f, crouch)
            air_z = air_z if s_h > 0 else dz
            sq_z = 1.0 + 0.065 * max(0.0, s_h) - 0.055 * crouch
            body_p = 26.0 + 6.0 * max(0.0, s_h)
            head_roll = 12.0 * math.sin(t_s * 6.0)
            flail = math.sin(t_s * 22.0)
            _apply_natural_eye_acting(trex, f, "confused", look_yaw=0.0, look_pitch=-18.0, allow_blink=True)

        sq_xy = 1.0 / math.sqrt(sq_z)
        _key_pose(trex["root"], f, loc=(-0.06, -0.08, air_z), rot_deg=(0, 0, 78.0), scale=(sq_xy, sq_xy, sq_z))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(body_p, 3.0 * flail, 0))
        _key_pose(trex["neck"], f, rot_deg=(10.0, 0, 6.0 * math.sin(t_s * 6.0)))
        _key_pose(trex["head"], f, rot_deg=(8.0, head_roll, -12.0 * _smootherstep(min(1.0, u * 2.0))))
        _key_pose(trex["jaw"], f, rot_deg=(12.0 + 14.0 * abs(math.sin(t_s * 6.0)), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(46.0 + 24.0 * flail, 0, 16.0))
        _key_pose(trex["arm_r"], f, rot_deg=(46.0 - 24.0 * flail, 0, -16.0))
        _apply_overlapping_tail(trex, f, t_s, amp=14.0, freq=7.0)

        q_sc = _ease_out_back(min(1.0, u * 3.0))
        _key_pose(mark_q, f, loc=(-0.04, -0.08, 1.32 + 0.06 * math.sin(t_s * 6.5)), rot_deg=(0, 0, u * 220.0), scale=(q_sc, q_sc, q_sc))

        # Calm steady framing (zero Dutch spin!) showing tiny arms & red apple clearly side-by-side!
        su = _smootherstep(u)
        cpos = _lerp3((0.28, -2.42, 0.76), (0.26, -2.18, 0.72), su)
        _key_camera(cam, focus, f, cpos, (0.26, -0.08, 0.56), lens_mm=_lerp(40.0, 46.0, su), fstop=3.2, roll_deg=0.0)

    _set_vis_recursive(mark_q, False, frame=f1)

    # =========================================================================
    # S05_BlueSneaksSteals: Calm Two-Shot -> Smooth Pan to Predatory Crouched Raptor Blue Stealing Apple!
    # =========================================================================
    sh = shots["S05_BlueSneaksSteals"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(blue["root"], True, frame=f0)
    _set_vis_recursive(blue["shades"], False, frame=f0)
    tooth_orig_loc = tuple(trex["loose_tooth"].location)
    tooth_orig_rot = tuple(math.degrees(a) for a in trex["loose_tooth"].rotation_euler)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Agile crouched horizontal Velociraptor Blue stalks smoothly, hops onto rock, snatches apple & smirks at camera!
        _apply_overlapping_tail(blue, f, t_s, amp=13.0, freq=6.8)
        if u < 0.38:
            cu = _smootherstep(u / 0.38)
            bx = _lerp(1.48, 0.94, cu)
            bdz, bshx, bh_roll, bsp_yaw = _apply_weighted_3joint_walk(blue, f, cu * math.pi * 4.0, stride_deg=26.0, knee_lift_deg=32.0, bounce_m=0.022, weight_shift_m=0.018)
            _key_pose(blue["root"], f, loc=(bx, -0.08 + bshx, bdz), rot_deg=(0, 0, -84.0))
            _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(18.0, bh_roll, bsp_yaw))
            _key_pose(blue["neck"], f, rot_deg=(-12.0, -bh_roll * 0.5, 0))
            _key_pose(blue["head"], f, rot_deg=(-4.0, 0, 0))
            _key_pose(blue["beak"], f, rot_deg=(6.0, 0, 0))
            _apply_natural_eye_acting(blue, f, "smug", look_yaw=0.0, look_pitch=-8.0, allow_blink=True)
            _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        elif u < 0.65:
            cu = (u - 0.38) / 0.27
            bx = _lerp(0.94, ped_x + 0.16, _smootherstep(cu))
            bz = 0.26 * math.sin(cu * math.pi)
            _apply_weighted_3joint_crouch(blue, f, 0.28 * math.sin(cu * math.pi))
            _key_pose(blue["root"], f, loc=(bx, -0.08, bz), rot_deg=(0, 0, -84.0))
            _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(20.0 - 10.0 * math.sin(cu * math.pi), 0, 0))
            _key_pose(blue["neck"], f, rot_deg=(-10.0, 0, 0))
            _key_pose(blue["head"], f, rot_deg=(14.0 * math.sin(cu * math.pi), 0, 0))
            _key_pose(blue["wing_l"], f, rot_deg=(24.0 * math.sin(cu * math.pi), 0, -14.0))
            _key_pose(blue["wing_r"], f, rot_deg=(24.0 * math.sin(cu * math.pi), 0, 14.0))
            _apply_natural_eye_acting(blue, f, "alert", look_yaw=0.0, look_pitch=-12.0, allow_blink=False)
            if cu > 0.48:
                _key_pose(apple, f, loc=(bx - 0.18, -0.10, bz + 0.22), rot_deg=(0, 0, 0))
            else:
                _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        else:
            cu = (u - 0.65) / 0.35
            yaw_b = _lerp(-84.0, -28.0, _ease_out_back(min(1.0, cu * 1.7), overshoot=0.7))
            dz_b = _apply_weighted_3joint_crouch(blue, f, 0.16 * (1.0 - min(1.0, cu * 2.5)))
            _key_pose(blue["root"], f, loc=(ped_x + 0.16, -0.08, dz_b), rot_deg=(0, 0, yaw_b))
            _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(16.0, 0, 0))
            _key_pose(blue["neck"], f, rot_deg=(-10.0, 0, 10.0 * _smootherstep(min(1.0, cu * 2.0))))
            _key_pose(blue["head"], f, rot_deg=(-6.0, -8.0 * _smootherstep(min(1.0, cu * 2.0)), 8.0))
            _key_pose(blue["beak"], f, rot_deg=(22.0 * abs(math.sin(t_s * 12.0)), 0, 0))
            _key_pose(blue["wing_l"], f, rot_deg=(-10.0, 0, -14.0))
            _key_pose(blue["wing_r"], f, rot_deg=(-10.0, 0, 14.0))
            _apply_natural_eye_acting(blue, f, "smug", look_yaw=14.0, look_pitch=-4.0, allow_blink=True)
            _key_pose(apple, f, loc=(ped_x + 0.02, -0.32, 0.22), rot_deg=(0, 0, 0))

        # Rexy tries roaring, loose fang pops out & bounces cleanly, then Rexy freezes in shock watching Blue!
        dz_t = _apply_weighted_3joint_crouch(trex, f, 0.12)
        _key_pose(trex["root"], f, loc=(-0.06, -0.08, dz_t), rot_deg=(0, 0, 82.0), scale=(1, 1, 1))
        if u < 0.32:
            _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(22.0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(8.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(36.0, 0, 0))
            _apply_natural_eye_acting(trex, f, "fierce", look_yaw=0.0, look_pitch=-6.0, allow_blink=False)
        else:
            su_r = _ease_out_back(min(1.0, (u - 0.32) * 3.5), overshoot=0.6)
            _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(_lerp(22.0, 10.0, min(1.0, su_r)), 0, 0))
            _key_pose(trex["head"], f, rot_deg=(12.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(24.0, 0, 0))
            _apply_natural_eye_acting(trex, f, "shock", look_yaw=0.0, look_pitch=-10.0, allow_blink=True)
        _apply_overlapping_tail(trex, f, t_s, amp=10.0, freq=5.5)

        if u < 0.18:
            _key_pose(trex["loose_tooth"], f, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)
        else:
            tu = min(1.0, (u - 0.18) / 0.38)
            tx_l = tooth_orig_loc[0]
            ty_l = tooth_orig_loc[1] - 0.34 * tu
            bounce = abs(math.sin(tu * math.pi * 2.0)) * (1.0 - tu) * 0.14
            tz_l = tooth_orig_loc[2] + bounce - 0.56 * (tu ** 1.35)
            trex["loose_tooth"].location = Vector((tx_l, ty_l, tz_l))
            bpy.context.view_layer.update()
            wpos = trex["loose_tooth"].matrix_world.translation.copy()
            if wpos.z < 0.03:
                wpos.z = 0.03
                loc_c = trex["head"].matrix_world.inverted() @ wpos
                tx_l, ty_l, tz_l = loc_c.x, loc_c.y, loc_c.z
            _key_pose(trex["loose_tooth"], f, loc=(tx_l, ty_l, tz_l), rot_deg=(tu * 380, tu * 190, 0))

        # Calm level-horizon tracking pan from two-shot right onto cheeky crouched Raptor Blue!
        su = _smootherstep(u)
        cpos = _lerp3((0.36, -2.40, 0.72), (0.56, -1.62, 0.52), su)
        tgt = _lerp3((0.34, -0.08, 0.52), (ped_x + 0.12, -0.16, 0.32), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 46.0, su), fstop=3.2, roll_deg=0.0)

    _key_pose(trex["loose_tooth"], f1, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)

    # =========================================================================
    # S06_BlueSnapSkate: Smooth Gentle Arc as Blue Snap-Builds LEGO Skateboard & Hops On!
    # =========================================================================
    sh = shots["S06_BlueSnapSkate"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(skate["root"], True, frame=f0)
    part_scatters = [
        (rng.uniform(-0.58, 0.58), rng.uniform(-0.48, 0.48), rng.uniform(0.10, 0.46), rng.uniform(-160, 160))
        for _ in skate["parts"]
    ]
    sx_pos, sy_pos = 0.72, -0.50

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        _key_pose(skate["root"], f, loc=(sx_pos, sy_pos, 0.0), rot_deg=(0, 0, -90.0))

        for pi, part in enumerate(skate["parts"]):
            aloc = tuple(part["assembled_loc"])
            arot = tuple(math.degrees(a) for a in part["assembled_rot"])
            p_start = (pi / float(len(skate["parts"]))) * 0.42
            p_u = max(0.0, min(1.0, (u - p_start) / 0.22))
            es = _ease_out_back(p_u, overshoot=0.95)
            dx, dy, dz, drz = part_scatters[pi]
            loc_cur = (aloc[0] + dx * (1.0 - es), aloc[1] + dy * (1.0 - es), aloc[2] + dz * (1.0 - es) + 0.10 * math.sin(p_u * math.pi))
            rot_cur = (arot[0] + drz * 0.35 * (1.0 - p_u), arot[1], arot[2] + drz * (1.0 - p_u))
            _key_pose(part, f, loc=loc_cur, rot_deg=rot_cur)

        hop_u = _smootherstep(min(1.0, max(0.0, (u - 0.38) / 0.34)))
        cz = _lerp(0.22, 0.118, hop_u) + 0.15 * math.sin(hop_u * math.pi)
        # Springy knee cushion on skateboard landing (0.72..0.90)!
        land_c = 0.35 * math.sin(max(0.0, min(1.0, (u - 0.70) / 0.22)) * math.pi)
        _apply_weighted_3joint_crouch(blue, f, land_c)
        _key_pose(blue["root"], f, loc=(sx_pos, sy_pos, cz), rot_deg=(0, 0, _lerp(-28.0, -48.0, hop_u)))
        _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(16.0 + 6.0 * land_c, 0, 0))
        _key_pose(blue["head"], f, rot_deg=(-4.0, 0, 0))
        _key_pose(blue["beak"], f, rot_deg=(8.0, 0, 0))
        _apply_overlapping_tail(blue, f, t_s, amp=14.0, freq=6.8)
        _apply_natural_eye_acting(blue, f, "smug", look_yaw=10.0, look_pitch=-4.0, allow_blink=True)
        _key_pose(apple, f, loc=(sx_pos - 0.20, sy_pos - 0.18, cz + 0.24), rot_deg=(0, 0, 0))

        _apply_weighted_3joint_crouch(trex, f, 0.10)
        _key_pose(trex["root"], f, loc=(-0.22, 0.10, 0.0), rot_deg=(0, 0, 58.0))
        _key_pose(trex["jaw"], f, rot_deg=(28.0, 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=9.0, freq=4.5)
        _apply_natural_eye_acting(trex, f, "shock", look_yaw=12.0, look_pitch=-10.0, allow_blink=True)

        # Gentle calm slow arc (level horizon roll=0°!)
        su = _smootherstep(u)
        cpos = _lerp3((0.22, -2.05, 0.68), (0.98, -1.88, 0.56), su)
        _key_camera(cam, focus, f, cpos, (sx_pos - 0.06, sy_pos, 0.34), lens_mm=_lerp(38.0, 44.0, su), fstop=3.2, roll_deg=0.0)

    # =========================================================================
    # S07_BlueShadesKickflip: Cool Shades Drop -> Smooth Tracking Pan of Raptor Blue's Skateboard Kickflip!
    # =========================================================================
    sh = shots["S07_BlueShadesKickflip"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(blue["shades"], True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Shades drop crisply during first 28% of shot -> then Blue zooms & kickflips smoothly left!
        sh_u = _ease_out_back(min(1.0, u / 0.24), overshoot=0.9)
        _key_pose(blue["shades"], f, loc=(0.0, -0.108, _lerp(0.245, 0.106, sh_u)))

        ride_u = _smootherstep(max(0.0, (u - 0.28) / 0.72))
        bx = _lerp(sx_pos, -1.18, ride_u)
        by = sy_pos + 0.14 * math.sin(ride_u * math.pi * 2.0)

        # Clean Skateboard Kickflip between ride_u = 0.22..0.72!
        if 0.22 <= ride_u <= 0.72:
            ku = (ride_u - 0.22) / 0.50
            flip_z = 0.28 * math.sin(ku * math.pi)
            board_roll = 360.0 * _smootherstep(ku)
            r_jump = 0.34 * math.sin(ku * math.pi)
            crouch_b = 0.35 * math.sin(ku * math.pi)
        else:
            flip_z, board_roll, r_jump, crouch_b = 0.0, 0.0, 0.0, 0.12

        _apply_weighted_3joint_crouch(blue, f, crouch_b)
        _key_pose(skate["root"], f, loc=(bx, by, flip_z), rot_deg=(0.0, board_roll, -90.0))
        for part in skate["parts"]:
            aloc = tuple(part["assembled_loc"])
            arot = tuple(math.degrees(a) for a in part["assembled_rot"])
            if "Wheel" in part.name:
                arot = (ride_u * 1440.0, arot[1], arot[2])
            _key_pose(part, f, loc=aloc, rot_deg=arot)

        _key_pose(blue["root"], f, loc=(bx, by, 0.118 + r_jump), rot_deg=(0, 0, _lerp(-48.0, -82.0, min(1.0, ride_u * 2.5))))
        _key_pose(blue["body"], f, loc=(0, 0, BLUE_HIP_Z), rot_deg=(18.0, 0, 0))
        _key_pose(blue["wing_l"], f, rot_deg=(-22.0 * math.sin(min(1.0, ride_u) * math.pi), 0, -14.0))
        _key_pose(blue["wing_r"], f, rot_deg=(-22.0 * math.sin(min(1.0, ride_u) * math.pi), 0, 14.0))
        _apply_overlapping_tail(blue, f, t_s, amp=16.0, freq=8.5)
        _apply_natural_eye_acting(blue, f, "smug", look_yaw=8.0, look_pitch=0.0, allow_blink=False)
        _key_pose(apple, f, loc=(bx - 0.22, by - 0.08, 0.34 + r_jump), rot_deg=(0, 0, 0))

        # Calm level tracking camera framed squarely on Blue's shaded face, red Apple & Skateboard with clean snout margin!
        cpos = (_lerp(0.24, -0.58, ride_u), _lerp(-1.90, -2.08, ride_u), _lerp(0.50, 0.56, ride_u))
        tgt = (_lerp(0.42, bx - 0.04, min(1.0, ride_u * 2.5)), by, 0.38 + flip_z * 0.55)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 36.0, ride_u), fstop=3.2, roll_deg=0.0)

    # =========================================================================
    # S08_RexyEyePopChase: Steady Front-3/4 Comedy Shot — Pop-Out Eyes -> Angry 3D Eyelid Squint -> Heavy Weighted Chase!
    # =========================================================================
    sh = shots["S08_RexyEyePopChase"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Keep Blue zooming cleanly off foreground-left
        bx = _lerp(-1.18, -1.65, _smootherstep(u))
        _key_pose(skate["root"], f, loc=(bx, -0.45, 0.0), rot_deg=(0, 0, -90.0))
        _key_pose(blue["root"], f, loc=(bx, -0.45, 0.118), rot_deg=(0, 0, -82.0))
        _key_pose(apple, f, loc=(bx - 0.22, -0.50, 0.34), rot_deg=(0, 0, 0))

        # Rexy Eye-Pop (0..0.40) -> Weighted 3-Joint Angry Sprint Chase (0.40..1.0)!
        chase_u = _smootherstep(max(0.0, (u - 0.35) / 0.65))
        tx = _lerp(-0.18, -0.82, chase_u)
        if u < 0.35:
            dz = _apply_weighted_3joint_crouch(trex, f, 0.25 * math.sin((u / 0.35) * math.pi))
            shx, h_roll, sp_yaw = 0.0, 0.0, 0.0
        else:
            dz, shx, h_roll, sp_yaw = _apply_weighted_3joint_walk(trex, f, chase_u * math.pi * 4.0, stride_deg=30.0, knee_lift_deg=42.0, bounce_m=0.050, weight_shift_m=0.040)

        _key_pose(trex["root"], f, loc=(tx, 0.16 + shx, dz), rot_deg=(0, 0, _lerp(32.0, -28.0, _smootherstep(min(1.0, u * 1.4)))))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(16.0, h_roll, sp_yaw))
        _key_pose(trex["neck"], f, rot_deg=(2.0, -h_roll * 0.4, -sp_yaw * 0.5))
        _key_pose(trex["head"], f, rot_deg=(0.0, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(30.0 + 5.0 * math.sin(t_s * 14.0), 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=16.0, freq=8.5)

        eye_pop_active = 0.05 <= u <= 0.42
        _set_vis_recursive(trex["eye_pop_l"], eye_pop_active, frame=f)
        _set_vis_recursive(trex["eye_pop_r"], eye_pop_active, frame=f)
        # Hide real 3D eyeballs inside sockets while cartoon pop-out eyes shoot forward (ZERO 4-eyes overlap!)
        for _et in ("L", "R"):
            _set_vis_recursive(trex["eyes_3d"][_et]["ball"], not eye_pop_active, frame=f)
        if eye_pop_active:
            pop_ext = math.sin(((u - 0.05) / 0.37) * math.pi)
            _key_pose(
                trex["eye_pop_l"], f,
                loc=(0.118 + 0.028 * pop_ext, -0.102 - 0.058 * pop_ext, 0.172),
                rot_deg=(0.0, 0.0, 26.0),
                scale=(1.0 + 0.15 * pop_ext, 1.0 + 0.48 * pop_ext, 1.0 + 0.15 * pop_ext),
            )
            _key_pose(
                trex["eye_pop_r"], f,
                loc=(-0.118 - 0.028 * pop_ext, -0.102 - 0.058 * pop_ext, 0.172),
                rot_deg=(0.0, 0.0, -26.0),
                scale=(1.0 + 0.15 * pop_ext, 1.0 + 0.48 * pop_ext, 1.0 + 0.15 * pop_ext),
            )
            set_dino_mood_v5(trex, "none", frame=f)
        else:
            _apply_natural_eye_acting(trex, f, "angry", look_yaw=10.0, look_pitch=-8.0, allow_blink=False)

        _set_vis_recursive(mark_e, u >= 0.38, frame=f)
        if u >= 0.38:
            _key_pose(mark_e, f, loc=(tx, 0.16, 1.44 + 0.05 * math.sin(t_s * 12.0)), rot_deg=(0, 0, 0))
        for idx_s, st in enumerate(stud_pool[16:28]):
            su_p = (u * 2.4 + idx_s * 0.17) % 1.0
            ang = idx_s * 0.55 + t_s * 2.2
            _key_pose(st, f, loc=(tx + 0.24 * su_p * math.cos(ang), 0.16 + 0.20 * su_p * math.sin(ang), 1.30 + 0.42 * su_p), rot_deg=(su_p * 300, 0, idx_s * 45))

        su = _smootherstep(u)
        cpos = _lerp3((-0.18, -2.20, 0.90), (-0.52, -2.38, 0.86), su)
        tgt = _lerp3((tx - 0.05, 0.10, 0.88), (tx - 0.10, 0.04, 0.82), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 36.0, su), fstop=3.4, roll_deg=0.0)

    _set_vis_recursive(trex["eye_pop_l"], False, frame=f1)
    _set_vis_recursive(trex["eye_pop_r"], False, frame=f1)
    for _et in ("L", "R"):
        _set_vis_recursive(trex["eyes_3d"][_et]["ball"], True, frame=f1)
    _set_vis_recursive(mark_e, False, frame=f1)
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, False, frame=f1)

    _set_v5_sky(light_rig, "daylight", frame=shots["S09_MeteorSkyPanic"]["start_frame"] - 1)
    _key_fx_light(fx_light, shots["S09_MeteorSkyPanic"]["start_frame"] - 1, (0.0, 0.0, 2.5), 0.0)

    # =========================================================================
    # S09_MeteorSkyPanic: Smooth Sky Tilt to Flaming Craggy Meteor -> Wide-Eyed 3D Reaction!
    # =========================================================================
    sh = shots["S09_MeteorSkyPanic"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(meteor["root"], True, frame=f0)
    _key_pose(meteor["shell_l"], f0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    _key_pose(meteor["shell_r"], f0, loc=(0, 0, 0), rot_deg=(0, 0, 0))

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        if 0.08 <= u <= 0.16:
            _set_v5_sky(light_rig, "soft_spark", frame=f)
        else:
            _set_v5_sky(light_rig, "meteor_dusk", frame=f)

        m_pos = _lerp3((2.0, 2.8, 5.6), (0.58, -0.06, 1.25), u ** 1.2)
        _key_pose(meteor["root"], f, loc=m_pos, rot_deg=(28.0 + u * 60.0, -24.0, u * 240.0), scale=(1.32, 1.32, 1.32))
        _key_fx_light(fx_light, f, (m_pos[0], m_pos[1] - 0.3, m_pos[2] - 0.2), 380.0 + 80.0 * math.sin(t_s * 18.0), (1.0, 0.56, 0.24))
        for fi, fst in enumerate(meteor["fire_studs"]):
            _key_pose(fst, f, scale=(1.0, 1.0, 1.0 + 0.30 * math.sin(t_s * 22.0 + fi)))

        shiver = 2.8 * math.sin(t_s * 30.0)
        dz = _apply_weighted_3joint_crouch(trex, f, 0.28)
        _key_pose(trex["root"], f, loc=(-0.34, 0.05, dz), rot_deg=(0, 0, -14.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(-12.0, shiver * 0.4, 0))
        _key_pose(trex["neck"], f, rot_deg=(-24.0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(-20.0 + shiver, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(32.0 + 3.0 * math.sin(t_s * 16.0), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-52.0 + shiver, 0, 18.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-52.0 - shiver, 0, -18.0))
        _apply_overlapping_tail(trex, f, t_s, amp=8.0, freq=12.0)
        _apply_natural_eye_acting(trex, f, "doom", look_yaw=0.0, look_pitch=20.0, allow_blink=False)

        _apply_weighted_3joint_crouch(blue, f, 0.20)
        _key_pose(skate["root"], f, loc=(0.44, -0.10, 0.0), rot_deg=(0, 0, -25.0))
        _key_pose(blue["root"], f, loc=(0.44, -0.10, 0.118), rot_deg=(-10.0, shiver, -18.0))
        _key_pose(blue["head"], f, rot_deg=(-36.0, 0, 0))
        _key_pose(blue["beak"], f, rot_deg=(24.0, 0, 0))
        _apply_natural_eye_acting(blue, f, "shock", look_yaw=0.0, look_pitch=22.0, allow_blink=False)
        _key_pose(apple, f, loc=(0.30, -0.32, 0.34), rot_deg=(0, 0, 0))
        _key_pose(frog["root"], f, loc=(0.86, 0.24, 0.02), rot_deg=(-36.0, shiver, -25.0))

        # Calm level-horizon tilt down from Meteor to panicking Rexy & Blue!
        if u < 0.52:
            su = _smootherstep(u / 0.52)
            _key_camera(cam, focus, f, _lerp3((-0.25, -2.85, 0.52), (0.05, -2.55, 0.62), su), m_pos, lens_mm=_lerp(36.0, 44.0, su), fstop=4.0, roll_deg=0.0)
        else:
            su = _smootherstep((u - 0.52) / 0.48)
            _key_camera(cam, focus, f, _lerp3((0.10, -2.75, 0.78), (0.10, -2.45, 0.72), su), (0.10, 0.0, 0.62), lens_mm=_lerp(36.0, 40.0, su), fstop=3.4, roll_deg=0.0)

    # =========================================================================
    # S10_ImpactRangerCOD: Grounded Impact -> Meteor Splits -> Classic LEGO Ranger Minifig Waves with COD Crate!
    # =========================================================================
    sh = shots["S10_ImpactRangerCOD"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool[28:56]:
        _set_vis_recursive(st, True, frame=f0)
    blast_dirs = [
        (rng.uniform(-1.55, 1.55), rng.uniform(-1.15, 1.25), rng.uniform(0.9, 2.3), rng.uniform(-400, 400))
        for _ in range(28)
    ]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        shk_amp = 0.075 * math.exp(-u * 10.0)
        shx = shk_amp * math.sin(t_s * 50.0)
        shz = shk_amp * math.cos(t_s * 44.0)

        _key_pose(meteor["root"], f, loc=(0.58, -0.10, 0.08), rot_deg=(0, 0, 0), scale=(1.0, 1.0, 1.0))
        _set_vis_recursive(meteor["fire_root"], u < 0.25, frame=f)

        if u < 0.25:
            _set_v5_sky(light_rig, "meteor_dusk", frame=f)
            _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 500.0 * (1.0 - u / 0.25), (1.0, 0.62, 0.28))
            _key_pose(meteor["shell_l"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
            _key_pose(meteor["shell_r"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
            _set_vis_recursive(ranger["root"], False, frame=f)
            _set_vis_recursive(cod_box, False, frame=f)
            _apply_natural_eye_acting(trex, f, "shock", look_yaw=12.0, look_pitch=-4.0, allow_blink=False)
        else:
            _set_v5_sky(light_rig, "daylight", frame=f)
            _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 0.0)
            ou = _ease_out_back(min(1.0, (u - 0.25) / 0.26), overshoot=0.9)
            _key_pose(meteor["shell_l"], f, loc=(0.38 * ou, 0.16 * ou, 0), rot_deg=(0, 62.0 * ou, 22.0 * ou))
            _key_pose(meteor["shell_r"], f, loc=(-0.38 * ou, 0.16 * ou, 0), rot_deg=(0, -62.0 * ou, -22.0 * ou))
            _set_vis_recursive(ranger["root"], True, frame=f)
            _set_vis_recursive(cod_box, True, frame=f)
            nu = _smootherstep(min(1.0, (u - 0.30) / 0.45))
            nx, ny = _lerp(0.58, 0.42, nu), _lerp(-0.12, -0.58, nu)
            wlk = math.sin(nu * math.pi * 2.0) if nu < 1.0 else 0.0
            _key_pose(ranger["root"], f, loc=(nx, ny, 0.025 * abs(wlk)), rot_deg=(0, 0, _lerp(-14.0, -24.0, nu)))
            _key_pose(ranger["leg_l"], f, rot_deg=(-22.0 * wlk, 0, 0))
            _key_pose(ranger["leg_r"], f, rot_deg=(22.0 * wlk, 0, 0))
            _key_pose(ranger["head"], f, rot_deg=(3.0 * math.sin(t_s * 8.0), 6.0 * math.sin(t_s * 5.0), 0))
            _key_pose(ranger["arm_r"], f, rot_deg=(-70.0, 0, 0))
            _key_pose(ranger["arm_l"], f, rot_deg=(-138.0, 18.0 * math.sin(t_s * 14.0), 0))
            _key_pose(cod_box, f, loc=(nx - 0.16, ny - 0.25, 0.25 + 0.02 * math.sin(t_s * 8.0)), rot_deg=(0, 0, -24.0))
            _apply_natural_eye_acting(trex, f, "confused", look_yaw=14.0, look_pitch=-12.0, allow_blink=True)

        cu = min(1.0, u / 0.36)
        _key_pose(blue["root"], f, loc=(_lerp(0.45, 1.55, cu), _lerp(-0.10, 0.55, cu), 0.12 + 0.90 * math.sin(cu * math.pi)), rot_deg=(cu * 340, cu * 170, 0))
        _key_pose(skate["root"], f, loc=(_lerp(0.45, 1.75, cu), _lerp(-0.10, 0.25, cu), 0.02 + 0.62 * math.sin(cu * math.pi)), rot_deg=(cu * 220, 0, -45))
        au = min(1.0, u / 0.38)
        _key_pose(apple, f, loc=(_lerp(0.32, -0.18, au), _lerp(-0.30, -0.86, au), 0.44 * math.sin(au * math.pi)), rot_deg=(0, 0, au * 180))

        for idx_b, st in enumerate(stud_pool[28:56]):
            vx, vy, vz, vr = blast_dirs[idx_b]
            bt = min(1.0, u * 1.45)
            z_b = max(0.02, 0.26 + vz * bt - 2.35 * (bt ** 2))
            _key_pose(st, f, loc=(0.58 + vx * bt, -0.10 + vy * bt, z_b), rot_deg=(vr * bt, vr * 0.5 * bt, 0))

        dz_t = _apply_weighted_3joint_crouch(trex, f, 0.14 * (1.0 - u))
        _key_pose(trex["root"], f, loc=(-0.50, -0.05, dz_t), rot_deg=(0, 0, 56.0))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(6.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(4.0, 10.0 * math.sin(u * math.pi), 0))
        _key_pose(trex["jaw"], f, rot_deg=(12.0, 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=9.5, freq=5.0)

        # Calm push-in onto Ranger Minifig offering COD Crate (level horizon!)
        su = _smootherstep(u)
        cpos = _lerp3((0.35 + shx, -3.10, 0.88 + shz), (0.34, -2.18, 0.58), su)
        tgt = _lerp3((0.34, -0.15, 0.52), (0.32, -0.58, 0.42), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(36.0, 44.0, su), fstop=3.2, roll_deg=0.0)

    for st in stud_pool[28:56]:
        _set_vis_recursive(st, False, frame=f1)
    _set_vis_recursive(meteor["root"], False, frame=f1)
    _set_vis_recursive(cod_box, False, frame=f1)

    # =========================================================================
    # S11_RobotClawsApple: Heroic Calm Push-In — Claws Snap On -> Grip & Lift Glossy Red Apple!
    # =========================================================================
    sh = shots["S11_RobotClawsApple"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(trex["claw_l"], True, frame=f0)
    _set_vis_recursive(trex["claw_r"], True, frame=f0)
    claw_tip_l = bpy.data.objects["ClawTipIn_L"]
    claw_tip_r = bpy.data.objects["ClawTipIn_R"]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        _apply_weighted_3joint_crouch(trex, f, 0.04)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, REXY_HIP_Z), rot_deg=(-4.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
        _apply_overlapping_tail(trex, f, t_s, amp=12.0, freq=6.0)

        cheer = abs(math.sin(t_s * 9.0))
        _key_pose(ranger["root"], f, loc=(0.74, -0.20, 0.08 * cheer), rot_deg=(0, 0, 22.0))
        _key_pose(ranger["leg_l"], f, rot_deg=(0, 0, 0))
        _key_pose(ranger["leg_r"], f, rot_deg=(0, 0, 0))
        _key_pose(ranger["arm_l"], f, rot_deg=(-148.0, 14.0 * cheer, 0))
        _key_pose(ranger["arm_r"], f, rot_deg=(-148.0, -14.0 * cheer, 0))

        if u < 0.34:
            su = u / 0.34
            sc = max(0.08, _ease_out_back(su, overshoot=1.2))
            _key_pose(trex["claw_l"], f, scale=(sc, sc, sc))
            _key_pose(trex["claw_r"], f, scale=(sc, sc, sc))
            _key_pose(trex["arm_l"], f, rot_deg=(12.0, 0, -8.0))
            _key_pose(trex["arm_r"], f, rot_deg=(12.0, 0, 8.0))
            _key_pose(trex["head"], f, rot_deg=(6.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(16.0, 0, 0))
            _apply_natural_eye_acting(trex, f, "alert", look_yaw=0.0, look_pitch=-14.0, allow_blink=True)
            _key_pose(apple, f, loc=(-0.18, -1.14, 0.0), rot_deg=(0, 0, 0))
            _key_fx_light(fx_light, f, (-0.15, -0.85, 0.85), 240.0 * math.sin(su * math.pi), (0.65, 0.88, 1.0))
        else:
            _key_fx_light(fx_light, f, (-0.15, -0.85, 0.85), 0.0)
            gu = (u - 0.34) / 0.66
            _key_pose(trex["claw_l"], f, scale=(1, 1, 1))
            _key_pose(trex["claw_r"], f, scale=(1, 1, 1))
            if gu < 0.38:
                a_ang = _lerp(12.0, 38.0, _smootherstep(gu / 0.38))
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -8.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 8.0))
                _key_pose(apple, f, loc=(-0.18, -1.14, 0.0), rot_deg=(0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(12.0, 0, 0))
                _apply_natural_eye_acting(trex, f, "smug", look_yaw=0.0, look_pitch=-16.0, allow_blink=True)
            else:
                lu = _ease_out_back(min(1.0, (gu - 0.38) / 0.52), overshoot=0.75)
                a_ang = _lerp(38.0, -18.0, lu)
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -9.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 9.0))
                bpy.context.view_layer.update()
                grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
                grip_loc = plateau.matrix_world.inverted() @ grip_w
                _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.082), rot_deg=(0, 0, lu * 100))
                _key_pose(trex["head"], f, rot_deg=(-6.0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(24.0, 0, 0))
                _apply_natural_eye_acting(trex, f, "smug", look_yaw=0.0, look_pitch=4.0, allow_blink=True)

        su_c = _smootherstep(u)
        cpos = _lerp3((0.18, -3.15, 0.78), (-0.06, -2.92, 1.04), su_c)
        _key_camera(cam, focus, f, cpos, (-0.04, -0.30, 0.84), lens_mm=_lerp(36.0, 40.0, su_c), fstop=3.4, roll_deg=0.0)

    # =========================================================================
    # S12_BukitRisesYawn: Grand Steady Pullback (JURASSIC PARK Gate rises on BUKIT-SAURUS!) -> Centered Sleepy Yawn!
    # =========================================================================
    sh = shots["S12_BukitRisesYawn"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for leg in bs["legs"]:
        _set_vis_recursive(leg, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        if u < 0.58:
            ru = u / 0.58
            lift_u = _smootherstep(min(1.0, ru / 0.88))
            rumble = 0.055 * (1.0 - lift_u * 0.75) * math.sin(t_s * 38.0)
            _key_pose(plateau, f, loc=(rumble, 0.0, 1.85 * lift_u), rot_deg=(2.0 * math.sin(ru * math.pi * 2.5) * (1.0 - lift_u), 0, 0))
            _key_pose(bs["neck"], f, loc=_lerp3((1.10, -0.70, -0.95), (1.30, -1.25, -0.58), lift_u), rot_deg=(0, 0, _lerp(12.0, -16.0, lift_u)))
            _key_pose(bs["head"], f, rot_deg=(0.0, -4.0 * lift_u, _lerp(-55.0, -82.0, lift_u)), scale=(1.22, 1.22, 1.22))
            _key_pose(bs["jaw"], f, rot_deg=(0.0, 14.0 * math.sin(lift_u * math.pi), 0.0))
            _key_pose(bs["tail"], f, rot_deg=(0, 0, 20.0 * math.sin(ru * math.pi * 2.0)))

            wob = 8.0 * math.sin(t_s * 14.0)
            _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.04 * abs(math.sin(t_s * 12.0))), rot_deg=(0, wob, -8.0))
            _key_pose(trex["jaw"], f, rot_deg=(32.0, 0, 0))
            _apply_natural_eye_acting(trex, f, "shock", look_yaw=0.0, look_pitch=-8.0, allow_blink=False)
            _apply_overlapping_tail(trex, f, t_s, amp=15.0, freq=10.0)
            _key_pose(ranger["root"], f, loc=(0.74, -0.20, 0.04 * abs(math.cos(t_s * 12.0))), rot_deg=(0, -wob, 12.0))

            bpy.context.view_layer.update()
            grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
            grip_loc = plateau.matrix_world.inverted() @ grip_w
            _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.082), rot_deg=(0, 0, 0))

            su = _smootherstep(ru)
            cpos = _lerp3((-0.06, -2.92, 1.04), (1.15, -10.80, 2.75), su)
            tgt = _lerp3((-0.04, -0.30, 0.84), (0.20, -0.25, 0.95), su)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 25.5, su), fstop=4.8, roll_deg=0.0)
        else:
            yu = (u - 0.58) / 0.42
            inh = _smootherstep(yu) + 0.16 * math.sin(yu * math.pi * 3.0)
            _key_pose(plateau, f, loc=(0, 0, 1.85 + 0.16 * inh), rot_deg=(-4.0 * inh, 0, 0))
            _key_pose(bs["head"], f, rot_deg=(0.0, -24.0 * inh, -82.0), scale=(1.22 * (1.0 + 0.06 * inh), 1.22 * (1.0 + 0.06 * inh), 1.22 * (1.0 + 0.04 * inh)))
            _key_pose(bs["jaw"], f, rot_deg=(0.0, 38.0 * inh, 0.0))
            _key_pose(bs["tail"], f, rot_deg=(0, 0, -14.0 * inh))
            _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0))
            _key_pose(ranger["root"], f, loc=(0.74, -0.20, 0.0), rot_deg=(0, 0, 12.0))
            _apply_overlapping_tail(trex, f, t_s, amp=11.0, freq=7.5)

            su = _smootherstep(yu)
            cpos = _lerp3((3.45, -7.85, 2.02), (3.25, -6.95, 2.15), su)
            tgt = _lerp3((2.00, -2.65, 1.72), (2.05, -2.65, 1.82), su)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(34.0, 40.0, su), fstop=3.6, roll_deg=0.0)

    # =========================================================================
    # S13_MegaSneezeFinale: Explosive Sneeze -> Graceful Slow-Mo Tumble Finale!
    # =========================================================================
    sh = shots["S13_MegaSneezeFinale"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool[56:84]:
        _set_vis_recursive(st, True, frame=f0)
    sneeze_vecs = [
        (rng.uniform(-1.8, 1.8), rng.uniform(-5.5, -2.5), rng.uniform(-1.1, 2.0), rng.uniform(-420, 420))
        for _ in range(28)
    ]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        bu = 0.85 * _smootherstep(min(1.0, u / 0.56)) + 0.15 * max(0.0, (u - 0.56) / 0.44)
        recoil = math.sin(min(1.0, u * 3.0) * math.pi)
        _key_pose(plateau, f, loc=(0, 0, 1.85 - 0.20 * recoil), rot_deg=(7.5 * (1.0 - bu), 0, 0))
        _key_pose(bs["head"], f, rot_deg=(0.0, _lerp(-24.0, 22.0, min(1.0, u * 5.0)), -82.0), scale=(1.22, 1.22, 1.22))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 44.0, 0.0))

        _key_pose(trex["root"], f, loc=_lerp3((-0.15, -0.10, 0.0), (0.35, -4.35, 0.92), bu), rot_deg=(bu * 245, bu * 125, -14.0 + bu * 38))
        _key_pose(trex["jaw"], f, rot_deg=(36.0, 0, 0))
        _key_pose(ranger["root"], f, loc=_lerp3((0.74, -0.20, 0.0), (-0.42, -4.30, 1.18), bu), rot_deg=(bu * 300, -bu * 195, bu * 140))
        _key_pose(blue["root"], f, loc=_lerp3((1.35, 0.35, 0.10), (1.12, -4.40, 1.28), bu), rot_deg=(-bu * 360, bu * 220, 0))
        _key_pose(apple, f, loc=_lerp3((-0.18, -1.25, 1.05), (0.86, -4.65, 0.72), bu), rot_deg=(bu * 270, bu * 150, 0))

        for idx_sn, st in enumerate(stud_pool[56:84]):
            vx, vy, vz, vr = sneeze_vecs[idx_sn]
            _key_pose(st, f, loc=(1.45 + vx * bu, -1.65 + vy * bu, -0.10 + vz * bu), rot_deg=(vr * bu, vr * 0.6 * bu, 0))

        shk = 0.08 * math.exp(-u * 10.0) * math.sin(t_s * 54.0)
        cpos = _lerp3((1.05 + shk, -8.65, 2.45 + shk), (1.05, -9.25, 2.60), _smootherstep(u))
        _key_camera(cam, focus, f, cpos, (0.30, -0.70, 1.35), lens_mm=27.0, fstop=4.6, roll_deg=0.0)

    _finalize_curves_v5(scene, cut_frames)

    scene.frame_set(0)
    save_blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(save_blend_path))
    return {"blend_path": str(save_blend_path), "total_frames": total_frames, "unique_meshes": len(bpy.data.meshes)}


def render_stage2_v5_16shot_grid(blend_path: Path, timeline_path: Path, out_grid: Path) -> Path:
    """Render 16 key beats across all 13 V5 calm cinema shots WITH frustum culling into a 4x4 QA grid."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=16)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.04
    scene.render.resolution_x = 405
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    cam = scene.camera
    cull_cands = collect_cullable_environment_objects()

    QA_DIR.mkdir(parents=True, exist_ok=True)
    picks = [
        ("S01_GateEstablish", 0.25, "S01: Gate & Breathing Rexy"),
        ("S02_RexyHeroRoar", 0.50, "S02: Rexy 3D Eye Roar"),
        ("S03_WalkToApple", 0.45, "S03: 3-Joint Grounded Walk"),
        ("S04_TinyArmsFail", 0.25, "S04: Eyes Down Tiny Arms"),
        ("S04_TinyArmsFail", 0.72, "S04: Squash-Stretch Hop"),
        ("S05_BlueSneaksSteals", 0.85, "S05: Crouched Smug Blue"),
        ("S06_BlueSnapSkate", 0.55, "S06: Blue Snap Skateboard"),
        ("S07_BlueShadesKickflip", 0.20, "S07: Blue Cool Shades"),
        ("S07_BlueShadesKickflip", 0.62, "S07: Raptor Kickflip!"),
        ("S08_RexyEyePopChase", 0.22, "S08: Rexy Eye-Pop!"),
        ("S09_MeteorSkyPanic", 0.30, "S09: Dusk Meteor Gate"),
        ("S10_ImpactRangerCOD", 0.78, "S10: Ranger Minifig COD"),
        ("S11_RobotClawsApple", 0.88, "S11: Claws Lift Apple"),
        ("S12_BukitRisesYawn", 0.48, "S12: BUKIT-SAURUS Rises"),
        ("S12_BukitRisesYawn", 0.88, "S12: Bukit Giant Yawn"),
        ("S13_MegaSneezeFinale", 0.72, "S13: Slow-Mo Sneeze!"),
    ]

    tile_specs = []
    cull_ratios = []
    for idx, (sid, frac, label) in enumerate(picks):
        sh = shots[sid]
        kf = int(sh["start_frame"] + (sh["end_frame"] - sh["start_frame"]) * frac)
        scene.frame_set(kf)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_ratios.append(st["cull_ratio"])
        tile_p = QA_DIR / f"v5_tile_{idx:02d}.png"
        scene.render.filepath = str(tile_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V5 QA] {label} (f={kf}, culled={st['cull_ratio']*100:.0f}%) in {time.time()-t0:.2f}s", flush=True)
        tile_specs.append({"path": str(tile_p), "label": f"{label} ({st['cull_ratio']*100:.0f}%)"})

    manifest_p = QA_DIR / "v5_stage2_manifest.json"
    manifest_p.write_text(json.dumps({"tiles": tile_specs, "out": str(out_grid)}, indent=2), encoding="utf-8")
    stitch_code = "\n".join([
        "import json",
        "from PIL import Image, ImageDraw, ImageFont",
        f"m = json.load(open(r'{manifest_p}', encoding='utf-8'))",
        "font = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 17)",
        "imgs = []",
        "for t in m['tiles']:",
        "    im = Image.open(t['path']).convert('RGB')",
        "    d = ImageDraw.Draw(im)",
        "    d.rectangle([(0, 0), (im.width, 36)], fill=(18, 22, 28))",
        "    d.text((8, 7), t['label'], fill=(255, 224, 72), font=font)",
        "    imgs.append(im)",
        "w, h = imgs[0].size",
        "g = Image.new('RGB', (w * 4, h * 4))",
        "for i, im in enumerate(imgs):",
        "    g.paste(im, ((i % 4) * w, (i // 4) * h))",
        "g.save(m['out'], quality=92)",
    ])
    subprocess.run(["python", "-c", stitch_code], check=True)
    avg_cull = sum(cull_ratios) / max(1, len(cull_ratios))
    print(f"[V5 QA GRID DONE] avg_frustum_culled={avg_cull*100:.1f}% -> {out_grid}", flush=True)
    return out_grid


if __name__ == "__main__":
    tl_p = DATA_DIR / "timeline_v5.json"
    bl_p = SCENES_DIR / "master_lego_dino_v5.blend"
    meta = animate_v5_cinema_movie(tl_p, bl_p)
    print("V5 BLEND BUILT:", meta, flush=True)
    render_stage2_v5_16shot_grid(bl_p, tl_p, QA_DIR / "stage2_v5_16shots_grid.jpg")
