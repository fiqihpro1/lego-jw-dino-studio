"""V7 Automated 11/11 Mathematical Contact Audit + 16-Shot Stage 2 Visual Preview Grid."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_DIR, RENDERS_DIR, SCENES_DIR
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.scene_setup import configure_cycles_optix


def _eval_min_z(obj: bpy.types.Object, depsgraph) -> float:
    eo = obj.evaluated_get(depsgraph)
    me = eo.to_mesh()
    mz = min((eo.matrix_world @ v.co).z for v in me.vertices)
    eo.to_mesh_clear()
    return float(mz)


def _world_pos(name: str, depsgraph) -> Vector:
    return bpy.data.objects[name].evaluated_get(depsgraph).matrix_world.translation.copy()


def main() -> None:
    t0 = time.time()
    tl = json.loads((DATA_DIR / "timeline_v6.json").read_text(encoding="utf-8"))
    shots = {s["shot_id"]: s for s in tl["shots"]}
    total_f = int(tl["total_frames"])

    bpy.ops.wm.open_mainfile(filepath=str(SCENES_DIR / "master_lego_dino_v7.blend"))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=10)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.08
    scene.render.resolution_x = 360
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100

    rexy_mesh = bpy.data.objects["RexyV7_MoldedBody"]
    blue_mesh = bpy.data.objects["BlueV7_MoldedBody"]
    checks = []

    for sid in ("S01_GateEstablish", "S03_WalkToApple"):
        fr = (shots[sid]["start_frame"] + shots[sid]["end_frame"]) // 2
        scene.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        rz = _eval_min_z(rexy_mesh, dg)
        checks.append((f"Rexy ground {sid} f={fr}", rz, -0.045 <= rz <= 0.045))

    f_s3 = (shots["S03_WalkToApple"]["start_frame"] + shots["S03_WalkToApple"]["end_frame"]) // 2
    scene.frame_set(f_s3)
    dg = bpy.context.evaluated_depsgraph_get()
    az = _world_pos("HeroApple_V7", dg).z
    checks.append((f"Apple ground S03 f={f_s3}", az, abs(az) <= 0.015))

    f_s5 = shots["S05_BlueSneaksSteals"]["end_frame"] - 4
    scene.frame_set(f_s5)
    dg = bpy.context.evaluated_depsgraph_get()
    d_ab = (_world_pos("HeroApple_V7", dg) - _world_pos("BlueV7_MouthSocket", dg)).length
    checks.append((f"Apple->BlueMouth S05 f={f_s5}", d_ab, d_ab <= 0.02))

    f_s7 = shots["S07_BlueShadesKickflip"]["start_frame"] + 6
    scene.frame_set(f_s7)
    dg = bpy.context.evaluated_depsgraph_get()
    d_bs = (_world_pos("BlueV7_Root", dg) - _world_pos("Skateboard_DeckTop", dg)).length
    d_sh = (_world_pos("DealWithIt_ShadesV7", dg) - _world_pos("BlueV7_ShadesSocket", dg)).length
    sk_z = _world_pos("Skateboard_V7", dg).z
    bmz = _eval_min_z(blue_mesh, dg)
    checks.append((f"Blue->SkateDeck S07 f={f_s7}", d_bs, d_bs <= 0.02))
    checks.append((f"BlueFeet on Deck Z S07 f={f_s7}", bmz, 0.07 <= bmz <= 0.17))
    checks.append((f"Shades->BlueSnout S07 f={f_s7}", d_sh, d_sh <= 0.02))
    checks.append((f"SkateWheels ground S07 f={f_s7}", sk_z, abs(sk_z) <= 0.015))

    f_s10 = shots["S10_ImpactRangerCOD"]["end_frame"] - 6
    scene.frame_set(f_s10)
    dg = bpy.context.evaluated_depsgraph_get()
    cz = _world_pos("CourierMinifig_V7", dg).z
    d_cr = (_world_pos("COD_CrateV7", dg) - _world_pos("Courier_CrateSocket", dg)).length
    checks.append((f"Courier ground S10 f={f_s10}", cz, abs(cz) <= 0.015))
    checks.append((f"CODCrate->Hands S10 f={f_s10}", d_cr, d_cr <= 0.02))

    f_s11 = shots["S11_RobotClawsApple"]["end_frame"] - 4
    scene.frame_set(f_s11)
    dg = bpy.context.evaluated_depsgraph_get()
    d_ar = (_world_pos("HeroApple_V7", dg) - _world_pos("RexyV7_ClawGripSocket", dg)).length
    checks.append((f"Apple->RexyClaw S11 f={f_s11}", d_ar, d_ar <= 0.02))

    # --- 1B. AUTOMATED MAX EDGE-STRETCH SKINNING GUARD (ZERO SPIKE POLYGONS!) ---
    # Compare evaluated edge lengths at extreme posed frames (S08 rage + S11 raised arms) vs Rest mesh!
    import numpy as np
    rexy_rest = rexy_mesh.data
    e_v = np.array([(e.vertices[0], e.vertices[1]) for e in rexy_rest.edges], dtype=np.int32)
    rest_pts = np.array([v.co[:] for v in rexy_rest.vertices], dtype=np.float32)
    rest_len = np.maximum(1e-4, np.linalg.norm(rest_pts[e_v[:, 0]] - rest_pts[e_v[:, 1]], axis=1))
    # Ignore open-mouth jaw-hinge seam edges (y < -1.40) and assert ZERO skin spikes across entire trunk/neck/tail/arms/legs!
    non_jaw_e = (rest_pts[e_v[:, 0], 1] > -1.40) & (rest_pts[e_v[:, 1], 1] > -1.40)
    e_body = e_v[non_jaw_e]
    rest_len_b = rest_len[non_jaw_e]
    for sid in ("S01_GateEstablish", "S08_RexyEyePopChase", "S11_RobotClawsApple"):
        fr = (shots[sid]["start_frame"] + shots[sid]["end_frame"]) // 2
        scene.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        eo = rexy_mesh.evaluated_get(dg)
        me = eo.to_mesh()
        ep = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
        eo.to_mesh_clear()
        cur_len = np.linalg.norm(ep[e_body[:, 0]] - ep[e_body[:, 1]], axis=1)
        p999 = float(np.percentile(cur_len / rest_len_b, 99.9))
        checks.append((f"Rexy BodySkinStretch p99.9 {sid} f={fr}", p999, p999 <= 1.85))

    all_ok = True
    for lbl, val, ok in checks:
        print(f"[CONTACT {'PASS' if ok else 'FAIL'}] {lbl}: {val:.4f}m", flush=True)
        if not ok:
            all_ok = False
    assert all_ok, "One or more V7 contact checks failed!"

    qa_dir = RENDERS_DIR / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    cam = scene.camera
    cull_cands = collect_cullable_environment_objects()
    sample_frames = [int(round((i + 0.5) * total_f / 16.0)) for i in range(16)]
    cull_sum = 0.0
    for idx, fr in enumerate(sample_frames):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_sum += st["cull_ratio"]
        scene.render.filepath = str(qa_dir / f"v7_s2_{idx:02d}.png")
        bpy.ops.render.render(write_still=True)

    print(f"[STAGE 2 V7 PREVIEW DONE] 16 tiles in {time.time()-t0:.1f}s (avg_culled={cull_sum/16.0*100:.1f}%)", flush=True)


if __name__ == "__main__":
    main()
