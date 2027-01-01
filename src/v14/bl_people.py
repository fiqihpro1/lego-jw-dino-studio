"""V14 brick people: blocky toy figures with printed moods, molded hair, hats and bendable elbows."""
from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix

from . import bl_mats as M
from .bl_core import (Rig, Soup, collection, loft, molded, s_box, s_cyl, s_lathe, s_sphere, s_stud, s_torus, s_tube, soup_join,
                      soup_mesh, _mesh_cache)
from .bl_dinos import Actor
from .cast_db import FACE_COLS, FACE_ROWS, person

LEG_H, HIP_H, TOR_H, HEAD_R, HEAD_H = .62, .14, .56, .235, .43


def _cached(key, fn):
    m = _mesh_cache.get(key)
    if m is None:
        m = _mesh_cache[key] = fn()
    return m


def _rounded_ring(r, e, seg):
    th = math.tau * np.arange(seg) / seg
    c, s = np.cos(th), np.sin(th)
    return np.stack([r * np.sign(c) * np.abs(c) ** (2 / e), r * np.sign(s) * np.abs(s) ** (2 / e)], 1), th


def head_mesh():
    """Squircle toy head; front half is mapped to one face tile."""
    seg, e = 56, 3.0
    b = .085
    prof = [(HEAD_R - b + b * math.sin(a), b - b * math.cos(a)) for a in np.linspace(0, math.pi / 2, 6)]
    prof += [(HEAD_R - b + b * math.cos(a), HEAD_H - b + b * math.sin(a)) for a in np.linspace(0, math.pi / 2, 6)]
    v, uv = [], []
    W = HEAD_R * 1.02
    for r, z in prof:
        ring, th = _rounded_ring(r, e, seg)
        for (x, y), t in zip(ring, th):
            v.append((x, y, z))
            front = math.sin(t) > -.05
            uv.append(((-x / W * .5 + .5) if front else 0.002, (z / HEAD_H) if front else .998))
    n = len(prof)
    f = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n - 1) for j in range(seg)]
    f += [tuple(range(seg - 1, -1, -1)), tuple((n - 1) * seg + k for k in range(seg))]
    uv = np.array(uv)
    li = [i for q in f for i in q]
    luv = uv[li]
    k = 0
    for q in f:                                                       # back and cap faces must not sample the print
        m = len(q)
        if m > 4 or any(uv[i][0] < .01 for i in q):
            luv[k:k + m] = (0.002, .998)
        k += m
    return soup_mesh("head", Soup(v, li, [len(q) for q in f], luv))


def torso_mesh():
    w0, w1, d0, d1, h = .335, .262, .175, .165, TOR_H
    s = s_box(1, 1, 1, .045, 3)
    v = s.v.copy()
    t = np.clip(v[:, 2:3], 0, 1)
    v[:, 0:1] *= 2 * (w0 + (w1 - w0) * t)
    v[:, 1:2] *= 2 * (d0 + (d1 - d0) * t)
    v[:, 2:3] *= h
    s = Soup(v, s.li, s.lt)
    uv = np.zeros((len(s.li), 2), np.float32)
    k = 0
    for n in s.lt:
        idx = s.li[k:k + n]
        front = v[idx, 1].mean() > .10
        uv[k:k + n] = np.stack([-v[idx, 0] / .68 + .5, v[idx, 2] / .58], 1) if front else (2, 2)
        k += n
    s.uv = uv
    return soup_mesh("torso", s)


def _arm(r0, r1, ln):
    pr = [(0, .02 + r0 * .2)] + [(r0 * math.cos(a), r0 * .55 * math.sin(a)) for a in np.linspace(math.pi / 2, 0, 5)][1:]
    pr += [(r0 * .98, -ln * .4), (r1, -ln * .92)] + [(r1 * math.cos(a), -ln * .98 - r1 * .6 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 5)]
    pr[-1] = (0, pr[-1][1])
    pr = pr[::-1]
    return soup_mesh("arm", s_lathe([(max(0, r), z) for r, z in pr], 22))


