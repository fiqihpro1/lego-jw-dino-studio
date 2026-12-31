"""V4 Official LEGO Jurassic Park 24fps Animation Choreography (25 Dynamic Cuts: Rexy, Raptor Blue, Ranger & BUKIT-SAURUS)."""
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
from src.lego_characters import _set_vis_recursive, set_trex_expression
from src.lego_jurassic_dinosaurs import build_all_characters_v4
from src.lego_jurassic_materials import clear_v4_material_cache
from src.lego_jurassic_world import build_world_v4
from src.lego_materials import clear_material_cache
from src.scene_setup import (
    configure_cycles_optix,
    point_camera_at,
    setup_v3_kid_friendly_lighting,
)

HIP_Z = 0.58  # Matches V4 Official Molded LEGO Rexy hip pivot height


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


def _smootherstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _ease_out_back(t: float, overshoot: float = 1.50) -> float:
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


def _set_v4_jurassic_sky(light_rig: dict, mood: str, frame: int | None = None) -> None:
    """Isla Nublar warm sunlit daylight <-> gentle dusk-indigo storm (matches LEGO Jurassic World RTV look!)."""
    sun_d = light_rig["sun"].data
    rim_d = light_rig["rim"].data
    bg = light_rig["bg_node"]
    mix_mood = light_rig["mood_mix"]

    if mood == "meteor_dusk":
        mix_mood.inputs[0].default_value = 0.82
        bg.inputs["Strength"].default_value = 0.86
        sun_d.energy = 2.05
        sun_d.color = (1.0, 0.70, 0.48)
        rim_d.energy = 150.0
    elif mood == "soft_spark":
        mix_mood.inputs[0].default_value = 0.50
        bg.inputs["Strength"].default_value = 1.20
        sun_d.energy = 3.00
        sun_d.color = (0.94, 0.92, 1.0)
        rim_d.energy = 180.0
    else:
        mix_mood.inputs[0].default_value = 0.0
        bg.inputs["Strength"].default_value = 1.08
        sun_d.energy = 4.2
        sun_d.color = (1.0, 0.95, 0.86)
        rim_d.energy = 120.0

    if frame is not None:
        mix_mood.inputs[0].keyframe_insert("default_value", frame=frame)
        bg.inputs["Strength"].keyframe_insert("default_value", frame=frame)
        sun_d.keyframe_insert("energy", frame=frame)
        sun_d.keyframe_insert("color", frame=frame)
        rim_d.keyframe_insert("energy", frame=frame)


def _apply_trex_tail_wave(trex: dict, frame: int, t_s: float, amp: float = 12.0, freq: float = 6.0, pitch_bias: float = 0.0) -> None:
    for ti, tseg in enumerate(trex["tail_segs"]):
        phase = t_s * freq - ti * 0.68
        yaw = (amp + ti * 3.4) * math.sin(phase)
        pitch = pitch_bias + 3.8 * math.cos(phase * 0.85)
        _key_pose(tseg, frame, rot_deg=(pitch, 0.0, yaw))


def _apply_trex_blink(trex: dict, frame: int, allow_blink: bool = True) -> None:
    if not allow_blink:
        sz = 0.01
    else:
        cycle = frame % 54
        sz = 0.62 if cycle == 46 else (1.00 if cycle == 47 else (0.50 if cycle == 48 else 0.01))
    for bl in trex["blink_lids"]:
        _key_pose(bl, frame, scale=(1.0, 1.0, sz))


def _apply_trex_walk_2joint(trex: dict, frame: int, phase_rad: float, stride: float = 28.0) -> tuple[float, float]:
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
    c = max(0.0, min(1.0, crouch_01))
    _key_pose(trex["leg_l"], frame, rot_deg=(-28.0 * c, 0.0, 0.0))
    _key_pose(trex["knee_l"], frame, rot_deg=(52.0 * c, 0.0, 0.0))
    _key_pose(trex["leg_r"], frame, rot_deg=(-28.0 * c, 0.0, 0.0))
    _key_pose(trex["knee_r"], frame, rot_deg=(52.0 * c, 0.0, 0.0))
    return -0.085 * c


def _force_visibility_and_camera_constant(scene: bpy.types.Scene) -> None:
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


