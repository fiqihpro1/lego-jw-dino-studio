"""V14 set dressing kit: brick trees, ferns, rocks, mountains, fences, vehicles, lab gear, museum pieces."""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

from . import bl_mats as M
from .bl_core import (BH, P, PH, Builder, Soup, aim_matrix, loft, molded, obj, s_box, s_card, s_cyl, s_lathe, s_poly, s_sphere, s_stud, s_studs,
                      s_torus, s_tube, s_wedge, soup_join, soup_mesh, _mesh_cache)

T = Matrix.Translation
RX = lambda a: Matrix.Rotation(a, 4, "X")
RY = lambda a: Matrix.Rotation(a, 4, "Y")
RZ = lambda a: Matrix.Rotation(a, 4, "Z")
SC = lambda x, y=None, z=None: Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1))


def memo(key, fn):
    m = _mesh_cache.get(key)
    if m is None:
        m = _mesh_cache[key] = fn()
    return m


# ------------------------------------------------------------------ plants
def s_leafplate(r=.34, lobes=6, h=.045, seed=0):
    """Irregular lobed foliage plate with studs."""
    rng = np.random.default_rng(seed)
    n = lobes * 4
    pts = []
    for i in range(n):
        a = math.tau * i / n
        q = .66 + .34 * (.5 + .5 * math.cos(lobes * a)) ** .8 + rng.uniform(-.05, .05)
        pts.append((r * q * math.cos(a), r * q * math.sin(a) * .86))
    st = s_stud(seg=10)
    return soup_join([s_poly(pts, h)] + [st.moved(T((math.cos(a) * r * .40, math.sin(a) * r * .36, h))) for a in (0.3, 2.4, 4.5)])


def tree_mesh(seed):
    """Two-material broadleaf brick tree: trunk bark and foliage plates."""
    def make():
        rng = np.random.default_rng(seed)
        bark, leaf = M.plastic("#6A4327", .45, .1), M.foliage("#2F8A34", "#6DB83A")
        b = Builder(f"tree{seed}")
        h, bend = rng.uniform(1.5, 2.1), rng.uniform(-.12, .12)
        z = 0.0
        for i in range(6):
            r = .24 - .022 * i
            b.add(s_cyl(r, h / 6 + .01, 12, .02), bark, (bend * (z / h) ** 2 * 2, 0, z))
            z += h / 6
        for k in range(4):
            a = k * 1.7 + seed
            b.add(s_tube([(0, 0, h * .72), (.35 * math.cos(a), .35 * math.sin(a), h * .95), (.75 * math.cos(a), .75 * math.sin(a), h * 1.2)], [.10, .075, .05], 8), bark)
        plates = [s_leafplate(seed=i) for i in range(4)]
        clusters = [((0, 0, h + .95), (.95, .95, .80))] + [((.85 * math.cos(a), .85 * math.sin(a), h + .42 + .22 * math.sin(a * 2 + seed)), (.72, .72, .56)) for a in np.linspace(0, math.tau, 6)[:-1]]
        for c, rad in clusters:
            for i in range(19):
                zf = 1 - 2 * (i + .5) / 19
                a = i * 2.39996 + seed
                q = math.sqrt(1 - zf * zf)
                nrm = Vector((q * math.cos(a), q * math.sin(a), zf))
                if nrm.z < -.72:
                    continue
                pos = Vector(c) + Vector((nrm.x * rad[0], nrm.y * rad[1], nrm.z * rad[2]))
                d = (nrm + Vector((0, 0, .75)) + Vector(rng.uniform(-.25, .25, 3))).normalized()
                b.add(plates[i % 4], leaf, m=aim_matrix(pos, d) @ RZ(rng.uniform(0, 6)) @ SC(rng.uniform(.85, 1.25)))
        return b.mesh()
    return memo(("tree", seed), make)


def s_frond(L=1.0, W=.34, n=9, droop=.5, th=.018):
    """Serrated palm or fern leaf along +Y, rising then drooping."""
    soups = []
    f = lambda t: (0, L * t, L * (.34 * math.sin(t * 1.9) - droop * t ** 2.4))
    soups.append(s_tube([f(t) for t in np.linspace(0, 1, 8)], [.030 * (1 - .8 * t) for t in np.linspace(0, 1, 8)], 6))
    for i in range(n):
        t = .14 + .82 * i / (n - 1)
        p0, p1 = Vector(f(t)), Vector(f(min(1.02, t + .05)))
        slope = math.atan2(p1.z - p0.z, p1.y - p0.y)
        w = W * math.sin(math.pi * (.16 + .80 * t)) ** .8
        for s in (-1, 1):
            pts = [(0, -.045), (w * .55, .03), (w, .13), (w * .52, .105), (0, .055)]
            if s < 0:
                pts = [(-x, y) for x, y in pts][::-1]
            soups.append(s_poly(pts, th).moved(T(p0) @ RX(slope) @ RY(s * .30)))
    return soup_join(soups)


def fern_mesh(seed, n=9, L=.85, wide=.30):
    def make():
        rng = np.random.default_rng(seed)
        fr = [s_frond(1, wide / .85, 8, .62), s_frond(1, wide / .85, 8, .42)]
        out = []
        for i in range(n):
            k = rng.uniform(.75, 1.15) * L
            out.append(fr[i % 2].moved(RZ(math.tau * i / n + rng.uniform(-.2, .2)) @ RX(rng.uniform(.05, .55)) @ SC(k)))
        return soup_mesh(f"fern{seed}", soup_join(out))
    return memo(("fern", seed, n, L, wide), make)


