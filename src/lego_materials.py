"""Blender 5.3 LEGO Batman Movie-grade ABS plastic shader factory with per-brick Random micro-variation."""
from __future__ import annotations

import bpy

from src.config import LEGO_COLORS, TRANS_COLORS

_MATERIAL_CACHE: dict[str, bpy.types.Material] = {}


def clear_material_cache() -> None:
    _MATERIAL_CACHE.clear()


def _get_or_init_nodes(mat: bpy.types.Material):
    nt = mat.node_tree
    if nt is None:
        mat.use_nodes = True
        nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf, out


def get_lego_material(color_name: str) -> bpy.types.Material:
    """Return a cached Blender 5.3 LEGO Batman-grade ABS plastic material with subtle per-brick randomness."""
    if color_name in _MATERIAL_CACHE:
        cached = _MATERIAL_CACHE[color_name]
        try:
            _ = cached.name
            return cached
        except ReferenceError:
            del _MATERIAL_CACHE[color_name]

    existing = bpy.data.materials.get(f"LEGO_{color_name}")
    if existing is not None:
        _MATERIAL_CACHE[color_name] = existing
        return existing

    mat = bpy.data.materials.new(name=f"LEGO_{color_name}")
    nt, bsdf, _ = _get_or_init_nodes(mat)

    if color_name in TRANS_COLORS:
        r, g, b, emit_str = TRANS_COLORS[color_name]
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.045
        bsdf.inputs["IOR"].default_value = 1.49
        bsdf.inputs["Transmission Weight"].default_value = 0.90
        bsdf.inputs["Coat Weight"].default_value = 0.45
        bsdf.inputs["Coat Roughness"].default_value = 0.03
        if emit_str > 0.0:
            # Keep flame hues richly saturated orange/gold under AgX instead of washing out to pink!
            bsdf.inputs["Emission Color"].default_value = (r, g, b, 1.0)
            bsdf.inputs["Emission Strength"].default_value = min(1.35, emit_str * 0.65)
    else:
        if color_name not in LEGO_COLORS:
            raise KeyError(f"Unknown LEGO color: {color_name}")
        r, g, b = LEGO_COLORS[color_name]
        bsdf.inputs["IOR"].default_value = 1.46
        bsdf.inputs["Coat Weight"].default_value = 0.36
        bsdf.inputs["Coat Roughness"].default_value = 0.055
        bsdf.inputs["Subsurface Weight"].default_value = 0.075
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.014

        if color_name == "metallic_silver":
            bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.72
            bsdf.inputs["Roughness"].default_value = 0.14
        elif color_name in ("cloud_white", "cloud_cream"):
            # Soft warm cloud LEGO bricks with gentle skylight glow
            bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.24
            bsdf.inputs["Emission Color"].default_value = (0.96, 0.96, 0.94, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 0.16
        else:
            # LEGO Batman Movie Secret: Per-brick Object Random subtle tint/value & gloss jitter
            # Soft kid-friendly saturation (0.90) so colors stay rich yet gentle on children's eyes!
            obj_info = nt.nodes.new("ShaderNodeObjectInfo")
            obj_info.location = (-860, 260)

            map_val = nt.nodes.new("ShaderNodeMapRange")
            map_val.location = (-620, 260)
            map_val.inputs["From Min"].default_value = 0.0
            map_val.inputs["From Max"].default_value = 1.0
            map_val.inputs["To Min"].default_value = 0.95
            map_val.inputs["To Max"].default_value = 1.05

            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.location = (-360, 260)
            hsv.inputs["Color"].default_value = (r, g, b, 1.0)
            hsv.inputs["Hue"].default_value = 0.5
            hsv.inputs["Saturation"].default_value = 0.90
            nt.links.new(obj_info.outputs["Random"], map_val.inputs["Value"])
            nt.links.new(map_val.outputs["Result"], hsv.inputs["Value"])
            nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])

            tex_coord = nt.nodes.new("ShaderNodeTexCoord")
            tex_coord.location = (-860, -40)

            # Broad smudge / fingerprint roughness map
            noise_smudge = nt.nodes.new("ShaderNodeTexNoise")
            noise_smudge.location = (-620, 40)
            noise_smudge.inputs["Scale"].default_value = 26.0
            noise_smudge.inputs["Detail"].default_value = 6.0
            noise_smudge.inputs["Roughness"].default_value = 0.58

            map_rough = nt.nodes.new("ShaderNodeMapRange")
            map_rough.location = (-360, 40)
            map_rough.inputs["From Min"].default_value = 0.25
            map_rough.inputs["From Max"].default_value = 0.78
            map_rough.inputs["To Min"].default_value = 0.10
            map_rough.inputs["To Max"].default_value = 0.21

            # Fine micro-scratch + molded ABS texture bump
            noise_bump = nt.nodes.new("ShaderNodeTexNoise")
            noise_bump.location = (-620, -200)
            noise_bump.inputs["Scale"].default_value = 190.0
            noise_bump.inputs["Detail"].default_value = 5.0
            noise_bump.inputs["Distortion"].default_value = 0.6

            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (-340, -200)
            bump.inputs["Strength"].default_value = 0.018
            bump.inputs["Distance"].default_value = 0.002

            nt.links.new(tex_coord.outputs["Object"], noise_smudge.inputs["Vector"])
            nt.links.new(noise_smudge.outputs["Fac"], map_rough.inputs["Value"])
            nt.links.new(map_rough.outputs["Result"], bsdf.inputs["Roughness"])

            nt.links.new(tex_coord.outputs["Object"], noise_bump.inputs["Vector"])
            nt.links.new(noise_bump.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    _MATERIAL_CACHE[color_name] = mat
    return mat
