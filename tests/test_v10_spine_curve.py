"""Visual + Mathematical Stress Test for V10 Full-Body Curved-Spine Rig (S-Curve, Roar Arch, Lunge Crouch!)."""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import QA_DIR
from src.dino_rig_v10 import attach_curved_spine_v10, pose_curved_body_v10
from src.lego_characters import _set_vis_recursive
from src.lego_jw_models_v9 import build_all_characters_v9
from src.lego_jw_world_v9 import build_world_v9, setup_v9_ricks_aerial_mist_and_lighting
from src.scene_setup import configure_cycles_optix


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=12)
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100

    setup_v9_ricks_aerial_mist_and_lighting(scene)
    world = build_world_v9()
    cast = build_all_characters_v9(world["plateau_parent"])
    rex = attach_curved_spine_v10(cast["trex"], cast["collection"], kind="rexy")
    blue = attach_curved_spine_v10(cast["raptor_blue"], cast["collection"], kind="blue")

    print(f"[V10 RIG] Rexy bound={len(rex['bound_meshes'])} meshes, Blue bound={len(blue['bound_meshes'])} meshes", flush=True)
    _set_vis_recursive(rex["claw_l"], False)
    _set_vis_recursive(rex["claw_r"], False)
    _set_vis_recursive(cast["ranger"]["root"], False)
    _set_vis_recursive(cast["apple"], False)
    _set_vis_recursive(cast["skateboard"]["root"], False)
    _set_vis_recursive(cast["cod_box"], False)
    _set_vis_recursive(cast["meteor"]["root"], False)

    rex["root"].location = Vector((-0.38, 0.0, 0.0))
    rex["root"].rotation_euler = (0.0, 0.0, math.radians(65.0))
    blue["root"].location = Vector((0.62, -0.35, 0.0))
    blue["root"].rotation_euler = (0.0, 0.0, math.radians(-42.0))

    cam_d = bpy.data.cameras.new("SpineTestCam")
    cam = bpy.data.objects.new("SpineTestCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    poses = [
        ("NEUTRAL REST",  1, (0.0, 0.0, 0.0, 0.0, 0.0)),
        ("ROAR ARCH UP", 10, (-28.0, 12.0, 8.0, 18.0, -14.0)),
        ("LUNGE S-CURVE", 20, (24.0, -28.0, -10.0, -22.0, 10.0)),
    ]
    torso = bpy.data.objects["Rexy_TorsoV9"]
    verts_ref = None
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for i, (lbl, fr, (arch, yaw, roll, hy, hp)) in enumerate(poses):
        pose_curved_body_v10(rex, fr, fr / 24.0, arch_pitch=arch, side_curve_yaw=yaw, twist_roll=roll, breath_amp=0.0, tail_wave_amp=16.0, head_yaw_lead=hy, head_pitch_lead=hp)
        pose_curved_body_v10(blue, fr, fr / 24.0, arch_pitch=-arch * 0.7, side_curve_yaw=-yaw * 0.85, twist_roll=-roll * 0.5, breath_amp=0.0, tail_wave_amp=18.0)
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        eo = torso.evaluated_get(dg)
        me = eo.to_mesh()
        pts = [tuple(eo.matrix_world @ v.co) for v in me.vertices]
        eo.to_mesh_clear()
        if verts_ref is None:
            verts_ref = pts
            disp = 0.0
        else:
            disp = max(math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) for a, b in zip(pts, verts_ref))
        print(f"[V10 SPINE {lbl}] max_torso_vertex_bend={disp:.4f}m", flush=True)
        if i > 0:
            assert disp > 0.04, f"Torso did not visibly curve on {lbl}! disp={disp}"

        p = Vector((0.35, -2.55, 0.96)) if i < 2 else Vector((0.25, -2.75, 1.48))
        t = Vector((-0.02, 0.0, 0.72))
        cam.location = p
        cam.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler("XYZ")
        cam.data.lens = 34.0
        scene.render.filepath = str(QA_DIR / f"v10_spine_{i}.png")
        bpy.ops.render.render(write_still=True)

    print(f"[V10 SPINE TEST PASS] in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