def palm_mesh(seed, h=3.6):
    def make():
        rng = np.random.default_rng(seed)
        bark, leaf, nut = M.plastic("#8C6A42", .5, .05), M.foliage("#2C8C3E", "#57B23B"), M.plastic("#5A3A20", .4, .2)
        b = Builder(f"palm{seed}")
        lean, n = rng.uniform(.25, .75), 13
        for i in range(n):
            t, t2 = i / n, (i + 1) / n
            p, q = Vector((lean * t ** 2, 0, h * t)), Vector((lean * t2 ** 2, 0, h * t2))
            r = .19 - .07 * t
            b.add(s_lathe([(0, 0), (r * .82, 0), (r * 1.10, (q - p).length * .92), (r * .9, (q - p).length), (0, (q - p).length)], 14), bark, m=aim_matrix(p, q - p))
        top = (lean, 0, h)
        fr = s_frond(1, .26, 14, .78, .02)
        for i in range(11):
            k = rng.uniform(1.5, 1.95)
            b.add(fr, leaf, m=T(top) @ RZ(math.tau * i / 11 + rng.uniform(-.15, .15)) @ RX(rng.uniform(.0, .55)) @ SC(k))
        for a in (0.4, 2.3, 4.4):
            b.add(s_sphere(.11, 14, 9), nut, (lean + .14 * math.cos(a), .14 * math.sin(a), h - .12))
        return b.mesh()
    return memo(("palm", seed, h), make)


def tuft_mesh(seed, tall=.26):
    def make():
        rng = np.random.default_rng(seed)
        out = []
        for i in range(7):
            a, k = rng.uniform(0, 6.28), rng.uniform(.6, 1.1) * tall
            out.append(s_poly([(-.022, 0), (.022, 0), (.012, k * .7), (0, k)], .010).moved(RZ(a) @ T((0, .03, 0)) @ RX(math.pi / 2 - rng.uniform(.1, .55))))
        return soup_mesh(f"tuft{seed}", soup_join(out), weighted=False)
    return memo(("tuft", seed, tall), make)


def flower_mesh(col):
    def make():
        b = Builder("flower")
        b.add(s_tube([(0, 0, 0), (.01, 0, .12), (0, .01, .22)], .012, 6), M.plastic("#3C8C34", .4))
        for i in range(5):
            b.add(s_sphere(.040, 10, 6, 1, 1, .35), M.plastic(col, .3), (.048 * math.cos(i * 1.2566), .048 * math.sin(i * 1.2566), .225))
        b.add(s_sphere(.028, 10, 6), M.plastic("#F7C531", .3), (0, 0, .238))
        return b.mesh()
    return memo(("flower", col), make)


# ------------------------------------------------------------------ rocks and far landscape
def rock_mesh(seed):
    """Stepped brick rock pile in mixed greys."""
    def make():
        rng = np.random.default_rng(seed)
        cols = [M.plastic(c, .42, .12) for c in ("#8C8F8C", "#76797A", "#A2A39B", "#6B6E74")]
        b = Builder(f"rock{seed}")
        n = rng.integers(5, 8)
        for i in range(n):
            lvl = 0 if i < 3 else (1 if i < n - 1 else 2)
            nx, ny, h = int(rng.integers(2, 5)) - min(1, lvl), int(rng.integers(2, 4)) - min(1, lvl), int(rng.integers(2, 5))
            nx, ny = max(1, nx), max(1, ny)
            x, y = rng.uniform(-.55, .55) * (1 - .35 * lvl), rng.uniform(-.45, .45) * (1 - .35 * lvl)
            ang = rng.choice([0, .2, -.25, 1.57])
            z = lvl * .30
            if rng.random() < .45:
                b.add(s_wedge(nx * P, ny * P * 1.2, h * PH), cols[i % 4], m=T((x, y, z)) @ RZ(ang + rng.choice([0, math.pi, math.pi / 2])))
            else:
                b.brick(cols[i % 4], (x, y, z), nx, ny, h, ang)
        return b.mesh()
    return memo(("rock", seed), make)


def boulder_mesh(seed):
    """Faceted slope-brick boulder."""
    def make():
        import bmesh
        rng = np.random.default_rng(seed)
        bm = bmesh.new()
        for _ in range(26):
            v = rng.normal(size=3)
            v /= np.linalg.norm(v)
            bm.verts.new((v[0] * rng.uniform(.75, 1.05), v[1] * rng.uniform(.65, .95), max(-.25, v[2] * rng.uniform(.55, .80))))
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.dissolve_limit(bm, angle_limit=.24, verts=bm.verts, edges=bm.edges)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=.028, segments=2, affect="EDGES", profile=.5)
        me = bpy.data.meshes.new(f"boulder{seed}")
        bm.to_mesh(me)
        bm.free()
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
        li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
        lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt)
        s = Soup(co.reshape(-1, 3), li, lt)
        bpy.data.meshes.remove(me)
        return soup_mesh(f"boulder{seed}", s)
    return memo(("boulder", seed), make)


def blobtree_mesh(seed):
    """Light tree for hillsides seen from far away."""
    def make():
        rng = np.random.default_rng(seed)
        out = []
        for i in range(6):
            a = i * 1.1 + seed
            r = rng.uniform(.5, .8)
            out.append(s_sphere(r, 9, 6, 1, 1, .8).moved(T((.55 * math.cos(a), .55 * math.sin(a), 1.2 + .45 * rng.random() + (.5 if i == 0 else 0)))))
        return soup_mesh(f"blob{seed}", soup_join(out))
    return memo(("blob", seed), make)


