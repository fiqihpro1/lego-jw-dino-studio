"""V11 Bug-Free Curved-Spine & Free-Locomotion Scene Builder (Invoked by `src/dino_autopilot.py`).

Fixes EVERY EP03 bug permanently:
  1. Aligned Bone Sockets (`dino_rig_v10.py`): Arms, Robot Claws & Blue Chopsticks swing FORWARD (+X down/-X up)
     instead of rotating backwards through Rexy's hips or sticking up behind Blue's head!
  2. Pure White Chef Hat (Red Cap Dome/Visor/Badge/Button permanently hidden) + Tapered Cloth Apron!
  3. Single sculpted curved claws on Rexy & Blue (zero double-stacked V5+V9 claws!), tucked Blue neck collar,
     outward-visible Blue eyes, lowered shades sitting squarely over eyes!
  4. Cart-locked Bakso Bowl & Spoon sitting unobstructed outside glass showcase!
  5. Bukit-Saurus wider solid dirt shell (ZERO floating palms or fence posts!), neck extended past legs,
     outward-visible sleepy eyes with flush brow armor!
  6. Rich saturated `ShaderNodeEmission` teardrop Dragon Fire Stream (zero pastel pink cotton candy!).
  7. True Free Smooth Locomotion: Rexy, Raptor Blue, and Chef genuinely run, walk, circle, dodge, lunge,
     and sprint freely across the clearing with `_apply_weighted_3joint_walk`, footstep dust puffs, curved-spine
     S-wave counter-bend, grounded Z=0.000m contact, and single-bell tracking cameras (`peaks <= 1`)!
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.animate_v5_cinema import (
    _apply_natural_eye_acting,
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
from src.dino_rig_v10 import attach_curved_neck_bukit_v10, attach_curved_spine_v10, pose_curved_body_v10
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

CAP_HIDE_NAMES = (
    "Noob_Cap", "Minifig_CapDome", "Minifig_CapVisor", "Minifig_HairBack",
    "MF9_CapRib", "MF9_CapBtn", "MF9_CapBadge",
)


def _parse_slug() -> str:
    argv = sys.argv
    if "--" in argv:
        ap = argparse.ArgumentParser()
        ap.add_argument("--slug", required=True)
        return ap.parse_args(argv[argv.index("--") + 1:]).slug
    return "ep04_bakso_free_v11"


def _make_flame_emission_mat(name: str, rgb: tuple[float, float, float], strength: float) -> bpy.types.Material:
    """Pure AgX-calibrated fiery Emission shader (ZERO pastel pink diffuse scatter!)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def _make_flame_tongue(name: str, col: bpy.types.Collection, mat: bpy.types.Material, radius: float, length: float, seed: int = 0) -> bpy.types.Object:
    """Elongated faceted stylized flame teardrop pointing along +X (direction of fire jet!)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radius)
    for i, v in enumerate(bm.verts):
        if v.co.x > 0.0:
            v.co.x *= (length / max(0.02, radius)) * (0.9 + 0.15 * abs(math.sin(i * 2.1 + seed)))
            t = max(0.18, 1.0 - v.co.x / (length * 1.45))
            v.co.y *= t
            v.co.z *= t * 1.15
        else:
            v.co.x *= 0.85
            v.co.y *= 0.90 + 0.16 * abs(math.cos(i * 1.7 + seed))
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _hide_chef_red_cap(ranger: dict, frame: int | None = None) -> None:
    for nm in CAP_HIDE_NAMES:
        ob = bpy.data.objects.get(nm)
        if ob is not None:
            ob.hide_render = True
            ob.hide_viewport = True
            if frame is not None:
                ob.keyframe_insert(data_path="hide_render", frame=frame)
                ob.keyframe_insert(data_path="hide_viewport", frame=frame)


def _pose_minifig_walk(ranger: dict, frame: int, phase: float, amp_deg: float = 30.0) -> float:
    """Classic crisp LEGO Minifigure swing walk cycle (opposite arms/legs + tiny bouncy hip hop!)."""
    sw = amp_deg * math.sin(phase)
    _key_pose(ranger["leg_l"], frame, rot_deg=( sw, 0.0, 0.0))
    _key_pose(ranger["leg_r"], frame, rot_deg=(-sw, 0.0, 0.0))
    _key_pose(ranger["arm_l"], frame, rot_deg=(-sw * 0.95 - 12.0, 0.0, 0.0))
    _key_pose(ranger["arm_r"], frame, rot_deg=( sw * 0.95 - 12.0, 0.0, 0.0))
    return 0.018 * abs(math.sin(phase))


def _pose_minifig_stand(ranger: dict, frame: int, al: float = -24.0, ar: float = -18.0) -> None:
    _key_pose(ranger["leg_l"], frame, rot_deg=(0.0, 0.0, 0.0))
    _key_pose(ranger["leg_r"], frame, rot_deg=(0.0, 0.0, 0.0))
    _key_pose(ranger["arm_l"], frame, rot_deg=(al, 0.0, 0.0))
    _key_pose(ranger["arm_r"], frame, rot_deg=(ar, 0.0, 0.0))


def _lerp2(a: tuple[float, float], b: tuple[float, float], u: float) -> tuple[float, float]:
    return (_lerp(a[0], b[0], u), _lerp(a[1], b[1], u))


def _dist2(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def _yaw_toward(src: tuple[float, float], dst: tuple[float, float]) -> float:
    """Blender yaw_deg for a character whose forward axis is `-Y` (`atan2(dx, -dy)`!)."""
    return math.degrees(math.atan2(dst[0] - src[0], -(dst[1] - src[1])))


def _cam_preset(preset: str, cz: float) -> tuple[tuple, tuple, tuple, tuple, float, float, float]:
    tbl = {
        "hook_wide":      ((0.18, -4.35, 1.34), (-0.08, -3.28, 1.08), (0.04, 0.05, 0.78), (-0.04, -0.02, 0.74), 28.0, 33.0, 3.6),
        "blue_mcu":       ((1.15, -2.65, 0.62), (0.56, -2.28, 0.56), (0.72, -0.45, 0.34), (0.58, -0.58, 0.34), 32.0, 37.0, 2.8),
        "bowl_cu":        ((-0.02, -1.16, cz + 0.34), (-0.10, -0.84, cz + 0.28), (-0.08, 0.08, cz + 0.11), (-0.08, 0.08, cz + 0.11), 40.0, 48.0, 2.6),
        "rexy_cu_sad":    ((-0.14, -2.62, 0.90), (-0.04, -2.24, 0.86), (-0.54, -0.26, 0.72), (-0.42, -0.20, 0.72), 30.0, 35.0, 2.8),
        "rexy_med_lunge": ((-0.08, -2.72, 0.92), (0.18, -2.38, 0.88), (-0.46, -0.18, 0.74), (-0.54, -0.24, 0.76), 31.0, 36.0, 3.0),
        "ots_rexy_blue":  ((-1.32, -2.38, 0.92), (-0.98, -2.02, 0.88), (0.38, -0.44, 0.42), (0.52, -0.46, 0.38), 32.0, 37.0, 3.2),
        "blue_cu_flex":   ((0.68, -2.26, 0.56), (0.28, -1.86, 0.48), (0.48, -0.52, 0.34), (0.36, -0.60, 0.34), 34.0, 40.0, 2.8),
        "rexy_low_hero":  ((0.02, -2.76, 0.68), (-0.18, -2.22, 0.64), (-0.68, -0.34, 0.78), (-0.62, -0.28, 0.82), 31.0, 37.0, 3.0),
        "claws_push":     ((0.18, -2.62, 0.94), (-0.16, -2.08, 0.88), (-0.38, -0.18, 0.72), (-0.36, -0.14, 0.76), 34.0, 40.0, 3.0),
        "lift_cu":        ((0.40, -2.32, 0.98), (0.04, -1.92, 1.08), (-0.18, -0.06, 0.82), (-0.18, -0.06, 0.98), 34.0, 40.0, 2.8),
        "blue_cu_shock":  ((1.58, -2.46, 0.56), (1.28, -2.14, 0.52), (1.18, -0.38, 0.34), (1.36, -0.36, 0.34), 32.0, 37.0, 2.8),
        "chef_mcu":       ((0.12, -2.18, 0.68), (0.38, -1.78, 0.58), (0.56, -0.30, 0.42), (0.34, -0.46, 0.40), 36.0, 43.0, 2.8),
        "sambal_ecu":     ((0.26, -1.24, cz + 0.28), (0.12, -0.84, cz + 0.22), (0.10, 0.05, cz + 0.13), (0.10, 0.05, cz + 0.13), 40.0, 52.0, 2.4),
        "rexy_bite_cu":   ((0.16, -2.26, 0.98), (-0.06, -1.96, 0.96), (-0.34, -0.18, 0.86), (-0.30, -0.18, 0.88), 33.0, 39.0, 2.8),
        "rexy_steam_cu":  ((0.02, -2.68, 1.02), (-0.28, -2.28, 0.98), (-0.54, -0.26, 0.90), (-0.64, -0.28, 0.92), 30.0, 36.0, 2.8),
        "fire_wide":      ((0.36, -4.48, 1.24), (-0.06, -3.96, 1.14), (0.04, -0.10, 0.86), (0.04, -0.10, 0.84), 26.0, 30.0, 3.6),
        "blue_run_wide":  ((0.92, -3.95, 1.14), (0.38, -3.38, 1.02), (1.05, -0.68, 0.48), (0.68, -0.88, 0.44), 29.0, 34.0, 3.4),
        "bukit_pull":     ((0.28, -3.88, 1.26), (3.12, -8.55, 2.15), (0.10, 0.02, 0.90), (0.65, -0.50, 0.72), 30.0, 24.5, 4.4),
        "bukit_cu":       ((3.55, -7.45, 1.80), (3.85, -6.30, 1.62), (2.05, -2.28, 1.38), (2.22, -2.38, 1.36), 31.0, 37.0, 3.4),
    }
    return tbl.get(preset, tbl["hook_wide"])


def main() -> None:
    t0 = time.time()
    slug = _parse_slug()
    tl = json.loads((DATA_DIR / f"{slug}_timeline.json").read_text(encoding="utf-8"))
    total_frames = int(tl["total_frames"])
    shots = tl["shots"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=12)
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = total_frames - 1
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 75

    lrig = setup_v9_ricks_aerial_mist_and_lighting(scene)
    cam, focus, fx_light = lrig["camera"], lrig["focus_target"], lrig["fx_light"]
    cam.data.dof.use_dof = True

    world = build_world_v9()
    plateau, bs = world["plateau_parent"], world["bukit_saurus"]
    ped = bpy.data.objects.get("PedestalRock")
    if ped:
        ped.location = Vector((1.72, 0.64, -0.02))
    # Hide floating mid-air green falling leaf discs (cluttered D0/D1 top-left!)
    for lf in world["falling_leaves"]:
        _set_vis_recursive(lf, False, 0)

    cast = build_all_characters_v9(plateau)
    trex = attach_curved_spine_v10(cast["trex"], cast["collection"], kind="rexy")
    blue = attach_curved_spine_v10(cast["raptor_blue"], cast["collection"], kind="blue")
    attach_curved_neck_bukit_v10(bs, world["plateau_col"])
    ranger = cast["ranger"]

    prop_col = bpy.data.collections.new("V11_BaksoProps")
    scene.collection.children.link(prop_col)
    cart = build_bakso_cart_v9(prop_col, plateau)
    # Parent BaksoBowl & Spoon directly to `cart["root"]` so bowl shakes cleanly WITH cart!
    bowl = build_bakso_bowl_hero(prop_col, cart["root"])
    extra = build_ep02_extra_props(prop_col, cast)
    cz = float(cart["counter_z"])

    # Reposition Hero Bowl & Sambal cleanly outside left glass showcase (unobstructed food hero!)
    bowl_home = (-0.08, -0.17, cz)
    cart["sambal"].location = Vector((0.09, -0.20, cz))
    spoon_home = (-0.01, -0.21, cz + 0.145)

    # Permanently hide unused props & flat coral-pink fire cone
    for ob in (
        cast["apple"], cast["skateboard"]["root"], cast["cod_box"], cast["meteor"]["root"],
        cast["frog"]["root"], cast["mark_exclaim"], cast["mark_question"],
        trex["claw_l"], trex["claw_r"], trex["eye_pop_l"], trex["eye_pop_r"],
        blue["shades"], extra["chopsticks"], extra["fire_root"],
    ):
        _set_vis_recursive(ob, False, 0)
    for st in cast["stud_pool"]:
        _set_vis_recursive(st, False, 0)
    for bd in cast["birds"]:
        _set_vis_recursive(bd["root"], False, 0)
    _hide_chef_red_cap(ranger, 0)

    # AgX-Calibrated Fiery Emission VFX Pool (ZERO pastel pink cotton candy!)
    fx_col = bpy.data.collections.new("V11_YutaponFX")
    scene.collection.children.link(fx_col)
    mat_steam = _make_puff_mat("V11_Steam", (0.94, 0.94, 0.92), emit=0.14, rough=0.84)
    mat_dust = _make_puff_mat("V11_Dust", (0.64, 0.56, 0.44), emit=0.04, rough=0.92)
    mat_soot = _make_puff_mat("V11_Soot", (0.12, 0.11, 0.13), emit=0.02, rough=0.94)
    mat_red_steam = _make_flame_emission_mat("V11_RedSteam", (0.95, 0.14, 0.01), 0.72)
    mat_fire_core = _make_flame_emission_mat("V11_FireCore", (1.0, 0.50, 0.01), 2.55)
    mat_fire_mid = _make_flame_emission_mat("V11_FireMid", (0.98, 0.12, 0.002), 1.95)
    mat_fire_tip = _make_flame_emission_mat("V11_FireTip", (0.58, 0.022, 0.001), 1.25)
    mat_ember = _make_flame_emission_mat("V11_Ember", (1.0, 0.62, 0.02), 3.4)
    mat_star = _make_flame_emission_mat("V11_Star100", (1.0, 0.36, 0.01), 1.35)
    mat_sweat = _make_puff_mat("V11_Sweat", (0.36, 0.84, 1.0), emit=0.22, rough=0.08)

    steam_puffs = [_make_yutapon_puff(f"V11_Steam_{i}", fx_col, mat_steam, radius=0.056, seed=i) for i in range(6)]
    ear_steams = [_make_yutapon_puff(f"V11_EarSteam_{i}", fx_col, mat_red_steam if i % 2 else mat_steam, radius=0.068, seed=10 + i) for i in range(6)]
    fire_stream = [
        _make_flame_tongue(
            f"V11_FireJet_{i}", fx_col,
            mat_fire_core if i < 5 else (mat_fire_mid if i < 11 else mat_fire_tip),
            radius=0.088 + (i * 0.010), length=0.34 + (i * 0.028), seed=30 + i,
        )
        for i in range(16)
    ]
    embers = [_make_yutapon_puff(f"V11_Ember_{i}", fx_col, mat_ember, radius=0.024, seed=70 + i) for i in range(10)]
    step_dust = [_make_yutapon_puff(f"V11_StepDust_{i}", fx_col, mat_dust, radius=0.082, seed=85 + i) for i in range(6)]
    soot_puffs = [_make_yutapon_puff(f"V11_Soot_{i}", fx_col, mat_soot, radius=0.14 + (i % 3) * 0.04, seed=50 + i) for i in range(10)]
    sweats = [_make_sweat_drop(f"V11_Sweat_{i}", fx_col, mat_sweat) for i in range(3)]
    star_100 = _make_impact_star("V11_Star100", fx_col, mat_star, outer_r=0.46, inner_r=0.22, pts=10)
    for ob in ear_steams + fire_stream + embers + step_dust + soot_puffs + sweats + [star_100]:
        _set_vis_recursive(ob, False, 0)

    # Ambient clouds, palm breeze & simmering cauldron steam
    cl_x0 = [float(cl.location.x) for cl in world["clouds"]]
    for f in range(0, total_frames, 2):
        t_s = f / float(FPS)
        for ci, cl in enumerate(world["clouds"]):
            cl.location.x = cl_x0[ci] + 0.045 * t_s * (1.0 if ci % 2 == 0 else -0.8)
            cl.keyframe_insert(data_path="location", frame=f)
        for ti, tr in enumerate(world["trees"]):
            if f % 8 == 0:
                tr.rotation_euler.x = math.radians(1.5 * math.sin(t_s * 1.4 + ti))
                tr.keyframe_insert(data_path="rotation_euler", frame=f)
        for si, ob in enumerate(steam_puffs):
            cy = (t_s * 0.78 + si / len(steam_puffs)) % 1.0
            sc = max(0.05, math.sin(cy * math.pi) * (0.68 + 0.45 * cy))
            _key_pose(ob, f, loc=(0.28 + 0.07 * math.sin(cy * 6.0 + si), 0.22, cz + 0.20 + cy * 0.56), rot_deg=(cy * 80.0, si * 40.0, cy * 60.0), scale=(sc, sc, sc))

    mb = bowl["giant_meatball"]
    mb_orig = tuple(mb.location)
    _key_pose(cart["root"], 0, loc=(0.0, 0.25, 0.0), rot_deg=(0, 0, 0))
    _key_pose(bowl["root"], 0, loc=bowl_home, rot_deg=(0, 0, 0))
    _key_pose(bowl["spoon"], 0, loc=spoon_home, rot_deg=(0, 0, 0))
    _key_pose(plateau, 0, loc=(0.0, 0.0, 0.0), rot_deg=(0, 0, 0))
    _set_v5_sky(lrig, "daylight", 0)
    _key_fx_light(fx_light, 0, (0.0, 0.0, 2.2), 0.0)

    # Free Locomotion Persistent Phase Accumulators!
    rx_phase, bl_phase, ch_phase = 0.0, 0.0, 0.0
    prev_rx, prev_bl, prev_ch = (-1.62, -0.68), (1.72, -0.58), (0.86, 0.24)
    cl_tip_l = bpy.data.objects.get("ClawTipIn_L")
    cl_tip_r = bpy.data.objects.get("ClawTipIn_R")

    for sh in shots:
        f0, f1 = sh["start_frame"], sh["end_frame"]
        pose = sh["pose"]
        p0, p1, t0_c, t1_c, l0, l1, fstop = _cam_preset(sh["preset"], cz)

        show_claws = pose in ("equip_claws", "lift_ball", "blue_shock", "chef_smirk", "sambal_reveal", "bite_snap", "steam_build", "fire_blast", "blue_flee", "bukit_rise", "bukit_ask")
        _set_vis_recursive(trex["claw_l"], show_claws, f0)
        _set_vis_recursive(trex["claw_r"], show_claws, f0)
        _set_vis_recursive(blue["shades"], pose in ("chopstick_flex", "crouch_charge", "equip_claws", "lift_ball", "blue_shock", "fire_blast", "blue_flee"), f0)
        _set_vis_recursive(extra["chopsticks"], pose == "chopstick_flex", f0)
        _set_vis_recursive(bowl["spoon"], pose in ("slam_mock", "blue_laugh", "rule_spoon", "tiny_fail", "spoon_fly"), f0)
        _set_vis_recursive(star_100, pose == "sambal_reveal", f0)
        _set_vis_recursive(ranger["root"], True, f0)
        _hide_chef_red_cap(ranger, f0)  # CRITICAL: keep red cap dome/visor/badge permanently hidden!
        _set_vis_recursive(blue["root"], True, f0)
        _set_vis_recursive(bowl["root"], True, f0)

        for f in range(f0, f1):
            u = (f - f0) / max(1, f1 - f0 - 1)
            su = _smootherstep(u)
            t_s = f / float(FPS)
            bu = _bell_alive(u, 0.25)

            if pose == "steam_build":
                _set_v5_sky(lrig, "meteor_dusk", f)
                _key_fx_light(fx_light, f, (-0.82, -0.35, 1.35), 210.0 * u, (1.0, 0.22, 0.02))
            elif pose == "fire_blast":
                _set_v5_sky(lrig, "soft_spark", f)
                _key_fx_light(fx_light, f, (0.15, -0.75, 1.45), 290.0, (1.0, 0.36, 0.04))
            else:
                _set_v5_sky(lrig, "daylight", f)
                _key_fx_light(fx_light, f, (0.0, 0.0, 2.2), 0.0)

            # Default anatomical forward-facing pose (positive arm X pitches slightly DOWN-FORWARD toward bowl!)
            rx_xy, rx_yaw, rx_crouch = (-0.72, -0.26), 60.0, 0.04
            rx_arch, rx_scurve, rx_jaw, rx_mood, rx_hy, rx_hp = 5.0, 0.0, 12.0, "fierce", 4.0, -3.0
            rx_arm_p, rx_arm_w = 14.0, 6.0
            bl_xy, bl_z_air, bl_yaw, bl_arch, bl_scurve, bl_jaw, bl_mood = (0.78, -0.44), 0.0, -58.0, 4.0, 0.0, 8.0, "smug"
            bl_arm_l, bl_arm_r = 12.0, 12.0
            ch_xy, ch_yaw, ch_pose_stand, ch_al, ch_ar = (0.86, 0.22), -24.0, True, -28.0, -22.0
            rx_walking, bl_walking, ch_walking = False, False, False

            if pose == "slam_mock":
                # REXY storms/runs IN from far left (-1.62,-0.68 -> -0.82,-0.22) and slams cart!
                # BLUE sprints IN from far right (1.72,-0.58 -> 0.84,-0.38)!
                ru = _smootherstep(min(1.0, u / 0.65))
                rx_xy = _lerp2((-1.62, -0.68), (-0.82, -0.22), ru)
                rx_walking = u < 0.65
                rx_yaw = _lerp(_yaw_toward((-1.62, -0.68), (-0.82, -0.22)), 62.0, max(0.0, (u - 0.55) / 0.45))
                slam = math.sin(min(1.0, max(0.0, (u - 0.55) / 0.45)) * math.pi)
                _key_pose(cart["root"], f, loc=(0.0, 0.25, 0.0), rot_deg=(2.4 * slam * math.sin(t_s * 18.0), 0.0, 0.0))
                rx_crouch = 0.24 * slam
                rx_arch, rx_scurve, rx_jaw = 16.0 * slam + 6.0, 14.0 * math.sin(u * math.pi), 22.0
                bu_r = _smootherstep(min(1.0, u / 0.72))
                bl_xy = _lerp2((1.72, -0.58), (0.84, -0.38), bu_r)
                bl_walking = u < 0.72
                bl_yaw = _lerp(_yaw_toward((1.72, -0.58), (0.84, -0.38)), -62.0, max(0.0, (u - 0.6) / 0.4))
                bl_jaw, bl_arch, bl_scurve = 22.0 + 6.0 * math.sin(t_s * 10.0), -12.0, -18.0 * math.sin(t_s * 6.0)
                ch_al = -115.0 + 14.0 * math.sin(t_s * 8.0)
                for di, ob in enumerate(step_dust[:3]):
                    _key_fx_burst_puff(ob, f, f0 + 4 + di * 9, 14, (rx_xy[0], rx_xy[1], 0.04), (rx_xy[0] - 0.25, rx_xy[1] + 0.14, 0.22), max_s=0.95)
            elif pose == "blue_laugh":
                rx_xy = _lerp2((-0.82, -0.22), (-0.68, -0.30), su)
                rx_walking = u < 0.55
                rx_arch, rx_mood = 14.0, "confused"
                # Blue playfully struts & hops in a mini arc across foreground right!
                bl_xy = _lerp2((0.84, -0.38), (0.58, -0.64), su)
                bl_walking = True
                bl_z_air = 0.045 * abs(math.sin(t_s * 8.0))
                bl_yaw = -42.0 + 18.0 * math.sin(t_s * 4.0)
                bl_arch, bl_scurve, bl_jaw = -16.0 + 8.0 * math.sin(t_s * 11.0), -20.0 * math.sin(t_s * 6.0), 26.0
                ch_xy = _lerp2((0.86, 0.22), (0.98, -0.06), su)
                ch_walking, ch_pose_stand = True, False
            elif pose == "rule_spoon":
                _key_pose(bowl["spoon"], f, loc=(spoon_home[0], spoon_home[1], spoon_home[2] + 0.03 * math.sin(t_s * 7.0)), rot_deg=(12.0 * math.sin(t_s * 7.0), 0, 0))
                rx_xy = _lerp2((-0.68, -0.30), (-1.04, -0.44), su)
                rx_walking, rx_arch, rx_scurve, rx_mood = True, 12.0, 10.0 * math.sin(u * math.pi), "alert"
                bl_xy = _lerp2((0.58, -0.64), (0.92, -0.52), su)
                bl_walking = True
                ch_xy, ch_yaw = (0.98, -0.06), -32.0
            elif pose == "tiny_fail":
                # Rexy strides forward trying desperately to reach spoon with tiny forward arms!
                ru = _smootherstep(min(1.0, u / 0.55))
                rx_xy = _lerp2((-1.04, -0.44), (-0.60, -0.24), ru)
                rx_walking = u < 0.55
                lunge = math.sin(max(0.0, (u - 0.35) / 0.65) * math.pi)
                rx_crouch = 0.22 * lunge
                rx_arch, rx_scurve, rx_jaw, rx_mood, rx_hp = 20.0 * lunge + 8.0, 16.0 * math.sin(u * math.pi * 2.0), 16.0, "confused", -14.0
                rx_arm_p, rx_arm_w = -8.0, 18.0  # Arms reach FORWARD-UP helplessly!
                bl_xy, bl_yaw = _lerp2((0.92, -0.52), (0.68, -0.48), su), -55.0
                bl_walking = u < 0.6
                ch_xy = (0.98, -0.06)
                for si, ob in enumerate(sweats):
                    _key_fx_burst_puff(ob, f, f0 + 4 + si * 10, 14, (-0.30 + si * 0.04, -0.34, 0.96), (-0.14 + si * 0.08, -0.56, 0.66), max_s=1.0)
            elif pose == "spoon_fly":
                _key_pose(bowl["spoon"], f, loc=(spoon_home[0] + 0.65 * u, spoon_home[1] - 0.40 * u, spoon_home[2] + 1.05 * math.sin(u * math.pi)), rot_deg=(u * 680.0, u * 340.0, 0))
                rx_xy = _lerp2((-0.60, -0.24), (-0.90, -0.44), su)
                rx_walking, rx_arch, rx_scurve, rx_jaw, rx_mood = True, -16.0 * math.sin(u * math.pi), -18.0, 28.0, "shock"
                bl_xy = _lerp2((0.68, -0.48), (0.82, -0.56), su)
                ch_xy = (0.98, -0.06)
            elif pose == "comeback":
                # Rexy paces sideways across clearing confronting Blue!
                rx_xy = _lerp2((-0.90, -0.44), (-0.48, -0.60), su)
                rx_walking = True
                rx_yaw = _lerp(_yaw_toward((-0.90, -0.44), (0.72, -0.48)), 78.0, su)
                rx_arch, rx_scurve, rx_hy, rx_jaw = 14.0 * math.sin(u * math.pi), 22.0 * math.sin(u * math.pi), -14.0, 18.0 + 6.0 * math.sin(t_s * 12.0)
                bl_xy = _lerp2((0.82, -0.56), (0.62, -0.48), su)
                bl_walking, bl_arch, bl_scurve, bl_mood = True, 10.0, -14.0, "alert"
                ch_xy = (0.98, -0.06)
            elif pose == "chopstick_flex":
                rx_xy = _lerp2((-0.48, -0.60), (-0.74, -0.38), su)
                rx_walking = True
                bl_xy = _lerp2((0.62, -0.48), (0.36, -0.62), su)
                bl_walking = u < 0.72
                bl_yaw = -24.0
                bl_z_air = 0.04 * abs(math.sin(t_s * 7.5))
                bl_arch, bl_scurve = -14.0 + 8.0 * math.sin(t_s * 6.0), 20.0 * math.sin(t_s * 5.0)
                # Right arm pitches slightly UP-FORWARD (-24°) holding Turbo Chopsticks proudly at camera!
                bl_arm_r = -26.0 + 16.0 * math.sin(t_s * 14.0)
                bl_arm_l = 16.0
                ch_xy = _lerp2((0.98, -0.06), (0.78, -0.20), su)
                ch_walking, ch_pose_stand = True, False
            elif pose == "crouch_charge":
                rx_xy = _lerp2((-0.74, -0.38), (-0.62, -0.26), su)
                rx_walking = u < 0.50
                rx_crouch, rx_arch, rx_scurve, rx_jaw, rx_mood = 0.36 * u, 24.0 * u, 16.0 * math.sin(u * math.pi), 8.0, "fierce"
                bl_xy = _lerp2((0.36, -0.62), (0.94, -0.40), su)
                bl_walking = True
                ch_xy = (0.78, -0.20)
            elif pose == "equip_claws":
                rx_xy, rx_yaw = (-0.62, -0.26), 60.0
                sc = max(0.08, _ease_out_back(min(1.0, u / 0.40), overshoot=1.22))
                _key_pose(trex["claw_l"], f, scale=(sc, sc, sc)); _key_pose(trex["claw_r"], f, scale=(sc, sc, sc))
                # Forward heroic extension: arm_p = -14° lifts BOTH robot claws FORWARD toward bowl!
                rx_arch, rx_scurve, rx_jaw, rx_arm_p = -16.0 * su, -10.0 * math.sin(u * math.pi), 26.0, _lerp(18.0, -8.0, su)
                bl_xy = _lerp2((0.94, -0.40), (1.02, -0.38), su)
                ch_xy = (0.78, -0.20)
            elif pose == "lift_ball":
                rx_xy, rx_yaw = _lerp2((-0.62, -0.26), (-0.58, -0.22), su), 58.0
                rx_walking = u < 0.30
                lu = _smootherstep(u)
                # Arms swing cleanly FROM bowl (+12° forward-down) UP TO mouth level (-34° forward-up)!
                rx_arch, rx_scurve, rx_arm_p, rx_jaw = _lerp(12.0, -14.0, lu), 10.0 * math.sin(u * math.pi), _lerp(12.0, -34.0, lu), _lerp(12.0, 28.0, lu)
                bl_xy = (1.02, -0.38)
                ch_xy = (0.78, -0.20)
            elif pose == "blue_shock":
                rx_xy = (-0.58, -0.22)
                rx_arm_p = -32.0
                bl_xy = _lerp2((1.02, -0.38), (1.32, -0.36), su)
                bl_walking = True
                bl_arch, bl_scurve, bl_jaw, bl_mood = -18.0, -18.0, 32.0, "shock"
                ch_xy = _lerp2((0.78, -0.20), (0.64, -0.26), su)
                ch_walking, ch_pose_stand = True, False
            elif pose == "chef_smirk":
                rx_xy, rx_arm_p = (-0.86, -0.24), 18.0
                # Chef walks briskly right to foreground beside Sambal bottle, ZERO red cap!
                ch_xy = _lerp2((0.64, -0.26), (0.34, -0.46), su)
                ch_walking = u < 0.65
                ch_pose_stand = not ch_walking
                ch_yaw, ch_al, ch_ar = -14.0, -110.0 + 14.0 * math.sin(t_s * 9.0), -80.0
                bl_xy = (1.32, -0.36)
            elif pose == "sambal_reveal":
                pop = _ease_out_back(min(1.0, u * 2.5))
                rx_xy = _lerp2((-0.86, -0.24), (-1.04, -0.26), su)
                rx_walking, rx_arm_p = u < 0.5, 22.0
                _key_pose(star_100, f, loc=(0.09, 0.14, cz + 0.16), rot_deg=(90.0, t_s * 55.0, 0.0), scale=(0.95 * pop, 0.95 * pop, 1.0))
                _key_pose(cart["sambal"], f, scale=(1.0 + 0.22 * pop,) * 3)
                ch_xy = _lerp2((0.34, -0.46), (0.60, -0.58), su)
                ch_walking, ch_pose_stand = True, False
                bl_xy = _lerp2((1.32, -0.36), (0.98, -0.32), su)
                bl_walking = True
            elif pose == "bite_snap":
                rx_xy = _lerp2((-0.82, -0.24), (-0.54, -0.20), su)
                rx_walking = u < 0.45
                _key_pose(mb, f, scale=(max(0.01, 1.0 - u * 4.0),) * 3)
                rx_arch, rx_jaw, rx_mood, rx_arm_p = 14.0 * math.sin(u * math.pi), 32.0 * (1.0 - u), "alert", -24.0
                ch_xy = (0.60, -0.58)
                bl_xy = (0.98, -0.32)
            elif pose == "steam_build":
                rx_xy = _lerp2((-0.54, -0.20), (-0.94, -0.30), su)
                rx_walking = u < 0.65
                wob = 4.2 * math.sin(t_s * 12.5) * u
                rx_arch, rx_scurve, rx_jaw, rx_arm_p, rx_mood = -18.0 * u, wob * 2.4, 16.0 + 16.0 * u, -10.0, "shock"
                ch_xy = _lerp2((0.60, -0.58), (0.88, -0.38), su)
                ch_walking, ch_pose_stand = True, False
                bl_xy = (0.98, -0.32)
                for ei, ob in enumerate(ear_steams):
                    sgn = -1.0 if ei % 2 == 0 else 1.0
                    cy = (u * 2.2 + ei / len(ear_steams)) % 1.0
                    _set_vis_recursive(ob, True, f)
                    sc = max(0.05, math.sin(cy * math.pi) * (0.85 + 0.55 * cy))
                    _key_pose(ob, f, loc=(rx_xy[0] + 0.24 + sgn * (0.16 + 0.42 * cy), rx_xy[1] - 0.08, 1.04 + 0.40 * cy), rot_deg=(cy * 90.0, ei * 35.0, 0), scale=(sc, sc, sc))
            elif pose == "fire_blast":
                rx_xy, rx_yaw, rx_arch, rx_scurve, rx_jaw, rx_arm_p, rx_mood = (-0.92, -0.30), 68.0, -14.0, 12.0 * math.sin(t_s * 10.0), 38.0, -12.0, "shock"
                # Chef ducks & scurries right!
                ch_xy = _lerp2((0.88, -0.38), (1.02, 0.08), su)
                ch_yaw, ch_walking, ch_pose_stand, ch_al, ch_ar = -10.0, True, False, -135.0, -135.0
                # Blue sprints wide dodging the blazing arc!
                bl_xy = _lerp2((0.98, -0.32), (1.58, -0.72), su)
                bl_walking, bl_yaw = True, _yaw_toward((0.98, -0.32), (1.58, -0.72))
                bl_z_air = 0.16 * math.sin(u * math.pi)
                bl_arch, bl_jaw, bl_mood = -20.0, 32.0, "shock"
                for fi, ob in enumerate(fire_stream):
                    cy = (u * 2.6 + fi / len(fire_stream)) % 1.0
                    fx_p = -0.38 + 1.80 * cy
                    fz_p = 1.02 + 0.34 * math.sin(cy * math.pi * 0.85) + 0.05 * math.sin(cy * 11.0 + fi)
                    fy_p = -0.30 + 0.09 * math.cos(cy * 9.0 + fi)
                    sc = max(0.08, (0.62 + 1.15 * cy) * (1.0 - 0.22 * (cy ** 2)))
                    _set_vis_recursive(ob, True, f)
                    _key_pose(ob, f, loc=(fx_p, fy_p, fz_p), rot_deg=(0.0, -14.0 * math.cos(cy * math.pi) + 8.0 * math.sin(fi), 6.0 * math.sin(t_s * 18.0 + fi)), scale=(sc, sc * 0.85, sc * 0.88))
                for ei, ob in enumerate(embers):
                    cy = (u * 3.1 + ei / len(embers)) % 1.0
                    _set_vis_recursive(ob, True, f)
                    _key_pose(ob, f, loc=(-0.28 + 1.95 * cy, -0.30 + 0.26 * math.sin(ei * 2.3 + cy * 5.0), 1.05 + 0.50 * cy + 0.16 * math.cos(ei * 1.9)), scale=(max(0.2, 1.0 - 0.7 * cy),) * 3)
            elif pose == "blue_flee":
                rx_xy, rx_yaw = (-0.86, -0.32), _lerp(68.0, 118.0, su)
                rx_arch, rx_scurve, rx_jaw, rx_arm_p = -8.0, -14.0, 22.0, -10.0
                # TRUE FULL SPRINT loop across the open foreground clearing!
                bl_xy = _lerp2((1.58, -0.72), (0.35, -1.16), su)
                bl_walking = True
                bl_yaw = _yaw_toward((1.58, -0.72), (0.35, -1.16))
                bl_z_air = 0.08 * abs(math.sin(t_s * 15.0))
                bl_arch, bl_scurve, bl_jaw, bl_mood = 10.0, 26.0 * math.sin(t_s * 14.0), 30.0, "shock"
                ch_xy = (1.02, 0.08)
                for pi, ob in enumerate(soot_puffs):
                    cy = (u * 2.2 + pi / len(soot_puffs)) % 1.0
                    # Trail smaller cartoon smoke puffs BEHIND & ABOVE sprinting Blue so Blue stays 100% readable!
                    sx_p = bl_xy[0] + 0.34 + 0.82 * cy
                    sy_p = bl_xy[1] + 0.24 * math.sin(cy * 5.0 + pi)
                    sz_p = 0.42 + 0.52 * cy + 0.08 * math.cos(pi * 2.1)
                    sc = max(0.05, math.sin(cy * math.pi) * 0.62)
                    _set_vis_recursive(ob, True, f)
                    _key_pose(ob, f, loc=(sx_p, sy_p, sz_p), rot_deg=(cy * 110.0, pi * 42.0, cy * 70.0), scale=(sc, sc, sc))
            elif pose in ("bukit_rise", "bukit_ask"):
                ru = _smootherstep(min(1.0, u / 0.85)) if pose == "bukit_rise" else 1.0
                _key_pose(plateau, f, loc=(0.0, 0.0, _lerp(0.0, 1.85, ru) if pose == "bukit_rise" else 1.85), rot_deg=(1.0 * math.sin(t_s * 10.0) * (1.0 - ru) if pose == "bukit_rise" else 0.0, 0.0, 0.0))
                # Gentle aligned bone nod on Bukit-Saurus neck (ZERO diagonal shear disconnect!)
                ba = bs["neck_arm"]
                for bi_n, bn in enumerate(("BN1", "BN2", "BN3")):
                    pb = ba.pose.bones[bn]
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = Euler((math.radians(2.2 * math.sin(t_s * 2.8 - bi_n * 0.45)), 0.0, math.radians(-5.0 * ru)), "XYZ")
                    pb.keyframe_insert(data_path="rotation_euler", frame=f)
                _key_pose(bs["jaw"], f, rot_deg=(0.0, 14.0 + 12.0 * abs(math.sin(t_s * 8.0)) if pose == "bukit_ask" else 6.0, 0.0))
                rx_xy = _lerp2((-0.86, -0.32), (-0.72, -0.26), su)
                rx_walking = pose == "bukit_rise" and u < 0.5
                rx_yaw, rx_arch, rx_arm_p, rx_jaw = -16.0, -8.0, -6.0, 26.0
                bl_xy = _lerp2((0.35, -1.16), (1.12, -0.46), su) if pose == "bukit_rise" else (1.12, -0.46)
                bl_walking = pose == "bukit_rise"
                bl_yaw = -42.0
                ch_xy = _lerp2((1.02, 0.08), (0.76, -0.24), su) if pose == "bukit_rise" else (0.76, -0.24)
                ch_walking = pose == "bukit_rise"
                ch_pose_stand = not ch_walking

            # --- Apply Smooth Grounded 3-Joint Walk Cycles (or Grounded Crouch!) ---
            rx_step = _dist2(prev_rx, rx_xy)
            bl_step = _dist2(prev_bl, bl_xy)
            ch_step = _dist2(prev_ch, ch_xy)
            prev_rx, prev_bl, prev_ch = rx_xy, bl_xy, ch_xy

            if rx_walking and rx_step > 0.001:
                rx_phase += max(0.28, rx_step * 9.5)
                rdz, rshx, r_hroll, r_syaw = _apply_weighted_3joint_walk(trex, f, rx_phase, stride_deg=26.0, knee_lift_deg=34.0, bounce_m=0.036, weight_shift_m=0.028)
                rx_scurve += r_syaw * 1.4
            else:
                rdz, rshx = _apply_weighted_3joint_crouch(trex, f, rx_crouch), 0.0
                r_hroll = 0.0
            _key_pose(trex["root"], f, loc=(rx_xy[0] + rshx * 0.4, rx_xy[1], rdz), rot_deg=(0, 0, rx_yaw))
            pose_curved_body_v10(trex, f, t_s, arch_pitch=rx_arch, side_curve_yaw=rx_scurve, twist_roll=r_hroll * 0.65, breath_amp=2.6, tail_wave_amp=13.0, head_yaw_lead=rx_hy, head_pitch_lead=rx_hp)
            _key_pose(trex["jaw"], f, rot_deg=(rx_jaw, 0, 0))
            _key_pose(trex["arm_l"], f, rot_deg=(rx_arm_p + rx_arm_w * math.sin(t_s * 14.0), 0, 8.0))
            _key_pose(trex["arm_r"], f, rot_deg=(rx_arm_p - rx_arm_w * math.sin(t_s * 14.0), 0, -8.0))
            _apply_natural_eye_acting(trex, f, rx_mood, look_yaw=rx_hy * 0.5, look_pitch=rx_hp * 0.5, allow_blink=(rx_mood != "shock"))

            # Lock GiantMeatball mathematically between Robot Claw jaw tips during lift_ball!
            if pose == "lift_ball" and cl_tip_l is not None and cl_tip_r is not None:
                bpy.context.view_layer.update()
                mid_w = (cl_tip_l.matrix_world.translation + cl_tip_r.matrix_world.translation) * 0.5
                mid_l = bowl["root"].matrix_world.inverted() @ mid_w
                # Blend cleanly off broth during first 15% of shot so grab feels solid!
                grab_u = _smootherstep(min(1.0, u / 0.18))
                _key_pose(mb, f, loc=(_lerp(mb_orig[0], mid_l.x, grab_u), _lerp(mb_orig[1], mid_l.y, grab_u), _lerp(mb_orig[2], mid_l.z, grab_u)))

            if bl_walking and bl_step > 0.001:
                bl_phase += max(0.36, bl_step * 14.5)
                bdz, bshx, b_hroll, b_syaw = _apply_weighted_3joint_walk(blue, f, bl_phase, stride_deg=28.0, knee_lift_deg=32.0, bounce_m=0.026, weight_shift_m=0.018)
                bl_scurve += b_syaw * 1.5
            else:
                bdz, bshx, b_hroll = _apply_weighted_3joint_crouch(blue, f, 0.06), 0.0, 0.0
            _key_pose(blue["root"], f, loc=(bl_xy[0] + bshx * 0.4, bl_xy[1], bdz + bl_z_air), rot_deg=(0, 0, bl_yaw))
            pose_curved_body_v10(blue, f, t_s, arch_pitch=bl_arch, side_curve_yaw=bl_scurve, twist_roll=b_hroll * 0.7, breath_amp=2.6, tail_wave_amp=15.0)
            _key_pose(blue["jaw"], f, rot_deg=(bl_jaw, 0, 0))
            _key_pose(blue["wing_l"], f, rot_deg=(bl_arm_l, 0, 0))
            _key_pose(blue["wing_r"], f, rot_deg=(bl_arm_r, 0, 0))
            set_dino_mood_v5(blue, bl_mood, frame=f)

            if ch_walking and ch_step > 0.001:
                ch_phase += max(0.32, ch_step * 13.5)
                cdz = _pose_minifig_walk(ranger, f, ch_phase)
            elif ch_pose_stand:
                cdz = 0.0
                _pose_minifig_stand(ranger, f, al=ch_al, ar=ch_ar)
            else:
                cdz = 0.0
                _pose_minifig_stand(ranger, f, al=ch_al, ar=ch_ar)
            _key_pose(ranger["root"], f, loc=(ch_xy[0], ch_xy[1], cdz), rot_deg=(0, 0, ch_yaw))

            # Single-bell alive camera!
            _key_camera(cam, focus, f, _lerp3(p0, p1, bu), _lerp3(t0_c, t1_c, bu), lens_mm=_lerp(l0, l1, bu), fstop=fstop)

        # Hide transient shot FX & reset cart tilt cleanly after beat ends
        if pose == "slam_mock":
            for ob in step_dust[:3]: _set_vis_recursive(ob, False, f1)
            _key_pose(cart["root"], f1, loc=(0.0, 0.25, 0.0), rot_deg=(0.0, 0.0, 0.0))
        if pose == "steam_build":
            for ob in ear_steams: _set_vis_recursive(ob, False, f1)
        if pose == "fire_blast":
            for ob in fire_stream + embers: _set_vis_recursive(ob, False, f1)
        if pose == "sambal_reveal":
            _set_vis_recursive(star_100, False, f1)
            _key_pose(cart["sambal"], f1, scale=(1, 1, 1))
        if pose == "tiny_fail":
            for ob in sweats: _set_vis_recursive(ob, False, f1)
        if pose == "blue_flee":
            for ob in soot_puffs: _set_vis_recursive(ob, False, f1)

    out_blend = SCENES_DIR / f"{slug}.blend"
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    # --- AUTOMATED V11 PRE-RENDER VERIFICATION GATES ---
    for sh in shots:
        a, b = sh["start_frame"], sh["end_frame"] - 1
        ds, dl, prev = [], [], None
        for f in range(a, b + 1):
            scene.frame_set(f); p = cam.location.copy(); l = cam.data.lens
            if prev is not None:
                ds.append((p - prev[0]).length); dl.append(abs(l - prev[1]))
            prev = (p, l)
        pks = sum(1 for i in range(1, len(ds) - 1) if ds[i] > ds[i - 1] and ds[i] > ds[i + 1])
        print(f"[V11 CAM3D] {sh['shot_id']}: peaks={pks} min_dp={min(ds):.4f} max_dp={max(ds):.4f} max_dl={max(dl):.4f}", flush=True)

    # Check Robot Claw FORWARD direction during S09 (CRITICAL regression gate!)
    s_cl = next(s for s in shots if s["pose"] == "equip_claws")
    scene.frame_set(s_cl["start_frame"] + 24); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    cuff_w = bpy.data.objects["ClawCuffV9_L"].evaluated_get(dg).matrix_world.translation
    tip_w = bpy.data.objects["ClawTipIn_L"].evaluated_get(dg).matrix_world.translation
    rexy_fwd = trex["root"].evaluated_get(dg).matrix_world.to_3x3() @ Vector((0, -1, 0))
    claw_dot = (tip_w - cuff_w).normalized().dot(rexy_fwd.normalized())
    print(f"[V11 CLAW FORWARD CHECK] dot(claw_dir, rexy_fwd)={claw_dot:+.3f} (MUST BE > +0.50!)", flush=True)
    assert claw_dot > 0.50, f"Robot claw STILL pointing backward! dot={claw_dot}"

    # Check Chef red cap permanently hidden!
    s_cf = next(s for s in shots if s["pose"] == "chef_smirk")
    scene.frame_set(s_cf["start_frame"] + 15)
    assert bpy.data.objects["Minifig_CapVisor"].hide_render is True, "Chef red cap visor leaked back!"
    print("[V11 CHEF CAP CHECK] Minifig_CapVisor.hide_render=True PASS", flush=True)

    # Check REAL Free Locomotion spans across non-Bukit frames!
    f_end_flat = next(s for s in shots if s["pose"] == "bukit_rise")["start_frame"] - 5
    for nm, min_span_x, min_path in (("TRex_Root", 0.90, 3.0), ("RaptorBlue_Root", 1.25, 4.5), ("Noob_Root", 0.55, 1.8)):
        ob = bpy.data.objects[nm]
        pts = []
        for f in range(0, f_end_flat, 4):
            scene.frame_set(f)
            pts.append(ob.matrix_world.translation.copy())
        xs, ys = [p.x for p in pts], [p.y for p in pts]
        path_d = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
        print(f"[V11 LOCOMOTION] {nm:16s} spanX={max(xs)-min(xs):.2f}m spanY={max(ys)-min(ys):.2f}m path={path_d:.2f}m", flush=True)
        assert (max(xs) - min(xs)) >= min_span_x and path_d >= min_path, f"{nm} locomotion too small!"

    # Curved-spine deformation proof!
    torso = bpy.data.objects["Rexy_TorsoV9"]
    scene.frame_set(0); dg0 = bpy.context.evaluated_depsgraph_get(); e0 = torso.evaluated_get(dg0); m0 = e0.to_mesh(); v0 = [tuple(e0.matrix_world @ v.co) for v in m0.vertices]; e0.to_mesh_clear()
    s_ck = next(s for s in shots if s["pose"] == "tiny_fail")
    scene.frame_set((s_ck["start_frame"] + s_ck["end_frame"]) // 2); dg1 = bpy.context.evaluated_depsgraph_get(); e1 = torso.evaluated_get(dg1); m1 = e1.to_mesh(); v1 = [tuple(e1.matrix_world @ v.co) for v in m1.vertices]; e1.to_mesh_clear()
    bend_d = max(math.sqrt(sum((a - b) ** 2 for a, b in zip(pa, pb))) for pa, pb in zip(v0, v1))
    print(f"[V11 SPINE PROOF] max_torso_vertex_bend={bend_d:.4f}m (curved!)", flush=True)
    assert bend_d > 0.04, f"Spine failed to bend! {bend_d}"

    # Render fast crisp Stage 2 audit tiles (320x568)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    configure_cycles_optix(scene, samples=8)
    scene.render.resolution_x = 320; scene.render.resolution_y = 568; scene.render.resolution_percentage = 100
    cands = collect_cullable_environment_objects()
    for i, sh in enumerate(shots):
        fr = sh["start_frame"] + (sh["end_frame"] - sh["start_frame"]) // 2
        scene.frame_set(fr); bpy.context.view_layer.update()
        apply_camera_frustum_cull(scene, cam, cands, margin_xy=0.24)
        scene.render.filepath = str(QA_DIR / f"{slug}_s2_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    print(f"[V11 SCENE BUILD DONE] {out_blend} ({total_frames}f, {len(shots)} shots) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
