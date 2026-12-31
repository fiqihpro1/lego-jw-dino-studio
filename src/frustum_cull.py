"""Per-frame 3D Camera-Frustum Culling for Blender 5.3 Cycles rendering.

Hides environment objects completely outside the active camera frustum on every
frame (keeping a configurable shadow/edge margin so cast shadows and incoming
edges never pop), and restores visibility automatically whenever they enter view.
"""
from __future__ import annotations

import bpy
from bpy_extras import anim_utils
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def _has_visibility_fcurve(obj: bpy.types.Object) -> bool:
    """Return True if the object animates `hide_render` or `hide_viewport` (story visibility)."""
    ad = getattr(obj, "animation_data", None)
    if ad is None or ad.action is None:
        return False
    if ad.action_slot is not None:
        cb = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot)
        for fc in cb.fcurves:
            if fc.data_path in ("hide_render", "hide_viewport"):
                return True
    return False


def _object_in_camera_frustum(
    scene: bpy.types.Scene,
    cam: bpy.types.Object,
    obj: bpy.types.Object,
    margin_xy: float = 0.22,
    near_pad: float = -0.35,
    far_pad: float = 42.0,
) -> bool:
    """Return True if any corner or center of `obj`'s world bbox intersects the expanded camera frustum."""
    mw = obj.matrix_world
    if obj.type == "MESH" and obj.bound_box:
        pts = [mw @ Vector(c) for c in obj.bound_box]
        pts.append(sum(pts, Vector((0.0, 0.0, 0.0))) / 8.0)
    else:
        pts = [mw.translation]

    min_x, max_x = 1e9, -1e9
    min_y, max_y = 1e9, -1e9
    min_z, max_z = 1e9, -1e9

    for p in pts:
        ndc = world_to_camera_view(scene, cam, p)
        if ndc.x < min_x:
            min_x = ndc.x
        if ndc.x > max_x:
            max_x = ndc.x
        if ndc.y < min_y:
            min_y = ndc.y
        if ndc.y > max_y:
            max_y = ndc.y
        if ndc.z < min_z:
            min_z = ndc.z
        if ndc.z > max_z:
            max_z = ndc.z

    # Completely behind camera or beyond far distance
    if max_z < near_pad or min_z > far_pad:
        return False
    # Check 2D AABB overlap in NDC space against [-margin_xy, 1 + margin_xy]
    if max_x < -margin_xy or min_x > (1.0 + margin_xy):
        return False
    if max_y < -margin_xy or min_y > (1.0 + margin_xy):
        return False
    return True


def collect_cullable_environment_objects() -> list[bpy.types.Object]:
    """Collect static & ambient LEGO environment mesh objects safe for dynamic frustum culling.

    Excludes hero characters, animated props, and objects with animated `hide_render` fcurves
    (such as BUKIT-SAURUS legs or expression swaps) so story visibility keys are never clobbered.
    """
    cull_cols = {"Canyon_Static", "BukitSaurus_Plateau", "LEGO_Clouds", "V6_Environment"}
    protected_prefixes = (
        "BukitLeg_", "BukitFoot_", "BukitClaw_", "BukitHip_", "BukitNeck", "BukitSkull",
        "BukitHead", "BukitJaw", "BukitSaurus", "BukitV6", "BukitV7", "BukitV8",
        "BukitSnout", "BukitNose", "BukitHorn", "BukitEye", "BukitPupil",
        "BukitLid", "BukitLower", "BukitTongue", "BukitTail", "BukitClub",
        "ShellWall", "ShellBelly", "ShellSpike",
        "JungleClearing", "IslaNublar_CanyonFloor", "IslaNublar_ClearingV6", "Canopy_ShadowGobo",
        "Pedestal", "HeroTreeL_FallingLeaf",
    )
    out: list[bpy.types.Object] = []
    seen: set[int] = set()
    for cname in cull_cols:
        col = bpy.data.collections.get(cname)
        if col is None:
            continue
        for obj in col.all_objects:
            if obj.type != "MESH" or id(obj) in seen:
                continue
            if obj.name.startswith(protected_prefixes):
                continue
            # Never touch objects that animate story visibility (`hide_render`/`hide_viewport`);
            # objects with pure motion (wind-swaying trees, drifting clouds, water ripples) ARE cullable!
            if _has_visibility_fcurve(obj):
                continue
            seen.add(id(obj))
            out.append(obj)
    return out


def apply_camera_frustum_cull(
    scene: bpy.types.Scene,
    cam: bpy.types.Object,
    candidates: list[bpy.types.Object],
    margin_xy: float = 0.24,
    shadow_keep_radius: float = 2.6,
) -> dict:
    """Dynamically hide out-of-frustum environment bricks and unhide visible ones for the current frame.

    Objects within `shadow_keep_radius` of the camera focus target stay visible so shadows cast
    from just off-screen (e.g. hero trees) remain physically grounded without popping.
    """
    focus = bpy.data.objects.get("V6_CamFocus") or bpy.data.objects.get("Focus_Target")
    focus_pos = focus.matrix_world.translation.copy() if focus is not None else Vector((0.0, 0.0, 0.5))

    visible_cnt = 0
    culled_cnt = 0
    for obj in candidates:
        # Keep immediate cast-shadow neighborhood of active focus target
        dist_focus = (obj.matrix_world.translation - focus_pos).length
        is_tall_tree = ("Tree" in obj.name or "Canopy" in obj.name) and dist_focus < (shadow_keep_radius * 1.45)
        if is_tall_tree or _object_in_camera_frustum(scene, cam, obj, margin_xy=margin_xy):
            obj.hide_render = False
            visible_cnt += 1
        else:
            obj.hide_render = True
            culled_cnt += 1

    total = visible_cnt + culled_cnt
    ratio = (culled_cnt / total) if total > 0 else 0.0
    return {"total": total, "visible": visible_cnt, "culled": culled_cnt, "cull_ratio": ratio}
