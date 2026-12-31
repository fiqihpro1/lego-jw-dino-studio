"""Blender 5.3 LEGO Batman Movie-grade Cycles OptiX setup, cinematic golden/rim/storm lighting & DOF camera."""
from __future__ import annotations

import math
import os

import bpy
from mathutils import Quaternion, Vector

from src.config import FPS, RES_H, RES_W


def configure_cycles_optix(scene: bpy.types.Scene, samples: int = 20) -> None:
    """Configure Blender 4.x/5.x Cycles across ANY device automatically.

    Priority order (override with env `CYCLES_DEVICE=OPTIX|CUDA|METAL|HIP|ONEAPI|CPU`):
      OPTIX (NVIDIA RTX) -> CUDA (NVIDIA) -> METAL (Apple Silicon) ->
      HIP (AMD) -> ONEAPI (Intel Arc) -> CPU (universal fallback).
    """
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = RES_W
    scene.render.resolution_y = RES_H
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_persistent_data = False

    forced = os.environ.get("CYCLES_DEVICE", "").strip().upper()
    order = (forced,) if forced and forced != "AUTO" else ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI")
    selected = "CPU"
    device_set = False

    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:
        prefs = None

    if prefs is not None and forced != "CPU":
        for dev_type in order:
            if dev_type == "CPU":
                continue
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    selected = dev_type
                    device_set = True
                    break
            except Exception:
                continue

    if not device_set:
        scene.cycles.device = "CPU"
        selected = "CPU"

    scene.cycles.samples = int(samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.045
    scene.cycles.use_denoising = True
    try:
        if selected == "OPTIX":
            scene.cycles.denoiser = "OPTIX"
        else:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        scene.cycles.use_denoising = False
    if hasattr(scene.cycles, "denoising_input_passes"):
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"

    # Cycles native frustum & distance culling complements Python per-frame culling
    scene.cycles.use_camera_cull = True
    scene.cycles.camera_cull_margin = 0.22
    scene.cycles.use_distance_cull = True
    scene.cycles.distance_cull_margin = 34.0

    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 8.0

    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.16
    scene.view_settings.gamma = 1.0


def setup_lighting_and_sky(scene: bpy.types.Scene) -> dict:
    """Create cinematic LEGO Batman-style three-point + dynamic action lighting & macro DOF camera."""
    light_col = bpy.data.collections.new("Lighting_Camera")
    scene.collection.children.link(light_col)

    # 1. Rich Painted Vertical Sky World (Daylight tropical cyan-cobalt <-> Dramatic purple-ember storm!)
    world = bpy.data.worlds.new("LEGO_SkyWorld")
    scene.world = world
    nt = world.node_tree
    if nt is None:
        world.use_nodes = True
        nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (640, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (400, 0)
    bg.inputs["Strength"].default_value = 1.15

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-560, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-360, 0)

    # Daylight vertical gradient
    ramp_day = nt.nodes.new("ShaderNodeValToRGB")
    ramp_day.location = (-100, 180)
    elts = ramp_day.color_ramp.elements
    elts[0].position = 0.0
    elts[0].color = (0.38, 0.68, 0.96, 1.0)
    elts[1].position = 0.56
    elts[1].color = (0.04, 0.24, 0.84, 1.0)
    e_mid = ramp_day.color_ramp.elements.new(0.16)
    e_mid.color = (0.48, 0.80, 1.0, 1.0)

    # Dramatic storm gradient (fiery orange horizon -> deep indigo-violet storm clouds, NOT flat brown!)
    ramp_storm = nt.nodes.new("ShaderNodeValToRGB")
    ramp_storm.location = (-100, -100)
    se = ramp_storm.color_ramp.elements
    se[0].position = 0.0
    se[0].color = (0.72, 0.18, 0.05, 1.0)
    se[1].position = 0.55
    se[1].color = (0.06, 0.04, 0.18, 1.0)
    se_mid = ramp_storm.color_ramp.elements.new(0.18)
    se_mid.color = (0.28, 0.08, 0.22, 1.0)

    mix_mood = nt.nodes.new("ShaderNodeMix")
    mix_mood.data_type = "RGBA"
    mix_mood.location = (180, 60)
    mix_mood.inputs[0].default_value = 0.0

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp_day.inputs["Fac"])
    nt.links.new(sep.outputs["Z"], ramp_storm.inputs["Fac"])
    nt.links.new(ramp_day.outputs["Color"], mix_mood.inputs[6])
    nt.links.new(ramp_storm.outputs["Color"], mix_mood.inputs[7])
    nt.links.new(mix_mood.outputs[2], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 2. Cinematic Low Golden Key Sun (34° elevation creates sculpted long shadows & glossy ABS bevels!)
    sun_data = bpy.data.lights.new("Key_Sun", type="SUN")
    sun_data.energy = 4.9
    sun_data.color = (1.0, 0.93, 0.80)
    sun_data.angle = math.radians(2.2)
    sun_obj = bpy.data.objects.new("Key_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(56.0), math.radians(14.0), math.radians(-46.0))
    light_col.objects.link(sun_obj)

    # 3. Strong Cool-Cyan Studio Rim Backlight (classic LEGO Batman plastic edge-highlight sparkle!)
    rim_data = bpy.data.lights.new("Rim_Sparkle", type="AREA")
    rim_data.energy = 185.0
    rim_data.color = (0.68, 0.88, 1.0)
    rim_data.size = 4.2
    rim_obj = bpy.data.objects.new("Rim_Sparkle", rim_data)
    rim_obj.location = Vector((-3.8, 4.6, 3.8))
    rim_obj.rotation_euler = (math.radians(122.0), 0.0, math.radians(-38.0))
    light_col.objects.link(rim_obj)

    # 4. Warm Soft Front-Side Bounce Fill (keeps T-Rex face & teeth expressive without flattening shadows)
    fill_data = bpy.data.lights.new("Warm_Bounce", type="AREA")
    fill_data.energy = 42.0
    fill_data.color = (1.0, 0.94, 0.84)
    fill_data.size = 3.5
    fill_obj = bpy.data.objects.new("Warm_Bounce", fill_data)
    fill_obj.location = Vector((3.2, -3.6, 2.2))
    fill_obj.rotation_euler = (math.radians(66.0), 0.0, math.radians(38.0))
    light_col.objects.link(fill_obj)

    # 5. Dynamic Action Point Light (powers Meteor fire glow, Lightning flash & Suit-Up energy burst!)
    fx_data = bpy.data.lights.new("Action_FX_Light", type="POINT")
    fx_data.energy = 0.0
    fx_data.color = (1.0, 0.45, 0.12)
    fx_data.shadow_soft_size = 0.35
    fx_obj = bpy.data.objects.new("Action_FX_Light", fx_data)
    fx_obj.location = Vector((0.0, 0.0, 2.5))
    light_col.objects.link(fx_obj)

    # 6. Macro Miniature Camera (9:16) + Focus Target Empty
    focus_target = bpy.data.objects.new("Focus_Target", None)
    focus_target.empty_display_type = "SPHERE"
    focus_target.empty_display_size = 0.2
    focus_target.location = Vector((0.0, 0.0, 0.6))
    light_col.objects.link(focus_target)

    cam_data = bpy.data.cameras.new("Main_Camera")
    cam_data.lens = 42.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 120.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = focus_target
    cam_data.dof.aperture_fstop = 3.4

    cam_obj = bpy.data.objects.new("Main_Camera", cam_data)
    cam_obj.rotation_mode = "XYZ"
    light_col.objects.link(cam_obj)
    scene.camera = cam_obj

    return {
        "sun": sun_obj,
        "rim": rim_obj,
        "fill": fill_obj,
        "fx_light": fx_obj,
        "bg_node": bg,
        "mood_mix": mix_mood,
        "focus_target": focus_target,
        "camera": cam_obj,
    }


def set_sky_mood(light_rig: dict, mood: str, frame: int | None = None) -> None:
    """Switch cinematic lighting between golden LEGO daylight, storm meteor doom, and lightning flash."""
    sun_d = light_rig["sun"].data
    rim_d = light_rig["rim"].data
    bg = light_rig["bg_node"]
    mix_mood = light_rig["mood_mix"]

    if mood == "lightning_flash":
        mix_mood.inputs[0].default_value = 0.35
        bg.inputs["Strength"].default_value = 2.6
        sun_d.energy = 6.5
        sun_d.color = (0.78, 0.88, 1.0)
        rim_d.energy = 380.0
    elif mood == "meteor_doom":
        mix_mood.inputs[0].default_value = 0.92
        bg.inputs["Strength"].default_value = 0.85
        sun_d.energy = 1.65
        sun_d.color = (1.0, 0.42, 0.18)
        rim_d.energy = 260.0
    else:
        mix_mood.inputs[0].default_value = 0.0
        bg.inputs["Strength"].default_value = 1.15
        sun_d.energy = 4.9
        sun_d.color = (1.0, 0.93, 0.80)
        rim_d.energy = 185.0

    if frame is not None:
        mix_mood.inputs[0].keyframe_insert("default_value", frame=frame)
        bg.inputs["Strength"].keyframe_insert("default_value", frame=frame)
        sun_d.keyframe_insert("energy", frame=frame)
        sun_d.keyframe_insert("color", frame=frame)
        rim_d.keyframe_insert("energy", frame=frame)


def setup_v3_kid_friendly_lighting(scene: bpy.types.Scene) -> dict:
    """Soft, warm, gentle-on-children's-eyes LEGO Movie lighting (AgX Base Contrast, soft shadows, pastel sky)."""
    # Gentle natural color look — zero harsh neon glare!
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.02
    scene.view_settings.gamma = 1.0

    light_col = bpy.data.collections.new("Lighting_Camera")
    scene.collection.children.link(light_col)

    world = bpy.data.worlds.new("LEGO_SoftSkyWorld")
    scene.world = world
    nt = world.node_tree
    if nt is None:
        world.use_nodes = True
        nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (640, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (400, 0)
    bg.inputs["Strength"].default_value = 1.05

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-560, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-360, 0)

    # Soft storybook pastel sky (creamy horizon -> gentle powder blue -> soft periwinkle zenith)
    ramp_day = nt.nodes.new("ShaderNodeValToRGB")
    ramp_day.location = (-100, 180)
    elts = ramp_day.color_ramp.elements
    elts[0].position = 0.0
    elts[0].color = (0.68, 0.82, 0.90, 1.0)
    elts[1].position = 0.56
    elts[1].color = (0.24, 0.50, 0.82, 1.0)
    e_mid = ramp_day.color_ramp.elements.new(0.18)
    e_mid.color = (0.56, 0.78, 0.92, 1.0)

    # Soft cozy dusk-storm gradient for meteor twist (gentle twilight indigo + warm peach horizon — no harsh strobe!)
    ramp_storm = nt.nodes.new("ShaderNodeValToRGB")
    ramp_storm.location = (-100, -100)
    se = ramp_storm.color_ramp.elements
    se[0].position = 0.0
    se[0].color = (0.62, 0.34, 0.24, 1.0)
    se[1].position = 0.55
    se[1].color = (0.14, 0.16, 0.34, 1.0)
    se_mid = ramp_storm.color_ramp.elements.new(0.20)
    se_mid.color = (0.34, 0.24, 0.42, 1.0)

    mix_mood = nt.nodes.new("ShaderNodeMix")
    mix_mood.data_type = "RGBA"
    mix_mood.location = (180, 60)
    mix_mood.inputs[0].default_value = 0.0

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp_day.inputs["Fac"])
    nt.links.new(sep.outputs["Z"], ramp_storm.inputs["Fac"])
    nt.links.new(ramp_day.outputs["Color"], mix_mood.inputs[6])
    nt.links.new(ramp_storm.outputs["Color"], mix_mood.inputs[7])
    nt.links.new(mix_mood.outputs[2], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Soft Warm Diffused Daylight Sun (wide 5.5° penumbra -> creamy soft shadows!)
    sun_data = bpy.data.lights.new("Key_Sun", type="SUN")
    sun_data.energy = 3.7
    sun_data.color = (1.0, 0.95, 0.87)
    sun_data.angle = math.radians(5.5)
    sun_obj = bpy.data.objects.new("Key_Sun", sun_data)
    sun_obj.rotation_euler = (math.radians(52.0), math.radians(14.0), math.radians(-42.0))
    light_col.objects.link(sun_obj)

    # Soft Sky Rim Light (gentle pastel edge highlight on micro-studs)
    rim_data = bpy.data.lights.new("Rim_Sparkle", type="AREA")
    rim_data.energy = 115.0
    rim_data.color = (0.82, 0.91, 1.0)
    rim_data.size = 5.0
    rim_obj = bpy.data.objects.new("Rim_Sparkle", rim_data)
    rim_obj.location = Vector((-3.8, 4.6, 3.8))
    rim_obj.rotation_euler = (math.radians(122.0), 0.0, math.radians(-38.0))
    light_col.objects.link(rim_obj)

    # Warm Gentle Bounce Fill
    fill_data = bpy.data.lights.new("Warm_Bounce", type="AREA")
    fill_data.energy = 48.0
    fill_data.color = (1.0, 0.96, 0.90)
    fill_data.size = 4.2
    fill_obj = bpy.data.objects.new("Warm_Bounce", fill_data)
    fill_obj.location = Vector((3.2, -3.6, 2.2))
    fill_obj.rotation_euler = (math.radians(66.0), 0.0, math.radians(38.0))
    light_col.objects.link(fill_obj)

    # Soft Action Accent Light (warm amber meteor glow / soft sky-gold suit-up glow)
    fx_data = bpy.data.lights.new("Action_FX_Light", type="POINT")
    fx_data.energy = 0.0
    fx_data.color = (1.0, 0.65, 0.35)
    fx_data.shadow_soft_size = 0.55
    fx_obj = bpy.data.objects.new("Action_FX_Light", fx_data)
    fx_obj.location = Vector((0.0, 0.0, 2.5))
    light_col.objects.link(fx_obj)

    focus_target = bpy.data.objects.new("Focus_Target", None)
    focus_target.empty_display_type = "SPHERE"
    focus_target.empty_display_size = 0.2
    focus_target.location = Vector((0.0, 0.0, 0.6))
    light_col.objects.link(focus_target)

    cam_data = bpy.data.cameras.new("Main_Camera")
    cam_data.lens = 42.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 120.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = focus_target
    cam_data.dof.aperture_fstop = 3.6

    cam_obj = bpy.data.objects.new("Main_Camera", cam_data)
    cam_obj.rotation_mode = "XYZ"
    light_col.objects.link(cam_obj)
    scene.camera = cam_obj

    return {
        "sun": sun_obj,
        "rim": rim_obj,
        "fill": fill_obj,
        "fx_light": fx_obj,
        "bg_node": bg,
        "mood_mix": mix_mood,
        "focus_target": focus_target,
        "camera": cam_obj,
    }


def set_v3_soft_sky_mood(light_rig: dict, mood: str, frame: int | None = None) -> None:
    """Kid-friendly V3 lighting mood switcher (soft pastel daylight <-> gentle dusk-indigo; ZERO harsh strobe)."""
    sun_d = light_rig["sun"].data
    rim_d = light_rig["rim"].data
    bg = light_rig["bg_node"]
    mix_mood = light_rig["mood_mix"]

    if mood == "meteor_dusk":
        mix_mood.inputs[0].default_value = 0.82
        bg.inputs["Strength"].default_value = 0.88
        sun_d.energy = 1.95
        sun_d.color = (1.0, 0.72, 0.50)
        rim_d.energy = 145.0
    elif mood == "soft_spark":
        # Gentle warm twilight glint (never blinding white strobe!)
        mix_mood.inputs[0].default_value = 0.52
        bg.inputs["Strength"].default_value = 1.18
        sun_d.energy = 2.85
        sun_d.color = (0.94, 0.92, 1.0)
        rim_d.energy = 175.0
    else:
        mix_mood.inputs[0].default_value = 0.0
        bg.inputs["Strength"].default_value = 1.05
        sun_d.energy = 3.7
        sun_d.color = (1.0, 0.95, 0.87)
        rim_d.energy = 115.0

    if frame is not None:
        mix_mood.inputs[0].keyframe_insert("default_value", frame=frame)
        bg.inputs["Strength"].keyframe_insert("default_value", frame=frame)
        sun_d.keyframe_insert("energy", frame=frame)
        sun_d.keyframe_insert("color", frame=frame)
        rim_d.keyframe_insert("energy", frame=frame)


def point_camera_at(
    cam_obj: bpy.types.Object,
    focus_target: bpy.types.Object,
    cam_loc: tuple[float, float, float],
    target_loc: tuple[float, float, float],
    roll_deg: float = 0.0,
) -> None:
    """Aim camera cleanly at target_loc with optional Dutch roll and lock DOF focus."""
    cpos = Vector(cam_loc)
    tpos = Vector(target_loc)
    cam_obj.location = cpos
    focus_target.location = tpos
    direction = tpos - cpos
    quat = direction.to_track_quat("-Z", "Y")
    if abs(roll_deg) > 1e-4:
        quat = quat @ Quaternion((0.0, 0.0, 1.0), math.radians(roll_deg))
    cam_obj.rotation_mode = "XYZ"
    cam_obj.rotation_euler = quat.to_euler("XYZ")