def mountains(coll, r0=48, r1=150, height=34, seed=3, gap=None, col=("#3E7A3A", "#5D9440", "#8E8468")):
    """Ring of forested peaks around the set. ``gap``: (angle, width) left lower, for a view or the sea."""
    na, nr = 300, 30
    v = np.zeros((nr, na, 3), np.float32)
    for i in range(nr):
        t = i / (nr - 1)
        r = r0 + (r1 - r0) * t ** 1.3
        for j in range(na):
            a = math.tau * j / na
            p = Vector((math.cos(a) * 2.6, math.sin(a) * 2.6, seed * 3.1))
            ridge = 1 - abs(noise.noise(p * 1.15)) * 2.1
            big = .5 + .5 * noise.noise(p * .55 + Vector((5, 1, 0)))
            det = noise.fractal(Vector((math.cos(a) * r * .09, math.sin(a) * r * .09, seed)), .9, 2.1, 4)
            env = math.sin(min(1, t * 1.25) * math.pi * .5) ** 1.5
            h = height * env * max(.06, .28 * big + .72 * max(0, ridge) ** 1.5 * big) + det * 2.0 * min(1, t * 4)
            if gap:
                d = abs((a - gap[0] + math.pi) % math.tau - math.pi)
                h *= min(1, max(.05, (d - gap[1] * .5) / (gap[1] * .5)))
            v[i, j] = (math.cos(a) * r, math.sin(a) * r, h - .6)
    f = [(i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j) for i in range(nr - 1) for j in range(na)]
    s = Soup(v.reshape(-1, 3), [k for q in f for k in q], [4] * len(f))
    n = M.N("mountain")
    ge = n.new("ShaderNodeNewGeometry")
    nz = n.new("ShaderNodeSeparateXYZ", i0=ge.outputs["Normal"]).outputs[2]
    big = n.new("ShaderNodeTexNoise", Vector=ge.outputs["Position"], Scale=.12, Detail=4.0).outputs[0]
    vo = n.new("ShaderNodeTexVoronoi", Vector=ge.outputs["Position"], Scale=.75)
    c = n.mix(n.smooth(big, .4, .62), M.lin(col[0]), M.lin(col[1]))
    c = n.mix(n.math("MULTIPLY", n.smooth(vo.outputs[0], .15, .8), .55), c, (.008, .03, .01, 1))
    steep = n.math("ADD", n.math("ABSOLUTE", nz), n.math("MULTIPLY", n.math("SUBTRACT", big, .5), .5))
    c = n.mix(n.math("SUBTRACT", 1.0, n.smooth(steep, .58, .72)), c, M.lin(col[2]))
    n.bsdf(c, .75, 0, n.bump(vo.outputs[0], -.9, .8))
    return obj("mountains", soup_mesh("mountains", s, [n.mat]), coll=coll)


def terrain(coll, mat, size=60, n=110, flat=11.0, amp=1.2, seed=1, fn=None):
    """Ground that is flat in the acting area and rolls further out."""
    xs = np.linspace(-size, size, n)
    v = np.zeros((n, n, 3), np.float32)
    for i, y in enumerate(xs):
        for j, x in enumerate(xs):
            d = math.hypot(x, y)
            k = min(1.0, max(0.0, (d - flat) / 14.0))
            h = noise.fractal(Vector((x * .055, y * .055, seed)), 1.0, 2.0, 3) * amp * 1.6
            v[i, j] = (x, y, (fn(x, y, h) if fn else h * k))
    f = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    return obj("terrain", soup_mesh("terrain", Soup(v.reshape(-1, 3), [k for q in f for k in q], [4] * len(f)), [mat]), coll=coll)


def scatter(coll, meshes, mat, n, area, seed=0, avoid=None, scale=(.8, 1.2), z=0.0, zfn=None, tilt=.0):
    """Random instances. area = (x0, x1, y0, y1); avoid(x, y) -> True to reject."""
    rng = np.random.default_rng(seed)
    out, tries = [], 0
    while len(out) < n and tries < n * 30:
        tries += 1
        x, y = rng.uniform(area[0], area[1]), rng.uniform(area[2], area[3])
        if avoid and avoid(x, y):
            continue
        me = meshes[int(rng.integers(len(meshes)))]
        k = rng.uniform(*scale)
        o = obj("sc", me, mat, (x, y, zfn(x, y) if zfn else z), (rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt), rng.uniform(0, math.tau)), k, coll)
        out.append(o)
    return out


def stud_plates(coll, n, area, seed=0, cols=("#58A13B", "#6DB545", "#C9B27A"), avoid=None):
    """Loose studded plates on the ground, the brick-toy signature."""
    rng = np.random.default_rng(seed)
    b = Builder("plates")
    ms = [M.plastic(c, .38, .2) for c in cols]
    k = t = 0
    while k < n and t < n * 30:
        t += 1
        nx, ny = int(rng.integers(2, 7)), int(rng.integers(2, 6))
        x, y = round(rng.uniform(area[0], area[1]) / P) * P, round(rng.uniform(area[2], area[3]) / P) * P
        if avoid and avoid(x, y):
            continue
        b.brick(ms[int(rng.integers(len(ms)))], (x, y, -.088 + .02 * (k % 3)), nx, ny, 1, 0)
        k += 1
    return b.done(coll)


# ------------------------------------------------------------------ text, boards, screens
def board(coll, path, w, h, loc, rotz=0.0, glow=0.0, frame="#2A2E36", depth=.10, tilt=0.0, legs=0.0):
    """Framed sign or monitor facing -Y before rotation. loc = bottom centre."""
    b = Builder("frame")
    fm = M.plastic(frame, .35, .2)
    b.box(fm, (0, depth / 2 + .012, -.05), (w + .12, depth, h + .10), b=.025)
    if legs:
        for s in (-1, 1):
            b.box(fm, (s * w * .36, depth / 2 + .02, -legs), (.12, .12, legs), b=.02)
    mt = T(loc) @ RZ(rotz) @ RX(tilt)
    o = b.done(coll)
    o.matrix_world = mt
    mat = M.screen(path, glow) if glow else M.printed(path, "#FFFFFF", .32, .2, clip=False)
    c = obj("face", soup_mesh("card", s_card(w, h), [mat], weighted=False), coll=coll)
    c.matrix_world = mt
    return o, c


# ------------------------------------------------------------------ paddock, park and road
def paddock_wall(coll, p0, p1, h=3.6, mat=None, top=True):
    """Armoured wall segment with ribs and a walkway rim."""
    p0, p1 = Vector((*p0, 0)), Vector((*p1, 0))
    L = (p1 - p0).length
    b = Builder("wall")
    body = mat or M.panel("#7F8B93", .5, (1.92, 1.28))
    steel, dark, yel = M.plastic("#55616B", .4, .15), M.plastic("#333B43", .4, .15), M.plastic("#F2B632", .35, .2)
    b.box(body, (L / 2, 0, 0), (L, .42, h), b=.03, seg=1)
    n = max(1, int(L / 2.2))
    for i in range(n + 1):
        x = L * i / n
        b.box(steel, (x, -.05, 0), (.34, .70, h + .16), b=.04)
        b.box(dark, (x, -.05, h * .30), (.42, .78, .16), b=.03)
        b.add(s_stud(), steel, (x - .08, -.05, h + .16)); b.add(s_stud(), steel, (x + .08, -.05, h + .16))
    if top:
        b.box(dark, (L / 2, 0, h), (L, .62, .12), b=.03, seg=1)
        for i in range(int(L / P)):
            b.add(s_stud(seg=10), dark, (P * (i + .5), 0, h + .12))
        for i in range(int(L / .6)):
            b.box(yel if i % 2 else dark, (.3 + i * .6, -.24, h * .62), (.58, .05, .17), b=.008, seg=1)
    o = b.done(coll, p0, (0, 0, math.atan2(p1.y - p0.y, p1.x - p0.x)))
    return o


