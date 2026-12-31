"""Task 1 Blender test: LEGO brick geometry cache, stud precision, and ABS materials."""
import math
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bpy

from src.config import BEVEL_W, BRICK_H, P, PLATE_H, SEAM_GAP, STUD_H, STUD_R
from src.lego_bricks import clear_mesh_cache, get_brick_mesh, grid_to_world, place_brick
from src.lego_materials import clear_material_cache, get_lego_material


def run_tests():
    # Clean scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()

    # 1. Grid conversion precision
    wx, wy, wz = grid_to_world(1, 2, 3)
    assert math.isclose(wx, 0.08, abs_tol=1e-6), f"wx={wx}"
    assert math.isclose(wy, 0.16, abs_tol=1e-6), f"wy={wy}"
    assert math.isclose(wz, 0.096, abs_tol=1e-6), f"wz={wz}"
    assert math.isclose(P, 0.08, abs_tol=1e-6)
    assert math.isclose(PLATE_H, 0.032, abs_tol=1e-6)
    assert math.isclose(BRICK_H, 0.096, abs_tol=1e-6)
    assert math.isclose(STUD_R, 0.024, abs_tol=1e-6)
    assert math.isclose(STUD_H, 0.017, abs_tol=1e-6)
    assert math.isclose(SEAM_GAP, 0.0012, abs_tol=1e-6)
    assert math.isclose(BEVEL_W, 0.0016, abs_tol=1e-6)

    # 2. All 15 LEGO brick kinds build valid non-empty beveled geometry
    all_kinds = [
        ("brick", 2, 4, 3, True),
        ("tile", 2, 2, 1, False),
        ("round", 2, 2, 3, True),
        ("slope45", 2, 2, 3, True),
        ("cheese", 1, 1, 2, False),
        ("curved", 2, 1, 2, False),
        ("inv_slope", 2, 2, 3, True),
        ("wedge_l", 2, 3, 1, True),
        ("wedge_r", 2, 3, 1, True),
        ("cone", 1, 1, 3, True),
        ("grass", 1, 1, 3, False),
        ("flower", 1, 1, 1, True),
        ("dome", 2, 2, 2, True),
        ("wheel", 1, 1, 2, False),
        ("cylinder", 2, 2, 3, True),
    ]
    for kind, sx, sy, plates, studs in all_kinds:
        me = get_brick_mesh(kind, sx=sx, sy=sy, plates=plates, studs=studs)
        assert isinstance(me, bpy.types.Mesh), f"Expected Mesh for {kind}"
        assert len(me.vertices) >= 16, f"Too few verts for {kind}: {len(me.vertices)}"
        assert len(me.polygons) >= 10, f"Too few polys for {kind}: {len(me.polygons)}"
        # Verify stud height protrudes above brick top when studs=True on standard brick
        if kind == "brick" and studs:
            max_z = max(v.co.z for v in me.vertices)
            expected_top = plates * PLATE_H + STUD_H
            assert math.isclose(max_z, expected_top, abs_tol=0.003), (
                f"brick stud top {max_z} != {expected_top}"
            )

    # 3. Instancing VRAM check (Review Focus #3): 200 bricks of 6 kinds share <= 12 meshes
    bpy.ops.wm.read_factory_settings(use_empty=True)
    clear_mesh_cache()
    clear_material_cache()
    col = bpy.data.collections.new("TestBricks")
    bpy.context.scene.collection.children.link(col)
    sample_specs = [
        ("brick", 2, 4, 3, True, "bright_green"),
        ("brick", 1, 2, 1, True, "lime"),
        ("tile", 1, 2, 1, False, "bright_yellow"),
        ("slope45", 2, 2, 3, True, "dark_bluish_gray"),
        ("round", 1, 1, 1, True, "trans_light_blue"),
        ("grass", 1, 1, 3, False, "bright_green"),
    ]
    placed = []
    for i in range(200):
        kind, sx, sy, pl, st, cname = sample_specs[i % len(sample_specs)]
        obj = place_brick(col, kind, cname, gx=i % 20, gy=i // 20, gp=0, sx=sx, sy=sy, plates=pl, studs=st)
        placed.append(obj)
    assert len(placed) == 200
    assert len(bpy.data.meshes) <= 12, f"Un-instanced meshes detected: {len(bpy.data.meshes)}"

    # 4. Material checks (opaque & translucent ABS Plastic)
    mat_green = get_lego_material("bright_green")
    bsdf_g = next(n for n in mat_green.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    assert math.isclose(bsdf_g.inputs["IOR"].default_value, 1.46, abs_tol=1e-3)
    assert bsdf_g.inputs["Coat Weight"].default_value >= 0.20
    assert bsdf_g.inputs["Subsurface Weight"].default_value > 0.0

    mat_water = get_lego_material("trans_light_blue")
    bsdf_w = next(n for n in mat_water.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    assert bsdf_w.inputs["Transmission Weight"].default_value >= 0.85

    mat_fire = get_lego_material("trans_orange")
    bsdf_f = next(n for n in mat_fire.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    assert bsdf_f.inputs["Transmission Weight"].default_value >= 0.80
    assert bsdf_f.inputs["Emission Strength"].default_value >= 1.0

    print("ALL BRICK ENGINE TESTS PASSED")


if __name__ == "__main__":
    run_tests()
