"""Task 4 Blender test: 100% brick-built 360° canyon, volcano, BUKIT-SAURUS & lush LEGO plateau."""
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bpy

from src.lego_bricks import clear_mesh_cache
from src.lego_materials import clear_material_cache
from src.lego_world import build_world


def run_tests():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    handles = build_world()

    # 1. Required handles exist
    assert handles["plateau_parent"] is not None
    bs = handles["bukit_saurus"]
    assert bs["root"] is not None
    assert bs["head"] is not None
    assert bs["neck"] is not None
    assert bs["jaw"] is not None
    assert bs["tail"] is not None
    assert len(bs["legs"]) == 4, f"Expected 4 pillar legs, got {len(bs['legs'])}"
    assert len(handles["falling_leaves"]) >= 8
    assert len(handles["stream_ripples"]) >= 12
    assert len(handles["clouds"]) >= 10
    assert len(handles["apple_pedestal_world"]) == 3

    # 2. Dense 100% LEGO object count with instanced VRAM budget (Review Focus #3)
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(mesh_objs) >= 1200, f"World too sparse: {len(mesh_objs)} brick objects"
    assert len(bpy.data.meshes) <= 90, f"VRAM instancing violated: {len(bpy.data.meshes)} unique meshes"

    # 3. 360-degree horizon enclosure check (Review Focus #5)
    canyon_objs = list(handles["canyon_col"].all_objects)
    xs = [o.location.x for o in canyon_objs if o.type == "MESH"]
    ys = [o.location.y for o in canyon_objs if o.type == "MESH"]
    assert min(xs) <= -10.0 and max(xs) >= 10.0, f"Canyon X span too small: {min(xs)}..{max(xs)}"
    assert min(ys) <= -10.0 and max(ys) >= 10.0, f"Canyon Y span too small: {min(ys)}..{max(ys)}"

    # 4. Plateau lift hierarchy check: lifting plateau_parent moves surface props & leaves static canyon below
    bpy.context.view_layer.update()
    plateau_parent = handles["plateau_parent"]
    canyon_sample = canyon_objs[0]
    canyon_z_before = canyon_sample.matrix_world.translation.z
    leaf_sample = handles["falling_leaves"][0]
    leaf_z_before = leaf_sample.matrix_world.translation.z

    plateau_parent.location.z = 2.4
    bpy.context.view_layer.update()

    leaf_z_after = leaf_sample.matrix_world.translation.z
    canyon_z_after = canyon_sample.matrix_world.translation.z
    assert (leaf_z_after - leaf_z_before) > 2.3, (
        f"Plateau child failed to lift: delta={leaf_z_after - leaf_z_before}"
    )
    assert abs(canyon_z_after - canyon_z_before) < 1e-4, "Static canyon moved with plateau!"

    print(
        f"ALL WORLD TESTS PASSED (objects={len(mesh_objs)}, unique_meshes={len(bpy.data.meshes)})"
    )


if __name__ == "__main__":
    run_tests()