def animate_v4_jurassic_movie(timeline_path: Path, save_blend_path: Path) -> dict:
    """Build Official LEGO Jurassic Park V4 Short (756 frames @ 24fps, 25 kinetic camera cuts)."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    assert total_frames == 756, f"Expected 756 frames (31.50s), got {total_frames}"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()
    clear_v4_material_cache()

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    configure_cycles_optix(scene, samples=18)
    light_rig = setup_v3_kid_friendly_lighting(scene)
    light_rig["sun"].data.energy = 4.2
    light_rig["sun"].data.angle = math.radians(3.4)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.06
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]
    fx_light = light_rig["fx_light"]

    world = build_world_v4()
    cast = build_all_characters_v4(world["plateau_parent"])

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

    # --- 1. CONTINUOUS 24FPS LIVING ISLA NUBLAR WORLD (Swaying Palm Trees, Drifting Clouds, Tropical Butterflies) ---
    for f in range(total_frames):
        t_s = f / float(FPS)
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
    _set_v4_jurassic_sky(light_rig, "daylight", frame=0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 2.5), 0.0)
    _key_pose(plateau, 0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    for leg in bs["legs"]:
        _set_vis_recursive(leg, False, frame=0)
        _key_pose(leg, 0, rot_deg=(0, 0, 0))
    _key_pose(bs["neck"], 0, loc=(1.10, -0.70, -0.95), rot_deg=(0, 0, 12))
    _key_pose(bs["head"], 0, rot_deg=(0, 0, -55), scale=(1.22, 1.22, 1.22))
    _key_pose(bs["jaw"], 0, rot_deg=(0, 0, 0))
    _key_pose(bs["tail"], 0, rot_deg=(0, 0, 0))
    _key_pose(blue["shades"], 0, loc=(0.0, -0.165, 0.285))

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
    # ACT 1 (0..120 = 0.00-5.00s): CUT 1 (JURASSIC PARK Gate Crane-Down) -> CUT 2 (Rexy Hero Orbit Roar) -> CUT 3 (Whip-Pan Parrots)
    # =========================================================================
    set_trex_expression(trex, "fierce", frame=0)
    for b in birds:
        _set_vis_recursive(b["root"], True, frame=0)

    for f in range(0, 120):
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=(f < 42 or f > 86))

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

        # CUT 1 (0..36): Iconic JURASSIC PARK Gate + Torches Crane-Down right onto Rexy!
        # CUT 2 (36..84): Heroic Low-Angle Orbital Push-In during Rexy's mighty ROAR!
        # CUT 3 (84..120): Whip-Pan catching tumbling jungle leaves & fleeing LEGO Parrots!
        if f < 36:
            su = _smootherstep(f / 35.0)
            cpos = _lerp3((-0.15, -4.15, 2.05), (-0.65, -2.55, 0.84), su)
            tgt = _lerp3((0.0, 0.85, 1.55), (-0.18, -0.10, 0.90), su)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(28.0, 38.0, su), fstop=4.0, roll_deg=-2.0 * (1.0 - su))
        elif f < 84:
            su = _smootherstep((f - 36) / 47.0)
            az = _lerp(26.0, -24.0, su)
            rad = _lerp(2.40, 1.96, su)
            cpos = _orbit_pos((-0.20, -0.10, 0.0), rad, az, _lerp(0.62, 0.96, su))
            _key_camera(cam, focus, f, cpos, (-0.18, -0.10, 0.90), lens_mm=_lerp(36.0, 45.0, su), fstop=3.4, roll_deg=-3.2 * math.sin(su * math.pi))
        else:
            wu = _smootherstep((f - 84) / 35.0)
            cpos = _lerp3((-0.85, -2.10, 0.96), (-0.38, -3.15, 1.12), wu)
            tgt = _lerp3((-0.18, -0.10, 0.90), (0.38, 0.55, 1.55), wu)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(44.0, 32.0, wu), fstop=3.8, roll_deg=3.8 * math.sin(wu * math.pi))

    for b in birds:
        _set_vis_recursive(b["root"], False, frame=120)

    # =========================================================================
    # ACT 2 (120..269 = 5.00-11.20s): CUT 4 (Stomp Cam) -> CUT 5 (OTS Apple Dolly) -> CUT 6 (Crash-Zoom 2-Studs) -> CUT 7 (Dutch Hops)
    # =========================================================================
    for st in stud_pool[:8]:
        _set_vis_recursive(st, True, frame=120)

    for f in range(120, 269):
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=True)

        if f < 200:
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

            if f < 160:
                su = _smootherstep((f - 120) / 39.0)
                cpos = _lerp3((-0.75, -1.95, 0.36), (-0.15, -2.15, 0.50), su)
                tgt = _lerp3((tx + 0.10, -0.08, 0.40), (tx + 0.18, -0.08, 0.52), su)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(36.0, 40.0, su), fstop=3.4, roll_deg=2.5 * math.sin(su * math.pi))
            else:
                su = _smootherstep((f - 160) / 39.0)
                cpos = _lerp3((-0.38, -2.55, 0.96), (0.30, -2.55, 0.84), su)
                tgt = _lerp3((0.18, -0.08, 0.52), (0.28, -0.08, 0.46), su)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(38.0, 44.0, su), fstop=3.4)
        else:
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
            _key_pose(mark_q, f, loc=(-0.04, -0.08, 1.28 + 0.08 * math.sin(t_s * 9.0)), rot_deg=(0, 0, hu * 300.0), scale=(q_sc, q_sc, q_sc))

            if f < 234:
                zu = _ease_out_back(min(1.0, (f - 200) / 18.0), overshoot=0.55)
                cpos = _lerp3((0.30, -2.55, 0.84), (0.30, -2.28, 0.72), min(1.0, (f - 200) / 22.0))
                _key_camera(cam, focus, f, cpos, (0.28, -0.08, 0.54), lens_mm=_lerp(38.0, 46.0, min(1.0, zu)), fstop=3.2, roll_deg=-5.0 * min(1.0, zu))
            else:
                ou = _smootherstep((f - 234) / 34.0)
                az = _lerp(-18.0, 32.0, ou)
                cpos = _orbit_pos((0.10, -0.08, 0.0), 2.38, az, _lerp(0.86, 0.66, ou))
                _key_camera(cam, focus, f, cpos, (0.14, -0.08, 0.66), lens_mm=42.0, fstop=3.4, roll_deg=6.5 * math.sin(ou * math.pi))

    _set_vis_recursive(mark_q, False, frame=269)

    # =========================================================================
    # ACT 3 (269..355 = 11.20-14.80s): CUT 8 (Roar Two-Shot) -> CUT 9 (Loose Fang Bounce) -> CUT 10 (Worm-Eye Smug Raptor Blue!)
    # =========================================================================
    _set_vis_recursive(blue["root"], True, frame=269)
    _set_vis_recursive(blue["shades"], False, frame=269)
    tooth_orig_loc = tuple(trex["loose_tooth"].location)
    tooth_orig_rot = tuple(math.degrees(a) for a in trex["loose_tooth"].rotation_euler)

    for f in range(269, 355):
        u = (f - 269) / 85.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=(u > 0.55))

        # Agile Velociraptor Blue dashes in, leaps onto boulder, snatches glossy LEGO Apple & flashes cheeky chirp!
        _key_pose(blue["tail"], f, rot_deg=(4.0 * math.sin(t_s * 8.0), 0.0, 18.0 * math.sin(t_s * 9.0)))
        if u < 0.34:
            cu = _smootherstep(u / 0.34)
            cx = _lerp(1.42, 0.92, cu)
            wad = math.sin(cu * math.pi * 6.0)
            _key_pose(blue["root"], f, loc=(cx, -0.08, 0.035 * abs(wad)), rot_deg=(0, 6.0 * wad, -84.0))
            _key_pose(blue["leg_l"], f, rot_deg=(-28.0 * wad, 0, 0))
            _key_pose(blue["leg_r"], f, rot_deg=(28.0 * wad, 0, 0))
            _key_pose(blue["head"], f, rot_deg=(8.0 * math.sin(t_s * 11.0), 0, 0))
            _key_pose(blue["beak"], f, rot_deg=(8.0, 0, 0))
            _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        elif u < 0.62:
            cu = (u - 0.34) / 0.28
            cx = _lerp(0.92, ped_x + 0.18, _smootherstep(cu))
            cz = 0.28 * math.sin(cu * math.pi)
            _key_pose(blue["root"], f, loc=(cx, -0.08, cz), rot_deg=(0, 0, -84.0))
            _key_pose(blue["leg_l"], f, rot_deg=(-22.0 * math.sin(cu * math.pi), 0, 0))
            _key_pose(blue["leg_r"], f, rot_deg=(18.0 * math.sin(cu * math.pi), 0, 0))
            _key_pose(blue["wing_l"], f, rot_deg=(28.0 * math.sin(cu * math.pi), 0, -14.0))
            _key_pose(blue["wing_r"], f, rot_deg=(28.0 * math.sin(cu * math.pi), 0, 14.0))
            _key_pose(blue["head"], f, rot_deg=(22.0 * math.sin(cu * math.pi), 0, 0))
            if cu > 0.48:
                _key_pose(apple, f, loc=(cx - 0.18, -0.10, cz + 0.24), rot_deg=(0, 0, 0))
            else:
                _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        else:
            cu = (u - 0.62) / 0.38
            yaw_c = _lerp(-84.0, -24.0, _ease_out_back(min(1.0, cu * 1.8), overshoot=0.9))
            _key_pose(blue["root"], f, loc=(ped_x + 0.18, -0.08, 0.0), rot_deg=(0, 0, yaw_c))
            _key_pose(blue["leg_l"], f, rot_deg=(0, 0, 0))
            _key_pose(blue["leg_r"], f, rot_deg=(0, 0, 0))
            _key_pose(blue["head"], f, rot_deg=(-6.0, 6.0 * math.sin(t_s * 8.0), 0))
            # Cheeky raptor chirp mouth open!
            _key_pose(blue["beak"], f, rot_deg=(26.0 * abs(math.sin(t_s * 14.0)), 0, 0))
            _key_pose(blue["wing_l"], f, rot_deg=(-12.0, 0, -14.0))
            _key_pose(blue["wing_r"], f, rot_deg=(-12.0, 0, 14.0))
            # Hold apple neatly in front of Blue's claws/chest so Blue's striped head & yellow eye shine unobstructed!
            _key_pose(apple, f, loc=(ped_x + 0.02, -0.34, 0.24), rot_deg=(0, 0, 0))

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
            _key_pose(trex["loose_tooth"], f, loc=(tx_l, ty_l, tz_l), rot_deg=(tu * 420, tu * 210, 0))

        # CUT 8 (269..295): Two-Shot Roar!
        # CUT 9 (295..323): Side Close-Up Loose Fang Bounce!
        # CUT 10 (323..355): Worm's-Eye Low Hero Push-In on cheeky Velociraptor Blue!
        if f < 295:
            su = _smootherstep((f - 269) / 25.0)
            _key_camera(cam, focus, f, _lerp3((0.46, -2.55, 1.05), (0.38, -2.35, 0.74), su), (0.34, -0.08, 0.58), lens_mm=38.0, fstop=3.5)
        elif f < 323:
            su = _smootherstep((f - 295) / 27.0)
            _key_camera(cam, focus, f, _lerp3((0.35, -1.82, 0.60), (0.48, -1.68, 0.36), su), (0.28, -0.08, _lerp(0.68, 0.24, su)), lens_mm=48.0, fstop=3.0)
        else:
            wu = _smootherstep((f - 323) / 31.0)
            cpos = _lerp3((0.68, -1.62, 0.42), (0.58, -1.35, 0.38), wu)
            _key_camera(cam, focus, f, cpos, (ped_x + 0.14, -0.18, 0.36), lens_mm=_lerp(42.0, 50.0, wu), fstop=3.0, roll_deg=4.0 * wu)

    _key_pose(trex["loose_tooth"], 355, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)

    # =========================================================================
    # ACT 4 (355..456 = 14.80-19.00s): CUT 11 (180° Orbit Snap-Build) -> CUT 12 (Blue Shades CU)
    #                                  -> CUT 13 (Wheel-Level Kickflip Jump!) -> CUT 14 (Eye-Pop Sprint Chase!)
    # =========================================================================
    _set_vis_recursive(skate["root"], True, frame=355)
    part_scatters = [
        (rng.uniform(-0.62, 0.62), rng.uniform(-0.52, 0.52), rng.uniform(0.10, 0.50), rng.uniform(-180, 180))
        for _ in skate["parts"]
    ]

    for f in range(355, 456):
        t_s = f / float(FPS)
        _key_pose(blue["tail"], f, rot_deg=(5.0 * math.sin(t_s * 10.0), 0.0, 22.0 * math.sin(t_s * 11.0)))

        if f < 408:
            u = (f - 355) / 52.0
            sx_pos, sy_pos = 0.74, -0.48
            _key_pose(skate["root"], f, loc=(sx_pos, sy_pos, 0.0), rot_deg=(0, 0, -90.0))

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
            cz = _lerp(0.24, 0.118, hop_u) + 0.14 * math.sin(hop_u * math.pi)
            _key_pose(blue["root"], f, loc=(sx_pos, sy_pos, cz), rot_deg=(0, 0, _lerp(-24.0, -48.0, hop_u)))
            _key_pose(blue["head"], f, rot_deg=(-4.0, 0, 0))
            _key_pose(blue["beak"], f, rot_deg=(10.0, 0, 0))
            _key_pose(apple, f, loc=(sx_pos - 0.20, sy_pos - 0.18, cz + 0.26), rot_deg=(0, 0, 0))

            shades_on = f >= 384
            _set_vis_recursive(blue["shades"], shades_on, frame=f)
            if shades_on:
                su_sh = _ease_out_back(min(1.0, (f - 384) / 14.0), overshoot=1.1)
                _key_pose(blue["shades"], f, loc=(0.0, -0.165, _lerp(0.285, 0.172, su_sh)))

            set_trex_expression(trex, "shock", frame=f)
            _apply_trex_blink(trex, f, allow_blink=True)
            _key_pose(trex["root"], f, loc=(-0.20, 0.10, 0.0), rot_deg=(0, 0, 62.0))
            _key_pose(trex["jaw"], f, rot_deg=(30.0, 0, 0))
            _apply_trex_tail_wave(trex, f, t_s, amp=10.0, freq=5.5)

            if f < 386:
                ou = _smootherstep((f - 355) / 30.0)
                az = _lerp(-40.0, 36.0, ou)
                cpos = _orbit_pos((sx_pos, sy_pos, 0.0), _lerp(1.90, 1.58, ou), az, _lerp(0.76, 0.56, ou))
                _key_camera(cam, focus, f, cpos, (sx_pos - 0.05, sy_pos, 0.38), lens_mm=_lerp(36.0, 44.0, ou), fstop=3.2, roll_deg=-3.5 * math.sin(ou * math.pi))
            else:
                cu = _smootherstep((f - 386) / 21.0)
                cpos = _lerp3((sx_pos + 0.12, sy_pos - 1.20, 0.56), (sx_pos - 0.05, sy_pos - 0.96, 0.54), cu)
                _key_camera(cam, focus, f, cpos, (sx_pos - 0.08, sy_pos - 0.10, 0.48), lens_mm=_lerp(46.0, 54.0, cu), fstop=3.0, roll_deg=3.0 * cu)
        else:
            if f == 408:
                for st in stud_pool[16:28]:
                    _set_vis_recursive(st, True, frame=f)

            cu = (f - 408) / 47.0
            zu = _smootherstep(cu)
            sx_pos = _lerp(0.74, -1.32, zu)
            sy_slalom = -0.48 + 0.18 * math.sin(zu * math.pi * 2.5)
            carve_lean = 14.0 * math.cos(zu * math.pi * 2.5)

            if 413 <= f <= 429:
                ku = (f - 413) / 16.0
                flip_z = 0.28 * math.sin(ku * math.pi)
                board_roll = 360.0 * _smootherstep(ku)
                r_jump = 0.34 * math.sin(ku * math.pi)
                w_flap = -35.0 * math.sin(ku * math.pi)
            else:
                flip_z, board_roll, r_jump, w_flap = 0.0, 0.0, 0.0, -14.0

            _key_pose(skate["root"], f, loc=(sx_pos, sy_slalom, flip_z), rot_deg=(0.0, board_roll, -90.0 + carve_lean * 0.6))
            for part in skate["parts"]:
                aloc = tuple(part["assembled_loc"])
                arot = tuple(math.degrees(a) for a in part["assembled_rot"])
                if "Wheel" in part.name:
                    arot = (zu * 1620.0, arot[1], arot[2])
                _key_pose(part, f, loc=aloc, rot_deg=arot)

            _key_pose(blue["root"], f, loc=(sx_pos, sy_slalom, 0.118 + r_jump), rot_deg=(carve_lean, 0, -82.0))
            _key_pose(blue["wing_l"], f, rot_deg=(w_flap, 0, -14.0))
            _key_pose(blue["wing_r"], f, rot_deg=(w_flap, 0, 14.0))
            _key_pose(apple, f, loc=(sx_pos - 0.22, sy_slalom - 0.05, 0.36 + r_jump), rot_deg=(0, 0, 0))

            # Rexy Eye-Pop (434..448 -> ZERO overlap!) + Furious 2-Joint Sprint!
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
                _key_pose(trex["eye_pop_l"], f, loc=(0.135, -0.11 - 0.24 * pop_ext, 0.178))
                _key_pose(trex["eye_pop_r"], f, loc=(-0.135, -0.11 - 0.24 * pop_ext, 0.178))
                set_trex_expression(trex, "none", frame=f)
            else:
                set_trex_expression(trex, "angry", frame=f)

            _set_vis_recursive(mark_e, f >= 442, frame=f)
            if f >= 442:
                _key_pose(mark_e, f, loc=(tx, 0.18, 1.42 + 0.06 * math.sin(t_s * 14.0)), rot_deg=(0, 0, 0))
            for idx_s, st in enumerate(stud_pool[16:28]):
                su_p = (cu * 2.8 + idx_s * 0.17) % 1.0
                ang = idx_s * 0.55 + t_s * 2.5
                _key_pose(st, f, loc=(tx + 0.26 * su_p * math.cos(ang), 0.18 + 0.22 * su_p * math.sin(ang), 1.28 + 0.45 * su_p), rot_deg=(su_p * 340, 0, idx_s * 45))

            if f < 434:
                ku_c = _smootherstep((f - 408) / 25.0)
                cpos = _lerp3((0.68, -1.92, 0.42), (-0.42, -2.02, 0.50), ku_c)
                tgt = (sx_pos, sy_slalom, 0.40 + flip_z * 0.65)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=34.0, fstop=3.2, roll_deg=-5.0 * math.sin(ku_c * math.pi))
            else:
                ru_c = _smootherstep((f - 434) / 21.0)
                cpos = _lerp3((-0.18, -2.18, 0.92), (-0.46, -2.32, 0.86), ru_c)
                tgt = _lerp3((tx - 0.08, 0.08, 0.88), (tx - 0.12, 0.02, 0.82), ru_c)
                _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 36.0, ru_c), fstop=3.4, roll_deg=4.0 * math.sin(ru_c * math.pi))

    _set_vis_recursive(trex["eye_pop_l"], False, frame=456)
    _set_vis_recursive(trex["eye_pop_r"], False, frame=456)
    _set_vis_recursive(mark_e, False, frame=456)
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, False, frame=456)

    _set_v4_jurassic_sky(light_rig, "daylight", frame=455)
    _key_fx_light(fx_light, 455, (0.0, 0.0, 2.5), 0.0)

    # =========================================================================
    # ACT 5 (456..636 = 19.00-26.50s):
    # CUT 15 (Meteor Sky) -> CUT 16 (Rexy Panic) -> CUT 17 (Blue + Frog Panic)
    # -> CUT 18 (Impact BOOM) -> CUT 19 (Meteor Opens) -> CUT 20 (LEGO Ranger Minifig COD Orbit)
    # -> CUT 21 (Suit-Up Arc) -> CUT 22 (Claws Grip & Lift Glossy Apple!)
    # =========================================================================
    _set_vis_recursive(meteor["root"], True, frame=456)
    _key_pose(meteor["shell_l"], 456, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    _key_pose(meteor["shell_r"], 456, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    set_trex_expression(trex, "doom", frame=456)

    for f in range(456, 516):
        u = (f - 456) / 59.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)

        if 462 <= f <= 466:
            _set_v4_jurassic_sky(light_rig, "soft_spark", frame=f)
        else:
            _set_v4_jurassic_sky(light_rig, "meteor_dusk", frame=f)

        m_pos = _lerp3((2.1, 3.0, 5.8), (0.58, -0.06, 1.25), u ** 1.2)
        _key_pose(meteor["root"], f, loc=m_pos, rot_deg=(28.0 + u * 60.0, -24.0, u * 260.0), scale=(1.35, 1.35, 1.35))
        _key_fx_light(fx_light, f, (m_pos[0], m_pos[1] - 0.3, m_pos[2] - 0.2), 380.0 + 90.0 * math.sin(t_s * 20.0), (1.0, 0.56, 0.24))
        for fi, fst in enumerate(meteor["fire_studs"]):
            fsc = 1.0 + 0.32 * math.sin(t_s * 24.0 + fi)
            _key_pose(fst, f, scale=(1.0, 1.0, fsc))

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
        _key_pose(blue["root"], f, loc=(0.42, -0.10, 0.118), rot_deg=(-12.0, shiver, -15.0))
        _key_pose(blue["head"], f, rot_deg=(-40.0, 0, 0))
        _key_pose(blue["beak"], f, rot_deg=(28.0, 0, 0))
        _key_pose(apple, f, loc=(0.30, -0.32, 0.34), rot_deg=(0, 0, 0))
        _key_pose(frog["root"], f, loc=(0.86, 0.24, 0.02), rot_deg=(-38.0, shiver, -25.0))

        if f < 482:
            su = _smootherstep((f - 456) / 25.0)
            _key_camera(cam, focus, f, _lerp3((-0.30, -2.85, 0.42), (0.05, -2.45, 0.56), su), m_pos, lens_mm=_lerp(36.0, 48.0, su), fstop=4.0, roll_deg=_lerp(-5.0, 4.0, su))
        elif f < 498:
            su = _smootherstep((f - 482) / 15.0)
            _key_camera(cam, focus, f, _lerp3((-0.10, -2.05, 0.78), (-0.18, -1.72, 0.74), su), (-0.34, -0.05, 0.98), lens_mm=_lerp(42.0, 50.0, su), fstop=3.2, roll_deg=5.0)
        else:
            su = _smootherstep((f - 498) / 17.0)
            _key_camera(cam, focus, f, _lerp3((0.68, -2.08, 0.62), (0.60, -1.80, 0.54), su), (0.56, 0.0, 0.42), lens_mm=_lerp(40.0, 46.0, su), fstop=3.2, roll_deg=-5.0)

    # --- 5B: Impact BOOM (516..542) -> Meteor Opens (542..566) -> LEGO Ranger Minifig COD Orbit (566..592) ---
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

            _key_pose(meteor["root"], f, loc=(0.58, -0.10, 0.08), rot_deg=(0, 0, 0), scale=(1.0, 1.0, 1.0))
            _set_vis_recursive(meteor["fire_root"], f < 534, frame=f)

            if f < 534:
                _set_v4_jurassic_sky(light_rig, "meteor_dusk", frame=f)
                _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 520.0 * (1.0 - (f - 516) / 18.0), (1.0, 0.62, 0.28))
                _key_pose(meteor["shell_l"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
                _key_pose(meteor["shell_r"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
                _set_vis_recursive(ranger["root"], False, frame=f)
                _set_vis_recursive(cod_box, False, frame=f)
                set_trex_expression(trex, "shock", frame=f)
            else:
                _set_v4_jurassic_sky(light_rig, "daylight", frame=f)
                _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 0.0)
                ou = _ease_out_back(min(1.0, (f - 534) / 18.0), overshoot=1.0)
                _key_pose(meteor["shell_l"], f, loc=(0.38 * ou, 0.16 * ou, 0), rot_deg=(0, 62.0 * ou, 22.0 * ou))
                _key_pose(meteor["shell_r"], f, loc=(-0.38 * ou, 0.16 * ou, 0), rot_deg=(0, -62.0 * ou, -22.0 * ou))
                _set_vis_recursive(ranger["root"], True, frame=f)
                _set_vis_recursive(cod_box, True, frame=f)
                nu = _smootherstep(min(1.0, (f - 538) / 26.0))
                nx, ny = _lerp(0.58, 0.48, nu), _lerp(-0.10, -0.36, nu)
                _key_pose(ranger["root"], f, loc=(nx, ny, 0.03 * abs(math.sin(nu * math.pi * 3.0))), rot_deg=(0, 0, -16.0))
                _key_pose(ranger["arm_l"], f, rot_deg=(-70.0, 0, 0))
                _key_pose(ranger["arm_r"], f, rot_deg=(-70.0, 0, 0))
                _key_pose(cod_box, f, loc=(nx - 0.12, ny - 0.25, 0.26), rot_deg=(0, 0, -16.0))
                set_trex_expression(trex, "confused", frame=f)

            cu = min(1.0, (f - 516) / 24.0)
            _key_pose(blue["root"], f, loc=(_lerp(0.45, 1.55, cu), _lerp(-0.10, 0.55, cu), 0.12 + 0.92 * math.sin(cu * math.pi)), rot_deg=(cu * 360, cu * 180, 0))
            _key_pose(skate["root"], f, loc=(_lerp(0.45, 1.75, cu), _lerp(-0.10, 0.25, cu), 0.02 + 0.65 * math.sin(cu * math.pi)), rot_deg=(cu * 240, 0, -45))
            au = min(1.0, (f - 516) / 26.0)
            _key_pose(apple, f, loc=(_lerp(0.32, -0.18, au), _lerp(-0.30, -0.86, au), 0.46 * math.sin(au * math.pi)), rot_deg=(0, 0, au * 200))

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

            if f < 542:
                su = _smootherstep((f - 516) / 25.0)
                cpos = _lerp3((0.35 + shx, -2.85, 0.85 + shz), (0.32 + shx, -3.55, 1.05 + shz), su)
                _key_camera(cam, focus, f, cpos, (0.34, -0.12, 0.54), lens_mm=_lerp(38.0, 32.0, su), fstop=3.8)
            else:
                su = _smootherstep((f - 542) / 23.0)
                cpos = _lerp3((0.32, -3.30, 0.96), (0.36, -2.25, 0.74), su)
                _key_camera(cam, focus, f, cpos, (0.42, -0.18, 0.50), lens_mm=_lerp(34.0, 44.0, su), fstop=3.4)
        else:
            if f == 566:
                for st in stud_pool[28:56]:
                    _set_vis_recursive(st, False, frame=f)
            u = (f - 566) / 25.0
            nu = _smootherstep(min(1.0, u / 0.55))
            nx, ny = _lerp(0.48, 0.42, nu), _lerp(-0.36, -0.58, nu)
            wlk = math.sin(nu * math.pi * 2.0) if nu < 1.0 else 0.0
            _key_pose(ranger["root"], f, loc=(nx, ny, 0.028 * abs(wlk)), rot_deg=(0, 0, _lerp(-16.0, -24.0, nu)))
            _key_pose(ranger["leg_l"], f, rot_deg=(-22.0 * wlk, 0, 0))
            _key_pose(ranger["leg_r"], f, rot_deg=(22.0 * wlk, 0, 0))
            _key_pose(ranger["head"], f, rot_deg=(4.0 * math.sin(t_s * 9.0), 8.0 * math.sin(t_s * 6.0), 0))
            _key_pose(ranger["arm_r"], f, rot_deg=(-70.0, 0, 0))
            _key_pose(ranger["arm_l"], f, rot_deg=(-138.0, 18.0 * math.sin(t_s * 16.0), 0))
            _key_pose(cod_box, f, loc=(nx - 0.16, ny - 0.25, 0.25 + 0.022 * math.sin(t_s * 9.0)), rot_deg=(0, 0, -24.0))

            _key_pose(trex["head"], f, rot_deg=(6.0, 14.0 * math.sin(t_s * 4.0), 0))
            _apply_trex_tail_wave(trex, f, t_s, amp=9.0, freq=5.0)

            az = _lerp(-22.0, 24.0, _smootherstep(u))
            cpos = _orbit_pos((nx - 0.08, ny, 0.0), _lerp(2.00, 1.72, _smootherstep(u)), az, _lerp(0.64, 0.54, _smootherstep(u)))
            _key_camera(cam, focus, f, cpos, (nx - 0.10, ny - 0.08, 0.40), lens_mm=44.0, fstop=3.2)

    _set_vis_recursive(meteor["root"], False, frame=592)
    _set_vis_recursive(cod_box, False, frame=592)

    # --- 5C: CUT 21 (Suit-Up Arc: 592..614) -> CUT 22 (Claws Grip & Lift Glossy LEGO Apple: 614..636) ---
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

        cheer = abs(math.sin(t_s * 10.0))
        _key_pose(ranger["root"], f, loc=(0.74, -0.20, 0.09 * cheer), rot_deg=(0, 0, 22.0))
        _key_pose(ranger["leg_l"], f, rot_deg=(0, 0, 0))
        _key_pose(ranger["leg_r"], f, rot_deg=(0, 0, 0))
        _key_pose(ranger["arm_l"], f, rot_deg=(-148.0, 16.0 * cheer, 0))
        _key_pose(ranger["arm_r"], f, rot_deg=(-148.0, -16.0 * cheer, 0))

        if f < 614:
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
                _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.082), rot_deg=(0, 0, lu * 120))
                _key_pose(trex["head"], f, rot_deg=(-6.0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(28.0, 0, 0))

            su_b = _smootherstep(gu)
            cpos = _lerp3((0.18, -3.15, 0.74), (-0.06, -2.96, 1.06), su_b)
            _key_camera(cam, focus, f, cpos, (-0.04, -0.30, 0.84), lens_mm=_lerp(36.0, 40.0, su_b), fstop=3.4)

    # =========================================================================
    # ACT 6 (636..756 = 26.50-31.50s):
    # CUT 23 (Giant Molded BUKIT-SAURUS Rises carrying entire JURASSIC PARK Gate!)
    # -> CUT 24 (Close-Up Giant Yawn & Inhale) -> CUT 25 (Explosive Pullback MEGA SNEEZE Slow-Mo Finale!)
    # =========================================================================
    set_trex_expression(trex, "shock", frame=636)
    for leg in bs["legs"]:
        _set_vis_recursive(leg, True, frame=636)

    for f in range(636, 676):
        u = (f - 636) / 39.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)
        lift_u = _smootherstep(min(1.0, u / 0.88))
        rumble = 0.065 * (1.0 - lift_u * 0.7) * math.sin(t_s * 42.0)

        _key_pose(plateau, f, loc=(rumble, 0.0, 1.85 * lift_u), rot_deg=(2.2 * math.sin(u * math.pi * 3.0) * (1.0 - lift_u), 0, 0))
        for leg in bs["legs"]:
            _key_pose(leg, f, rot_deg=(0.0, 0.0, 0.0))

        _key_pose(bs["neck"], f, loc=_lerp3((1.10, -0.70, -0.95), (1.30, -1.25, -0.58), lift_u), rot_deg=(0, 0, _lerp(12.0, -16.0, lift_u)))
        _key_pose(bs["head"], f, rot_deg=(0.0, -4.0 * lift_u, _lerp(-55.0, -82.0, lift_u)), scale=(1.22, 1.22, 1.22))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 14.0 * math.sin(lift_u * math.pi), 0.0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, 22.0 * math.sin(u * math.pi * 2.5)))

        wob = 10.0 * math.sin(t_s * 16.0)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.05 * abs(math.sin(t_s * 14.0))), rot_deg=(0, wob, -8.0))
        _key_pose(trex["jaw"], f, rot_deg=(34.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=16.0, freq=12.0)
        _key_pose(ranger["root"], f, loc=(0.74, -0.20, 0.05 * abs(math.cos(t_s * 14.0))), rot_deg=(0, -wob, 12.0))

        bpy.context.view_layer.update()
        grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
        grip_loc = plateau.matrix_world.inverted() @ grip_w
        _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.082), rot_deg=(0, 0, 0))

        su = _smootherstep(u)
        cpos = _lerp3((-0.06, -2.96, 1.06), (1.15, -10.80, 2.75), su)
        tgt = _lerp3((-0.04, -0.30, 0.84), (0.20, -0.25, 0.95), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 25.5, su), fstop=4.8, roll_deg=2.2 * math.sin(u * math.pi * 3.0) * (1.0 - su))

    for f in range(676, 710):
        u = (f - 676) / 33.0
        t_s = f / float(FPS)
        _apply_trex_blink(trex, f, allow_blink=False)

        inh = _smootherstep(u) + 0.16 * math.sin(u * math.pi * 3.0)
        _key_pose(plateau, f, loc=(0, 0, 1.85 + 0.16 * inh), rot_deg=(-4.5 * inh, 0, 0))
        _key_pose(bs["head"], f, rot_deg=(0.0, -24.0 * inh, -82.0), scale=(1.22 * (1.0 + 0.07 * inh), 1.22 * (1.0 + 0.07 * inh), 1.22 * (1.0 + 0.05 * inh)))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 38.0 * inh, 0.0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, -14.0 * inh))
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0))
        _key_pose(ranger["root"], f, loc=(0.74, -0.20, 0.0), rot_deg=(0, 0, 12.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=12.0, freq=8.0)

        su = _smootherstep(u)
        cpos = _lerp3((3.45, -7.85, 2.02), (3.25, -6.95, 2.15), su)
        tgt = _lerp3((2.00, -2.65, 1.72), (2.05, -2.65, 1.82), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(34.0, 40.0, su), fstop=3.6, roll_deg=3.2 * su)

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
        _key_pose(bs["head"], f, rot_deg=(0.0, _lerp(-24.0, 22.0, min(1.0, u * 5.0)), -82.0), scale=(1.22, 1.22, 1.22))
        _key_pose(bs["jaw"], f, rot_deg=(0.0, 44.0, 0.0))

        _key_pose(trex["root"], f, loc=_lerp3((-0.15, -0.10, 0.0), (0.35, -4.35, 0.92), bu), rot_deg=(bu * 255, bu * 130, -14.0 + bu * 42))
        _key_pose(trex["jaw"], f, rot_deg=(36.0, 0, 0))
        _key_pose(ranger["root"], f, loc=_lerp3((0.74, -0.20, 0.0), (-0.42, -4.30, 1.18), bu), rot_deg=(bu * 320, -bu * 210, bu * 150))
        _key_pose(blue["root"], f, loc=_lerp3((1.35, 0.35, 0.10), (1.12, -4.40, 1.28), bu), rot_deg=(-bu * 380, bu * 240, 0))
        _key_pose(apple, f, loc=_lerp3((-0.18, -1.25, 1.05), (0.86, -4.65, 0.72), bu), rot_deg=(bu * 290, bu * 160, 0))

        for idx_sn, st in enumerate(stud_pool[56:84]):
            vx, vy, vz, vr = sneeze_vecs[idx_sn]
            _key_pose(st, f, loc=(1.45 + vx * bu, -1.65 + vy * bu, -0.10 + vz * bu), rot_deg=(vr * bu, vr * 0.6 * bu, 0))

        shk = 0.09 * math.exp(-u * 9.0) * math.sin(t_s * 60.0)
        cpos = _lerp3((1.05 + shk, -8.65, 2.45 + shk), (1.05, -9.25, 2.60), _smootherstep(u))
        _key_camera(cam, focus, f, cpos, (0.30, -0.70, 1.35), lens_mm=27.0, fstop=4.6, roll_deg=-3.5 * _smootherstep(min(1.0, u * 2.5)))

    _force_visibility_and_camera_constant(scene)

    scene.frame_set(0)
    save_blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(save_blend_path))
    return {"blend_path": str(save_blend_path), "total_frames": total_frames, "unique_meshes": len(bpy.data.meshes)}


def render_stage2_v4_16shot_grid(blend_path: Path, out_grid: Path) -> Path:
    """Render 16 key beats across all 25 V4 Jurassic Park cuts WITH frustum culling into a 4x4 QA grid."""
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=16)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.06
    scene.render.resolution_x = 405
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    cam = scene.camera
    cull_cands = collect_cullable_environment_objects()

    QA_DIR.mkdir(parents=True, exist_ok=True)
    picks = [
        (10, "C1: JP Gate Crane-Down"),
        (60, "C2: Rexy Hero Roar"),
        (140, "C4: Low 2-Joint Stomp"),
        (185, "C5: OTS Molded Apple"),
        (218, "C6: Crash-Zoom 2-Studs"),
        (344, "C10: Smug Raptor Blue"),
        (372, "C11: Orbit Snap-Build"),
        (398, "C12: Blue Shades CU"),
        (421, "C13: Raptor Kickflip!"),
        (441, "C14: Rexy Eye-Pop!"),
        (472, "C15: Soft Dusk Meteor"),
        (580, "C20: Ranger Minifig COD"),
        (628, "C22: Claws Lift Apple"),
        (672, "C23: BUKIT-SAURUS"),
        (698, "C24: Bukit Yawn Inhale"),
        (742, "C25: Sneeze Slow-Mo!"),
    ]

    tile_specs = []
    cull_ratios = []
    for idx, (kf, label) in enumerate(picks):
        scene.frame_set(kf)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_ratios.append(st["cull_ratio"])
        tile_p = QA_DIR / f"v4_tile_{idx:02d}.png"
        scene.render.filepath = str(tile_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V4 QA] {label} (f={kf}, culled={st['cull_ratio']*100:.0f}%) in {time.time()-t0:.2f}s", flush=True)
        tile_specs.append({"path": str(tile_p), "label": f"{label} ({st['cull_ratio']*100:.0f}%)"})

    manifest_p = QA_DIR / "v4_stage2_manifest.json"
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
    print(f"[V4 QA GRID DONE] avg_frustum_culled={avg_cull*100:.1f}% -> {out_grid}", flush=True)
    return out_grid


if __name__ == "__main__":
    tl_p = DATA_DIR / "timeline_v4.json"
    bl_p = SCENES_DIR / "master_lego_dino_v4.blend"
    meta = animate_v4_jurassic_movie(tl_p, bl_p)
    print("V4 BLEND BUILT:", meta, flush=True)
    render_stage2_v4_16shot_grid(bl_p, QA_DIR / "stage2_v4_16shots_grid.jpg")
