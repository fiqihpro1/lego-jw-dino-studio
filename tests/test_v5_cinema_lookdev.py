"""Stage 1 V5 Cinema Lookdev Audit: Compare Hard-Surface Sculpted Rexy, Crouched Raptor Blue, 3D Eyes & Feathered Jungle vs RTV Reference!"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bpy
from mathutils import Vector

from src.config import QA_DIR
from src.lego_bricks import clear_mesh_cache
from src.lego_characters import _set_vis_recursive
from src.lego_jurassic_materials import clear_v4_material_cache
from src.lego_jw_models_v5 import build_all_characters_v5, set_dino_mood_v5
from src.lego_jw_world_v5 import build_world_v5, setup_v5_jw_cinema_lighting
from src.lego_materials import clear_material_cache
from src.scene_setup import configure_cycles_optix, point_camera_at


def run_lookdev():
    t_build = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()
    clear_v4_material_cache()

    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=26)
    light_rig = setup_v5_jw_cinema_lighting(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]

    world = build_world_v5()
    cast = build_all_characters_v5(world["plateau_parent"])
    print(f"[V5 LOOKDEV] Built hard-surface V5 sculpted world + cast in {time.time()-t_build:.2f}s (meshes={len(bpy.data.meshes)})", flush=True)

    for o in [
        cast["trex"]["claw_l"], cast["trex"]["claw_r"],
        cast["trex"]["eye_pop_l"], cast["trex"]["eye_pop_r"],
        cast["meteor"]["root"], cast["mark_question"], cast["mark_exclaim"],
        *cast["stud_pool"],
    ]:
        _set_vis_recursive(o, False)
    for leg in world["bukit_saurus"]["legs"]:
        _set_vis_recursive(leg, False)

    # Pose Rexy naturally leaning forward with slight weight shift & 3D eyes glancing toward camera!
    trex = cast["trex"]
    trex["root"].location = Vector((-0.38, -0.10, 0.0))
    trex["root"].rotation_euler = (0.0, 0.0, math.radians(32.0))
    trex["body"].rotation_euler = (math.radians(8.0), math.radians(-3.0), 0.0)
    trex["neck"].rotation_euler = (math.radians(-6.0), 0.0, math.radians(-12.0))
    trex["head"].rotation_euler = (math.radians(-4.0), math.radians(4.0), math.radians(-10.0))
    trex["jaw"].rotation_euler = (math.radians(24.0), 0.0, 0.0)
    set_dino_mood_v5(trex, "fierce", look_yaw_deg=-12.0, look_pitch_deg=-4.0)

    # Pose Velociraptor Blue in EXACT 12:26 crouched horizontal predatory pose looking at Apple!
    blue = cast["raptor_blue"]
    blue["root"].location = Vector((0.32, -0.38, 0.0))
    blue["root"].rotation_euler = (0.0, 0.0, math.radians(-42.0))
    blue["body"].rotation_euler = (math.radians(16.0), 0.0, 0.0)
    blue["neck"].rotation_euler = (math.radians(-10.0), 0.0, math.radians(14.0))
    blue["head"].rotation_euler = (math.radians(-6.0), math.radians(-6.0), math.radians(12.0))
    blue["beak"].rotation_euler = (math.radians(8.0), 0.0, 0.0)
    set_dino_mood_v5(blue, "smug", look_yaw_deg=14.0, look_pitch_deg=-4.0)

    cast["apple"].location = Vector(world["apple_pedestal_world"])

    ranger = cast["ranger"]
    ranger["root"].location = Vector((0.92, -0.62, 0.0))
    ranger["root"].rotation_euler = (0.0, 0.0, math.radians(-18.0))
    ranger["arm_r"].rotation_euler = (math.radians(-68.0), 0.0, 0.0)
    ranger["arm_l"].rotation_euler = (math.radians(-135.0), math.radians(15.0), 0.0)
    cast["cod_box"].location = Vector((0.76, -0.84, 0.25))
    cast["cod_box"].rotation_euler = (0.0, 0.0, math.radians(-18.0))

    scene.render.resolution_x = 540
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    QA_DIR.mkdir(parents=True, exist_ok=True)

    shots = [
        ("v5_ld_0.png", "1. V5 Sculpted Rexy + 3D Eye Socket", (-0.08, -1.78, 0.96), (-0.34, -0.14, 0.92), 48.0),
        ("v5_ld_1.png", "2. V5 Crouched Raptor Blue (12:26 Match!)", (0.14, -1.48, 0.62), (0.34, -0.34, 0.28), 48.0),
        ("v5_ld_2.png", "3. V5 Rexy Full Body + 3-Joint Grounding", (-0.05, -2.55, 0.84), (-0.32, -0.12, 0.64), 40.0),
        ("v5_ld_3.png", "4. V5 Feathered Jungle + Gate + Shadow Gobo", (0.05, -3.65, 1.35), (0.05, 0.55, 1.05), 32.0),
    ]

    tiles = []
    for fn, label, cpos, tgt, lens in shots:
        point_camera_at(cam, focus, cpos, tgt, roll_deg=0.0)
        cam.data.lens = lens
        cam.data.dof.aperture_fstop = 3.6
        bpy.context.view_layer.update()
        out_p = QA_DIR / fn
        scene.render.filepath = str(out_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V5 LOOKDEV] {label} rendered in {time.time()-t0:.2f}s", flush=True)
        tiles.append({"path": str(out_p), "label": label})

    man = QA_DIR / "v5_lookdev_manifest.json"
    out_sheet = QA_DIR / "stage1_v5_cinema_lookdev.jpg"
    man.write_text(json.dumps({"tiles": tiles, "out": str(out_sheet)}, indent=2), encoding="utf-8")
    stitch = "\n".join([
        "import json",
        "from PIL import Image, ImageDraw, ImageFont",
        f"m = json.load(open(r'{man}', encoding='utf-8'))",
        "font = ImageFont.truetype(r'C:\\Windows\\Fonts\\arialbd.ttf', 20)",
        "imgs = []",
        "for t in m['tiles']:",
        "    im = Image.open(t['path']).convert('RGB')",
        "    d = ImageDraw.Draw(im)",
        "    d.rectangle([(0, 0), (im.width, 44)], fill=(14, 18, 22))",
        "    d.text((12, 10), t['label'], fill=(255, 224, 62), font=font)",
        "    imgs.append(im)",
        "w, h = imgs[0].size",
        "g = Image.new('RGB', (w * 2, h * 2))",
        "for i, im in enumerate(imgs):",
        "    g.paste(im, ((i % 2) * w, (i // 2) * h))",
        "g.save(m['out'], quality=94)",
    ])
    subprocess.run(["python", "-c", stitch], check=True)
    print(f"[V5 LOOKDEV DONE] -> {out_sheet}", flush=True)


if __name__ == "__main__":
    run_lookdev()