def hand_mesh():
    c = s_torus(.060, .026, 20, 10, arc=math.radians(262)).moved(Matrix.Translation((0, 0, -.088)) @ Matrix.Rotation(math.radians(-41), 4, "Y") @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(math.radians(-90), 4, "Z") @ Matrix.Diagonal((1, 1, 2.0, 1)))
    c2 = s_torus(.060, .026, 20, 10, arc=math.radians(262)).moved(Matrix.Translation((0, 0, -.090)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(math.radians(-90 + 49), 4, "Z") @ Matrix.Diagonal((1, 1, 2.1, 1)))
    return soup_mesh("hand", soup_join([s_cyl(.040, .07, 16, .008).moved(Matrix.Translation((0, 0, -.045))), c2]))


# ------------------------------------------------------------------ hair and hats (head space: z=0 chin, head top at HEAD_H)
def _blobs(pts):
    return [s_sphere(1, 16, 10).moved(Matrix.Translation(p) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Diagonal((*r, 1))) for p, r, rx, rz in pts]


def _cap_shell(z0=.20, r=.262, top=.50, front=.34):
    """Helmet-like base: covers back and top, hairline at ``front`` height on the face side."""
    out = []
    for i in range(18):
        a = math.tau * i / 18
        y = math.sin(a)
        low = front if y > .25 else (z0 if y < -.1 else z0 + (front - z0) * (y + .1) / .35)
        out.append(((math.cos(a) * r * .86, math.sin(a) * r * .86, (low + top) / 2), (.075, .075, (top - low) / 2 + .015), 0, 0))
    out.append(((0, -.01, top - .06), (r * .93, r * .93, .095), 0, 0))
    return out


def hair_mesh(kind):
    rng = np.random.default_rng(3)
    b = _cap_shell()
    if kind == "messy":
        for i in range(26):
            a, k = rng.uniform(0, math.tau), rng.uniform(.25, 1)
            x, y = .22 * k * math.cos(a), .22 * k * math.sin(a)
            b.append(((x, y, .47 + .05 * (1 - k) + rng.uniform(0, .03)), (.055, .105, .045), rng.uniform(.2, .8), rng.uniform(-.9, .9)))
        for i, x in enumerate((-.16, -.06, .05, .15)):
            b.append(((x, .235, .395 - .02 * (i % 2)), (.060, .040, .075), -.35, .2 * (-1) ** i))
    elif kind == "spiky":
        for i in range(20):
            a, k = i * 2.4, math.sqrt((i + .5) / 20)
            b.append(((.20 * k * math.cos(a), .20 * k * math.sin(a), .50), (.045, .045, .125), -.5 * k * math.sin(a), 0))
    elif kind == "side":
        b += [((-.05, .10, .50), (.20, .17, .065), .10, .35), ((.14, .06, .475), (.12, .19, .060), 0, -.3), ((-.17, .20, .41), (.085, .05, .07), -.3, .5), ((0, -.16, .40), (.22, .11, .14), 0, 0)]
    elif kind == "bob":
        for s in (-1, 1):
            b += [((s * .225, .02, .24), (.065, .16, .20), 0, 0), ((s * .17, .17, .37), (.095, .07, .09), -.2, s * .5)]
        b += [((0, -.19, .22), (.22, .085, .22), 0, 0), ((-.07, .20, .42), (.14, .06, .065), -.2, .3)]
    elif kind == "bun":
        b += [((0, -.13, .60), (.115, .115, .105), 0, 0), ((-.09, .17, .43), (.13, .075, .060), -.2, .4), ((.10, .17, .43), (.12, .075, .060), -.2, -.4)]
    elif kind == "pony":
        b += [((-.08, .18, .42), (.15, .07, .065), -.2, .35), ((0, -.27, .42), (.065, .065, .060), 0, 0), ((0, -.33, .28), (.085, .075, .17), .25, 0), ((0, -.31, .12), (.055, .05, .10), -.15, 0)]
    elif kind == "curly":
        for i in range(46):
            a, k = i * 2.39996, math.sqrt((i + .5) / 46)
            z = .53 - .26 * k ** 3
            y = .25 * k * math.sin(a)
            if y > .17 and z < .40:
                continue
            b.append(((.255 * k * math.cos(a), y, z), (.062, .062, .058), 0, 0))
    elif kind == "wild":
        for i in range(30):
            a = i * 2.39996
            k = .55 + .45 * (i % 5) / 4
            ca, sa = math.cos(a), math.sin(a)
            if sa > .55:
                continue
            b.append(((.27 * k * ca, .25 * k * sa - .02, .40 + .11 * (1 - k) + rng.uniform(-.06, .05)), (.060, .145, .055), rng.uniform(.25, .75), a - math.pi / 2))
    return molded("hair_" + kind, _blobs(b), .0115, 3, .5)


def _sweep(prof, seg=40, e=3.0, squash=1.0):
    """Squircle lathe for hats, profile of (r, z)."""
    v = []
    for r, z in prof:
        ring, _ = _rounded_ring(max(r, 1e-4), e, seg)
        v += [(x, y * squash, z) for x, y in ring]
    n = len(prof)
    f = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n - 1) for j in range(seg)]
    return Soup(v, [i for q in f for i in q], [4] * len(f))


