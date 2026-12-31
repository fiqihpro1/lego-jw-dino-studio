"""V2 Test: Per-frame Camera-Frustum Culling hides off-screen bricks & unhides on camera turn."""
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bpy

from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.lego_bricks import clear_mesh_cache
from src.lego_materials import clear_material_cache
from src.lego_world import build_world
from src.scene_setup import configure_cycles_optix, point_camera_at, setup_lighting_and_sky


def run_tests():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=16)
    light_rig = setup_lighting_and_sky(scene)
    cam = light_rig["camera"]
    focus = light_rig["focus_target"]
    build_world()

    cands = collect_cullable_environment_objects()
    assert len(cands) >= 1200, f"Expected >=1200 cullable bricks, got {len(cands)}"

    # View 1: Tight hero view looking North (+Y) -> South cliffs/bricks behind camera MUST be culled (>=45%)!
    point_camera_at(cam, focus, (-0.3, -2.5, 0.85), (0.0, 0.0, 0.85))
    bpy.context.view_layer.update()
    stats1 = apply_camera_frustum_cull(scene, cam, cands, margin_xy=0.22)
    assert stats1["cull_ratio"] >= 0.45, f"Insufficient culling in tight shot: {stats1}"
    assert stats1["visible"] >= 100, f"Too aggressively culled: {stats1}"
    vis_set_north = {o.name for o in cands if not o.hide_render}

    # View 2: Spin camera 180° looking South (-Y) -> previously culled South cliffs MUST reappear!
    point_camera_at(cam, focus, (0.0, 2.5, 0.9), (0.0, -4.0, 0.8))
    bpy.context.view_layer.update()
    stats2 = apply_camera_frustum_cull(scene, cam, cands, margin_xy=0.22)
    assert stats2["cull_ratio"] >= 0.40, f"Insufficient culling in reverse shot: {stats2}"
    vis_set_south = {o.name for o in cands if not o.hide_render}

    newly_revealed = vis_set_south - vis_set_north
    newly_hidden = vis_set_north - vis_set_south
    assert len(newly_revealed) >= 100, f"Objects failed to reappear on camera turn: {len(newly_revealed)}"
    assert len(newly_hidden) >= 100, f"Objects failed to cull on camera turn: {len(newly_hidden)}"

    print(
        f"ALL FRUSTUM CULL TESTS PASSED (north_culled={stats1['cull_ratio']*100:.1f}%, "
        f"south_culled={stats2['cull_ratio']*100:.1f}%, swapped={len(newly_revealed)}/{len(newly_hidden)})"
    )


if __name__ == "__main__":
    run_tests()
