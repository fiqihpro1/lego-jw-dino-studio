"""V3 Micro-Brick Realistic & Kid-Friendly 24fps Animation Choreography (25 Dynamic Camera Cuts + Lively Motion)."""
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

from src.config import DATA_DIR, FPS, P, PLATE_H, QA_DIR, SCENES_DIR
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.lego_bricks import clear_mesh_cache
from src.lego_characters import _set_vis_recursive, set_trex_expression
from src.lego_characters_v3 import build_all_characters_v3
from src.lego_materials import clear_material_cache
from src.lego_world_v3 import build_world_v3
from src.scene_setup import (
    configure_cycles_optix,
    point_camera_at,
    set_v3_soft_sky_mood,
    setup_v3_kid_friendly_lighting,
)

HIP_Z = 0.56  # Matches V3 anatomical T-Rex hip pivot height in src/lego_characters_v3.py


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


def _smootherstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _ease_out_back(t: float, overshoot: float = 1.55) -> float:
    t = max(0.0, min(1.0, t))
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + overshoot * ((t - 1.0) ** 2)


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def _orbit_pos(center: tuple[float, float, float], radius: float, az_deg: float, height: float) -> tuple[float, float, float]:
    rad = math.radians(az_deg)
    return (
        center[0] + radius * math.sin(rad),
        center[1] - radius * math.cos(rad),
        height,
    )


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
    lens_mm: float = 40.0,
    fstop: float = 3.6,
    roll_deg: float = 0.0,
) -> None:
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


def _apply_trex_tail_wave(trex: dict, frame: int, t_s: float, amp: float = 12.0, freq: float = 6.0, pitch_bias: float = 0.0) -> None:
    """Fluid 5-segment phase-delayed overlapping dino tail motion."""
    for ti, tseg in enumerate(trex["tail_segs"]):
        phase = t_s * freq - ti * 0.68
        yaw = (amp + ti * 3.4) * math.sin(phase)
        pitch = pitch_bias + 3.8 * math.cos(phase * 0.85)
        _key_pose(tseg, frame, rot_deg=(pitch, 0.0, yaw))


def _apply_trex_blink(trex: dict, frame: int, allow_blink: bool = True) -> None:
    """Periodic natural eyelid blink every ~54 frames (2.25s) so T-Rex feels alive!"""
    if not allow_blink:
        sz = 0.01
    else:
        cycle = frame % 54
        if cycle == 46:
            sz = 0.62
        elif cycle == 47:
            sz = 1.00
        elif cycle == 48:
            sz = 0.50
        else:
            sz = 0.01
    for bl in trex["blink_lids"]:
        _key_pose(bl, frame, scale=(1.0, 1.0, sz))


def _apply_trex_walk_2joint(trex: dict, frame: int, phase_rad: float, stride: float = 28.0) -> tuple[float, float]:
    """Articulated 2-joint hip + knee dinosaur stride with natural knee bend & body bounce."""
    s_l = math.sin(phase_rad)
    s_r = math.sin(phase_rad + math.pi)
    c_l = max(0.0, math.cos(phase_rad))
    c_r = max(0.0, math.cos(phase_rad + math.pi))

    _key_pose(trex["leg_l"], frame, rot_deg=(-stride * s_l, 0.0, 0.0))
    _key_pose(trex["knee_l"], frame, rot_deg=(38.0 * c_l, 0.0, 0.0))
    _key_pose(trex["leg_r"], frame, rot_deg=(-stride * s_r, 0.0, 0.0))
    _key_pose(trex["knee_r"], frame, rot_deg=(38.0 * c_r, 0.0, 0.0))

    bounce_z = 0.045 * abs(math.sin(phase_rad))
    roll_y = 5.5 * s_l
    return bounce_z, roll_y


def _apply_trex_crouch(trex: dict, frame: int, crouch_01: float) -> float:
    """Smooth anticipation crouch using 2-joint hip & knee flexion."""
    c = max(0.0, min(1.0, crouch_01))
    _key_pose(trex["leg_l"], frame, rot_deg=(-28.0 * c, 0.0, 0.0))
    _key_pose(trex["knee_l"], frame, rot_deg=(52.0 * c, 0.0, 0.0))
    _key_pose(trex["leg_r"], frame, rot_deg=(-28.0 * c, 0.0, 0.0))
    _key_pose(trex["knee_r"], frame, rot_deg=(52.0 * c, 0.0, 0.0))
    return -0.085 * c


def _force_visibility_and_camera_constant(scene: bpy.types.Scene) -> None:
    """Keep character motion smooth 24fps while forcing visibility, camera cuts & sky moods to CONSTANT."""
    for obj in bpy.data.objects:
        ad = getattr(obj, "animation_data", None)
        if ad is None or ad.action is None or ad.action_slot is None:
            continue
        cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
        for fc in cb.fcurves:
            if fc.data_path in ("hide_render", "hide_viewport") or obj.name in ("Main_Camera", "Focus_Target"):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
            else:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    for id_blk in [scene.world.node_tree if scene.world else None, *[o.data for o in bpy.data.objects if o.type == "LIGHT"]]:
        ad = getattr(id_blk, "animation_data", None) if id_blk else None
        if ad and ad.action and ad.action_slot:
            cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


