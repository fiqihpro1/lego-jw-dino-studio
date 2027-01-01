"""V14 locations of Pulau Brik. Cameras look mostly towards +Y; actors face -Y when they face the viewer.

Every builder returns a Stage with named marks, animatable lights/objects and camera limits.
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Vector

from . import bl_kit as K
from . import bl_mats as M
from .bl_core import P, Builder, Soup, collection, lin, obj, s_box, s_card, s_cyl, s_lathe, s_sphere, s_stud, s_studs, s_tube, soup_mesh

T, RX, RY, RZ = K.T, K.RX, K.RY, K.RZ


class Stage:
    def __init__(self, name, tex, waktu):
        self.name, self.tex, self.waktu = name, tex, waktu
        self.coll = collection("set_" + name)
        self.marks, self.lights, self.objs = {}, {}, {}
        self.bounds = (-60, 60, -60, 60, .12, 40)      # camera limits x0 x1 y0 y1 z0 z1
        self.interior = False
        self.key, self.rim = 1.0, 1.0                   # strength of the travelling actor lights
        self.key_col, self.rim_col = (1, .95, .88), (.75, .86, 1)

    def light(self, name, kind, loc, energy, color=(1, 1, 1), size=1.0, rot=(0, 0, 0), size_y=None, look=None):
        l = bpy.data.lights.new(name, kind)
        l.energy, l.color = energy, color
        if kind == "AREA":
            l.shape, l.size, l.size_y = "RECTANGLE", size, size_y or size
        elif kind == "SUN":
            l.angle = size
        else:
            l.shadow_soft_size = size
        o = bpy.data.objects.new(name, l)
        self.coll.objects.link(o)
        o.location = loc
        o.rotation_euler = rot if look is None else (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        if kind == "AREA":
            o.visible_camera = False
        self.lights[name] = o
        return o


# sun direction (travel), energy, colour, angular size, sky strength, sky rotation
TIMES = {
    "siang": dict(sun=(.52, .58, -.80), e=4.3, c=(1, .955, .87), a=.035, sky=.95, cam=1.05, rot=.4, key=.35, rim=.6),
    "senja": dict(sun=(-.80, .42, -.36), e=3.9, c=(1, .60, .30), a=.03, sky=.75, cam=1.0, rot=2.2, key=.9, rim=1.2),
    "malam": dict(sun=(.45, .55, -.75), e=1.5, c=(.58, .72, 1), a=.05, sky=.85, cam=1.0, rot=-1.2, key=2.7, rim=3.0),
    "hujan": dict(sun=(.3, .5, -.85), e=2.0, c=(.72, .82, 1), a=.3, sky=1.9, cam=1.1, rot=0, key=2.0, rim=2.3),
    "fajar": dict(sun=(.70, .30, -.42), e=3.0, c=(1, .78, .58), a=.03, sky=.9, cam=1.0, rot=1.0, key=.7, rim=1.1),
}


def _outdoor(S):
    t = TIMES[S.waktu]
    d = Vector(t["sun"]).normalized()
    so = S.light("matahari", "SUN", (0, 0, 20), t["e"], t["c"], t["a"])
    so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    M.world_sky(bpy.context.scene, S.tex("sky", S.waktu), t["sky"], t["rot"], t["cam"])
    S.key, S.rim = t["key"], t["rim"]
    if S.waktu in ("malam", "hujan"):
        S.key_col, S.rim_col = (.96, .92, 1), (.55, .76, 1)
    if S.waktu == "senja":
        S.key_col, S.rim_col = (1, .90, .82), (1, .66, .36)
    return t["e"] < 1.5


def _indoor(S, color="#0B1018", strength=.5):
    w = bpy.data.worlds.new("dalam")
    bpy.context.scene.world = w
    if hasattr(w, "use_nodes") and not w.use_nodes:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = lin(color), strength
    S.interior = True


GRASS = ("#5BA23A", "#7CB942", "#3F8331")
DIRT = ("#A98B5E", "#8C7149", "#C4A878")


def _greens():
    return M.foliage("#2F8A34", "#63B23A"), M.foliage("#2B7F3F", "#4FA844")


def _plants(S, n_tree, n_fern, n_tuft, area, avoid, seed=0, palms=6, rocks=8, flowers=14, tree_scale=(1.1, 1.9)):
    f1, f2 = _greens()
    c = S.coll
    K.scatter(c, [K.tree_mesh(i) for i in range(4)], None, n_tree, area, seed, avoid, tree_scale)
    K.scatter(c, [K.palm_mesh(i) for i in range(3)], None, palms, area, seed + 1, avoid, (.9, 1.4))
    K.scatter(c, [K.fern_mesh(i) for i in range(3)], f2, n_fern, area, seed + 2, avoid, (.8, 1.7), tilt=.08)
    K.scatter(c, [K.tuft_mesh(i) for i in range(4)], f1, n_tuft, area, seed + 3, avoid and (lambda x, y: avoid(x * 1.02, y * 1.02) and (abs(x * 3.1 + y) % 1 < .7)), (.7, 1.5))
    K.scatter(c, [K.rock_mesh(i) for i in range(3)] + [K.boulder_mesh(1)], M.plastic("#8A8D8A", .45, .1), rocks, area, seed + 4, avoid, (.6, 1.3))
    for i, col in enumerate(("#FF6FA8", "#FFFFFF", "#FFB02E", "#B06CFF")):
        K.scatter(c, [K.flower_mesh(col)], None, flowers // 4, area, seed + 5 + i, avoid, (.8, 1.5))


def _hills(S, n=420, r=(26, 62), seed=5, avoid=None):
    """Distant forest made of light instanced trees on the mountain foot."""
    rng = np.random.default_rng(seed)
    m = M.foliage("#2C7A34", "#5DA33C", .6, .0)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    sc = bpy.context.scene
    for i in range(n):
        a, q = rng.uniform(0, math.tau), rng.uniform(*r)
        x, y = q * math.cos(a), q * math.sin(a)
        if avoid and avoid(x, y):
            continue
        hit, loc, *_ = sc.ray_cast(dg, Vector((x, y, 90)), Vector((0, 0, -1)))
        obj("bt", K.blobtree_mesh(i % 5), m, (x, y, (loc.z if hit else 0) - .25), (0, 0, rng.uniform(0, 6)), rng.uniform(1.0, 2.1), S.coll)


# ------------------------------------------------------------------ 1. park square with the valley behind
def alun(S):
    night = _outdoor(S)
    c = S.coll
    K.terrain(c, M.ground(*GRASS, scale=.30, bump=.45), flat=16, amp=1.6, seed=2)
    K.mountains(c, 46, 150, 36, seed=3)
    b = Builder("plaza")
    b.add(s_cyl(9.6, .10, 72, .03), M.plastic("#B9A27C", .5, .1), (0, 0, -.05))
    b.add(s_cyl(9.1, .10, 72, .02), M.tiles("#E6D8B8", "#CFBE98", .96, .35), (0, 0, -.03))
    for r, col in ((3.5, "#1C8C86"), (3.1, "#F2C14E")):
        b.add(s_lathe([(r - .14, .07), (r - .14, .085), (r + .14, .085), (r + .14, .07)], 64), M.plastic(col, .35, .2), (0, 3.2, 0))
    b.add(s_cyl(2.75, .30, 56, .05), M.brick_wall("#D9C39A", studs=False), (0, 3.2, .05)); b.add(s_cyl(2.35, .22, 56, .05), M.plastic("#1C8C86", .35, .25), (0, 3.2, .33))
    for i in range(34):
        a = math.tau * i / 34
        b.add(s_stud(), M.plastic("#D9C39A", .4, .2), (2.56 * math.cos(a), 3.2 + 2.56 * math.sin(a), .35))
    for i in range(7):                                                     # path to the gate
        b.box(M.tiles("#E6D8B8", "#CFBE98", .96, .35), (0, 9.6 + i * 1.3, -.06), (3.6 - .1 * (i % 2), 1.26, .09), b=.02, seg=1)
    b.done(c)
    K.arch_gate(c, (0, 17.5, 0), S.tex("sign", "gate"))
    K.stall(c, (-6.6, 3.6, .02), .55, S.tex("sign", "bakso"))
    K.stall(c, (6.9, 4.2, .02), -.6, S.tex("sign", "es"), ("#1C8C86", "#FFF6E3"))
    for x, y, p in ((-4.6, 8.4, "rex"), (4.6, 8.4, "trike"), (-8.6, -1.2, "raptor"), (8.6, -1.2, "rex")):
        pb = Builder("pole"); pb.cyl(M.plastic("#3A2A1C", .4, .15), (0, 0, 0), .07, 4.2, seg=14); pb.sph(M.metal("#F0B93A", .25), (0, 0, 4.25), .12)
        pb.cyl(M.plastic("#B9A27C", .5, .1), (0, 0, 0), .3, .2); pb.done(c, (x, y, 0))
        K.banner(c, S.tex("poster", p), (x + .62, y, 4.0), 1.05, 2.1)
    for x, y, r in ((-9.4, 6.0, 2.4), (9.4, 6.0, -2.4), (-7.6, -6.0, .8), (7.6, -6.0, -.8)):
        K.lamp_post(c, (x, y, 0), 3.3, "#2F4A3C", True, r, 260 if night else 0)
    K.fence_line(c, [(-20, 9.5), (-10.6, 9.5), (-5.2, 13.5), (-4.8, 16.5)]); K.fence_line(c, [(20, 9.5), (10.6, 9.5), (5.2, 13.5), (4.8, 16.5)])
    bench = Builder("bench")
    for x, y, r in ((-5.2, -3.6, .9), (5.2, -3.6, -.9)):
        m = T((x, y, 0)) @ RZ(r)
        for i in range(3):
            bench.add(s_box(1.7, .13, .05, .012), M.plastic("#A9713B", .45, .1), m=m @ T((0, -.16 + i * .16, .44)))
            bench.add(s_box(1.7, .05, .13, .012), M.plastic("#A9713B", .45, .1), m=m @ T((0, .26, .56 + i * .16)))
        for s in (-1, 1):
            bench.add(s_box(.09, .5, .44, .012), M.plastic("#2B2F36", .4, .1), m=m @ T((s * .68, 0, 0)))
    bench.done(c)
    av = lambda x, y: math.hypot(x, y) < 10.4 or (abs(x) < 3.4 and 8 < y < 22) or (abs(x) < 21 and 9.6 < y < 26 and abs(x) > 5.2 and (x + y * 1.7) % 7 > 1.0)
    _plants(S, 46, 46, 260, (-30, 30, -24, 34), av, 11, palms=12, rocks=10, flowers=60)
    K.stud_plates(c, 40, (-15, 15, -14, 16), 3, ("#5FA83C", "#78BB49", "#4C9136"), lambda x, y: math.hypot(x, y) < 10.2 or abs(x) < 2.6)
    _hills(S, 420, (30, 66), avoid=lambda x, y: False)
    S.marks = dict(tengah=(0, -1.5), panggung=(0, 3.2), kiri=(-4, -1), kanan=(4, -1), gerbang=(0, 14), padang_kiri=(-13, 15), padang_kanan=(12, 15))
    S.objs["panggung_z"] = .55


# ------------------------------------------------------------------ 2. raptor paddock
def kandang(S):
    night = _outdoor(S)
    c = S.coll
    K.terrain(c, M.ground(*DIRT, scale=.5, bump=.5), flat=13, amp=1.4, seed=4)
    K.mountains(c, 44, 150, 38, seed=6)
    pm = M.panel("#87939B", .5, (1.92, 1.28))
    W, Y0, Y1, h = 8.4, -7.6, 8.4, 3.7
    K.paddock_wall(c, (-W, Y1), (-2.0, Y1), h, pm); K.paddock_wall(c, (2.0, Y1), (W, Y1), h, pm)
    K.paddock_wall(c, (-W, Y0), (-W, Y1), h, pm); K.paddock_wall(c, (W, Y1), (W, Y0), h, pm); K.paddock_wall(c, (W, Y0), (-W, Y0), h, pm)
    K.bar_gate(c, (0, Y1 - .05, 0), 3.7, 3.3)
    b = Builder("gateframe")
    st, dk, yl = M.plastic("#55616B", .4, .15), M.plastic("#2E363E", .4, .15), M.plastic("#F2B632", .35, .2)
    for s in (-1, 1):
        b.box(st, (s * 2.05, Y1 - .1, 0), (.55, .9, 4.5), b=.05)
    b.box(st, (0, Y1 - .1, 3.9), (4.6, .9, .62), b=.05)
    for i in range(14):
        b.box(yl if i % 2 else dk, (-2.1 + i * .323, Y1 - .57, 3.94), (.323, .05, .16), b=.005, seg=1)
    for s in (-1, 1):                                                        # catwalk with truss
        b.box(dk, (s * 5.2, 5.6, 4.35), (6.4, 1.1, .12), b=.02, seg=1)
    b.box(dk, (0, 5.6, 4.35), (4.6, 1.1, .12), b=.02, seg=1)
    for i in range(18):
        x = -8.3 + i * .976
        for y in (5.08, 6.12):
            b.cyl(st, (x, y, 4.45), .03, .85, seg=8)
        if i < 17:
            b.add(s_tube([(x, 5.1, 4.35), (x + .976, 5.1, 3.95)], .035, 6), st)
    for y in (5.08, 6.12):
        for z in (4.9, 5.3):
            b.add(s_tube([(-8.3, y, z), (8.3, y, z)], .032, 8), yl if z > 5 else st)
    b.add(s_tube([(-8.3, 5.1, 3.95), (8.3, 5.1, 3.95)], .045, 8), st)
    for x in (-7.6, 7.6):
        b.box(st, (x, 5.6, 0), (.34, .5, 4.35), b=.04)
    for x, y in ((-W + .5, -3.0), (W - .5, -3.0), (-W + .5, 3.2), (W - .5, 3.2)):   # flood lights
        b.cyl(dk, (x, y, h), .06, 1.5, seg=10); b.box(dk, (x, y, h + 1.4), (.5, .34, .34), b=.05)
        b.box(M.emit("#FFF3D6", 6.0), (x - math.copysign(.0, x), y, h + 1.44), (.40, .36, .24), b=.03)
    lg = M.plastic("#7A5230", .5, .05)
    b.add(s_tube([(-5.9, -1.0, .26), (-4.9, 1.4, .30)], .27, 16), lg); b.add(s_tube([(-5.0, .3, .5), (-4.5, .2, .9)], [.09, .06], 8), lg)
    b.done(c)
    K.board(c, S.tex("board", "papan"), 2.5, 3.1, (5.1, Y1 - .66, .55), 0, 1.25, "#1B222A", .22)
    K.board(c, S.tex("sign", "kandang"), 3.4, .94, (0, Y1 - .62, 4.66), 0, .25, "#1B222A", .10)
    K.board(c, S.tex("sign", "awas"), 1.7, .62, (-5.2, Y1 - .42, 1.5), 0, 0, "#1B222A", .06)
    K.board(c, S.tex("poster", "raptor"), 1.2, 1.7, (-3.3, Y1 - .42, .9), 0, 0, "#1B222A", .05)
    o = obj("bucket", K.bucket_mesh(), None, (-1.9, 3.1, 0), (0, 0, .4), 1.25, c)
    S.objs["ember"] = o
    for i, (x, y) in enumerate(((6.9, 5.0), (6.4, 4.2), (7.3, 4.1))):
        obj("crate", K.crate_mesh(), None, (x, y, 0), (0, 0, .2 * i), 1, c)
    obj("crate", K.crate_mesh("#8C6434", "#62431F"), None, (6.9, 4.5, .90), (0, 0, .5), .92, c)
    obj("barrel", K.barrel_mesh("#2F6FB5"), None, (-7.2, 6.6, 0), (0, 0, 0), 1, c); obj("barrel", K.barrel_mesh("#D8392F"), None, (-6.5, 7.0, 0), (0, 0, 0), 1, c)
    f1, f2 = _greens()
    edge = lambda x, y: (abs(x) < 5.6 and -5.4 < y < 6.4) or abs(x) > 7.7 or y > 7.6 or y < -6.9 or (x > 2.5 and y > 6)
    K.scatter(c, [K.fern_mesh(i) for i in range(3)], f2, 30, (-7.8, 7.8, -7, 7.8), 2, edge, (.8, 1.5), tilt=.08)
    K.scatter(c, [K.tuft_mesh(i) for i in range(4)], f1, 110, (-7.8, 7.8, -7, 7.8), 3, lambda x, y: math.hypot(x, y) < 3.4, (.7, 1.5))
    K.scatter(c, [K.rock_mesh(i) for i in range(3)], None, 9, (-7.4, 7.4, -6.6, 7.2), 9, edge, (.55, .95))
    K.stud_plates(c, 26, (-7, 7, -6.5, 7), 5, ("#8FAE4B", "#B89A66", "#A58753"), lambda x, y: math.hypot(x, y) < 2.6)
    for i, (x, y) in enumerate(((-6.9, -5.9), (6.8, -5.8), (-7.0, 4.6))):
        obj("palm", K.palm_mesh(i), None, (x, y, 0), (0, 0, i * 2.0), 1.1, c)
    K.scatter(c, [K.tree_mesh(i) for i in range(4)], None, 40, (-26, 26, -22, 30), 21, lambda x, y: abs(x) < 10.4 and -9.6 < y < 10.6, (1.4, 2.3))
    _hills(S, 340, (30, 62))
    if night:
        for s in (-1, 1):
            S.light(f"sorot{s}", "SPOT", (s * 7.6, -2.5, 5.2), 900, (1, .93, .78), .2, look=(0, 2, 0))
    S.bounds = (-7.7, 7.7, -6.9, 7.4, .12, 9)
    S.marks = dict(tengah=(0, 0), kiri=(-3, .5), kanan=(3, .5), papan=(3.4, 5.6), ember=(-1.9, 3.1), pintu=(0, 7.2))


# ------------------------------------------------------------------ 3. laboratory
def lab(S):
    _indoor(S, "#1A2634", .35)
    c = S.coll
    X, Y0, Y1, H = 7.4, -6.4, 7.0, 6.2
    wall, trim, dark = M.panel("#C9D1D8", .42, (1.92, 1.28)), M.plastic("#8A97A3", .4, .2), M.plastic("#39424D", .4, .15)
    b = Builder("labroom")
    b.box(M.tiles("#C4CDD4", "#AEB9C2", .96, .14), (0, .3, -.1), (2 * X, Y1 - Y0 + .4, .1), b=.005, seg=1)
    b.box(wall, (-X - .1, .3, 0), (.2, Y1 - Y0, H), b=.005, seg=1); b.box(wall, (X + .1, .3, 0), (.2, Y1 - Y0, H), b=.005, seg=1)
    b.box(wall, (0, Y0 - .1, 0), (2 * X + .4, .2, H), b=.005, seg=1)
    for x, w in ((-5.9, 3.0), (0, 3.4), (5.9, 3.0)):                           # back wall between two windows
        b.box(wall, (x, Y1 + .1, 0), (w, .2, H), b=.005, seg=1)
    for s in (-1, 1):
        b.box(wall, (s * 3.05, Y1 + .1, 0), (2.9, .2, 1.5), b=.005, seg=1); b.box(wall, (s * 3.05, Y1 + .1, 3.9), (2.9, .2, H - 3.9), b=.005, seg=1)
        for z in (1.5, 3.86):
            b.box(dark, (s * 3.05, Y1 - .02, z - .06), (2.9, .30, .14), b=.02)
        for x in (1.72, 3.05, 4.40):
            b.box(dark, (s * x, Y1 - .02, 1.5), (.12, .26, 2.4), b=.02)
    b.box(M.panel("#8A97A3", .5, (1.92, 1.92)), (0, .3, H), (2 * X, Y1 - Y0 + .4, .12), b=.005, seg=1)
    for z, hh in ((0, .30), (2.9, .12)):
        for s in (-1, 1):
            b.box(dark if z == 0 else trim, (s * (X - .03), .3, z), (.10, Y1 - Y0, hh), b=.01, seg=1)
        b.box(dark if z == 0 else trim, (0, Y0 + .03, z), (2 * X, .10, hh), b=.01, seg=1)
    for x in (-X + .25, -2.4, 2.4, X - .25):                                   # ribs
        b.box(trim, (x, .3, H - .30), (.26, Y1 - Y0, .30), b=.03, seg=1)
    for y in (-4.5, -1.0, 2.5, 5.8):
        b.box(trim, (0, y, H - .24), (2 * X, .22, .24), b=.03, seg=1)
        for s in (-1, 1):
            b.box(trim, (s * (X - .12), y, 0), (.28, .36, H), b=.04)
    for i in range(3):
        b.add(s_tube([(-X + .5 + i * .24, Y0, H - .5 - .1 * i), (-X + .5 + i * .24, Y1, H - .5 - .1 * i)], .07, 10), M.plastic(("#D8392F", "#F2B632", "#45A6D8")[i], .35, .2))
    b.done(c)
    gl = Builder("labglass"); gl.box(M.glass("#CFE8F2", .10), (-3.05, Y1 + .06, 1.5), (2.7, .02, 2.4), b=.002, seg=1); gl.box(M.glass("#CFE8F2", .10), (3.05, Y1 + .06, 1.5), (2.7, .02, 2.4), b=.002, seg=1); gl.done(c)
    f1, f2 = _greens()                                                          # jungle outside the windows
    nb = Builder("nightback"); nb.box(M.emit("#16305C", .8), (0, 16, -1), (34, .1, 12), b=.01, seg=1); nb.done(c)
    for i in range(10):
        obj("lt", K.tree_mesh(i % 4), None, (-9 + i * 2.0, 9.6 + (i * 37 % 5) * .6, -.4), (0, 0, i), 1.3, c)
    for i in range(12):
        obj("lf", K.fern_mesh(i % 3), f2, (-5 + i * .9, 8.1, .5), (0, 0, i), 1.5, c)
    S.light("bulan", "AREA", (0, 9.0, 7.5), 500, (.45, .65, 1), 10, look=(0, 9.8, 0))
    tk = K.tank(c, (0, 4.0, 0), 1.75, 4.35)
    S.objs.update(tabung=tk["glass"], cairan=tk["liquid"], gelembung=tk["bubbles"])
    _, lv = K.console(c, (-3.5, 2.5, 0), .42, S.tex("screen", "dna"))
    _, lv2 = K.console(c, (3.5, 2.5, 0), -.42, S.tex("screen", "seribu"))
    S.objs.update(tuas=lv, tuas2=lv2)
    K.lab_table(c, (-5.3, -1.6, 0), math.pi / 2, 1); K.lab_table(c, (5.2, -2.6, 0), -math.pi / 2, 2)
    K.shelf(c, (-6.95, 5.4, 0), math.pi / 2, 3, 2.4, 3.0, False); K.shelf(c, (-5.0, Y0 + .32, 0), math.pi, 5, 2.4, 2.9, False)
    K.board(c, S.tex("screen", "grafik"), 1.9, 1.18, (X - .16, -2.6, 2.0), -math.pi / 2, 1.4)
    K.board(c, S.tex("screen", "cctv"), 1.9, 1.18, (X - .16, 1.0, 2.0), -math.pi / 2, 1.4)
    K.board(c, S.tex("screen", "peta"), 1.9, 1.18, (-X + .16, -1.8, 2.1), math.pi / 2, 1.3)
    K.board(c, S.tex("sign", "rahasia"), 1.8, .56, (0, Y0 + .16, 3.3), math.pi, .3)
    d = Builder("door")
    d.box(dark, (0, 0, 0), (2.3, .22, 3.1), b=.05); d.box(M.plastic("#AEB9C2", .35, .25), (-.52, -.06, .05), (1.0, .20, 2.9), b=.04); d.box(M.plastic("#AEB9C2", .35, .25), (.52, -.06, .05), (1.0, .20, 2.9), b=.04)
    for i in range(7):
        d.box(M.plastic("#F2B632" if i % 2 else "#1E2126", .35, .2), (-.94 + i * .31, -.18, .25), (.31, .03, .2), b=.005, seg=1)
    d.box(M.emit("#4BE07A", 4.0), (0, -.06, 3.14), (.5, .12, .12), b=.02)
    d.done(c, (0, Y0 + .12, 0), (0, 0, math.pi))
    # fuse box with two cables running to the tank
    fb = Builder("fuse")
    fb.box(M.plastic("#F2B632", .35, .2), (0, 0, 0), (1.0, .32, 1.2), b=.05); fb.box(dark, (0, -.15, .12), (.84, .08, .96), b=.03)
    fb.box(M.plastic("#F4F1E6", .4, .1), (0, -.20, .86), (.7, .03, .18), b=.01)
    fb.done(c, (X - .9, 5.3, 1.05), (0, 0, -.55))
    pf = T((X - .9, 5.3, 1.05)) @ RZ(-.55)
    for nm, x, col in (("kabel_hijau", -.20, "#35C759"), ("kabel_merah", .20, "#F0312B")):
        p0 = pf @ Vector((x, -.26, .46))
        pl = Builder(nm)
        m = M.plastic(col, .28, .4)
        pl.add(s_cyl(.095, .24, 20, .03), m, (0, 0, 0), (math.pi / 2, 0, 0)); pl.add(s_cyl(.06, .12, 16, .02), M.metal("#C9CED3", .25), (0, .10, 0), (math.pi / 2, 0, 0))
        pl.add(s_tube([(0, -.22, 0), (0, -.42, -.05), (0, -.60, -.35), (0, -.50, -.95), (0, -.30, -1.40)], .05, 12), m)
        o = pl.done(c)
        o.matrix_world = T(p0) @ RZ(-.55)
        S.objs[nm] = o
        cb = Builder(nm + "_lantai")
        q = pf @ Vector((x, -.55, -1.0))
        cb.add(s_tube([(q.x, q.y, .05), (q.x - .8, q.y - .5 - x, .05), (3.4, 4.6 - x * 2, .05), (1.9, 4.3 - x, .05)], .05, 10), m)
        cb.done(c)
    ped = Builder("pedestal"); ped.cyl(dark, (0, 0, 0), .62, .14, seg=36).cyl(M.plastic("#DDE3E8", .3, .3), (0, 0, .14), .46, .80, seg=36).cyl(dark, (0, 0, .94), .56, .08, seg=36)
    ped.add(s_lathe([(.47, .30), (.48, .33), (.47, .36)], 36), M.emit("#FFD23F", 5)); ped.done(c, (4.7, .2, 0))
    gb, lid = K.gold_box("kotak_lab", c, (4.7, .2, 1.02), .35)
    S.objs["kotak"] = gb
    gc = obj("gelas_kotak", soup_mesh("gk", s_lathe([(.52, 0), (.52, .62), (.45, .80), (.25, .92), (0, .96)], 36)), M.glass("#DDF6FF", .08), (4.7, .2, 1.02), coll=c)
    S.objs["gelas_kotak"] = gc
    S.light("neon_kotak", "POINT", (4.5, -.9, 2.3), 70, (1, .82, .50), .25)
    obj("barrel", K.barrel_mesh("#35C759"), None, (-6.6, 3.2, 0), (0, 0, 0), 1, c); obj("barrel", K.barrel_mesh("#F2B632"), None, (-6.7, 2.3, 0), (0, 0, 0), 1, c)
    em = M.emit("#F2F8FF", 7.0, name="neon")
    S.objs["neon_mat"] = em
    fx = Builder("neons")
    for x in (-4.6, 0, 4.6):
        for y in (-3.0, 1.0, 4.6):
            fx.box(dark, (x, y, H - .36), (1.9, .46, .10), b=.02, seg=1); fx.box(em, (x, y, H - .40), (1.7, .30, .06), b=.01, seg=1)
    fx.done(c)
    for i, x in enumerate((-4.2, 4.2)):
        S.light(f"neon{i}", "AREA", (x, .2, H - .5), 210, (.90, .96, 1), 3.2, (0, 0, 0), 9.0)
    S.light("neon2", "AREA", (0, -3.2, H - .5), 120, (1, .97, .92), 3.0, (0, 0, 0), 3.0)
    S.light("tabung_l", "POINT", (0, 4.0, 2.3), 190, (.30, .95, .85), .9)
    for s in (-1, 1):
        a = Builder(f"sirene{s}"); am = M.emit("#FF2A20", .2, name=f"sirene{s}")
        a.cyl(dark, (0, 0, 0), .16, .07).add(s_sphere(.14, 16, 10), am, (0, 0, .10)); a.done(c, (s * 5.9, 5.95, 3.6), (math.pi / 2, 0, 0))
        S.objs[f"sirene{s}"] = am
        S.light(f"alarm{s}", "POINT", (s * 5.2, 4.6, 3.7), 0, (1, .10, .06), .3)
    S.bounds = (-X + .5, X - .5, Y0 + .5, Y1 - .7, .12, H - .7)
    S.key, S.rim, S.key_col, S.rim_col = .7, .9, (1, .97, .93), (.55, .92, 1)
    S.marks = dict(tengah=(0, 0), tabung=(0, 4.0), konsol=(-3.3, 1.5), sekering=(5.4, 4.3), kotak=(4.7, .2), pintu=(0, -5.4), kiri=(-3, -1), kanan=(3, -1))


# ------------------------------------------------------------------ 4. jungle road
def jalan(S, road=True):
    night = _outdoor(S)
    c = S.coll
    K.terrain(c, M.ground("#4C8A36", "#5F9C3C", "#366F2C", scale=.35, bump=.5) if not night else M.ground("#3F7A38", "#50893C", "#2C5F2A", scale=.35, bump=.5), flat=9, amp=2.2, seed=7,
              fn=lambda x, y, h: h * min(1, max(0, (abs(x) - 5.5) / 9)) + max(0, abs(x) - 7) * .06)
    K.mountains(c, 50, 150, 40, seed=9)
    if road:
        b = Builder("road")
        b.box(M.ground("#4E5257", "#5A5F64", "#3C4044", scale=1.2, rough=.62, bump=.25, wet=.35), (0, 0, -.06), (5.2, 118, .10), b=.01, seg=1)
        dash, edge, curb = M.plastic("#F4C430", .45, .1), M.plastic("#E9E6DA", .45, .1), M.plastic("#8D9298", .45, .1)
        for i in range(40):
            b.box(dash, (0, -57 + i * 2.9, .034), (.16, 1.5, .012), b=.003, seg=1)
        for s in (-1, 1):
            b.box(edge, (s * 2.30, 0, .034), (.10, 118, .012), b=.003, seg=1); b.box(curb, (s * 2.72, 0, -.04), (.32, 118, .16), b=.02, seg=1)
        st = s_studs(1, 60)
        for s in (-1, 1):
            for k in range(6):
                b.add(st, curb, (s * 2.72, -48 + k * 60 * P, .12))
        b.done(c)
        for i, y in enumerate(range(-40, 50, 9)):
            s = 1 if i % 2 else -1
            K.lamp_post(c, (s * 3.3, y, 0), 3.9, "#2C3138", True, s * math.pi / 2, 420 if night else 0)
        K.fence_line(c, [(3.9, y) for y in range(-44, 46, 11)], 1.1, "#8A5E34")
        K.board(c, S.tex("sign", "awas"), 1.8, .66, (-3.8, 6.0, 1.5), .35, .15, legs=1.5)
        K.board(c, S.tex("sign", "arah"), 1.9, .66, (-3.9, -13.0, 1.5), .3, .15, legs=1.5)
        K.truck(c, (5.9, 21.0, .0), .12)
        K.jeep(c, (-4.9, 13.5, .05), .5)
    lim = 3.5 if road else 5.2
    av = lambda x, y: abs(x) < lim + 1.0 or (x > 3.4 and 17 < y < 26) or (-7.0 < x < -2 and 11 < y < 16) or (not road and math.hypot(x, y) < 7.0)
    f1, f2 = _greens()
    K.scatter(c, [K.tree_mesh(i) for i in range(4)], None, 90, (-17, 17, -42, 46), 31, lambda x, y: av(x, y) or abs(x) < 5.6, (1.5, 2.5))
    K.scatter(c, [K.palm_mesh(i) for i in range(3)], None, 26, (-11, 11, -40, 44), 32, av, (1.0, 1.6))
    K.scatter(c, [K.fern_mesh(i) for i in range(3)], f2, 150, (-10, 10, -38, 42), 33, av, (1.0, 2.0), tilt=.1)
    K.scatter(c, [K.tuft_mesh(i) for i in range(4)], f1, 300, (-8, 8, -34, 38), 34, lambda x, y: abs(x) < lim, (.8, 1.7))
    K.scatter(c, [K.rock_mesh(i) for i in range(3)], None, 22, (-9, 9, -38, 42), 35, av, (.6, 1.3))
    for i, col in enumerate(("#FF6FA8", "#FFFFFF", "#B06CFF")):
        K.scatter(c, [K.flower_mesh(col)], None, 14, (-7, 7, -24, 28), 40 + i, lambda x, y: abs(x) < lim, (.9, 1.6))
    if road:
        for i, (x, y, k) in enumerate(((4.9, -4.3, 1.5), (5.7, -4.0, 1.7), (6.5, -4.3, 1.5), (5.3, -3.6, 1.3), (6.1, -3.5, 1.4))):      # a bush far too small for a T-rex
            obj("semak", K.fern_mesh(i % 3, 11, .95, .32), f2, (x, y, 0), (0, 0, i), k, c)
    K.stud_plates(c, 50, (-8, 8, -30, 34), 6, ("#4C9136", "#5FA83C", "#3E7D30"), lambda x, y: abs(x) < lim + .4)
    _hills(S, 300, (30, 64), avoid=lambda x, y: abs(x) < 16)
    S.bounds = ((-3.3, 3.3) if road else (-9, 9)) + (-48, 52, .12, 14)
    S.marks = dict(tengah=(0, 0), semak=(5.0, -2.0), jip=(-4.9, 13.5), truk=(5.9, 21), ujung=(0, 30))


def hutan(S):
    """Jungle clearing: the road set without the road, with a pond and a fallen log."""
    jalan(S, road=False)
    c = S.coll
    b = Builder("clearing")
    b.add(s_cyl(2.6, .03, 48, .01), M.water(), (-1.5, 9.0, -.005))
    for i in range(20):
        a = math.tau * i / 20
        b.add(s_box(.55, .42, .20, .05), M.plastic(("#8C8F8C", "#76797A", "#A2A39B")[i % 3], .45, .1), (-1.5 + 2.75 * math.cos(a), 9.0 + 2.75 * math.sin(a), 0), (0, 0, a))
    lg = M.plastic("#7A5230", .5, .05)
    b.add(s_tube([(2.2, 3.0, .34), (5.4, 4.2, .40)], .34, 18), lg); b.add(s_tube([(3.4, 3.4, .6), (3.2, 3.5, 1.2)], [.10, .06], 8), lg)
    b.done(c)
    S.marks.update(kolam=(-1.5, 9), batang=(3.6, 3.4))


# ------------------------------------------------------------------ 5. visitor hall
def lobi(S):
    _indoor(S, "#2A2230", .45)
    c = S.coll
    X, Y0, Y1, H = 9.2, -8.6, 10.0, 7.0
    wd, dk, warm = M.wood("#A96F3C", "#73441F", .8, .35, "x"), M.plastic("#5B371C", .4, .2), M.brick_wall("#E3C9A0", "#D5B789", studs=False)
    b = Builder("hall")
    b.box(M.wood("#B37A45", "#7E4D27", .64, .22, "y"), (0, .7, -.1), (2 * X, Y1 - Y0, .1), b=.005, seg=1)
    b.box(M.tiles("#E9DCC0", "#BF8F57", .96, .16), (0, 1.0, .0), (4.4, 15.2, .016), b=.004, seg=1)
    for s in (-1, 1):
        b.box(M.plastic("#8E5A2C", .35, .25), (s * 2.28, 1.0, .0), (.18, 15.2, .03), b=.005, seg=1)
        b.box(warm, (s * (X + .1), .7, 0), (.2, Y1 - Y0, 1.3), b=.005, seg=1); b.box(warm, (s * (X + .1), .7, 4.9), (.2, Y1 - Y0, H - 4.9), b=.005, seg=1)
        for y in (-8.2, -4.6, -1.0, 2.6, 6.2, 9.8):
            b.box(dk, (s * (X + .02), y, 0), (.42, .46, H), b=.05)
        for z in (1.3, 4.8):
            b.box(dk, (s * (X + .02), .7, z), (.34, Y1 - Y0, .16), b=.03, seg=1)
    b.box(warm, (0, Y0 - .1, 0), (2 * X + .4, .2, H), b=.005, seg=1)
    for s in (-1, 1):                                                          # back wall around the entrance
        b.box(warm, (s * 6.1, Y1 + .1, 0), (6.2, .36, H), b=.005, seg=1); b.box(dk, (s * 3.1, Y1 - .05, 0), (.5, .7, 5.3), b=.06)
    b.box(warm, (0, Y1 + .1, 5.0), (6.2, .36, H - 5.0), b=.005, seg=1); b.box(dk, (0, Y1 - .05, 4.9), (6.7, .7, .5), b=.06)
    b.box(wd, (0, .7, H), (2 * X, Y1 - Y0, .14), b=.005, seg=1)
    for y in (-6.4, -2.8, .8, 4.4, 8.0):
        b.box(dk, (0, y, H - .42), (2 * X, .36, .42), b=.05)
    for s in (-1, 1):                                                          # side galleries
        b.box(wd, (s * (X - 1.15), .7, 3.05), (2.3, Y1 - Y0, .18), b=.02, seg=1); b.box(dk, (s * (X - 2.3), .7, 2.95), (.16, Y1 - Y0, .36), b=.03, seg=1)
        for i in range(26):
            b.cyl(M.metal("#F0B93A", .25), (s * (X - 2.3), Y0 + .5 + i * .72, 3.3), .026, .78, seg=8)
        b.box(dk, (s * (X - 2.3), .7, 4.06), (.12, Y1 - Y0, .09), b=.02, seg=1)
    b.done(c)
    for s in (-1, 1):
        for y in (-5.2, .8, 6.8):
            K.column(c, (s * 4.9, y, 0), H - .4, .36)
        for i, y in enumerate((-6.4, -2.8, .8, 4.4, 8.0)):
            g = obj("win", soup_mesh("winc", s_card(3.1, 3.4), [M.screen(S.tex("window", "jendela"), .75)], weighted=False), coll=c)
            g.matrix_world = T((s * (X + .03), y, 1.42)) @ RZ(-s * math.pi / 2)
    wall = [M.plastic(q, .38, .15) for q in ("#E3C9A0", "#D5B789", "#C9A877", "#EAD6B4")]
    S.objs["tembok"] = K.brickwall_block(c, 5.7, 4.9, wall, (0, Y1 - .05, 0), 0, 4)
    K.skeleton(c, (6.0, 2.2, 0), .32, .80)
    K.stanchions(c, [(3.9, -2.0), (3.9, .2), (3.9, 2.4), (3.9, 4.6), (4.3, 6.4)])
    K.stanchions(c, [(-3.2, -5.6), (-3.2, -3.9), (-3.2, -2.2)])
    for i, (x, y, k) in enumerate(((-7.3, -5.2, "tulang"), (-7.3, -2.4, "telur"), (-7.3, .4, "amber"), (7.3, -5.4, "telur"))):
        K.showcase(c, (x, y, 0), k, 0)
    d = Builder("desk")
    d.box(M.wood("#8E5A2C", "#5B371C", .5, .3, "z"), (0, 0, 0), (3.6, .9, 1.02), b=.05); d.box(M.plastic("#3A2413", .25, .4), (0, -.03, 1.02), (3.8, 1.1, .10), b=.03)
    d.box(M.plastic("#1C8C86", .3, .3), (0, -.47, .12), (3.3, .05, .16), b=.01)
    d.cyl(M.metal("#F0B93A", .2), (1.1, -.1, 1.12), .09, .05).sph(M.metal("#F0B93A", .2), (1.1, -.1, 1.18), .07)
    d.done(c, (-6.0, 6.6, 0), (0, 0, .35))
    K.board(c, S.tex("sign", "gedung"), 2.7, .74, tuple(T((-6.0, 6.6, .22)) @ RZ(.35) @ Vector((0, -.60, 0))), .35, .2)
    for i, (x, y, p) in enumerate(((-2.55, 5.6, "rex"), (2.55, 5.6, "trike"), (-2.55, -1.6, "raptor"), (2.55, -1.6, "rex"))):
        K.banner(c, S.tex("poster", p), (x * 1.02, y, 6.45), 1.2, 2.3)
    K.board(c, S.tex("poster", "cari"), 1.0, 1.4, (-5.2, Y1 - .18, 1.3), 0, 0)
    f1, f2 = _greens()
    for i, (x, y) in enumerate(((-8.3, 9.0), (8.3, 9.0), (-8.3, -7.8), (8.3, -7.8), (-4.0, 9.0), (4.0, 9.0))):
        pt = Builder("pot"); pt.add(s_lathe([(0, 0), (.30, 0), (.42, .52), (.45, .54), (.45, .60), (0, .55)], 24), M.plastic("#1C8C86", .3, .3)); pt.done(c, (x, y, 0))
        obj("potplant", K.fern_mesh(i % 3, 11, 1.2, .34), f2, (x, y, .5), (0, 0, i), 1.15, c)
    hang = Builder("hangers")
    bulb = M.emit("#FFD28A", 11.0)
    for x in (-2.0, 2.0):
        for y in (-4.6, -.9, 2.7, 6.3):
            hang.cyl(dk, (x, y, 5.35), .022, 1.3, seg=8); hang.add(s_lathe([(.06, .22), (.30, 0), (.28, -.01), (.05, .19)], 26), M.metal("#F0B93A", .25), (x, y, 5.18)); hang.sph(bulb, (x, y, 5.20), .12)
    hang.done(c)
    for i, y in enumerate((-4.5, 1.0, 6.4)):
        S.light(f"hangat{i}", "AREA", (0, y, 6.3), 330, (1, .80, .54), 5.5, (0, 0, 0), 3.6)
    for s in (-1, 1):
        S.light(f"jendela{s}", "AREA", (s * 8.9, .8, 3.0), 190, (.50, .66, 1), 15, look=(0, .8, 1.0), size_y=3.2)
        S.light(f"alarm{s}", "POINT", (s * 7.6, 8.4, 5.2), 0, (1, .10, .06), .3)
    nb = Builder("outside"); nb.box(M.emit("#1B3A6B", .9), (0, 20, -1), (26, .1, 14), b=.01, seg=1); nb.box(M.ground("#3F7A38", "#50893C", "#2C5F2A"), (0, 15.2, -.12), (26, 10, .1), b=.01, seg=1); nb.done(c)
    for i in range(9):
        obj("lt", K.tree_mesh(i % 4), None, (-8 + i * 2.0, 15 + (i * 37 % 4), 0), (0, 0, i), 1.7, c)
    S.light("luar", "AREA", (0, 14.0, 8.5), 1200, (.50, .68, 1), 7, look=(0, 9.0, 1.5))
    S.bounds = (-X + .5, X - .5, Y0 + .5, Y1 - .6, .12, H - .6)
    S.key, S.rim, S.key_col, S.rim_col = .75, 1.1, (1, .92, .80), (.62, .78, 1)
    S.marks = dict(tengah=(0, 0), pintu=(0, 9.4), pojok=(0, -6.6), kerangka=(6, 2.2), meja=(-5.4, 5.4))


# ------------------------------------------------------------------ 6. thieves' hideout
def sarang(S):
    _indoor(S, "#0C0E18", .5)
    c = S.coll
    X, Y0, Y1, H = 4.4, -3.8, 4.2, 3.9
    wl, fl, dk = M.wood("#7A4F2C", "#4A2D16", .52, .5, "z"), M.wood("#6B4526", "#3E2612", .5, .45, "x"), M.plastic("#33251A", .5, .05)
    b = Builder("shack")
    b.box(fl, (0, .2, -.1), (2 * X, Y1 - Y0, .1), b=.005, seg=1)
    for s in (-1, 1):
        b.box(wl, (s * (X + .1), .2, 0), (.2, Y1 - Y0, H), b=.005, seg=1)
    b.box(wl, (0, Y0 - .1, 0), (2 * X, .2, H), b=.005, seg=1)
    b.box(wl, (-2.6, Y1 + .1, 0), (3.6, .2, H), b=.005, seg=1); b.box(wl, (3.1, Y1 + .1, 0), (2.6, .2, H), b=.005, seg=1)
    b.box(wl, (.5, Y1 + .1, 0), (2.7, .2, 1.3), b=.005, seg=1); b.box(wl, (.5, Y1 + .1, 2.9), (2.7, .2, 1.0), b=.005, seg=1)
    for x in (-.78, .5, 1.78):
        b.box(dk, (x, Y1, 1.25), (.13, .24, 1.75), b=.02)
    for z in (1.24, 2.05, 2.86):
        b.box(dk, (.5, Y1, z), (2.7, .24, .12), b=.02)
    b.box(wl, (0, .2, H), (2 * X, Y1 - Y0, .1), b=.005, seg=1)
    for y in (-2.4, .2, 2.8):
        b.box(dk, (0, y, H - .30), (2 * X, .26, .30), b=.03)
    for s in (-1, 1):
        for y in (-3.6, .2, 4.0):
            b.box(dk, (s * (X - .06), y, 0), (.26, .28, H), b=.03)
    b.box(M.emit("#1D3D78", 1.1), (.5, 9, -1), (20, .1, 10), b=.01, seg=1)
    tb = M.plastic("#8A5A30", .45, .1)
    b.box(tb, (0, .9, .78), (2.2, 1.2, .12), b=.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(tb, (sx * .95, .9 + sy * .48, 0), (.14, .14, .8), b=.02)
    b.done(c)
    for i in range(6):
        obj("lt", K.tree_mesh(i % 4), None, (-4 + i * 1.9, 7.2, -.5), (0, 0, i), 1.3, c)
    for x, y, z, r, k in ((-3.5, 3.2, 0, .1, 1.1), (-2.5, 3.4, 0, -.15, 1), (-3.2, 3.3, 1.0, .5, .9), (3.5, 3.3, 0, .2, 1.1), (3.6, 2.3, 0, -.1, .9), (3.5, 3.1, 1.0, .7, .8), (-3.7, -2.6, 0, .3, 1.1)):
        obj("crate", K.crate_mesh(), None, (x, y, z), (0, 0, r), k, c)
    for x, y, q in ((-3.7, 1.9, "#8C2F2A"), (3.7, 1.2, "#2F6FB5"), (3.6, -2.9, "#35C759")):
        obj("barrel", K.barrel_mesh(q), None, (x, y, 0), (0, 0, 0), 1, c)
    K.shelf(c, (-4.1, .2, 0), math.pi / 2, 9, 2.0, 2.4, True)
    K.board(c, S.tex("poster", "cari"), .95, 1.34, (-1.9, Y1 - .12, 1.45), 0, 0, "#3E2612", .04)
    K.board(c, S.tex("screen", "peta"), 1.5, .94, (3.05, Y1 - .12, 1.7), 0, .35, "#3E2612", .04)
    sk = Builder("sacks")
    for i, (x, y) in enumerate(((2.6, -2.9), (2.0, -3.1), (-2.7, -3.1))):
        sk.add(s_lathe([(0, 0), (.36, .02), (.42, .22), (.34, .48), (.12, .60), (.14, .66), (.18, .72), (0, .70)], 20), M.plastic("#B79B6B", .8, 0), (x, y, 0), (.05 * i, .08, 0))
    sk.done(c)
    gb, lid = K.gold_box("kotak_maling", c, (0, .9, .90), .0)
    S.objs.update(kotak=gb, tutup=lid)
    lamp = Builder("bulb")
    lamp.cyl(M.plastic("#15161A", .5), (0, 0, .30), .014, 1.2, seg=6).add(s_lathe([(.05, .26), (.34, 0), (.32, -.01), (.04, .23)], 26), M.plastic("#2F5D46", .35, .2), (0, 0, 0)).sph(M.emit("#FFC46B", 16.0), (0, 0, .03), .10)
    S.objs["lampu"] = lamp.done(c, (0, .7, 2.5))
    S.light("lampu", "SPOT", (0, .7, 2.36), 620, (1, .74, .42), .10, look=(0, .7, 0)); S.lights["lampu"].data.spot_size = 2.5; S.lights["lampu"].data.spot_blend = .6
    S.light("lampu_isi", "POINT", (0, .2, 2.1), 95, (1, .72, .42), .5)
    S.light("bulan", "AREA", (.5, 5.6, 3.2), 260, (.45, .64, 1), 3.0, look=(.2, 0, .6))
    S.light("kotak", "POINT", (0, .86, 1.35), 0, (1, .80, .30), .12)
    S.bounds = (-X + .45, X - .45, Y0 + .4, Y1 - .5, .12, H - .5)
    S.key, S.rim, S.key_col, S.rim_col = .55, 1.1, (1, .86, .70), (.48, .70, 1)
    S.marks = dict(tengah=(0, -.6), meja=(0, .9), kiri=(-1.2, .7), kanan=(1.2, .7))


# ------------------------------------------------------------------ 7. control room, 8. harbour
def kontrol(S):
    _indoor(S, "#0A1420", .5)
    c = S.coll
    X, Y0, Y1, H = 5.2, -4.2, 4.4, 4.0
    wl, dk, tr = M.panel("#3A4A58", .45, (1.92, 1.28)), M.plastic("#1E262E", .4, .15), M.plastic("#55616B", .4, .2)
    b = Builder("ctrl")
    b.box(M.tiles("#3A444E", "#313A43", .96, .2), (0, .1, -.1), (2 * X, Y1 - Y0, .1), b=.005, seg=1)
    for s in (-1, 1):
        b.box(wl, (s * (X + .1), .1, 0), (.2, Y1 - Y0, H), b=.005, seg=1)
    b.box(wl, (0, Y0 - .1, 0), (2 * X, .2, H), b=.005, seg=1); b.box(wl, (0, Y1 + .1, 0), (2 * X, .2, H), b=.005, seg=1); b.box(dk, (0, .1, H), (2 * X, Y1 - Y0, .1), b=.005, seg=1)
    b.box(tr, (0, 2.6, 0), (6.6, .9, .82), b=.05); b.box(dk, (0, 2.5, .82), (6.9, 1.1, .09), b=.03)
    rng = np.random.default_rng(3)
    for i in range(44):
        q = ("#FF4B4B", "#4BE07A", "#FFD23F", "#45B8FF")[int(rng.integers(4))]
        b.cyl(M.emit(q, 2.5), (-3.1 + (i % 22) * .295, 2.15 + (i // 22) * .16, .91), .035, .035, seg=10)
    b.done(c)
    for i, k in enumerate(("cctv", "peta", "cctv", "grafik", "bahaya", "dna")):
        K.board(c, S.tex("screen", k), 1.9, 1.18, (-2.15 + (i % 3) * 2.15, Y1 - .25, 1.25 + (i // 3) * 1.34), 0, 1.5, "#12181E", .10)
    for s in (-1, 1):
        K.shelf(c, (s * 4.9, 1.6, 0), -s * math.pi / 2, 4 + s, 2.2, 2.7, False)
        S.light(f"alarm{s}", "POINT", (s * 4.4, 3.4, 3.4), 0, (1, .10, .06), .3)
    K.board(c, S.tex("sign", "kontrol"), 2.4, .7, (0, Y0 + .16, 2.9), math.pi, .6)
    S.light("layar", "AREA", (0, 3.9, 2.4), 210, (.42, .86, 1), 6, look=(0, -1, 1.1), size_y=2.4); S.light("atas", "AREA", (0, -.8, 3.8), 90, (.65, .82, 1), 5, (0, 0, 0), 3)
    S.bounds = (-X + .5, X - .5, Y0 + .5, Y1 - .9, .12, H - .5)
    S.key, S.rim, S.key_col, S.rim_col = .7, 1.3, (.85, .94, 1), (.35, .85, 1)
    S.marks = dict(tengah=(0, 0), meja=(0, 1.6), kiri=(-2, .6), kanan=(2, .6))


def dermaga(S):
    night = _outdoor(S)
    c = S.coll
    b = Builder("pier")
    b.add(s_cyl(190, .02, 96, .005), M.water("#1B7F9E" if not night else "#0C2F52"), (0, 60, -1.25))
    pl, dk = M.wood("#A97B4A", "#72502B", .46, .55, "x"), M.plastic("#4E3620", .5, .05)
    b.box(pl, (0, 3, -.16), (11, 26, .16), b=.02, seg=1)
    for x in (-5.3, 0, 5.3):
        for y in range(-9, 17, 5):
            b.cyl(dk, (x, y, -3), .28, 3.5 if x else 2.8, seg=14)
    hull, wht, red = M.plastic("#27557F", .35, .25), M.plastic("#EFEDE4", .35, .25), M.plastic("#C93A2E", .35, .25)
    b.add(loft_hull(), hull, (0, 24, -1.6)); b.box(wht, (-5.5, 24.5, 1.5), (4.0, 4.0, 2.8), b=.08); b.box(M.glass("#9CD3EE", .5), (-5.5, 22.47, 3.0), (3.5, .05, .8), b=.01); b.cyl(red, (-6.4, 25.4, 4.3), .6, 1.9, seg=26)
    for i, (x, q) in enumerate(((1.0, "#D8392F"), (4.6, "#F2B632"), (8.2, "#2F8F6E"))):
        b.box(M.panel(q, .4, (.4, 2.6), .04), (x, 24.4, 1.5), (3.3, 3.2, 2.2), b=.05)
    b.box(M.panel("#E8722C", .4, (.4, 2.6), .04), (-4.0, 11.5, 0), (2.6, 4.4, 2.3), b=.05); b.box(M.panel("#3C7DD9", .4, (.4, 2.6), .04), (4.0, 12.0, 0), (2.6, 4.4, 2.3), b=.05)
    b.done(c)
    for x, y, z, r, k in ((-4.3, 4.5, 0, .1, 1.2), (-4.4, 5.6, 0, .4, 1), (-4.3, 5.0, 1.07, .2, .9), (4.4, 3.2, 0, -.2, 1.2), (4.5, -2.5, 0, .3, 1), (-4.5, -4.0, 0, .2, 1.1)):
        obj("crate", K.crate_mesh(), None, (x, y, z), (0, 0, r), k, c)
    for x, y, q in ((4.6, 4.5, "#2F6FB5"), (4.0, 4.9, "#D8392F"), (-4.7, -2.6, "#F2B632")):
        obj("barrel", K.barrel_mesh(q), None, (x, y, 0), (0, 0, 0), 1, c)
    K.board(c, S.tex("sign", "dermaga"), 2.8, .8, (-3.2, 9.0, 1.7), .15, .2, legs=1.7)
    for x, y in ((-5.1, 0), (5.1, 7.5), (5.1, -7)):
        K.lamp_post(c, (x, y, 0), 3.2, "#2C3138", True, math.pi / 2 if x < 0 else -math.pi / 2, 260 if S.waktu != "siang" else 0)
    K.mountains(c, 90, 190, 42, seed=12, gap=(math.pi / 2, 2.6))
    S.bounds = (-5.2, 5.2, -9, 15, .12, 14)
    S.marks = dict(tengah=(0, 0), kapal=(0, 15), kiri=(-2.5, 1), kanan=(2.5, 1))


def loft_hull():
    rows = []
    for t in np.linspace(0, 1, 15):
        w = 2.5 * min(1, (1 - abs(2 * t - 1) ** 5) + .05)
        rows.append((-11 + 22 * t, w, 2.6 + 1.1 * abs(2 * t - 1) ** 3))
    v, f = [], []
    for x, w, h in rows:
        v += [(x, -w, h), (x, -w * .8, .2), (x, 0, 0), (x, w * .8, .2), (x, w, h)]
    for i in range(14):
        for j in range(4):
            a = i * 5 + j
            f.append((a, a + 1, a + 6, a + 5))
        f.append((i * 5 + 4, i * 5, i * 5 + 5, i * 5 + 9))
    f += [(0, 4, 3, 2, 1), (70, 71, 72, 73, 74)]
    return Soup(v, [k for q in f for k in q], [len(q) for q in f])


SETS = dict(alun=alun, kandang=kandang, lab=lab, jalan=jalan, hutan=hutan, lobi=lobi, sarang=sarang, kontrol=kontrol, dermaga=dermaga)
INDOOR = {"lab", "lobi", "sarang", "kontrol"}

# textures each location asks for: (painter, key) -> arguments for tex.py
SIGNS = {
    "gate": ("PULAU BRIK", dict(bg="#0F8A6B", grad="#0B5D4E", sub="Rumah Para Dinosaurus")),
    "bakso": ("BAKSO PURBA", dict(bg="#C9302A", fg="#FFF3D0", h=320, sub="Semangkuk 15 ribu")),
    "es": ("ES TEH ZAMAN ES", dict(bg="#1C8C86", fg="#FFF3D0", h=320, sub="Dingin sejak 65 juta tahun lalu")),
    "kandang": ("KANDANG RAPTOR", dict(bg="#1B2A3C", h=284, stripes=True)),
    "awas": ("AWAS DINO!", dict(bg="#F2B632", fg="#1A1A1A", edge="#1A1A1A", h=374)),
    "arah": ("KANDANG 500 M", dict(bg="#0F6B4E", h=356)),
    "rahasia": ("LAB RAHASIA", dict(bg="#1B2A3C", h=320)),
    "gedung": ("GEDUNG PENGUNJUNG", dict(bg="#0F8A6B", grad="#0B5D4E", h=280)),
    "kontrol": ("RUANG KONTROL", dict(bg="#1B2A3C", h=300)),
    "dermaga": ("DERMAGA KELUAR", dict(bg="#C9302A", fg="#FFFFFF", h=292, sub="Angka di bawah 10 naik di sini")),
}


def build_set(name, tex, waktu="siang"):
    S = Stage(name, tex, waktu)
    SETS[name](S)
    return S
