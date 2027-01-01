"""V14 materials: glossy toy plastic, prints, animated faces and eyes, brick walls, grounds, sky."""
from __future__ import annotations

import bpy

from .bl_core import BH, P, lin

_cache: dict = {}


def clear():
    _cache.clear()


class N:
    """Tiny node helper: n.new('ShaderNodeMath', op='ADD', i0=..., i1=...)."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        if hasattr(self.mat, "use_nodes") and not self.mat.use_nodes:
            self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")

    def new(self, kind, name=None, attrs=None, **inputs):
        n = self.nt.nodes.new(kind)
        if name:
            n.name = n.label = name
        for k, v in (attrs or {}).items():
            setattr(n, k, v)
        for k, v in inputs.items():
            self.put(n, k, v)
        return n

    def put(self, n, key, v):
        sock = n.inputs[int(key[1:])] if key[0] == "i" and key[1:].isdigit() else n.inputs[key.replace("_", " ")]
        if hasattr(v, "is_output"):
            self.nt.links.new(v, sock)
        elif isinstance(v, bpy.types.Node):
            self.nt.links.new(v.outputs[0], sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None):
        kw = {"i0": a, "i1": b}
        if c is not None:
            kw["i2"] = c
        return self.new("ShaderNodeMath", attrs={"operation": op}, **kw).outputs[0]

    def mix(self, fac, a, b, mode="MIX"):
        n = self.new("ShaderNodeMix", attrs={"data_type": "RGBA", "blend_type": mode})
        self.put(n, "i0", fac)
        for i, v in ((6, a), (7, b)):
            if hasattr(v, "is_output"):
                self.nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[2]

    def smooth(self, x, a, b):
        n = self.new("ShaderNodeMapRange", attrs={"interpolation_type": "SMOOTHSTEP"}, i0=x, i1=a, i2=b, i3=0.0, i4=1.0)
        return n.outputs[0]

    def bsdf(self, color, rough=0.3, coat=0.25, bump=None, metal=0.0, emit=None, emit_s=0.0, sss=0.0, **extra):
        b = self.new("ShaderNodeBsdfPrincipled")
        self.put(b, "Base_Color", color)
        self.put(b, "Roughness", rough)
        self.put(b, "Metallic", metal)
        self.put(b, "Coat_Weight", coat)
        self.put(b, "Coat_Roughness", 0.12)
        if sss:
            self.put(b, "Subsurface_Weight", sss)
            b.inputs["Subsurface Radius"].default_value = (1.0, 0.5, 0.3)
            b.inputs["Subsurface Scale"].default_value = 0.04
        if bump is not None:
            self.put(b, "Normal", bump)
        if emit is not None:
            self.put(b, "Emission_Color", emit)
            self.put(b, "Emission_Strength", emit_s)
        for k, v in extra.items():
            self.put(b, k, v)
        self.nt.links.new(b.outputs[0], self.out.inputs[0])
        return b

    def bump(self, height, strength=0.3, dist=0.01):
        return self.new("ShaderNodeBump", Height=height, Strength=strength, Distance=dist).outputs[0]


def image(path, srgb=True):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    return img


def _memo(key, fn):
    m = _cache.get(key)
    if m is None:
        m = _cache[key] = fn()
    return m


# ------------------------------------------------------------------ plastics
def plastic(color, rough=0.28, coat=0.3, wear=0.012):
    """Injection molded ABS: clean colour, soft clear highlights, barely visible surface waviness."""
    def make():
        n = N(f"plastic_{color}")
        tc = n.new("ShaderNodeTexCoord")
        nz = n.new("ShaderNodeTexNoise", Vector=tc.outputs["Object"], Scale=26.0, Detail=2.0)
        n.bsdf(lin(color), rough, coat, n.bump(nz.outputs[0], wear * 8, 0.004))
        return n.mat
    return _memo(("plastic", color, rough, coat), make)


def flat(color, rough=0.6):
    def make():
        n = N(f"flat_{color}")
        n.bsdf(lin(color), rough, 0.0)
        return n.mat
    return _memo(("flat", color, rough), make)


def metal(color="#9AA3AD", rough=0.32):
    def make():
        n = N(f"metal_{color}")
        tc = n.new("ShaderNodeTexCoord")
        nz = n.new("ShaderNodeTexNoise", Vector=tc.outputs["Object"], Scale=7.0, Detail=3.0)
        r = n.math("ADD", rough - 0.08, n.math("MULTIPLY", nz.outputs[0], 0.18))
        n.bsdf(lin(color), r, 0.0, metal=0.9)
        return n.mat
    return _memo(("metal", color, rough), make)


def emit(color, strength=4.0, name=None):
    def make():
        n = N(name or f"emit_{color}")
        e = n.new("ShaderNodeEmission", name="EMIT")
        n.put(e, "Color", lin(color))
        n.put(e, "Strength", strength)
        n.nt.links.new(e.outputs[0], n.out.inputs[0])
        return n.mat
    return make() if name else _memo(("emit", color, strength), make)


def glass(tint="#CFE8F2", opacity=0.16, rough=0.04):
    """Cheap architectural glass: see-through with a fresnel sheen, no caustic noise."""
    def make():
        n = N(f"glass_{tint}")
        t = n.new("ShaderNodeBsdfTransparent")
        t.inputs[0].default_value = lin(tint)
        g = n.new("ShaderNodeBsdfGlossy")
        g.inputs["Roughness"].default_value = rough
        lw = n.new("ShaderNodeLayerWeight", Blend=0.35)
        fac = n.math("ADD", n.math("MULTIPLY", lw.outputs[1], 0.55), opacity)
        m = n.new("ShaderNodeMixShader", i0=fac)
        n.nt.links.new(t.outputs[0], m.inputs[1])
        n.nt.links.new(g.outputs[0], m.inputs[2])
        n.nt.links.new(m.outputs[0], n.out.inputs[0])
        return n.mat
    return _memo(("glass", tint, opacity, rough), make)


# ------------------------------------------------------------------ prints
def printed(path, base="#FFFFFF", rough=0.3, coat=0.25, scales=0.0, clip=True, glow=0.0):
    """UV print with alpha over a plastic base colour. ``scales`` adds molded skin relief."""
    def make():
        n = N(f"print_{bpy.path.basename(path)}")
        uv = n.new("ShaderNodeUVMap")
        tx = n.new("ShaderNodeTexImage", attrs={"extension": "CLIP" if clip else "EXTEND", "interpolation": "Cubic"}, Vector=uv)
        tx.image = image(path)
        col = n.mix(tx.outputs[1], lin(base), tx.outputs[0])
        bump = None
        if scales:
            tc = n.new("ShaderNodeTexCoord")
            vo = n.new("ShaderNodeTexVoronoi", attrs={"feature": "SMOOTH_F1"}, Vector=tc.outputs["Object"], Scale=scales)
            bump = n.bump(vo.outputs[0], 0.16, 0.012)
            dark = n.smooth(vo.outputs[0], 0.25, 0.75)
            col = n.mix(n.math("MULTIPLY", dark, 0.10), col, (0.02, 0.02, 0.02, 1))
        n.bsdf(col, rough, coat, bump, emit=col if glow else None, emit_s=glow)
        return n.mat
    return _memo(("print", path, base, rough, scales, glow), make)


def face(path, skin, cols, rows, uid):
    """Printed 2D face atlas. Node 'FACE' is a Mapping whose location picks the tile (keyed CONSTANT)."""
    n = N(f"face_{uid}")
    uv = n.new("ShaderNodeUVMap")
    mp = n.new("ShaderNodeMapping", name="FACE", Vector=uv)
    mp.inputs["Scale"].default_value = (1 / cols, 1 / rows, 1)
    tx = n.new("ShaderNodeTexImage", attrs={"extension": "CLIP", "interpolation": "Cubic"}, Vector=mp)
    tx.image = image(path)
    col = n.mix(tx.outputs[1], lin(skin), tx.outputs[0])
    n.bsdf(col, 0.3, 0.25)
    return n.mat


def eye(iris="#F2B21B", sclera="#FFF7E0", pupil=0.34, slit=2.6, iris_r=0.78, uid="eye"):
    """Ball eye looking along local +Z (local +Y is up). Values PUPIL, SLIT, GLOW and colour IRIS are animatable."""
    n = N(f"eye_{uid}")
    tc = n.new("ShaderNodeTexCoord")
    sp = n.new("ShaderNodeSeparateXYZ", i0=tc.outputs["Object"])
    x, y, z = sp.outputs
    pv = n.new("ShaderNodeValue", name="PUPIL")
    sv = n.new("ShaderNodeValue", name="SLIT")
    gv = n.new("ShaderNodeValue", name="GLOW")
    ic = n.new("ShaderNodeRGB", name="IRIS")
    pv.outputs[0].default_value, sv.outputs[0].default_value, gv.outputs[0].default_value = pupil, slit, 0.0
    ic.outputs[0].default_value = lin(iris)
    r = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", x, x), n.math("MULTIPLY", y, y)))
    front = n.smooth(z, -0.02, 0.04)
    iris_m = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(r, iris_r - 0.03, iris_r + 0.01)), front)
    xs = n.math("MULTIPLY", x, sv.outputs[0])
    rp = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", xs, xs), n.math("MULTIPLY", n.math("MULTIPLY", y, y), 0.8)))
    pup = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(n.math("DIVIDE", rp, n.math("MAXIMUM", pv.outputs[0], 0.02)), 0.93, 1.05)), front)
    shade = n.mix(n.smooth(r, 0.25, iris_r), ic.outputs[0], n.mix(0.6, ic.outputs[0], (0, 0, 0, 1), "MIX"))
    col = n.mix(iris_m, lin(sclera), shade)
    col = n.mix(pup, col, (0.004, 0.004, 0.006, 1))
    hx, hy = n.math("ADD", x, 0.26), n.math("SUBTRACT", y, 0.34)
    hl = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", hx, hx), n.math("MULTIPLY", hy, hy)))
    h_m = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(hl, 0.13, 0.17)), front)
    hx2, hy2 = n.math("SUBTRACT", x, 0.22), n.math("ADD", y, 0.30)
    hl2 = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", hx2, hx2), n.math("MULTIPLY", hy2, hy2)))
    h_m = n.math("MAXIMUM", h_m, n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(hl2, 0.05, 0.08)), front))
    col = n.mix(h_m, col, (1, 1, 1, 1))
    glow = n.math("ADD", n.math("MULTIPLY", h_m, 0.9), n.math("MULTIPLY", n.math("MULTIPLY", iris_m, n.math("SUBTRACT", 1.0, pup)), gv.outputs[0]))
    n.bsdf(col, 0.08, 0.6, emit=col, emit_s=glow)
    return n.mat


# ------------------------------------------------------------------ architecture
def _wall_uv(n):
    ge = n.new("ShaderNodeNewGeometry")
    nx, ny, nz = n.new("ShaderNodeSeparateXYZ", i0=ge.outputs["Normal"]).outputs
    px, py, pz = n.new("ShaderNodeSeparateXYZ", i0=ge.outputs["Position"]).outputs
    isx = n.math("GREATER_THAN", n.math("ABSOLUTE", nx), 0.7)
    top = n.math("GREATER_THAN", n.math("ABSOLUTE", nz), 0.7)
    u = n.math("ADD", n.math("MULTIPLY", py, isx), n.math("MULTIPLY", px, n.math("SUBTRACT", 1.0, isx)))
    return u, px, py, pz, top


def brick_wall(color, color2=None, rough=0.34, length=4, height=BH, vary=0.05, studs=True):
    """World-space brick courses on walls and stud relief on top faces."""
    def make():
        n = N(f"wall_{color}")
        u, px, py, pz, top = _wall_uv(n)
        v = n.new("ShaderNodeCombineXYZ", i0=u, i1=pz)
        br = n.new("ShaderNodeTexBrick", attrs={"offset": 0.5}, Vector=v, Scale=1.0, Mortar_Size=0.012, Mortar_Smooth=0.35,
                   Bias=0.0, Brick_Width=length * P, Row_Height=height)
        br.inputs["Color1"].default_value = (0, 0, 0, 1)
        br.inputs["Color2"].default_value = (1, 1, 1, 1)
        br.inputs["Mortar"].default_value = (0.5, 0.5, 0.5, 1)
        c0 = lin(color)
        c1 = lin(color2) if color2 else tuple(min(1, c * (1 - 2.4 * vary)) for c in c0[:3]) + (1,)
        bw = n.new("ShaderNodeRGBToBW", i0=br.outputs[0]).outputs[0]
        mort = n.math("MULTIPLY", br.outputs[1], n.math("SUBTRACT", 1.0, top))
        col = n.mix(bw, c0, c1)
        col = n.mix(n.math("MULTIPLY", mort, 0.72), col, tuple(c * 0.25 for c in c0[:3]) + (1,))
        h = n.math("SUBTRACT", 1.0, mort)
        if studs:
            fx = n.math("SUBTRACT", n.math("FRACT", n.math("DIVIDE", px, P)), 0.5)
            fy = n.math("SUBTRACT", n.math("FRACT", n.math("DIVIDE", py, P)), 0.5)
            d = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", fx, fx), n.math("MULTIPLY", fy, fy)))
            st = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(d, 0.27, 0.33)), top)
            h = n.math("ADD", h, n.math("MULTIPLY", st, 2.5))
        n.bsdf(col, rough, 0.18, n.bump(h, 0.55, 0.02))
        return n.mat
    return _memo(("brick", color, color2, length, round(height, 3), studs), make)


def panel(color, rough=0.45, size=(2.56, 1.28), line=0.02, wear=0.12):
    """Large riveted wall panels (labs, paddock walls)."""
    def make():
        n = N(f"panel_{color}")
        u, px, py, pz, top = _wall_uv(n)
        v = n.new("ShaderNodeCombineXYZ", i0=u, i1=pz)
        br = n.new("ShaderNodeTexBrick", attrs={"offset": 0.0}, Vector=v, Scale=1.0, Mortar_Size=line, Mortar_Smooth=0.2,
                   Brick_Width=size[0], Row_Height=size[1])
        nz = n.new("ShaderNodeTexNoise", Vector=n.new("ShaderNodeNewGeometry").outputs["Position"], Scale=1.6, Detail=5.0)
        c0 = lin(color)
        col = n.mix(n.math("MULTIPLY", n.smooth(nz.outputs[0], 0.42, 0.72), wear), c0, tuple(c * 0.55 for c in c0[:3]) + (1,))
        mort = n.math("MULTIPLY", br.outputs[1], n.math("SUBTRACT", 1.0, top))
        col = n.mix(n.math("MULTIPLY", mort, 0.7), col, tuple(c * 0.3 for c in c0[:3]) + (1,))
        n.bsdf(col, rough, 0.1, n.bump(n.math("SUBTRACT", 1.0, mort), 0.5, 0.02))
        return n.mat
    return _memo(("panel", color, size, rough), make)


def wood(color="#8A5A33", dark="#5B371C", plank=0.64, gloss=0.3, along="x"):
    """Warm plank floor or wall with grain."""
    def make():
        n = N(f"wood_{color}")
        ge = n.new("ShaderNodeNewGeometry")
        px, py, pz = n.new("ShaderNodeSeparateXYZ", i0=ge.outputs["Position"]).outputs
        a, b = {"x": (px, py), "y": (py, px), "z": (pz, n.math("ADD", px, py))}[along]
        v = n.new("ShaderNodeCombineXYZ", i0=a, i1=b)
        br = n.new("ShaderNodeTexBrick", attrs={"offset": 0.37}, Vector=v, Scale=1.0, Mortar_Size=0.010, Mortar_Smooth=0.2,
                   Brick_Width=3.2, Row_Height=plank)
        br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (0, 0, 0, 1), (1, 1, 1, 1)
        bw = n.new("ShaderNodeRGBToBW", i0=br.outputs[0]).outputs[0]
        gv = n.new("ShaderNodeCombineXYZ", i0=n.math("MULTIPLY", a, 0.9), i1=n.math("MULTIPLY", b, 11.0), i2=n.math("MULTIPLY", bw, 7.0))
        gr = n.new("ShaderNodeTexNoise", Vector=gv, Scale=2.2, Detail=4.0, Distortion=0.6)
        c = n.mix(n.smooth(gr.outputs[0], 0.35, 0.68), lin(color), lin(dark))
        c = n.mix(n.math("MULTIPLY", bw, 0.28), c, lin(dark))
        c = n.mix(n.math("MULTIPLY", br.outputs[1], 0.85), c, (0.01, 0.006, 0.004, 1))
        n.bsdf(c, gloss, 0.25, n.bump(n.math("SUBTRACT", 1.0, br.outputs[1]), 0.4, 0.015))
        return n.mat
    return _memo(("wood", color, dark, plank, along), make)


def tiles(c1="#D8D2C4", c2="#B9B1A0", size=0.96, gloss=0.16):
    def make():
        n = N(f"tiles_{c1}")
        ge = n.new("ShaderNodeNewGeometry")
        ck = n.new("ShaderNodeTexChecker", Vector=ge.outputs["Position"], Scale=1 / size)
        ck.inputs["Color1"].default_value, ck.inputs["Color2"].default_value = lin(c1), lin(c2)
        br = n.new("ShaderNodeTexBrick", attrs={"offset": 0.0}, Vector=ge.outputs["Position"], Scale=1.0, Mortar_Size=0.012,
                   Brick_Width=size, Row_Height=size)
        c = n.mix(n.math("MULTIPLY", br.outputs[1], 0.6), ck.outputs[0], (0.05, 0.05, 0.05, 1))
        n.bsdf(c, gloss, 0.3, n.bump(n.math("SUBTRACT", 1.0, br.outputs[1]), 0.3, 0.01))
        return n.mat
    return _memo(("tiles", c1, c2, size), make)


# ------------------------------------------------------------------ grounds
def ground(a, b, c, scale=0.35, rough=0.7, bump=0.5, studs=0.0, wet=0.0):
    """Three-tone natural ground. ``studs`` blends a stud relief in, ``wet`` adds puddle sheen."""
    def make():
        n = N(f"ground_{a}")
        ge = n.new("ShaderNodeNewGeometry")
        pos = ge.outputs["Position"]
        big = n.new("ShaderNodeTexNoise", Vector=pos, Scale=scale, Detail=5.0, Roughness=0.6).outputs[0]
        fin = n.new("ShaderNodeTexNoise", Vector=pos, Scale=scale * 22, Detail=3.0).outputs[0]
        col = n.mix(n.smooth(big, 0.38, 0.62), lin(a), lin(b))
        col = n.mix(n.math("MULTIPLY", n.smooth(fin, 0.52, 0.7), 0.55), col, lin(c))
        h = n.math("ADD", n.math("MULTIPLY", fin, 0.6), big)
        if studs:
            px, py, _ = n.new("ShaderNodeSeparateXYZ", i0=pos).outputs
            fx = n.math("SUBTRACT", n.math("FRACT", n.math("DIVIDE", px, P)), 0.5)
            fy = n.math("SUBTRACT", n.math("FRACT", n.math("DIVIDE", py, P)), 0.5)
            d = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", fx, fx), n.math("MULTIPLY", fy, fy)))
            h = n.math("ADD", n.math("MULTIPLY", h, 1 - studs), n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.smooth(d, 0.26, 0.34)), studs * 2.2))
        r = rough
        if wet:
            r = n.math("SUBTRACT", rough, n.math("MULTIPLY", n.smooth(big, 0.45, 0.6), wet))
        n.bsdf(col, r, 0.0, n.bump(h, bump, 0.03))
        return n.mat
    return _memo(("ground", a, b, c, scale, studs, wet), make)


def foliage(a, b, rough=0.38, trans=0.25):
    """Leaf plastic with per-object tint and a little light passing through."""
    def make():
        n = N(f"leaf_{a}")
        oi = n.new("ShaderNodeObjectInfo")
        ge = n.new("ShaderNodeNewGeometry")
        nz = n.new("ShaderNodeTexNoise", Vector=ge.outputs["Position"], Scale=1.3, Detail=1.0).outputs[0]
        f = n.math("ADD", n.math("MULTIPLY", oi.outputs["Random"], 0.55), n.math("MULTIPLY", n.smooth(nz, 0.35, 0.65), 0.45))
        col = n.mix(f, lin(a), lin(b))
        bs = n.bsdf(col, rough, 0.15)
        if trans:
            t = n.new("ShaderNodeBsdfTranslucent", i0=col)
            m = n.new("ShaderNodeMixShader", i0=trans)
            n.nt.links.new(bs.outputs[0], m.inputs[1])
            n.nt.links.new(t.outputs[0], m.inputs[2])
            n.nt.links.new(m.outputs[0], n.out.inputs[0])
        return n.mat
    return _memo(("leaf", a, b, trans), make)


def water(color="#1C7C94", rough=0.06):
    def make():
        n = N("water")
        ge = n.new("ShaderNodeNewGeometry")
        nz = n.new("ShaderNodeTexNoise", Vector=ge.outputs["Position"], Scale=1.4, Detail=3.0).outputs[0]
        n.bsdf(lin(color), rough, 0.5, n.bump(nz, 0.35, 0.06))
        return n.mat
    return _memo(("water", color), make)


def screen(path, strength=1.6):
    """Self-lit monitor or sign face."""
    def make():
        n = N(f"screen_{bpy.path.basename(path)}")
        uv = n.new("ShaderNodeUVMap")
        tx = n.new("ShaderNodeTexImage", attrs={"extension": "EXTEND"}, Vector=uv)
        tx.image = image(path)
        b = n.bsdf((0.01, 0.01, 0.01, 1), 0.12, 0.4, emit=tx.outputs[0], emit_s=strength)
        b.name = "SCREEN"
        return n.mat
    return _memo(("screen", path, strength), make)


def world_sky(scene, path, strength=1.0, rot=0.0, cam_boost=1.0):
    """Equirect sky used both as light and as backdrop."""
    w = bpy.data.worlds.new("sky")
    scene.world = w
    if hasattr(w, "use_nodes") and not w.use_nodes:
        w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    tx = nt.nodes.new("ShaderNodeTexEnvironment")
    tx.image = image(path)
    bg, bg2, mx, lp = (nt.nodes.new(k) for k in ("ShaderNodeBackground", "ShaderNodeBackground", "ShaderNodeMixShader", "ShaderNodeLightPath"))
    bg.name = "SKYLIGHT"
    bg.inputs[1].default_value, bg2.inputs[1].default_value = strength, strength * cam_boost
    L = nt.links.new
    L(tc.outputs["Generated"], mp.inputs[0]); L(mp.outputs[0], tx.inputs[0])
    L(tx.outputs[0], bg.inputs[0]); L(tx.outputs[0], bg2.inputs[0])
    L(lp.outputs["Is Camera Ray"], mx.inputs[0]); L(bg.outputs[0], mx.inputs[1]); L(bg2.outputs[0], mx.inputs[2])
    L(mx.outputs[0], out.inputs[0])
    return w
