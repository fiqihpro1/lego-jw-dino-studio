"""Universal Data-Driven V12 LEGO-JW Scene Builder (`src/v12_scene_builder.py`).

Builds ANY non-repeated cast/character/environment/prop combination defined in `stories/*_v12.json`:
  - 6 Dinosaurs (`rexy`, `blue`, `spino`, `trike`, `stego`, `ankylo`) with biped 3-joint OR quadruped diagonal-trot gait
  - 5 Side Characters (`chef`, `ranger`, `scientist`, `mechanic`, `explorer`)
  - 6 Distinct Environments (`jungle_gate`, `volcano_lava`, `arctic_glacier`, `desert_canyon`, `harbor_dock`, `dino_lab`)
  - 6 Distinct Prop Stations (`bakso_cart`, `pizza_stand`, `fossil_dig`, `racing_kart`, `meteor_crate`, `ice_cream_truck`)
  - RicksClips-grade structured continuous cameras (`src/camera_choreo_v12.py`) — ZERO dead/static cameras!
  - Macro-cone obstruction guard (no passing dino blocking ECU prop inserts!).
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
    _apply_weighted_3joint_crouch,
    _apply_weighted_3joint_walk,
    _ease_out_back,
    _key_camera,
    _key_fx_light,
    _key_pose,
    _lerp,
    _smootherstep,
)
from src.camera_choreo_v12 import get_v12_shot_rig, keep_actor_clear_of_macro_cone, sample_camera_pose
from src.cast_world_catalog_v12 import (
    _make_emission_mat,
    build_dino_v12,
    build_environment_v12,
    build_prop_station_v12,
    build_side_char_v12,
)
from src.config import DATA_DIR, FPS, QA_DIR, SCENES_DIR
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.lego_characters import _set_vis_recursive
from src.lego_jw_world_v9 import setup_v9_ricks_aerial_mist_and_lighting
from src.preview_v9_ricks import _make_puff_mat, _make_yutapon_puff
from src.scene_setup import configure_cycles_optix


def _parse_slug() -> str:
    argv = sys.argv
    if "--" in argv:
        ap = argparse.ArgumentParser()
        ap.add_argument("--slug", required=True)
        return ap.parse_args(argv[argv.index("--") + 1:]).slug
    return "ep05_spino_volcano_pizza_v12"


def _lerp2(a: tuple[float, float], b: tuple[float, float], u: float) -> tuple[float, float]:
    return (_lerp(a[0], b[0], u), _lerp(a[1], b[1], u))


def _yaw_toward(src: tuple[float, float], dst: tuple[float, float]) -> float:
    return math.degrees(math.atan2(dst[0] - src[0], -(dst[1] - src[1])))


def _pose_curved_v12(dino: dict, frame: int, t_s: float, arch: float = 0.0, sc: float = 0.0, tail_amp: float = 13.0) -> None:
    """Uniform C2-smooth curved-spine bending working across ALL 6 V12 dinosaur skeletons!"""
    arm = dino["spine_arm"]
    bnames = list(dino["spine_bones"])
    breath = math.sin(t_s * 3.1) * 2.4
    spine_bs = [b for b in bnames if not b.startswith("Tail")]
    tail_bs = [b for b in bnames if b.startswith("Tail")]
    n_sp = max(1, len(spine_bs))
    for i, bn in enumerate(spine_bs):
        pb = arm.pose.bones[bn]
        pb.rotation_mode = "XYZ"
        w = 0.85 / n_sp
        pb.rotation_euler = Euler((math.radians(arch * w + breath * (0.45 if i < 2 else -0.25)), 0.0, math.radians(sc * (0.22 + 0.10 * i))), "XYZ")
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
    for ti, bn in enumerate(tail_bs):
        pb = arm.pose.bones[bn]
        pb.rotation_mode = "XYZ"
        ph = t_s * 5.6 - ti * 0.72
        yaw_t = -sc * (0.18 + 0.08 * ti) + tail_amp * (0.65 + 0.18 * ti) * math.sin(ph)
        pb.rotation_euler = Euler((math.radians(-arch * 0.08 + 2.5 * math.cos(ph)), 0.0, math.radians(yaw_t)), "XYZ")
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def _apply_quad_walk(dino: dict, frame: int, phase: float, amp_deg: float = 22.0) -> float:
    """Diagonal-trot 4-legged grounded dinosaur walk for Trike, Stego & Ankylo!"""
    legs = dino["legs_quad"]
    s_a = amp_deg * math.sin(phase)
    s_b = amp_deg * math.sin(phase + math.pi)
    for nm, ang in (("FL", s_a), ("BR", s_a), ("FR", s_b), ("BL", s_b)):
        _key_pose(legs[nm], frame, rot_deg=(ang, 0.0, 0.0))
    return 0.022 * abs(math.sin(phase))


def _pose_minifig_walk(mf: dict, frame: int, phase: float) -> float:
    sw = 28.0 * math.sin(phase)
    _key_pose(mf["leg_l"], frame, rot_deg=( sw, 0.0, 0.0))
    _key_pose(mf["leg_r"], frame, rot_deg=(-sw, 0.0, 0.0))
    _key_pose(mf["arm_l"], frame, rot_deg=(-sw * 0.9 - 14.0, 0.0, 0.0))
    _key_pose(mf["arm_r"], frame, rot_deg=( sw * 0.9 - 14.0, 0.0, 0.0))
    return 0.016 * abs(math.sin(phase))


def _keep_hidden_caps(mf: dict, frame: int) -> None:
    for nm in mf.get("hidden_cap_names", []):
        ob = bpy.data.objects.get(nm)
        if ob:
            ob.hide_render = True; ob.hide_viewport = True
            ob.keyframe_insert(data_path="hide_render", frame=frame)
            ob.keyframe_insert(data_path="hide_viewport", frame=frame)


def _fx_palette_for_env(env_kind: str) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    return {
        "volcano_lava":   ((1.0, 0.44, 0.01), (0.96, 0.08, 0.002)),
        "arctic_glacier": ((0.72, 0.94, 1.0), (0.18, 0.62, 1.0)),
        "desert_canyon":  ((0.98, 0.68, 0.24), (0.76, 0.30, 0.08)),
        "harbor_dock":    ((0.96, 0.98, 1.0), (0.16, 0.72, 0.96)),
        "dino_lab":       ((0.20, 0.96, 1.0), (1.0, 0.62, 0.08)),
        "jungle_gate":    ((1.0, 0.50, 0.01), (0.96, 0.12, 0.002)),
    }.get(env_kind, ((1.0, 0.50, 0.01), (0.96, 0.12, 0.002)))


def main() -> None:
    t0 = time.time()
    slug = _parse_slug()
    spec_p = PROJECT_ROOT / "stories" / f"{slug}.json"
    spec = json.loads(spec_p.read_text(encoding="utf-8"))
    tl = json.loads((DATA_DIR / f"{slug}_timeline.json").read_text(encoding="utf-8"))
    total_frames = int(tl["total_frames"])
    shots = tl["shots"]

    lead_k = spec["lead_dino"]
    rival_k = spec["rival_dino"]
    side_k = spec["side_char"]
    env_k = spec["environment"]
    prop_k = spec["prop_theme"]
    assert lead_k != rival_k, f"Diversity check failed: lead_dino == rival_dino ({lead_k})"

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

    env = build_environment_v12(env_k, scene, lrig)
    plateau = env["plateau_parent"]

    cast_col = bpy.data.collections.new("V12_Cast")
    scene.collection.children.link(cast_col)
    lead = build_dino_v12(lead_k, cast_col, plateau, role="Lead")
    rival = build_dino_v12(rival_k, cast_col, plateau, role="Rival")
    side = build_side_char_v12(side_k, cast_col, plateau)

    prop_col = bpy.data.collections.new("V12_Props")
    scene.collection.children.link(prop_col)
    station = build_prop_station_v12(prop_k, prop_col, plateau)
    cz = float(station["counter_z"])
    hero_prop = station["hero_prop"]
    hero_orig = tuple(hero_prop.location)

    # Theme-matched VFX bursts!
    fx_col = bpy.data.collections.new("V12_FX")
    scene.collection.children.link(fx_col)
    c1, c2 = _fx_palette_for_env(env_k)
    m_fx1 = _make_emission_mat("V12_FX1", c1, 2.4)
    m_fx2 = _make_emission_mat("V12_FX2", c2, 1.8)
    m_smoke = _make_puff_mat("V12_Smoke", (0.28, 0.26, 0.30), emit=0.05, rough=0.92)
    fx_bursts = [_make_yutapon_puff(f"V12_Burst_{i}", fx_col, m_fx1 if i % 2 == 0 else m_fx2, radius=0.11 + 0.015 * (i % 4), seed=i) for i in range(12)]
    fx_smoke = [_make_yutapon_puff(f"V12_Smoke_{i}", fx_col, m_smoke, radius=0.09, seed=20 + i) for i in range(6)]
    for ob in fx_bursts + fx_smoke:
        _set_vis_recursive(ob, False, 0)

    _set_vis_recursive(side["root"], True, 0)
    _keep_hidden_caps(side, 0)
    _key_fx_light(fx_light, 0, (0, 0, 2.4), 0.0)

    lp, rp, sp = 0.0, 0.0, 0.0
    prev_l, prev_r, prev_s = (-1.65, -0.68), (1.72, -0.60), (0.86, 0.22)

    # Gentle ambient cloud drift (when biome provides faceted sky clouds!)
    cl_x0 = [float(cl.location.x) for cl in env.get("clouds", [])]
    if cl_x0:
        for f in range(0, total_frames, 4):
            t_s = f / float(FPS)
            for ci, cl in enumerate(env["clouds"]):
                cl.location.x = cl_x0[ci] + 0.055 * t_s * (1.0 if ci % 2 == 0 else -0.8)
                cl.keyframe_insert(data_path="location", frame=f)

    for sh in shots:
        f0, f1 = sh["start_frame"], sh["end_frame"]
        pose = sh["pose"]
        rig = get_v12_shot_rig(sh["preset"], table_top_z=cz)
        _keep_hidden_caps(side, f0)

        for f in range(f0, f1):
            u = (f - f0) / max(1, f1 - f0 - 1)
            su = _smootherstep(u)
            t_s = f / float(FPS)

            # Dynamic continuous RicksClips camera (ZERO dead frames!)
            cpos, ctgt, lens_mm, roll_deg = sample_camera_pose(rig, u)
            _key_camera(cam, focus, f, cpos, ctgt, lens_mm=lens_mm, fstop=rig["f"], roll_deg=roll_deg)

            # Narrative-synced free locomotion trajectories across clearing!
            l_xy, l_yaw, l_arch, l_sc = (-0.72, -0.26), 60.0, 4.0, 0.0
            r_xy, r_yaw, r_arch, r_sc = (0.78, -0.44), -58.0, 4.0, 0.0
            s_xy, s_yaw, s_walk = (0.86, 0.14), -22.0, False
            l_walk, r_walk = True, True
            l_air, r_air = 0.0, 0.0

            if pose == "hook_slam":
                l_xy = _lerp2((-1.65, -0.68), (-0.82, -0.26), su)
                r_xy = _lerp2((1.72, -0.60), (0.82, -0.38), su)
                l_arch = 14.0 * math.sin(u * math.pi)
                r_sc = -18.0 * math.sin(t_s * 7.0)
                slam = math.sin(min(1.0, u * 1.4) * math.pi)
                _key_pose(station["root"], f, loc=(0.0, 0.26, 0.0), rot_deg=(2.2 * slam * math.sin(t_s * 18.0), 0, 0))
            elif pose == "rival_laugh":
                l_xy = _lerp2((-0.82, -0.26), (-0.72, -0.32), su)
                r_xy = _lerp2((0.82, -0.38), (0.58, -0.58), su)
                r_air = 0.04 * abs(math.sin(t_s * 9.0))
                r_arch = -16.0; r_sc = 18.0 * math.sin(t_s * 6.0)
                s_xy = _lerp2((0.86, 0.14), (0.98, -0.10), su); s_walk = True
            elif pose == "prop_show":
                # Keep non-hero actors completely out of prop_ecu sight cone!
                l_xy = _lerp2((-0.72, -0.32), (-1.18, -0.38), su)
                r_xy = _lerp2((0.58, -0.58), (1.16, -0.44), su)
                _key_pose(hero_prop, f, loc=(hero_orig[0], hero_orig[1], hero_orig[2] + 0.03 * math.sin(t_s * 6.0)), rot_deg=(0, 0, t_s * 40.0))
            elif pose == "lead_panic":
                l_xy = _lerp2((-1.18, -0.38), (-0.64, -0.24), su)
                l_arch = 18.0 * math.sin(u * math.pi); l_sc = 16.0 * math.sin(t_s * 8.0)
                r_xy = _lerp2((1.16, -0.44), (0.76, -0.46), su)
            elif pose == "prop_launch":
                l_xy = _lerp2((-0.64, -0.24), (-0.90, -0.42), su)
                r_xy = _lerp2((0.76, -0.46), (0.88, -0.52), su)
                _key_pose(hero_prop, f, loc=(hero_orig[0] + 0.35 * math.sin(u * math.pi), hero_orig[1] - 0.25 * u, hero_orig[2] + 0.72 * math.sin(u * math.pi)), rot_deg=(u * 360, u * 180, 0))
            elif pose == "lead_taunt":
                l_xy = _lerp2((-0.90, -0.42), (-0.52, -0.58), su)
                l_sc = 20.0 * math.sin(u * math.pi)
                r_xy = _lerp2((0.88, -0.52), (0.62, -0.48), su)
            elif pose == "rival_charge":
                l_xy = _lerp2((-0.52, -0.58), (-0.78, -0.36), su)
                r_xy = _lerp2((0.62, -0.48), (0.36, -0.60), su)
                r_arch = -12.0; r_sc = 22.0 * math.sin(t_s * 6.0)
                s_xy = _lerp2((0.98, -0.10), (0.76, -0.22), su); s_walk = True
            elif pose == "side_help":
                l_xy = _lerp2((-0.78, -0.36), (-0.64, -0.26), su)
                r_xy = (1.28, -0.36); r_walk = False
                s_xy = _lerp2((0.76, -0.22), (0.46, -0.46), su); s_walk = True
            elif pose == "lead_power":
                l_xy = _lerp2((-0.64, -0.26), (-0.56, -0.22), su)
                l_arch = -16.0 * su
                r_xy = (0.98, -0.40); r_walk = False
                s_xy = (0.48, -0.44)
            elif pose == "prop_lift":
                l_xy = (-0.56, -0.22); l_walk = False
                _key_pose(hero_prop, f, loc=(hero_orig[0], hero_orig[1], hero_orig[2] + 0.56 * su), rot_deg=(0, 0, t_s * 140.0))
                r_xy = _lerp2((0.98, -0.40), (1.18, -0.36), su)
                s_xy = (0.48, -0.44)
            elif pose == "rival_shock":
                l_xy = (-0.56, -0.22); l_walk = False
                r_xy = _lerp2((1.18, -0.36), (1.36, -0.36), su)
                r_arch = -18.0; r_sc = -18.0
                s_xy = _lerp2((0.48, -0.44), (0.62, -0.28), su); s_walk = True
            elif pose == "side_smirk":
                l_xy = _lerp2((-0.56, -0.22), (-0.92, -0.28), su)
                s_xy = _lerp2((0.62, -0.28), (0.36, -0.46), su); s_walk = True
                r_xy = (1.36, -0.36); r_walk = False
            elif pose == "magma_pop":
                l_xy = _lerp2((-0.92, -0.28), (-1.12, -0.30), su)
                r_xy = _lerp2((1.36, -0.36), (1.12, -0.36), su)
                pop = _ease_out_back(min(1.0, u * 2.2))
                _key_pose(hero_prop, f, loc=hero_orig, scale=(1.0 + 0.25 * pop,) * 3)
            elif pose == "catch_snap":
                l_xy = _lerp2((-1.12, -0.30), (-0.58, -0.22), su)
                l_arch = 16.0 * math.sin(u * math.pi)
                _key_pose(hero_prop, f, loc=hero_orig, scale=(max(0.2, 1.0 - u * 0.6),) * 3)
                r_xy = (1.12, -0.36); r_walk = False
            elif pose == "steam_build":
                l_xy = _lerp2((-0.58, -0.22), (-0.92, -0.30), su)
                l_sc = 12.0 * math.sin(t_s * 12.0)
                s_xy = _lerp2((0.36, -0.46), (0.86, -0.34), su); s_walk = True
                _key_fx_light(fx_light, f, (l_xy[0], l_xy[1] - 0.3, 1.25), 220.0 * u, c1)
            elif pose == "lava_blast":
                l_xy = (-0.92, -0.30); l_walk = False; l_yaw = 68.0
                r_xy = _lerp2((1.12, -0.36), (1.62, -0.68), su); r_air = 0.14 * math.sin(u * math.pi)
                s_xy = _lerp2((0.86, -0.34), (1.02, 0.08), su); s_walk = True
                _key_fx_light(fx_light, f, (0.15, -0.65, 1.45), 310.0, c1)
                for bi, ob in enumerate(fx_bursts):
                    cy = (u * 2.6 + bi / len(fx_bursts)) % 1.0
                    _set_vis_recursive(ob, True, f)
                    sc = max(0.08, 0.72 + 1.1 * cy)
                    _key_pose(ob, f, loc=(-0.28 + 1.75 * cy, -0.26 + 0.12 * math.cos(cy * 9.0 + bi), 0.98 + 0.36 * math.sin(cy * math.pi * 0.85)), rot_deg=(cy * 120.0, bi * 32.0, 0), scale=(sc, sc, sc))
            elif pose == "rival_flee":
                l_xy = _lerp2((-0.92, -0.30), (-0.78, -0.32), su)
                r_xy = _lerp2((1.62, -0.68), (0.38, -1.10), su)
                r_yaw = _yaw_toward((1.62, -0.68), (0.38, -1.10))
                r_air = 0.07 * abs(math.sin(t_s * 14.0))
                s_xy = (1.02, 0.08)
                for pi, ob in enumerate(fx_smoke):
                    cy = (u * 2.2 + pi / len(fx_smoke)) % 1.0
                    _set_vis_recursive(ob, True, f)
                    _key_pose(ob, f, loc=(r_xy[0] + 0.34 + 0.80 * cy, r_xy[1] + 0.20 * math.sin(cy * 5.0 + pi), 0.44 + 0.46 * cy), scale=(max(0.06, math.sin(cy * math.pi) * 0.66),) * 3)
            elif pose in ("world_reveal", "finale_ask"):
                l_xy = _lerp2((-0.78, -0.32), (-0.72, -0.26), su)
                r_xy = _lerp2((0.38, -1.10), (0.98, -0.44), su) if pose == "world_reveal" else _lerp2((0.98, -0.44), (0.76, -0.48), su)
                s_xy = _lerp2((1.02, 0.08), (0.72, -0.26), su); s_walk = True
                l_yaw = _lerp(68.0, 40.0, su); r_yaw = _lerp(-60.0, -32.0, su)
                _key_fx_light(fx_light, f, (0, 0, 2.4), 0.0)

            # Macro-cone obstruction guard (guarantees ZERO snout blocking prop_ecu / prop_ecu_tight!)
            if sh["preset"] in ("prop_ecu", "prop_ecu_tight"):
                l_xy = keep_actor_clear_of_macro_cone(l_xy, (cpos[0], cpos[1]), (ctgt[0], ctgt[1]), min_lateral_m=1.05)
                r_xy = keep_actor_clear_of_macro_cone(r_xy, (cpos[0], cpos[1]), (ctgt[0], ctgt[1]), min_lateral_m=1.05)

            # Drive bipedal OR quadruped gaits smoothly!
            dl = math.dist(prev_l, l_xy); dr = math.dist(prev_r, r_xy); ds = math.dist(prev_s, s_xy)
            prev_l, prev_r, prev_s = l_xy, r_xy, s_xy

            if lead["gait"] == "biped":
                if l_walk and dl > 0.001:
                    lp += max(0.28, dl * 9.5)
                    ldz, lshx, _, lsy = _apply_weighted_3joint_walk(lead, f, lp, stride_deg=26.0, knee_lift_deg=34.0, bounce_m=0.032, weight_shift_m=0.024)
                    l_sc += lsy * 1.4
                else:
                    ldz, lshx = _apply_weighted_3joint_crouch(lead, f, 0.06), 0.0
            else:
                lp += max(0.24, dl * 10.5) if (l_walk and dl > 0.001) else 0.0
                ldz, lshx = (_apply_quad_walk(lead, f, lp) if l_walk and dl > 0.001 else 0.0), 0.0
            _key_pose(lead["root"], f, loc=(l_xy[0] + lshx * 0.35, l_xy[1], ldz + l_air), rot_deg=(0, 0, l_yaw))
            _pose_curved_v12(lead, f, t_s, arch=l_arch, sc=l_sc)

            if rival["gait"] == "biped":
                if r_walk and dr > 0.001:
                    rp += max(0.32, dr * 12.0)
                    rdz, rshx, _, rsy = _apply_weighted_3joint_walk(rival, f, rp, stride_deg=26.0, knee_lift_deg=32.0, bounce_m=0.026, weight_shift_m=0.018)
                    r_sc += rsy * 1.4
                else:
                    rdz, rshx = _apply_weighted_3joint_crouch(rival, f, 0.06), 0.0
            else:
                rp += max(0.28, dr * 11.5) if (r_walk and dr > 0.001) else 0.0
                rdz, rshx = (_apply_quad_walk(rival, f, rp) if r_walk and dr > 0.001 else 0.0), 0.0
            _key_pose(rival["root"], f, loc=(r_xy[0] + rshx * 0.35, r_xy[1], rdz + r_air), rot_deg=(0, 0, r_yaw))
            _pose_curved_v12(rival, f, t_s, arch=r_arch, sc=r_sc)

            sdz = 0.0
            if s_walk and ds > 0.001:
                sp += max(0.30, ds * 13.0)
                sdz = _pose_minifig_walk(side, f, sp)
            _key_pose(side["root"], f, loc=(s_xy[0], s_xy[1], sdz), rot_deg=(0, 0, s_yaw))

        if pose == "hook_slam":
            _key_pose(station["root"], f1, loc=(0.0, 0.26, 0.0), rot_deg=(0, 0, 0))
        if pose == "lava_blast":
            for ob in fx_bursts: _set_vis_recursive(ob, False, f1)
        if pose == "rival_flee":
            for ob in fx_smoke: _set_vis_recursive(ob, False, f1)
        if pose == "magma_pop":
            _key_pose(hero_prop, f1, loc=hero_orig, scale=(1, 1, 1))

    out_blend = SCENES_DIR / f"{slug}.blend"
    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    # --- AUTOMATED V12 QUALITY GATES ---
    for sh in shots:
        rig = get_v12_shot_rig(sh["preset"], cz)
        a, b = sh["start_frame"], sh["end_frame"] - 1
        ds, prev = [], None
        for f in range(a, b + 1):
            scene.frame_set(f); p = cam.location.copy()
            if prev is not None: ds.append((p - prev).length)
            prev = p
        pks = sum(1 for i in range(1, len(ds) - 1) if ds[i] > ds[i - 1] and ds[i] > ds[i + 1])
        min_dp = min(ds)
        print(f"[V12 CAM3D] {sh['shot_id']}: peaks={pks} min_dp={min_dp:.4f} max_dp={max(ds):.4f} scale={rig['scale']}", flush=True)
        assert min_dp >= 0.0012, f"Dead/static camera detected in {sh['shot_id']}: min_dp={min_dp}"
        if rig.get("impact") is None:
            assert pks <= 1, f"Jittery camera peaks={pks} in {sh['shot_id']}"

    for label, ob, min_sx, min_path in (("LEAD", lead["root"], 0.85, 3.0), ("RIVAL", rival["root"], 1.10, 4.0), ("SIDE", side["root"], 0.45, 1.4)):
        pts = []
        for f in range(0, total_frames, 4):
            scene.frame_set(f); pts.append(ob.matrix_world.translation.copy())
        xs, ys = [p.x for p in pts], [p.y for p in pts]
        pd = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
        print(f"[V12 LOCOMOTION] {label:6s} ({ob.name:18s}) spanX={max(xs)-min(xs):.2f}m spanY={max(ys)-min(ys):.2f}m path={pd:.2f}m", flush=True)
        assert (max(xs) - min(xs)) >= min_sx and pd >= min_path, f"{label} locomotion too small!"

    print(f"[V12 DIVERSITY] lead={lead_k} rival={rival_k} side={side_k} env={env_k} prop={prop_k} PASS", flush=True)

    # Render fast Stage 2 audit tiles (320x568)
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

    print(f"[V12 SCENE BUILD DONE] {out_blend} ({total_frames}f, {len(shots)} shots) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
