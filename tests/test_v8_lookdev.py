"""Stage 0 Visual Lookdev Audit for V8: Part-Cut Molded LEGO Dinosaurs + Real External 3D Jungle World!"""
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

from src.lego_jw_parted_v8 import (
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

QA_DIR = PROJECT_ROOT / "renders" / "qa"
QA_DIR.mkdir(parents=True, exist_ok=True)


def _aim_cam(cam: bpy.types.Object, loc, tgt, lens: float = 44.0) -> None:
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=18)
    setup_v8_jw_lighting(scene)
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100

    world = build_v8_external_isla_nublar_world(scene)
    props = build_v8_smooth_molded_props(scene, world["plateau_root"])
    # Hide unused props for clean lookdev stage
    for k in ("shades",):
        props[k].hide_render = True
    for o in (props["courier"]["root"], props["meteor"]["root"], props["mark_e"]):
        o.hide_render = True
        for ch in o.children_recursive:
            ch.hide_render = True

    col = bpy.data.collections.new("V8_Lookdev")
    scene.collection.children.link(col)

    rexy = build_rexy_parted_v8(col, target_height=1.50)
    blue = build_raptor_blue_parted_v8(col, target_height=0.78)
    blue["root"].location = Vector((1.15, -0.85, 0.0))
    blue["root"].rotation_euler = (0.0, 0.0, math.radians(-38.0))
    props["skate"]["root"].location = Vector((1.15, -1.55, 0.0))
    props["apple"].location = Vector((0.35, -1.15, 0.0))

    # Pose Rexy natural weighted stride + roaring jaw + S-curve tail!
    pb = rexy["rig"].pose.bones
    pb["Hips"].location = Vector((0.0, 0.0, -0.04))
    pb["FootIK.L"].location = Vector((0.0, -0.14, 0.0))
    pb["FootIK.R"].location = Vector((0.0,  0.12, 0.06))
    pb["Jaw"].rotation_euler = (math.radians(20.0), 0.0, 0.0)
    pb["Neck1"].rotation_euler = (math.radians(-6.0), 0.0, math.radians(8.0))
    pb["Tail1"].rotation_euler = (0.0, 0.0, math.radians(10.0))
    pb["Tail2"].rotation_euler = (0.0, 0.0, math.radians(12.0))
    pb["Tail3"].rotation_euler = (0.0, 0.0, math.radians(-14.0))
    set_v8_dino_expression(rexy, "fierce")
    set_v8_dino_expression(blue, "smug")
    bpy.context.view_layer.update()

    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    shots = [
        ("p0_rexy_world", (1.65, -3.75, 1.25), (0.05,  0.35, 1.05), 34.0),
        ("p1_rexy_head",  (0.95, -2.55, 1.32), (0.00, -1.35, 1.16), 52.0),
        ("p2_rexy_side",  (3.65, -0.10, 0.92), (0.00,  0.05, 0.80), 46.0),
        ("p3_blue_world", (2.15, -2.15, 0.65), (1.10, -0.78, 0.44), 44.0),
    ]
    for tag, loc, tgt, lens in shots:
        _aim_cam(cam, loc, tgt, lens)
        scene.render.filepath = str(QA_DIR / f"v8_poc_{tag}.png")
        bpy.ops.render.render(write_still=True)

    print(f"[V8 PART-CUT + EXT WORLD LOOKDEV DONE] Total {time.time()-t0:.1f}s (rexy_bones={rexy['bone_count']}, blue_bones={blue['bone_count']})", flush=True)


if __name__ == "__main__":
    main()
