"""Throwaway Preview Spike: Apply RicksClips Studio v15/v16 Systems to 3 Dino V8 Highlight Shots.

Non-destructive! Opens scenes/master_lego_dino_v8.blend and writes ONLY to:
  - scenes/preview_v9_ricks.blend
  - renders/preview_v9_ricks/f_XXXX.png

Upgrades demonstrated on S01_GateEstablish (f0..66), S04_TinyArmsFail (f192..275), S10_ImpactRangerCOD (f556..646):
  1. Single-bell C2-smooth camera + continuous gentle living drift (no dead rests, no stop-go, no sudden zooms!)
  2. Anti-statue lively acting every ~0.5s (double failed reach + disbelief head shake + courier bounce + active reactions)
  3. Blender 5.3 compositor_effects Aerial Mist (depth separation) + vibrant diorama lighting + soft f/2.8 bokeh
  4. Stylized 3D Yutapon Cartoon Dust Puffs, Impact Ring Bursts & Sweat Drops
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.animate_v6_master import (
    _ease_out_back,
    _key_bone,
    _key_camera,
    _key_obj,
    _lerp,
    _lerp3,
    _pose_blue_29bone,
    _pose_rexy_spine_head_tail,
    _set_vis_recursive,
    _smootherstep,
)
from src.animate_v8_master import _eye_v8, _pose_rexy_natural_ik_v8
from src.config import DATA_DIR, FPS, RENDERS_DIR, SCENES_DIR
from src.frustum_cull import apply_camera_frustum_cull, collect_cullable_environment_objects
from src.scene_setup import configure_cycles_optix

OUT_FRAMES = RENDERS_DIR / "preview_v9_ricks"
PREVIEW_BLEND = SCENES_DIR / "preview_v9_ricks.blend"
PREVIEW_SHOTS = ("S01_GateEstablish", "S04_TinyArmsFail", "S10_ImpactRangerCOD")


def _bell_alive(u: float, linear_bias: float = 0.22) -> float:
    """Single-bell smooth curve with gentle non-zero velocity ends so camera never freezes dead."""
    u = max(0.0, min(1.0, u))
    return (1.0 - linear_bias) * _smootherstep(u) + linear_bias * u


def _make_puff_mat(name: str, rgb: tuple[float, float, float], emit: float = 0.14, rough: float = 0.72) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*rgb, 1.0)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.18
    if "Emission Color" in bs.inputs:
        bs.inputs["Emission Color"].default_value = (*rgb, 1.0)
        bs.inputs["Emission Strength"].default_value = emit
    return mat


def _make_yutapon_puff(name: str, col: bpy.types.Collection, mat: bpy.types.Material, radius: float = 0.14, seed: int = 0) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radius)
    for i, v in enumerate(bm.verts):
        k = 0.80 + 0.34 * abs(math.sin(i * 2.1 + seed * 1.7))
        v.co.x *= k
        v.co.y *= 0.86 + 0.28 * abs(math.cos(i * 1.9 + seed * 2.3))
        v.co.z *= 0.78 + 0.30 * abs(math.sin(i * 2.7 + seed * 0.9))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=radius * 0.10, segments=1, affect="EDGES")
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False  # Crisp faceted Yutapon anime-3D puff planes!
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _make_impact_star(name: str, col: bpy.types.Collection, mat: bpy.types.Material, outer_r: float = 0.72, inner_r: float = 0.38, pts: int = 10) -> bpy.types.Object:
    bm = bmesh.new()
    verts = []
    for i in range(pts * 2):
        ang = i * math.pi / pts
        r = outer_r if i % 2 == 0 else inner_r
        verts.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), 0.0)))
    face = bm.faces.new(verts)
    bmesh.ops.extrude_face_region(bm, geom=[face])
    for v in bm.verts:
        if v.co.z == 0.0:
            v.co.z = -0.02
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _make_sweat_drop(name: str, col: bpy.types.Collection, mat: bpy.types.Material) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=0.042)
    for v in bm.verts:
        if v.co.z > 0.0:
            t = v.co.z / 0.042
            v.co.x *= max(0.18, 1.0 - 0.72 * t)
            v.co.y *= max(0.18, 1.0 - 0.72 * t)
            v.co.z *= 1.45
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def _setup_ricks_aerial_mist_and_lookdev(scene: bpy.types.Scene) -> None:
    """Apply RicksClips Studio v15 Blender 5.3 compositor_effects Aerial Mist + warmer vibrant diorama lighting."""
    world = scene.world
    world.mist_settings.use_mist = True
    world.mist_settings.start = 3.8
    world.mist_settings.depth = 20.0
    world.mist_settings.falloff = "QUADRATIC"

    scene.view_layers[0].use_pass_mist = True
    if "V9_AerialMist" not in scene.compositor_effects:
        fx = scene.compositor_effects.new("V9_AerialMist")
        fx.enable_for_render = True
        ng = bpy.data.node_groups.new("V9AerialMistTree", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        fx.node_group = ng

        nt = ng.nodes
        lk = ng.links
        gi = nt.new("NodeGroupInput")
        go = nt.new("NodeGroupOutput")
        rl = nt.new("CompositorNodeRLayers")
        mul = nt.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = 0.28
        mix = nt.new("ShaderNodeMix")
        mix.name = "AerialMistMix"
        mix.data_type = "RGBA"
        mix.blend_type = "MIX"
        mix.clamp_factor = True
        mix.inputs[7].default_value = (0.50, 0.74, 0.96, 1.0)

        lk.new(rl.outputs["Mist"], mul.inputs[0])
        lk.new(mul.outputs["Value"], mix.inputs[0])
        lk.new(gi.outputs["Image"], mix.inputs[6])
        lk.new(mix.outputs[2], go.inputs["Image"])

    # Punchier RicksClips stylized daylight (still warm & kids-friendly!)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.14

    sun = bpy.data.objects.get("V7_SunKey")
    if sun and sun.type == "LIGHT":
        sun.data.energy = 4.65
        sun.data.color = (1.0, 0.92, 0.76)
        sun.data.angle = math.radians(3.6)  # Softer stylized penumbra!
        sun.rotation_euler = Euler((math.radians(56.0), math.radians(10.0), math.radians(-38.0)), "XYZ")

    rim = bpy.data.objects.get("V7_SkyRim")
    if rim and rim.type == "LIGHT":
        rim.data.energy = 390.0
        rim.data.color = (0.52, 0.82, 1.0)

    fill = bpy.data.objects.get("V7_SoftFill")
    if fill and fill.type == "LIGHT":
        fill.data.energy = 115.0
        fill.data.color = (0.76, 0.88, 1.0)  # Cool sky-blue bounce lifting shadows!


def _key_fx_burst_puff(obj: bpy.types.Object, frame: int, f_start: int, dur: int, p0: tuple[float, float, float], p1: tuple[float, float, float], max_s: float = 1.15) -> None:
    if frame < f_start or frame > f_start + dur:
        _set_vis_recursive(obj, False, frame)
        _key_obj(obj, frame, loc=p0, scale=(0.01, 0.01, 0.01))
        return
    u = (frame - f_start) / max(1, dur)
    pos = _lerp3(p0, p1, _smootherstep(u))
    sc = max(0.01, max_s * (math.sin(u * math.pi) ** 0.55) * (1.0 - 0.18 * u))
    _set_vis_recursive(obj, True, frame)
    _key_obj(obj, frame, loc=pos, rot_deg=(u * 85.0, u * 110.0, u * 60.0), scale=(sc, sc, sc))


def _clear_object_keys_in_range(obj: bpy.types.Object, f0: int, f1: int) -> None:
    """Safely overwrite happens per-frame via keyframe_insert; ensure clean linear/auto handles on our range."""
    _ = (obj, f0, f1)


def main() -> None:
    t_start = time.time()
    tl = json.loads((DATA_DIR / "timeline_v6.json").read_text(encoding="utf-8"))
    shots = {s["shot_id"]: s for s in tl["shots"]}

    bpy.ops.wm.open_mainfile(filepath=str(SCENES_DIR / "master_lego_dino_v8.blend"))
    scene = bpy.context.scene
    configure_cycles_optix(scene, samples=10)
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 50  # 540x960 fast crisp preview!

    _setup_ricks_aerial_mist_and_lookdev(scene)

    cam = bpy.data.objects["V8_CinemaCam"]
    focus = bpy.data.objects["V6_CamFocus"]
    rexy_arm = bpy.data.objects["RexyV8_Rig"]
    blue_root = bpy.data.objects["BlueV8_Root"]
    blue_arm = bpy.data.objects["BlueV8_Rig"]
    courier_root = bpy.data.objects["CourierMinifig_V7"]
    apple = bpy.data.objects["HeroApple_V7"]
    door_l = bpy.data.objects["GateDoor_L"]
    door_r = bpy.data.objects["GateDoor_R"]
    arm_l = bpy.data.objects.get("MF7_Arm_L")
    arm_r = bpy.data.objects.get("MF7_Arm_R")

    # Build V9 RicksClips Stylized Yutapon VFX collection
    fx_col = bpy.data.collections.new("V9_RicksFX")
    scene.collection.children.link(fx_col)
    mat_dust = _make_puff_mat("V9_YutaponDust", (0.95, 0.91, 0.82), emit=0.14, rough=0.80)
    mat_dust_warm = _make_puff_mat("V9_YutaponDustWarm", (0.98, 0.82, 0.56), emit=0.28, rough=0.72)
    mat_star = _make_puff_mat("V9_ComicStar", (1.0, 0.78, 0.14), emit=1.65, rough=0.45)
    mat_sweat = _make_puff_mat("V9_SweatDrop", (0.48, 0.84, 1.0), emit=0.22, rough=0.10)

    s01_puffs = [_make_yutapon_puff(f"V9_S01Puff_{i}", fx_col, mat_dust, radius=0.11, seed=i) for i in range(6)]
    s04_puffs = [_make_yutapon_puff(f"V9_S04Puff_{i}", fx_col, mat_dust, radius=0.09, seed=10 + i) for i in range(4)]
    s04_sweats = [_make_sweat_drop(f"V9_S04Sweat_{i}", fx_col, mat_sweat) for i in range(3)]
    s10_puffs = [
        _make_yutapon_puff(f"V9_S10Puff_{i}", fx_col, mat_dust_warm if i % 3 == 0 else mat_dust, radius=0.17 + (i % 3) * 0.04, seed=20 + i)
        for i in range(10)
    ]
    s10_star = _make_impact_star("V9_S10ImpactStar", fx_col, mat_star, outer_r=0.95, inner_r=0.46, pts=10)
    all_fx = s01_puffs + s04_puffs + s04_sweats + s10_puffs + [s10_star]
    for ob in all_fx:
        _set_vis_recursive(ob, False, 0)

    # =========================================================================
    # SHOT 1: S01_GateEstablish — Alive Hook Camera + Snappy Walk + Stomp Puffs
    # =========================================================================
    sh1 = shots["S01_GateEstablish"]
    f0, f1 = sh1["start_frame"], sh1["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        bu = _bell_alive(u, linear_bias=0.28)
        # Gate bursts open energetically right at start (Frame 0 already mid-action!)
        d_ang = _lerp(28.0, 74.0, _bell_alive(u, linear_bias=0.18))
        _key_obj(door_l, f, rot_deg=(0, 0, -d_ang))
        _key_obj(door_r, f, rot_deg=(0, 0,  d_ang))
        ry = _lerp(2.10, 0.35, bu)
        _, h_roll, h_yaw = _pose_rexy_natural_ik_v8(rexy_arm, f, bu * math.pi * 3.4, stride_y=0.20, lift_z=0.15)
        _key_obj(rexy_arm, f, loc=(0.0, ry, 0.0), rot_deg=(0, 0, 5.5 * math.sin(t_s * 3.6)))
        # Livelier head snap & jaw chomp anticipation right inside first 2.8s!
        _pose_rexy_spine_head_tail(
            rexy_arm, f, t_s,
            spine_pitch=4.5 + 3.0 * math.sin(t_s * 6.0),
            neck_pitch=-5.0 + 3.5 * math.sin(t_s * 5.2),
            head_pitch=-3.0 + 4.5 * math.cos(t_s * 4.8),
            head_yaw=11.0 * math.sin(t_s * 3.8),
            jaw_open=12.0 + 10.0 * max(0.0, math.sin(t_s * 6.5)),
            tail_amp=14.0, tail_freq=5.6,
            hips_roll=h_roll, hips_yaw=h_yaw,
        )
        # Single-bell alive camera arc push-in (NO dead rests, clear 3-layer parallax through gate!)
        cam_p = _lerp3((0.72, -3.48, 1.18), (-0.18, -2.52, 1.08), bu)
        cam_t = _lerp3((0.0, 1.40, 1.28), (0.02, 0.42, 1.04), bu)
        _key_camera(cam, focus, f, cam_p, cam_t, lens_mm=_lerp(33.5, 41.5, bu), fstop=3.2)

        # Yutapon footstep dust puffs synced to Rexy's 3 big stomps!
        stomp_specs = [
            (f0 + 14, 15, (-0.30, 1.55, 0.05), (-0.58, 1.48, 0.22)),
            (f0 + 14, 15, ( 0.30, 1.55, 0.05), ( 0.58, 1.52, 0.20)),
            (f0 + 32, 16, (-0.32, 1.02, 0.05), (-0.64, 0.94, 0.24)),
            (f0 + 32, 16, ( 0.32, 1.02, 0.05), ( 0.62, 1.00, 0.22)),
            (f0 + 50, 16, (-0.32, 0.52, 0.05), (-0.68, 0.45, 0.26)),
            (f0 + 50, 16, ( 0.32, 0.52, 0.05), ( 0.66, 0.50, 0.24)),
        ]
        for ob, (fs, dr, p0, p1) in zip(s01_puffs, stomp_specs):
            _key_fx_burst_puff(ob, f, fs, dr, p0, p1, max_s=1.05)

    # =========================================================================
    # SHOT 4: S04_TinyArmsFail — Anti-Statue Double Lunge + Sweat Drops + Alive Arc
    # =========================================================================
    sh4 = shots["S04_TinyArmsFail"]
    f0, f1 = sh4["start_frame"], sh4["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        bu = _bell_alive(u, linear_bias=0.25)

        if u < 0.34:
            lu = u / 0.34
            crouch = 0.22 + 0.36 * math.sin(lu * math.pi)
            rx = -1.48 + 0.16 * math.sin(lu * math.pi)
            sp_p, nk_p, hd_p, nk_y = 11.0 + 7.0 * math.sin(lu * math.pi), 8.0, 6.0, 0.0
            jaw, arm_p, arm_w = 14.0 + 8.0 * math.sin(lu * math.pi), 42.0, 32.0
        elif u < 0.66:
            lu = (u - 0.34) / 0.32
            crouch = 0.28 + 0.38 * math.sin(lu * math.pi)
            rx = -1.48 + 0.20 * math.sin(lu * math.pi)
            sp_p, nk_p, hd_p = 14.0 + 6.0 * math.sin(lu * math.pi), 10.0, 8.0
            nk_y = 16.0 * math.sin(lu * math.pi * 2.0)
            jaw, arm_p, arm_w = 24.0 * math.sin(lu * math.pi) + 8.0, 48.0, 38.0
        else:
            lu = _smootherstep((u - 0.66) / 0.34)
            crouch = _lerp(0.42, 0.18, lu)
            rx = -1.48 - 0.06 * math.sin(lu * math.pi)
            sp_p, nk_p, hd_p = _lerp(12.0, 6.0, lu), _lerp(10.0, 4.0, lu), _lerp(8.0, 2.0, lu)
            nk_y = -32.0 * math.sin(lu * math.pi * 1.15)
            jaw, arm_p, arm_w = 18.0 + 10.0 * math.sin(lu * math.pi * 2.0), 34.0, 24.0

        _pose_rexy_natural_ik_v8(rexy_arm, f, 0.0, stride_y=0.0, crouch=crouch * 0.90)
        _key_obj(rexy_arm, f, loc=(rx, -0.58, 0.0), rot_deg=(0, 0, 90.0))
        _pose_rexy_spine_head_tail(
            rexy_arm, f, t_s,
            spine_pitch=sp_p, neck_pitch=nk_p, neck_yaw=nk_y * 0.65,
            head_pitch=hd_p, head_yaw=nk_y * 0.35, jaw_open=jaw,
            arm_pitch=arm_p, arm_wiggle=arm_w, tail_amp=14.0, tail_freq=6.4,
        )
        # Taunting apple wiggle on Z=0.000m (never sinks!)
        aw = 0.04 * math.sin(u * math.pi * 6.0) * (1.0 - 0.4 * u)
        _key_obj(apple, f, loc=(0.48 + aw, -0.58, 0.0), rot_deg=(0.0, aw * 220.0, 0.0))

        # Single-bell smooth orbit push-in (left -> right across Rexy's tiny arms & apple!)
        cam_p = _lerp3((-0.92, -3.22, 1.06), (0.56, -2.54, 0.84), bu)
        cam_t = _lerp3((-0.26, -0.58, 0.72), (-0.06, -0.58, 0.56), bu)
        _key_camera(cam, focus, f, cam_p, cam_t, lens_mm=_lerp(33.5, 41.5, bu), fstop=2.8)

        # Sweat drops popping off brow on both failed reaches + tiny stomp puff!
        for si, ob in enumerate(s04_sweats):
            fs = f0 + 18 + si * 18
            _key_fx_burst_puff(ob, f, fs, 16, (-0.52 + si * 0.06, -0.78, 1.08), (-0.34 + si * 0.14, -1.02, 0.72), max_s=1.25)
        stomp4 = [
            (f0 + 14, 14, (-1.28, -0.42, 0.04), (-1.10, -0.18, 0.18)),
            (f0 + 14, 14, (-1.28, -0.74, 0.04), (-1.08, -0.96, 0.18)),
            (f0 + 44, 14, (-1.24, -0.40, 0.04), (-1.02, -0.16, 0.20)),
            (f0 + 44, 14, (-1.24, -0.76, 0.04), (-1.00, -0.98, 0.20)),
        ]
        for ob, (fs, dr, p0, p1) in zip(s04_puffs, stomp4):
            _key_fx_burst_puff(ob, f, fs, dr, p0, p1, max_s=0.95)

    # =========================================================================
    # SHOT 10: S10_ImpactRangerCOD — Yutapon Burst + Active Reactions + Alive Dolly
    # =========================================================================
    sh10 = shots["S10_ImpactRangerCOD"]
    f0, f1 = sh10["start_frame"], sh10["end_frame"]
    for f in range(f0, f1):
        u = (f - f0) / max(1, f1 - f0 - 1)
        t_s = f / float(FPS)
        bu = _bell_alive(u, linear_bias=0.25)

        # Lively Courier arrival + waving crate bounce (anti-statue!)
        cu = _ease_out_back(min(1.0, max(0.0, (u - 0.10) / 0.34)))
        bounce_z = 0.04 * abs(math.sin((u - 0.44) * math.pi * 5.0)) if u > 0.44 else 0.0
        _key_obj(courier_root, f, loc=(0.85, -0.35, bounce_z), rot_deg=(3.0 * math.sin(t_s * 7.5), 4.0 * math.cos(t_s * 6.0), _lerp(-18.0, 14.0, bu)), scale=(max(0.01, cu),) * 3)
        if arm_l and arm_r:
            _key_obj(arm_l, f, rot_deg=(-78.0 + 9.0 * math.sin(t_s * 8.5), 0, 0))
            _key_obj(arm_r, f, rot_deg=(-78.0 + 9.0 * math.sin(t_s * 8.5 + 0.4), 0, 0))

        # Active surprised Blue & Rexy reactions
        _key_obj(blue_root, f, loc=(-0.18, -0.78, 0.0), rot_deg=(0, 0, 56.0 + 8.0 * math.sin(t_s * 4.2)))
        _pose_blue_29bone(blue_arm, f, t_s, mode="idle", head_yaw=14.0 + 16.0 * math.sin(t_s * 5.0), head_pitch=-10.0 * math.cos(t_s * 4.4))
        _pose_rexy_natural_ik_v8(rexy_arm, f, 0.0, stride_y=0.0, crouch=0.14 + 0.08 * math.sin(t_s * 4.6))
        _pose_rexy_spine_head_tail(rexy_arm, f, t_s, spine_pitch=7.0 + 4.0 * math.sin(t_s * 4.2), neck_pitch=8.0, head_pitch=8.0 + 6.0 * math.cos(t_s * 5.2), jaw_open=16.0 + 8.0 * math.sin(t_s * 6.2), tail_amp=13.0, tail_freq=5.8)

        # Single-bell smooth dramatic push-in framing crash -> COD Courier!
        cam_p = _lerp3((0.16, -3.12, 0.96), (0.88, -1.86, 0.62), bu)
        cam_t = _lerp3((0.52, -0.35, 0.56), (0.85, -0.35, 0.44), bu)
        _key_camera(cam, focus, f, cam_p, cam_t, lens_mm=_lerp(35.0, 44.5, bu), fstop=2.8)

        # Radial Yutapon Dust Ring + Comic Impact Star Burst!
        for pi, ob in enumerate(s10_puffs):
            ang = pi * (2.0 * math.pi / len(s10_puffs))
            r0 = 0.22
            r1 = 1.48 if pi % 2 == 0 else 1.12
            z1 = 0.36 + (pi % 3) * 0.24
            _key_fx_burst_puff(
                ob, f, f0, 44 + (pi % 3) * 5,
                (0.85 + r0 * math.cos(ang), -0.35 + r0 * math.sin(ang), 0.14),
                (0.85 + r1 * math.cos(ang), -0.35 + r1 * math.sin(ang), z1),
                max_s=1.35 if pi % 2 == 0 else 1.05,
            )
        if f <= f0 + 18:
            su_s = (f - f0) / 18.0
            _set_vis_recursive(s10_star, True, f)
            sc_s = max(0.01, 1.55 * (math.sin(su_s * math.pi) ** 0.45))
            _key_obj(s10_star, f, loc=(0.85, -0.30, 0.46), rot_deg=(90.0, su_s * 55.0, 0.0), scale=(sc_s, sc_s, 1.0))
        else:
            _set_vis_recursive(s10_star, False, f)

    PREVIEW_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(PREVIEW_BLEND))

    # Render ONLY those 3 shots (242 frames @ 540x960, 10 spp OptiX)
    OUT_FRAMES.mkdir(parents=True, exist_ok=True)
    cull_cands = collect_cullable_environment_objects()
    render_frames = [f for sid in PREVIEW_SHOTS for f in range(shots[sid]["start_frame"], shots[sid]["end_frame"])]
    cull_sum = 0.0
    for idx, fr in enumerate(render_frames):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)
        cull_sum += st["cull_ratio"]
        scene.render.filepath = str(OUT_FRAMES / f"f_{fr:04d}.png")
        bpy.ops.render.render(write_still=True)
        if (idx + 1) % 30 == 0 or idx == 0 or idx + 1 == len(render_frames):
            el = time.time() - t_start
            print(f"[V9 PREVIEW] {idx+1}/{len(render_frames)} f={fr:04d} culled={st['cull_ratio']*100:.0f}% elapsed={el:.1f}s", flush=True)

    print(f"[V9 PREVIEW RENDER DONE] {len(render_frames)} frames in {time.time()-t_start:.1f}s (avg_culled={cull_sum/len(render_frames)*100:.1f}%)", flush=True)


if __name__ == "__main__":
    main()
