"""Official LEGO Jurassic World Satin-Gloss ABS Plastic & Realistic CGI Jungle Material Library (Blender 5.3)."""
from __future__ import annotations

from pathlib import Path

import bpy

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_DIR_V4 = PROJECT_ROOT / "textures_v4"

_V4_MAT_CACHE: dict[str, bpy.types.Material] = {}


def clear_v4_material_cache() -> None:
    _V4_MAT_CACHE.clear()


def _load_image_cached(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    key = path.name
    img = bpy.data.images.get(key)
    if img is None:
        img = bpy.data.images.load(str(path), check_existing=True)
        img.name = key
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def get_lego_abs_mat(
    name: str,
    rgb: tuple[float, float, float],
    roughness: float = 0.20,
    coat: float = 0.28,
    metallic: float = 0.0,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
) -> bpy.types.Material:
    """Create studio-grade LEGO Jurassic World satin ABS plastic shader (micro-grain + AO seams + soft subsurface)."""
    key = f"V4_ABS_{name}"
    if key in _V4_MAT_CACHE and bpy.data.materials.get(key) is not None:
        return _V4_MAT_CACHE[key]

    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (620, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (280, 0)

    # Soft AO crevice darkening so molded LEGO joint parting lines pop like a macro toy render!
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-220, 220)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.065
    ao.inputs["Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (40, 200)
    mix_ao.inputs[0].default_value = 0.28
    mix_ao.inputs[6].default_value = (rgb[0], rgb[1], rgb[2], 1.0)

    # Subtle authentic LEGO ABS injection-mold fine orange-peel micro-grain!
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-560, -140)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-340, -140)
    noise.inputs["Scale"].default_value = 380.0
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.55

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-100, -80)
    mr.inputs["From Min"].default_value = 0.30
    mr.inputs["From Max"].default_value = 0.70
    mr.inputs["To Min"].default_value = max(0.06, roughness - 0.04)
    mr.inputs["To Max"].default_value = min(0.55, roughness + 0.05)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-40, -240)
    bump.inputs["Strength"].default_value = 0.015
    bump.inputs["Distance"].default_value = 0.002

    bsdf.inputs["IOR"].default_value = 1.49
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.09
    if "Subsurface Weight" in bsdf.inputs and metallic < 0.1 and transmission < 0.1:
        bsdf.inputs["Subsurface Weight"].default_value = 0.035
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.015
    if transmission > 0.0 and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if emission_strength > 0.0 and "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _V4_MAT_CACHE[key] = mat
    return mat


def get_printed_lego_mat(
    name: str,
    tex_filename: str,
    roughness: float = 0.19,
    coat: float = 0.30,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    """Create official LEGO ABS plastic shader driven by a crisp 2K printed graphic decal image (UV-mapped)."""
    key = f"V4_PRINT_{name}"
    if key in _V4_MAT_CACHE and bpy.data.materials.get(key) is not None:
        return _V4_MAT_CACHE[key]

    img = _load_image_cached(TEX_DIR_V4 / tex_filename, colorspace="sRGB")
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (660, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, 120)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-320, 180)
    tex.image = img
    tex.extension = "EXTEND"

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-300, -40)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.065

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (40, 140)
    mix_ao.inputs[0].default_value = 0.26

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-340, -240)
    noise.inputs["Scale"].default_value = 400.0
    noise.inputs["Detail"].default_value = 4.0

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (-100, -180)
    mr.inputs["From Min"].default_value = 0.30
    mr.inputs["From Max"].default_value = 0.70
    mr.inputs["To Min"].default_value = max(0.08, roughness - 0.03)
    mr.inputs["To Max"].default_value = min(0.45, roughness + 0.04)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-40, -340)
    bump.inputs["Strength"].default_value = 0.014
    bump.inputs["Distance"].default_value = 0.002

    bsdf.inputs["IOR"].default_value = 1.49
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.09
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.03
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.014

    nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    if emission_strength > 0.0 and "Emission Strength" in bsdf.inputs:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _V4_MAT_CACHE[key] = mat
    return mat


