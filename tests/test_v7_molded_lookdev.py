"""Stage 0 Visual Lookdev Check for V7 Official Smooth Molded LEGO Jurassic World (ZH4lEQqJnEo) Dinosaurs!"""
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

from src.lego_jw_molded_v7 import (
    build_raptor_blue_molded_v7,
    build_rexy_molded_v7,
    set_v7_dino_expression,
)
from src.scene_setup import configure_cycles_optix

QA_DIR = PROJECT_ROOT / "renders" / "qa"
QA_DIR.mkdir(parents=True, exist_ok=True)


def _aim_cam(cam: bpy.types.Object, loc, tgt, lens: float = 46.0) -> None:
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=20)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.08
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100

    # Warm sunlit LEGO Jurassic World lighting matching ZH4lEQqJnEo (final_step_52.png)!
    w = bpy.data.worlds.new("V7LookdevWorld")
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.24, 0.30, 0.34, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    gm = bpy.data.materials.new("V7Floor")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.22, 0.19, 0.15, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.52
    fl.data.materials.append(gm)

    k = bpy.data.lights.new("WarmSun", "SUN")
    k.energy = 4.0
    k.color = (1.0, 0.92, 0.78)
    k.angle = math.radians(2.2)
    ko = bpy.data.objects.new("WarmSun", k)
    scene.collection.objects.link(ko)
    ko.rotation_euler = (math.radians(48.0), 0.0, math.radians(-38.0))

    r = bpy.data.lights.new("CoolRim", "AREA")
    r.energy = 260.0
    r.color = (0.68, 0.86, 1.0)
    r.size = 3.0
    ro = bpy.data.objects.new("CoolRim", r)
    scene.collection.objects.link(ro)
    ro.location = Vector((-2.8, 2.5, 2.4))
    ro.rotation_euler = (Vector((0, -0.3, 0.8)) - ro.location).to_track_quat("-Z", "Y").to_euler()

    col = bpy.data.collections.new("V7_Lookdev")
    scene.collection.children.link(col)

    rexy = build_rexy_molded_v7(col, target_height=1.50)
    blue = build_raptor_blue_molded_v7(col, target_height=0.78)
    blue["root"].location = Vector((1.70, -0.60, 0.0))
    blue["root"].rotation_euler = (0.0, 0.0, math.radians(-24.0))

    # Pose Rexy mid-stride + roaring with smooth 30-bone IK!
    pb = rexy["rig"].pose.bones
    pb["Hips"].location = Vector((0.0, 0.0, -0.05))
    pb["FootIK.L"].location = Vector((0.0, -0.14, 0.0))
    pb["FootIK.R"].location = Vector((0.0,  0.12, 0.08))
    pb["Jaw"].rotation_euler = (math.radians(20.0), 0.0, 0.0)
    pb["Neck1"].rotation_euler = (math.radians(-6.0), 0.0, math.radians(8.0))
    pb["Tail1"].rotation_euler = (0.0, 0.0, math.radians(10.0))
    pb["Tail2"].rotation_euler = (0.0, 0.0, math.radians(12.0))
    pb["Tail3"].rotation_euler = (0.0, 0.0, math.radians(-14.0))
    set_v7_dino_expression(rexy, "fierce")
    set_v7_dino_expression(blue, "smug")
    bpy.context.view_layer.update()

    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    shots = [
        ("p0_rexy_34",   (2.35, -3.15, 1.28), (0.0, -0.25, 0.78), 42.0),
        ("p1_rexy_head", (0.78, -2.52, 1.38), (0.0, -1.55, 1.24), 56.0),
        ("p2_rexy_side", (4.10,  0.05, 0.95), (0.0, -0.05, 0.78), 50.0),
        ("p3_blue_34",   (2.65, -1.95, 0.62), (1.70, -0.58, 0.44), 48.0),
    ]
    for tag, loc, tgt, lens in shots:
        _aim_cam(cam, loc, tgt, lens)
        scene.render.filepath = str(QA_DIR / f"v7_poc_{tag}.png")
        bpy.ops.render.render(write_still=True)

    print(f"[V7 MOLDED LOOKDEV DONE] Total {time.time()-t0:.1f}s (rexy_bones={rexy['bone_count']}, blue_bones={blue['bone_count']})", flush=True)


if __name__ == "__main__":
    main()