def add_hat(rig, p, coll):
    hat, col = p.get("hat"), p.get("hat_col", "#333333")
    if not hat:
        return
    m = M.plastic(col, .32, .3)
    dark = M.plastic("#1C1E24", .3, .35)
    add = lambda nm, soup, mat, loc=(0, 0, 0), rot=(0, 0, 0): rig.part(nm, soup if hasattr(soup, "vertices") else soup_mesh(nm, soup), mat, "head", loc, rot)
    if hat == "bandana":
        add("bandana", _sweep([(.284, .325), (.294, .337), (.294, .392), (.284, .405)]), m)
        add("knot", soup_join([s_sphere(1, 12, 8, .045, .04, .035), s_sphere(1, 12, 8, .030, .035, .11).moved(Matrix.Translation((-.05, -.03, -.09)) @ Matrix.Rotation(.35, 4, "Y")), s_sphere(1, 12, 8, .030, .035, .10).moved(Matrix.Translation((.05, -.03, -.08)) @ Matrix.Rotation(-.35, 4, "Y"))]), m, (.10, -.305, .365))
    elif hat == "cap":
        add("cap", _sweep([(.263, .335), (.268, .36), (.262, .45), (.225, .515), (.14, .55), (.0, .557)]), m)
        brim = loft([(-.02, .02, .18, .012, .012), (.08, .018, .20, .013, .012), (.19, .004, .165, .012, .012), (.245, -.008, .09, .009, .009), (.26, -.012, .01, .004, .004)], 14, 24)[0]
        add("brim", brim, m, (0, .20, .35))
        add("button", s_sphere(.022, 12, 8), m, (0, 0, .562))
    elif hat == "beanie":
        add("beanie", _sweep([(.262, .37), (.266, .44), (.252, .51), (.215, .57), (.15, .615), (.07, .637), (.0, .64)]), m)
        add("cuff", _sweep([(.256, .318), (.276, .322), (.290, .340), (.293, .370), (.286, .398), (.264, .410)]), M.plastic(col, .5, .1))
        add("pom", s_sphere(.050, 14, 9), m, (0, 0, .655))
    elif hat == "helm":
        add("helm", _sweep([(.268, .20), (.290, .22), (.296, .42), (.262, .53), (.16, .585), (.0, .60)]), m)
        add("visor", loft([(-.005, -.06, .235, .02, .02), (.0, .0, .252, .05, .05), (.02, .06, .245, .05, .05)], 6, 30)[0], M.glass("#BFE6FF", .35), (0, .262, .40), (0, 0, 0))
        add("rail", s_box(.07, .44, .03, .012), dark, (0, -.01, .575))
        add("lamp", s_cyl(.035, .05, 16), M.emit("#CFF3FF", 5.0), (0, .20, .56), (-math.pi / 2, 0, 0))
    elif hat == "hardhat":
        add("hardhat", _sweep([(.268, .33), (.274, .36), (.262, .47), (.21, .545), (.11, .58), (.0, .585)]), m)
        add("brim", _sweep([(.262, .325), (.325, .322), (.327, .335), (.262, .35)]), m)
        add("ridge", s_box(.055, .40, .05, .02), m, (0, 0, .555))
    elif hat == "fedora":
        add("crown", _sweep([(.262, .36), (.262, .40), (.235, .52), (.20, .585), (.10, .575), (.0, .555)], squash=1.05), m)
        add("brim", _sweep([(.25, .345), (.36, .350), (.42, .375), (.422, .387), (.36, .366), (.25, .37)]), m)
        add("band", _sweep([(.264, .365), (.270, .37), (.262, .415), (.256, .42)], squash=1.05), dark)
    elif hat == "straw":
        add("crown", _sweep([(.262, .36), (.255, .47), (.21, .54), (.0, .55)]), M.plastic("#E6C66A", .55, .05))
        add("brim", _sweep([(.25, .345), (.44, .335), (.445, .35), (.25, .37)]), M.plastic("#E6C66A", .55, .05))
        add("band", _sweep([(.266, .365), (.270, .37), (.266, .415), (.258, .42)]), m)
    elif hat == "chef":
        add("band", _sweep([(.262, .36), (.268, .37), (.268, .48), (.262, .49)]), m)
        puff = molded("puff", _blobs([((.13 * math.cos(a), .13 * math.sin(a), .575), (.125, .125, .10), 0, 0) for a in np.linspace(0, math.tau, 8)[:-1]] + [((0, 0, .60), (.17, .17, .09), 0, 0)]), .014, 4)
        add("puff", puff, m)
    elif hat == "goggles":
        add("strap", _sweep([(.285, .375), (.292, .38), (.292, .415), (.285, .42)]), dark)
        for s in (-1, 1):
            add("gring", s_torus(.070, .020, 26, 10), M.metal("#C9A24B", .25), (s * .092, .275, .415), (math.pi / 2 - .35, 0, 0))
            add("glens", s_cyl(.066, .02, 24), M.plastic("#58C7E8", .06, .8), (s * .092, .262, .410), (-math.pi / 2 - .35, 0, 0))
    elif hat == "hijab":
        sh = [((0, -.03, .34), (.275, .265, .25), 0, 0), ((0, -.06, .12), (.285, .235, .20), 0, 0), ((0, .02, -.02), (.285, .215, .115), 0, 0), ((.06, .15, -.055), (.19, .085, .085), .2, .2)]
        shell = molded("hijabraw", _blobs(sh), .012, 4)
        rig.part("hijab", _carve_face(shell), m, "head")
        add("under", _sweep([(.246, .385), (.252, .40), (.246, .43)]), M.plastic("#0F5E64", .5, .1))
        add("pin", s_sphere(.020, 12, 8), M.metal("#F2C14E", .2), (.10, .235, .0))


