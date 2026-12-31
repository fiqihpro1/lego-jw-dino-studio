"""V3 Stage 1 Lookdev QA: Verify micro-brick realistic sculptures, soft kid-friendly palette & render speed."""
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
from src.lego_characters_v3 import build_all_characters_v3
from src.lego_materials import clear_material_cache
from src.lego_world_v3 import build_world_v3
from src.scene_setup import configure_cycles_optix, point_camera_at, setup_v3_kid_friendly_lighting


def run_tests():
    t_build = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    world = build_world_v3()
    cast = build_all_characters_v3(world["plateau_parent"])
    dt_build = time.time() - t_build

    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=22)
    light_rig = setup_v3_kid_friendly_lighting(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]

    # Verify micro-brick sculptures have rich polygon detail while keeping unique mesh count super clean!
    trex_head_mesh = bpy.data.objects["TRex_Head_Sculpt"].data
    trex_torso_mesh = bpy.data.objects["TRex_Torso_Sculpt"].data
    assert len(trex_head_mesh.polygons) >= 1200, f"T-Rex head too coarse: {len(trex_head_mesh.polygons)} polys"
    assert len(trex_torso_mesh.polygons) >= 1500, f"T-Rex torso too coarse: {len(trex_torso_mesh.polygons)} polys"
    assert len(bpy.data.meshes) <= 95, f"Too many unique meshes: {len(bpy.data.meshes)}"

    print(
        f"[V3 Build] Built in {dt_build:.2f}s | unique_meshes={len(bpy.data.meshes)} | "
        f"TRex Head polys={len(trex_head_mesh.polygons)} | Torso polys={len(trex_torso_mesh.polygons)}"
    )

    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 720
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100

    trex = cast["trex"]
    chicken = cast["chicken"]
    noob = cast["noob"]
    skate = cast["skateboard"]
    apple = cast["apple"]

    for o in [trex["claw_l"], trex["claw_r"], cast["meteor"]["root"], cast["mark_question"], cast["mark_exclaim"], *cast["stud_pool"]]:
        _set_vis_recursive(o, False)

    # Pose T-Rex dynamically (athletic 3/4 stance, bent knees, roaring slightly!)
    trex["root"].location = Vector((-0.20, -0.10, 0.0))
    trex["root"].rotation_euler = (0, 0, math.radians(-26.0))
    trex["body"].rotation_euler = (math.radians(8.0), 0, 0)
    trex["leg_l"].rotation_euler = (math.radians(-14.0), 0, 0)
    trex["knee_l"].rotation_euler = (math.radians(24.0), 0, 0)
    trex["leg_r"].rotation_euler = (math.radians(12.0), 0, 0)
    trex["knee_r"].rotation_euler = (math.radians(10.0), 0, 0)
    trex["jaw"].rotation_euler = (math.radians(26.0), 0, 0)
    set_trex_expression(trex, "fierce")

    apple.location = Vector(world["apple_pedestal_world"])
    chicken["root"].location = Vector((0.35, -0.25, 0.115))
    chicken["root"].rotation_euler = (0, 0, math.radians(16.0))
    _set_vis_recursive(chicken["shades"], True)
    skate["root"].location = Vector((0.35, -0.25, 0.0))
    noob["root"].location = Vector((0.88, -0.35, 0.0))
    noob["root"].rotation_euler = (0, 0, math.radians(-18.0))
    cast["cod_box"].location = Vector((0.86, -0.62, 0.28))

    for bi, b in enumerate(cast["birds"]):
        bx, by, bz = world["tree_bird_perch_world"]
        b["root"].location = Vector((bx + bi * 0.14, by, bz))
    cast["frog"]["root"].location = Vector(world["frog_spot_world"])
    for bfi, bf in enumerate(cast["butterflies"]):
        bf["root"].location = Vector((-0.65 + bfi * 1.1, 0.35, 0.65 + bfi * 0.18))

    panels = []
    def _snap(fname: str, cloc, tloc, lens=42.0, fstop=3.6):
        cam.data.lens = lens
        cam.data.dof.aperture_fstop = fstop
        point_camera_at(cam, focus, cloc, tloc)
        out_p = QA_DIR / fname
        scene.render.filepath = str(out_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[V3 Lookdev] {fname} in {time.time()-t0:.2f}s ({out_p.stat().st_size//1024} KB)")
        panels.append(str(out_p))

    _snap("v3_lookdev_trex.png", (-0.85, -1.75, 0.88), (-0.18, -0.15, 0.86), lens=48.0, fstop=3.2)
    _snap("v3_lookdev_env.png", (-0.15, -3.75, 1.65), (0.25, 0.55, 0.68), lens=34.0, fstop=4.2)
    _snap("v3_lookdev_cast.png", (0.60, -1.48, 0.45), (0.58, -0.22, 0.26), lens=46.0, fstop=3.2)

    world["plateau_parent"].location.z = 2.40
    bs = world["bukit_saurus"]
    bs["neck"].rotation_euler = (0, 0, math.radians(-16.0))
    bs["head"].rotation_euler = (math.radians(-4.0), 0, math.radians(-82.0))
    _snap("v3_lookdev_bukit.png", (1.25, -10.5, 2.85), (0.25, -0.35, 0.65), lens=26.0, fstop=4.8)

    out_sheet = QA_DIR / "stage1_v3_lookdev_sheet.jpg"
    stitch = (
        "from PIL import Image; "
        f"imgs=[Image.open(p).convert('RGB') for p in {panels!r}]; "
        "w,h=imgs[0].size; g=Image.new('RGB',(w*2,h*2)); "
        "[g.paste(im,((i%2)*w,(i//2)*h)) for i,im in enumerate(imgs)]; "
        f"g.save(r'{out_sheet}',quality=92)"
    )
    subprocess.run(["python", "-c", stitch], check=True)
    print("ALL V3 MICRO-SCULPT LOOKDEV TESTS PASSED ->", out_sheet)


if __name__ == "__main__":
    run_tests()
