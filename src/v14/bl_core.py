"""V14 Blender core: fast numpy mesh building, rounded bricks, lofts, molded unions and fcurve baking.

Everything static in a set is merged into a few meshes (``Builder``), everything that moves is a rig of
rigid plastic parts parented to bones whose rest axes equal the world axes (``Rig``).
Forward is +Y, up is +Z, right is +X.
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

P = 0.32            # stud pitch
BH = P * 1.2        # brick height
PH = BH / 3.0       # plate height
TAU = math.tau

_soup_cache: dict = {}
_mesh_cache: dict = {}


# ------------------------------------------------------------------ colour
def lin(c):
    """sRGB hex string or 0..1 tuple -> linear RGBA."""
    if isinstance(c, str):
        h = c.lstrip("#")
        c = tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    out = [(v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c[:3]]
    return (*out, 1.0)


# ------------------------------------------------------------------ scene
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _soup_cache.clear()
    _mesh_cache.clear()
    return bpy.context.scene


def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def obj(name, mesh, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), coll=None):
    o = bpy.data.objects.new(name, mesh)
    (coll or bpy.context.scene.collection).objects.link(o)
    o.location, o.rotation_euler = loc, rot
    o.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    if mat is not None and mesh is not None:
        if not mesh.materials:
            mesh.materials.append(None)
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = mat
    return o


# ------------------------------------------------------------------ polygon soup
class Soup:
    """Verts + n-gon faces, cheap to transform and concatenate."""
    __slots__ = ("v", "li", "lt", "uv")

    def __init__(self, v, li, lt, uv=None):
        self.v = np.asarray(v, np.float32).reshape(-1, 3)
        self.li = np.asarray(li, np.int32)
        self.lt = np.asarray(lt, np.int32)
        self.uv = None if uv is None else np.asarray(uv, np.float32).reshape(-1, 2)   # per loop

    def moved(self, mat):
        m = np.array(mat, np.float32)
        li, lt, uv = self.li, self.lt, self.uv
        if np.linalg.det(m[:3, :3]) < 0:                       # mirrored: flip the winding
            starts = np.concatenate(([0], np.cumsum(lt)[:-1]))
            idx = np.concatenate([np.arange(s + n - 1, s - 1, -1) for s, n in zip(starts, lt)])
            li = li[idx]
            uv = None if uv is None else uv[idx]
        return Soup(self.v @ m[:3, :3].T + m[:3, 3], li, lt, uv)


def soup_join(soups):
    off, vs, lis, lts, uvs = 0, [], [], [], []
    has_uv = any(s.uv is not None for s in soups)
    for s in soups:
        vs.append(s.v)
        lis.append(s.li + off)
        lts.append(s.lt)
        if has_uv:
            uvs.append(s.uv if s.uv is not None else np.zeros((len(s.li), 2), np.float32))
        off += len(s.v)
    return Soup(np.concatenate(vs), np.concatenate(lis), np.concatenate(lts), np.concatenate(uvs) if has_uv else None)


def soup_normals(v, li, lt):
    """Area weighted vertex normals: big flat faces stay flat, bevels stay round."""
    starts = np.concatenate(([0], np.cumsum(lt)[:-1])).astype(np.int64)
    nxt = np.arange(len(li)) + 1
    ends = starts + lt - 1
    nxt[ends] = starts
    a, b = v[li], v[li[nxt]]
    cr = np.cross(a, b)
    face_n = np.add.reduceat(cr, starts, axis=0)                # Newell: length = 2 * area
    fl = np.repeat(np.arange(len(lt)), lt)
    vn = np.zeros((len(v), 3), np.float64)
    np.add.at(vn, li, face_n[fl])
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    ln[ln < 1e-12] = 1.0
    return vn / ln


def soup_mesh(name, s: Soup, mats=(), mat_idx=None, smooth=True, weighted=True):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(s.v))
    me.vertices.foreach_set("co", s.v.ravel())
    me.loops.add(len(s.li))
    me.loops.foreach_set("vertex_index", s.li)
    me.polygons.add(len(s.lt))
    me.polygons.foreach_set("loop_start", np.concatenate(([0], np.cumsum(s.lt)[:-1])).astype(np.int32))
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None and len(mats) > 1:
        me.polygons.foreach_set("material_index", np.asarray(mat_idx, np.int32))
    if s.uv is not None:
        me.uv_layers.new(name="UV").data.foreach_set("uv", s.uv.ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(len(s.lt), bool(smooth)))
    if smooth and weighted:
        me.normals_split_custom_set_from_vertices(soup_normals(s.v.astype(np.float64), s.li, s.lt))
    me.validate(verbose=False, clean_customdata=False)
    me.update()
    return me


# ------------------------------------------------------------------ primitives (cached soups)
def _grid_faces(nu, nv, wrap_u=False, wrap_v=True):
    """Quads for a (nu rings, nv points) vertex grid."""
    f = []
    for i in range(nu if wrap_u else nu - 1):
        for j in range(nv if wrap_v else nv - 1):
            a, b = i * nv + j, i * nv + (j + 1) % nv
            c, d = ((i + 1) % nu) * nv + (j + 1) % nv, ((i + 1) % nu) * nv + j
            f.append((a, b, c, d))
    return f


def s_lathe(profile, seg=28):
    """Revolve (r, z) points around Z. Points with r == 0 become poles."""
    key = ("lathe", tuple(map(tuple, np.round(profile, 5))), seg)
    if key in _soup_cache:
        return _soup_cache[key]
    v, rings = [], []
    for r, z in profile:
        if r < 1e-6:
            rings.append([len(v)])
            v.append((0, 0, z))
        else:
            rings.append(list(range(len(v), len(v) + seg)))
            v += [(r * math.cos(TAU * k / seg), r * math.sin(TAU * k / seg), z) for k in range(seg)]
    f = []
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg):
            k2 = (k + 1) % seg
            if len(a) == 1 and len(b) > 1:
                f.append((a[0], b[k2], b[k]))
            elif len(b) == 1 and len(a) > 1:
                f.append((a[k], a[k2], b[0]))
            elif len(a) > 1:
                f.append((a[k], a[k2], b[k2], b[k]))
    s = Soup(v, [i for q in f for i in q], [len(q) for q in f])
    _soup_cache[key] = s
    return s


def s_cyl(r, h, seg=28, b=None, r2=None):
    """Bevelled cylinder standing on z=0. ``r2`` makes it a cone section."""
    b = min(r, h) * 0.12 if b is None else b
    r2 = r if r2 is None else r2
    arc = [0, math.pi / 4, math.pi / 2]
    pr = [(0, 0)] + [(r - b + b * math.sin(a), b - b * math.cos(a)) for a in arc]
    pr += [(r2 - b + b * math.cos(a), h - b + b * math.sin(a)) for a in arc] + [(0, h)]
    return s_lathe(pr, seg)


def s_sphere(r=1.0, seg=24, rings=14, sx=1, sy=1, sz=1):
    pr = [(max(0.0, r * math.sin(math.pi * i / rings)), -r * math.cos(math.pi * i / rings)) for i in range(rings + 1)]
    pr[0], pr[-1] = (0, -r), (0, r)
    s = s_lathe(pr, seg)
    return s if (sx, sy, sz) == (1, 1, 1) else s.moved(Matrix.Diagonal((sx, sy, sz, 1)))


def s_box(x, y, z, b=0.018, seg=2, taper=(1, 1)):
    """Rounded box centred on XY, standing on z=0. ``taper`` scales the top face."""
    key = ("box", round(x, 4), round(y, 4), round(z, 4), round(b, 4), seg, taper)
    if key in _soup_cache:
        return _soup_cache[key]
    b = min(b, x * 0.49, y * 0.49, z * 0.49)
    # superellipsoid-free construction: 8 corner octants of a sphere pushed to the box corners
    n = seg + 1
    ang = [math.pi / 2 * i / seg for i in range(n)]
    lat = [-math.pi / 2 + a for a in ang] + [a for a in ang]      # bottom cap then top cap
    zc = [b] * n + [z - b] * n
    lon = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        lon += [(q * math.pi / 2 + a, sx, sy) for a in ang]
    v, m = [], len(lon)
    for la, z0 in zip(lat, zc):
        kx, ky = taper if z0 > b else (1, 1)
        for lo, sx, sy in lon:
            cx, cy = (x / 2 - b) * sx * kx, (y / 2 - b) * sy * ky
            v.append((cx + b * math.cos(la) * math.cos(lo), cy + b * math.cos(la) * math.sin(lo), z0 + b * math.sin(la)))
    f = _grid_faces(len(lat), m)
    f.append(tuple(range(m - 1, -1, -1)))
    f.append(tuple((len(lat) - 1) * m + k for k in range(m)))
    s = Soup(v, [i for q in f for i in q], [len(q) for q in f])
    _soup_cache[key] = s
    return s


def s_wedge(x, y, z, b=0.0):
    """Slope brick: full height at -Y, zero height at +Y."""
    hx, hy, lip = x / 2, y / 2, min(0.05, z * 0.25)
    v = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0), (-hx, -hy, z), (hx, -hy, z), (hx, hy, lip), (-hx, hy, lip)]
    f = [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
    return Soup(v, [i for q in f for i in q], [4] * 6)


def s_stud(r=P * 0.3, h=P * 0.19, seg=18):
    b = 0.014
    return s_lathe([(r, 0), (r, h - b), (r - b * 0.3, h - b * 0.3), (r - b, h), (0, h)], seg)


def s_studs(nx, ny, pitch=P, seg=14, r=P * 0.3, h=P * 0.19):
    key = ("studs", nx, ny, round(pitch, 4), seg, round(r, 4), round(h, 4))
    if key in _soup_cache:
        return _soup_cache[key]
    st = s_stud(r, h, seg)
    xs = (np.arange(nx) - (nx - 1) / 2) * pitch
    ys = (np.arange(ny) - (ny - 1) / 2) * pitch
    off = np.array([(a, b, 0) for a in xs for b in ys], np.float32)
    n, k = len(off), len(st.v)
    v = (st.v[None] + off[:, None]).reshape(-1, 3)
    li = (st.li[None] + (np.arange(n) * k)[:, None]).ravel()
    s = Soup(v, li, np.tile(st.lt, n))
    _soup_cache[key] = s
    return s


def s_tube(pts, radii, seg=14, caps=True):
    """Round tube through 3D points (parallel transport frame)."""
    pts = [Vector(p) for p in pts]
    radii = [radii] * len(pts) if isinstance(radii, (int, float)) else list(radii)
    v, nrm = [], None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if nrm is None:
            nrm = t.orthogonal().normalized()
        else:
            nrm = (nrm - t * nrm.dot(t)).normalized()
        bi = t.cross(nrm)
        for k in range(seg):
            a = TAU * k / seg
            v.append(p + (nrm * math.cos(a) + bi * math.sin(a)) * radii[i])
    f = _grid_faces(len(pts), seg)
    if caps:
        f += [tuple(range(seg - 1, -1, -1)), tuple((len(pts) - 1) * seg + k for k in range(seg))]
    return Soup(v, [i for q in f for i in q], [len(q) for q in f])


def s_torus(R, r, seg=32, rs=10, arc=TAU):
    full = abs(arc - TAU) < 1e-4
    n = seg if full else seg + 1
    v = []
    for i in range(n):
        a = arc * i / seg
        for k in range(rs):
            b = TAU * k / rs
            v.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    f = _grid_faces(n, rs, wrap_u=full)
    f = [q[::-1] for q in f]
    if not full:
        f += [tuple(range(rs)), tuple((n - 1) * rs + k for k in range(rs - 1, -1, -1))]
    return Soup(v, [i for q in f for i in q], [len(q) for q in f])


def s_poly(points, h, b=0.0):
    """Extrude a 2D outline (CCW) from z=0 to z=h."""
    n = len(points)
    v = [(x, y, 0) for x, y in points] + [(x, y, h) for x, y in points]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    f += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return Soup(v, [i for q in f for i in q], [len(q) for q in f])


def s_card(w, h):
    """Upright card in the XZ plane facing -Y, full 0..1 UV, centred on X, standing on z=0."""
    v = [(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)]
    return Soup(v, [0, 1, 2, 3], [4], [(0, 0), (1, 0), (1, 1), (0, 1)])


# ------------------------------------------------------------------ lofts
def _hermite(xs, ys, q, monotone):
    """Cubic Hermite through (xs, ys); monotone slopes never overshoot radii."""
    xs, ys, q = np.asarray(xs, float), np.asarray(ys, float), np.asarray(q, float)
    h, d = np.diff(xs), None
    d = np.diff(ys, axis=0) / h[:, None]
    m = np.zeros_like(ys)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        a, b = d[i - 1], d[i]
        avg = (a * h[i] + b * h[i - 1]) / (h[i] + h[i - 1])
        if monotone:
            hm = np.where(a * b > 0, 2 * a * b / np.where(np.abs(a + b) < 1e-12, 1, a + b), 0)
            m[i] = hm
        else:
            m[i] = avg
    i = np.clip(np.searchsorted(xs, q, side="right") - 1, 0, len(xs) - 2)
    t = ((q - xs[i]) / h[i])[:, None]
    hh = h[i][:, None]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * hh * m[i]
            + (-2 * t ** 3 + 3 * t ** 2) * ys[i + 1] + (t ** 3 - t ** 2) * hh * m[i + 1])


def loft(ctrl, rings=48, seg=28, e=2.25, cap=True):
    """Sagittal-plane loft.

    ctrl rows: (y, z, half_width, half_up, half_down). Returns (Soup with UV, s per vertex, centre per ring).
    UV: u along the spine 0..1, v from the belly line (0) to the back line (1 = image top), mirrored.
    """
    c = np.asarray(ctrl, float)
    seglen = np.hypot(np.diff(c[:, 0]), np.diff(c[:, 1]))
    s0 = np.concatenate(([0], np.cumsum(np.maximum(seglen, 1e-5))))
    s0 /= s0[-1]
    q = np.linspace(0, 1, rings)
    cen = _hermite(s0, c[:, :2], q, False)
    rad = np.maximum(_hermite(s0, c[:, 2:5], q, True), 1e-4)
    tan = np.gradient(cen, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    up = np.stack([-tan[:, 1], tan[:, 0]], 1)                    # (y, z) of S x T with S = +X
    th = TAU * np.arange(seg) / seg
    sn, cs = np.sin(th), np.cos(th)
    px = np.sign(sn) * np.abs(sn) ** (2 / e)
    pu = np.sign(cs) * np.abs(cs) ** (2 / e)
    v = np.zeros((rings, seg, 3))
    v[:, :, 0] = rad[:, :1] * px[None]
    ru = np.where(cs[None] >= 0, rad[:, 1:2], rad[:, 2:3]) * pu[None]
    v[:, :, 1] = cen[:, :1] + up[:, :1] * ru
    v[:, :, 2] = cen[:, 1:2] + up[:, 1:2] * ru
    verts = v.reshape(-1, 3)
    vv = np.abs(th / math.pi - 1)                                # 1 at back (image top), 0 at belly
    uvv = np.stack([np.repeat(q, seg), np.tile(vv, rings)], 1)
    f = _grid_faces(rings, seg)
    s_vert = np.repeat(q, seg)
    if cap:
        verts = np.vstack([verts, [[0, *cen[0]]], [[0, *cen[-1]]]])
        uvv = np.vstack([uvv, [[0, 0.5]], [[1, 0.5]]])
        s_vert = np.concatenate([s_vert, [0, 1]])
        a, b = rings * seg, rings * seg + 1
        f += [(a, (k + 1) % seg, k) for k in range(seg)]
        f += [(b, (rings - 1) * seg + k, (rings - 1) * seg + (k + 1) % seg) for k in range(seg)]
    li = np.array([i for face in f for i in face])
    return Soup(verts, li, [len(face) for face in f], uvv[li]), s_vert, np.column_stack([np.zeros(rings), cen])


def spine_s(ctrl, idx):
    """Arc fraction of control row ``idx`` (to place joints on the loft)."""
    c = np.asarray(ctrl, float)
    s0 = np.concatenate(([0], np.cumsum(np.hypot(np.diff(c[:, 0]), np.diff(c[:, 1])))))
    return s0[idx] / s0[-1]


# ------------------------------------------------------------------ builder
class Builder:
    """Collects parts with materials, then bakes them into one mesh object."""

    def __init__(self, name):
        self.name, self.parts, self.mats = name, [], []

    def add(self, soup, mat, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), m=None):
        if m is None:
            sc = (scale,) * 3 if isinstance(scale, (int, float)) else scale
            m = Matrix.Translation(loc) @ _euler(rot) @ Matrix.Diagonal((*sc, 1))
        if mat not in self.mats:
            self.mats.append(mat)
        self.parts.append((soup.moved(m), self.mats.index(mat)))
        return self

    def box(self, mat, loc, size, rot=(0, 0, 0), b=0.018, seg=2, taper=(1, 1)):
        return self.add(s_box(*size, b=b, seg=seg, taper=taper), mat, loc, rot)

    def cyl(self, mat, loc, r, h, rot=(0, 0, 0), seg=24, b=None, r2=None):
        return self.add(s_cyl(r, h, seg, b, r2), mat, loc, rot)

    def sph(self, mat, loc, r, scale=(1, 1, 1), rot=(0, 0, 0), seg=20):
        return self.add(s_sphere(1, seg, max(8, seg * 2 // 3)), mat, loc, rot, tuple(r * k for k in scale))

    def brick(self, mat, loc, nx, ny, h=3, rot=0.0, studs=True):
        """nx x ny stud brick, ``h`` in plates, standing on loc."""
        m = Matrix.Translation(loc) @ _euler((0, 0, rot))
        self.add(s_box(nx * P - 0.008, ny * P - 0.008, h * PH - 0.004, b=0.012, seg=1), mat, m=m)
        if studs:
            self.add(s_studs(nx, ny), mat, m=m @ Matrix.Translation((0, 0, h * PH - 0.004)))
        return self

    def mesh(self, smooth=True):
        if not self.parts:
            return bpy.data.meshes.new(self.name)
        s = soup_join([p for p, _ in self.parts])
        idx = np.concatenate([np.full(len(p.lt), i, np.int32) for p, i in self.parts])
        return soup_mesh(self.name, s, self.mats, idx, smooth)

    def done(self, coll=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True):
        return obj(self.name, self.mesh(smooth), None, loc, rot, coll=coll)


def _euler(r):
    from mathutils import Euler
    return Euler(r, "XYZ").to_matrix().to_4x4()


def aim_matrix(loc, direction, up=(0, 0, 1)):
    """Matrix whose +Z axis points along ``direction``."""
    return Matrix.Translation(loc) @ Vector(direction).to_track_quat("Z", "Y").to_matrix().to_4x4()


def molded(name, soups, voxel=0.012, smooth=4, factor=0.6, decimate=None):
    """Fuse overlapping parts into one smooth injection-molded looking mesh (voxel remesh)."""
    tmp = soup_mesh("_tmp", soup_join([Soup(s.v, s.li, s.lt) for s in soups]), weighted=False)
    o = bpy.data.objects.new("_tmp", tmp)
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new("r", "REMESH")
    r.mode, r.voxel_size, r.adaptivity = "VOXEL", voxel, 0.0
    if smooth:
        sm = o.modifiers.new("s", "SMOOTH")
        sm.factor, sm.iterations = factor, smooth
    if decimate:
        d = o.modifiers.new("d", "DECIMATE")
        d.ratio = decimate
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    me.name = name
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.materials.clear()
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(tmp)
    return me


def side_uv(me, y0, y1, z0, z1):
    """Planar side projection UV (u forward, v up), mirrored on both flanks."""
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    uv = np.stack([(co[:, 1] - y0) / (y1 - y0), (co[:, 2] - z0) / (z1 - z0)], 1)[li]
    (me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UV")).data.foreach_set("uv", uv.astype(np.float32).ravel())
    return me


# ------------------------------------------------------------------ rig
class Rig:
    """Armature whose bones all rest along +Y with zero roll, so local axes == world axes."""

    def __init__(self, name, joints, coll):
        """joints: ordered dict name -> (parent or None, (x, y, z))."""
        self.name, self.joints, self.coll = name, joints, coll
        arm = bpy.data.armatures.new(name)
        self.ob = bpy.data.objects.new(name, arm)
        coll.objects.link(self.ob)
        bpy.context.view_layer.objects.active = self.ob
        bpy.ops.object.mode_set(mode="EDIT")
        for jn, (par, pos) in joints.items():
            b = arm.edit_bones.new(jn)
            b.head, b.tail, b.roll = pos, (pos[0], pos[1] + 0.1, pos[2]), 0
            b.use_connect = False
            if par:
                b.parent = arm.edit_bones[par]
        bpy.ops.object.mode_set(mode="OBJECT")
        for pb in self.ob.pose.bones:
            pb.rotation_mode = "XYZ"
        self.ob.hide_render = False
        self.ob.display_type = "WIRE"
        self.parts = []

    def attach(self, o, joint):
        """Parent ``o`` (already placed in rest space) rigidly to a bone."""
        pos = Vector(self.joints[joint][1])
        rest = Matrix.Translation(pos + Vector((0, 0.1, 0)))      # bone parenting works from the tail
        o.parent, o.parent_type, o.parent_bone = self.ob, "BONE", joint
        o.matrix_parent_inverse = rest.inverted()
        self.parts.append(o)
        return o

    def part(self, name, mesh, mat, joint, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
        """loc is relative to the joint."""
        pos = self.joints[joint][1]
        o = obj(f"{self.name}.{name}", mesh, mat, tuple(a + b for a, b in zip(pos, loc)), rot, scale, self.coll)
        return self.attach(o, joint)

    def skin(self, o, weights):
        """weights: dict joint -> per-vertex array."""
        for jn, w in weights.items():
            vg = o.vertex_groups.new(name=jn)
            for lvl in np.unique(np.round(w, 3)):
                if lvl > 0.001:
                    vg.add(np.nonzero(np.round(w, 3) == lvl)[0].tolist(), float(lvl), "REPLACE")
        o.parent = self.ob
        md = o.modifiers.new("rig", "ARMATURE")
        md.object = self.ob
        self.parts.append(o)
        return o


def chain_weights(s, names, bounds, width=0.46):
    """Smooth weights along a loft: names[i] rules between bounds[i-1] and bounds[i] (ascending s)."""
    w = np.zeros((len(names), len(s)))
    ext = [0.0, *bounds, 1.0]
    for i in range(len(names)):
        lo = hi = np.ones(len(s))
        if i > 0:
            bw = max(0.004, width * min(ext[i] - ext[i - 1], ext[i + 1] - ext[i]))
            lo = _ss(ext[i] - bw, ext[i] + bw, s)
        if i < len(names) - 1:
            bw = max(0.004, width * min(ext[i + 1] - ext[i], ext[i + 2] - ext[i + 1]))
            hi = 1 - _ss(ext[i + 1] - bw, ext[i + 1] + bw, s)
        w[i] = np.minimum(lo, hi)
    w /= np.maximum(w.sum(0), 1e-6)
    return dict(zip(names, w))


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ fcurves (legacy and layered actions)
def _fcurves(idb):
    ad = idb.animation_data or idb.animation_data_create()
    act = ad.action
    if act is None:
        act = bpy.data.actions.new(f"{idb.name}.act")
        ad.action = act
    if hasattr(act, "fcurves"):
        return act.fcurves
    if ad.action_slot is None:
        ad.action_slot = act.slots[0] if act.slots else act.slots.new(id_type=idb.id_type, name=idb.name)
    layer = act.layers[0] if act.layers else act.layers.new("L")
    strip = layer.strips[0] if layer.strips else layer.strips.new(type="KEYFRAME")
    return strip.channelbag(ad.action_slot, ensure=True).fcurves


_INTERP = {"CONSTANT": 0, "LINEAR": 1, "BEZIER": 2}


def bake(idb, path, index, frames, values, cuts=None, interp="LINEAR"):
    """Write one fcurve in bulk. ``cuts``: frames whose key holds (no blur across a hard cut)."""
    fcs = _fcurves(idb)
    fc = fcs.find(path, index=index)
    if fc is None:
        fc = fcs.new(path, index=index)
    frames = np.asarray(frames, np.float32)
    values = np.asarray(values, np.float32)
    n0 = len(fc.keyframe_points)
    fc.keyframe_points.add(len(frames))
    co = np.empty((n0 + len(frames)) * 2, np.float32)
    fc.keyframe_points.foreach_get("co", co)
    co[n0 * 2:] = np.stack([frames, values], 1).ravel()
    fc.keyframe_points.foreach_set("co", co)
    ip = np.full(n0 + len(frames), _INTERP[interp], np.int32)
    if n0:
        old = np.empty(n0 + len(frames), np.int32)
        fc.keyframe_points.foreach_get("interpolation", old)
        ip[:n0] = old[:n0]
    if cuts is not None:
        ip[n0:][np.isin(frames.astype(int), np.asarray(list(cuts), int))] = _INTERP["CONSTANT"]
    fc.keyframe_points.foreach_set("interpolation", ip)
    fc.update()
    return fc
