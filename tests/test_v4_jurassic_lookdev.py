"""Stage 1 V4 Lookdev Test: Render 4 hero angles of Official Molded LEGO Jurassic Park Rexy, Blue, Ranger & Gate."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bpy
from mathutils import Vector

from src.config import QA_DIR
from src.lego_bricks import clear_mesh_cache
from src.lego_characters import _set_vis_recursive, set_trex_expression
from src.lego_jurassic_dinosaurs import build_all_characters_v4
from src.lego_jurassic_materials import clear_v4_material_cache
from src.lego_jurassic_world import build_world_v4
from src.lego_materials import clear_material_cache
from src.scene_setup import configure_cycles_optix, point_camera_at, setup_v3_kid_friendly_lighting


def run_lookdev():
    t_build = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()
    clear_v4_material_cache()

    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=24)
    light_rig = setup_v3_kid_friendly_lighting(scene)
    # Warm golden Isla Nublar jungle daylight (matching 12:26 crisp outdoor sun & soft shadows!)
    light_rig["sun"].data.energy = 4.2
    light_rig["sun"].data.angle = math.radians(3.4)
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.06
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]

    world = build_world_v4()
    cast = build_all_characters_v4(world["plateau_parent"])
    print(f"[V4 LOOKDEV] Built full Jurassic Park world + molded cast in {time.time()-t_build:.2f}s (meshes={len(bpy.data.meshes)})", flush=True)

    # Hide unused props & position all hero characters cleanly for 4-panel inspection!
    for o in [
        cast["trex"]["claw_l"], cast["trex"]["claw_r"],
        cast["trex"]["eye_pop_l"], cast["trex"]["eye_pop_r"],
        cast["meteor"]["root"], cast["mark_question"], cast["mark_exclaim"],
        *cast["stud_pool"],
    ]:
        _set_vis_recursive(o, False)
    for leg in world["bukit_saurus"]["legs"]:
        _set_vis_recursive(leg, False)

    # Pose Rexy Hero 3/4 with open roaring jaw & back studs visible
    trex = cast["trex"]
    trex["root"].location = Vector((-0.38, -0.10, 0.0))
    trex["root"].rotation_euler = (0.0, 0.0, math.radians(28.0))
    trex["jaw"].rotation_euler = (math.radians(26.0), 0.0, 0.0)
    set_trex_expression(trex, "fierce")

    # Pose Velociraptor Blue right beside glossy red LEGO Apple on pedestal rock!
    blue = cast["raptor_blue"]
    blue["root"].location = Vector((0.36, -0.35, 0.0))
    blue["root"].rotation_euler = (0.0, 0.0, math.radians(-38.0))
    cast["apple"].location = Vector(world["apple_pedestal_world"])

    # Pose Classic LEGO Ranger Minifigure holding printed COD Crate!
    ranger = cast["ranger"]
    ranger["root"].location = Vector((0.92, -0.62, 0.0))
    ranger["root"].rotation_euler = (0.0, 0.0, math.radians(-18.0))
    ranger["arm_r"].rotation_euler = (math.radians(-68.0), 0.0, 0.0)
    ranger["arm_l"].rotation_euler = (math.radians(-135.0), math.radians(15.0), 0.0)
    cast["cod_box"].location = Vector((0.76, -0.84, 0.25))
    cast["cod_box"].rotation_euler = (0.0, 0.0, math.radians(-18.0))

    cast["skateboard"]["root"].location = Vector((0.12, -0.92, 0.0))
    cast["skateboard"]["root"].rotation_euler = (0.0, 0.0, math.radians(-55.0))
    cast["frog"]["root"].location = Vector(world["frog_spot_world"])

    scene.render.resolution_x = 540
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    QA_DIR.mkdir(parents=True, exist_ok=True)

    shots = [
        ("v4_ld_0.png", "1. Molded Rexy 3/4 + Back Studs", (-0.15, -2.05, 0.92), (-0.34, -0.10, 0.82), 44.0),
        ("v4_ld_1.png", "2. Molded Raptor Blue + Apple", (0.18, -1.55, 0.48), (0.42, -0.28, 0.30), 48.0),
        ("v4_ld_2.png", "3. LEGO Ranger Minifig + COD", (0.58, -1.85, 0.56), (0.84, -0.68, 0.40), 50.0),
        ("v4_ld_3.png", "4. Hybrid Jurassic Park Gate Jungle", (0.05, -3.55, 1.32), (0.05, 0.55, 1.05), 32.0),
    ]

    tiles = []
    for fn, label, cpos, tgt, lens in shots:
        point_camera_at(cam, focus, cpos, tgt)
        cam.data.lens = lens
        cam.data.dof.aperture_fstop = 3.6
        bpy.context.view_layer.update()
        out_p = QA_DIR / fn
        scene.render.filepath = str(out_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V4 LOOKDEV] {label} rendered in {time.time()-t0:.2f}s", flush=True)
        tiles.append({"path": str(out_p), "label": label})

    man = QA_DIR / "v4_lookdev_manifest.json"
    out_sheet = QA_DIR / "stage1_v4_jurassic_lookdev.jpg"
    man.write_text(json.dumps({"tiles": tiles, "out": str(out_sheet)}, indent=2), encoding="utf-8")
    stitch = "\n".join([
        "import json",
        "from PIL import Image, ImageDraw, ImageFont",
        f"m = json.load(open(r'{man}', encoding='utf-8'))",
        "font = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 22)",
        "imgs = []",
        "for t in m['tiles']:",
        "    im = Image.open(t['path']).convert('RGB')",
        "    d = ImageDraw.Draw(im)",
        "    d.rectangle([(0, 0), (im.width, 44)], fill=(14, 18, 22))",
        "    d.text((12, 10), t['label'], fill=(255, 220, 62), font=font)",
        "    imgs.append(im)",
        "w, h = imgs[0].size",
        "g = Image.new('RGB', (w * 2, h * 2))",
        "for i, im in enumerate(imgs):",
        "    g.paste(im, ((i % 2) * w, (i // 2) * h))",
        "g.save(m['out'], quality=94)",
    ])
    subprocess.run(["python", "-c", stitch], check=True)
    print(f"[V4 LOOKDEV DONE] -> {out_sheet}", flush=True)


if __name__ == "__main__":
    run_lookdev()
