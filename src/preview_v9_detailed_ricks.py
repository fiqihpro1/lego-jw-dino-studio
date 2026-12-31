"""Build scenes/master_lego_dino_v9.blend (Detailed V5-Style Models + World + RicksClips Systems)
and Render 4-Shot Highlight Preview (S01, S04, S10, S12 = 326 frames @ 540x960, 10 spp OptiX).
"""
from __future__ import annotations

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

import src.animate_v5_cinema as av5
from src.animate_v5_cinema import _key_camera, _key_pose, _lerp, _lerp3, _smootherstep
from src.config import DATA_DIR, FPS, RENDERS_DIR, SCENES_DIR
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.lego_characters import _set_vis_recursive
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

PREVIEW_SHOTS = ("S01_GateEstablish", "S04_TinyArmsFail", "S10_ImpactRangerCOD", "S12_BukitRisesYawn")
OUT_FRAMES = RENDERS_DIR / "preview_v9d_ricks"
OUT_BLEND = SCENES_DIR / "master_lego_dino_v9.blend"


def main() -> None:
    t0 = time.time()
    tl_path = DATA_DIR / "timeline_v6.json"
    tl = json.loads(tl_path.read_text(encoding="utf-8"))
    shots = {s["shot_id"]: s for s in tl["shots"]}

    # Seamlessly swap V5 builders to V9 Super-Detailed V5-Style + RicksClips Aerial Mist!
    av5.setup_v5_jw_cinema_lighting = setup_v9_ricks_aerial_mist_and_lighting
    av5.build_world_v5 = build_world_v9
    av5.build_all_characters_v5 = build_all_characters_v9

    av5.animate_v5_cinema_movie(tl_path, OUT_BLEND)

    # Re-open master_lego_dino_v9.blend and layer RicksClips Single-Bell Camera + Yutapon VFX + Polished Fixes!
    bpy.ops.wm.open_mainfile(filepath=str(OUT_BLEND))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=10)
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 50  # 540x960 preview!
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.14

    cam = scene.camera
    focus = bpy.data.objects["Focus_Target"] if "Focus_Target" in bpy.data.objects else next(o for o in bpy.data.objects if "Focus" in o.name)

    # Create polished Yutapon VFX collection
    fx_col = bpy.data.collections.new("V9D_RicksFX")
    scene.collection.children.link(fx_col)
    mat_dust = _make_puff_mat("V9D_Dust", (0.94, 0.90, 0.80), emit=0.10, rough=0.82)
    mat_dust_earth = _make_puff_mat("V9D_DustEarth", (0.76, 0.66, 0.50), emit=0.06, rough=0.86)
    mat_star = _make_puff_mat("V9D_StarWarm", (1.0, 0.58, 0.10), emit=0.82, rough=0.45)  # Warm balanced amber (no blown glare!)
    mat_sweat = _make_puff_mat("V9D_Sweat", (0.42, 0.82, 1.0), emit=0.22, rough=0.08)

    s01_puffs = [_make_yutapon_puff(f"V9D_S01P_{i}", fx_col, mat_dust, radius=0.10, seed=i) for i in range(6)]
    s04_puffs = [_make_yutapon_puff(f"V9D_S04P_{i}", fx_col, mat_dust, radius=0.09, seed=10 + i) for i in range(4)]
    s04_sweats = [_make_sweat_drop(f"V9D_S04S_{i}", fx_col, mat_sweat) for i in range(3)]
    s10_puffs = [_make_yutapon_puff(f"V9D_S10P_{i}", fx_col, mat_dust_earth if i % 2 else mat_dust, radius=0.15 + (i % 3) * 0.03, seed=20 + i) for i in range(10)]
    s10_star = _make_impact_star("V9D_S10Star", fx_col, mat_star, outer_r=0.78, inner_r=0.40, pts=10)
    s12_puffs = [_make_yutapon_puff(f"V9D_S12P_{i}", fx_col, mat_dust_earth, radius=0.26 + (i % 3) * 0.08, seed=40 + i) for i in range(8)]

    all_fx = s01_puffs + s04_puffs + s04_sweats + s10_puffs + [s10_star] + s12_puffs
    for ob in all_fx:
        _set_vis_recursive(ob, False, 0)

    # S01_GateEstablish — Single-bell alive camera push framing full JURASSIC PARK Gate + Rexy + Yutapon Stomp Puffs!
    sh = shots["S01_GateEstablish"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        bu = _bell_alive(u, 0.25)
        _key_camera(cam, focus, f, _lerp3((0.42, -4.18, 1.48), (-0.24, -2.95, 1.08), bu), _lerp3((0.0, 0.72, 1.38), (-0.10, 0.12, 0.92), bu), lens_mm=_lerp(29.0, 36.5, bu), fstop=3.4)
        for ob, (fs, dr, p0, p1) in zip(s01_puffs, [
            (f0 + 12, 14, (-0.34, 0.08, 0.04), (-0.64, 0.04, 0.18)),
            (f0 + 12, 14, ( 0.12, 0.08, 0.04), ( 0.42, 0.10, 0.18)),
            (f0 + 30, 15, (-0.36, -0.02, 0.04), (-0.68, -0.10, 0.20)),
            (f0 + 30, 15, ( 0.14, -0.02, 0.04), ( 0.44, -0.08, 0.20)),
            (f0 + 48, 15, (-0.34, -0.12, 0.04), (-0.66, -0.22, 0.22)),
            (f0 + 48, 15, ( 0.12, -0.12, 0.04), ( 0.44, -0.20, 0.22)),
        ]):
            _key_fx_burst_puff(ob, f, fs, dr, p0, p1, max_s=0.95)

    # S04_TinyArmsFail — Alive single-bell arc + PROPERLY placed cyan sweat drops beside Rexy's brow/temple!
    sh = shots["S04_TinyArmsFail"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        bu = _bell_alive(u, 0.25)
        _key_camera(cam, focus, f, _lerp3((-0.34, -2.55, 0.88), (0.62, -2.14, 0.72), bu), _lerp3((0.18, -0.08, 0.64), (0.28, -0.08, 0.56), bu), lens_mm=_lerp(37.0, 44.5, bu), fstop=2.8)
        # Fixed temple/brow position on V5 Rexy facing +X (root=-0.06, yaw=78°, brow ~ (0.30, -0.24, 0.94)!)
        for si, ob in enumerate(s04_sweats):
            fs = f0 + 18 + si * 18
            _key_fx_burst_puff(ob, f, fs, 16, (0.26 + si * 0.04, -0.34, 0.96), (0.44 + si * 0.09, -0.56, 0.70), max_s=1.10)
        for ob, (fs, dr, p0, p1) in zip(s04_puffs, [
            (f0 + 34, 14, (-0.18, 0.14, 0.04), (-0.42, 0.34, 0.18)),
            (f0 + 34, 14, ( 0.06, -0.26, 0.04), ( 0.30, -0.46, 0.18)),
            (f0 + 56, 14, (-0.18, 0.14, 0.04), (-0.44, 0.36, 0.20)),
            (f0 + 56, 14, ( 0.06, -0.26, 0.04), ( 0.32, -0.48, 0.20)),
        ]):
            _key_fx_burst_puff(ob, f, fs, dr, p0, p1, max_s=0.90)

    # S10_ImpactRangerCOD — Alive single-bell push-in + Balanced warm-amber comic star + Yutapon radial dust!
    sh = shots["S10_ImpactRangerCOD"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        bu = _bell_alive(u, 0.25)
        _key_camera(cam, focus, f, _lerp3((0.08, -3.28, 0.98), (0.42, -2.06, 0.62), bu), _lerp3((0.28, -0.10, 0.56), (0.34, -0.58, 0.44), bu), lens_mm=_lerp(33.5, 43.0, bu), fstop=2.9)
        for pi, ob in enumerate(s10_puffs):
            ang = pi * (2.0 * math.pi / len(s10_puffs))
            r1 = 1.42 if pi % 2 == 0 else 1.05
            _key_fx_burst_puff(
                ob, f, f0, 42 + (pi % 3) * 5,
                (0.58 + 0.24 * math.cos(ang), -0.10 + 0.24 * math.sin(ang), 0.12),
                (0.58 + r1 * math.cos(ang), -0.10 + r1 * math.sin(ang), 0.28 + (pi % 3) * 0.16),
                max_s=1.18 if pi % 2 == 0 else 0.90,
            )
        if f <= f0 + 18:
            su_s = (f - f0) / 18.0
            _set_vis_recursive(s10_star, True, f)
            sc_s = max(0.01, 1.32 * (math.sin(su_s * math.pi) ** 0.50))
            _key_obj_loc_rot_sc = (0.58, 0.08, 0.44)  # Placed slightly BEHIND meteor so Courier pops forward!
            _key_pose(s10_star, f, loc=_key_obj_loc_rot_sc, rot_deg=(90.0, su_s * 48.0, 0.0), scale=(sc_s, sc_s, 1.0))
        else:
            _set_vis_recursive(s10_star, False, f)

    # S12_BukitRisesYawn — Alive single-bell grand pullback framing Armored Bukit-Saurus Titan + Rexy w/ Robot Claws!
    sh = shots["S12_BukitRisesYawn"]
    f0, f1 = sh["start_frame"], sh["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        bu = _bell_alive(u, 0.24)
        _key_camera(cam, focus, f, _lerp3((0.18, -3.45, 1.12), (2.45, -7.85, 1.85), bu), _lerp3((0.0, 0.0, 1.05), (0.35, -0.35, 0.92), bu), lens_mm=_lerp(33.0, 26.0, bu), fstop=4.2)
        for pi, ob in enumerate(s12_puffs):
            ang = pi * (2.0 * math.pi / len(s12_puffs))
            _key_fx_burst_puff(
                ob, f, f0 + 4, 52,
                (2.1 * math.cos(ang), 1.6 * math.sin(ang), -0.35),
                (3.0 * math.cos(ang), 2.4 * math.sin(ang), 0.35 + (pi % 3) * 0.25),
                max_s=1.45,
            )

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Render ONLY those 4 showcase preview shots (326 frames @ 540x960, 10 spp OptiX)
    OUT_FRAMES.mkdir(parents=True, exist_ok=True)
    cull_cands = collect_cullable_environment_objects()
    render_frames = [f for sid in PREVIEW_SHOTS for f in range(shots[sid]["start_frame"], shots[sid]["end_frame"])]
    cull_sum = 0.0
    for idx, fr in enumerate(render_frames):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_sum += st["cull_ratio"]
        scene.render.filepath = str(OUT_FRAMES / f"f_{fr:04d}.png")
        bpy.ops.render.render(write_still=True)
        if (idx + 1) % 35 == 0 or idx == 0 or idx + 1 == len(render_frames):
            print(f"[V9D PREVIEW] {idx+1}/{len(render_frames)} f={fr:04d} culled={st['cull_ratio']*100:.0f}% elapsed={time.time()-t0:.1f}s", flush=True)

    # Verify true 3D camera smoothness directly in Blender!
    for sid in PREVIEW_SHOTS:
        a, b = shots[sid]["start_frame"], shots[sid]["end_frame"] - 1
        ds, dl = [], []
        prev = None
        for f in range(a, b + 1):
            scene.frame_set(f)
            p = cam.location.copy()
            l = cam.data.lens
            if prev is not None:
                ds.append((p - prev[0]).length)
                dl.append(abs(l - prev[1]))
            prev = (p, l)
        pks = sum(1 for i in range(1, len(ds) - 1) if ds[i] > ds[i - 1] and ds[i] > ds[i + 1])
        print(f"[V9D CAM3D] {sid}: peaks={pks} min_dp={min(ds):.4f} max_dp={max(ds):.4f} max_dl={max(dl):.4f}", flush=True)

    print(f"[V9D PREVIEW DONE] {len(render_frames)} frames in {time.time()-t0:.1f}s (avg_culled={cull_sum/len(render_frames)*100:.1f}%)", flush=True)


if __name__ == "__main__":
    main()
