"""V2 LEGO Batman Movie-Grade Smooth 24fps Animation Choreography (16 Dynamic Camera Shots + Lip-Sync)."""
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
from src.lego_bricks import clear_mesh_cache, grid_to_world
from src.lego_characters import _set_vis_recursive, build_all_characters_and_props, set_trex_expression
from src.lego_materials import clear_material_cache
from src.lego_world import build_world
from src.scene_setup import configure_cycles_optix, point_camera_at, set_sky_mood, setup_lighting_and_sky


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


def _smootherstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _ease_out_back(t: float, overshoot: float = 1.70158) -> float:
    """Elastic overshoot curve for lively LEGO Batman snap & settle motion!"""
    t = max(0.0, min(1.0, t))
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + overshoot * ((t - 1.0) ** 2)


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def _orbit_pos(center: tuple[float, float, float], radius: float, az_deg: float, height: float) -> tuple[float, float, float]:
    """Compute smooth orbital camera coordinates around `center` (az=0 is due South -Y)."""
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
    fstop: float = 3.5,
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


def _key_fx_light(fx_light: bpy.types.Object, frame: int, loc: tuple[float, float, float], energy: float, color=(1.0, 0.45, 0.12)) -> None:
    fx_light.location = Vector(loc)
    fx_light.keyframe_insert(data_path="location", frame=frame)
    fx_light.data.energy = energy
    fx_light.data.color = color
    fx_light.data.keyframe_insert(data_path="energy", frame=frame)
    fx_light.data.keyframe_insert(data_path="color", frame=frame)


def _mouth_open(shot: dict, frame: int) -> float:
    """Return 0..1 smooth lip-sync amplitude for the active shot's VO at `frame`."""
    vo_start_f = shot["start_frame"] + int(round(shot["vo_offset_s"] * FPS))
    idx = frame - vo_start_f
    env = shot.get("mouth_env", [])
    if 0 <= idx < len(env):
        # 3-tap smooth average so jaw moves fluidly without jitter
        vals = [env[max(0, min(len(env) - 1, idx + d))] for d in (-1, 0, 1)]
        return sum(vals) / 3.0
    return 0.0


def _apply_trex_tail_wave(trex: dict, frame: int, t_s: float, amp: float = 11.0, freq: float = 5.5, pitch_bias: float = 0.0) -> None:
    """Fluid 5-segment phase-delayed overlapping tail motion!"""
    for ti, tseg in enumerate(trex["tail_segs"]):
        phase = t_s * freq - ti * 0.68
        yaw = (amp + ti * 3.2) * math.sin(phase)
        pitch = pitch_bias + 3.5 * math.cos(phase * 0.85)
        _key_pose(tseg, frame, rot_deg=(pitch, 0.0, yaw))


def _apply_trex_walk_2joint(trex: dict, frame: int, phase_rad: float, stride: float = 28.0) -> tuple[float, float]:
    """Articulated 2-joint hip + knee dinosaur stride with natural knee bend & body bounce."""
    s_l = math.sin(phase_rad)
    s_r = math.sin(phase_rad + math.pi)
    c_l = max(0.0, math.cos(phase_rad))
    c_r = max(0.0, math.cos(phase_rad + math.pi))

    # Hip swings forward (-X) & back (+X); knee bends (+X) when foot lifts!
    _key_pose(trex["leg_l"], frame, rot_deg=(-stride * s_l, 0.0, 0.0))
    _key_pose(trex["knee_l"], frame, rot_deg=(36.0 * c_l, 0.0, 0.0))
    _key_pose(trex["leg_r"], frame, rot_deg=(-stride * s_r, 0.0, 0.0))
    _key_pose(trex["knee_r"], frame, rot_deg=(36.0 * c_r, 0.0, 0.0))

    bounce_z = 0.045 * abs(math.sin(phase_rad))
    roll_y = 5.5 * s_l
    return bounce_z, roll_y


def _apply_trex_crouch(trex: dict, frame: int, crouch_01: float) -> float:
    """Smooth anticipation crouch using 2-joint hip & knee flexion (returns root z drop)."""
    c = max(0.0, min(1.0, crouch_01))
    _key_pose(trex["leg_l"], frame, rot_deg=(-28.0 * c, 0.0, 0.0))
    _key_pose(trex["knee_l"], frame, rot_deg=(52.0 * c, 0.0, 0.0))
    _key_pose(trex["leg_r"], frame, rot_deg=(-28.0 * c, 0.0, 0.0))
    _key_pose(trex["knee_r"], frame, rot_deg=(52.0 * c, 0.0, 0.0))
    return -0.09 * c


def _force_visibility_and_camera_constant(scene: bpy.types.Scene) -> None:
    """Keep all character motion smooth 24fps while forcing visibility, camera cuts & sky mood switches to CONSTANT."""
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
    # Keep lighting/sky mood transitions crisp on shot boundaries
    for id_blk in [scene.world.node_tree if scene.world else None, *[o.data for o in bpy.data.objects if o.type == "LIGHT"]]:
        ad = getattr(id_blk, "animation_data", None) if id_blk else None
        if ad and ad.action and ad.action_slot:
            cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