def bar_gate(coll, loc, w=3.2, h=3.0, rotz=0.0):
    b = Builder("gate")
    st, yl = M.metal("#8D979F", .35), M.plastic("#F2B632", .35, .2)
    for i in range(11):
        b.cyl(st, (-w / 2 + w * i / 10, 0, 0), .055, h, seg=12)
    for z in (.35, h * .5, h - .25):
        b.box(yl, (0, 0, z), (w + .2, .16, .18), b=.02)
    return b.done(coll, loc, (0, 0, rotz))


def lamp_post(coll, loc, h=3.4, col="#2C3138", warm=True, rotz=0.0, power=60):
    b = Builder("lamp")
    m, em = M.plastic(col, .35, .2), M.emit("#FFD890" if warm else "#CFE8FF", 9.0)
    b.cyl(m, (0, 0, 0), .16, .16).cyl(m, (0, 0, .16), .065, h - .1, seg=14)
    b.add(s_tube([(0, 0, h), (0, -.28, h + .22), (0, -.62, h + .22)], .05, 10), m)
    b.cyl(m, (0, -.66, h + .10), .22, .14, r2=.12)
    b.sph(em, (0, -.66, h + .08), .13)
    o = b.done(coll, loc, (0, 0, rotz))
    if power:
        l = bpy.data.lights.new("lamp", "POINT")
        l.energy, l.color, l.shadow_soft_size = power, ((1, .78, .48) if warm else (.75, .88, 1)), .18
        lo = bpy.data.objects.new("lamplight", l)
        coll.objects.link(lo)
        lo.matrix_world = T(loc) @ RZ(rotz) @ T((0, -.66, h - .18))
    return o


def crate_mesh(col="#A9773F", dark="#7B5429"):
    def make():
        b = Builder("crate")
        m, d = M.plastic(col, .5, .08), M.plastic(dark, .5, .08)
        b.box(m, (0, 0, .03), (.84, .84, .84), b=.02, seg=1)
        for s in (-1, 1):
            for z in (.0, .76):
                b.box(d, (0, s * .41, z), (.94, .12, .14), b=.015, seg=1); b.box(d, (s * .41, 0, z), (.12, .94, .14), b=.015, seg=1)
            for q in (-1, 1):
                b.box(d, (s * .41, q * .41, 0), (.13, .13, .90), b=.015, seg=1)
        b.add(s_studs(2, 2), m, (0, 0, .87))
        return b.mesh()
    return memo(("crate", col), make)


def barrel_mesh(col="#2F6FB5"):
    def make():
        b = Builder("barrel")
        b.add(s_lathe([(0, 0), (.30, 0), (.32, .03), (.34, .30), (.36, .33), (.34, .36), (.34, .60), (.36, .63), (.34, .66), (.32, .93), (.30, .96), (0, .96)], 26), M.plastic(col, .35, .25))
        b.add(s_stud(), M.plastic(col), (0, 0, .96))
        return b.mesh()
    return memo(("barrel", col), make)


def wheel(b, loc, r=.40, w=.30, tire=None, rim=None):
    tire, rim = tire or M.plastic("#17181B", .6, 0), rim or M.plastic("#C9CED3", .3, .3)
    m = T(loc) @ RY(math.pi / 2) @ T((0, 0, -w / 2))
    b.add(s_cyl(r, w, 30, .06), tire, m=m)
    for i in range(14):
        b.add(s_box(.09, .07, w * .98, .012, 1), tire, m=m @ RZ(math.tau * i / 14) @ T((r - .005, 0, w * .01)))
    for z in (-.012, w - .03):
        b.add(s_cyl(r * .56, .042, 20), rim, m=m @ T((0, 0, z)))


def jeep(coll, loc, rotz=0.0, col="#E8722C", wreck=False):
    """Open park ranger jeep."""
    b = Builder("jeep")
    c, d, g, l = M.plastic(col, .28, .35), M.plastic("#2B2F36", .4, .1), M.glass("#CFE8F2", .22), M.emit("#FFF0C0", 7.0)
    b.box(d, (0, 0, .42), (1.50, 3.1, .18), b=.04)
    b.box(c, (0, 1.05, .58), (1.44, 1.05, .46), b=.07, seg=3)                # bonnet (front +Y)
    b.box(c, (0, -.62, .58), (1.56, 2.0, .34), b=.05)
    for s in (-1, 1):
        b.box(c, (s * .70, -.62, .90), (.13, 2.0, .26), b=.03)
        for y in (1.0, -1.05):
            b.box(c, (s * .80, y, .78), (.42, 1.02, .12), b=.05)
            wheel(b, (s * .82, y, .42))
        b.add(s_cyl(.15, .06, 22), l, (s * .46, 1.57, .84), (-math.pi / 2, 0, 0))
        b.box(d, (s * .68, .42, .98), (.08, .08, .74), b=.015); b.box(d, (s * .68, -1.52, .98), (.08, .08, .90), b=.015)
        b.box(d, (s * .36, -.30, .88), (.52, .50, .16), b=.05); b.box(d, (s * .36, -.55, .98), (.52, .14, .56), b=.05)
    b.box(d, (0, .42, 1.68), (1.44, .08, .08), b=.015); b.box(d, (0, -1.52, 1.84), (1.44, .08, .08), b=.015)
    b.box(g, (0, .42, 1.05), (1.30, .03, .62), b=.005)
    b.box(d, (0, 1.64, .48), (1.5, .16, .22), b=.04); b.box(d, (0, 1.585, .70), (.56, .05, .26), b=.02)
    b.add(s_torus(.17, .03, 22, 8), d, (-.36, .16, 1.16), (1.1, 0, 0))
    b.add(s_studs(4, 2), c, (0, 1.10, 1.04))
    return b.done(coll, loc, ((.10, .16, rotz) if wreck else (0, 0, rotz)))


