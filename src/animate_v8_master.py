"""V8 Master Animation Builder: Part-Cut LEGO Jurassic World Dinosaurs + Natural 32-Bone IK + 27 External 3D Jungle Assets!

Natural motion upgrades:
  - Toe.L/R toe-flex on Rexy's 32-bone Connected IK strides (heel pushes off cleanly, toes flex softly in air, flat Z=0.000m on plant!)
  - Living chest breathing + organic head/eye micro-tracking + gentle wind sway on external 3D palms & drifting sky clouds!
  - Full 11/11 mathematical socket contacts + ZERO camera-cone foliage obstruction!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.animate_v6_master import (
    _ease_out_back,
    _finalize_curves_v6,
    _key_bone,
    _key_camera,
    _key_fx_light,
    _key_obj,
    _lerp,
    _lerp3,
    _pose_blue_29bone,
    _pose_rexy_legs_ik,
    _pose_rexy_spine_head_tail,
    _set_vis_recursive,
    _smootherstep,
)
from src.animate_v7_jw import _set_v7_lighting_mood
from src.config import DATA_DIR, FPS, SCENES_DIR
from src.lego_jw_parted_v8 import (
    build_bukit_saurus_parted_v8,
    build_raptor_blue_parted_v8,
    build_rexy_parted_v8,
    set_v8_dino_expression,
)
from src.lego_jw_world_v8 import (
    build_v8_external_isla_nublar_world,
    build_v8_smooth_molded_props,
    setup_v8_jw_lighting,
)
from src.scene_setup import configure_cycles_optix


def _pose_rexy_natural_ik_v8(arm: bpy.types.Object, frame: int, phase: float, stride_y: float = 0.18, lift_z: float = 0.13, crouch: float = 0.0) -> tuple[float, float, float]:
    """Enhanced V8 natural IK walk adding smooth Toe.L/R flex during foot lift (toes curl softly mid-air, flat on stance!)."""
    hz, hr, hy = _pose_rexy_legs_ik(arm, frame, phase, stride_y=stride_y, lift_z=lift_z, crouch=crouch)
    if stride_y > 1e-4:
        tL = max(0.0, math.cos(phase)) * 18.0
        tR = max(0.0, math.cos(phase + math.pi)) * 18.0
    else:
        tL = tR = 0.0
    _key_bone(arm, "Toe.L", frame, rot_deg=(tL, 0.0, 0.0))
    _key_bone(arm, "Toe.R", frame, rot_deg=(tR, 0.0, 0.0))
    return hz, hr, hy


def _eye_v8(dino: dict, frame: int, mood: str, yaw: float = 0.0, pitch: float = 0.0, allow_blink: bool = True) -> None:
    if allow_blink and (frame % 74) in (0, 1, 2):
        set_v8_dino_expression(dino, "blink", frame=frame, look_yaw_deg=yaw, look_pitch_deg=pitch)
    else:
        set_v8_dino_expression(dino, mood, frame=frame, look_yaw_deg=yaw, look_pitch_deg=pitch)


def _animate_ambient_jungle_v8(total_frames: int) -> None:
    """Add subtle living breeze sway to external 3D palms & gentle drift to external 3D sky clouds (every 24 frames)!"""
    palms = [o for o in bpy.data.objects if o.name.startswith("ExtPalmTree_")]
    clouds = [o for o in bpy.data.objects if o.name.startswith("ExtSkyCloud_")]
    for fr in range(0, total_frames + 24, 24):
        f = min(fr, total_frames - 1)
        t_s = f / float(FPS)
        for idx, po in enumerate(palms):
            rz = po.rotation_euler.z
            po.rotation_euler = (math.radians(1.6 * math.sin(t_s * 1.3 + idx)), math.radians(1.2 * math.cos(t_s * 1.1 + idx * 0.7)), rz)
            po.keyframe_insert(data_path="rotation_euler", frame=f)
        for idx, co in enumerate(clouds):
            if f == 0:
                co["_base_x"] = float(co.location.x)
            co.location.x = co.get("_base_x", co.location.x) + 0.045 * t_s * (1.0 if idx % 2 == 0 else -0.8)
            co.keyframe_insert(data_path="location", frame=f)


def build_v8_master_blend(save_path: Path | None = None) -> Path:
    """Build complete V8 Part-Cut LEGO Jurassic World + External 3D Jungle Master .blend!"""
    tl = json.loads((DATA_DIR / "timeline_v6.json").read_text(encoding="utf-8"))
    total_frames = int(tl["total_frames"])
    shots = {s["shot_id"]: s for s in tl["shots"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=16)
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 75

    lrig = setup_v8_jw_lighting(scene)
    world = build_v8_external_isla_nublar_world(scene)
    props = build_v8_smooth_molded_props(scene, world["plateau_root"])

    char_col = bpy.data.collections.new("V8_Characters")
    scene.collection.children.link(char_col)

    rexy = build_rexy_parted_v8(char_col, target_height=1.50)
    blue = build_raptor_blue_parted_v8(char_col, target_height=0.78)
    bukit = build_bukit_saurus_parted_v8(char_col, target_height=3.60)

    for rig in (blue["rig"], bukit["rig"]):
        if rig.animation_data:
            rig.animation_data.action = None
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.scale = (1, 1, 1)

    rexy["rig"].parent = world["plateau_root"]
    blue["root"].parent = world["plateau_root"]
    bukit["root"].parent = None

    apple = props["apple"]
    shades = props["shades"]
    skate = props["skate"]
    courier = props["courier"]
    meteor = props["meteor"]
    stud_pool = props["stud_pool"]
    parrots = props["parrots"]
    mark_e = props["mark_e"]
    fx_light = lrig["fx_light"]

    c_apple_blue = apple.constraints.new("COPY_LOCATION")
    c_apple_blue.name = "HoldInBlueMouth"
    c_apple_blue.target = blue["mouth_socket"]
    c_apple_blue.influence = 0.0

    c_apple_rexy = apple.constraints.new("COPY_LOCATION")
    c_apple_rexy.name = "HoldInRexyClaw"
    c_apple_rexy.target = rexy["claw_grip_socket"]
    c_apple_rexy.influence = 0.0

    c_shades = shades.constraints.new("COPY_TRANSFORMS")
    c_shades.name = "MountOnBlueNose"
    c_shades.target = blue["shades_socket"]
    c_shades.influence = 1.0

    c_blue_skate = blue["root"].constraints.new("COPY_TRANSFORMS")
    c_blue_skate.name = "StandOnSkateboard"
    c_blue_skate.target = skate["deck_socket"]
    c_blue_skate.influence = 0.0

    def _kc(con, frame: int, inf: float) -> None:
        con.influence = inf
        con.keyframe_insert(data_path="influence", frame=frame)

    cam_data = bpy.data.cameras.new("V8_CinemaCam")
    cam_data.clip_start = 0.05
    cam_data.clip_end = 150.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 3.4
    cam = bpy.data.objects.new("V8_CinemaCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    focus = bpy.data.objects.new("V6_CamFocus", None)
    scene.collection.objects.link(focus)
    cam_data.dof.focus_object = focus

    _set_vis_recursive(rexy["eye_pops"]["L"], False, 0)
    _set_vis_recursive(rexy["eye_pops"]["R"], False, 0)
    _set_vis_recursive(rexy["mech_arms"]["L"], False, 0)
    _set_vis_recursive(rexy["mech_arms"]["R"], False, 0)
    _set_vis_recursive(rexy["loose_fang"], False, 0)
    _set_vis_recursive(blue["root"], False, 0)
    _set_vis_recursive(shades, False, 0)
    _set_vis_recursive(skate["root"], False, 0)
    _set_vis_recursive(courier["root"], False, 0)
    _set_vis_recursive(meteor["root"], False, 0)
    _set_vis_recursive(bukit["root"], False, 0)
    _set_vis_recursive(mark_e, False, 0)
    for st in stud_pool:
        _set_vis_recursive(st, False, 0)
    for pr in parrots:
        _set_vis_recursive(pr["root"], False, 0)
    for lf in world["falling_leaves"]:
        _set_vis_recursive(lf, False, 0)

    _set_v7_lighting_mood(lrig, "daylight", 0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 3.0), 0.0)
    _kc(c_apple_blue, 0, 0.0)
    _kc(c_apple_rexy, 0, 0.0)
    _kc(c_blue_skate, 0, 0.0)
    _key_obj(world["plateau_root"], 0, loc=(0.0, 0.0, 0.0), rot_deg=(0, 0, 0))
    _key_obj(apple, 0, loc=(0.48, -0.58, 0.0), rot_deg=(0, 0, 0))

    # Animate gentle living jungle wind & cloud drift!
    _animate_ambient_jungle_v8(total_frames)

    # --- S01_GateEstablish ---
    sh = shots["S01_GateEstablish"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        d_ang = _lerp(14.0, 66.0, su)
        _key_obj(world["door_l"], f, rot_deg=(0, 0, -d_ang))
        _key_obj(world["door_r"], f, rot_deg=(0, 0,  d_ang))
        ry = _lerp(2.25, 0.45, su)
        _, h_roll, h_yaw = _pose_rexy_natural_ik_v8(rexy["rig"], f, su * math.pi * 3.0, stride_y=0.18, lift_z=0.13)
        _key_obj(rexy["rig"], f, loc=(0.0, ry, 0.0), rot_deg=(0, 0, 0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=4.0, neck_pitch=-4.0, head_pitch=-2.0, head_yaw=5.0 * math.sin(t_s * 2.4), jaw_open=8.0 + 4.0 * math.sin(t_s * 5.0), tail_amp=11.0, hips_roll=h_roll, hips_yaw=h_yaw)
        _eye_v8(rexy, f, "fierce", yaw=4.0 * math.sin(t_s * 2.4), pitch=-4.0)
        _key_camera(cam, focus, f, _lerp3((0.42, -3.55, 1.38), (0.30, -2.85, 1.25), su), _lerp3((0.0, 1.45, 1.48), (0.0, 0.55, 1.15), su), lens_mm=_lerp(36.0, 40.0, su), fstop=4.0)

    # --- S02_RexyHeroRoar ---
    sh = shots["S02_RexyHeroRoar"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for pr in parrots:
        _set_vis_recursive(pr["root"], True, f0)
    for lf in world["falling_leaves"]:
        _set_vis_recursive(lf, True, f0)
    leaf_starts = [(-1.3 + i * 0.35, 1.1, 2.3 + (i % 3) * 0.25) for i in range(len(world["falling_leaves"]))]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        if u < 0.26:
            au = _smootherstep(u / 0.26)
            crouch = 0.42 * au
            sp_p, nk_p, hd_p, jw, mood = _lerp(4.0, 12.0, au), _lerp(-4.0, 8.0, au), _lerp(-2.0, 6.0, au), _lerp(8.0, 4.0, au), "alert"
        elif u < 0.78:
            ru = (u - 0.26) / 0.52
            pop = _ease_out_back(min(1.0, ru * 2.6))
            vib = math.sin(ru * math.pi * 8.0) * math.exp(-ru * 1.3)
            crouch = _lerp(0.42, 0.0, min(1.0, pop))
            sp_p = _lerp(12.0, -10.0, min(1.0, pop)) - 2.0 * vib
            nk_p = _lerp(8.0, -12.0, min(1.0, pop))
            hd_p = _lerp(6.0, -10.0, min(1.0, pop))
            jw = _lerp(4.0, 34.0, min(1.0, pop)) + 4.0 * vib
            mood = "fierce"
        else:
            cu = _smootherstep((u - 0.78) / 0.22)
            crouch, sp_p, nk_p, hd_p, jw, mood = 0.08 * cu, _lerp(-10.0, 5.0, cu), _lerp(-12.0, 2.0, cu), _lerp(-10.0, 2.0, cu), _lerp(32.0, 8.0, cu), "alert"
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=crouch)
        _key_obj(rexy["rig"], f, loc=(0.0, 0.45, 0.0), rot_deg=(0, 0, -18.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=sp_p, neck_pitch=nk_p, head_pitch=hd_p, jaw_open=jw, arm_pitch=-16.0, arm_wiggle=10.0, tail_amp=14.0, tail_freq=5.6)
        _eye_v8(rexy, f, mood, yaw=-6.0, pitch=0.0, allow_blink=(u > 0.80))
        for li, lf in enumerate(world["falling_leaves"]):
            lx, ly, lz = leaf_starts[li]
            td = min(1.0, max(0.0, (u - 0.26 - (li % 4) * 0.05) / 0.68))
            _key_obj(lf, f, loc=(lx + 0.28 * math.sin(td * 8.0 + li), ly + 0.14 * td, max(0.02, lz * (1.0 - _smootherstep(td)))), rot_deg=(td * 280, td * 160, li * 42))
        for bi, pr in enumerate(parrots):
            bu = max(0.0, (u - 0.28 - bi * 0.05) / 0.68)
            es = _smootherstep(min(1.0, bu))
            flap = 52.0 * math.sin(t_s * 28.0 + bi * 1.4)
            _key_obj(pr["root"], f, loc=(-1.1 + bi * 0.24 + es * (3.2 + bi * 0.45), 1.65 + es * 0.90, 2.15 + es * (1.55 + bi * 0.22) + 0.08 * math.sin(bu * 15.0)), rot_deg=(-16.0 * es, 0, -68.0))
            _key_obj(pr["wing_l"], f, rot_deg=(0, flap, 0))
            _key_obj(pr["wing_r"], f, rot_deg=(0, -flap, 0))
        _key_camera(cam, focus, f, _lerp3((1.75, -3.25, 1.15), (1.35, -2.85, 1.18), su), (-0.10, -0.55, 1.05), lens_mm=_lerp(36.0, 40.0, su), fstop=3.4)
    for pr in parrots:
        _set_vis_recursive(pr["root"], False, f1)
    for lf in world["falling_leaves"]:
        _set_vis_recursive(lf, False, f1)

    # --- S03_WalkToApple ---
    sh = shots["S03_WalkToApple"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool[:6]:
        _set_vis_recursive(st, True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        walk_u = _smootherstep(min(1.0, u / 0.78))
        rx = _lerp(-2.25, -1.48, walk_u)
        if u < 0.78:
            _, h_roll, h_yaw = _pose_rexy_natural_ik_v8(rexy["rig"], f, walk_u * math.pi * 3.0, stride_y=0.19, lift_z=0.13)
            sp_p, nk_p, hd_p = 6.0, 6.0, 6.0
        else:
            lu = _smootherstep((u - 0.78) / 0.22)
            _, h_roll, h_yaw = _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.34 * lu)
            sp_p, nk_p, hd_p = _lerp(6.0, 10.0, lu), _lerp(6.0, 8.0, lu), _lerp(6.0, 8.0, lu)
        _key_obj(rexy["rig"], f, loc=(rx, -0.58, 0.0), rot_deg=(0, 0, 90.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=sp_p, neck_pitch=nk_p, head_pitch=hd_p, jaw_open=7.0 + 4.0 * math.sin(t_s * 4.5), arm_pitch=24.0, tail_amp=11.0, hips_roll=h_roll, hips_yaw=h_yaw)
        _eye_v8(rexy, f, "alert", yaw=0.0, pitch=-18.0)
        for si in range(6):
            ang = si * (2.0 * math.pi / 6.0)
            hop = abs(math.sin(walk_u * math.pi * 3.0 + si * 0.5)) * (1.0 if u < 0.76 else 0.0)
            _key_obj(stud_pool[si], f, loc=(rx + 0.25 * math.cos(ang), -0.58 + 0.25 * math.sin(ang), 0.02 + 0.10 * hop), rot_deg=(f * 12, f * 8, si * 50))
        _key_camera(cam, focus, f, _lerp3((-0.45, -3.55, 0.96), (-0.12, -2.95, 0.88), su), _lerp3((-0.45, -0.58, 0.68), (0.05, -0.58, 0.58), su), lens_mm=38.0, fstop=3.4)
    for st in stud_pool[:6]:
        _set_vis_recursive(st, False, f1)

    # --- S04_TinyArmsFail ---
    sh = shots["S04_TinyArmsFail"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        if u < 0.48:
            crouch, arm_p, arm_w, nk_y, mood, eye_p = 0.45 + 0.16 * math.sin((u / 0.48) * math.pi * 4.0), 38.0, 24.0, 0.0, "alert", -22.0
        elif u < 0.72:
            crouch, arm_p, arm_w, nk_y = 0.42, 44.0, 4.0, 8.0 * math.sin((u - 0.48) / 0.24 * math.pi)
            mood = "blink" if (0.56 <= u <= 0.60 or 0.64 <= u <= 0.68) else "confused"
            eye_p = -26.0
        else:
            lu = _smootherstep((u - 0.72) / 0.28)
            crouch, arm_p, arm_w, nk_y, mood, eye_p = _lerp(0.42, 0.25, lu), 34.0, 18.0, _lerp(0.0, -34.0, lu), "confused", -4.0
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=crouch * 0.90)
        _key_obj(rexy["rig"], f, loc=(-1.48, -0.58, 0.0), rot_deg=(0, 0, 90.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=9.0, neck_pitch=7.0, neck_yaw=nk_y * 0.65, head_pitch=6.0, head_yaw=nk_y * 0.35, jaw_open=12.0, arm_pitch=arm_p, arm_wiggle=arm_w, tail_amp=8.0)
        _eye_v8(rexy, f, mood, yaw=-14.0 if u > 0.72 else 0.0, pitch=eye_p, allow_blink=False)
        _key_camera(cam, focus, f, _lerp3((-0.18, -3.35, 0.92), (-0.05, -2.95, 0.86), su), (-0.15, -0.58, 0.64), lens_mm=_lerp(36.0, 38.0, su), fstop=3.4)

    # --- S05_BlueSneaksSteals ---
    sh = shots["S05_BlueSneaksSteals"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(blue["root"], True, f0)
    _set_vis_recursive(rexy["loose_fang"], True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        tu = min(1.0, u / 0.35)
        _key_obj(rexy["loose_fang"], f, loc=(0.24 + 0.10 * tu, -0.58, max(0.025, 0.96 - 0.935 * (tu ** 2))), rot_deg=(180.0 + tu * 220.0, tu * 120.0, 0.0))
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.16)
        _key_obj(rexy["rig"], f, loc=(-1.68, -0.58, 0.0), rot_deg=(0, 0, 90.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=6.0, neck_pitch=5.0, neck_yaw=_lerp(0.0, 10.0, su), head_pitch=5.0, jaw_open=_lerp(12.0, 26.0, su), arm_pitch=18.0, tail_amp=10.0)
        _eye_v8(rexy, f, "shock" if u > 0.45 else "confused", yaw=12.0, pitch=-12.0)
        if u < 0.52:
            ru = _smootherstep(u / 0.52)
            bx = _lerp(2.10, 0.96, ru)
            _pose_blue_29bone(blue["rig"], f, t_s, mode="run", phase=ru * math.pi * 4.0, head_pitch=12.0 * ru)
            _kc(c_apple_blue, f, 0.0)
            _key_obj(apple, f, loc=(0.48, -0.58, 0.0), rot_deg=(0, 0, 0))
        else:
            bu = _smootherstep((u - 0.52) / 0.48)
            bx = _lerp(0.96, 0.80, bu)
            _kc(c_apple_blue, f, 1.0)
            _pose_blue_29bone(blue["rig"], f, t_s, mode="idle", head_yaw=_lerp(0.0, -24.0, bu), head_pitch=-8.0)
        _key_obj(blue["root"], f, loc=(bx, -0.58, 0.0), rot_deg=(0, 0, -90.0))
        _eye_v8(blue, f, "smug", yaw=-10.0)
        _key_camera(cam, focus, f, _lerp3((0.18, -3.15, 0.88), (0.38, -2.95, 0.82), su), _lerp3((0.20, -0.58, 0.58), (0.38, -0.58, 0.52), su), lens_mm=36.0, fstop=3.4)
    _set_vis_recursive(rexy["loose_fang"], False, f1)

    # --- S06_BlueSnapSkate ---
    sh = shots["S06_BlueSnapSkate"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(skate["root"], True, f0)
    _key_obj(skate["root"], f0, loc=(0.65, -0.58, 0.0), rot_deg=(0, 0, -90.0))
    n_sp = len(skate["parts"])
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        for pi, part in enumerate(skate["parts"]):
            aloc = tuple(part["assembled_loc"])
            arot = tuple(math.degrees(a) for a in part["assembled_rot"])
            p0 = 0.04 + (pi / max(1, n_sp)) * 0.48
            pu = max(0.0, min(1.0, (u - p0) / 0.14))
            if pu <= 0.0:
                _key_obj(part, f, loc=(aloc[0] + (pi % 3 - 1) * 0.42, aloc[1], aloc[2] + 0.52), rot_deg=(arot[0] + 65, arot[1], arot[2] + 90), scale=(0.01, 0.01, 0.01))
            else:
                e = _ease_out_back(pu)
                _key_obj(part, f, loc=_lerp3((aloc[0] + (pi % 3 - 1) * 0.22, aloc[1], aloc[2] + 0.28), aloc, min(1.0, e)), rot_deg=_lerp3((arot[0] + 30, arot[1], arot[2] + 45), arot, min(1.0, pu)), scale=(1, 1, 1))
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.12)
        _key_obj(rexy["rig"], f, loc=(-1.72, -0.58, 0.0), rot_deg=(0, 0, 90.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=6.0, neck_pitch=6.0, head_pitch=5.0, jaw_open=22.0, tail_amp=10.0)
        _eye_v8(rexy, f, "shock", yaw=6.0, pitch=-12.0)
        if u < 0.65:
            _kc(c_blue_skate, f, 0.0)
            _key_obj(blue["root"], f, loc=(1.05, -0.22, 0.0), rot_deg=(0, 0, -72.0))
            _pose_blue_29bone(blue["rig"], f, t_s, mode="idle", head_yaw=-18.0, head_pitch=10.0)
        elif u < 0.80:
            ju = (u - 0.65) / 0.15
            _kc(c_blue_skate, f, 0.0)
            _key_obj(blue["root"], f, loc=(_lerp(1.05, 0.65, ju), _lerp(-0.22, -0.58, ju), 0.118 * ju + 0.24 * math.sin(ju * math.pi)), rot_deg=(0, 0, _lerp(-72.0, -90.0, ju)))
            _pose_blue_29bone(blue["rig"], f, t_s, mode="skate")
        else:
            _kc(c_blue_skate, f, 1.0)
            _pose_blue_29bone(blue["rig"], f, t_s, mode="skate", head_yaw=-24.0)
        _eye_v8(blue, f, "smug", yaw=-12.0)
        _key_camera(cam, focus, f, _lerp3((0.48, -2.75, 0.76), (0.62, -2.62, 0.72), su), (0.62, -0.52, 0.44), lens_mm=36.0, fstop=3.4)

    # --- S07_BlueShadesKickflip ---
    sh = shots["S07_BlueShadesKickflip"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(shades, True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        ride_u = _smootherstep(max(0.0, (u - 0.18) / 0.82))
        _kc(c_apple_blue, f, 1.0)
        _kc(c_blue_skate, f, 1.0)
        bx, by = _lerp(0.65, -1.75, ride_u), -0.58
        if 0.24 <= ride_u <= 0.72:
            ku = (ride_u - 0.24) / 0.48
            flip_z, board_roll = 0.26 * math.sin(ku * math.pi), 360.0 * _smootherstep(ku)
        else:
            flip_z, board_roll = 0.0, 0.0
        _key_obj(skate["root"], f, loc=(bx, by, flip_z), rot_deg=(0.0, board_roll, -90.0))
        for part in skate["parts"]:
            aloc = tuple(part["assembled_loc"])
            arot = tuple(math.degrees(a) for a in part["assembled_rot"])
            if "Wheel" in part.name:
                arot = (ride_u * 1440.0, arot[1], arot[2])
            _key_obj(part, f, loc=aloc, rot_deg=arot, scale=(1, 1, 1))
        _pose_blue_29bone(blue["rig"], f, t_s, mode="skate", head_yaw=-16.0 * (1.0 - ride_u))
        _eye_v8(blue, f, "smug", yaw=-10.0, allow_blink=False)
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.10)
        _key_obj(rexy["rig"], f, loc=(-1.38, 0.28, 0.0), rot_deg=(0, 0, _lerp(62.0, -18.0, ride_u)))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=10.0, neck_pitch=8.0, head_pitch=8.0, jaw_open=26.0, tail_amp=12.0)
        _eye_v8(rexy, f, "shock", yaw=12.0, pitch=-8.0)
        _key_camera(cam, focus, f, (_lerp(0.32, -1.25, ride_u), _lerp(-2.65, -2.95, ride_u), 0.68), (_lerp(0.50, bx, min(1.0, ride_u * 1.8)), by, 0.44 + flip_z * 0.5), lens_mm=_lerp(38.0, 34.0, ride_u), fstop=3.4)

    # --- S08_RexyEyePopChase ---
    sh = shots["S08_RexyEyePopChase"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool[14:26]:
        _set_vis_recursive(st, True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        _key_obj(skate["root"], f, loc=(_lerp(-1.75, -2.35, su), -0.58, 0.0), rot_deg=(0, 0, -90.0))
        _kc(c_blue_skate, f, 1.0)
        _kc(c_apple_blue, f, 1.0)
        chase_u = _smootherstep(max(0.0, (u - 0.36) / 0.64))
        rx = _lerp(-0.45, -1.25, chase_u)
        if u < 0.36:
            _, h_roll, h_yaw = _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.22 * math.sin((u / 0.36) * math.pi))
        else:
            _, h_roll, h_yaw = _pose_rexy_natural_ik_v8(rexy["rig"], f, chase_u * math.pi * 4.0, stride_y=0.22, lift_z=0.16)
        _key_obj(rexy["rig"], f, loc=(rx, 0.35, 0.0), rot_deg=(0, 0, _lerp(18.0, -35.0, min(1.0, u * 1.4))))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=12.0, neck_pitch=4.0, head_pitch=0.0, jaw_open=30.0 + 5.0 * math.sin(t_s * 14.0), arm_pitch=20.0, arm_wiggle=14.0, tail_amp=15.0, tail_freq=7.8, hips_roll=h_roll, hips_yaw=h_yaw)
        eye_pop_on = 0.05 <= u <= 0.40
        _set_vis_recursive(rexy["eye_pops"]["L"], eye_pop_on, f)
        _set_vis_recursive(rexy["eye_pops"]["R"], eye_pop_on, f)
        for et in ("L", "R"):
            _set_vis_recursive(rexy["eyes_3d"][et]["sock"], not eye_pop_on, f)
        if eye_pop_on:
            pe = math.sin(((u - 0.05) / 0.35) * math.pi)
            for et in ("L", "R"):
                _key_obj(rexy["eye_pops"][et], f, scale=(1.0 + 0.20 * pe, 1.0 + 0.65 * pe, 1.0 + 0.20 * pe))
        else:
            _eye_v8(rexy, f, "angry", yaw=8.0, pitch=-6.0, allow_blink=False)
        _set_vis_recursive(mark_e, u >= 0.36, f)
        if u >= 0.36:
            _key_obj(mark_e, f, loc=(rx, -0.45, 1.85 + 0.06 * math.sin(t_s * 12.0)), rot_deg=(0, 0, 0))
        for idx_s, st in enumerate(stud_pool[14:26]):
            sp = (u * 2.2 + idx_s * 0.16) % 1.0
            ang = idx_s * 0.52 + t_s * 2.4
            _key_obj(st, f, loc=(rx + 0.28 * sp * math.cos(ang), 0.15 + 0.24 * sp * math.sin(ang), 1.45 + 0.45 * sp), rot_deg=(sp * 300, 0, idx_s * 45))
        _key_camera(cam, focus, f, _lerp3((-0.25, -4.15, 1.25), (-0.85, -4.35, 1.18), su), (rx - 0.45, -0.45, 0.96), lens_mm=34.0, fstop=3.6)

    _set_vis_recursive(rexy["eye_pops"]["L"], False, f1)
    _set_vis_recursive(rexy["eye_pops"]["R"], False, f1)
    for et in ("L", "R"):
        _set_vis_recursive(rexy["eyes_3d"][et]["sock"], True, f1)
    _set_vis_recursive(mark_e, False, f1)
    for st in stud_pool[14:26]:
        _set_vis_recursive(st, False, f1)
    _set_v7_lighting_mood(lrig, "daylight", shots["S09_MeteorSkyPanic"]["start_frame"] - 1)
    _key_fx_light(fx_light, shots["S09_MeteorSkyPanic"]["start_frame"] - 1, (0.0, 0.0, 3.0), 0.0)

    # --- S09_MeteorSkyPanic ---
    sh = shots["S09_MeteorSkyPanic"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(meteor["root"], True, f0)
    _key_obj(meteor["shell_l"], f0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    _key_obj(meteor["shell_r"], f0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        _set_v7_lighting_mood(lrig, "soft_spark" if (0.08 <= u <= 0.16) else "meteor_dusk", f)
        m_pos = _lerp3((1.35, 1.65, 4.35), (0.85, -0.35, 1.05), u ** 1.15)
        _key_obj(meteor["root"], f, loc=m_pos, rot_deg=(24.0 + u * 65.0, -22.0, u * 220.0), scale=(1.25, 1.25, 1.25))
        _key_fx_light(fx_light, f, (m_pos[0], m_pos[1] - 0.35, m_pos[2] - 0.2), 420.0 + 90.0 * math.sin(t_s * 18.0))
        for fi, fst in enumerate(meteor["fire_studs"]):
            _key_obj(fst, f, scale=(1.0, 1.0, 1.0 + 0.32 * math.sin(t_s * 22.0 + fi)))
        shiver = 2.5 * math.sin(t_s * 28.0)
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.25)
        _key_obj(rexy["rig"], f, loc=(-0.75, 0.20, 0.0), rot_deg=(0, 0, -22.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=-14.0, neck_pitch=-20.0, head_pitch=-16.0 + shiver, jaw_open=30.0, tail_amp=11.0)
        _eye_v8(rexy, f, "shock", yaw=10.0, pitch=24.0, allow_blink=False)
        _kc(c_blue_skate, f, 0.0)
        _kc(c_apple_blue, f, 1.0)
        _key_obj(skate["root"], f, loc=(0.45, -1.05, 0.0), rot_deg=(0, 0, -72.0))
        _key_obj(blue["root"], f, loc=(0.45, -0.58, 0.0), rot_deg=(0, 0, 18.0))
        _pose_blue_29bone(blue["rig"], f, t_s, mode="panic", head_pitch=-26.0 + shiver)
        _eye_v8(blue, f, "shock", yaw=0.0, pitch=26.0, allow_blink=False)
        _key_camera(cam, focus, f, _lerp3((-0.10, -4.15, 1.02), (0.05, -3.95, 1.05), su), _lerp3((0.20, 0.20, 2.25), (0.0, -0.25, 1.18), su), lens_mm=32.0, fstop=4.0)

    # --- S10_ImpactRangerCOD ---
    sh = shots["S10_ImpactRangerCOD"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(courier["root"], True, f0)
    for st in stud_pool[20:34]:
        _set_vis_recursive(st, True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        _set_v7_lighting_mood(lrig, "soft_spark" if u < 0.14 else "daylight", f)
        _key_fx_light(fx_light, f, (0.85, -0.35, 0.65), max(0.0, 580.0 * (1.0 - u * 4.5)))
        _key_obj(meteor["root"], f, loc=(0.85, -0.35, 0.30), rot_deg=(0, 0, 0), scale=(1.05, 1.05, 1.05))
        sp = _smootherstep(min(1.0, u * 2.5))
        _key_obj(meteor["shell_l"], f, loc=(-0.78 * sp, 0.25 * sp, -0.08 * sp), rot_deg=(0, -68.0 * sp, 18.0 * sp))
        _key_obj(meteor["shell_r"], f, loc=( 0.78 * sp, 0.25 * sp, -0.08 * sp), rot_deg=(0,  68.0 * sp, -18.0 * sp))
        for fst in meteor["fire_studs"]:
            _key_obj(fst, f, scale=(max(0.01, 1.0 - sp * 1.4),) * 3)
        cu = _ease_out_back(min(1.0, max(0.0, (u - 0.12) / 0.38)))
        _key_obj(courier["root"], f, loc=(0.85, -0.35, 0.0), rot_deg=(0, 0, _lerp(-15.0, 12.0, su)), scale=(max(0.01, cu),) * 3)
        _key_obj(courier["arm_l"], f, rot_deg=(-78.0 + 4.0 * math.sin(t_s * 6.0), 0, 0))
        _key_obj(courier["arm_r"], f, rot_deg=(-78.0 + 4.0 * math.sin(t_s * 6.0), 0, 0))
        _kc(c_blue_skate, f, 0.0)
        _kc(c_apple_blue, f, 1.0)
        _key_obj(blue["root"], f, loc=(-0.18, -0.78, 0.0), rot_deg=(0, 0, 56.0))
        _pose_blue_29bone(blue["rig"], f, t_s, mode="idle", head_yaw=14.0)
        _eye_v8(blue, f, "shock", yaw=10.0)
        _key_obj(skate["root"], f, loc=(-0.45, -1.25, 0.0), rot_deg=(0, 0, -72.0))
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.14)
        _key_obj(rexy["rig"], f, loc=(-1.45, 0.20, 0.0), rot_deg=(0, 0, 74.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=7.0, neck_pitch=8.0, head_pitch=8.0, jaw_open=16.0, tail_amp=8.0)
        _eye_v8(rexy, f, "confused", yaw=10.0, pitch=-16.0)
        for idx_s, st in enumerate(stud_pool[20:34]):
            ang = idx_s * (2.0 * math.pi / 14.0)
            rad = 0.28 + 1.35 * su
            _key_obj(st, f, loc=(0.85 + rad * math.cos(ang), -0.35 + rad * math.sin(ang), max(0.02, 0.36 * math.sin(min(1.0, u * 1.4) * math.pi))), rot_deg=(su * 420, idx_s * 30, 0))
        _key_camera(cam, focus, f, _lerp3((0.62, -2.55, 0.80), (0.82, -1.95, 0.58), su), _lerp3((0.72, -0.35, 0.52), (0.85, -0.35, 0.42), su), lens_mm=_lerp(40.0, 48.0, su), fstop=3.2)
    _set_vis_recursive(meteor["root"], False, f1)
    for st in stud_pool[20:34]:
        _set_vis_recursive(st, False, f1)

    # --- S11_RobotClawsApple ---
    sh = shots["S11_RobotClawsApple"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(rexy["mech_arms"]["L"], True, f0)
    _set_vis_recursive(rexy["mech_arms"]["R"], True, f0)
    grab_f = f0 + int((f1 - f0) * 0.46)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        pop_m = _ease_out_back(min(1.0, u / 0.25))
        for tag in ("L", "R"):
            _key_obj(rexy["mech_arms"][tag], f, scale=(max(0.01, pop_m),) * 3)
        if f < grab_f:
            gu = _smootherstep(u / 0.46)
            arm_p, sp_p = _lerp(18.0, 48.0, gu), _lerp(10.0, 18.0, gu)
            _kc(c_apple_blue, f, 1.0)
            _kc(c_apple_rexy, f, 0.0)
        else:
            vu = _smootherstep((u - 0.46) / 0.54)
            arm_p, sp_p = _lerp(48.0, -34.0, vu), _lerp(18.0, -10.0, vu)
            _kc(c_apple_blue, f, 0.0)
            _kc(c_apple_rexy, f, 1.0)
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.14)
        _key_obj(rexy["rig"], f, loc=(-0.75, -0.10, 0.0), rot_deg=(0, 0, 48.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=sp_p, neck_pitch=-6.0, head_pitch=-4.0, jaw_open=20.0, arm_pitch=arm_p, arm_wiggle=6.0, tail_amp=14.0)
        _eye_v8(rexy, f, "fierce", yaw=4.0, pitch=-4.0)
        _key_obj(blue["root"], f, loc=(0.55, -0.58, 0.0), rot_deg=(0, 0, -56.0))
        _pose_blue_29bone(blue["rig"], f, t_s, mode="panic" if f >= grab_f else "idle", head_yaw=22.0)
        _eye_v8(blue, f, "shock" if f >= grab_f else "smug", yaw=14.0)
        _key_obj(courier["root"], f, loc=(1.15, -0.15, 0.0), rot_deg=(0, 0, 22.0), scale=(1, 1, 1))
        _key_camera(cam, focus, f, _lerp3((-0.10, -3.45, 1.12), (-0.38, -3.25, 1.22), su), _lerp3((-0.10, -0.45, 0.88), (-0.25, -0.50, 0.98), su), lens_mm=36.0, fstop=3.4)

    # --- S12_BukitRisesYawn ---
    sh = shots["S12_BukitRisesYawn"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    _set_vis_recursive(bukit["root"], True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        rumble = 0.04 * math.sin(t_s * 34.0) * (1.0 - 0.5 * su)
        _key_obj(bukit["root"], f, loc=(0.20 + rumble, 1.85, _lerp(-2.85, 0.0, su)), rot_deg=(0, 0, -26.0))
        _key_bone(bukit["rig"], "Neck", f, rot_deg=(_lerp(24.0, 6.0, su), 0.0, 10.0 * math.sin(t_s * 3.0)))
        _key_bone(bukit["rig"], "Head", f, rot_deg=(_lerp(18.0, -4.0, su), 0.0, -12.0 * su))
        for ti in range(1, 6):
            _key_bone(bukit["rig"], f"Tail{ti}", f, rot_deg=(0.0, 0.0, 8.0 * math.sin(t_s * 2.5 - ti * 0.5)))
        _eye_v8(bukit, f, "shock" if u > 0.55 else "alert", yaw=-12.0, pitch=10.0)
        _key_obj(world["plateau_root"], f, loc=(rumble * 0.6, 0.0, _lerp(0.0, 0.12, su)), rot_deg=(1.8 * math.sin(t_s * 14.0), 1.4 * math.cos(t_s * 12.0), 0.0))
        _pose_rexy_natural_ik_v8(rexy["rig"], f, 0.0, stride_y=0.0, crouch=0.22)
        _key_obj(rexy["rig"], f, loc=(-0.75, -0.10, 0.0), rot_deg=(0, 0, 24.0))
        _pose_rexy_spine_head_tail(rexy["rig"], f, t_s, spine_pitch=-8.0, neck_pitch=-14.0, head_pitch=-12.0, jaw_open=26.0, arm_pitch=-30.0, tail_amp=14.0)
        _eye_v8(rexy, f, "shock", yaw=0.0, pitch=20.0, allow_blink=False)
        _kc(c_apple_rexy, f, 1.0)
        _pose_blue_29bone(blue["rig"], f, t_s, mode="panic", head_pitch=-22.0)
        _eye_v8(blue, f, "shock", yaw=0.0, pitch=24.0, allow_blink=False)
        _key_camera(cam, focus, f, _lerp3((-0.42, -4.00, 1.35), (0.65, -8.40, 2.65), su), _lerp3((-0.10, -0.10, 1.25), (0.10, 0.85, 2.35), su), lens_mm=_lerp(34.0, 22.0, su), fstop=4.8)

    # --- S13_MegaSneezeFinale ---
    sh = shots["S13_MegaSneezeFinale"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for st in stud_pool:
        _set_vis_recursive(st, True, f0)
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s, su = f / float(FPS), _smootherstep(u)
        if u < 0.28:
            iu = _smootherstep(u / 0.28)
            _key_bone(bukit["rig"], "Neck", f, rot_deg=(_lerp(6.0, -8.0, iu), 0.0, 0.0))
            _key_bone(bukit["rig"], "Head", f, rot_deg=(_lerp(-4.0, -14.0, iu), 0.0, -12.0))
            _eye_v8(bukit, f, "blink", allow_blink=False)
            launch_u = 0.0
        else:
            launch_u = _smootherstep((u - 0.28) / 0.72)
            whip = _ease_out_back(min(1.0, (u - 0.28) * 3.5))
            _key_bone(bukit["rig"], "Neck", f, rot_deg=(_lerp(-8.0, 38.0, min(1.0, whip)), 0.0, 0.0))
            _key_bone(bukit["rig"], "Head", f, rot_deg=(_lerp(-14.0, 34.0, min(1.0, whip)), 0.0, 0.0))
            _eye_v8(bukit, f, "shock", allow_blink=False)
        _key_obj(bukit["root"], f, loc=(0.20, 1.85, 0.0), rot_deg=(0, 0, -26.0))
        _key_obj(world["plateau_root"], f, loc=(0.0, 0.0, 0.12 * (1.0 - launch_u)), rot_deg=(0, 0, 0))
        if launch_u > 0.0:
            _kc(c_apple_rexy, f, 0.0)
            _kc(c_apple_blue, f, 0.0)
            _kc(c_blue_skate, f, 0.0)
            arc = math.sin(launch_u * math.pi * 0.85)
            _key_obj(rexy["rig"], f, loc=(-0.75 - 2.6 * launch_u, -0.10 - 1.4 * launch_u, 4.4 * arc), rot_deg=(launch_u * 280.0, launch_u * 180.0, 24.0 + launch_u * 240.0))
            _key_obj(blue["root"], f, loc=(0.55 + 2.8 * launch_u, -0.58 - 1.2 * launch_u, 4.8 * arc), rot_deg=(-launch_u * 320.0, launch_u * 220.0, -56.0 - launch_u * 280.0))
            _key_obj(courier["root"], f, loc=(1.15 + 1.8 * launch_u, -0.15 - 1.8 * launch_u, 3.8 * arc), rot_deg=(launch_u * 240.0, -launch_u * 190.0, launch_u * 310.0))
            _key_obj(apple, f, loc=(-0.15, -0.75 - 1.5 * launch_u, 1.25 + 4.9 * arc), rot_deg=(launch_u * 480.0, launch_u * 360.0, 0.0))
            _key_obj(skate["root"], f, loc=(0.45 + 1.6 * launch_u, -1.05 - 1.4 * launch_u, 3.6 * arc), rot_deg=(launch_u * 420.0, launch_u * 520.0, -72.0))
        for idx_s, st in enumerate(stud_pool):
            ang = idx_s * (2.0 * math.pi / len(stud_pool))
            rad = 0.4 + 4.2 * launch_u * (0.5 + (idx_s % 5) * 0.14)
            sz = max(0.02, 0.6 + 4.2 * launch_u * (0.6 + (idx_s % 4) * 0.15) - 1.6 * (launch_u ** 2))
            _key_obj(st, f, loc=(rad * math.cos(ang), -0.3 + rad * math.sin(ang), sz), rot_deg=(launch_u * 520, idx_s * 40, launch_u * 360))
        _key_camera(cam, focus, f, _lerp3((0.65, -8.40, 2.65), (0.85, -9.20, 3.10), su), _lerp3((0.10, 0.85, 2.35), (0.0, 0.10, 2.65), su), lens_mm=22.0, fstop=5.0)

    _finalize_curves_v6()
    out_blend = save_path or (SCENES_DIR / "master_lego_dino_v8.blend")
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    print(f"SAVED V8 PARTED LEGO + EXT WORLD BLEND: {out_blend} (frames={total_frames}, rexy_bones={rexy['bone_count']}, blue_bones={blue['bone_count']}, bukit_bones={bukit['bone_count']})", flush=True)
    return out_blend


if __name__ == "__main__":
    build_v8_master_blend()