def animate_v2_smooth_movie(timeline_path: Path, save_blend_path: Path) -> dict:
    """Build the V2 LEGO Batman Smooth 24fps scene (16 kinetic camera shots, lip-sync, dynamic lights)."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    configure_cycles_optix(scene, samples=20)
    light_rig = setup_lighting_and_sky(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]
    fx_light = light_rig["fx_light"]

    world = build_world()
    cast = build_all_characters_and_props(world["plateau_parent"])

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
    rng = random.Random(2027)

    # --- 1. CONTINUOUS 24FPS FLUID AMBIENT WORLD MOTION ---
    for f in range(total_frames):
        t_s = f / float(FPS)
        for ci, cl in enumerate(world["clouds"]):
            cx, cy, cz = cloud_starts[ci]
            drift = t_s * (0.09 + 0.02 * (ci % 3)) * (1.0 if ci % 2 == 0 else -1.0)
            bob = 0.05 * math.sin(t_s * 1.15 + ci)
            _key_pose(cl, f, loc=(cx + drift, cy, cz + bob))
        for ri, rp in enumerate(world["stream_ripples"]):
            rx, ry, rz = ripple_starts[ri]
            dz = 0.012 * math.sin(t_s * 4.5 + ri * 0.9)
            _key_pose(rp, f, loc=(rx, ry, rz + dz), rot_deg=(0, 0, (t_s * 40.0 + ri * 30.0) % 360.0))
        for fi, bf in enumerate(butterflies):
            ang = t_s * 1.85 + fi * math.pi
            bx = -0.80 + fi * 1.60 + 0.34 * math.cos(ang)
            by = 0.35 + 0.26 * math.sin(ang * 1.5)
            bz = 0.62 + 0.16 * math.sin(ang * 2.4)
            flap = 48.0 * math.sin(t_s * 24.0 + fi)
            _key_pose(bf["root"], f, loc=(bx, by, bz), rot_deg=(0, 0, math.degrees(ang) + 90))
            _key_pose(bf["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(bf["wing_r"], f, rot_deg=(0, -flap, 0))

    # --- INITIAL STATE @ FRAME 0 ---
    set_sky_mood(light_rig, "daylight", frame=0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 2.5), 0.0)
    _key_pose(plateau, 0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    for leg in bs["legs"]:
        _set_vis_recursive(leg, False, frame=0)
        _key_pose(leg, 0, rot_deg=(0, 0, 0))
    _key_pose(bs["neck"], 0, loc=(1.10, -0.70, -0.95), rot_deg=(0, 0, 12))
    _key_pose(bs["head"], 0, rot_deg=(0, 0, -55))
    _key_pose(bs["jaw"], 0, rot_deg=(0, 0, 0))
    _key_pose(bs["tail"], 0, rot_deg=(0, 0, 0))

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
    # V01 (Shots 1A + 1B): Heroic Low Orbital Push-In Roar -> Whip-Pan Leaves & Birds!
    # =========================================================================
    v1 = shots["V01"]
    f0, f1 = v1["start_frame"], v1["end_frame"]
    set_trex_expression(trex, "fierce", frame=f0)
    for b in birds:
        _set_vis_recursive(b["root"], True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Anticipation crouch (0..0.18) -> explosive elastic roar stretch (0.18..1.0)!
        if u < 0.18:
            cu = _smootherstep(u / 0.18)
            dz = _apply_trex_crouch(trex, f, cu * 0.85)
            body_pitch = _lerp(6.0, 22.0, cu)
            jaw_open = _lerp(6.0, 12.0, cu)
            sq_z = _lerp(1.0, 0.93, cu)
            sq_xy = _lerp(1.0, 1.04, cu)
        else:
            ru = (u - 0.18) / 0.82
            pop = _ease_out_back(min(1.0, ru * 2.6))
            dz = _apply_trex_crouch(trex, f, max(0.0, 0.85 * (1.0 - min(1.0, ru * 3.5))))
            roar_vib = math.sin(ru * math.pi * 10.0) * math.exp(-ru * 1.2)
            body_pitch = _lerp(22.0, -5.0, min(1.0, pop)) - 2.5 * roar_vib
            jaw_open = _lerp(12.0, 38.0, min(1.0, pop)) + 5.5 * roar_vib
            sq_z = 1.0 + 0.06 * math.sin(min(1.0, ru * 2.2) * math.pi)
            sq_xy = 1.0 / math.sqrt(sq_z)

        _key_pose(trex["root"], f, loc=(-0.22, -0.10, dz), rot_deg=(0, 0, -16.0), scale=(sq_xy, sq_xy, sq_z))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(body_pitch, 3.0 * math.sin(t_s * 6.0), 0))
        _key_pose(trex["neck"], f, rot_deg=(-4.0 + body_pitch * 0.25, 0, 4.0 * math.sin(t_s * 8.0)))
        _key_pose(trex["head"], f, rot_deg=(-4.0, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(jaw_open, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-18.0 + 16.0 * math.sin(t_s * 14.0), 0, 14.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-18.0 - 16.0 * math.sin(t_s * 14.0), 0, -14.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=13.0, freq=6.5)

        # Leaves tumble smoothly & birds launch smoothly from branch!
        for li, lf in enumerate(world["falling_leaves"]):
            lx, ly, lz = leaf_starts[li]
            drop_u = max(0.0, (u - 0.22 - (li % 4) * 0.05) / 0.68)
            if drop_u > 0.0:
                td = min(1.0, drop_u)
                nz = max(0.04, lz * (1.0 - _ease_in_out_cubic(td)))
                sway = 0.28 * math.sin(td * 11.0 + li)
                _key_pose(lf, f, loc=(lx + sway, ly + 0.14 * td, nz), rot_deg=(td * 360.0, td * 210.0, li * 36.0))
            else:
                _key_pose(lf, f, loc=(lx, ly, lz), rot_deg=(0, 0, li * 36.0))

        for bi, b in enumerate(birds):
            bu = max(0.0, (u - 0.24 - bi * 0.05) / 0.72)
            es = _smootherstep(min(1.0, bu))
            bx = perch_x + bi * 0.16 + es * (2.5 + bi * 0.5)
            by = perch_y + es * 0.85
            bz = perch_z + es * (1.45 + bi * 0.28) + 0.10 * math.sin(bu * 18.0)
            flap = 55.0 * math.sin(t_s * 34.0 + bi * 1.5)
            _key_pose(b["root"], f, loc=(bx, by, bz), rot_deg=(-20.0 * es, 0, -68.0))
            _key_pose(b["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(b["wing_r"], f, rot_deg=(0, -flap, 0))

        # SHOT 1A (0..64%): Smooth Heroic Low-Angle Orbital Push-In!
        # SHOT 1B (64..100%): Kinetic Whip-Pan / Tilt to fleeing LEGO birds & hero T-Rex silhouette!
        if u < 0.64:
            su = _smootherstep(u / 0.64)
            az = _lerp(24.0, -18.0, su)
            rad = _lerp(2.75, 2.15, su)
            cpos = _orbit_pos((-0.20, -0.10, 0.0), rad, az, _lerp(0.62, 0.96, su))
            _key_camera(cam, focus, f, cpos, (-0.18, -0.10, 0.90), lens_mm=_lerp(34.0, 44.0, su), fstop=3.2, roll_deg=-3.5 * math.sin(su * math.pi))
        else:
            wu = _smootherstep((u - 0.64) / 0.36)
            cpos = _lerp3((-0.82, -2.05, 0.96), (-0.45, -2.95, 1.05), wu)
            tgt = _lerp3((-0.18, -0.10, 0.90), (0.35, 0.40, 1.48), wu)
            _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(44.0, 32.0, wu), fstop=3.8, roll_deg=4.0 * math.sin(wu * math.pi))

    for b in birds:
        _set_vis_recursive(b["root"], False, frame=f1)

    # =========================================================================
    # V02 (Shot 2A): Smooth 2-Joint Stomp Walk Tracking Dolly toward Glossy Red Apple!
    # =========================================================================
    v2 = shots["V02"]
    f0, f1 = v2["start_frame"], v2["end_frame"]
    for st in stud_pool[:8]:
        _set_vis_recursive(st, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        su = _smootherstep(min(1.0, u / 0.78))
        tx = _lerp(-0.92, -0.06, su)

        if u < 0.78:
            bz, ry = _apply_trex_walk_2joint(trex, f, su * math.pi * 4.0, stride=28.0)
            body_p = 10.0 + 4.0 * math.sin(su * math.pi * 4.0)
            arm_p = 16.0
        else:
            # Smoothly leans forward reaching toward shiny apple!
            lu = _smootherstep((u - 0.78) / 0.22)
            bz = _apply_trex_crouch(trex, f, lu * 0.45)
            ry = 0.0
            body_p = _lerp(10.0, 30.0, lu)
            arm_p = _lerp(16.0, 42.0, lu)

        _key_pose(trex["root"], f, loc=(tx, -0.08, max(0.0, bz)), rot_deg=(0, 0, 82.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H + min(0.0, bz)), rot_deg=(body_p, ry, 0))
        _key_pose(trex["neck"], f, rot_deg=(6.0, -ry * 0.4, 0))
        _key_pose(trex["head"], f, rot_deg=(12.0, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(8.0 + 6.0 * math.sin(t_s * 5.0), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(arm_p, 0, 8.0))
        _key_pose(trex["arm_r"], f, rot_deg=(arm_p, 0, -8.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=11.0, freq=6.0)

        # Dust studs puff smoothly around stomping feet
        for si in range(8):
            ang = si * (2.0 * math.pi / 8.0)
            hop = abs(math.sin(u * math.pi * 5.0 + si * 0.5)) * (1.0 - max(0.0, (u - 0.75) * 4.0))
            _key_pose(stud_pool[si], f, loc=(tx + 0.24 * math.cos(ang), -0.08 + 0.22 * math.sin(ang), 0.02 + 0.16 * hop), rot_deg=(f * 14, f * 10, si * 40))

        # Dynamic smooth low tracking dolly that arcs cleanly to show T-Rex AND Apple together!
        cam_p = _lerp3((-0.45, -2.85, 0.78), (0.28, -2.75, 0.92), _smootherstep(u))
        tgt_p = _lerp3((tx + 0.25, -0.08, 0.65), (0.24, -0.08, 0.54), _smootherstep(u))
        _key_camera(cam, focus, f, cam_p, tgt_p, lens_mm=_lerp(36.0, 42.0, u), fstop=3.4)

    for st in stud_pool[:8]:
        _set_vis_recursive(st, False, frame=f1)

    # =========================================================================
    # V03 (Shot 3): Comedic Crash-Zoom & Dutch Orbit on Tiny 2-Stud Arms + Lip-Sync!
    # =========================================================================
    v3 = shots["V03"]
    f0, f1 = v3["start_frame"], v3["end_frame"]
    set_trex_expression(trex, "confused", frame=f0)
    _set_vis_recursive(mark_q, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        m_o = _mouth_open(v3, f)

        # Elastic frantic hopping with 2-joint knee squash-and-stretch!
        hop_ph = u * math.pi * 4.0
        hop_raw = math.sin(hop_ph)
        air_z = max(0.0, hop_raw) * 0.16
        crouch = max(0.0, -hop_raw) * 0.65
        _apply_trex_crouch(trex, f, crouch)
        sq_z = 1.0 + 0.08 * max(0.0, hop_raw) - 0.07 * crouch
        sq_xy = 1.0 / math.sqrt(sq_z)
        flail = math.sin(t_s * 26.0)

        _key_pose(trex["root"], f, loc=(-0.06, -0.08, air_z), rot_deg=(0, 0, 76.0), scale=(sq_xy, sq_xy, sq_z))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(30.0 + 6.0 * max(0.0, hop_raw), 4.0 * flail, 0))
        _key_pose(trex["neck"], f, rot_deg=(12.0, 0, 10.0 * math.sin(t_s * 9.0)))
        _key_pose(trex["head"], f, rot_deg=(6.0 + 5.0 * m_o, 14.0 * math.sin(t_s * 7.0), -18.0 * _smootherstep(min(1.0, u * 2.5))))
        _key_pose(trex["jaw"], f, rot_deg=(8.0 + 30.0 * m_o, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(46.0 + 26.0 * flail, 0, 16.0))
        _key_pose(trex["arm_r"], f, rot_deg=(46.0 - 26.0 * flail, 0, -16.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=16.0, freq=9.0)

        # Elastic pop-in "?" brick sign spinning smoothly above head!
        q_sc = _ease_out_back(min(1.0, u * 3.5))
        _key_pose(mark_q, f, loc=(-0.04, -0.08, 1.24 + 0.07 * math.sin(t_s * 8.0)), rot_deg=(0, 0, u * 280.0), scale=(q_sc, q_sc, q_sc))

        # Crash-Zoom + Playful Dutch-Angle Orbit right onto the tiny 2-stud arms & glossy apple!
        zu = _ease_out_back(min(1.0, u * 2.2), overshoot=0.6)
        cam_p = _lerp3((0.28, -2.75, 0.92), (0.20, -2.20, 0.78), min(1.0, u * 1.4))
        _key_camera(cam, focus, f, cam_p, (0.22, -0.08, 0.62), lens_mm=_lerp(40.0, 50.0, min(1.0, zu)), fstop=3.2, roll_deg=-6.5 * math.sin(u * math.pi))

    _set_vis_recursive(mark_q, False, frame=f1)

    # =========================================================================
    # V04 (Shots 4A + 4B): Roar + Loose Tooth Bounce -> Worm's-Eye Smug Ayam Heist!
    # =========================================================================
    v4 = shots["V04"]
    f0, f1 = v4["start_frame"], v4["end_frame"]
    _set_vis_recursive(chicken["root"], True, frame=f0)
    tooth_orig_loc = tuple(trex["loose_tooth"].location)
    tooth_orig_rot = tuple(math.degrees(a) for a in trex["loose_tooth"].rotation_euler)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Chicken strolls smoothly, hops onto pedestal with squash-stretch, grabs apple & poses smugly!
        if u < 0.34:
            cu = _smootherstep(u / 0.34)
            cx = _lerp(1.32, 0.86, cu)
            wad = math.sin(cu * math.pi * 6.0)
            _key_pose(chicken["root"], f, loc=(cx, -0.08, 0.03 * abs(wad)), rot_deg=(0, 8.0 * wad, -85.0))
            _key_pose(chicken["leg_l"], f, rot_deg=(24.0 * wad, 0, 0))
            _key_pose(chicken["leg_r"], f, rot_deg=(-24.0 * wad, 0, 0))
            _key_pose(chicken["eyebrow_smug"], f, rot_deg=(0, 0, 0))
            _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        elif u < 0.62:
            cu = (u - 0.34) / 0.28
            cx = _lerp(0.86, ped_x + 0.14, _smootherstep(cu))
            cz = 0.22 * math.sin(cu * math.pi)
            _key_pose(chicken["root"], f, loc=(cx, -0.08, cz), rot_deg=(0, 0, -85.0))
            _key_pose(chicken["wing_l"], f, rot_deg=(0, 0, -35.0 * math.sin(cu * math.pi)))
            _key_pose(chicken["wing_r"], f, rot_deg=(0, 0, 35.0 * math.sin(cu * math.pi)))
            _key_pose(chicken["head"], f, rot_deg=(30.0 * math.sin(cu * math.pi), 0, 0))
            if cu > 0.52:
                _key_pose(apple, f, loc=(cx - 0.16, -0.08, cz + 0.24), rot_deg=(0, 0, 0))
            else:
                _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        else:
            cu = (u - 0.62) / 0.38
            yaw_c = _lerp(-85.0, -14.0, _ease_out_back(min(1.0, cu * 1.8), overshoot=1.0))
            _key_pose(chicken["root"], f, loc=(ped_x + 0.14, -0.08, 0.0), rot_deg=(0, 0, yaw_c))
            _key_pose(chicken["head"], f, rot_deg=(-5.0, 0, 0))
            _key_pose(chicken["eyebrow_smug"], f, rot_deg=(0, -20.0 * _smootherstep(min(1.0, cu * 2.5)), 0))
            _key_pose(chicken["wing_l"], f, rot_deg=(0, 0, -36.0))
            _key_pose(chicken["wing_r"], f, rot_deg=(0, 0, 36.0))
            _key_pose(apple, f, loc=(ped_x + 0.08, -0.26, 0.22), rot_deg=(0, 0, 0))

        # T-Rex roars -> loose tooth flies smoothly with 2 ground bounces clamped >= 0.03m!
        _apply_trex_crouch(trex, f, 0.12)
        _key_pose(trex["root"], f, loc=(-0.06, -0.08, 0.0), rot_deg=(0, 0, 82.0), scale=(1, 1, 1))
        if u < 0.36:
            set_trex_expression(trex, "fierce", frame=f)
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(24.0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(10.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(38.0, 0, 0))
        else:
            set_trex_expression(trex, "shock", frame=f)
            su = _ease_out_back(min(1.0, (u - 0.36) * 4.0))
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(_lerp(24.0, 10.0, min(1.0, su)), 0, 0))
            _key_pose(trex["head"], f, rot_deg=(16.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(22.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=10.0, freq=6.0)

        if u < 0.20:
            _key_pose(trex["loose_tooth"], f, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)
        else:
            tu = min(1.0, (u - 0.20) / 0.44)
            tx_l = tooth_orig_loc[0]
            ty_l = tooth_orig_loc[1] - 0.38 * tu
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

        # SHOT 4A (0..52%): Two-shot reaction catching tooth pop!
        # SHOT 4B (52..100%): Heroic Worm's-Eye Low Push-In on the smug LEGO Chicken!
        if u < 0.52:
            su = _smootherstep(u / 0.52)
            _key_camera(cam, focus, f, _lerp3((0.36, -2.55, 0.78), (0.48, -2.35, 0.70), su), (0.32, -0.08, 0.56), lens_mm=40.0, fstop=3.4)
        else:
            wu = _smootherstep((u - 0.52) / 0.48)
            cpos = _lerp3((0.72, -1.55, 0.30), (0.68, -1.25, 0.24), wu)
            _key_camera(cam, focus, f, cpos, (ped_x + 0.10, -0.14, 0.24), lens_mm=_lerp(44.0, 54.0, wu), fstop=2.8, roll_deg=4.5 * wu)

    _key_pose(trex["loose_tooth"], f1, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)

    # =========================================================================
    # V05 (Shot 5): 180° Orbital Smooth Snap-Build Skateboard + "Deal With It" Shades Drop!
    # =========================================================================
    v5 = shots["V05"]
    f0, f1 = v5["start_frame"], v5["end_frame"]
    _set_vis_recursive(skate["root"], True, frame=f0)
    part_scatters = [
        (rng.uniform(-0.65, 0.65), rng.uniform(-0.55, 0.55), rng.uniform(0.10, 0.52), rng.uniform(-180, 180))
        for _ in skate["parts"]
    ]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        sx_pos = 0.74
        _key_pose(skate["root"], f, loc=(sx_pos, -0.22, 0.0), rot_deg=(0, 0, -90.0))

        # Fluid animated snap-build: each piece arcs smoothly with elastic overshoot into place!
        for pi, part in enumerate(skate["parts"]):
            aloc = tuple(part["assembled_loc"])
            arot = tuple(math.degrees(a) for a in part["assembled_rot"])
            p_start = (pi / float(len(skate["parts"]))) * 0.42
            p_u = max(0.0, min(1.0, (u - p_start) / 0.18))
            es = _ease_out_back(p_u, overshoot=1.1)
            dx, dy, dz, drz = part_scatters[pi]
            loc_cur = (aloc[0] + dx * (1.0 - es), aloc[1] + dy * (1.0 - es), aloc[2] + dz * (1.0 - es) + 0.12 * math.sin(p_u * math.pi))
            rot_cur = (arot[0] + drz * 0.4 * (1.0 - p_u), arot[1], arot[2] + drz * (1.0 - p_u))
            _key_pose(part, f, loc=loc_cur, rot_deg=rot_cur)

        # Chicken hops down onto assembled skateboard + COOL LEGO SHADES drop smoothly onto eyes!
        hop_u = _smootherstep(min(1.0, max(0.0, (u - 0.35) / 0.25)))
        cz = _lerp(0.26, 0.115, hop_u) + 0.12 * math.sin(hop_u * math.pi)
        _key_pose(chicken["root"], f, loc=(sx_pos, -0.22, cz), rot_deg=(0, 0, _lerp(-14.0, -55.0, hop_u)))
        _key_pose(apple, f, loc=(sx_pos - 0.16, -0.34, cz + 0.22), rot_deg=(0, 0, 0))

        shades_on = u >= 0.56
        _set_vis_recursive(chicken["shades"], shades_on, frame=f)
        if shades_on:
            su_sh = _ease_out_back(min(1.0, (u - 0.56) / 0.22), overshoot=1.2)
            _key_pose(chicken["shades"], f, loc=grid_to_world(0, -1.28, _lerp(4.6, 2.0, su_sh)))

        # T-Rex watches in jaw-dropped shock in background!
        set_trex_expression(trex, "shock", frame=f)
        _key_pose(trex["root"], f, loc=(-0.18, 0.10, 0.0), rot_deg=(0, 0, 62.0))
        _key_pose(trex["jaw"], f, rot_deg=(30.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=9.0, freq=5.0)

        # Dynamic Sweeping Orbital Camera around the snap-building skateboard & cool Chicken!
        az = _lerp(-35.0, 42.0, _smootherstep(u))
        rad = _lerp(1.75, 1.35, _smootherstep(u))
        cpos = _orbit_pos((sx_pos, -0.22, 0.0), rad, az, _lerp(0.68, 0.42, _smootherstep(u)))
        _key_camera(cam, focus, f, cpos, (sx_pos - 0.08, -0.22, 0.26), lens_mm=_lerp(36.0, 48.0, _smootherstep(u)), fstop=3.0, roll_deg=-3.5 * math.sin(u * math.pi))

    # =========================================================================
    # V06 (Shot 6): Low Wheel-Level Slalom Chase Cam + Pop-Out Eyes + Furious Sprint!
    # =========================================================================
    v6 = shots["V06"]
    f0, f1 = v6["start_frame"], v6["end_frame"]
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        m_o = _mouth_open(v6, f)

        # Chicken zooms & slaloms smoothly across flower meadow on spinning skateboard!
        zu = _smootherstep(u)
        sx_pos = _lerp(0.74, -1.30, zu)
        sy_slalom = -0.28 + 0.16 * math.sin(zu * math.pi * 2.5)
        carve_lean = 14.0 * math.cos(zu * math.pi * 2.5)
        _key_pose(skate["root"], f, loc=(sx_pos, sy_slalom, 0.0), rot_deg=(0, 0, -90.0 + carve_lean * 0.6))
        for part in skate["parts"]:
            aloc = tuple(part["assembled_loc"])
            arot = tuple(math.degrees(a) for a in part["assembled_rot"])
            if "Wheel" in part.name:
                arot = (zu * 1440.0, arot[1], arot[2])
            _key_pose(part, f, loc=aloc, rot_deg=arot)
        _key_pose(chicken["root"], f, loc=(sx_pos, sy_slalom, 0.115), rot_deg=(carve_lean, 0, -82.0))
        _key_pose(apple, f, loc=(sx_pos - 0.16, sy_slalom, 0.34), rot_deg=(0, 0, 0))

        # T-Rex eye-pop (0..0.32 -> ZERO 4-eyes via "none"!) then furious 2-joint sprint chase + lip-sync!
        tx = _lerp(-0.12, -0.76, _smootherstep(max(0.0, (u - 0.20) / 0.80)))
        bz, ry = _apply_trex_walk_2joint(trex, f, u * math.pi * 8.0, stride=34.0)
        _key_pose(trex["root"], f, loc=(tx, 0.18, bz), rot_deg=(0, 0, _lerp(45.0, -58.0, _smootherstep(min(1.0, u * 1.6)))))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(20.0, ry, 0))
        _key_pose(trex["head"], f, rot_deg=(4.0 + 6.0 * m_o, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(12.0 + 30.0 * m_o, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=18.0, freq=10.0)

        eye_pop_active = 0.04 <= u <= 0.32
        _set_vis_recursive(trex["eye_pop_l"], eye_pop_active, frame=f)
        _set_vis_recursive(trex["eye_pop_r"], eye_pop_active, frame=f)
        if eye_pop_active:
            pop_ext = math.sin(((u - 0.04) / 0.28) * math.pi)
            _key_pose(trex["eye_pop_l"], f, loc=(1.48 * P, (-2.75 - 2.4 * pop_ext) * P, 5.55 * PLATE_H))
            _key_pose(trex["eye_pop_r"], f, loc=(-1.48 * P, (-2.75 - 2.4 * pop_ext) * P, 5.55 * PLATE_H))
            set_trex_expression(trex, "none", frame=f)
        else:
            set_trex_expression(trex, "angry", frame=f)

        _set_vis_recursive(mark_e, u >= 0.30, frame=f)
        if u >= 0.30:
            _key_pose(mark_e, f, loc=(tx, 0.18, 1.38 + 0.06 * math.sin(t_s * 14.0)), rot_deg=(0, 0, 0))
        for idx_s, st in enumerate(stud_pool[16:28]):
            su_p = (u * 2.8 + idx_s * 0.17) % 1.0
            ang = idx_s * 0.55 + t_s * 2.5
            _key_pose(st, f, loc=(tx + 0.26 * su_p * math.cos(ang), 0.18 + 0.22 * su_p * math.sin(ang), 1.24 + 0.45 * su_p), rot_deg=(su_p * 340, 0, idx_s * 45))

        # Low Wheel-Level Kinetic Chase Camera whipping alongside the runaway skateboard & chasing T-Rex!
        cam_p = _lerp3((0.45, -2.35, 0.52), (-0.95, -2.45, 0.72), zu)
        tgt_p = _lerp3((0.25, -0.10, 0.48), (-0.82, -0.12, 0.56), zu)
        _key_camera(cam, focus, f, cam_p, tgt_p, lens_mm=34.0, fstop=3.4, roll_deg=-4.5 * math.sin(u * math.pi))

    _set_vis_recursive(trex["eye_pop_l"], False, frame=f1)
    _set_vis_recursive(trex["eye_pop_r"], False, frame=f1)
    _set_vis_recursive(mark_e, False, frame=f1)
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, False, frame=f1)

    # Keep daylight 100% vivid blue-gold right up to V06 end so sky never drifts purple early!
    set_sky_mood(light_rig, "daylight", frame=shots["V07"]["start_frame"] - 1)
    _key_fx_light(fx_light, shots["V07"]["start_frame"] - 1, (0.0, 0.0, 2.5), 0.0)
    # =========================================================================
    # V07 (Shots 7A + 7B): Lightning Storm Whip-Tilt Meteor -> Dutch Zoom 3-Char Panic!
    # =========================================================================
    v7 = shots["V07"]
    f0, f1 = v7["start_frame"], v7["end_frame"]
    _set_vis_recursive(meteor["root"], True, frame=f0)
    _key_pose(meteor["shell_l"], f0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    _key_pose(meteor["shell_r"], f0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    set_trex_expression(trex, "doom", frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Dramatic storm + 2 crisp lightning flashes at u~0.08 & u~0.56!
        if (0.06 <= u <= 0.11) or (0.54 <= u <= 0.58):
            set_sky_mood(light_rig, "lightning_flash", frame=f)
        else:
            set_sky_mood(light_rig, "meteor_doom", frame=f)

        m_pos = _lerp3((2.2, 3.2, 6.0), (0.55, -0.05, 1.35), u ** 1.2)
        _key_pose(meteor["root"], f, loc=m_pos, rot_deg=(28.0 + u * 60.0, -24.0, u * 260.0), scale=(1.38, 1.38, 1.38))
        # Dynamic blazing orange-red point light attached to meteor casting fiery glow onto bricks!
        _key_fx_light(fx_light, f, (m_pos[0], m_pos[1] - 0.3, m_pos[2] - 0.2), 680.0 + 180.0 * math.sin(t_s * 28.0), (1.0, 0.38, 0.08))
        for fi, fst in enumerate(meteor["fire_studs"]):
            fsc = 2.4 + 0.7 * math.sin(t_s * 26.0 + fi)
            _key_pose(fst, f, scale=(2.0, 2.0, fsc))

        # All 3 characters (T-Rex + Chicken + Frog) trembling & staring straight up inside frame!
        shiver = 3.5 * math.sin(t_s * 34.0)
        _apply_trex_crouch(trex, f, 0.28)
        _key_pose(trex["root"], f, loc=(-0.34, 0.05, 0.0), rot_deg=(0, 0, -14.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(-12.0, shiver * 0.5, 0))
        _key_pose(trex["neck"], f, rot_deg=(-26.0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(-22.0 + shiver, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(34.0 + 4.0 * math.sin(t_s * 20.0), 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-55.0 + shiver, 0, 20.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-55.0 - shiver, 0, -20.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=8.0, freq=14.0)

        _key_pose(skate["root"], f, loc=(0.42, -0.10, 0.0), rot_deg=(0, 0, -25.0))
        _key_pose(chicken["root"], f, loc=(0.42, -0.10, 0.115), rot_deg=(-12.0, shiver, -15.0))
        _key_pose(chicken["head"], f, rot_deg=(-44.0, 0, 0))
        _key_pose(apple, f, loc=(0.34, -0.26, 0.34), rot_deg=(0, 0, 0))
        _key_pose(frog["root"], f, loc=(0.86, 0.28, 0.06), rot_deg=(-38.0, shiver, -25.0))

        # SHOT 7A (0..48%): Sweeping Worm's-Eye Tilt tracking giant flaming Meteor through storm sky!
        # SHOT 7B (48..100%): Rapid Dutch Push-In on T-Rex + Chicken + Frog panicking together!
        if u < 0.48:
            su = _smootherstep(u / 0.48)
            _key_camera(cam, focus, f, _lerp3((-0.30, -2.85, 0.42), (0.05, -2.45, 0.56), su), m_pos, lens_mm=_lerp(36.0, 48.0, su), fstop=4.0, roll_deg=_lerp(-6.0, 4.0, su))
        else:
            wu = _smootherstep((u - 0.48) / 0.52)
            _key_camera(cam, focus, f, _lerp3((0.28, -3.75, 0.86), (0.26, -3.25, 0.78), wu), (0.26, 0.10, 0.56), lens_mm=_lerp(30.0, 34.0, wu), fstop=3.8, roll_deg=_lerp(5.0, -5.0, wu))

    # =========================================================================
    # V08 (Shot 8): Shockwave Impact Pullback -> Meteor Opens Smoothly!
    # =========================================================================
    v8 = shots["V08"]
    f0, f1 = v8["start_frame"], v8["end_frame"]
    for st in stud_pool[28:56]:
        _set_vis_recursive(st, True, frame=f0)
    blast_dirs = [
        (rng.uniform(-1.55, 1.55), rng.uniform(-1.15, 1.25), rng.uniform(0.9, 2.3), rng.uniform(-420, 420))
        for _ in range(28)
    ]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)

        # Damped smooth impact shake!
        shk_amp = 0.09 * math.exp(-u * 8.5)
        shx = shk_amp * math.sin(t_s * 55.0)
        shz = shk_amp * math.cos(t_s * 48.0)

        _key_pose(meteor["root"], f, loc=(0.58, -0.10, 0.22), rot_deg=(0, 0, 0), scale=(1.0, 1.0, 1.0))
        _set_vis_recursive(meteor["fire_root"], u < 0.26, frame=f)

        # Impact flash fades quickly as daylight returns!
        if u < 0.26:
            set_sky_mood(light_rig, "meteor_doom", frame=f)
            _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 950.0 * (1.0 - u / 0.26), (1.0, 0.52, 0.14))
            _key_pose(meteor["shell_l"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
            _key_pose(meteor["shell_r"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
            _set_vis_recursive(noob["root"], False, frame=f)
            _set_vis_recursive(cod_box, False, frame=f)
            set_trex_expression(trex, "shock", frame=f)
        else:
            set_sky_mood(light_rig, "daylight", frame=f)
            _key_fx_light(fx_light, f, (0.58, -0.25, 0.75), 0.0)
            ou = _ease_out_back(min(1.0, (u - 0.26) / 0.34), overshoot=1.0)
            _key_pose(meteor["shell_l"], f, loc=(0.38 * ou, 0.16 * ou, 0), rot_deg=(0, 62.0 * ou, 22.0 * ou))
            _key_pose(meteor["shell_r"], f, loc=(-0.38 * ou, 0.16 * ou, 0), rot_deg=(0, -62.0 * ou, -22.0 * ou))
            _set_vis_recursive(noob["root"], True, frame=f)
            _set_vis_recursive(cod_box, True, frame=f)
            nu = _smootherstep(min(1.0, (u - 0.36) / 0.55))
            _key_pose(noob["root"], f, loc=(_lerp(0.58, 0.48, nu), _lerp(-0.10, -0.35, nu), 0.03 * abs(math.sin(nu * math.pi * 3.0))), rot_deg=(0, 0, -16.0))
            _key_pose(noob["arm_l"], f, rot_deg=(72.0, 0, 0))
            _key_pose(noob["arm_r"], f, rot_deg=(72.0, 0, 0))
            _key_pose(cod_box, f, loc=(_lerp(0.58, 0.48, nu) - 0.12, _lerp(-0.30, -0.58, nu), 0.34), rot_deg=(0, 0, -16.0))
            set_trex_expression(trex, "confused", frame=f)

        # Chicken & Skateboard launch smoothly into bush; Apple arcs right in front of T-Rex!
        cu = min(1.0, u / 0.38)
        _key_pose(chicken["root"], f, loc=(_lerp(0.45, 1.55, cu), _lerp(-0.10, 0.55, cu), 0.12 + 0.95 * math.sin(cu * math.pi)), rot_deg=(cu * 360, cu * 180, 0))
        _key_pose(skate["root"], f, loc=(_lerp(0.45, 1.75, cu), _lerp(-0.10, 0.25, cu), 0.02 + 0.65 * math.sin(cu * math.pi)), rot_deg=(cu * 240, 0, -45))
        au = min(1.0, u / 0.40)
        _key_pose(apple, f, loc=(_lerp(0.36, -0.18, au), _lerp(-0.26, -0.82, au), 0.48 * math.sin(au * math.pi)), rot_deg=(0, 0, au * 200))

        for idx_b, st in enumerate(stud_pool[28:56]):
            vx, vy, vz, vr = blast_dirs[idx_b]
            bt = min(1.0, u * 1.45)
            z_b = max(0.02, 0.26 + vz * bt - 2.35 * (bt ** 2))
            _key_pose(st, f, loc=(0.58 + vx * bt, -0.10 + vy * bt, z_b), rot_deg=(vr * bt, vr * 0.5 * bt, 0))

        # T-Rex recoils & stares confused
        _apply_trex_crouch(trex, f, 0.15 * (1.0 - u))
        _key_pose(trex["root"], f, loc=(-0.50, -0.05, 0.0), rot_deg=(0, 0, 58.0))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(6.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(4.0, 12.0 * math.sin(u * math.pi), 0))
        _key_pose(trex["jaw"], f, rot_deg=(14.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=10.0, freq=5.5)

        # Impact pullback -> sleek push-in to opening meteor!
        cam_p = _lerp3((0.32 + shx, -3.20, 0.92 + shz), (0.36, -2.40, 0.78), _smootherstep(u))
        _key_camera(cam, focus, f, cam_p, (0.34, -0.12, 0.54), lens_mm=_lerp(36.0, 42.0, _smootherstep(u)), fstop=3.6)

    # =========================================================================
    # V09 (Shot 9): Cool LEGO Batman Slow-Mo Hero Orbit around Roblox Noob Courier!
    # =========================================================================
    v9 = shots["V09"]
    f0, f1 = v9["start_frame"], v9["end_frame"]
    for st in stud_pool[28:56]:
        _set_vis_recursive(st, False, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        m_o = _mouth_open(v9, f)

        # Roblox Noob walks forward smoothly with friendly head-bob & presents COD Box!
        nu = _smootherstep(min(1.0, u / 0.45))
        nx = _lerp(0.48, 0.42, nu)
        ny = _lerp(-0.35, -0.58, nu)
        wlk = math.sin(nu * math.pi * 2.0) if nu < 1.0 else 0.0
        _key_pose(noob["root"], f, loc=(nx, ny, 0.025 * abs(wlk)), rot_deg=(0, 0, _lerp(-16.0, -28.0, nu)))
        _key_pose(noob["leg_l"], f, rot_deg=(20.0 * wlk, 0, 0))
        _key_pose(noob["leg_r"], f, rot_deg=(-20.0 * wlk, 0, 0))
        _key_pose(noob["head"], f, rot_deg=(-8.0 * m_o, 6.0 * math.sin(t_s * 7.0), 0))
        _key_pose(noob["arm_l"], f, rot_deg=(72.0 + 10.0 * m_o, 0, 0))
        _key_pose(noob["arm_r"], f, rot_deg=(72.0 + 10.0 * m_o, 0, 0))
        _key_pose(cod_box, f, loc=(nx - 0.16, ny - 0.24, 0.34 + 0.03 * m_o), rot_deg=(0, 0, -28.0))

        # T-Rex tilts head blinking curiously
        _key_pose(trex["head"], f, rot_deg=(6.0, 14.0 * math.sin(t_s * 3.5), 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=8.0, freq=4.5)

        # Sleek low hero orbit around Roblox Noob + COD Box!
        az = _lerp(-22.0, 26.0, _smootherstep(u))
        cpos = _orbit_pos((nx - 0.08, ny, 0.0), _lerp(1.95, 1.65, _smootherstep(u)), az, _lerp(0.68, 0.56, _smootherstep(u)))
        _key_camera(cam, focus, f, cpos, (nx - 0.12, ny - 0.05, 0.44), lens_mm=42.0, fstop=3.0)

    _set_vis_recursive(meteor["root"], False, frame=f1)
    _set_vis_recursive(cod_box, False, frame=f1)

    # =========================================================================
    # V10 (Shots 10A + 10B): Heroic Suit-Up Arc Sweep -> Claws Reach & Grip Apple!
    # =========================================================================
    v10 = shots["V10"]
    f0, f1 = v10["start_frame"], v10["end_frame"]
    _set_vis_recursive(trex["claw_l"], True, frame=f0)
    _set_vis_recursive(trex["claw_r"], True, frame=f0)
    claw_tip_l = bpy.data.objects["ClawTipIn_L"]
    claw_tip_r = bpy.data.objects["ClawTipIn_R"]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        m_o = _mouth_open(v10, f)

        _apply_trex_crouch(trex, f, 0.0)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0), scale=(1, 1, 1))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(-4.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=13.0, freq=7.0)

        # Noob cheers jumping smoothly on right!
        cheer = abs(math.sin(t_s * 9.0))
        _key_pose(noob["root"], f, loc=(0.72, -0.20, 0.08 * cheer), rot_deg=(0, 0, 22.0))
        _key_pose(noob["arm_l"], f, rot_deg=(150.0, 0, 18.0 * cheer))
        _key_pose(noob["arm_r"], f, rot_deg=(150.0, 0, -18.0 * cheer))

        if u < 0.30:
            # SHOT 10A: LEGO Batman / Iron-Man Suit-Up montage with energy glow & elastic claw overshoot!
            su = u / 0.30
            sc = max(0.08, _ease_out_back(su, overshoot=1.4))
            _key_pose(trex["claw_l"], f, scale=(sc, sc, sc))
            _key_pose(trex["claw_r"], f, scale=(sc, sc, sc))
            _key_pose(trex["arm_l"], f, rot_deg=(14.0, 0, -8.0))
            _key_pose(trex["arm_r"], f, rot_deg=(14.0, 0, 8.0))
            set_trex_expression(trex, "shock", frame=f)
            _key_pose(trex["head"], f, rot_deg=(6.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(18.0, 0, 0))
            _key_pose(apple, f, loc=(-0.18, -1.12, 0.02), rot_deg=(0, 0, 0))
            _key_fx_light(fx_light, f, (-0.15, -0.85, 0.85), 420.0 * math.sin(su * math.pi), (0.35, 0.82, 1.0))

            # Dynamic heroic arc sweep around T-Rex!
            az = _lerp(-32.0, 24.0, _smootherstep(su))
            cpos = _orbit_pos((-0.10, -0.25, 0.0), 2.55, az, _lerp(0.65, 0.96, su))
            _key_camera(cam, focus, f, cpos, (-0.10, -0.25, 0.78), lens_mm=38.0, fstop=3.4)
        else:
            # SHOT 10B: Claws swing smoothly DOWN (+42°) to grip Apple, then lift UP (-16°) with Apple locked!
            _key_fx_light(fx_light, f, (-0.15, -0.85, 0.85), 0.0)
            gu = (u - 0.30) / 0.70
            _key_pose(trex["claw_l"], f, scale=(1, 1, 1))
            _key_pose(trex["claw_r"], f, scale=(1, 1, 1))
            set_trex_expression(trex, "smug", frame=f)
            if gu < 0.36:
                a_ang = _lerp(14.0, 42.0, _smootherstep(gu / 0.36))
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -8.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 8.0))
                _key_pose(apple, f, loc=(-0.18, -1.12, 0.02), rot_deg=(0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(10.0 + 24.0 * m_o, 0, 0))
            else:
                lu = _ease_out_back(min(1.0, (gu - 0.36) / 0.50), overshoot=0.9)
                a_ang = _lerp(42.0, -16.0, lu)
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -10.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 10.0))
                bpy.context.view_layer.update()
                grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
                grip_loc = plateau.matrix_world.inverted() @ grip_w
                _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.04), rot_deg=(0, 0, lu * 120))
                _key_pose(trex["head"], f, rot_deg=(-5.0 + 5.0 * m_o, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(14.0 + 28.0 * max(m_o, min(1.0, (gu - 0.65) * 3.0)), 0, 0))

            # Triumphant smooth push-in framing T-Rex, Robot Claws, Apple & cheering Noob!
            su_b = _smootherstep(gu)
            cpos = _lerp3((0.18, -3.05, 0.88), (-0.02, -2.75, 0.96), su_b)
            _key_camera(cam, focus, f, cpos, (0.04, -0.25, 0.82), lens_mm=_lerp(36.0, 41.0, su_b), fstop=3.4)

    # =========================================================================
    # V11 (Shot 11): Epic Smooth Rising Crane + Crash Pullback — BUKIT-SAURUS RISES!
    # =========================================================================
    v11 = shots["V11"]
    f0, f1 = v11["start_frame"], v11["end_frame"]
    set_trex_expression(trex, "shock", frame=f0)
    for leg in bs["legs"]:
        _set_vis_recursive(leg, True, frame=f0)

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        lift_u = _smootherstep(min(1.0, u / 0.86))
        rumble = 0.07 * (1.0 - lift_u * 0.7) * math.sin(t_s * 42.0)

        _key_pose(plateau, f, loc=(rumble, 0.0, 2.40 * lift_u), rot_deg=(2.2 * math.sin(u * math.pi * 3.0) * (1.0 - lift_u), 0, 0))
        for leg in bs["legs"]:
            _key_pose(leg, f, rot_deg=(0.0, 0.0, 0.0))

        _key_pose(bs["neck"], f, loc=_lerp3((1.10, -0.70, -0.95), (1.30, -1.22, -0.45), lift_u), rot_deg=(0, 0, _lerp(12.0, -16.0, lift_u)))
        _key_pose(bs["head"], f, rot_deg=(-4.0 * lift_u, 0, _lerp(-55.0, -82.0, lift_u)))
        _key_pose(bs["jaw"], f, rot_deg=(14.0 * math.sin(lift_u * math.pi), 0, 0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, 22.0 * math.sin(u * math.pi * 2.5)))

        # T-Rex & Noob wobble smoothly atop rising hill while apple stays gripped in claws!
        wob = 10.0 * math.sin(t_s * 16.0)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.05 * abs(math.sin(t_s * 14.0))), rot_deg=(0, wob, -8.0))
        _key_pose(trex["jaw"], f, rot_deg=(34.0, 0, 0))
        _apply_trex_tail_wave(trex, f, t_s, amp=16.0, freq=12.0)
        _key_pose(noob["root"], f, loc=(0.72, -0.20, 0.05 * abs(math.cos(t_s * 14.0))), rot_deg=(0, -wob, 12.0))
        bpy.context.view_layer.update()
        grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
        grip_loc = plateau.matrix_world.inverted() @ grip_w
        _key_pose(apple, f, loc=(grip_loc.x, grip_loc.y, grip_loc.z - 0.04), rot_deg=(0, 0, 0))

        # Massive Smooth Crane Pullback & Sweep revealing grounded 4 legs + head + club tail!
        su = _smootherstep(u)
        cpos = _lerp3((-0.02, -2.75, 0.96), (1.15, -10.90, 2.95), su)
        tgt = _lerp3((0.04, -0.25, 0.82), (0.20, -0.35, 0.65), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(40.0, 25.5, su), fstop=4.8, roll_deg=2.2 * math.sin(u * math.pi * 3.0) * (1.0 - su))

    # =========================================================================
    # V12 (Shot 12): Dramatic Close-Up Zoom-In on BUKIT-SAURUS Giant Inhale ("Haa... haaa...")!
    # =========================================================================
    v12 = shots["V12"]
    f0, f1 = v12["start_frame"], v12["end_frame"]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        # 2-step comical sneeze buildup inhale ("haaa... HAAA...")!
        inh = _smootherstep(u) + 0.14 * math.sin(u * math.pi * 3.0)
        _key_pose(plateau, f, loc=(0, 0, 2.40 + 0.18 * inh), rot_deg=(-5.0 * inh, 0, 0))
        _key_pose(bs["head"], f, rot_deg=(-28.0 * inh, 0, -82.0), scale=(1.0 + 0.08 * inh, 1.0 + 0.08 * inh, 1.0 + 0.05 * inh))
        _key_pose(bs["jaw"], f, rot_deg=(30.0 * inh, 0, 0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, -14.0 * inh))
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0))
        _key_pose(noob["root"], f, loc=(0.72, -0.20, 0.0), rot_deg=(0, 0, 12.0))
        _apply_trex_tail_wave(trex, f, t_s, amp=12.0, freq=8.0)

        # Dramatic punch-in right onto BUKIT-SAURUS's huge sleepy-sneezy face!
        su = _smootherstep(u)
        cpos = _lerp3((2.45, -6.20, 2.65), (2.25, -4.65, 2.55), su)
        tgt = _lerp3((1.95, -2.10, 2.25), (2.05, -2.05, 2.35), su)
        _key_camera(cam, focus, f, cpos, tgt, lens_mm=_lerp(36.0, 50.0, su), fstop=3.4, roll_deg=4.5 * su)

    # =========================================================================
    # V13 (Shot 13): EXPLOSIVE MEGA SNEEZE + Smooth Slow-Mo Action Tumble Finale!
    # =========================================================================
    v13 = shots["V13"]
    f0, f1 = v13["start_frame"], v13["end_frame"]
    for st in stud_pool[56:84]:
        _set_vis_recursive(st, True, frame=f0)

    sneeze_vecs = [
        (rng.uniform(-1.8, 1.8), rng.uniform(-5.5, -2.5), rng.uniform(-1.1, 2.0), rng.uniform(-440, 440))
        for _ in range(28)
    ]

    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        m_o = _mouth_open(v13, f)

        # Explosive fast launch (0..0.55) transitioning into cinematic LEGO Batman slow-mo drift (0.55..1.0)!
        bu = 0.85 * _smootherstep(min(1.0, u / 0.58)) + 0.15 * max(0.0, (u - 0.58) / 0.42)
        recoil = math.sin(min(1.0, u * 3.0) * math.pi)
        _key_pose(plateau, f, loc=(0, 0, 2.40 - 0.22 * recoil), rot_deg=(8.0 * (1.0 - bu), 0, 0))
        _key_pose(bs["head"], f, rot_deg=(_lerp(-24.0, 26.0, min(1.0, u * 5.0)), 0, -82.0), scale=(1, 1, 1))
        _key_pose(bs["jaw"], f, rot_deg=(44.0, 0, 0))

        # All 4 characters launch & tumble gracefully inside the 9:16 frame!
        _key_pose(trex["root"], f, loc=_lerp3((-0.15, -0.10, 0.0), (0.45, -4.15, 0.24), bu), rot_deg=(bu * 255, bu * 130, -14.0 + bu * 42))
        _key_pose(trex["jaw"], f, rot_deg=(18.0 + 28.0 * m_o, 0, 0))
        _key_pose(noob["root"], f, loc=_lerp3((0.72, -0.20, 0.0), (0.05, -4.20, 0.55), bu), rot_deg=(bu * 320, -bu * 210, bu * 150))
        _key_pose(chicken["root"], f, loc=_lerp3((1.35, 0.35, 0.10), (1.08, -4.35, 0.62), bu), rot_deg=(-bu * 380, bu * 240, 0))
        _key_pose(apple, f, loc=_lerp3((-0.18, -1.25, 1.05), (0.82, -4.55, 0.32), bu), rot_deg=(bu * 290, bu * 160, 0))

        for idx_sn, st in enumerate(stud_pool[56:84]):
            vx, vy, vz, vr = sneeze_vecs[idx_sn]
            _key_pose(st, f, loc=(1.45 + vx * bu, -1.65 + vy * bu, -0.12 + vz * bu), rot_deg=(vr * bu, vr * 0.6 * bu, 0))

        # Dynamic action pullback with subtle camera shake on sneeze blast -> smooth slow-mo hover!
        shk = 0.10 * math.exp(-u * 9.0) * math.sin(t_s * 60.0)
        cpos = _lerp3((1.05 + shk, -8.35, 2.65 + shk), (1.05, -8.95, 2.75), _smootherstep(u))
        _key_camera(cam, focus, f, cpos, (0.30, -0.60, 1.45), lens_mm=27.5, fstop=4.6, roll_deg=-3.5 * _smootherstep(min(1.0, u * 2.5)))

    _force_visibility_and_camera_constant(scene)

    scene.frame_set(0)
    save_blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(save_blend_path))
    return {"blend_path": str(save_blend_path), "total_frames": total_frames, "unique_meshes": len(bpy.data.meshes)}


def render_stage2_v2_12shot_grid(blend_path: Path, timeline_path: Path, out_grid: Path) -> Path:
    """Render 12 peak moments from V2 smooth 24fps choreography (WITH per-frame frustum culling!) into a 4x3 QA grid."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=18)
    scene.render.resolution_x = 450
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    cam = scene.camera
    cull_cands = collect_cullable_environment_objects()

    QA_DIR.mkdir(parents=True, exist_ok=True)
    picks = [
        ("V01", 0.35, "1A: Hero Orbit Roar"),
        ("V02", 0.55, "2A: 2-Joint Walk Dolly"),
        ("V03", 0.55, "3: Crash-Zoom Tiny Arms"),
        ("V04", 0.80, "4B: Worm-Eye Smug Ayam"),
        ("V05", 0.78, "5: Orbit Snap-Build + Shades"),
        ("V06", 0.48, "6: Wheel-Level Chase Cam"),
        ("V07", 0.32, "7A: Storm Meteor + Lightning"),
        ("V07", 0.78, "7B: 3-Char Panic Zoom"),
        ("V09", 0.55, "9: Noob COD Hero Orbit"),
        ("V10", 0.82, "10B: Robot Claws + Apple"),
        ("V11", 0.88, "11: BUKIT-SAURUS Grounded"),
        ("V13", 0.80, "13: Slow-Mo Sneeze Finale"),
    ]

    tile_specs = []
    cull_ratios = []
    for idx, (vid, frac, label) in enumerate(picks):
        sh = shots[vid]
        kf = int(sh["start_frame"] + (sh["end_frame"] - sh["start_frame"]) * frac)
        scene.frame_set(kf)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_ratios.append(st["cull_ratio"])
        tile_p = QA_DIR / f"v2_tile_{idx:02d}.png"
        scene.render.filepath = str(tile_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V2 QA] {label} (f={kf}, culled={st['cull_ratio']*100:.0f}%) in {time.time()-t0:.2f}s")
        tile_specs.append({"path": str(tile_p), "label": f"{label} ({st['cull_ratio']*100:.0f}% culled)"})

    manifest_p = QA_DIR / "v2_stage2_manifest.json"
    manifest_p.write_text(json.dumps({"tiles": tile_specs, "out": str(out_grid)}, indent=2), encoding="utf-8")
    stitch_code = "\n".join([
        "import json",
        "from PIL import Image, ImageDraw, ImageFont",
        f"m = json.load(open(r'{manifest_p}', encoding='utf-8'))",
        "font = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 18)",
        "imgs = []",
        "for t in m['tiles']:",
        "    im = Image.open(t['path']).convert('RGB')",
        "    d = ImageDraw.Draw(im)",
        "    d.rectangle([(0, 0), (im.width, 38)], fill=(12, 14, 20))",
        "    d.text((10, 8), t['label'], fill=(255, 224, 48), font=font)",
        "    imgs.append(im)",
        "w, h = imgs[0].size",
        "g = Image.new('RGB', (w * 4, h * 3))",
        "for i, im in enumerate(imgs):",
        "    g.paste(im, ((i % 4) * w, (i // 4) * h))",
        "g.save(m['out'], quality=92)",
    ])
    subprocess.run(["python", "-c", stitch_code], check=True)
    avg_cull = sum(cull_ratios) / max(1, len(cull_ratios))
    print(f"[V2 QA GRID DONE] avg_frustum_culled={avg_cull*100:.1f}% -> {out_grid}")
    return out_grid


if __name__ == "__main__":
    tl_p = DATA_DIR / "timeline_v2.json"
    bl_p = SCENES_DIR / "master_lego_dino_v2.blend"
    meta = animate_v2_smooth_movie(tl_p, bl_p)
    print("V2 BLEND BUILT:", meta)
    render_stage2_v2_12shot_grid(bl_p, tl_p, QA_DIR / "stage2_v2_12shots_grid.jpg")