def truck(coll, loc, rotz=0.0, col="#2D4F86"):
    """Containment truck with a barred cargo box."""
    b = Builder("truck")
    c, d, w, g = M.plastic(col, .3, .3), M.plastic("#272B32", .4, .1), M.plastic("#8D979F", .4, .1), M.glass("#CFE8F2", .22)
    b.box(d, (0, 0, .55), (2.0, 6.4, .24), b=.04)
    b.box(c, (0, 2.35, .78), (2.1, 1.55, 1.75), b=.12, seg=3); b.box(g, (0, 3.125, 1.60), (1.75, .04, .68), b=.01)
    b.box(w, (0, -.85, .80), (2.2, 4.5, .22), b=.04)
    for s in (-1, 1):
        for i in range(9):
            b.cyl(w, (s * 1.02, -2.95 + i * .53, 1.0), .055, 1.75, seg=10)
        b.box(c, (s * 1.02, -.85, 2.70), (.20, 4.5, .24), b=.04)
        for y in (2.3, -.6, -1.9):
            wheel(b, (s * 1.0, y, .50), .50, .34)
        b.add(s_cyl(.16, .06, 20), M.emit("#FFF0C0", 7.0), (s * .72, 3.12, 1.02), (-math.pi / 2, 0, 0))
    b.box(c, (0, -.85, 2.86), (2.24, 4.5, .16), b=.04)
    for i in range(8):
        b.box(M.plastic("#F2B632" if i % 2 else "#1E2126", .35, .2), (-.91 + i * .26, 3.16, .62), (.26, .05, .20), b=.005, seg=1)
    b.box(M.emit("#FF8A1E", 6.0), (0, 2.5, 2.55), (.5, .18, .14), b=.03)
    return b.done(coll, loc, (0, 0, rotz))


