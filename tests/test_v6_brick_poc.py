"""Stage 0 Visual Lookdev Proof-of-Concept: Real 3D Dinosaurs Converted to LEGO Batman (2026) Bricks!"""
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

from src.lego_brickifier_v6 import (
    build_bukit_saurus_lego_v6,
    build_raptor_blue_lego_v6,
    build_rexy_lego_v6,
    set_v6_dino_expression,
)
from src.scene_setup import configure_cycles_optix

QA_DIR = PROJECT_ROOT / "renders" / "qa"
QA_DIR.mkdir(parents=True, exist_ok=True)


def _setup_lego_batman_studio(scene: bpy.types.Scene) -> None:
    """Signature LEGO Batman (2026) rim-lit cinema studio (warm amber key + cool teal rim + wet dark ground)."""
    configure_cycles_optix(scene, samples=20)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.05
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100

    # Atmospheric teal-slate cinematic world (inspired directly by LEGO Batman 2026!)
    w = bpy.data.worlds.new("LegoBatmanWorld")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.09, 0.14, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.65
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Hybrid realistic dark wet pebbled stone ground plane
    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.name = "Ground"
    gmat = bpy.data.materials.new("WetStoneGround")
    gmat.use_nodes = True
    gnt = gmat.node_tree
    gbsdf = gnt.nodes["Principled BSDF"]
    gbsdf.inputs["Base Color"].default_value = (0.08, 0.09, 0.08, 1.0)
    gbsdf.inputs["Roughness"].default_value = 0.38
    gbsdf.inputs["Coat Weight"].default_value = 0.25
    fl.data.materials.append(gmat)

    # 1. Warm Golden Key Light (45 deg front-right)
    k = bpy.data.lights.new("WarmKey", "AREA")
    k.energy = 260.0
    k.color = (1.0, 0.88, 0.72)
    k.size = 2.6
    ko = bpy.data.objects.new("WarmKey", k)
    scene.collection.objects.link(ko)
    ko.location = Vector((2.6, -3.0, 2.8))
    ko.rotation_euler = (Vector((0, -0.3, 0.9)) - ko.location).to_track_quat("-Z", "Y").to_euler()

    # 2. Cool Teal-Cyan Rim Light (back-left -> catches EVERY chamfered LEGO brick edge!)
    r = bpy.data.lights.new("TealRim", "AREA")
    r.energy = 320.0
    r.color = (0.45, 0.78, 1.0)
    r.size = 2.4
    ro = bpy.data.objects.new("TealRim", r)
    scene.collection.objects.link(ro)
    ro.location = Vector((-2.8, 2.4, 2.2))
    ro.rotation_euler = (Vector((0, -0.2, 0.85)) - ro.location).to_track_quat("-Z", "Y").to_euler()

    # 3. Warm Amber Accent Rim (low back-right -> iconic LEGO Batman edge gleam!)
    a = bpy.data.lights.new("AmberRim", "AREA")
    a.energy = 160.0
    a.color = (1.0, 0.56, 0.22)
    a.size = 1.6
    ao = bpy.data.objects.new("AmberRim", a)
    scene.collection.objects.link(ao)
    ao.location = Vector((2.4, 1.8, 1.4))
    ao.rotation_euler = (Vector((0, -0.2, 0.8)) - ao.location).to_track_quat("-Z", "Y").to_euler()


def _aim_cam(cam: bpy.types.Object, loc: tuple[float, float, float], tgt: tuple[float, float, float], lens: float = 48.0) -> None:
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    _setup_lego_batman_studio(scene)

    col = bpy.data.collections.new("V6_Lookdev")
    scene.collection.objects.link  # keep scene collection
    scene.collection.children.link(col)

    rexy = build_rexy_lego_v6(col, target_height=1.50, stud_pitch=0.036)
    print(f"[REXY V6] bricks={rexy['brick_count']} bones={rexy['bone_count']} in {time.time()-t0:.1f}s", flush=True)

    t1 = time.time()
    blue = build_raptor_blue_lego_v6(col, target_height=0.78)
    blue["rig"].location = Vector((1.75, -0.65, 0.0))
    blue["rig"].rotation_euler = (0.0, 0.0, math.radians(-22.0))
    # Apply real Quaternius Velociraptor_Run pose at frame 6 to verify 29-bone animation transfer!
    run_act = next((a for a in bpy.data.actions if "Velociraptor_Run" in a.name), None)
    if run_act:
        blue["rig"].animation_data_create()
        blue["rig"].animation_data.action = run_act
        scene.frame_set(6)
    print(f"[BLUE V6] bricks={blue['brick_count']} bones={blue['bone_count']} in {time.time()-t1:.1f}s", flush=True)

    # Pose Rexy in dynamic IK stride + roar + S-curve tail via its 34-bone Connected IK Armature!
    pb = rexy["rig"].pose.bones
    pb["Hips"].location = Vector((0.0, 0.0, -0.05))
    pb["FootIK.L"].location = Vector((0.0, -0.14, 0.0))   # Left foot stepped forward & planted flat!
    pb["FootIK.R"].location = Vector((0.0,  0.12, 0.08))  # Right foot lifted mid-stride!
    pb["Jaw"].rotation_euler = (math.radians(22.0), 0.0, 0.0)
    pb["Neck1"].rotation_euler = (math.radians(-6.0), 0.0, math.radians(8.0))
    pb["Neck2"].rotation_euler = (math.radians(-5.0), 0.0, math.radians(6.0))
    pb["Tail1"].rotation_euler = (0.0, 0.0, math.radians(10.0))
    pb["Tail2"].rotation_euler = (0.0, 0.0, math.radians(12.0))
    pb["Tail3"].rotation_euler = (0.0, 0.0, math.radians(-14.0))
    pb["Tail4"].rotation_euler = (0.0, 0.0, math.radians(-14.0))
    set_v6_dino_expression(rexy, "fierce")
    set_v6_dino_expression(blue, "smug")
    bpy.context.view_layer.update()

    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    shots = [
        ("p0_rexy_34",   (2.35, -3.15, 1.30), (0.0, -0.25, 0.78), 42.0),
        ("p1_rexy_head", (0.78, -2.52, 1.38), (0.0, -1.55, 1.24), 56.0),
        ("p2_rexy_side", (4.10,  0.05, 0.95), (0.0, -0.05, 0.76), 50.0),
        ("p3_blue_34",   (2.70, -2.05, 0.62), (1.75, -0.60, 0.44), 48.0),
    ]
    paths = []
    for tag, loc, tgt, lens in shots:
        _aim_cam(cam, loc, tgt, lens)
        p = QA_DIR / f"v6_poc_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(p)

    print(f"[V6 POC DONE] Total {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
