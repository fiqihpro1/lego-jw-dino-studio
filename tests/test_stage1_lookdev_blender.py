"""Task 5 Blender test & Stage 1 Lookdev 4-panel QA renderer."""
import math
import os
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
from src.lego_characters import build_all_characters_and_props, set_trex_expression
from src.lego_materials import clear_material_cache
from src.lego_world import build_world
from src.scene_setup import configure_cycles_optix, point_camera_at, set_sky_mood, setup_lighting_and_sky


def _count_descendant_meshes(root_obj: bpy.types.Object) -> int:
    total = 0
    stack = [root_obj]
    while stack:
        cur = stack.pop()
        if cur.type == "MESH":
            total += 1
        stack.extend(cur.children)
    return total


def run_tests():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    world = build_world()
    cast = build_all_characters_and_props(world["plateau_parent"])

    # 1. Verify brick counts for all hero characters & props
    trex = cast["trex"]
    chicken = cast["chicken"]
    noob = cast["noob"]
    skateboard = cast["skateboard"]
    meteor = cast["meteor"]

    trex_cnt = _count_descendant_meshes(trex["root"])
    chicken_cnt = _count_descendant_meshes(chicken["root"])
    noob_cnt = _count_descendant_meshes(noob["root"])
    assert trex_cnt >= 75, f"T-Rex brick count too low: {trex_cnt}"
    assert chicken_cnt >= 12, f"Chicken brick count too low: {chicken_cnt}"
    assert noob_cnt >= 20, f"Roblox Noob brick count too low: {noob_cnt}"
    assert len(skateboard["parts"]) >= 10, f"Skateboard parts: {len(skateboard['parts'])}"
    assert len(cast["stud_pool"]) >= 70, f"Stud scatter pool: {len(cast['stud_pool'])}"
    assert len(cast["birds"]) >= 2
    assert cast["frog"]["root"] is not None
    assert len(cast["butterflies"]) >= 2
    assert cast["apple"] is not None
    assert cast["cod_box"] is not None
    assert cast["mark_question"] is not None
    assert cast["mark_exclaim"] is not None

    # 2. Verify T-Rex face expression mutual exclusion (Review Focus #2)
    expected_exprs = {"fierce", "confused", "shock", "angry", "smug", "doom"}
    assert set(trex["expressions"].keys()) == expected_exprs
    for target_expr in expected_exprs:
        set_trex_expression(trex, target_expr)
        for ename, objs in trex["expressions"].items():
            want_hidden = ename != target_expr
            for o in objs:
                assert o.hide_render == want_hidden, (
                    f"Expression {ename} obj {o.name} hide_render={o.hide_render}, expected {want_hidden}"
                )

    # 3. Configure Cycles OptiX & Lighting (Blender 5.3 compliance)
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=28)
    light_rig = setup_lighting_and_sky(scene)
    set_sky_mood(light_rig, "daylight")

    assert scene.render.engine == "CYCLES"
    assert scene.render.use_persistent_data is False
    assert scene.view_settings.view_transform == "AgX"
    assert scene.view_settings.look == "AgX - Medium High Contrast"
    assert scene.cycles.transmission_bounces >= 6

    # Check any SkyTexture has sun_disc=False
    if scene.world and scene.world.node_tree:
        for n in scene.world.node_tree.nodes:
            if n.type == "TEX_SKY" and hasattr(n, "sun_disc"):
                assert n.sun_disc is False

    # 4. Render 4 Stage 1 Lookdev QA previews (720x960 for fast crisp inspection!)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 720
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]

    # Position cast nicely for Stage 1 Lookdev showcase
    # Panel A: T-Rex hero closeup with fierce roar + tiny 2-stud arms + glowing apple
    trex["root"].location = Vector((-0.25, -0.15, 0.0))
    trex["root"].rotation_euler = (0.0, 0.0, math.radians(-22.0))
    trex["jaw"].rotation_euler = (math.radians(34.0), 0.0, 0.0)
    set_trex_expression(trex, "fierce")
    cast["apple"].location = Vector(world["apple_pedestal_world"])
    cast["apple"].hide_render = False
    # Hide meteor, noob, claws, signs, stud pool for clean Panel A & B
    meteor["root"].hide_render = True
    for c in meteor["root"].children_recursive:
        c.hide_render = True
    noob["root"].location = Vector((0.85, -0.35, 0.0))
    noob["root"].rotation_euler = (0.0, 0.0, math.radians(-18.0))
    chicken["root"].location = Vector((0.38, -0.25, 0.0))
    chicken["root"].rotation_euler = (0.0, 0.0, math.radians(18.0))
    skateboard["root"].location = Vector((0.38, -0.25, 0.0))
    cast["cod_box"].location = Vector((0.85, -0.62, 0.28))

    # Place background animals
    for bi, b in enumerate(cast["birds"]):
        bx, by, bz = world["tree_bird_perch_world"]
        b["root"].location = Vector((bx + bi * 0.14, by, bz))
    cast["frog"]["root"].location = Vector(world["frog_spot_world"])
    for bfi, bf in enumerate(cast["butterflies"]):
        bf["root"].location = Vector((-0.7 + bfi * 1.1, 0.4, 0.65 + bfi * 0.2))

    # Hide robot claws, signs, scatter pool initially
    for o in [trex["claw_l"], trex["claw_r"], cast["mark_question"], cast["mark_exclaim"], *cast["stud_pool"]]:
        o.hide_render = True
        for ch in o.children_recursive:
            ch.hide_render = True

    def _render_panel(filename: str, cam_loc: tuple, target_loc: tuple, lens_mm: float = 42.0, fstop: float = 3.8):
        cam.data.lens = lens_mm
        cam.data.dof.aperture_fstop = fstop
        point_camera_at(cam, focus, cam_loc, target_loc)
        out_p = QA_DIR / filename
        scene.render.filepath = str(out_p)
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t0
        assert out_p.exists() and out_p.stat().st_size > 50_000, f"Invalid QA render: {out_p}"
        print(f"[Stage1 QA] {filename} rendered in {dt:.2f}s ({out_p.stat().st_size // 1024} KB)")

    # (a) T-Rex Hero Close-up
    _render_panel("stage1_trex_closeup.png", (-0.95, -2.05, 0.92), (-0.15, -0.10, 0.88), lens_mm=50.0, fstop=3.2)

    # (b) Lush 100% LEGO Environment (Trees, Grass, Flowers, Mushrooms, Trans-Blue Stream, Volcano, Clouds)
    _render_panel("stage1_environment.png", (-0.20, -3.95, 1.85), (0.35, 0.65, 0.65), lens_mm=34.0, fstop=4.5)

    # (c) Ayam LEGO + Skateboard + Roblox Noob + COD Box + Glossy Apple
    _render_panel("stage1_chicken_noob.png", (0.65, -1.65, 0.52), (0.65, -0.25, 0.30), lens_mm=48.0, fstop=3.6)

    # (d) BUKIT-SAURUS Rising Reveal in 360° LEGO Canyon!
    world["plateau_parent"].location.z = 2.4
    bs = world["bukit_saurus"]
    for leg in bs["legs"]:
        leg.rotation_euler = (0.0, 0.0, 0.0)
    bs["neck"].rotation_euler = (0.0, 0.0, math.radians(-18.0))
    bs["head"].rotation_euler = (math.radians(-6.0), 0.0, math.radians(-78.0))
    _render_panel("stage1_bukit_saurus.png", (1.6, -8.8, 3.0), (0.6, -0.4, 1.5), lens_mm=30.0, fstop=5.0)

    print("ALL STAGE 1 LOOKDEV TESTS PASSED")


if __name__ == "__main__":
    run_tests()