def stall(coll, loc, rotz, sign_path, awn=("#D8392F", "#FFF6E3")):
    """Snack cart with a striped awning."""
    b = Builder("stall")
    wd, dk = M.plastic("#B4793F", .45, .1), M.plastic("#6E4522", .45, .1)
    b.box(wd, (0, 0, .18), (1.9, .86, .84), b=.03); b.box(dk, (0, 0, 1.02), (2.05, .98, .09), b=.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl(dk, (sx * .92, sy * .40, 1.1), .04, 1.15, seg=10)
        wheel(b, (sx * .98, 0, .26), .26, .12)
    for i in range(9):
        b.add(s_wedge(.246, 1.30, .36), M.plastic(awn[i % 2], .35, .2), m=T((-.98 + i * .246, -.05, 2.20)) @ RZ(math.pi))
    b.add(s_lathe([(0, 0), (.20, 0), (.26, .08), (.28, .26), (.26, .27), (.22, .10), (0, .05)], 24), M.metal("#C6CDD3", .22), (-.45, 0, 1.11))
    for i, a in enumerate(np.linspace(0, 6, 7)):
        b.sph(M.plastic("#9C7356", .4, .15), (-.45 + .12 * math.cos(a * 2.1), .12 * math.sin(a * 2.1), 1.31 + .02 * (i % 2)), .075)
    for i in range(3):
        b.add(s_lathe([(0, 0), (.09, 0), (.15, .11), (.14, .115), (.08, .03), (0, .025)], 18), M.plastic("#F4F1E8", .25, .4), (.15 + i * .34, .05, 1.11))
        b.sph(M.plastic("#9C7356", .4, .15), (.15 + i * .34, .05, 1.20), .07)
    o = b.done(coll, loc, (0, 0, rotz))
    f = obj("stallsign", soup_mesh("card", s_card(1.6, .5), [M.printed(sign_path, clip=False)], weighted=False), coll=coll)
    f.matrix_world = T(loc) @ RZ(rotz) @ T((0, -.436, .36))
    return o


def arch_gate(coll, loc, sign_path, rotz=0.0, w=7.4, h=5.2):
    """Park entrance: brick pylons, beam, sign, torches and leaves."""
    b = Builder("arch")
    br, dk, tim = M.brick_wall("#B98B5A", "#A87A4B"), M.plastic("#5B3B22", .45, .1), M.plastic("#7A4E2A", .45, .1)
    for s in (-1, 1):
        x = s * w / 2
        b.box(br, (x, 0, 0), (1.5, 1.3, h * .78), b=.04, taper=(.86, .86)); b.box(dk, (x, 0, h * .78), (1.55, 1.35, .22), b=.05)
        b.add(s_studs(4, 3), dk, (x, 0, h * .78 + .22))
        b.box(dk, (x, 0, 0), (1.8, 1.6, .34), b=.05)
        b.add(s_lathe([(0, 0), (.10, 0), (.24, .26), (.20, .28), (0, .16)], 18), M.plastic("#2B2F36", .35, .2), (x, 0, h * .78 + .30))
        for i, (q, k) in enumerate((((0, 0), 1.0), ((.09, .04), .7), ((-.08, -.05), .75))):
            b.add(s_lathe([(0, 0), (.11 * k, .10 * k), (.09 * k, .26 * k), (.03 * k, .44 * k), (0, .54 * k)], 12), M.emit("#FF9A2E" if i else "#FFD45A", 9.0), (x + q[0], q[1], h * .78 + .52))
    b.box(tim, (0, 0, h * .80), (w - .9, .55, .46), b=.06); b.box(tim, (0, 0, h * .80 + 1.52), (w - 1.6, .45, .34), b=.05)
    o = b.done(coll, loc, (0, 0, rotz))
    for side in (0, math.pi):
        f = obj("archsign", soup_mesh("card", s_card(5.0, 1.56), [M.printed(sign_path, clip=False, glow=.25)], weighted=False), coll=coll)
        f.matrix_world = T(loc) @ RZ(rotz + side) @ T((0, -.30, h * .80 + .30))
    b2 = Builder("archback")
    b2.box(dk, (0, 0, h * .80 + .26), (5.16, .58, 1.64), b=.05)
    b2.done(coll, loc, (0, 0, rotz))
    return o


def fence_line(coll, pts, h=1.0, col="#9A6A3A"):
    b = Builder("fence")
    m = M.plastic(col, .5, .08)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        n, a = max(1, round(L / 1.1)), math.atan2(y1 - y0, x1 - x0)
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            b.cyl(m, (x, y, 0), .075, h, seg=12); b.add(s_stud(), m, (x, y, h))
        for z in (h * .42, h * .80):
            b.add(s_tube([(x0, y0, z), (x1, y1, z)], .045, 10), m)
    return b.done(coll)


# ------------------------------------------------------------------ lab
def console(coll, loc, rotz=0.0, screen=None, lever=True, col="#DDE3E8"):
    """Control desk; returns (object, lever object or None)."""
    b = Builder("console")
    w, d = M.plastic(col, .35, .2), M.plastic("#3A424C", .4, .15)
    b.box(d, (0, 0, 0), (1.9, .8, .10), b=.02); b.box(w, (0, .05, .10), (1.8, .66, .78), b=.05)
    b.add(s_wedge(1.8, .62, .24), w, m=T((0, -.02, .88)) @ RZ(math.pi))
    rng = np.random.default_rng(4)
    for i in range(16):
        c = ("#FF4B4B", "#4BE07A", "#FFD23F", "#45B8FF")[int(rng.integers(4))]
        x, y = -.78 + (i % 8) * .15, -.20 + (i // 8) * .15
        b.cyl(M.emit(c, 2.2), (x, y, .925 + (y + .33) * .36), .036, .035, rot=(.36, 0, 0), seg=12)
    o = b.done(coll, loc, (0, 0, rotz))
    if screen:
        board(coll, screen, 1.25, .78, tuple(T(loc) @ RZ(rotz) @ Vector((-.15, .34, 1.28))), rotz, 1.5)
    lv = None
    if lever:
        lb = Builder("lever")
        lb.cyl(M.metal("#B8C0C8", .25), (0, 0, 0), .03, .36, seg=12); lb.sph(M.plastic("#E22F2F", .2, .5), (0, 0, .40), .075)
        lv = lb.done(coll)
        lv.matrix_world = T(loc) @ RZ(rotz) @ T((.68, .0, .98)) @ RX(-.5)
    return o, lv


def lab_table(coll, loc, rotz=0.0, seed=0):
    b = Builder("labtable")
    w, leg = M.plastic("#E6EAEE", .3, .25), M.metal("#9AA3AD", .3)
    b.box(w, (0, 0, .86), (2.3, .86, .09), b=.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl(leg, (sx * 1.02, sy * .33, 0), .04, .87, seg=12)
    b.box(w, (.62, 0, .30), (.75, .74, .54), b=.03)
    rng = np.random.default_rng(seed)
    gl = M.glass("#E4F4F8", .20)
    for i, c in enumerate(("#4BE07A", "#FF6AB0", "#45B8FF", "#FFC23F")):
        x, y, k = -.92 + i * .36, rng.uniform(-.16, .18), rng.uniform(.8, 1.15)
        b.add(s_lathe([(0, 0), (.13 * k, 0), (.135 * k, .03), (.045 * k, .22 * k), (.045 * k, .33 * k), (.055 * k, .34 * k)], 22), gl, (x, y, .95))
        b.add(s_lathe([(0, .012), (.118 * k, .012), (.085 * k, .12 * k), (0, .12 * k)], 20), M.emit(c, 1.6), (x, y, .95))
    b.box(M.plastic("#3A424C", .35, .2), (.62, .05, .95), (.34, .30, .07), b=.02); b.cyl(M.plastic("#C9CED3", .3), (.62, .15, 1.0), .05, .38, seg=14)
    b.add(s_cyl(.055, .30, 16), M.plastic("#3A424C", .3), (.62, -.02, 1.20), (.5, 0, 0))
    return b.done(coll, loc, (0, 0, rotz))


def tank(coll, loc, r=1.55, h=4.3, liquid="#37E6D0"):
    """Incubation cylinder. Returns dict of objects so the glass can shatter."""
    b = Builder("tankbase")
    d, yl, st = M.plastic("#39424D", .35, .2), M.plastic("#F2B632", .35, .2), M.metal("#AAB3BC", .28)
    b.cyl(d, (0, 0, 0), r + .42, .30, seg=40).cyl(st, (0, 0, .30), r + .20, .24, seg=40)
    b.cyl(d, (0, 0, h), r + .28, .46, seg=40).cyl(st, (0, 0, h + .46), r * .6, .5, seg=30)
    for i in range(16):
        a = math.tau * i / 16
        b.box(yl if i % 2 else d, ((r + .40) * math.cos(a), (r + .40) * math.sin(a), .06), (.16, .30, .16), rot=(0, 0, a), b=.02)
    for a in (0.6, 2.2, 3.9, 5.4):
        b.cyl(st, ((r + .16) * math.cos(a), (r + .16) * math.sin(a), .5), .05, h - .5, seg=12)
    for a in (.9, 2.6, 4.2):
        b.add(s_tube([(r * .5 * math.cos(a), r * .5 * math.sin(a), h + .8), (r * 1.1 * math.cos(a), r * 1.1 * math.sin(a), h + 1.3), (r * 2.0 * math.cos(a), r * 2.0 * math.sin(a), h + 1.6)], .09, 12), d)
    base = b.done(coll, loc)
    gl = obj("tankglass", soup_mesh("tankglass", s_lathe([(r, .54), (r, h)], 56)), M.glass("#BFF3EE", .10), loc, coll=coll)
    n = M.N("liquid")
    e = n.new("ShaderNodeEmission", name="EMIT"); n.put(e, "Color", M.lin(liquid)); n.put(e, "Strength", .55)
    tr = n.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (.80, .98, .95, 1)
    lw = n.new("ShaderNodeLayerWeight", Blend=.45)
    mx = n.new("ShaderNodeMixShader", i0=n.math("ADD", n.math("MULTIPLY", lw.outputs[1], .5), .10))
    n.nt.links.new(tr.outputs[0], mx.inputs[1]); n.nt.links.new(e.outputs[0], mx.inputs[2]); n.nt.links.new(mx.outputs[0], n.out.inputs[0])
    liq = obj("tankliquid", soup_mesh("tankliquid", s_lathe([(0, .56), (r * .965, .56), (r * .965, h - .25), (0, h - .25)], 48)), n.mat, loc, coll=coll)
    bub = Builder("bubbles")
    rng = np.random.default_rng(2)
    for _ in range(46):
        a, q = rng.uniform(0, 6.28), r * .9 * math.sqrt(rng.random())
        bub.sph(M.glass("#FFFFFF", .5), (q * math.cos(a), q * math.sin(a), rng.uniform(.7, h - .4)), rng.uniform(.02, .06), seg=10)
    return dict(base=base, glass=gl, liquid=liq, bubbles=bub.done(coll, loc))


def shelf(coll, loc, rotz=0.0, seed=0, w=2.2, h=2.5, books=True):
    b = Builder("shelf")
    fr = M.plastic("#6F7A85" if not books else "#6E4522", .4, .15)
    b.box(fr, (0, .20, 0), (w, .05, h), b=.01, seg=1)
    for s in (-1, 1):
        b.box(fr, (s * w / 2, 0, 0), (.08, .45, h), b=.015)
    rng = np.random.default_rng(seed)
    cols = ["#E8503A", "#2F9E6E", "#F2B632", "#3C7DD9", "#F4F1E6", "#7A5BD1", "#33B5B0"]
    for z in np.arange(.05, h, .58):
        b.box(fr, (0, 0, z), (w, .45, .06), b=.01, seg=1)
        x = -w / 2 + .12
        while x < w / 2 - .18 and z < h - .5:
            k, t = rng.uniform(.24, .44), rng.uniform(.07, .17)
            m = M.plastic(cols[int(rng.integers(7))], .4, .15)
            if rng.random() < .25:
                b.cyl(m, (x + .10, 0, z + .06), .09, k * .8, seg=16); x += .24
            else:
                b.box(m, (x + t / 2, 0, z + .06), (t, .30, k), b=.01, seg=1); x += t + .015
    return b.done(coll, loc, (0, 0, rotz))


def gold_box(name="kotak", coll=None, loc=(0, 0, 0), rotz=0.0):
    """The stolen golden case: body and lid are separate so it can open."""
    g, d, c = M.metal("#F4B52A", .22), M.plastic("#7A4A12", .3, .3), M.emit("#7CFFE0", 5.0)
    b = Builder(name)
    b.box(g, (0, 0, 0), (.78, .54, .36), b=.045, seg=3); b.box(d, (0, 0, .03), (.82, .58, .07), b=.02)
    for s in (-1, 1):
        b.box(d, (s * .30, 0, 0), (.09, .58, .37), b=.02)
    b.add(s_sphere(.055, 14, 9), c, (0, -.285, .22))
    body = b.done(coll, loc, (0, 0, rotz))
    l = Builder(name + "lid")
    l.box(g, (0, -.27, 0), (.78, .54, .13), b=.05, seg=3); l.box(d, (-.30, -.27, 0), (.09, .58, .145), b=.02); l.box(d, (.30, -.27, 0), (.09, .58, .145), b=.02)
    l.add(s_studs(4, 2, .17, r=.05, h=.035), g, (0, -.27, .13))
    lid = l.done(coll)
    lid.parent = body
    lid.location = (0, .27, .36)
    return body, lid


# ------------------------------------------------------------------ museum hall
def stanchions(coll, pts):
    b = Builder("stanchions")
    g, r = M.metal("#F0B93A", .2), M.plastic("#A3202B", .5, .1)
    for x, y in pts:
        b.cyl(g, (x, y, 0), .17, .05, seg=22).cyl(g, (x, y, .05), .032, .85, seg=12).sph(g, (x, y, .94), .065)
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        b.add(s_tube([(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, .84 - .26 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 9)], .028, 8), r)
    return b.done(coll)


def column(coll, loc, h=5.4, r=.42):
    b = Builder("column")
    w, d = M.wood("#9C6434", "#6B3F1E", .5, .3, "z"), M.plastic("#5B371C", .4, .2)
    b.box(d, (0, 0, 0), (r * 2.7, r * 2.7, .34), b=.05); b.cyl(w, (0, 0, .34), r, h - .7, seg=28, r2=r * .86)
    b.cyl(d, (0, 0, h * .30), r * 1.10, .14, seg=28); b.box(d, (0, 0, h - .36), (r * 2.6, r * 2.6, .36), b=.05)
    return b.done(coll, loc)


def skeleton(coll, loc, rotz=0.0, k=1.0):
    """Mounted T-rex skeleton made from bone-white rounded parts."""
    b = Builder("skeleton")
    m, d = M.plastic("#EFE3C6", .38, .2), M.plastic("#4A2F1A", .4, .15)
    b.box(d, (0, 0, 0), (3.2, 7.4, .34), b=.06); b.box(M.metal("#F0B93A", .25), (0, 0, .34), (3.0, 7.2, .05), b=.02)
    sp = [(0, -3.3, 2.9), (0, -2.3, 2.5), (0, -1.1, 2.35), (0, 0, 2.5), (0, 1.0, 2.75), (0, 1.8, 3.3), (0, 2.3, 3.9)]
    pts = []
    for i in range(len(sp) - 1):
        for t in np.linspace(0, 1, 5)[:-1]:
            pts.append(Vector(sp[i]).lerp(Vector(sp[i + 1]), t))
    for i, p in enumerate(pts):
        r = .06 + .09 * math.sin(math.pi * min(1, i / 17))
        b.add(s_sphere(r * 1.25, 12, 8, 1, 1, 1.15), m, p); b.box(m, (p.x, p.y, p.z + r * .7), (.05, .11, .18 + r), b=.02, seg=1)
    for i in range(8):
        y, w = -.35 + i * .24, .56 - .035 * abs(i - 3) ** 1.5
        for s in (-1, 1):
            z0 = 2.52 + .05 * i
            b.add(s_tube([(s * .08, y, z0), (s * w, y + .02, z0 - .28), (s * w * .95, y + .10, z0 - .85), (s * .10, y + .18, z0 - 1.10)], [.05, .05, .045, .035], 8), m)
    for s in (-1, 1):
        b.add(s_tube([(s * .30, -.5, 2.35), (s * .46, .15, 1.55), (s * .44, -.45, .95), (s * .44, -.1, .45)], [.11, .09, .075, .06], 10), m)
        for q in (-.16, 0, .16):
            b.add(s_tube([(s * .44, -.1, .44), (s * .44 + q, .32, .42)], [.06, .03], 8), m)
        b.add(s_tube([(s * .30, 1.25, 2.35), (s * .36, 1.45, 2.05), (s * .32, 1.72, 2.05)], [.045, .04, .025], 8), m)
    sk = molded("skskull", [loft([(0, 0, .24, .26, .10), (.35, .04, .30, .33, .08), (.75, .02, .24, .26, .07), (1.15, 0, .18, .19, .06), (1.35, -.02, .08, .09, .05)], 24, 22)[0]], .03, 3)
    o2 = obj("skull", sk, m, coll=coll)
    o2.matrix_world = T(loc) @ RZ(rotz) @ SC(k) @ T((0, 2.35, 4.05)) @ RX(-.10)
    b.add(loft([(.10, -.28, .20, .04, .06), (.6, -.36, .20, .05, .09), (1.05, -.36, .14, .05, .07), (1.22, -.33, .05, .03, .03)], 14, 16)[0], m, (0, 2.35, 4.05), (-.10, 0, 0))
    for s in (-1, 1):
        b.add(s_sphere(.10, 14, 9), M.flat("#1A120C", .6), (s * .24, 2.35 + .40, 4.05 + .17))
        for i in range(7):
            b.add(s_lathe([(.035, 0), (.025, .08), (0, .15)], 8), m, (s * (.22 - .012 * i), 2.35 + .45 + i * .12, 4.05 - .05), (math.pi, 0, 0))
    o = b.done(coll)
    o.matrix_world = T(loc) @ RZ(rotz) @ SC(k)
    return o


def showcase(coll, loc, kind="tulang", rotz=0.0):
    b = Builder("case")
    w, g = M.plastic("#6E4522", .35, .25), M.metal("#F0B93A", .25)
    b.box(w, (0, 0, 0), (1.15, 1.0, .82), b=.04); b.box(g, (0, 0, .82), (1.2, 1.05, .06), b=.02)
    bone = M.plastic("#EFE3C6", .4, .2)
    if kind == "tulang":
        b.add(s_tube([(-.30, 0, 1.06), (.30, 0, 1.06)], .06, 10), bone)
        for s in (-1, 1):
            for q in (-.06, .06):
                b.sph(bone, (s * .33, q, 1.06), .085)
    elif kind == "telur":
        b.add(s_lathe([(0, 0), (.15, .03), (.23, .18), (.20, .36), (.10, .50), (0, .54)], 22), M.plastic("#E9D9B6", .35, .2), (0, 0, .90))
    else:
        b.add(s_lathe([(0, 0), (.20, 0), (.24, .05), (0, .42)], 6), M.glass("#FFB03A", .55), (0, 0, .92)); b.add(s_sphere(.05, 10, 7), M.flat("#2A1A10"), (0, 0, 1.06))
    o = b.done(coll, loc, (0, 0, rotz))
    gl = obj("caseglass", soup_mesh("cg", s_box(1.06, .92, .80, .02, 1)), M.glass("#DDF1F7", .07), (loc[0], loc[1], loc[2] + .88), (0, 0, rotz), coll=coll)
    return o, gl


def banner(coll, path, loc, w=1.1, h=2.2, rotz=0.0):
    """Hanging cloth banner, loc = top centre."""
    b = Builder("rod")
    b.add(s_tube([(-w * .58, 0, 0), (w * .58, 0, 0)], .035, 10), M.metal("#F0B93A", .25))
    o = b.done(coll, loc, (0, 0, rotz))
    nx, nz = 10, 14
    v = [((i / nx - .5) * w, .035 * math.sin(i / nx * 9), -h * j / nz) for j in range(nz + 1) for i in range(nx + 1)]
    f, uv = [], []
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            q = (a + nx + 1, a + nx + 2, a + 1, a)
            f.append(q)
            uv += [(k % (nx + 1) / nx, 1 - (k // (nx + 1)) / nz) for k in q]
    c = obj("banner", soup_mesh("banner", Soup(v, [k for q in f for k in q], [4] * len(f), uv), [M.printed(path, clip=False, rough=.7, coat=0)]), None, loc, (0, 0, rotz), coll=coll)
    return o, c


def bucket_mesh():
    def make():
        b = Builder("bucket")
        b.add(s_lathe([(0, 0), (.22, 0), (.30, .42), (.32, .43), (.32, .46), (.28, .46), (.20, .04), (0, .04)], 26), M.metal("#B5BDC5", .3))
        b.add(s_torus(.30, .014, 30, 6, math.pi), M.metal("#8D979F", .3), (0, 0, .44), (1.2, 0, 0))
        for i in range(6):
            a = i * 1.1
            b.add(loft([(-.13, 0, .01, .01, .01), (-.06, 0, .035, .05, .05), (.05, 0, .03, .045, .045), (.10, 0, .01, .012, .012), (.15, 0, .012, .05, .05)], 10, 10)[0], M.plastic("#8FB3C9", .2, .5), (.12 * math.cos(a), .12 * math.sin(a), .44), (1.1, a, a))
        return b.mesh()
    return memo("bucket", make)


def brickwall_block(coll, w, h, mats, loc, rotz=0.0, seed=0):
    """Loose bricks that form a wall until something bursts through. Returns (objects, home matrices)."""
    rng = np.random.default_rng(seed)
    meshes = {}
    out = []
    rows = int(h / BH)
    for r in range(rows):
        x = -w / 2 - (P * 2 if r % 2 else 0)
        while x < w / 2 - .01:
            n = 4
            x0, x1 = max(x, -w / 2), min(x + n * P, w / 2)
            k = max(1, round((x1 - x0) / P))
            mi = int(rng.integers(len(mats)))
            key = (k, mi)
            if key not in meshes:
                meshes[key] = Builder("wb").brick(mats[mi], (0, 0, 0), k, 2, 3).mesh()
            o = obj("wb", meshes[key], None, coll=coll)
            o.matrix_world = T(loc) @ RZ(rotz) @ T(((x0 + x1) / 2, 0, r * BH))
            out.append(o)
            x += n * P
    return out