def get_jungle_ground_mat() -> bpy.types.Material:
    """Realistic stylized Isla Nublar jungle earth, pebbles, twigs & moss shader (matching 12:26 reference!)."""
    key = "V4_CGI_JungleGround"
    if key in _V4_MAT_CACHE and bpy.data.materials.get(key) is not None:
        return _V4_MAT_CACHE[key]

    alb = _load_image_cached(TEX_DIR_V4 / "jungle_ground_albedo.png", colorspace="sRGB")
    bmp = _load_image_cached(TEX_DIR_V4 / "jungle_ground_bump.png", colorspace="Non-Color")

    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (660, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-740, 0)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-540, 0)
    mapping.inputs["Scale"].default_value = (11.0, 11.0, 11.0)

    tex_c = nt.nodes.new("ShaderNodeTexImage")
    tex_c.location = (-280, 160)
    tex_c.image = alb
    tex_b = nt.nodes.new("ShaderNodeTexImage")
    tex_b.location = (-280, -140)
    tex_b.image = bmp

    # Macro noise adds natural sunlit/damp moss tonal variation across the clearing!
    mac = nt.nodes.new("ShaderNodeTexNoise")
    mac.location = (-280, 360)
    mac.inputs["Scale"].default_value = 0.65
    mac.inputs["Detail"].default_value = 3.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-60, 360)
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.72, 0.78, 0.62, 1.0)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (1.08, 1.02, 0.94, 1.0)

    mix_mac = nt.nodes.new("ShaderNodeMix")
    mix_mac.data_type = "RGBA"
    mix_mac.blend_type = "MULTIPLY"
    mix_mac.location = (120, 180)
    mix_mac.inputs[0].default_value = 0.55

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (40, -160)
    bump.inputs["Strength"].default_value = 0.38
    bump.inputs["Distance"].default_value = 0.025

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = (40, -20)
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.85
    mr.inputs["To Min"].default_value = 0.88
    mr.inputs["To Max"].default_value = 0.60

    nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex_c.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex_b.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], mac.inputs["Vector"])
    nt.links.new(mac.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(tex_c.outputs["Color"], mix_mac.inputs[6])
    nt.links.new(ramp.outputs["Color"], mix_mac.inputs[7])
    nt.links.new(mix_mac.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(tex_b.outputs["Color"], bump.inputs["Height"])
    nt.links.new(tex_b.outputs["Color"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _V4_MAT_CACHE[key] = mat
    return mat


def get_jungle_foliage_mat(
    name: str,
    rgb: tuple[float, float, float] = (0.14, 0.34, 0.11),
    roughness: float = 0.44,
) -> bpy.types.Material:
    """Lush stylized CGI Jurassic Park tropical fern/palm leaf shader with warm translucent backlighting."""
    key = f"V4_CGI_Leaf_{name}"
    if key in _V4_MAT_CACHE and bpy.data.materials.get(key) is not None:
        return _V4_MAT_CACHE[key]

    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (540, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)

    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    obj_info.location = (-380, 220)
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.location = (-100, 180)
    hsv.inputs["Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    hsv.inputs["Saturation"].default_value = 0.94

    mr_v = nt.nodes.new("ShaderNodeMapRange")
    mr_v.location = (-240, 180)
    mr_v.inputs["To Min"].default_value = 0.84
    mr_v.inputs["To Max"].default_value = 1.18

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-460, -140)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-240, -140)
    wave.inputs["Scale"].default_value = 14.0
    wave.inputs["Distortion"].default_value = 2.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-20, -140)
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.008

    bsdf.inputs["Roughness"].default_value = roughness
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.22
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.04

    nt.links.new(obj_info.outputs["Random"], mr_v.inputs["Value"])
    nt.links.new(mr_v.outputs["Result"], hsv.inputs["Value"])
    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _V4_MAT_CACHE[key] = mat
    return mat


def get_jungle_bark_mat(name: str = "PalmBark", rgb: tuple[float, float, float] = (0.24, 0.17, 0.11)) -> bpy.types.Material:
    """Stylized CGI tropical palm trunk & rock cliff shader."""
    key = f"V4_CGI_{name}"
    if key in _V4_MAT_CACHE and bpy.data.materials.get(key) is not None:
        return _V4_MAT_CACHE[key]

    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (200, 0)
    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs["Roughness"].default_value = 0.80

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-460, -100)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-240, -100)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 9.0
    wave.inputs["Distortion"].default_value = 3.5

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (-20, -100)
    bump.inputs["Strength"].default_value = 0.28
    bump.inputs["Distance"].default_value = 0.02

    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    _V4_MAT_CACHE[key] = mat
    return mat
