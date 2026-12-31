"""Task 6 Blender test: 9-shot stop-motion animation, slotted-action stepping, raycast QA & Stage 2 grid."""
import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bpy
from bpy_extras import anim_utils
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from src.animate_shots import animate_full_movie, render_stage2_9shot_grid
from src.config import DATA_DIR, QA_DIR, SCENES_DIR


def _world_bbox_min_z(obj: bpy.types.Object) -> float:
    zs = []
    for o in [obj, *obj.children_recursive]:
        if o.type == "MESH":
            for corner in o.bound_box:
                zs.append((o.matrix_world @ Vector(corner)).z)
    return min(zs)


def _world_bbox_max_z(obj: bpy.types.Object) -> float:
    zs = []
    for o in [obj, *obj.children_recursive]:
        if o.type == "MESH":
            for corner in o.bound_box:
                zs.append((o.matrix_world @ Vector(corner)).z)
    return max(zs)


def run_tests():
    tl_path = DATA_DIR / "timeline.json"
    assert tl_path.exists(), "data/timeline.json must exist before Task 6"
    tl = json.loads(tl_path.read_text(encoding="utf-8"))

    blend_path = SCENES_DIR / "master_lego_dino.blend"
    meta = animate_full_movie(tl_path, blend_path)
    assert blend_path.exists() and blend_path.stat().st_size > 100_000

    scene = bpy.context.scene
    assert scene.frame_start == 0
    assert scene.frame_end == tl["total_frames"] - 1
    assert scene.render.fps == 24
    assert scene.render.use_persistent_data is False

    # Important #2: Combined scene unique mesh cap <= 90 for 6 GB VRAM
    assert len(bpy.data.meshes) <= 90, f"Combined scene exceeds 90-mesh cap: {len(bpy.data.meshes)}"

    # 1. Blender 5.3 Slotted-Action CONSTANT keyframe verification (Review Focus #1)
    trex_body = bpy.data.objects["TRex_Body"]
    ad = trex_body.animation_data
    assert ad is not None and ad.action is not None and ad.action_slot is not None
    cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
    assert len(cb.fcurves) > 0, "TRex_Body has no animated fcurves!"
    for fc in cb.fcurves:
        for kp in fc.keyframe_points:
            assert kp.interpolation == "CONSTANT", (
                f"Non-stepped keyframe on TRex_Body {fc.data_path}@{kp.co.x}: {kp.interpolation}"
            )

    # 2. Full-Timeline Expression + EyePop Mutual-Exclusion Sweep (Critical #3 / Review Focus #2)
    expr_roots = [
        bpy.data.objects[f"TRex_Expr_{e}"]
        for e in ("fierce", "confused", "shock", "angry", "smug", "doom")
    ]
    eye_pop_l = bpy.data.objects["TRex_EyePop_L"]
    eye_pop_r = bpy.data.objects["TRex_EyePop_R"]
    cam = bpy.data.objects["Main_Camera"]
    focus = bpy.data.objects["Focus_Target"]
    depsgraph = bpy.context.evaluated_depsgraph_get()

    all_render_frames = [f for sh in tl["shots"] for f in sh["render_frames"]]
    for rf in all_render_frames:
        scene.frame_set(rf)
        visible_exprs = [er.name for er in expr_roots if not er.hide_render]
        pop_on = (not eye_pop_l.hide_render) or (not eye_pop_r.hide_render)
        active_eye_sets = len(visible_exprs) + (1 if pop_on else 0)
        assert active_eye_sets == 1, (
            f"Frame {rf}: expected exactly 1 active eye set, got exprs={visible_exprs} pop={pop_on}"
        )

    for sh in tl["shots"]:
        mid_f = (sh["start_frame"] + sh["end_frame"]) // 2
        if mid_f % 2 == 1:
            mid_f -= 1
        scene.frame_set(mid_f)
        bpy.context.view_layer.update()

        # 3. Camera Obstruction Raycast Sweep (Review Focus #5)
        cpos = cam.matrix_world.translation.copy()
        tpos = focus.matrix_world.translation.copy()
        vec = tpos - cpos
        dist = vec.length
        assert dist > 0.4, f"Camera too close to focus in {sh['shot_id']}: {dist:.2f}m"
        hit, hit_loc, _, _, hit_obj, _ = scene.ray_cast(depsgraph, cpos + vec.normalized() * 0.15, vec.normalized(), distance=dist - 0.55)
        if hit and hit_obj is not None:
            nm = hit_obj.name
            forbidden = ("Tree", "Cliff", "Canopy", "Trunk")
            assert not any(tag in nm for tag in forbidden), (
                f"Shot {sh['shot_id']}@{mid_f} camera blocked by {nm} at dist={(hit_loc - cpos).length:.2f}m"
            )

    # 4. Regression Critical #1: S07 Robot Claws reach DOWN then lift UP gripping Apple cleanly!
    apple = bpy.data.objects["LegoApple_Root"]
    claw_tip_l = bpy.data.objects["ClawTipIn_L"]
    claw_tip_r = bpy.data.objects["ClawTipIn_R"]
    arm_l = bpy.data.objects["TRex_Arm_L"]

    scene.frame_set(514)  # S07 reach-down phase
    bpy.context.view_layer.update()
    assert arm_l.rotation_euler.x > 0.15, f"S07@514 arm should pitch DOWN (+X), got {arm_l.rotation_euler.x:.2f} rad"

    scene.frame_set(546)  # S07 lifted apple triumph phase
    bpy.context.view_layer.update()
    assert arm_l.rotation_euler.x < 0.0, f"S07@546 arm should pitch UP (-X), got {arm_l.rotation_euler.x:.2f} rad"
    grip_mid = (claw_tip_l.matrix_world.translation + claw_tip_r.matrix_world.translation) * 0.5
    apple_pos = apple.matrix_world.translation
    grip_dist = (grip_mid - apple_pos).length
    assert grip_dist <= 0.24, f"S07@546 apple detached from robot claws: dist={grip_dist:.3f}m"

    # 5. Regression Critical #2: S08 BUKIT-SAURUS 4 feet grounded on canyon floor (zero levitation!)
    scene.frame_set(616)
    bpy.context.view_layer.update()
    canyon_top = _world_bbox_max_z(bpy.data.objects["CanyonFloor_0_0"])
    for tag in ("FL", "FR", "BL", "BR"):
        foot_min = _world_bbox_min_z(bpy.data.objects[f"BukitFoot_{tag}"])
        gap = abs(foot_min - canyon_top)
        assert gap <= 0.16, (
            f"S08@616 BukitFoot_{tag} floating! foot_min={foot_min:.3f}m vs canyon_top={canyon_top:.3f}m (gap={gap:.3f}m)"
        )

    # 6. Regression Important #1: S04 Skateboard wheels stay on ground (measure true world vertices, not rotated AABB corners!)
    for f_chk in (260, 274, 290):
        scene.frame_set(f_chk)
        bpy.context.view_layer.update()
        for wname in ("SkateWheel_FR", "SkateWheel_FL", "SkateWheel_BR", "SkateWheel_BL"):
            wobj = bpy.data.objects[wname]
            wmin = min((wobj.matrix_world @ v.co).z for v in wobj.data.vertices)
            assert wmin >= -0.003, f"S04@{f_chk} {wname} sank underground: min_z={wmin:.4f}m"

    # 7. Regression Important #3: S03 loose tooth above grass + S05B & S09 key subjects in-frame!
    for f_tooth in (200, 216):
        scene.frame_set(f_tooth)
        bpy.context.view_layer.update()
        tz = bpy.data.objects["TRex_LooseTooth"].matrix_world.translation.z
        assert tz >= 0.005, f"S03@{f_tooth} loose tooth clipped below floor: z={tz:.4f}m"

    scene.frame_set(370)  # S05B 3-character reaction shot
    bpy.context.view_layer.update()
    for oname in ("TRex_Head", "Chicken_Root", "LegoFrog_Root"):
        ndc = world_to_camera_view(scene, cam, bpy.data.objects[oname].matrix_world.translation)
        assert 0.04 <= ndc.x <= 0.96 and 0.04 <= ndc.y <= 0.96, (
            f"S05B@370 {oname} cropped out of frame: ndc=({ndc.x:.2f}, {ndc.y:.2f})"
        )

    scene.frame_set(692)  # S09 finale freeze-frame
    bpy.context.view_layer.update()
    for oname in ("TRex_Root", "Noob_Head", "Chicken_Root", "LegoApple_Root"):
        ndc = world_to_camera_view(scene, cam, bpy.data.objects[oname].matrix_world.translation)
        assert 0.04 <= ndc.x <= 0.96 and 0.04 <= ndc.y <= 0.96, (
            f"S09@692 {oname} cropped out of finale frame: ndc=({ndc.x:.2f}, {ndc.y:.2f})"
        )

    # 8. Render Stage 2 9-Shot Keyframe Grid (3x3 labeled preview!)
    out_grid = QA_DIR / "stage2_9shots_grid.jpg"
    render_stage2_9shot_grid(blend_path, tl_path, out_grid)
    assert out_grid.exists() and out_grid.stat().st_size > 80_000

    print(
        f"ALL STAGE 2 ANIMATION TESTS PASSED (meshes={len(bpy.data.meshes)}, "
        f"blend={blend_path.stat().st_size // 1024} KB, grid={out_grid.stat().st_size // 1024} KB)"
    )


if __name__ == "__main__":
    run_tests()
