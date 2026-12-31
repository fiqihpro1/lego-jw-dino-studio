"""Stage 0 V9 Lookdev Audit: 6-Panel Hero Showcase of Super-Detailed V5-Style Models & World."""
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

from src.config import QA_DIR, SCENES_DIR
from src.lego_characters import _set_vis_recursive
from src.lego_jw_models_v5 import set_dino_mood_v5
from src.lego_jw_models_v9 import build_all_characters_v9
from src.lego_jw_world_v9 import build_world_v9, setup_v9_ricks_aerial_mist_and_lighting
from src.scene_setup import configure_cycles_optix


def _aim_cam(cam: bpy.types.Object, pos: tuple[float, float, float], tgt: tuple[float, float, float], lens: float = 42.0) -> None:
    cam.location = Vector(pos)
    d = Vector(tgt) - Vector(pos)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler("XYZ")
    cam.data.lens = lens


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=16)
    scene.render.resolution_x = 540
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100

    setup_v9_ricks_aerial_mist_and_lighting(scene)
    world = build_world_v9()
    cast = build_all_characters_v9(world["plateau_parent"])

    rex = cast["trex"]
    blue = cast["raptor_blue"]
    ranger = cast["ranger"]
    apple = cast["apple"]
    skate = cast["skateboard"]["root"]
    cod = cast["cod_box"]
    meteor = cast["meteor"]["root"]
    bukit = world["bukit_saurus"]

    # Place cast nicely across the clearing for crisp 6-panel inspection
    rex["root"].location = Vector((-0.55, 0.15, 0.0))
    rex["root"].rotation_euler = (0.0, 0.0, math.radians(32.0))
    rex["jaw"].rotation_euler = (math.radians(-20.0), 0.0, 0.0)
    set_dino_mood_v5(rex, "fierce")
    _set_vis_recursive(rex["claw_l"], False)
    _set_vis_recursive(rex["claw_r"], False)

    blue["root"].location = Vector((0.68, -0.18, 0.0))
    blue["root"].rotation_euler = (0.0, 0.0, math.radians(-58.0))
    blue["jaw"].rotation_euler = (math.radians(-12.0), 0.0, 0.0)
    set_dino_mood_v5(blue, "smug")
    _set_vis_recursive(blue["shades"], True)

    ranger["root"].location = Vector((0.05, -0.95, 0.0))
    ranger["root"].rotation_euler = (0.0, 0.0, math.radians(12.0))
    ranger["arm_l"].rotation_euler = (math.radians(78.0), 0.0, 0.0)
    ranger["arm_r"].rotation_euler = (math.radians(78.0), 0.0, 0.0)

    apple.location = Vector((-0.36, -0.98, 0.0))
    skate.location = Vector((0.52, -1.12, 0.0))
    skate.rotation_euler = (0.0, 0.0, math.radians(65.0))
    cod.location = Vector((0.05, -1.15, 0.28))
    meteor.location = Vector((1.05, -0.82, 0.02))
    meteor.scale = Vector((0.52, 0.52, 0.52))
    cast["meteor"]["shell_l"].location = Vector((0.18, 0.0, 0.0))
    cast["meteor"]["shell_r"].location = Vector((-0.18, 0.0, 0.0))

    # Show Bukit-Saurus slightly raised for P6 inspection!
    world["plateau_parent"].location = Vector((0.0, 0.0, 0.0))
    _set_vis_recursive(bukit["shell_root"], True)
    bukit["neck"].location = Vector((1.28, -1.20, -0.35))

    cam_d = bpy.data.cameras.new("LookdevCamV9")
    cam_d.clip_start = 0.05
    cam_d.clip_end = 120.0
    cam = bpy.data.objects.new("LookdevCamV9", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    QA_DIR.mkdir(parents=True, exist_ok=True)
    panels = [
        ("P1: REXY HEAD ARMOR & FANGS", (0.20, -1.16, 1.12), (-0.36, -0.18, 0.99), 50.0, False),
        ("P2: REXY 3/4 + GATE + JUNGLE", (0.78, -2.75, 1.16), (-0.32, 0.25, 0.92), 32.0, False),
        ("P3: RAPTOR BLUE + SICKLE CLAW", (0.76, -0.78, 0.34), (0.68, -0.18, 0.22), 40.0, False),
        ("P4: ROBOT CLAWS + HYDRAULICS", (0.62, -1.25, 0.90), (-0.28, -0.28, 0.72), 40.0, True),
        ("P5: COURIER + COD + PROPS", (0.28, -2.42, 0.56), (0.24, -0.96, 0.30), 38.0, False),
        ("P6: BUKIT-SAURUS ARMORED TITAN", (3.65, -4.95, 0.42), (1.35, -1.65, -0.45), 32.0, False),
    ]
    paths = []
    for i, (lbl, pos, tgt, lens, show_claws) in enumerate(panels):
        _set_vis_recursive(rex["claw_l"], show_claws)
        _set_vis_recursive(rex["claw_r"], show_claws)
        if i == 5:
            # Lift plateau temporarily so Bukit-Saurus armored legs/head are completely clear!
            world["plateau_parent"].location = Vector((0.0, 0.0, 1.85))
            pos = (pos[0] + 0.55, pos[1] - 0.55, pos[2] + 1.55)
            tgt = (tgt[0], tgt[1], tgt[2] + 1.25)
        else:
            world["plateau_parent"].location = Vector((0.0, 0.0, 0.0))
        _aim_cam(cam, pos, tgt, lens=lens)
        out_p = QA_DIR / f"v9_s0_{i}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        paths.append((lbl, out_p))

    # Save checkpoint blend for quick tweaks
    bpy.ops.wm.save_as_mainfile(filepath=str(SCENES_DIR / "_tmp_v9_lookdev.blend"))
    print(f"STAGE 0 V9 DETAILED LOOKDEV DONE in {time.time()-t0:.1f}s ({len(panels)} panels rendered)")


if __name__ == "__main__":
    main()
