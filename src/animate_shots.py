"""9-Shot Stop-Motion Choreography (S01-S09) in Blender 5.3 Slotted Actions + Stage 2 9-Shot QA Grid."""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import bpy
from bpy_extras import anim_utils
from mathutils import Vector

from src.config import DATA_DIR, FPS, P, PLATE_H, QA_DIR, SCENES_DIR
from src.lego_bricks import clear_mesh_cache
from src.lego_characters import _set_vis_recursive, build_all_characters_and_props, set_trex_expression
from src.lego_materials import clear_material_cache
from src.lego_world import build_world
from src.scene_setup import configure_cycles_optix, point_camera_at, set_sky_mood, setup_lighting_and_sky


def _set_all_fcurves_constant(id_block) -> None:
    """Force every keyframe in a Blender 5.3 slotted action channelbag to CONSTANT."""
    ad = getattr(id_block, "animation_data", None)
    if ad is None or ad.action is None or ad.action_slot is None:
        return
    cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
    for fc in cb.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def key_stepped(obj, data_path: str, frame: int) -> None:
    """Insert a stepped (CONSTANT) keyframe using Blender 5.3 slotted actions."""
    obj.keyframe_insert(data_path=data_path, frame=frame)


def key_smooth(obj, data_path: str, frame: int) -> None:
    """Insert a per-frame camera keyframe (evaluated cleanly at 24fps)."""
    obj.keyframe_insert(data_path=data_path, frame=frame)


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


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