def _carve_face(me):
    """Push the front opening of a hood back so the printed face stays visible."""
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y, z = co.T
    inside = ((x / .205) ** 2 + ((z - .215) / .195) ** 2)
    hit = (y > .02) & (inside < 1.0)
    edge = np.clip((1 - inside) / .18, 0, 1)
    co[:, 1] = np.where(hit, y * (1 - edge) + edge * .06, y)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    return me


# ------------------------------------------------------------------ figure
def build_person(cid, tx, coll_parent=None):
    """tx: dict with 'face' and 'torso' texture paths."""
    base = cid.split("#")[0]
    p = person(base)
    coll = collection(f"act_{cid}", coll_parent)
    lh = LEG_H * (.58 if p["short"] else 1.0)
    hz = lh + HIP_H
    sx = p["wide"]
    joints = {"root": (None, (0, 0, 0)), "hips": ("root", (0, 0, hz)), "torso": ("hips", (0, 0, hz)), "head": ("torso", (0, 0, hz + TOR_H + .03))}
    for s, side in ((-1, "L"), (1, "R")):                              # seen from the figure's own front: R is +X
        joints[f"leg{side}"] = ("hips", (s * .165 * sx, 0, lh + .03))
        joints[f"arm{side}"] = ("torso", (s * .315 * sx, 0, hz + TOR_H * .84))
        joints[f"fore{side}"] = (f"arm{side}", (s * .375 * sx, .01, hz + TOR_H * .84 - .24))
        joints[f"hand{side}"] = (f"fore{side}", (s * .385 * sx, .03, hz + TOR_H * .84 - .44))
    rig = Rig(cid, joints, coll)
    a = Actor(cid, "orang", rig, .86 if p["kid"] else 1.0)
    a.spec = p
    legm, shoe, skin, slv, hnd = (M.plastic(p[k]) for k in ("leg", "shoe", "skin", "sleeve", "hand"))
    hipm = _cached(("hip", sx), lambda: soup_mesh("hip", soup_join([s_box(.66 * sx, .345, HIP_H - .012, .03, 2), s_cyl(.075, .66 * sx, 18).moved(Matrix.Translation((-.33 * sx, 0, .035)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))])))
    rig.part("hip", hipm, M.plastic(p["shoe"] if p["print"] in ("field", "vest") else p["leg"]), "hips", (0, 0, -HIP_H + .006))
    legmesh = _cached(("leg", lh, sx), lambda: soup_mesh("leg", soup_join([s_box(.315 * sx, .335, lh - .10, .028, 2).moved(Matrix.Translation((0, 0, .10))), s_cyl(.168, .290 * sx, 26, .02).moved(Matrix.Translation((-.145 * sx, 0, lh - .03)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))])))
    shoemesh = _cached(("shoe", sx), lambda: soup_mesh("shoe", s_box(.322 * sx, .40, .125, .030, 2).moved(Matrix.Translation((0, .032, 0)))))
    for side in "LR":
        rig.part(f"leg{side}", legmesh, legm, f"leg{side}", (0, 0, -lh - .03))
        rig.part(f"shoe{side}", shoemesh, shoe, f"leg{side}", (0, 0, -lh - .03))
    tor = _cached("torso", torso_mesh)
    rig.part("torso", tor, M.printed(tx["torso"], p["top"]), "torso", (0, 0, .004), (0, 0, 0), (sx, 1.0 if sx == 1 else 1.22, 1))
    rig.part("neck", _cached("neck", lambda: soup_mesh("neck", s_cyl(.10, .08, 20))), skin, "torso", (0, 0, TOR_H - .02))
    up, lo = _cached("armu", lambda: _arm(.090, .074, .25)), _cached("arml", lambda: _arm(.076, .062, .21))
    hand = _cached("hand", hand_mesh)
    for s, side in ((-1, "L"), (1, "R")):
        rig.part(f"armu{side}", up, slv, f"arm{side}", (0, 0, 0), (0, -s * .24, 0))
        rig.part(f"arml{side}", lo, slv, f"fore{side}", (0, 0, 0), (.08, -s * .05, 0))
        rig.part(f"hand{side}", hand, hnd, f"hand{side}", (0, 0, .03), (.10, 0, 0))
    hm = _cached("head", head_mesh)
    fm = M.face(tx["face"], p["skin"], FACE_COLS, FACE_ROWS, cid)
    a.face_node = fm
    rig.part("head", hm, fm, "head", (0, 0, .004))
    rig.part("hstud", _cached("hstud", lambda: soup_mesh("hstud", s_stud(.115, .055, 24))), skin, "head", (0, 0, HEAD_H))
    if p.get("hair"):
        hk = p["hair"]
        if p.get("hat") in ("cap", "straw", "fedora", "hijab", "chef"):
            hk = None
        if hk:
            rig.part("hair", _cached(("hair", hk), lambda: hair_mesh(hk)), M.plastic(p["hair_col"], .30, .45), "head")
        elif p.get("hat") != "hijab":
            rig.part("hairback", _cached("hairback", lambda: molded("hairback", _blobs([((math.cos(q) * .215, math.sin(q) * .215, .28), (.060, .060, .11), 0, 0) for q in np.linspace(math.pi * .96, math.pi * 2.04, 11)]), .012, 3)), M.plastic(p["hair_col"], .30, .45), "head")
    add_hat(rig, p, coll)
    if p.get("glasses"):
        g = M.plastic(p["glasses"], .2, .5)
        soups = [s_torus(.078, .012, 26, 8).moved(Matrix.Translation((s * .094, .250, .235)) @ Matrix.Rotation(math.pi / 2, 4, "X")) for s in (-1, 1)]
        soups += [s_tube([(-.022, .255, .245), (0, .262, .250), (.022, .255, .245)], .011, 8)]
        soups += [s_tube([(s * .17, .248, .245), (s * .242, .17, .25), (s * .246, .0, .25)], .010, 8) for s in (-1, 1)]
        rig.part("glasses", soup_mesh("glasses", soup_join(soups)), g, "head")
    rig.ob.scale = (a.size,) * 3
    a.leg_h, a.hip_z = lh, hz
    a.height = (hz + TOR_H + HEAD_H + .14) * a.size
    a.head_z = (hz + TOR_H + .03 + HEAD_H * .5) * a.size
    a.head_y, a.head_len, a.length = .1 * a.size, .5 * a.size, .7 * a.size
    a.joints = joints
    a.kind_family = "orang"
    return a


def prop_duck():
    """Rubber duck, the emotional support toy. Returns list of (mesh, material)."""
    body = molded("duck", _blobs([((0, 0, .11), (.12, .15, .095), 0, 0), ((0, -.13, .155), (.05, .065, .045), .6, 0), ((0, .085, .235), (.083, .083, .080), 0, 0), ((0, .06, .17), (.07, .07, .06), 0, 0), ((.095, -.02, .125), (.035, .085, .05), -.25, 0), ((-.095, -.02, .125), (.035, .085, .05), -.25, 0)]), .0075, 4)
    beak = soup_mesh("duckbeak", soup_join([s_sphere(1, 16, 9, .042, .050, .015).moved(Matrix.Translation((0, .165, .232))), s_sphere(1, 16, 9, .036, .040, .012).moved(Matrix.Translation((0, .158, .214)))]))
    eyes = soup_mesh("duckeye", soup_join([s_sphere(.016, 12, 8).moved(Matrix.Translation((s * .052, .142, .262))) for s in (-1, 1)]))
    return [(body, M.plastic("#FFD21F", .22, .5)), (beak, M.plastic("#F2701D", .25, .4)), (eyes, M.plastic("#111111", .1, .6))]