def animate_v3_micro_movie(timeline_path: Path, save_blend_path: Path) -> dict:
    """Build V3 Micro-Brick Realistic Kid-Friendly Short (756 frames @ 24fps, 25 kinetic camera cuts)."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    assert total_frames == 756, f"Expected 756 frames (31.50s), got {total_frames}"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    configure_cycles_optix(scene, samples=18)
    light_rig = setup_v3_kid_friendly_lighting(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]
    fx_light = light_rig["fx_light"]

    world = build_world_v3()
    cast = build_all_characters_v3(world["plateau_parent"])

    plateau = world["plateau_parent"]
    bs = world["bukit_saurus"]
    trex = cast["trex"]
    chicken = cast["chicken"]
    skate = cast["skateboard"]
    noob = cast["noob"]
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
    ripple_starts = [tuple(rp.location) for rp in world["stream_ripples"]]
    cloud_starts = [tuple(cl.location) for cl in world["clouds"]]
    tree_base_rz = [math.degrees(tr.rotation_euler.z) for tr in world["trees"]]
    rng = random.Random(2028)

    # --- 1. CONTINUOUS 24FPS LIVING WORLD MOTION (Clouds, Wind-Swaying Trees, Water, Butterflies) ---
    for f in range(total_frames):
        t_s = f / float(FPS)
        # Gust multiplier rises slightly during Roar (42..88), Impact (516..540) & Mega Sneeze (710..755)
        gust = 1.0
        if 42 <= f <= 92:
            gust = 2.4
        elif 516 <= f <= 542:
            gust = 2.8
        elif 710 <= f < total_frames:
            gust = 3.5

        for ti, tr in enumerate(world["trees"]):
            sw_x = 1.6 * gust * math.sin(t_s * 1.65 + ti * 1.15)
            sw_y = 1.3 * gust * math.cos(t_s * 1.35 + ti * 0.90)
            _key_pose(tr, f, rot_deg=(sw_x, sw_y, tree_base_rz[ti]))

        for ci, cl in enumerate(world["clouds"]):
            cx, cy, cz = cloud_starts[ci]
            drift = t_s * (0.10 + 0.02 * (ci % 3)) * (1.0 if ci % 2 == 0 else -1.0)
            bob = 0.055 * math.sin(t_s * 1.2 + ci)
            _key_pose(cl, f, loc=(cx + drift, cy, cz + bob))

        for ri, rp in enumerate(world["stream_ripples"]):
            rx, ry, rz = ripple_starts[ri]
            dz = 0.012 * math.sin(t_s * 4.5 + ri * 0.9)
            _key_pose(rp, f, loc=(rx, ry, rz + dz), rot_deg=(0, 0, (t_s * 42.0 + ri * 30.0) % 360.0))

        for fi, bf in enumerate(butterflies):
            ang = t_s * 2.0 + fi * math.pi
            bx = -0.82 + fi * 1.64 + 0.36 * math.cos(ang)
            by = 0.36 + 0.28 * math.sin(ang * 1.5)
            bz = 0.64 + 0.16 * math.sin(ang * 2.4)
            flap = 50.0 * math.sin(t_s * 25.0 + fi)
            _key_pose(bf["root"], f, loc=(bx, by, bz), rot_deg=(0, 0, math.degrees(ang) + 90))
            _key_pose(bf["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(bf["wing_r"], f, rot_deg=(0, -flap, 0))

    # --- INITIAL STATE @ FRAME 0 ---
    set_v3_soft_sky_mood(light_rig, "daylight", frame=0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 2.5), 0.0)
    _key_pose(plateau, 0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    for leg in bs["legs"]:
        _set_vis_recursive(leg, False, frame=0)
        _key_pose(leg, 0, rot_deg=(0, 0, 0))
    _key_pose(bs["neck"], 0, loc=(1.10, -0.70, -0.95), rot_deg=(0, 0, 12))
    _key_pose(bs["head"], 0, rot_deg=(0, 0, -55), scale=(1.25, 1.25, 1.25))
    _key_pose(bs["jaw"], 0, rot_deg=(0, 0, 0))
    _key_pose(bs["tail"], 0, rot_deg=(0, 0, 0))
    _key_pose(chicken["shades"], 0, loc=(0.0, -0.092, 0.165))

    for obj in [
        trex["claw_l"], trex["claw_r"], trex["eye_pop_l"], trex["eye_pop_r"],
        chicken["root"], chicken["shades"], skate["root"], noob["root"], cod_box,
        meteor["root"], mark_q, mark_e, *stud_pool,
    ]:
        _set_vis_recursive(obj, False, frame=0)
    _set_vis_recursive(apple, True, frame=0)
    _key_pose(apple, 0, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
    _key_pose(frog["root"], 0, loc=(frog_x, frog_y, frog_z), rot_deg=(0, 0, -35))

    # =========================================================================
    # ACT 1 (0..120 = 0.00-5.00s): CUT 1 (Cloud Crane-Down) -> CUT 2 (Hero Orbit Roar) -> CUT 3 (Whip-Pan Birds & Leaves)
    # =========================================================================
    set_trex_expression(trex, "fierce", frame=0)
    for b in birds:
        _set_vis_recursive(b["root"], True, frame=0)

    for f in range(0, 120):
        u = f / 119.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=(f < 42 or f > 86))

        # Curious head look-around (0..32) -> anticipation crouch (32..46) -> mighty playful ROAR (46..120)!
        if f < 32:
            lu = _smootherstep(f / 31.0)
            dz = _apply_trex_crouch(trex, f, 0.08 * math.sin(lu * math.pi))
            body_p = 4.0 + 3.0 * math.sin(t_s * 3.5)
            head_yaw = 18.0 * math.sin(lu * math.pi * 1.4)
            jaw_o = 6.0 + 4.0 * math.sin(t_s * 4.0)
            sq_z, sq_xy = 1.0, 1.0
        elif f < 46:
            cu = _smootherstep((f - 32) / 13.0)
            dz = _apply_trex_crouch(trex, f, cu * 0.85)
            body_p = _lerp(5.0, 22.0, cu)
            head_yaw = _lerp(8.0, 0.0, cu)
            jaw_o = _lerp(6.0, 14.0, cu)
            sq_z = _lerp(1.0, 0.93, cu)
            sq_xy = 1.0 / math.sqrt(sq_z)
        else:
            ru = (f - 46) / 73.0
            pop = _ease_out_back(min(1.0, ru * 2.5))
            dz = _apply_trex_crouch(trex, f, max(0.0, 0.85 * (1.0 - min(1.0, ru * 3.2))))
            vib = math.sin(ru * math.pi * 10.0) * math.exp(-ru * 1.2)
            body_p = _lerp(22.0, -6.0, min(1.0, pop)) - 2.5 * vib
            head_yaw = 5.0 * math.sin(t_s * 8.0)
            jaw_o = _lerp(14.0, 38.0, min(1.0, pop)) + 5.0 * vib
            sq_z = 1.0 + 0.06 * math.sin(min(1.0, ru * 2.0) * math.pi)
            sq_xy = 1.0 / math.sqrt(sq_z)

        _key_pose(trex["root"], f, loc=(-0.22, -0.10, dz), rot_deg=(0, 0, -16.0), scale=(sq_xy, sq_xy, sq_z))
        _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(body_p, 3.0 * math.sin(t_s * 6.0), 0))
        _key_pose(trex["neck"], f, rot_deg=(-4.0 + body_p * 0.22, 0, head_yaw * 0.4))
        _key_pose(trex["head"], f, rot_deg=(-4.0, 0, head_yaw))
        _key_pose(trex["jaw"], f, rot_deg=(jaw_o, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-18.0 + 18.0 * math.sin(t_s * 14.0), 0, 14.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-18.0 - 18.0 * math.sin(t_s * 14.0), 0, -14.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=13.0, freq=6.8)

        # Leaves tumble & sculpted birds launch on roar!
        for li, lf in enumerate(world["falling_leaves"]):
            lx, ly, lz = leaf_starts[li]
            drop_u = max(0.0, (f - 52 - (li % 4) * 4) / 56.0)
            if drop_u > 0.0:
                td = min(1.0, drop_u)
                nz = max(0.04, lz * (1.0 - _ease_in_out_cubic(td)))
                sway = 0.28 * math.sin(td * 11.0 + li)
                _key_pose(lf, f, loc=(lx + sway, ly + 0.14 * td, nz), rot_deg=(td * 360.0, td * 210.0, li * 36.0))
            else:
                _key_pose(lf, f, loc=(lx, ly, lz), rot_deg=(0, 0, li * 36.0))

        for bi, b in enumerate(birds):
            bu = max(0.0, (f - 54 - bi * 4) / 58.0)
            es = _smootherstep(min(1.0, bu))
            bx = perch_x + bi * 0.18 + es * (2.6 + bi * 0.5)
            by = perch_y + es * 0.85
            bz = perch_z + es * (1.45 + bi * 0.28) + 0.10 * math.sin(bu * 18.0)
            flap = 56.0 * math.sin(t_s * 34.0 + bi * 1.5)
            _key_pose(b["root"], f, loc=(bx, by, bz), rot_deg=(-20.0 * es, 0, -68.0))
            _key_pose(b["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(b["wing_r"], f, rot_deg=(0, -flap, 0))

        # CUT 1 (0..36): Sweeping Crane-Down from high lush canyon & clouds right onto hero T-Rex!
        # CUT 2 (36..84): Heroic Low-Angle Orbital Push-In during crouch & ROAR!
        # CUT 3 (84..120): Kinetic Whip-Pan catching tumbling leaves & fleeing micro-brick birds!
        if f < 36:
            su = _smootherstep(f / 35.0)
            cpos = _lerp3((-1.25, -4.40, 2.75), (-0.70, -2.70, 0.82), su)
            tgt = _lerp3((-0.10, 0.20, 1.35), (-0.18, -0.10, 0.88), su)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(28.0, 38.0, su), fstop=4.0, roll_deg=-2.5 * (1.0 - su))
        elif f < 84:
            su = _smootherstep((f - 36) / 47.0)
            az = _lerp(26.0, -22.0, su)
            rad = _lerp(2.45, 1.98, su)
            cpos = _orbit_pos((-0.20, -0.10, 0.0), rad, az, _lerp(0.60, 0.94, su))
            _key_camera(cam, focus, f, cpos, (-0.18, -0.10, 0.88), lens_mm=_lerp(36.0, 46.0, su), fstop=3.4, roll_deg=-3.5 * math.sin(su * math.pi))
        else:
            wu = _smootherstep((f - 84) / 35.0)
            cpos = _lerp3((-0.90, -2.15, 0.94), (-0.42, -3.05, 1.08), wu)
            tgt = _lerp3((-0.18, -0.10, 0.90), (0.40, 0.45, 1.48), wu)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(44.0, 32.0, wu), fstop=3.8, roll_deg=4.0 * math.sin(wu * math.pi))

    for b in birds:
        _set_vis_recursive(b["root"], False, frame=120)

    # =========================================================================
    # ACT 2 (120..269 = 5.00-11.20s): CUT 4 (Stomp Cam) -> CUT 5 (OTS Apple Dolly) -> CUT 6 (Crash-Zoom Tiny Arms) -> CUT 7 (Dutch Orbit Hops)
    # =========================================================================
    for st in stud_pool[:8]:
        _set_vis_recursive(st, True, frame=120)

    for f in range(120, 269):
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=True)

        if f < 200:
            # Walking & leaning excitedly toward glossy red micro-brick apple (120..200)
            set_trex_expression(trex, "fierce", frame=f)
            wu = _smootherstep(min(1.0, (f - 120) / 60.0))
            tx = _lerp(-0.92, -0.06, wu)
            if f < 180:
                bz, ry = _apply_trex_walk_2joint(trex, f, wu * math.pi * 4.0, stride=28.0)
                body_p = 10.0 + 4.5 * math.sin(wu * math.pi * 4.0)
                arm_p = 16.0 + 8.0 * math.sin(t_s * 8.0)
            else:
                lu = _smootherstep((f - 180) / 19.0)
                bz = _apply_trex_crouch(trex, f, lu * 0.45)
                ry = 0.0
                body_p = _lerp(10.0, 30.0, lu)
                arm_p = _lerp(16.0, 44.0, lu)

            _key_pose(trex["root"], f, loc=(tx, -0.08, max(0.0, bz)), rot_deg=(0, 0, 82.0), scale=(1, 1, 1))
            _key_pose(trex["body"], f, loc=(0, 0, HIP_Z + min(0.0, bz)), rot_deg=(body_p, ry, 0))
            _key_pose(trex["neck"], f, rot_deg=(6.0, -ry * 0.4, 0))
            _key_pose(trex["head"], f, rot_deg=(12.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(8.0 + 7.0 * math.sin(t_s * 5.0), 0, 0))
            _key_pose(trex["arm_l"], f, rot_deg=(arm_p, 0, 8.0))
            _key_pose(trex["arm_r"], f, rot_deg=(arm_p, 0, -8.0))
            _apply_trex_tail_wave(trex, f, t_s, amp=12.0, freq=6.2)

            for si in range(8):
                ang = si * (2.0 * math.pi / 8.0)
                hop = abs(math.sin(((f - 120) / 80.0) * math.pi * 5.0 + si * 0.5)) * (1.0 if f < 180 else 0.0)
                _key_pose(stud_pool[si], f, loc=(tx + 0.24 * math.cos(ang), -0.08 + 0.22 * math.sin(ang), 0.02 + 0.16 * hop), rot_deg=(f * 14, f * 10, si * 40))

            # CUT 4 (120..160): Ultra-Low Ground-Level Stomp Cam watching articulated 2-joint legs & clawed feet!
            # CUT 5 (160..200): Smooth Over-The-Shoulder / Side Dolly revealing T-Rex & glossy micro-brick Apple!
            if f < 160:
                su = _smootherstep((f - 120) / 39.0)
                cpos = _lerp3((-0.75, -1.95, 0.34), (-0.15, -2.15, 0.48), su)
                tgt = _lerp3((tx + 0.10, -0.08, 0.38), (tx + 0.18, -0.08, 0.50), su)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(36.0, 40.0, su), fstop=3.4, roll_deg=2.5 * math.sin(su * math.pi))
            else:
                su = _smootherstep((f - 160) / 39.0)
                cpos = _lerp3((-0.38, -2.55, 0.96), (0.30, -2.55, 0.84), su)
                tgt = _lerp3((0.18, -0.08, 0.52), (0.28, -0.08, 0.46), su)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(38.0, 44.0, su), fstop=3.4)
        else:
            # Tiny 2-stud arms comedic freeze + frantic hopping! (200..269)
            if f == 200:
                for st in stud_pool[:8]:
                    _set_vis_recursive(st, False, frame=f)
                set_trex_expression(trex, "confused", frame=f)
                _set_vis_recursive(mark_q, True, frame=f)

            hu = (f - 200) / 68.0
            hop_ph = hu * math.pi * 5.0
            hop_raw = math.sin(hop_ph) if f >= 224 else 0.0
            air_z = max(0.0, hop_raw) * 0.17
            crouch = max(0.0, -hop_raw) * 0.65 if f >= 224 else 0.42
            _apply_trex_crouch(trex, f, crouch)
            sq_z = 1.0 + 0.08 * max(0.0, hop_raw) - 0.07 * crouch
            sq_xy = 1.0 / math.sqrt(sq_z)
            flail = math.sin(t_s * 28.0)

            _key_pose(trex["root"], f, loc=(-0.06, -0.08, air_z), rot_deg=(0, 0, 76.0), scale=(sq_xy, sq_xy, sq_z))
            _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(30.0 + 6.0 * max(0.0, hop_raw), 4.5 * flail, 0))
            _key_pose(trex["neck"], f, rot_deg=(12.0, 0, 12.0 * math.sin(t_s * 9.0)))
            _key_pose(trex["head"], f, rot_deg=(8.0, 16.0 * math.sin(t_s * 7.5), -16.0 * _smootherstep(min(1.0, hu * 2.4))))
            _key_pose(trex["jaw"], f, rot_deg=(10.0 + 18.0 * abs(math.sin(t_s * 8.0)), 0, 0))
            _key_pose(trex["arm_l"], f, rot_deg=(46.0 + 28.0 * flail, 0, 18.0))
            _key_pose(trex["arm_r"], f, rot_deg=(46.0 - 28.0 * flail, 0, -18.0))
            _apply_trex_tail_wave(trex, f, t_s, amp=16.0, freq=9.5)

            q_sc = _ease_out_back(min(1.0, hu * 3.5))
            _key_pose(mark_q, f, loc=(-0.04, -0.08, 1.24 + 0.08 * math.sin(t_s * 9.0)), rot_deg=(0, 0, hu * 300.0), scale=(q_sc, q_sc, q_sc))

            # CUT 6 (200..234): Comedic Crash-Zoom framing T-Rex's tiny 2-stud arms AND the red Apple side-by-side!
            # CUT 7 (234..269): Energetic Dutch-Angle Orbit around frantic hopping T-Rex & spinning "?"!
            if f < 234:
                zu = _ease_out_back(min(1.0, (f - 200) / 18.0), overshoot=0.55)
                cpos = _lerp3((0.30, -2.55, 0.84), (0.30, -2.28, 0.72), min(1.0, (f - 200) / 22.0))
                _key_camera(cam, focus, f, cpos, (0.28, -0.08, 0.54), lens_mm=_lerp(38.0, 46.0, min(1.0, zu)), fstop=3.2, roll_deg=-5.0 * min(1.0, zu))
            else:
                ou = _smootherstep((f - 234) / 34.0)
                az = _lerp(-18.0, 32.0, ou)
                cpos = _orbit_pos((0.10, -0.08, 0.0), 2.35, az, _lerp(0.86, 0.66, ou))
                _key_camera(cam, focus, f, cpos, (0.14, -0.08, 0.64), lens_mm=42.0, fstop=3.4, roll_deg=6.5 * math.sin(ou * math.pi))

    _set_vis_recursive(mark_q, False, frame=269)

    # =========================================================================
    # ACT 3 (269..355 = 11.20-14.80s): CUT 8 (Roar Two-Shot) -> CUT 9 (Side Loose Tooth Bounce) -> CUT 10 (Worm-Eye Smug Ayam)
    # =========================================================================
    _set_vis_recursive(chicken["root"], True, frame=269)
    # Keep sunglasses hidden until Cut 12 snap-drop at f=384!
    _set_vis_recursive(chicken["shades"], False, frame=269)
    tooth_orig_loc = tuple(trex["loose_tooth"].location)
    tooth_orig_rot = tuple(math.degrees(a) for a in trex["loose_tooth"].rotation_euler)

    for f in range(269, 355):
        u = (f - 269) / 85.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=(u > 0.55))

        # Chicken strolls, leaps onto pedestal, snatches sculpted apple & flashes smug brow!
        if u < 0.34:
            cu = _smootherstep(u / 0.34)
            cx = _lerp(1.30, 0.86, cu)
            wad = math.sin(cu * math.pi * 6.0)
            _key_pose(chicken["root"], f, loc=(cx, -0.08, 0.03 * abs(wad)), rot_deg=(0, 8.0 * wad, -85.0))
            _key_pose(chicken["leg_l"], f, rot_deg=(24.0 * wad, 0, 0))
            _key_pose(chicken["leg_r"], f, rot_deg=(-24.0 * wad, 0, 0))
            _key_pose(chicken["head"], f, rot_deg=(6.0 * math.sin(t_s * 12.0), 0, 0))
            _key_pose(chicken["eyebrow_smug"], f, rot_deg=(0, 0, 0))
            _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        elif u < 0.62:
            cu = (u - 0.34) / 0.28
            cx = _lerp(0.86, ped_x + 0.14, _smootherstep(cu))
            cz = 0.24 * math.sin(cu * math.pi)
            _key_pose(chicken["root"], f, loc=(cx, -0.08, cz), rot_deg=(0, 0, -85.0))
            _key_pose(chicken["wing_l"], f, rot_deg=(0, 0, -38.0 * math.sin(cu * math.pi)))
            _key_pose(chicken["wing_r"], f, rot_deg=(0, 0, 38.0 * math.sin(cu * math.pi)))
            _key_pose(chicken["head"], f, rot_deg=(30.0 * math.sin(cu * math.pi), 0, 0))
            if cu > 0.50:
                _key_pose(apple, f, loc=(cx - 0.16, -0.08, cz + 0.20), rot_deg=(0, 0, 0))
            else:
                _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        else:
            cu = (u - 0.62) / 0.38
            yaw_c = _lerp(-85.0, -14.0, _ease_out_back(min(1.0, cu * 1.8), overshoot=1.0))
            _key_pose(chicken["root"], f, loc=(ped_x + 0.14, -0.08, 0.0), rot_deg=(0, 0, yaw_c))
            _key_pose(chicken["head"], f, rot_deg=(-5.0, 5.0 * math.sin(t_s * 8.0), 0))
            _key_pose(chicken["eyebrow_smug"], f, rot_deg=(0, -22.0 * _smootherstep(min(1.0, cu * 2.5)), 0))
            _key_pose(chicken["wing_l"], f, rot_deg=(0, 0, -34.0))
            _key_pose(chicken["wing_r"], f, rot_deg=(0, 0, 34.0))
            # Tuck held apple slightly lower-right so Ayam's smug eyes & beak stay 100% unobstructed!
            _key_pose(apple, f, loc=(ped_x - 0.02, -0.25, 0.11), rot_deg=(0, 0, 0))

        _apply_trex_crouch(trex, f, 0.12)
        _key_pose(trex["root"], f, loc=(-0.06, -0.08, 0.0), rot_deg=(0, 0, 82.0), scale=(1, 1, 1))
        if u < 0.36:
            set_trex_expression(trex, "fierce", frame=f)
            _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(24.0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(10.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(38.0, 0, 0))
        else:
            set_trex_expression(trex, "shock", frame=f)
            su = _ease_out_back(min(1.0, (u - 0.36) * 4.0))
            _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(_lerp(24.0, 10.0, min(1.0, su)), 0, 0))
            _key_pose(trex["head"], f, rot_deg=(16.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(24.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=11.0, freq=6.5)

        if f < 294:
            _key_pose(trex["loose_tooth"], f, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)
        else:
            tu = min(1.0, (f - 294) / 34.0)
            tx_l = tooth_orig_loc[0]
            ty_l = tooth_orig_loc[1] - 0.36 * tu
            bounce = abs(math.sin(tu * math.pi * 2.0)) * (1.0 - tu) * 0.16
            tz_l = tooth_orig_loc[2] + bounce - 0.56 * (tu ** 1.35)
            trex["loose_tooth"].location = Vector((tx_l, ty_l, tz_l))
            bpy.context.view_layer.update()
            wpos = trex["loose_tooth"].matrix_world.translation.copy()
            if wpos.z < 0.03:
                wpos.z = 0.03
                loc_c = trex["head"].matrix_world.inverted() @ wpos
                tx_l, ty_l, tz_l = loc_c.x, loc_c.y, loc_c.z
            _key_pose(trex["loose_tooth"], f, loc=(tx_l, ty_l, tz_l), rot_deg=(180 + tu * 450, tu * 220, 0))

        # CUT 8 (269..295): High-Low Dramatic Two-Shot Roar!
        # CUT 9 (295..323): Side-Profile Tracking Close-Up of loose tooth bouncing off ground!
        # CUT 10 (323..355): Worm's-Eye Low Hero Push-In on the plump smug Ayam stealing Apple!
        if f < 295:
            su = _smootherstep((f - 269) / 25.0)
            _key_camera(cam, focus, f, _lerp3((0.46, -2.50, 1.05), (0.38, -2.30, 0.72), su), (0.34, -0.08, 0.58), lens_mm=38.0, fstop=3.5)
        elif f < 323:
            su = _smootherstep((f - 295) / 27.0)
            _key_camera(cam, focus, f, _lerp3((0.35, -1.78, 0.58), (0.48, -1.65, 0.36), su), (0.28, -0.08, _lerp(0.68, 0.24, su)), lens_mm=48.0, fstop=3.0)
        else:
            wu = _smootherstep((f - 323) / 31.0)
            cpos = _lerp3((0.76, -1.48, 0.28), (0.70, -1.16, 0.22), wu)
            _key_camera(cam, focus, f, cpos, (ped_x + 0.10, -0.14, 0.22), lens_mm=_lerp(44.0, 56.0, wu), fstop=2.8, roll_deg=4.5 * wu)

    _key_pose(trex["loose_tooth"], 355, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)

    # =========================================================================
    # ACT 4 (355..456 = 14.80-19.00s): CUT 11 (180° Orbit Snap-Build) -> CUT 12 (Shades Close-Up)
    #                                  -> CUT 13 (Wheel-Level Kickflip Jump!) -> CUT 14 (Sprint Chase + Eye-Pop!)
    # =========================================================================
    _set_vis_recursive(skate["root"], True, frame=355)
    part_scatters = [
        (rng.uniform(-0.62, 0.62), rng.uniform(-0.52, 0.52), rng.uniform(0.10, 0.50), rng.uniform(-180, 180))
        for _ in skate["parts"]
    ]

    for f in range(355, 456):
        t_s = f / float(FPS)

        if f < 408:
            # Snap-Build Skateboard (355..386) + Cool Shades Drop Close-Up (386..408)
            u = (f - 355) / 52.0
            sx_pos = 0.74
            _key_pose(skate["root"], f, loc=(sx_pos, -0.22, 0.0), rot_deg=(0, 0, -90.0))

            for pi, part in enumerate(skate["parts"]):
                aloc = tuple(part["assembled_loc"])
                arot = tuple(math.degrees(a) for a in part["assembled_rot"])
                p_start = (pi / float(len(skate["parts"]))) * 0.40
                p_u = max(0.0, min(1.0, (u - p_start) / 0.20))
                es = _ease_out_back(p_u, overshoot=1.1)
                dx, dy, dz, drz = part_scatters[pi]
                loc_cur = (aloc[0] + dx * (1.0 - es), aloc[1] + dy * (1.0 - es), aloc[2] + dz * (1.0 - es) + 0.12 * math.sin(p_u * math.pi))
                rot_cur = (arot[0] + drz * 0.4 * (1.0 - p_u), arot[1], arot[2] + drz * (1.0 - p_u))
                _key_pose(part, f, loc=loc_cur, rot_deg=rot_cur)

            hop_u = _smootherstep(min(1.0, max(0.0, (u - 0.32) / 0.26)))
            cz = _lerp(0.24, 0.118, hop_u) + 0.12 * math.sin(hop_u * math.pi)
            _key_pose(chicken["root"], f, loc=(sx_pos, -0.22, cz), rot_deg=(0, 0, _lerp(-14.0, -52.0, hop_u)))
            _key_pose(chicken["head"], f, rot_deg=(-4.0, 0, 0))
            # Hold apple neatly near skateboard nose below beak so Chicken's eyes & shades read crisp in Cut 12!
            _key_pose(apple, f, loc=(sx_pos - 0.18, -0.34, cz + 0.08), rot_deg=(0, 0, 0))

            shades_on = f >= 384
            _set_vis_recursive(chicken["shades"], shades_on, frame=f)
            if shades_on:
                su_sh = _ease_out_back(min(1.0, (f - 384) / 14.0), overshoot=1.1)
                # Exact V3 Chicken_Shades resting local coords = (0.0, -0.092, 0.082)!
                _key_pose(chicken["shades"], f, loc=(0.0, -0.092, _lerp(0.165, 0.082, su_sh)))

            set_trex_expression(trex, "shock", frame=f)
            _apply_trex_blink(trex, f, allow_blink=True)
            _key_pose(trex["root"], f, loc=(-0.18, 0.10, 0.0), rot_deg=(0, 0, 62.0))
            _key_pose(trex["jaw"], f, rot_deg=(30.0, 0, 0))
            _apply_trex_tail_wave(trex, f, t_s, amp=10.0, freq=5.5)

            # CUT 11 (355..386): Fast Sweeping 180° Orbital Snap-Build Cam!
            # CUT 12 (386..408): Tight Hero Close-Up on Deal-With-It Shades snapping onto Chicken!
            if f < 386:
                ou = _smootherstep((f - 355) / 30.0)
                az = _lerp(-42.0, 38.0, ou)
                cpos = _orbit_pos((sx_pos, -0.22, 0.0), _lerp(1.70, 1.38, ou), az, _lerp(0.68, 0.44, ou))
                _key_camera(cam, focus, f, cpos, (sx_pos - 0.06, -0.22, 0.24), lens_mm=_lerp(36.0, 44.0, ou), fstop=3.2, roll_deg=-3.5 * math.sin(ou * math.pi))
            else:
                cu = _smootherstep((f - 386) / 21.0)
                cpos = _lerp3((sx_pos + 0.18, -1.18, 0.36), (sx_pos + 0.04, -0.96, 0.32), cu)
                _key_camera(cam, focus, f, cpos, (sx_pos - 0.04, -0.24, 0.28), lens_mm=_lerp(48.0, 56.0, cu), fstop=2.8, roll_deg=3.0 * cu)
        else:
            # Skate Chase with KICKFLIP JUMP (408..434) + Rear-Over-Shoulder Sprint & Eye-Pop (434..456)!
            if f == 408:
                for st in stud_pool[16:28]:
                    _set_vis_recursive(st, True, frame=f)

            cu = (f - 408) / 47.0
            zu = _smootherstep(cu)
            sx_pos = _lerp(0.74, -1.32, zu)
            sy_slalom = -0.28 + 0.16 * math.sin(zu * math.pi * 2.5)
            carve_lean = 14.0 * math.cos(zu * math.pi * 2.5)

            # Mini-Kickflip Jump between frames 413..429!
            if 413 <= f <= 429:
                ku = (f - 413) / 16.0
                flip_z = 0.28 * math.sin(ku * math.pi)
                board_roll = 360.0 * _smootherstep(ku)
                chk_jump = 0.34 * math.sin(ku * math.pi)
                w_flap = -42.0 * math.sin(ku * math.pi)
            else:
                flip_z, board_roll, chk_jump, w_flap = 0.0, 0.0, 0.0, -18.0

            _key_pose(skate["root"], f, loc=(sx_pos, sy_slalom, flip_z), rot_deg=(0.0, board_roll, -90.0 + carve_lean * 0.6))
            for part in skate["parts"]:
                aloc = tuple(part["assembled_loc"])
                arot = tuple(math.degrees(a) for a in part["assembled_rot"])
                if "Wheel" in part.name:
                    arot = (zu * 1620.0, arot[1], arot[2])
                _key_pose(part, f, loc=aloc, rot_deg=arot)

            _key_pose(chicken["root"], f, loc=(sx_pos, sy_slalom, 0.118 + chk_jump), rot_deg=(carve_lean, 0, -82.0))
            _key_pose(chicken["wing_l"], f, rot_deg=(0, 0, w_flap))
            _key_pose(chicken["wing_r"], f, rot_deg=(0, 0, -w_flap))
            _key_pose(apple, f, loc=(sx_pos - 0.15, sy_slalom, 0.32 + chk_jump), rot_deg=(0, 0, 0))

            # T-Rex Eye-Pop (434..448 -> ZERO 4-eyes via "none"!) + Furious 2-Joint Sprint!
            tx = _lerp(-0.12, -0.78, _smootherstep(max(0.0, (cu - 0.15) / 0.85)))
            bz, ry = _apply_trex_walk_2joint(trex, f, cu * math.pi * 8.0, stride=34.0)
            _key_pose(trex["root"], f, loc=(tx, 0.18, bz), rot_deg=(0, 0, _lerp(36.0, -32.0, _smootherstep(min(1.0, cu * 1.5)))))
            _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(16.0, ry, 0))
            _key_pose(trex["head"], f, rot_deg=(0.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(30.0 + 6.0 * math.sin(t_s * 18.0), 0, 0))
            _apply_trex_tail_wave(trex, f, t_s, amp=18.0, freq=10.5)

            eye_pop_active = 434 <= f <= 448
            _set_vis_recursive(trex["eye_pop_l"], eye_pop_active, frame=f)
            _set_vis_recursive(trex["eye_pop_r"], eye_pop_active, frame=f)
            _apply_trex_blink(trex, f, allow_blink=(not eye_pop_active))
            if eye_pop_active:
                pop_ext = math.sin(((f - 434) / 14.0) * math.pi)
                _key_pose(trex["eye_pop_l"], f, loc=(0.122, -0.18 - 0.25 * pop_ext, 0.172))
                _key_pose(trex["eye_pop_r"], f, loc=(-0.122, -0.18 - 0.25 * pop_ext, 0.172))
                set_trex_expression(trex, "none", frame=f)
            else:
                set_trex_expression(trex, "angry", frame=f)

            _set_vis_recursive(mark_e, f >= 442, frame=f)
            if f >= 442:
                _key_pose(mark_e, f, loc=(tx, 0.18, 1.38 + 0.06 * math.sin(t_s * 14.0)), rot_deg=(0, 0, 0))
            for idx_s, st in enumerate(stud_pool[16:28]):
                su_p = (cu * 2.8 + idx_s * 0.17) % 1.0
                ang = idx_s * 0.55 + t_s * 2.5
                _key_pose(st, f, loc=(tx + 0.26 * su_p * math.cos(ang), 0.18 + 0.22 * su_p * math.sin(ang), 1.24 + 0.45 * su_p), rot_deg=(su_p * 340, 0, idx_s * 45))

            # CUT 13 (408..434): Ultra-Low Wheel-Level Kinetic Tracking Shot catching Chicken's Kickflip Jump!
            # CUT 14 (434..456): 100% Unobstructed South-Center Front-3/4 Whip-Chase on T-Rex's Pop-Out Eyes!
            if f < 434:
                ku_c = _smootherstep((f - 408) / 25.0)
                cpos = _lerp3((0.68, -1.72, 0.34), (-0.42, -1.85, 0.42), ku_c)
                tgt = (sx_pos, sy_slalom, 0.28 + flip_z * 0.65)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=34.0, fstop=3.2, roll_deg=-5.0 * math.sin(ku_c * math.pi))
            else:
                ru_c = _smootherstep((f - 434) / 21.0)
                cpos = _lerp3((-0.18, -2.18, 0.90), (-0.46, -2.32, 0.84), ru_c)
                tgt = _lerp3((tx - 0.08, 0.08, 0.86), (tx - 0.12, 0.02, 0.80), ru_c)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 36.0, ru_c), fstop=3.4, roll_deg=4.0 * math.sin(ru_c * math.pi))

    _set_vis_recursive(trex["eye_pop_l"], False, frame=456)
    _set_vis_recursive(trex["eye_pop_r"], False, frame=456)
    _set_vis_recursive(mark_e, False, frame=456)
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, False, frame=456)

    # Lock crisp soft daylight right up to frame 455 before Meteor Dusk begins!
    set_v3_soft_sky_mood(light_rig, "daylight", frame=455)
    _key_fx_light(fx_light, 455, (0.0, 0.0, 2.5), 0.0)

    # =========================================================================
    # ACT 5 (456..636 = 19.00-26.50s):
    # CUT 15 (Meteor Sky) -> CUT 16 (T-Rex Panic CU) -> CUT 17 (Ayam+Frog Panic CU)
    # -> CUT 18 (Impact BOOM Pullback) -> CUT 19 (Meteor Splits Open) -> CUT 20 (Noob COD Hero Orbit)
    # -> CUT 21 (Suit-Up Arc Sweep) -> CUT 22 (Claws Grip & Lift Apple Crane-Up!)
    # =========================================================================
    _set_vis_recursive(meteor["root"], True, frame=456)
    _key_pose(meteor["shell_l"], 456, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    _key_pose(meteor["shell_r"], 456, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    set_trex_expression(trex, "doom", frame=456)

    # --- 5A: Meteor Descent & Rapid Reaction Cuts (456..516) ---
    for f in range(456, 516):
        u = (f - 456) / 59.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)

        # Gentle dusk-indigo + 1 soft twilight spark (NO harsh white strobe for kids' eyes!)
        if 462 <= f <= 466:
            set_v3_soft_sky_mood(light_rig, "soft_spark", frame=f)
        else:
            set_v3_soft_sky_mood(light_rig, "meteor_dusk", frame=f)

        m_pos = _lerp3((2.1, 3.0, 5.8), (0.58, -0.06, 1.25), u ** 1.2)
        _key_pose(meteor["root"], f, loc=m_pos, rot_deg=(28.0 + u * 60.0, -24.0, u * 260.0), scale=(1.35, 1.35, 1.35))
        _key_fx_light(fx_light, f, (m_pos[0], m_pos[1] - 0.3, m_pos[2] - 0.2), 380.0 + 90.0 * math.sin(t_s * 20.0), (1.0, 0.56, 0.24))
        for fi, fst in enumerate(meteor["fire_studs"]):
            fsc = 2.2 + 0.55 * math.sin(t_s * 24.0 + fi)
            _key_pose(fst, f, scale=(1.7, 1.7, fsc))

        shiver = 3.5 * math.sin(t_s * 34.0)
        _apply_trex_crouch(trex, f, 0.28)
        _key_pose(trex["root"], f, loc=(-0.34, 0.05, 0.0), rot_deg=(0, 0, -14.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(-12.0, shiver * 0.5, 0))
        _key_pose(trex["neck"], f, rot_deg=(-26.0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(-22.0 + shiver, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(34.0 + 4.0 * math.sin(t_s * 18.0), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-55.0 + shiver, 0, 20.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-55.0 - shiver, 0, -20.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=9.0, freq=14.0)

        _key_pose(skate["root"], f, loc=(0.42, -0.10, 0.0), rot_deg=(0, 0, -25.0))
        _key_pose(chicken["root"], f, loc=(0.42, -0.10, 0.118), rot_deg=(-12.0, shiver, -15.0))
        _key_pose(chicken["head"], f, rot_deg=(-44.0, 0, 0))
        _key_pose(apple, f, loc=(0.34, -0.25, 0.30), rot_deg=(0, 0, 0))
        _key_pose(frog["root"], f, loc=(0.82, 0.24, 0.06), rot_deg=(-38.0, shiver, -25.0))

        # CUT 15 (456..482): Sweeping Worm's-Eye Sky Tilt tracking cratered Meteor!
        # CUT 16 (482..498): Punchy Close-Up Reaction on T-Rex panicking!
        # CUT 17 (498..516): Punchy Close-Up Reaction on Ayam & Frog staring wide-eyed at sky!
        if f < 482:
            su = _smootherstep((f - 456) / 25.0)
            _key_camera(cam, focus, f, _lerp3((-0.30, -2.85, 0.42), (0.05, -2.45, 0.56), su), m_pos, lens_mm=_lerp(36.0, 48.0, su), fstop=4.0, roll_deg=_lerp(-5.0, 4.0, su))
        elif f < 498:
            su = _smootherstep((f - 482) / 15.0)
            _key_camera(cam, focus, f, _lerp3((-0.10, -2.05, 0.78), (-0.18, -1.72, 0.74), su), (-0.34, -0.05, 0.96), lens_mm=_lerp(42.0, 50.0, su), fstop=3.2, roll_deg=5.0)
        else:
            su = _smootherstep((f - 498) / 17.0)
            _key_camera(cam, focus, f, _lerp3((0.68, -2.05, 0.58), (0.62, -1.78, 0.50), su), (0.58, 0.02, 0.34), lens_mm=_lerp(40.0, 48.0, su), fstop=3.2, roll_deg=-5.0)

    # --- 5B: Impact BOOM (516..542) -> Meteor Splits Open (542..566) -> Noob COD Hero Orbit (566..592) ---
    for st in stud_pool[28:56]:
        _set_vis_recursive(st, True, frame=516)
    blast_dirs = [
        (rng.uniform(-1.55, 1.55), rng.uniform(-1.15, 1.25), rng.uniform(0.9, 2.3), rng.uniform(-420, 420))
        for _ in range(28)
    ]

    for f in range(516, 592):
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=(f >= 550))

        if f < 566:
            u = (f - 516) / 49.0
            shk_amp = 0.08 * math.exp(-u * 8.5)
            shx = shk_amp * math.sin(t_s * 55.0)
            shz = shk_amp * math.cos(t_s * 48.0)

            _key_pose(meteor["root"], f, loc=(0.58, -0.10, 0.14), rot_deg=(0, 0, 0), scale=(1.0, 1.0, 1.0))
            _set_vis_recursive(meteor["fire_root"], f < 534, frame=f)

            if f < 534:
                set_v3_soft_sky_mood(light_rig, "meteor_dusk", frame=f)
                _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 520.0 * (1.0 - (f - 516) / 18.0), (1.0, 0.62, 0.28))
                _key_pose(meteor["shell_l"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
                _key_pose(meteor["shell_r"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
                _set_vis_recursive(noob["root"], False, frame=f)
                _set_vis_recursive(cod_box, False, frame=f)
                set_trex_expression(trex, "shock", frame=f)
            else:
                set_v3_soft_sky_mood(light_rig, "daylight", frame=f)
                _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 0.0)
                ou = _ease_out_back(min(1.0, (f - 534) / 18.0), overshoot=1.0)
                _key_pose(meteor["shell_l"], f, loc=(0.38 * ou, 0.16 * ou, 0), rot_deg=(0, 62.0 * ou, 22.0 * ou))
                _key_pose(meteor["shell_r"], f, loc=(-0.38 * ou, 0.16 * ou, 0), rot_deg=(0, -62.0 * ou, -22.0 * ou))
                _set_vis_recursive(noob["root"], True, frame=f)
                _set_vis_recursive(cod_box, True, frame=f)
                nu = _smootherstep(min(1.0, (f - 538) / 26.0))
                nx, ny = _lerp(0.58, 0.48, nu), _lerp(-0.10, -0.36, nu)
                _key_pose(noob["root"], f, loc=(nx, ny, 0.03 * abs(math.sin(nu * math.pi * 3.0))), rot_deg=(0, 0, -16.0))
                # Negative X rotation swings downward-hanging -Z arms FORWARD (-Y) holding COD box!
                _key_pose(noob["arm_l"], f, rot_deg=(-72.0, 0, 0))
                _key_pose(noob["arm_r"], f, rot_deg=(-72.0, 0, 0))
                _key_pose(cod_box, f, loc=(nx - 0.10, ny - 0.24, 0.34), rot_deg=(0, 0, -16.0))
                set_trex_expression(trex, "confused", frame=f)

            cu = min(1.0, (f - 516) / 24.0)
            _key_pose(chicken["root"], f, loc=(_lerp(0.45, 1.55, cu), _lerp(-0.10, 0.55, cu), 0.12 + 0.92 * math.sin(cu * math.pi)), rot_deg=(cu * 360, cu * 180, 0))
            _key_pose(skate["root"], f, loc=(_lerp(0.45, 1.75, cu), _lerp(-0.10, 0.25, cu), 0.02 + 0.65 * math.sin(cu * math.pi)), rot_deg=(cu * 240, 0, -45))
            au = min(1.0, (f - 516) / 26.0)
            _key_pose(apple, f, loc=(_lerp(0.36, -0.18, au), _lerp(-0.25, -0.82, au), 0.46 * math.sin(au * math.pi)), rot_deg=(0, 0, au * 200))

            for idx_b, st in enumerate(stud_pool[28:56]):
                vx, vy, vz, vr = blast_dirs[idx_b]
                bt = min(1.0, u * 1.45)
                z_b = max(0.02, 0.26 + vz * bt - 2.35 * (bt ** 2))
                _key_pose(st, f, loc=(0.58 + vx * bt, -0.10 + vy * bt, z_b), rot_deg=(vr * bt, vr * 0.5 * bt, 0))

            _apply_trex_crouch(trex, f, 0.15 * (1.0 - u))
            _key_pose(trex["root"], f, loc=(-0.50, -0.05, 0.0), rot_deg=(0, 0, 58.0))
            _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(6.0, 0, 0))
            _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(4.0, 12.0 * math.sin(u * math.pi), 0))
            _key_pose(trex["jaw"], f, rot_deg=(14.0, 0, 0))
            _apply_trex_tail_wave(trex, f, t_s, amp=10.0, freq=5.5)

            # CUT 18 (516..542): Impact Shockwave Pullback with damped physical rumble!
            # CUT 19 (542..566): Smooth Push-In as Cratered Meteor splits open in warm daylight!
            if f < 542:
                su = _smootherstep((f - 516) / 25.0)
                cpos = _lerp3((0.35 + shx, -2.85, 0.85 + shz), (0.32 + shx, -3.55, 1.05 + shz), su)
                _key_camera(cam, focus, f, cpos, (0.34, -0.12, 0.54), lens_mm=_lerp(38.0, 32.0, su), fstop=3.8)
            else:
                su = _smootherstep((f - 542) / 23.0)
                cpos = _lerp3((0.32, -3.30, 0.96), (0.36, -2.25, 0.74), su)
                _key_camera(cam, focus, f, cpos, (0.42, -0.18, 0.50), lens_mm=_lerp(34.0, 44.0, su), fstop=3.4)
        else:
            # CUT 20 (566..592): Sleek Low Hero Orbit around Micro-Brick Roblox Noob waving & offering COD Box!
            if f == 566:
                for st in stud_pool[28:56]:
                    _set_vis_recursive(st, False, frame=f)
            u = (f - 566) / 25.0
            nu = _smootherstep(min(1.0, u / 0.55))
            nx, ny = _lerp(0.48, 0.42, nu), _lerp(-0.36, -0.58, nu)
            wlk = math.sin(nu * math.pi * 2.0) if nu < 1.0 else 0.0
            _key_pose(noob["root"], f, loc=(nx, ny, 0.028 * abs(wlk)), rot_deg=(0, 0, _lerp(-16.0, -28.0, nu)))
            _key_pose(noob["leg_l"], f, rot_deg=(-22.0 * wlk, 0, 0))
            _key_pose(noob["leg_r"], f, rot_deg=(22.0 * wlk, 0, 0))
            _key_pose(noob["head"], f, rot_deg=(4.0 * math.sin(t_s * 9.0), 8.0 * math.sin(t_s * 6.0), 0))
            # Right arm offers COD box forward (-75°), Left arm waves cheerfully (-142° + wave)!
            _key_pose(noob["arm_r"], f, rot_deg=(-74.0, 0, 0))
            _key_pose(noob["arm_l"], f, rot_deg=(-142.0, 18.0 * math.sin(t_s * 16.0), 0))
            _key_pose(cod_box, f, loc=(nx - 0.16, ny - 0.27, 0.31 + 0.025 * math.sin(t_s * 9.0)), rot_deg=(0, 0, -28.0))

            _key_pose(trex["head"], f, rot_deg=(6.0, 14.0 * math.sin(t_s * 4.0), 0))
            _apply_trex_tail_wave(trex, f, t_s, amp=9.0, freq=5.0)

            az = _lerp(-24.0, 26.0, _smootherstep(u))
            cpos = _orbit_pos((nx - 0.08, ny, 0.0), _lerp(2.15, 1.85, _smootherstep(u)), az, _lerp(0.68, 0.56, _smootherstep(u)))
            _key_camera(cam, focus, f, cpos, (nx - 0.10, ny - 0.08, 0.44), lens_mm=42.0, fstop=3.2)

    _set_vis_recursive(meteor["root"], False, frame=592)
    _set_vis_recursive(cod_box, False, frame=592)

    # --- 5C: CUT 21 (Suit-Up Arc Sweep: 592..614) -> CUT 22 (Claws Grip & Lift Apple Crane-Up: 614..636) ---
    _set_vis_recursive(trex["claw_l"], True, frame=592)
    _set_vis_recursive(trex["claw_r"], True, frame=592)
    claw_tip_l = bpy.data.objects["ClawTipIn_L"]
    claw_tip_r = bpy.data.objects["ClawTipIn_R"]

    for f in range(592, 636):
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=True)
        _apply_trex_crouch(trex, f, 0.0)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, HIP_Z), rot_deg=(-4.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=13.0, freq=7.0)

        # Noob cheers jumping happily with both arms raised UP (-148°)!
        cheer = abs(math.sin(t_s * 10.0))
        _key_pose(noob["root"], f, loc=(0.74, -0.20, 0.09 * cheer), rot_deg=(0, 0, 22.0))
        _key_pose(noob["leg_l"], f, rot_deg=(0, 0, 0))
        _key_pose(noob["leg_r"], f, rot_deg=(0, 0, 0))
        _key_pose(noob["arm_l"], f, rot_deg=(-148.0, 16.0 * cheer, 0))
        _key_pose(noob["arm_r"], f, rot_deg=(-148.0, -16.0 * cheer, 0))

        if f < 614:
            # CUT 21: Heroic Suit-Up Arc Sweep + warm golden-sky energy glow!
            su = (f - 592) / 21.0
            sc = max(0.08, _ease_out_back(su, overshoot=1.35))
            _key_pose(trex["claw_l"], f, scale=(sc, sc, sc))
            _key_pose(trex["claw_r"], f, scale=(sc, sc, sc))
            _key_pose(trex["arm_l"], f, rot_deg=(12.0, 0, -8.0))
            _key_pose(trex["arm_r"], f, rot_deg=(12.0, 0, 8.0))
            set_trex_expression(trex, "shock", frame=f)
            _key_pose(trex["head"], f, rot_deg=(6.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(18.0, 0, 0))
            _key_pose(apple, f, loc=(-0.18, -1.14, 0.0), rot_deg=(0, 0, 0))
            _key_fx_light(fx_light, f, (-0.15, -0.85, 0.85), 260.0 * math.sin(su * math.pi), (0.65, 0.88, 1.0))

            az = _lerp(-34.0, 26.0, _smootherstep(su))
            cpos = _orbit_pos((-0.10, -0.25, 0.0), 2.48, az, _lerp(0.64, 0.96, su))
            _key_camera(cam, focus, f, cpos, (-0.10, -0.25, 0.78), lens_mm=38.0, fstop=3.4)
        else:
            # CUT 22: Claws reach DOWN (+38°) to grip Apple, then lift UP (-18°) locking Apple center!
            _key_fx_light(fx_light, f, (-0.15, -0.85, 0.85), 0.0)
            gu = (f - 614) / 21.0
            _key_pose(trex["claw_l"], f, scale=(1, 1, 1))
            _key_pose(trex["claw_r"], f, scale=(1, 1, 1))
            set_trex_expression(trex, "smug", frame=f)

            if gu < 0.38:
                a_ang = _lerp(12.0, 38.0, _smootherstep(gu / 0.38))
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -8.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 8.0))
                _key_pose(apple, f, loc=(-0.18, -1.14, 0.0), rot_deg=(0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(12.0, 0, 0))
            else:
                lu = _ease_out_back(min(1.0, (gu - 0.38) / 0.54), overshoot=0.85)
                a_ang = _lerp(38.0, -18.0, lu)
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -9.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 9.0))
                bpy.context.view_layer.update()
                grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
                grip_loc = plateau.matrix_world.inverted() @ grip_w
                # Subtract 0.072 (apple vertical center offset) so apple sits dead-center between yellow pincers!
                _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.072), rot_deg=(0, 0, lu * 120))
                _key_pose(trex["head"], f, rot_deg=(-6.0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(28.0, 0, 0))

            su_b = _smootherstep(gu)
            cpos = _lerp3((0.18, -3.15, 0.74), (-0.06, -2.96, 1.06), su_b)
            _key_camera(cam, focus, f, cpos, (-0.04, -0.30, 0.84), lens_mm=_lerp(36.0, 40.0, su_b), fstop=3.4)

    # =========================================================================
    # ACT 6 (636..756 = 26.50-31.50s):
    # CUT 23 (BUKIT-SAURUS Rises Grounded: 636..676)
    # -> CUT 24 (Extreme CU Giant Yawn + Inhale: 676..710)
    # -> CUT 25 (Explosive Pullback MEGA SNEEZE Slow-Mo Finale: 710..756!)
    # =========================================================================
    set_trex_expression(trex, "shock", frame=636)
    for leg in bs["legs"]:
        _set_vis_recursive(leg, True, frame=636)

    # --- CUT 23: Giant Micro-Brick BUKIT-SAURUS Rises on 4 Chunky Grounded Pillar Legs (636..676) ---
    for f in range(636, 676):
        u = (f - 636) / 39.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)
        lift_u = _smootherstep(min(1.0, u / 0.88))
        rumble = 0.065 * (1.0 - lift_u * 0.7) * math.sin(t_s * 42.0)

        # Lift height 1.85m plants gp=-113 feet flush on CanyonFloor (-2.21m)!
        _key_pose(plateau, f, loc=(rumble, 0.0, 1.85 * lift_u), rot_deg=(2.2 * math.sin(u * math.pi * 3.0) * (1.0 - lift_u), 0, 0))
        for leg in bs["legs"]:
            _key_pose(leg, f, rot_deg=(0.0, 0.0, 0.0))

        _key_pose(bs["neck"], f, loc=_lerp3((1.10, -0.70, -0.95), (1.30, -1.25, -0.58), lift_u), rot_deg=(0, 0, _lerp(12.0, -16.0, lift_u)))
        _key_pose(bs["head"], f, rot_deg=(0.0, -4.0 * lift_u, _lerp(-55.0, -82.0, lift_u)), scale=(1.25, 1.25, 1.25))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 14.0 * math.sin(lift_u * math.pi), 0.0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, 22.0 * math.sin(u * math.pi * 2.5)))

        wob = 10.0 * math.sin(t_s * 16.0)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.05 * abs(math.sin(t_s * 14.0))), rot_deg=(0, wob, -8.0))
        _key_pose(trex["jaw"], f, rot_deg=(34.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=16.0, freq=12.0)
        _key_pose(noob["root"], f, loc=(0.74, -0.20, 0.05 * abs(math.cos(t_s * 14.0))), rot_deg=(0, -wob, 12.0))

        bpy.context.view_layer.update()
        grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
        grip_loc = plateau.matrix_world.inverted() @ grip_w
        _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.072), rot_deg=(0, 0, 0))

        su = _smootherstep(u)
        cpos = _lerp3((-0.06, -2.96, 1.06), (1.15, -10.50, 2.55), su)
        tgt = _lerp3((-0.04, -0.30, 0.84), (0.20, -0.35, 0.45), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 26.5, su), fstop=4.8, roll_deg=2.2 * math.sin(u * math.pi * 3.0) * (1.0 - su))

    # --- CUT 24: Framed Close-Up BUKIT-SAURUS Giant Yawn & 2-Step Inhale ("HAAA... HAAA...") (676..710) ---
    for f in range(676, 710):
        u = (f - 676) / 33.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)

        inh = _smootherstep(u) + 0.16 * math.sin(u * math.pi * 3.0)
        _key_pose(plateau, f, loc=(0, 0, 1.85 + 0.16 * inh), rot_deg=(-4.5 * inh, 0, 0))
        _key_pose(bs["head"], f, rot_deg=(0.0, -24.0 * inh, -82.0), scale=(1.25 * (1.0 + 0.07 * inh), 1.25 * (1.0 + 0.07 * inh), 1.25 * (1.0 + 0.05 * inh)))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 38.0 * inh, 0.0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, -14.0 * inh))
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0))
        _key_pose(noob["root"], f, loc=(0.74, -0.20, 0.0), rot_deg=(0, 0, 12.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=12.0, freq=8.0)

        # Clean centered framing capturing ENTIRE yawning dinosaur head, eyes, horns & pink tongue!
        su = _smootherstep(u)
        cpos = _lerp3((3.45, -7.85, 2.02), (3.25, -6.95, 2.15), su)
        tgt = _lerp3((2.00, -2.65, 1.72), (2.05, -2.65, 1.82), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(34.0, 40.0, su), fstop=3.6, roll_deg=3.2 * su)

    # --- CUT 25: Explosive Pullback MEGA SNEEZE Slow-Mo Finale (710..756) ---
    for st in stud_pool[56:84]:
        _set_vis_recursive(st, True, frame=710)
    sneeze_vecs = [
        (rng.uniform(-1.8, 1.8), rng.uniform(-5.5, -2.5), rng.uniform(-1.1, 2.0), rng.uniform(-440, 440))
        for _ in range(28)
    ]

    for f in range(710, total_frames):
        u = (f - 710) / max(1, total_frames - 710 - 1)
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)

        bu = 0.85 * _smootherstep(min(1.0, u / 0.56)) + 0.15 * max(0.0, (u - 0.56) / 0.44)
        recoil = math.sin(min(1.0, u * 3.0) * math.pi)
        _key_pose(plateau, f, loc=(0, 0, 1.85 - 0.20 * recoil), rot_deg=(8.0 * (1.0 - bu), 0, 0))
        _key_pose(bs["head"], f, rot_deg=(0.0, _lerp(-24.0, 22.0, min(1.0, u * 5.0)), -82.0), scale=(1.25, 1.25, 1.25))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 44.0, 0.0))

        # Launch all 4 characters higher & closer toward camera so silhouettes pop cleanly against pastel sky!
        _key_pose(trex["root"], f, loc=_lerp3((-0.15, -0.10, 0.0), (0.35, -4.35, 0.92), bu), rot_deg=(bu * 255, bu * 130, -14.0 + bu * 42))
        _key_pose(trex["jaw"], f, rot_deg=(36.0, 0, 0))
        _key_pose(noob["root"], f, loc=_lerp3((0.74, -0.20, 0.0), (-0.42, -4.30, 1.18), bu), rot_deg=(bu * 320, -bu * 210, bu * 150))
        _key_pose(chicken["root"], f, loc=_lerp3((1.35, 0.35, 0.10), (1.12, -4.40, 1.28), bu), rot_deg=(-bu * 380, bu * 240, 0))
        _key_pose(apple, f, loc=_lerp3((-0.18, -1.25, 1.05), (0.86, -4.65, 0.72), bu), rot_deg=(bu * 290, bu * 160, 0))

        for idx_sn, st in enumerate(stud_pool[56:84]):
            vx, vy, vz, vr = sneeze_vecs[idx_sn]
            _key_pose(st, f, loc=(1.45 + vx * bu, -1.65 + vy * bu, -0.10 + vz * bu), rot_deg=(vr * bu, vr * 0.6 * bu, 0))

        shk = 0.09 * math.exp(-u * 9.0) * math.sin(t_s * 60.0)
        cpos = _lerp3((1.05 + shk, -8.45, 2.35 + shk), (1.05, -9.05, 2.48), _smootherstep(u))
        _key_camera(cam, focus, f, cpos, (0.30, -0.80, 1.25), lens_mm=27.5, fstop=4.6, roll_deg=-3.5 * _smootherstep(min(1.0, u * 2.5)))

    _force_visibility_and_camera_constant(scene)

    scene.frame_set(0)
    save_blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(save_blend_path))
    return {"blend_path": str(save_blend_path), "total_frames": total_frames, "unique_meshes": len(bpy.data.meshes)}


def render_stage2_v3_16shot_grid(blend_path: Path, out_grid: Path) -> Path:
    """Render 16 key beats across all 25 V3 camera cuts WITH per-frame frustum culling into a 4x4 QA grid."""
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=16)
    # Re-apply V3 soft AgX look (configure_cycles_optix sets Medium High Contrast)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.02
    scene.render.resolution_x = 405
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    cam = scene.camera
    cull_cands = collect_cullable_environment_objects()

    QA_DIR.mkdir(parents=True, exist_ok=True)
    picks = [
        (18, "C1: Cloud Crane-Down"),
        (60, "C2: Hero Orbit Roar"),
        (140, "C4: Low 2-Joint Stomp"),
        (185, "C5: OTS Sculpt Apple"),
        (218, "C6: Crash-Zoom 2-Studs"),
        (252, "C7: Dutch Orbit Hops"),
        (308, "C9: Loose Tooth Bounce"),
        (344, "C10: Worm-Eye Smug Ayam"),
        (372, "C11: Orbit Snap-Build"),
        (398, "C12: Cool Shades CU"),
        (421, "C13: Skate Kickflip!"),
        (441, "C14: Eye-Pop Chase!"),
        (472, "C15: Soft Dusk Meteor"),
        (580, "C20: Micro Noob COD"),
        (628, "C22: Claws Lift Apple"),
        (672, "C23: BUKIT-SAURUS"),
    ]
    # Note: Also render C24 Yawn (698) & C25 Sneeze (742) as quick separate pair or swap? Wait—let's check!
    # Actually let's replace C1 (18) & C7 (252) so BOTH C24 Yawn (698) AND C25 Sneeze (742) are audited in the 4x4 grid!
    picks[0] = (14, "C1: Cloud Crane-Down")
    picks[5] = (698, "C24: Bukit Yawn Inhale")
    picks[6] = (742, "C25: Sneeze Slow-Mo!")
    # Keep sorted chronologically for clean reading!
    picks.sort(key=lambda x: x[0])

    tile_specs = []
    cull_ratios = []
    for idx, (kf, label) in enumerate(picks):
        scene.frame_set(kf)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_ratios.append(st["cull_ratio"])
        tile_p = QA_DIR / f"v3_tile_{idx:02d}.png"
        scene.render.filepath = str(tile_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V3 QA] {label} (f={kf}, culled={st['cull_ratio']*100:.0f}%) in {time.time()-t0:.2f}s", flush=True)
        tile_specs.append({"path": str(tile_p), "label": f"{label} ({st['cull_ratio']*100:.0f}%)"})

    manifest_p = QA_DIR / "v3_stage2_manifest.json"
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
        "    d.text((8, 7), t['label'], fill=(255, 228, 96), font=font)",
        "    imgs.append(im)",
        "w, h = imgs[0].size",
        "g = Image.new('RGB', (w * 4, h * 4))",
        "for i, im in enumerate(imgs):",
        "    g.paste(im, ((i % 4) * w, (i // 4) * h))",
        "g.save(m['out'], quality=92)",
    ])
    subprocess.run(["python", "-c", stitch_code], check=True)
    avg_cull = sum(cull_ratios) / max(1, len(cull_ratios))
    print(f"[V3 QA GRID DONE] avg_frustum_culled={avg_cull*100:.1f}% -> {out_grid}", flush=True)
    return out_grid


if __name__ == "__main__":
    tl_p = DATA_DIR / "timeline_v3.json"
    bl_p = SCENES_DIR / "master_lego_dino_v3.blend"
    meta = animate_v3_micro_movie(tl_p, bl_p)
    print("V3 BLEND BUILT:", meta, flush=True)
    render_stage2_v3_16shot_grid(bl_p, QA_DIR / "stage2_v3_16shots_grid.jpg")