def _smootherstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _key_camera(
    cam: bpy.types.Object,
    focus: bpy.types.Object,
    frame: int,
    cam_loc: tuple[float, float, float],
    tgt_loc: tuple[float, float, float],
    lens_mm: float = 42.0,
    fstop: float = 3.8,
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


def _step_frames(start_f: int, end_f: int) -> list[int]:
    return list(range(start_f, end_f, 2))


def animate_full_movie(timeline_path: Path, save_blend_path: Path) -> dict:
    """Build the master 100% LEGO scene, choreograph all 9 shots, and save master_lego_dino.blend."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    configure_cycles_optix(scene, samples=36)
    light_rig = setup_lighting_and_sky(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]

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

    # Remember initial falling leaf positions & cloud positions
    leaf_starts = [tuple(lf.location) for lf in world["falling_leaves"]]
    ripple_starts = [tuple(rp.location) for rp in world["stream_ripples"]]
    cloud_starts = [tuple(cl.location) for cl in world["clouds"]]

    rng = random.Random(2026)

    # --- GLOBAL AMBIENT STOP-MOTION ANIMATION (all shots, stepped every 2 frames) ---
    for f in range(0, total_frames, 2):
        t_s = f / float(FPS)
        # 1. Brick clouds drift lazily across sky
        for ci, cl in enumerate(world["clouds"]):
            cx, cy, cz = cloud_starts[ci]
            drift = (t_s * (0.08 + 0.02 * (ci % 3))) * (1.0 if ci % 2 == 0 else -1.0)
            bob = 0.04 * math.sin(t_s * 1.1 + ci)
            _key_pose(cl, f, loc=(cx + drift, cy, cz + bob))
        # 2. Translucent water ripple studs step up/down & snap-rotate 90°!
        for ri, rp in enumerate(world["stream_ripples"]):
            rx, ry, rz = ripple_starts[ri]
            dz = 0.014 if ((f // 4 + ri) % 2 == 0) else 0.0
            rz_deg = ((f // 6 + ri) % 4) * 90.0
            _key_pose(rp, f, loc=(rx, ry, rz + dz), rot_deg=(0, 0, rz_deg))
        # 3. Butterflies flutter in stepped arcs over meadow flowers
        for fi, bf in enumerate(butterflies):
            ang = t_s * 1.6 + fi * math.pi
            bx = -0.85 + fi * 1.65 + 0.28 * math.cos(ang)
            by = 0.35 + 0.22 * math.sin(ang * 1.5)
            bz = 0.58 + 0.14 * math.sin(ang * 2.3)
            flap = 42.0 if ((f // 2) % 2 == 0) else -28.0
            _key_pose(bf["root"], f, loc=(bx, by, bz), rot_deg=(0, 0, math.degrees(ang) + 90))
            _key_pose(bf["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(bf["wing_r"], f, rot_deg=(0, -flap, 0))

    # --- DEFAULT INITIAL STATE AT FRAME 0 ---
    set_sky_mood(light_rig, "daylight", frame=0)
    _key_pose(plateau, 0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    # Hide BUKIT-SAURUS colossal legs during S01-S07 (underground pocket) and reveal in S08 when rising!
    for li, leg in enumerate(bs["legs"]):
        _set_vis_recursive(leg, False, frame=0)
        _key_pose(leg, 0, rot_deg=(0, 0, 0))
    _key_pose(bs["neck"], 0, loc=(1.10, -0.70, -0.95), rot_deg=(0, 0, 12))
    _key_pose(bs["head"], 0, rot_deg=(0, 0, -55))
    _key_pose(bs["jaw"], 0, rot_deg=(0, 0, 0))
    _key_pose(bs["eyelid_l"], 0, loc=tuple(bs["eyelid_l"].location))
    _key_pose(bs["eyelid_r"], 0, loc=tuple(bs["eyelid_r"].location))
    _key_pose(bs["tail"], 0, rot_deg=(0, 0, 0))

    # Hide inactive props at frame 0
    for obj in [
        trex["claw_l"], trex["claw_r"], trex["eye_pop_l"], trex["eye_pop_r"],
        chicken["root"], skate["root"], noob["root"], cod_box,
        meteor["root"], mark_q, mark_e, *stud_pool,
    ]:
        _set_vis_recursive(obj, False, frame=0)
    _set_vis_recursive(apple, True, frame=0)
    _key_pose(apple, 0, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
    _key_pose(frog["root"], 0, loc=(frog_x, frog_y, frog_z), rot_deg=(0, 0, -35))

    # =========================================================================
    # S01: HOOK ROAR — Frame 0 mid-roar! Falling brick leaves & fleeing birds!
    # =========================================================================
    s1 = shots["S01"]
    s1_0, s1_1 = s1["start_frame"], s1["end_frame"]
    set_trex_expression(trex, "fierce", frame=s1_0)
    for bi, b in enumerate(birds):
        _set_vis_recursive(b["root"], True, frame=s1_0)

    for f in _step_frames(s1_0, s1_1):
        u = (f - s1_0) / max(1, s1_1 - s1_0 - 1)
        roar_wave = math.sin(u * math.pi * 6.0)
        # Dramatic low-angle hero camera slowly stepping in closer!
        cam_p = _lerp3((-0.45, -2.55, 0.72), (-0.30, -2.25, 0.80), u)
        tgt_p = (-0.18, -0.10, 0.90)
        _key_camera(cam, focus, f, cam_p, tgt_p, lens_mm=38.0 + u * 4.0, fstop=3.4, roll_deg=-2.5 * math.sin(u * math.pi))

        # T-Rex stomped hero stance roaring dramatically (slight 3/4 yaw & balanced pitch so fierce eyes stay clearly visible!)
        _key_pose(trex["root"], f, loc=(-0.22, -0.10, 0.0), rot_deg=(0, 0, -18.0))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H + 0.02 * abs(roar_wave)), rot_deg=(-4.0 - 2.5 * roar_wave, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(-4.0 - 3.0 * roar_wave, 0, 4.0 * roar_wave))
        _key_pose(trex["head"], f, rot_deg=(-4.0 - 3.5 * roar_wave, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(36.0 + 7.0 * roar_wave, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-25.0 + 18.0 * roar_wave, 0, 10.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-25.0 - 18.0 * roar_wave, 0, -10.0))
        _key_pose(trex["leg_l"], f, rot_deg=(0, 0, 0))
        _key_pose(trex["leg_r"], f, rot_deg=(0, 0, 0))
        for ti, tseg in enumerate(trex["tail_segs"]):
            _key_pose(tseg, f, rot_deg=(0, 0, (12.0 + ti * 5.0) * math.sin(u * 10.0 - ti * 0.7)))

        # 10 detachable brick leaves shaking loose & tumbling to meadow!
        for li, lf in enumerate(world["falling_leaves"]):
            lx, ly, lz = leaf_starts[li]
            drop_u = max(0.0, (u - 0.12 - (li % 4) * 0.06) / 0.72)
            if drop_u > 0.0:
                t_d = min(1.0, drop_u)
                nz = max(0.04, lz * (1.0 - t_d ** 1.6))
                sway = 0.25 * math.sin(t_d * 9.0 + li)
                _key_pose(lf, f, loc=(lx + sway, ly + 0.12 * t_d, nz), rot_deg=(t_d * 340.0, t_d * 180.0, li * 36.0))
            else:
                _key_pose(lf, f, loc=(lx, ly, lz), rot_deg=(0, 0, li * 36.0))

        # 2 LEGO birds startled off branch & flapping wildly away!
        for bi, b in enumerate(birds):
            bu = max(0.0, (u - 0.14 - bi * 0.06) / 0.75)
            bx = perch_x + bi * 0.16 + bu * (2.6 + bi * 0.5)
            by = perch_y + bu * 0.8
            bz = perch_z + bu * (1.5 + bi * 0.3) + 0.12 * math.sin(bu * 16.0)
            flap = 55.0 if ((f // 2 + bi) % 2 == 0) else -45.0
            _key_pose(b["root"], f, loc=(bx, by, bz), rot_deg=(-18.0 * min(1.0, bu * 3), 0, -65.0))
            _key_pose(b["wing_l"], f, rot_deg=(0, flap, 0))
            _key_pose(b["wing_r"], f, rot_deg=(0, -flap, 0))

    # Hide fled birds after S01
    for b in birds:
        _set_vis_recursive(b["root"], False, frame=s1_1)

    # =========================================================================
    # S02: TINY-ARM FAIL — Stomps toward glossy Apple, arms 2 studs too short!
    # =========================================================================
    s2 = shots["S02"]
    s2_0, s2_1 = s2["start_frame"], s2["end_frame"]
    # Activate dust studs [0..7] for S02 footsteps
    for st in stud_pool[:8]:
        _set_vis_recursive(st, True, frame=s2_0)

    for f in _step_frames(s2_0, s2_1):
        u = (f - s2_0) / max(1, s2_1 - s2_0 - 1)
        _key_camera(cam, focus, f, (0.12, -2.98, 0.94), (0.18, -0.08, 0.64), lens_mm=38.0, fstop=3.8)

        if u < 0.36:
            # Proud heavy stomps approaching Apple Pedestal (x = -0.58 -> -0.06, facing +X toward apple!)
            wu = u / 0.36
            tx = _lerp(-0.58, -0.06, wu)
            step_ph = math.sin(wu * math.pi * 4.0)
            _key_pose(trex["root"], f, loc=(tx, -0.08, 0.04 * abs(step_ph)), rot_deg=(0, 0, 82.0))
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(8.0, 0, 0))
            _key_pose(trex["neck"], f, rot_deg=(6.0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(12.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(8.0, 0, 0))
            _key_pose(trex["leg_l"], f, rot_deg=(24.0 * step_ph, 0, 0))
            _key_pose(trex["leg_r"], f, rot_deg=(-24.0 * step_ph, 0, 0))
            _key_pose(trex["arm_l"], f, rot_deg=(18.0, 0, 0))
            _key_pose(trex["arm_r"], f, rot_deg=(18.0, 0, 0))
            set_trex_expression(trex, "fierce", frame=f)
            _set_vis_recursive(mark_q, False, frame=f)
            # Footstep dust studs popping around feet
            for si in range(8):
                ang = si * (2.0 * math.pi / 8.0)
                hop = abs(math.sin(wu * math.pi * 4.0 + si * 0.4))
                _key_pose(stud_pool[si], f, loc=(tx + 0.25 * math.cos(ang), -0.08 + 0.22 * math.sin(ang), 0.02 + 0.16 * hop), rot_deg=(f * 20, f * 15, si * 40))
        else:
            # REALIZATION! Arms are hilariously 2 studs short -> leans & hops desperately!
            ru = (u - 0.36) / 0.64
            hop = abs(math.sin(ru * math.pi * 5.0)) if ru > 0.25 else 0.0
            reach_wiggle = math.sin(ru * math.pi * 12.0)
            _key_pose(trex["root"], f, loc=(-0.06, -0.08, 0.14 * hop), rot_deg=(0, 0, 82.0))
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(30.0 + 6.0 * hop, 0, 0))
            _key_pose(trex["neck"], f, rot_deg=(14.0, 0, 8.0 * reach_wiggle))
            _key_pose(trex["head"], f, rot_deg=(6.0, 12.0 * reach_wiggle, -14.0 if ru > 0.4 else 0.0))
            _key_pose(trex["jaw"], f, rot_deg=(16.0 + 8.0 * hop, 0, 0))
            _key_pose(trex["leg_l"], f, rot_deg=(-12.0 * hop, 0, 0))
            _key_pose(trex["leg_r"], f, rot_deg=(-12.0 * hop, 0, 0))
            # Tiny 2-stud arms flailing frantically!
            _key_pose(trex["arm_l"], f, rot_deg=(45.0 + 28.0 * reach_wiggle, 0, 12.0))
            _key_pose(trex["arm_r"], f, rot_deg=(45.0 - 28.0 * reach_wiggle, 0, -12.0))
            set_trex_expression(trex, "confused", frame=f)
            # 3D yellow LEGO "?" sign pops cleanly above T-Rex's head!
            _set_vis_recursive(mark_q, True, frame=f)
            _key_pose(mark_q, f, loc=(-0.02, -0.08, 1.24 + 0.06 * math.sin(ru * 12.0)), rot_deg=(0, 0, ru * 240.0))
            for si in range(8):
                _key_pose(stud_pool[si], f, loc=(0, 0, -1.5))

    _set_vis_recursive(mark_q, False, frame=s2_1)
    for st in stud_pool[:8]:
        _set_vis_recursive(st, False, frame=s2_1)

    # =========================================================================
    # S03: AYAM LEGO HEIST + LOOSE TOOTH FALLS OUT!
    # =========================================================================
    s3 = shots["S03"]
    s3_0, s3_1 = s3["start_frame"], s3["end_frame"]
    _set_vis_recursive(chicken["root"], True, frame=s3_0)
    tooth_orig_loc = tuple(trex["loose_tooth"].location)
    tooth_orig_rot = tuple(math.degrees(a) for a in trex["loose_tooth"].rotation_euler)

    for f in _step_frames(s3_0, s3_1):
        u = (f - s3_0) / max(1, s3_1 - s3_0 - 1)
        _key_camera(cam, focus, f, (0.40, -2.58, 0.76), (0.34, -0.08, 0.56), lens_mm=40.0, fstop=3.6)

        # Chicken strolls casually from right (x=1.28 -> 0.82), unbothered!
        if u < 0.35:
            cu = u / 0.35
            cx = _lerp(1.28, 0.86, cu)
            waddle = math.sin(cu * math.pi * 6.0)
            _key_pose(chicken["root"], f, loc=(cx, -0.08, 0.02 * abs(waddle)), rot_deg=(0, 6.0 * waddle, -85.0))
            _key_pose(chicken["eyebrow_smug"], f, rot_deg=(0, 0, 0))
            _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        elif u < 0.65:
            # Chicken hops onto pedestal & snatches the glossy apple!
            cu = (u - 0.35) / 0.30
            cx = _lerp(0.86, ped_x + 0.14, cu)
            cz = 0.16 * math.sin(cu * math.pi)
            _key_pose(chicken["root"], f, loc=(cx, -0.08, cz), rot_deg=(0, 0, -85.0))
            _key_pose(chicken["head"], f, rot_deg=(28.0 * math.sin(cu * math.pi), 0, 0))
            if cu > 0.55:
                _key_pose(apple, f, loc=(cx - 0.16, -0.08, cz + 0.24), rot_deg=(0, 0, 0))
            else:
                _key_pose(apple, f, loc=(ped_x, ped_y, ped_z), rot_deg=(0, 0, 0))
        else:
            # Chicken turns smugly toward camera holding apple & tilts black unibrow!
            cu = (u - 0.65) / 0.35
            _key_pose(chicken["root"], f, loc=(ped_x + 0.14, -0.08, 0.0), rot_deg=(0, 0, _lerp(-85.0, -18.0, min(1.0, cu * 2.0))))
            _key_pose(chicken["head"], f, rot_deg=(0, 0, 0))
            _key_pose(chicken["eyebrow_smug"], f, rot_deg=(0, -18.0, 0))
            _key_pose(chicken["wing_l"], f, rot_deg=(0, 0, -30.0))
            _key_pose(chicken["wing_r"], f, rot_deg=(0, 0, 30.0))
            _key_pose(apple, f, loc=(ped_x + 0.08, -0.26, 0.22), rot_deg=(0, 0, 0))

        # T-Rex roars furiously at chicken (0..0.38) -> LOOSE TOOTH pops out & bounces onto grass!
        _key_pose(trex["root"], f, loc=(-0.06, -0.08, 0.0), rot_deg=(0, 0, 82.0))
        if u < 0.38:
            set_trex_expression(trex, "fierce", frame=f)
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(24.0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(10.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(38.0, 0, 0))
        else:
            set_trex_expression(trex, "shock", frame=f)
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(16.0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(18.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(22.0, 0, 0))

        # Animate loose_tooth detaching in local head space at u=0.22 (clamped cleanly above grass z>=0.03m!)
        if u < 0.22:
            _key_pose(trex["loose_tooth"], f, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)
        else:
            tu = min(1.0, (u - 0.22) / 0.40)
            tx_l = tooth_orig_loc[0]
            ty_l = tooth_orig_loc[1] - 0.36 * tu
            tz_l = tooth_orig_loc[2] + 0.14 * math.sin(tu * math.pi) - 0.56 * (tu ** 1.4)
            trex["loose_tooth"].location = Vector((tx_l, ty_l, tz_l))
            bpy.context.view_layer.update()
            # Clamp in world space so tooth never sinks below z=0.03m meadow grass!
            wpos = trex["loose_tooth"].matrix_world.translation.copy()
            if wpos.z < 0.03:
                wpos.z = 0.03
                loc_clamped = trex["head"].matrix_world.inverted() @ wpos
                tx_l, ty_l, tz_l = loc_clamped.x, loc_clamped.y, loc_clamped.z
            _key_pose(trex["loose_tooth"], f, loc=(tx_l, ty_l, tz_l), rot_deg=(180 + tu * 420, tu * 220, 0))

    # Restore loose tooth cleanly for subsequent shots
    _key_pose(trex["loose_tooth"], s3_1, loc=tooth_orig_loc, rot_deg=tooth_orig_rot)

    # =========================================================================
    # S04: SNAP-BUILD SKATEBOARD ESCAPE! (Smooth 24fps Tracking Camera!)
    # =========================================================================
    s4 = shots["S04"]
    s4_0, s4_1 = s4["start_frame"], s4["end_frame"]
    _set_vis_recursive(skate["root"], True, frame=s4_0)
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, True, frame=s4_0)

    # Pre-generate deterministic scattered offsets for the 12 skateboard snap-build parts
    part_scatters = [
        (rng.uniform(-0.65, 0.65), rng.uniform(-0.55, 0.55), rng.uniform(0.05, 0.48), rng.uniform(-180, 180))
        for _ in skate["parts"]
    ]

    # Smooth 24fps camera tracking EVERY frame in S04!
    for f in range(s4_0, s4_1):
        u = (f - s4_0) / max(1, s4_1 - s4_0 - 1)
        su = _smootherstep(max(0.0, (u - 0.20) / 0.80))
        cam_p = _lerp3((0.45, -2.45, 0.74), (-0.75, -2.55, 0.82), su)
        tgt_p = _lerp3((0.35, -0.10, 0.52), (-0.65, -0.15, 0.58), su)
        _key_camera(cam, focus, f, cam_p, tgt_p, lens_mm=38.0, fstop=3.8, roll_deg=-2.5 * math.sin(u * math.pi))

    # Stepped on-twos character & snap-build animation in S04!
    for f in _step_frames(s4_0, s4_1):
        u = (f - s4_0) / max(1, s4_1 - s4_0 - 1)

        if u < 0.24:
            # SNAP-BUILD! 12 skateboard parts click together under Chicken's feet!
            bu = u / 0.24
            sx_pos = 0.78
            _key_pose(skate["root"], f, loc=(sx_pos, -0.25, 0.0), rot_deg=(0, 0, -90.0))
            for pi, part in enumerate(skate["parts"]):
                aloc = tuple(part["assembled_loc"])
                arot = tuple(math.degrees(a) for a in part["assembled_rot"])
                thresh = pi / float(len(skate["parts"]))
                if bu >= thresh:
                    _key_pose(part, f, loc=aloc, rot_deg=arot)
                else:
                    dx, dy, dz, drz = part_scatters[pi]
                    _key_pose(part, f, loc=(aloc[0] + dx, aloc[1] + dy, aloc[2] + dz), rot_deg=(drz * 0.4, 0, drz))
            _key_pose(chicken["root"], f, loc=(sx_pos, -0.25, 0.14 if bu > 0.7 else 0.26), rot_deg=(0, 0, -90.0))
            _key_pose(apple, f, loc=(sx_pos - 0.18, -0.25, 0.38), rot_deg=(0, 0, 0))
        else:
            # Chicken zooms left-ward across meadow on assembled Skateboard!
            zu = (u - 0.24) / 0.76
            sx_pos = _lerp(0.78, -1.35, zu)
            _key_pose(skate["root"], f, loc=(sx_pos, -0.35, 0.0), rot_deg=(0, 0, -90.0))
            for part in skate["parts"]:
                aloc = tuple(part["assembled_loc"])
                arot = tuple(math.degrees(a) for a in part["assembled_rot"])
                if "Wheel" in part.name:
                    arot = (zu * 1080.0, arot[1], arot[2])
                _key_pose(part, f, loc=aloc, rot_deg=arot)
            lean = 12.0 * math.sin(zu * math.pi * 2.0)
            _key_pose(chicken["root"], f, loc=(sx_pos, -0.35, 0.115), rot_deg=(lean, 0, -82.0))
            _key_pose(apple, f, loc=(sx_pos - 0.16, -0.35, 0.34), rot_deg=(0, 0, 0))

        # T-Rex pops eyes out in extreme shock (0.28..0.46), then turns furious ANGRY chasing with red steam studs!
        chase_u = max(0.0, (u - 0.32) / 0.68)
        tx = _lerp(-0.08, -0.58, chase_u)
        hop = abs(math.sin(chase_u * math.pi * 6.0))
        _key_pose(trex["root"], f, loc=(tx, 0.12, 0.08 * hop), rot_deg=(0, 0, _lerp(65.0, -55.0, min(1.0, chase_u * 2.2))))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(18.0, 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(36.0, 0, 0))
        _key_pose(trex["leg_l"], f, rot_deg=(28.0 * math.sin(chase_u * 18.0), 0, 0))
        _key_pose(trex["leg_r"], f, rot_deg=(-28.0 * math.sin(chase_u * 18.0), 0, 0))

        eye_pop_active = 0.28 <= u <= 0.48
        _set_vis_recursive(trex["eye_pop_l"], eye_pop_active, frame=f)
        _set_vis_recursive(trex["eye_pop_r"], eye_pop_active, frame=f)
        if eye_pop_active:
            pop_ext = math.sin(((u - 0.28) / 0.20) * math.pi)
            _key_pose(trex["eye_pop_l"], f, loc=(1.48 * P, (-2.75 - 2.3 * pop_ext) * P, 5.55 * PLATE_H))
            _key_pose(trex["eye_pop_r"], f, loc=(-1.48 * P, (-2.75 - 2.3 * pop_ext) * P, 5.55 * PLATE_H))
            # Hide normal face eyes while popped eyes are active (zero 4-eyes overlap!)
            set_trex_expression(trex, "none", frame=f)
        else:
            set_trex_expression(trex, "angry" if u > 0.48 else "shock", frame=f)

        # Red Brick "!" sign & puffing red angry steam studs above T-Rex!
        _set_vis_recursive(mark_e, u >= 0.45, frame=f)
        if u >= 0.45:
            _key_pose(mark_e, f, loc=(tx, 0.12, 1.52 + 0.08 * hop), rot_deg=(0, 0, 0))
        for idx_s, st in enumerate(stud_pool[16:28]):
            if u >= 0.40:
                su_p = ((u - 0.40) * 2.4 + idx_s * 0.17) % 1.0
                ang = idx_s * 0.55
                _key_pose(st, f, loc=(tx + 0.28 * su_p * math.cos(ang), 0.12 + 0.22 * su_p * math.sin(ang), 1.30 + 0.55 * su_p), rot_deg=(su_p * 300, 0, idx_s * 45))
            else:
                _key_pose(st, f, loc=(0, 0, -1.5))

    _set_vis_recursive(trex["eye_pop_l"], False, frame=s4_1)
    _set_vis_recursive(trex["eye_pop_r"], False, frame=s4_1)
    _set_vis_recursive(mark_e, False, frame=s4_1)
    for st in stud_pool[16:28]:
        _set_vis_recursive(st, False, frame=s4_1)

    # =========================================================================
    # S05: METEOR DOOM — Sky turns ominous red! Flaming brick meteor descends!
    # =========================================================================
    s5 = shots["S05"]
    s5_0, s5_1 = s5["start_frame"], s5["end_frame"]
    set_sky_mood(light_rig, "meteor_doom", frame=s5_0)
    _set_vis_recursive(meteor["root"], True, frame=s5_0)
    _key_pose(meteor["shell_l"], s5_0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    _key_pose(meteor["shell_r"], s5_0, loc=(0, 0, 0), rot_deg=(0, 0, 0))
    set_trex_expression(trex, "doom", frame=s5_0)

    for f in _step_frames(s5_0, s5_1):
        u = (f - s5_0) / max(1, s5_1 - s5_0 - 1)
        # Meteor descends diagonally from behind white LEGO clouds straight toward Chicken!
        m_pos = _lerp3((2.1, 3.0, 5.8), (0.65, -0.05, 1.45), u ** 1.15)
        _key_pose(meteor["root"], f, loc=m_pos, rot_deg=(28.0, -24.0, u * 180.0), scale=(1.35, 1.35, 1.35))
        # Flicker translucent fire studs stepped!
        for fi, fst in enumerate(meteor["fire_studs"]):
            fsc = 2.1 + 0.55 * ((f // 2 + fi) % 3)
            _key_pose(fst, f, scale=(2.1, 2.1, fsc))

        if u < 0.48:
            # Sub-shot 5A: Dramatic worm's-eye close look up at giant flaming brick meteor + brick clouds!
            _key_camera(cam, focus, f, (-0.15, -2.65, 0.48), m_pos, lens_mm=44.0, fstop=4.2, roll_deg=-4.5)
        else:
            # Sub-shot 5B: Wide 3-character reaction cut — T-Rex, Chicken & Frog ALL clearly inside 9:16 frame!
            shk = 0.025 * (1 if (f // 2) % 2 == 0 else -1)
            _key_camera(cam, focus, f, (0.28 + shk, -3.55, 0.82), (0.26, 0.10, 0.56), lens_mm=31.0, fstop=4.0, roll_deg=2.0 * (1 if (f // 2) % 2 == 0 else -1))

        # Everyone frozen staring straight up at sky!
        _key_pose(trex["root"], f, loc=(-0.34, 0.05, 0.0), rot_deg=(0, 0, -14.0))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(-12.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(-26.0, 0, 0))
        _key_pose(trex["head"], f, rot_deg=(-22.0 + 4.0 * math.sin(u * 28.0), 0, 0))
        _key_pose(trex["jaw"], f, rot_deg=(34.0, 0, 0))
        _key_pose(trex["arm_l"], f, rot_deg=(-55.0, 0, 20.0))
        _key_pose(trex["arm_r"], f, rot_deg=(-55.0, 0, -20.0))

        _key_pose(skate["root"], f, loc=(0.45, -0.10, 0.0), rot_deg=(0, 0, -25.0))
        _key_pose(chicken["root"], f, loc=(0.45, -0.10, 0.115), rot_deg=(-12.0, 0, -15.0))
        _key_pose(chicken["head"], f, rot_deg=(-45.0, 0, 0))
        _key_pose(apple, f, loc=(0.36, -0.26, 0.34), rot_deg=(0, 0, 0))
        # Place Frog clearly visible on stream bank right inside the 3-character reaction frame!
        _key_pose(frog["root"], f, loc=(0.86, 0.28, 0.06), rot_deg=(-38.0, 0, -25.0))

    # =========================================================================
    # S06: TWIST #2 — Meteor smashes Chicken -> Opens -> ROBLOX NOOB PAKET COD!
    # =========================================================================
    s6 = shots["S06"]
    s6_0, s6_1 = s6["start_frame"], s6["end_frame"]
    for st in stud_pool[28:56]:
        _set_vis_recursive(st, True, frame=s6_0)
    # Deterministic radial burst vectors for 28 colorful explosion studs
    blast_dirs = [
        (rng.uniform(-1.5, 1.5), rng.uniform(-1.1, 1.2), rng.uniform(0.8, 2.2), rng.uniform(-360, 360))
        for _ in range(28)
    ]

    for f in _step_frames(s6_0, s6_1):
        u = (f - s6_0) / max(1, s6_1 - s6_0 - 1)
        shake = 0.08 * math.exp(-u * 10.0) * (1 if (f // 2) % 2 == 0 else -1)
        cam_p = _lerp3((0.28 + shake, -3.05, 0.88 + shake), (0.32, -2.35, 0.76), min(1.0, max(0.0, (u - 0.25) / 0.55)))
        _key_camera(cam, focus, f, cam_p, (0.32, -0.10, 0.56), lens_mm=40.0, fstop=3.8)

        # Meteor slams ground at x=0.65, y=-0.10, z=0.22
        _key_pose(meteor["root"], f, loc=(0.65, -0.10, 0.22), rot_deg=(0, 0, 0), scale=(1.0, 1.0, 1.0))
        _set_vis_recursive(meteor["fire_root"], u < 0.20, frame=f)

        # Chicken & Skateboard launch hilariously backward into right bush!
        cu = min(1.0, u / 0.28)
        _key_pose(chicken["root"], f, loc=(_lerp(0.65, 1.55, cu), _lerp(-0.10, 0.55, cu), 0.12 + 0.95 * math.sin(cu * math.pi)), rot_deg=(cu * 340, cu * 180, 0))
        _key_pose(skate["root"], f, loc=(_lerp(0.65, 1.75, cu), _lerp(-0.10, 0.25, cu), 0.02 + 0.65 * math.sin(cu * math.pi)), rot_deg=(cu * 240, 0, -45))
        # Apple bounces neatly right in front of T-Rex!
        au = min(1.0, u / 0.30)
        _key_pose(apple, f, loc=(_lerp(0.56, 0.02, au), _lerp(-0.26, -0.45, au), 0.42 * math.sin(au * math.pi)), rot_deg=(0, 0, au * 180))

        # 28 colorful LEGO explosion studs scatter outward & settle on ground!
        for idx_b, st in enumerate(stud_pool[28:56]):
            vx, vy, vz, vr = blast_dirs[idx_b]
            bt = min(1.0, u * 1.45)
            z_b = max(0.02, 0.25 + vz * bt - 2.3 * (bt ** 2))
            _key_pose(st, f, loc=(0.65 + vx * bt, -0.10 + vy * bt, z_b), rot_deg=(vr * bt, vr * 0.5 * bt, 0))

        if u < 0.24:
            set_sky_mood(light_rig, "meteor_doom", frame=f)
            _key_pose(meteor["shell_l"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
            _key_pose(meteor["shell_r"], f, loc=(0, 0, 0), rot_deg=(0, 0, 0))
            _set_vis_recursive(noob["root"], False, frame=f)
            _set_vis_recursive(cod_box, False, frame=f)
            set_trex_expression(trex, "shock", frame=f)
        else:
            # Meteor snaps open -> bright daylight returns -> ROBLOX NOOB steps out holding COD Box!
            set_sky_mood(light_rig, "daylight", frame=f)
            ou = min(1.0, (u - 0.24) / 0.20)
            _key_pose(meteor["shell_l"], f, loc=(0.35 * ou, 0.15 * ou, 0), rot_deg=(0, 58.0 * ou, 20.0 * ou))
            _key_pose(meteor["shell_r"], f, loc=(-0.35 * ou, 0.15 * ou, 0), rot_deg=(0, -58.0 * ou, -20.0 * ou))

            nu = min(1.0, (u - 0.28) / 0.45)
            nx = _lerp(0.65, 0.48, nu)
            ny = _lerp(-0.10, -0.45, nu)
            wlk = math.sin(nu * math.pi * 4.0) if nu < 1.0 else 0.0
            _set_vis_recursive(noob["root"], True, frame=f)
            _set_vis_recursive(cod_box, True, frame=f)
            _key_pose(noob["root"], f, loc=(nx, ny, 0.02 * abs(wlk)), rot_deg=(0, 0, _lerp(0.0, -32.0, nu)))
            _key_pose(noob["leg_l"], f, rot_deg=(22.0 * wlk, 0, 0))
            _key_pose(noob["leg_r"], f, rot_deg=(-22.0 * wlk, 0, 0))
            # Noob raises arms forward presenting brown brick COD Box!
            _key_pose(noob["arm_l"], f, rot_deg=(72.0, 0, 0))
            _key_pose(noob["arm_r"], f, rot_deg=(72.0, 0, 0))
            _key_pose(cod_box, f, loc=(nx - 0.18, ny - 0.22, 0.34), rot_deg=(0, 0, -25.0))

            set_trex_expression(trex, "confused", frame=f)
            _key_pose(trex["root"], f, loc=(-0.48, -0.05, 0.0), rot_deg=(0, 0, 62.0))
            _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(6.0, 0, 0))
            _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
            _key_pose(trex["head"], f, rot_deg=(4.0, 10.0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(12.0, 0, 0))

    # Hide meteor & blast studs after S06
    _set_vis_recursive(meteor["root"], False, frame=s6_1)
    for st in stud_pool[28:56]:
        _set_vis_recursive(st, False, frame=s6_1)

    # =========================================================================
    # S07: ROBOT CLAW SNAP-BUILD! T-Rex smugly grabs the glossy red Apple!
    # =========================================================================
    s7 = shots["S07"]
    s7_0, s7_1 = s7["start_frame"], s7["end_frame"]
    _set_vis_recursive(trex["claw_l"], True, frame=s7_0)
    _set_vis_recursive(trex["claw_r"], True, frame=s7_0)
    _set_vis_recursive(cod_box, False, frame=s7_0 + 8)

    for f in _step_frames(s7_0, s7_1):
        u = (f - s7_0) / max(1, s7_1 - s7_0 - 1)
        _key_camera(cam, focus, f, (0.04, -2.95, 0.88), (0.05, -0.18, 0.78), lens_mm=38.0, fstop=3.8)

        # T-Rex front-hero center stage!
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0))
        _key_pose(trex["body"], f, loc=(0, 0, 18 * PLATE_H), rot_deg=(-4.0, 0, 0))
        _key_pose(trex["neck"], f, rot_deg=(0, 0, 0))
        _key_pose(trex["leg_l"], f, rot_deg=(0, 0, 0))
        _key_pose(trex["leg_r"], f, rot_deg=(0, 0, 0))

        # Noob cheers from right side!
        cheer = abs(math.sin(u * math.pi * 6.0))
        _key_pose(noob["root"], f, loc=(0.72, -0.20, 0.04 * cheer), rot_deg=(0, 0, 22.0))
        _key_pose(noob["arm_l"], f, rot_deg=(145.0, 0, 15.0 * cheer))
        _key_pose(noob["arm_r"], f, rot_deg=(145.0, 0, -15.0 * cheer))

        # Snap-build + Correct +X=DOWN / -X=UP arm pitch with Apple locked directly to claw tip midpoint!
        claw_tip_l = bpy.data.objects["ClawTipIn_L"]
        claw_tip_r = bpy.data.objects["ClawTipIn_R"]

        if u < 0.28:
            sc = _lerp(0.18, 1.0, u / 0.28)
            _key_pose(trex["claw_l"], f, scale=(sc, sc, sc))
            _key_pose(trex["claw_r"], f, scale=(sc, sc, sc))
            _key_pose(trex["arm_l"], f, rot_deg=(12.0, 0, -6.0))
            _key_pose(trex["arm_r"], f, rot_deg=(12.0, 0, 6.0))
            set_trex_expression(trex, "shock", frame=f)
            _key_pose(trex["head"], f, rot_deg=(8.0, 0, 0))
            _key_pose(trex["jaw"], f, rot_deg=(18.0, 0, 0))
            _key_pose(apple, f, loc=(-0.18, -1.12, 0.02), rot_deg=(0, 0, 0))
        else:
            gu = (u - 0.28) / 0.72
            _key_pose(trex["claw_l"], f, scale=(1.0, 1.0, 1.0))
            _key_pose(trex["claw_r"], f, scale=(1.0, 1.0, 1.0))
            set_trex_expression(trex, "smug", frame=f)
            if gu < 0.42:
                # Reach DOWN (+X pitch!) straight to the red apple on the meadow!
                a_ang = _lerp(14.0, 42.0, gu / 0.42)
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -8.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 8.0))
                _key_pose(apple, f, loc=(-0.18, -1.12, 0.02), rot_deg=(0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(10.0, 0, 0))
            else:
                # Lift UP (-X pitch!) with apple LOCKED squarely between both robot pincer tips!
                lu = min(1.0, (gu - 0.42) / 0.45)
                a_ang = _lerp(42.0, -16.0, lu)
                _key_pose(trex["arm_l"], f, rot_deg=(a_ang, 0, -10.0))
                _key_pose(trex["arm_r"], f, rot_deg=(a_ang, 0, 10.0))
                bpy.context.view_layer.update()
                grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
                grip_local = plateau.matrix_world.inverted() @ grip_w
                _key_pose(apple, f, loc=(grip_local.x, grip_local.y, grip_local.z - 0.04), rot_deg=(0, 0, lu * 120))
                _key_pose(trex["head"], f, rot_deg=(-4.0, 0, 0))
                _key_pose(trex["jaw"], f, rot_deg=(28.0 * lu, 0, 0))

    # =========================================================================
    # S08: ULTIMATE TWIST — BUKIT-SAURUS RISES! (Smooth 24fps Crash Pullback!)
    # =========================================================================
    s8 = shots["S08"]
    s8_0, s8_1 = s8["start_frame"], s8["end_frame"]
    set_trex_expression(trex, "shock", frame=s8_0)
    # Reveal grounded colossal legs as BUKIT-SAURUS lifts off the canyon floor!
    for leg in bs["legs"]:
        _set_vis_recursive(leg, True, frame=s8_0)

    # Smooth 24fps crash pullback camera EVERY frame in S08 (frames feet grounded on canyon floor + head + tail!)
    for f in range(s8_0, s8_1):
        u = (f - s8_0) / max(1, s8_1 - s8_0 - 1)
        su = _smootherstep(u)
        cam_p = _lerp3((0.04, -2.95, 0.88), (1.15, -10.90, 2.95), su)
        tgt_p = _lerp3((0.05, -0.18, 0.78), (0.20, -0.35, 0.65), su)
        lens_v = _lerp(38.0, 25.5, su)
        _key_camera(cam, focus, f, cam_p, tgt_p, lens_mm=lens_v, fstop=5.0, roll_deg=1.8 * math.sin(u * math.pi * 4.0) * (1.0 - su))

    # Stepped on-twos plateau lift + BUKIT-SAURUS awakening (feet plant flush at canyon floor z=-2.17m!)
    claw_tip_l = bpy.data.objects["ClawTipIn_L"]
    claw_tip_r = bpy.data.objects["ClawTipIn_R"]
    for f in _step_frames(s8_0, s8_1):
        u = (f - s8_0) / max(1, s8_1 - s8_0 - 1)
        lift_u = _smootherstep(min(1.0, u / 0.85))
        rumble = 0.08 * (1.0 - lift_u * 0.6) * (1 if (f // 2) % 2 == 0 else -1)
        _key_pose(plateau, f, loc=(rumble, 0.0, 2.40 * lift_u), rot_deg=(2.2 * math.sin(u * math.pi * 3.0) * (1.0 - lift_u), 0, 0))

        # 4 Colossal Brick Pillar Legs stand straight down planting feet cleanly on canyon floor!
        for li, leg in enumerate(bs["legs"]):
            _key_pose(leg, f, rot_deg=(0.0, 0.0, 0.0))

        # Giant Sleepy Ankylosaurus Neck & Head extend forward & look toward camera!
        _key_pose(bs["neck"], f, loc=_lerp3((1.10, -0.70, -0.95), (1.28, -1.20, -0.45), lift_u), rot_deg=(0, 0, _lerp(12.0, -16.0, lift_u)))
        _key_pose(bs["head"], f, rot_deg=(-4.0 * lift_u, 0, _lerp(-55.0, -82.0, lift_u)))
        _key_pose(bs["jaw"], f, rot_deg=(12.0 * math.sin(lift_u * math.pi), 0, 0))
        _key_pose(bs["tail"], f, rot_deg=(0, 0, 20.0 * math.sin(u * math.pi * 2.0)))

        # T-Rex & Noob wobble in pure shock atop rising forest (apple stays gripped in robot claws!)
        wob = 10.0 * math.sin(u * 18.0)
        _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.06 * abs(math.sin(u * 16.0))), rot_deg=(0, wob, -8.0))
        _key_pose(trex["jaw"], f, rot_deg=(36.0, 0, 0))
        _key_pose(noob["root"], f, loc=(0.72, -0.20, 0.05 * abs(math.cos(u * 16.0))), rot_deg=(0, -wob, 12.0))
        bpy.context.view_layer.update()
        grip_w = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
        grip_local = plateau.matrix_world.inverted() @ grip_w
        _key_pose(apple, f, loc=(grip_local.x, grip_local.y, grip_local.z - 0.04), rot_deg=(0, 0, 0))

    # =========================================================================
    # S09: MEGA SNEEZE FINALE! Everyone blasts tumbling toward lens + Freeze Frame!
    # =========================================================================
    s9 = shots["S09"]
    s9_0, s9_1 = s9["start_frame"], s9["end_frame"]
    for st in stud_pool[56:84]:
        _set_vis_recursive(st, True, frame=s9_0)

    sneeze_vecs = [
        (rng.uniform(-1.8, 1.8), rng.uniform(-5.5, -2.5), rng.uniform(-1.2, 2.2), rng.uniform(-420, 420))
        for _ in range(28)
    ]

    for f in _step_frames(s9_0, s9_1):
        u = (f - s9_0) / max(1, s9_1 - s9_0 - 1)
        # Comedic freeze-frame over the last 16% (~0.5s)!
        eff_u = min(0.84, u)
        _key_camera(cam, focus, f, (1.05, -8.85, 2.75), (0.30, -0.60, 1.45), lens_mm=27.5, fstop=5.0, roll_deg=-3.0 if eff_u > 0.25 else 0.0)

        if eff_u < 0.24:
            iu = eff_u / 0.24
            _key_pose(plateau, f, loc=(0, 0, 2.40 + 0.14 * iu), rot_deg=(-4.0 * iu, 0, 0))
            _key_pose(bs["head"], f, rot_deg=(-26.0 * iu, 0, -82.0))
            _key_pose(bs["jaw"], f, rot_deg=(28.0 * iu, 0, 0))
            _key_pose(trex["root"], f, loc=(-0.15, -0.10, 0.0), rot_deg=(0, 0, -8.0))
            _key_pose(noob["root"], f, loc=(0.72, -0.20, 0.0), rot_deg=(0, 0, 12.0))
            _key_pose(apple, f, loc=(-0.18, -1.25, 1.05), rot_deg=(0, 0, 0))
            for st in stud_pool[56:84]:
                _key_pose(st, f, loc=(1.5, -1.8, -0.4))
        else:
            bu = (eff_u - 0.24) / 0.60
            _key_pose(plateau, f, loc=(0, 0, 2.40 - 0.18 * math.sin(min(1.0, bu * 2.0) * math.pi)), rot_deg=(7.0 * (1.0 - bu), 0, 0))
            _key_pose(bs["head"], f, rot_deg=(24.0, 0, -82.0))
            _key_pose(bs["jaw"], f, rot_deg=(42.0, 0, 0))

            # All 4 hero elements tumble well inside the 9:16 finale freeze-frame!
            _key_pose(trex["root"], f, loc=_lerp3((-0.15, -0.10, 0.0), (0.45, -4.15, 0.22), bu), rot_deg=(bu * 255, bu * 130, -14.0 + bu * 42))
            _key_pose(noob["root"], f, loc=_lerp3((0.72, -0.20, 0.0), (0.05, -4.20, 0.55), bu), rot_deg=(bu * 320, -bu * 210, bu * 150))
            _key_pose(chicken["root"], f, loc=_lerp3((1.35, 0.35, 0.10), (1.08, -4.35, 0.62), bu), rot_deg=(-bu * 380, bu * 240, 0))
            _key_pose(apple, f, loc=_lerp3((-0.18, -1.25, 1.05), (0.82, -4.55, 0.30), bu), rot_deg=(bu * 290, bu * 160, 0))

            # 28 White & Trans-Blue LEGO sneeze studs blast across foreground!
            for idx_sn, st in enumerate(stud_pool[56:84]):
                vx, vy, vz, vr = sneeze_vecs[idx_sn]
                _key_pose(
                    st,
                    f,
                    loc=(1.45 + vx * bu, -1.65 + vy * bu, -0.15 + vz * bu),
                    rot_deg=(vr * bu, vr * 0.6 * bu, 0),
                )

    # --- FINALIZE ALL SLOTTED ACTIONS TO STRICT CONSTANT INTERPOLATION ---
    # (Smooth shots S04 & S08 already wrote exact 24fps per-frame keys on camera/focus!)
    for obj in bpy.data.objects:
        _set_all_fcurves_constant(obj)
        if obj.data is not None:
            _set_all_fcurves_constant(obj.data)
    if scene.world and scene.world.node_tree:
        _set_all_fcurves_constant(scene.world.node_tree)

    scene.frame_set(0)
    save_blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(save_blend_path))

    return {
        "blend_path": str(save_blend_path),
        "total_frames": total_frames,
        "unique_render_frames": timeline["unique_render_frames"],
    }


def render_stage2_9shot_grid(blend_path: Path, timeline_path: Path, out_grid: Path) -> Path:
    """Render 1 representative keyframe from each of S01-S09 and stitch a labeled 3x3 preview grid."""
    import subprocess

    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=24)
    # Fast crisp 540x960 per tile -> 1620x2880 full 3x3 inspection grid!
    scene.render.resolution_x = 540
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100

    QA_DIR.mkdir(parents=True, exist_ok=True)
    # Pick peak storytelling moment inside each shot
    peak_frac = {
        "S01": 0.25,  # Mid-roar + falling leaves + fleeing birds
        "S02": 0.65,  # Tiny arms failing + "?" sign
        "S03": 0.80,  # Chicken smugly holding stolen apple + T-Rex shock
        "S04": 0.52,  # Skateboard getaway + T-Rex eye pop / angry steam
        "S05": 0.35,  # Dramatic flaming brick meteor descending past white brick clouds
        "S06": 0.72,  # Meteor open + Roblox Noob offering Paket COD
        "S07": 0.82,  # T-Rex smugly holding apple with giant Robot Claws
        "S08": 0.88,  # Full BUKIT-SAURUS risen in 360° LEGO canyon!
        "S09": 0.85,  # Mega sneeze freeze-frame chaos toward lens!
    }

    tile_specs = []
    for sh in timeline["shots"]:
        sid = sh["shot_id"]
        sf, ef = sh["start_frame"], sh["end_frame"]
        kf = int(sf + (ef - sf) * peak_frac.get(sid, 0.5))
        if kf % 2 == 1:
            kf = max(sf, kf - 1)
        scene.frame_set(kf)
        tile_p = QA_DIR / f"stage2_{sid}.png"
        scene.render.filepath = str(tile_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[Stage2 QA] {sid} @ frame {kf} rendered in {time.time() - t0:.2f}s")
        tile_specs.append({"path": str(tile_p), "label": f"{sid} (f={kf}) | {sh['subtitle'][:28]}"})

    # Stitch labeled 3x3 grid using host Python Pillow (Blender's bundled Python lacks PIL)
    manifest_p = QA_DIR / "stage2_manifest.json"
    manifest_p.write_text(json.dumps({"tiles": tile_specs, "out": str(out_grid)}, indent=2), encoding="utf-8")
    stitch_code = "\n".join([
        "import json",
        "from PIL import Image, ImageDraw, ImageFont",
        f"m = json.load(open(r'{manifest_p}', encoding='utf-8'))",
        "try:",
        "    font = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 22)",
        "except Exception:",
        "    font = ImageFont.load_default()",
        "imgs = []",
        "for t in m['tiles']:",
        "    im = Image.open(t['path']).convert('RGB')",
        "    d = ImageDraw.Draw(im)",
        "    d.rectangle([(0, 0), (im.width, 46)], fill=(14, 16, 22))",
        "    d.text((14, 10), t['label'], fill=(255, 224, 48), font=font)",
        "    imgs.append(im)",
        "w, h = imgs[0].size",
        "g = Image.new('RGB', (w * 3, h * 3))",
        "for i, im in enumerate(imgs):",
        "    g.paste(im, ((i % 3) * w, (i // 3) * h))",
        "g.save(m['out'], quality=92)",
    ])
    subprocess.run(["python", "-c", stitch_code], check=True)
    return out_grid


if __name__ == "__main__":
    tl_p = DATA_DIR / "timeline.json"
    bl_p = SCENES_DIR / "master_lego_dino.blend"
    animate_full_movie(tl_p, bl_p)
    render_stage2_9shot_grid(bl_p, tl_p, QA_DIR / "stage2_9shots_grid.jpg")
