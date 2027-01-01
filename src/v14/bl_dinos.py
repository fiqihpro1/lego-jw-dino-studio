"""V14 dinosaurs: lofted, skinned molded bodies with toy joints, expressive eyes, lids, brows and jaws.

Built at hip height 1 and scaled by the cast entry. Forward is +Y.
"""
from __future__ import annotations

import math

import numpy as np
from mathutils import Matrix, Vector

from . import bl_mats as M
from .bl_core import (Rig, Soup, aim_matrix, chain_weights, collection, loft, molded, obj, s_box, s_cyl, s_lathe, s_sphere, s_stud,
                      s_torus, s_tube, side_uv, soup_join, soup_mesh, spine_s)
from .cast_db import dino

# rows: y, z, half width, half up, half down
SPINES = {
    "raptor": dict(rows=[(-2.15, 1.20, .010, .010, .010), (-1.70, 1.10, .042, .046, .042), (-1.20, 1.03, .080, .085, .082), (-.72, 1.00, .135, .135, .145),
                         (-.28, 1.00, .205, .195, .215), (.05, 1.01, .240, .215, .265), (.38, 1.02, .235, .200, .285), (.66, 1.09, .200, .180, .255),
                         (.86, 1.25, .150, .145, .175), (.97, 1.45, .120, .118, .125), (1.05, 1.64, .112, .110, .112), (1.10, 1.74, .085, .085, .085)],
                   tail=(4, 3, 2, 1), chest=6, neck=(8, 9), head=10),
    "trex": dict(rows=[(-1.95, 1.16, .012, .012, .012), (-1.50, 1.07, .058, .062, .058), (-1.02, 1.01, .118, .125, .125), (-.56, 1.01, .190, .185, .205),
                       (-.15, 1.03, .268, .245, .300), (.15, 1.05, .300, .265, .355), (.48, 1.10, .285, .245, .360), (.74, 1.21, .240, .220, .290),
                       (.90, 1.37, .200, .195, .220), (1.00, 1.52, .180, .175, .185), (1.06, 1.63, .160, .155, .160), (1.10, 1.70, .12, .12, .12)],
                 tail=(4, 3, 2, 1), chest=6, neck=(8, 9), head=10),
    "trike": dict(rows=[(-1.72, .62, .012, .012, .012), (-1.35, .68, .062, .062, .062), (-.95, .78, .135, .135, .140), (-.55, .92, .280, .240, .310),
                        (-.12, 1.02, .405, .320, .440), (.34, 1.03, .430, .330, .470), (.72, .98, .385, .300, .420), (1.00, .94, .280, .250, .300),
                        (1.18, .95, .220, .205, .220), (1.30, .97, .185, .180, .180), (1.38, .98, .12, .12, .12)],
                  tail=(3, 2, 1), chest=6, neck=(7, 8), head=9),
    "stego": dict(rows=[(-1.95, 1.02, .012, .012, .012), (-1.55, .98, .055, .055, .055), (-1.10, 1.00, .110, .115, .120), (-.66, 1.08, .215, .215, .260),
                        (-.20, 1.16, .330, .300, .420), (.22, 1.10, .345, .300, .440), (.60, .93, .285, .240, .340), (.90, .78, .185, .170, .200),
                        (1.12, .72, .130, .125, .130), (1.28, .71, .112, .108, .108), (1.34, .71, .08, .08, .08)],
                  tail=(3, 2, 1), chest=6, neck=(7, 8), head=9),
    "ankylo": dict(rows=[(-1.75, .62, .050, .045, .045), (-1.40, .62, .062, .055, .055), (-1.02, .66, .110, .095, .100), (-.60, .74, .270, .190, .240),
                         (-.15, .80, .440, .260, .330), (.30, .80, .460, .265, .340), (.68, .76, .380, .230, .290), (.94, .74, .240, .180, .200),
                         (1.10, .75, .180, .160, .160), (1.22, .76, .150, .140, .140), (1.28, .76, .10, .10, .10)],
                   tail=(3, 2, 1), chest=6, neck=(7, 8), head=9),
    "brachio": dict(rows=[(-2.20, .46, .012, .012, .012), (-1.75, .60, .055, .055, .055), (-1.25, .78, .115, .120, .120), (-.72, .97, .235, .230, .270),
                          (-.20, 1.10, .385, .320, .430), (.28, 1.18, .410, .330, .470), (.68, 1.30, .310, .270, .360), (.95, 1.56, .190, .185, .210),
                          (1.14, 1.95, .140, .140, .145), (1.28, 2.42, .115, .115, .115), (1.40, 2.86, .100, .100, .100), (1.46, 3.02, .07, .07, .07)],
                    tail=(3, 2, 1), chest=5, neck=(6, 8), head=10),
}
SPINES["hibrida"] = SPINES["trex"]

# hip, knee, ankle, toe joints in (y, z); x is the lateral offset; r the thickness factor
LEGS = {
    "raptor": dict(hind=dict(x=.205, hip=(.00, .98), knee=(.27, .62), ankle=(-.12, .30), toe=(.07, .055), r=1.0, foot=.27)),
    "trex": dict(hind=dict(x=.285, hip=(.04, 1.00), knee=(.35, .60), ankle=(-.06, .29), toe=(.10, .075), r=1.55, foot=.31)),
    "trike": dict(hind=dict(x=.31, hip=(-.22, .86), knee=(-.06, .50), ankle=(-.26, .22), toe=(-.20, .06), r=1.40, foot=.15),
                  fore=dict(x=.30, hip=(.74, .82), knee=(.66, .48), ankle=(.72, .20), toe=(.76, .06), r=1.15, foot=.14)),
    "stego": dict(hind=dict(x=.25, hip=(-.20, 1.0), knee=(-.05, .58), ankle=(-.24, .25), toe=(-.18, .06), r=1.30, foot=.15),
                  fore=dict(x=.24, hip=(.62, .78), knee=(.55, .46), ankle=(.62, .19), toe=(.66, .06), r=1.05, foot=.13)),
    "ankylo": dict(hind=dict(x=.33, hip=(-.20, .66), knee=(-.08, .40), ankle=(-.24, .18), toe=(-.18, .055), r=1.15, foot=.14),
                   fore=dict(x=.33, hip=(.66, .64), knee=(.60, .38), ankle=(.66, .17), toe=(.70, .055), r=1.0, foot=.13)),
    "brachio": dict(hind=dict(x=.27, hip=(-.22, .98), knee=(-.12, .56), ankle=(-.22, .24), toe=(-.17, .07), r=1.35, foot=.14),
                    fore=dict(x=.27, hip=(.62, 1.10), knee=(.58, .62), ankle=(.62, .25), toe=(.66, .07), r=1.25, foot=.14)),
}
LEGS["hibrida"] = LEGS["trex"]

ARMS = {"raptor": dict(s=(.175, .68, 1.02), k=1.0), "trex": dict(s=(.225, .74, 1.02), k=.92), "hibrida": dict(s=(.235, .72, 1.02), k=1.5)}


class Actor:
    """Everything the animation layer needs to know about one built character."""

    def __init__(self, cid, kind, rig, size):
        self.id, self.kind, self.rig, self.size = cid, kind, rig, size
        self.face_node = None          # people: Mapping node of the face atlas
        self.eye_mat = None            # dinosaurs: animatable eye material
        self.legs = {}                 # dinosaurs: leg geometry for the IK
        self.height = 1.0              # head top in world units
        self.length = 1.0
        self.head_z = 1.0              # eye line in world units
        self.head_y = 0.0
        self.num = {}                  # floating number objects
        self.lid_open = 60.0
        self.eyes = {}


def _rows(d):
    sp = SPINES[d["jenis"]]
    r = [list(x) for x in sp["rows"]]
    t0, n0 = sp["tail"][0], sp["neck"][0]
    ty, by, bz = r[t0][0], r[n0][0], r[n0][1]
    for i, row in enumerate(r):
        if i < t0:
            row[0] = ty + (row[0] - ty) * d["tail"]
        if i > n0:
            row[0], row[1] = by + (row[0] - by) * d["neck"], bz + (row[1] - bz) * d["neck"]
        if i > 0:
            for k in (2, 3, 4):
                row[k] *= d["fat"]
    return r, sp


def _mouth(h, t):
    return h["smile"] * 0.085 * max(0.0, 1 - t) ** 2.2


UP = [(-.20, .30, .36), (-.12, .60, .68), (.00, .90, .93), (.14, 1.0, 1.02), (.28, 1.0, 1.0), (.42, .87, .83), (.56, .72, .65), (.70, .64, .56),
      (.84, .58, .50), (.94, .46, .40), (1.0, .24, .22), (1.015, .05, .06)]
LO = [(.00, .62, .45), (.10, .84, .92), (.28, .86, 1.0), (.50, .72, .86), (.70, .62, .76), (.86, .54, .64), (.95, .40, .44), (.985, .12, .16)]


def _w_at(tab, t, k):
    xs = [r[0] for r in tab]
    return float(np.interp(t, xs, [r[k] for r in tab]))


def build_head(a, d, rig, tx, coll, beak=False):
    h = d["head"]
    L, W, H, sn = h["L"], h["W"], h["H"], h["snout"]
    vox = L * 0.0125

    def sw(t):
        return 1 + (sn - 1) * max(0.0, min(1.0, (t - 0.36) / 0.3))
    up = [(t * L, _mouth(h, t) * L, w * W * sw(t) * (0.72 if beak and t > .7 else 1), top * H * sw(t), 0.030 * L) for t, w, top in UP]
    lo = [(t * L, _mouth(h, t) * L - .012 * L, w * W * sw(t) * .93 * (0.72 if beak and t > .7 else 1), 0.022 * L, dn * h["jaw"] * L) for t, w, dn in LO]
    parts = [loft(up, 40, 28, e=2.5)[0]]
    for s in (-1, 1):
        parts.append(s_sphere(1, 20, 12).moved(Matrix.Translation((s * W * .74, .25 * L, H * .88)) @ Matrix.Rotation(-.12, 4, "X") @ Matrix.Diagonal((.030 * h["brow"] + .012, .17 * L, .036 * h["brow"] + .014, 1))))
        if not beak:
            parts.append(s_sphere(1, 16, 10).moved(Matrix.Translation((s * W * .30 * sn, .90 * L, _w_at(UP, .90, 2) * H * sw(.9) * .86)) @ Matrix.Diagonal((W * .20, .060 * L, H * .12, 1))))
        parts.append(s_sphere(1, 16, 10).moved(Matrix.Translation((s * W * .66, .04 * L, H * .34)) @ Matrix.Diagonal((W * .36, .16 * L, H * .44, 1))))
    skull = side_uv(molded(f"{a.id}.skull", parts, vox, 5), -.25 * L, 1.10 * L, -.34 * L, .62 * L)
    skin = M.printed(tx["head"], d["top"], 0.27, 0.35, scales=0.0)
    rig.part("skull", skull, skin, "head")
    jaw = side_uv(molded(f"{a.id}.jawm", [loft(lo, 32, 24, e=2.5)[0]], vox, 3), -.25 * L, 1.10 * L, -.34 * L, .62 * L)
    jz = rig.joints["jaw"][1]
    hz = rig.joints["head"][1]
    rel = tuple(hz[i] - jz[i] for i in range(3))
    rig.part("jaw", jaw, skin, "jaw", rel)
    # mouth interior
    dark, pink, ivory = M.plastic("#6B1724", .45, .1), M.plastic("#E2707C", .35, .3), M.plastic("#FFF6DF", .25, .4)
    pal = [(r[0], r[1] - .016 * L, r[2] * .86, .016 * L, .018 * L) for r in up if 0 <= r[0] <= .97 * L]
    rig.part("palate", soup_mesh("palate", loft(pal, 20, 20, e=3)[0]), dark, "head")
    low = [(r[0], r[1] + .012 * L, r[2] * .82, .016 * L, .016 * L) for r in lo if .05 * L <= r[0] <= .96 * L]
    rig.part("gum", soup_mesh("gum", loft(low, 20, 20, e=3)[0]), dark, "jaw", rel)
    ton = [(t * L, _mouth(h, t) * L + .012 * L + b * L, w * W * sn, .030 * L, .02 * L) for t, w, b in ((.16, .16, 0), (.3, .42, .012), (.55, .40, .016), (.74, .30, .012), (.82, .06, 0))]
    rig.part("tongue", soup_mesh("tongue", loft(ton, 20, 16)[0]), pink, "jaw", rel)
    if h["teeth"] and not beak:
        T = h["tooth"]
        cone = s_lathe([(.50 * T, 0), (.47 * T, .35 * T), (.28 * T, .95 * T), (.10 * T, 1.45 * T), (0, 1.55 * T)], 12)
        ups, los = [], []
        n = h["teeth"]
        ts = np.linspace(.30, .955, n) if n > 3 else [.66, .80, .93]
        for i, t in enumerate(ts):
            big = (1.25 if i % 3 == 1 else 0.85) if n > 3 else (.7, 1.35, .8)[i]
            for s in (-1, 1):
                x = s * (_w_at(UP, t, 1) * W * sw(t) * .84)
                m = Matrix.Translation((x, t * L, _mouth(h, t) * L - .018 * L)) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Diagonal((big, big, big, 1))
                ups.append(cone.moved(m))
                if n > 3 and i < n - 1:
                    t2 = (t + ts[i + 1]) / 2
                    x2 = s * (_w_at(LO, t2, 1) * W * sw(t2) * .93 * .84)
                    los.append(cone.moved(Matrix.Translation((x2, t2 * L, _mouth(h, t2) * L - .004 * L)) @ Matrix.Diagonal((.8 * big, .8 * big, .8 * big, 1))))
        rig.part("teeth_up", soup_mesh("teeth", soup_join(ups)), ivory, "head")
        if los:
            rig.part("teeth_lo", soup_mesh("teeth", soup_join(los)), ivory, "jaw", rel)
    if not beak:
        for s in (-1, 1):                                            # nostrils
            p = Vector((s * W * .34 * sn, .925 * L, _w_at(UP, .92, 2) * H * sw(.9) * .93))
            rig.part("nostril", soup_mesh("nostril", s_sphere(1, 14, 8, .022 * L / .66, .030 * L / .66, .018 * L / .66)), M.flat("#1A1010", .5), "head", p)
    # ---- eyes
    r, t = h["eye_r"], h["eye_y"]
    ez = h["eye_z"]
    half = _w_at(UP, t, 1) * W * (1 - ez ** 2.5) ** (1 / 2.5)
    a.eye_mat = M.eye(d["eye"], pupil=d.get("pupil", .42), slit=d.get("slit", 2.4), uid=a.id)
    ball, ring = soup_mesh("eyeball", s_sphere(1, 32, 20)), soup_mesh("eyering", s_torus(1.0, .13, 36, 10))
    capz = [(math.sin(x) * 1.0, math.cos(x) * 1.0) for x in np.linspace(math.radians(100), 0, 12)]
    capz[-1] = (0, 1)
    lid = soup_mesh("lid", s_lathe([(.93 * math.sin(math.radians(100)), .93 * math.cos(math.radians(100)))] + capz, 30))
    browm = soup_mesh("brow", s_sphere(1, 20, 12))
    lidmat, rim = M.plastic(d["top2"], .28, .35), M.plastic(d["brow_col"], .35, .2)
    for s, side in ((-1, "L"), (1, "R")):
        f = math.radians(h["fwd"])
        e_f = Vector((s * math.cos(f), math.sin(f), .10)).normalized()
        c = Vector((s * (half - r * .40), t * L, _mouth(h, t) * L + ez * H))
        e_s = Vector((0, 0, 1)).cross(e_f).normalized()                # horizontal axis
        e_u = e_f.cross(e_s).normalized()
        R = Matrix((e_s, e_u, e_f)).transposed().to_4x4()              # local x, y, z = side, up, out
        jp = Vector(rig.joints[f"eye{side}"][1]) - Vector(hz)
        off = c - jp
        rig.part(f"eye{side}", ball, a.eye_mat, f"eye{side}", off, R.to_euler(), r)
        rig.part(f"rim{side}", ring, rim, "head", c + e_f * r * .22, R.to_euler(), r * .98)
        th = math.radians(100 + a.lid_open)                            # cap edge rests lid_open degrees above the gaze
        axis = (e_f * math.cos(th) + e_u * math.sin(th)).normalized()
        lm = aim_matrix((0, 0, 0), axis)
        rig.part(f"lid{side}", lid, lidmat, f"lid{side}", off, lm.to_euler(), r * 1.07)
        bp = c + e_u * r * 1.04 + e_f * r * .60
        rig.part(f"brow{side}", browm, rim, f"brow{side}", bp - (Vector(rig.joints[f"brow{side}"][1]) - Vector(hz)), R.to_euler(), (r * 1.05, r * .21, r * .26))
        a.eyes[side] = dict(f=e_f, u=e_u, s=e_s, r=r)
    return L, W, H


def _leg_part(rows, r, seg=20, rings=18):
    return soup_mesh("limb", loft([(y, z, w * r, u * r, dn * r) for y, z, w, u, dn in rows], rings, seg, e=2.3)[0])


def build_leg(a, d, rig, name, g, skin, claw, joint_mat, side, parent):
    """Adds joints' geometry for one leg; joints must already exist in the rig."""
    s = -1 if side == "L" else 1
    r = g["r"] * d["limb"]
    (hy, hz), (ky, kz), (ay, az), (ty, tz) = g["hip"], g["knee"], g["ankle"], g["toe"]

    def seg(p, q, prof, pad=.05):
        out = []
        for f, w, u, dn in prof:
            out.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, w, u, dn))
        return out
    th = seg((hy, hz), (ky, kz), [(-.34, .02, .03, .03), (-.22, .070, .115, .115), (0.0, .104, .172, .165), (.30, .106, .165, .150), (.62, .084, .116, .104), (.90, .066, .080, .076), (1.08, .058, .066, .066), (1.20, .02, .02, .02)])
    sh = seg((ky, kz), (ay, az), [(-.16, .02, .02, .02), (-.08, .056, .062, .062), (.08, .062, .084, .074), (.34, .058, .082, .066), (.66, .043, .054, .048), (.94, .042, .047, .047), (1.06, .038, .042, .042), (1.12, .015, .015, .015)])
    me = seg((ay, az), (ty, tz), [(-.16, .015, .015, .015), (-.08, .042, .046, .046), (.12, .044, .046, .046), (.55, .037, .037, .037), (.95, .044, .044, .048), (1.1, .04, .04, .04), (1.18, .015, .015, .015)])
    loc = {}
    for jn, rows, (jy, jz) in ((f"{name}1{side}", th, (hy, hz)), (f"{name}2{side}", sh, (ky, kz)), (f"{name}3{side}", me, (ay, az))):
        rr = [(y - jy, z - jz, w, u, dn) for y, z, w, u, dn in rows]
        rig.part(jn, _leg_part(rr, r), skin, jn)
        loc[jn] = (jy, jz)
    pin = soup_mesh("pin", soup_join([s_cyl(.060 * r, .035 * r, 24), s_box(.070 * r, .014 * r, .010 * r, .002).moved(Matrix.Translation((0, 0, .032 * r))), s_box(.014 * r, .070 * r, .010 * r, .002).moved(Matrix.Translation((0, 0, .032 * r)))]))
    for jn, off in ((f"{name}1{side}", .100 * r), (f"{name}2{side}", .054 * r)):
        rig.part("pin", pin, joint_mat, jn, (s * off, 0, 0), (0, s * math.pi / 2, 0), 1.0 if jn[-2] == "1" else .78)
    # foot
    fl, fj = g["foot"], f"{name}4{side}"
    toes, claws = [], []
    spread = (-24, 0, 24) if a.kind_family == "biped" else (-26, -9, 9, 26)
    for ang in spread:
        ln = fl * (1.0 if abs(ang) < 15 else .86)
        row = [(-.05, .000, .030, .030, .035), (.02, .004, .048, .044, .050), (ln * .5, -.004, .040, .034, .046), (ln * .85, -.014, .034, .026, .036), (ln, -.022, .014, .012, .016)]
        m = Matrix.Rotation(math.radians(-ang), 4, "Z")
        toes.append(loft([(y, z, w * r, u * r, dn * r if dn * r < tz * .98 else tz * .98) for y, z, w, u, dn in row], 14, 16)[0].moved(m))
        cl = s_tube([(0, ln * .86, -.006), (0, ln * 1.04, .004), (0, ln * 1.17, -.018), (0, ln * 1.25, -.045 if tz > .05 else -.03)], [.026 * r, .022 * r, .013 * r, .002], 10)
        claws.append(cl.moved(m))
    if a.kind_family == "biped":
        claws.append(s_tube([(-s * .050 * r, .03, .03), (-s * .060 * r, .09, .085), (-s * .060 * r, .15, .075), (-s * .060 * r, .175, .03)], [.024 * r, .020 * r, .012 * r, .002], 10))
    rig.part("toes", soup_mesh("toes", soup_join(toes)), skin, fj)
    rig.part("claws", soup_mesh("claws", soup_join(claws)), claw, fj)
    a.legs[name + side] = dict(hip=(s * g["x"], hy, hz), knee=(ky, kz), ankle=(ay, az), toe=(ty, tz), side=s, fore=name == "f")


def _arm(a, d, rig, g, skin, claw, joint_mat, side):
    s, k = (-1 if side == "L" else 1), g["k"]
    up = [(.02, .03, .02, .02, .02), (.01, .01, .046, .060, .056), (-.03, -.08, .042, .050, .046), (-.06, -.17, .034, .036, .036), (-.065, -.20, .012, .012, .012)]
    lo = [(-.02, .01, .012, .012, .012), (-.01, .005, .034, .036, .036), (.07, -.03, .032, .036, .034), (.16, -.07, .026, .028, .028), (.20, -.085, .024, .024, .024)]
    f = lambda rows: soup_mesh("arm", loft([tuple(v * k for v in r) for r in rows], 14, 16)[0])
    rig.part("armu", f(up), skin, f"arm1{side}")
    rig.part("arml", f(lo), skin, f"arm2{side}")
    rig.part("pin", soup_mesh("pin", s_cyl(.036 * k, .030 * k, 20)), joint_mat, f"arm1{side}", (s * .034 * k, 0, 0), (0, s * math.pi / 2, 0))
    cl = []
    for ang in (-20, 4, 26):
        cl.append(s_tube([(0, 0, 0), (0, .055 * k, .004), (0, .105 * k, -.018 * k), (0, .125 * k, -.052 * k)], [.017 * k, .015 * k, .010 * k, .002], 9)
                  .moved(Matrix.Translation((0, .19 * k, -.083 * k)) @ Matrix.Rotation(math.radians(ang), 4, "Z")))
    rig.part("claw", soup_mesh("claw", soup_join(cl)), claw, f"arm2{side}")


def _plate(w, h, t):
    """Stegosaur style back plate standing on z=0, thin along X."""
    pts = [(-.50, 0), (-.56, .30), (-.34, .66), (0, 1.0), (.34, .66), (.56, .30), (.50, 0)]
    out = []
    for f, k in ((-.5, .86), (-.30, 1.0), (.30, 1.0), (.5, .86)):
        out.append([(f * t, y * w * k, z * h * (k if z > .05 else 1)) for y, z in pts])
    n = len(pts)
    v = [p for ring in out for p in ring]
    fc = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(3) for j in range(n - 1)]
    fc = [q[::-1] for q in fc] + [tuple(range(n)), tuple(3 * n + j for j in range(n - 1, -1, -1))]
    return Soup(v, [i for q in fc for i in q], [len(q) for q in fc])


def _horn(length, r, bend=.25, seg=14):
    pts = [(0, bend * length * (t ** 1.8), length * t) for t in np.linspace(0, 1, 9)]
    return s_tube(pts, [r * (1 - t) ** .75 + .003 for t in np.linspace(0, 1, 9)], seg)


def build_dino(cid, tx, coll_parent=None):
    """tx: dict with 'body', 'head', 'limb' texture paths."""
    d = dino(cid.split("#")[0])
    kind = d["jenis"]
    coll = collection(f"act_{cid}", coll_parent)
    rows, sp = _rows(d)
    biped = kind in ("raptor", "trex", "hibrida")
    hip_y, hip_z = (LEGS[kind]["hind"]["hip"])
    P3 = lambda i: (0.0, rows[i][0], rows[i][1])
    joints = {"root": (None, (0, hip_y, hip_z))}
    prev = "root"
    for i, ri in enumerate(sp["tail"]):
        joints[f"tail{i + 1}"] = (prev, P3(ri))
        prev = f"tail{i + 1}"
    joints["chest"] = ("root", P3(sp["chest"]))
    joints["neck1"] = ("chest", P3(sp["neck"][0]))
    joints["neck2"] = ("neck1", P3(sp["neck"][1]))
    hj = P3(sp["head"])
    joints["head"] = ("neck2", hj)
    if "head" not in d or kind not in ("raptor", "trex", "hibrida"):
        d["head"] = {"trike": dict(L=.80, W=.225, H=.300, snout=.80, eye_r=.060, eye_y=.34, eye_z=.66, fwd=26, jaw=.13, smile=.5, teeth=0, tooth=.02, brow=1.2),
                     "stego": dict(L=.46, W=.115, H=.155, snout=1.0, eye_r=.046, eye_y=.36, eye_z=.64, fwd=32, jaw=.13, smile=.8, teeth=0, tooth=.02, brow=.7),
                     "ankylo": dict(L=.48, W=.165, H=.185, snout=1.0, eye_r=.050, eye_y=.36, eye_z=.62, fwd=36, jaw=.14, smile=.5, teeth=0, tooth=.02, brow=1.3),
                     "brachio": dict(L=.50, W=.125, H=.175, snout=1.08, eye_r=.054, eye_y=.32, eye_z=.66, fwd=34, jaw=.14, smile=.9, teeth=0, tooth=.02, brow=.7)}.get(kind, d.get("head"))
    h = d["head"]
    joints["jaw"] = ("head", (0, hj[1] + .05 * h["L"], hj[2] + _mouth(h, 0) * h["L"] - .02 * h["L"]))
    for side, s in (("L", -1), ("R", 1)):
        r, ez = h["eye_r"], h["eye_z"]
        half = _w_at(UP, h["eye_y"], 1) * h["W"] * (1 - ez ** 2.5) ** (1 / 2.5)
        c = (s * (half - r * .40), hj[1] + h["eye_y"] * h["L"], hj[2] + _mouth(h, h["eye_y"]) * h["L"] + ez * h["H"])
        for nm in ("eye", "lid", "brow"):
            joints[f"{nm}{side}"] = ("head", c)
    for nm, key in (("h", "hind"), ("f", "fore")):
        g = LEGS[kind].get(key)
        if not g:
            continue
        for side, s in (("L", -1), ("R", 1)):
            par = "root" if nm == "h" else "chest"
            for i, jn in enumerate(("hip", "knee", "ankle", "toe")):
                joints[f"{nm}{i + 1}{side}"] = (par, (s * g["x"], *g[jn]))
                par = f"{nm}{i + 1}{side}"
    if kind in ARMS:
        ax, ay, az = ARMS[kind]["s"]
        k = ARMS[kind]["k"]
        for side, s in (("L", -1), ("R", 1)):
            joints[f"arm1{side}"] = ("chest", (s * ax, ay, az))
            joints[f"arm2{side}"] = (f"arm1{side}", (s * (ax + .01), ay - .06 * k, az - .17 * k))
    rig = Rig(cid, joints, coll)
    for side in "LR":
        for nm in ("eye", "lid", "brow"):                              # these are animated around skewed axes
            rig.ob.pose.bones[nm + side].rotation_mode = "QUATERNION"
    a = Actor(cid, "dino", rig, d["size"])
    a.kind_family = "biped" if biped else "quad"
    a.spec = d
    a.lid_open = 62 if cid.startswith("piko") else 46
    # ---- body
    soup, sv, cen = loft(rows, 84, 36, e=2.3)
    me = soup_mesh(f"{cid}.body", soup)
    skin = M.printed(tx["body"], d["top"], .27, .35)
    body = obj(f"{cid}.body", me, skin, coll=coll)
    tails = [f"tail{i + 1}" for i in range(len(sp["tail"]))]
    names = tails[::-1] + ["root", "chest", "neck1", "neck2", "head"]
    bounds = [spine_s(rows, i) for i in sp["tail"][::-1]] + [spine_s(rows, i) for i in (sp["chest"], *sp["neck"], sp["head"])]
    rig.skin(body, chain_weights(sv, names, bounds))
    limb = M.printed(tx["limb"], d["top"], .27, .35)
    claw, pin = M.plastic(d["claw"], .25, .4), M.plastic(d["stripe"], .3, .3)
    for nm, key in (("h", "hind"), ("f", "fore")):
        if key in LEGS[kind]:
            for side in "LR":
                build_leg(a, d, rig, nm, LEGS[kind][key], limb, claw, pin, side, None)
    if kind in ARMS:
        for side in "LR":
            _arm(a, d, rig, ARMS[kind], limb, claw, pin, side)
    L, W, H = build_head(a, d, rig, tx, coll, beak=kind == "trike")
    # ---- surface helpers
    q = np.linspace(0, 1, len(cen))

    def back(ri, lift=0.0):
        """Point on the back line at control row ``ri`` (fractional), plus the local up vector."""
        s0 = np.interp(ri, range(len(rows)), [spine_s(rows, i) for i in range(len(rows))])
        c = np.array([np.interp(s0, q, cen[:, i]) for i in range(3)])
        t = np.array([np.interp(min(1, s0 + .01), q, cen[:, i]) - np.interp(max(0, s0 - .01), q, cen[:, i]) for i in range(3)])
        t /= np.linalg.norm(t)
        u = np.array([0, -t[2], t[1]])
        hu = np.interp(ri, range(len(rows)), [r[3] for r in rows])
        return Vector(c + u * (hu + lift)), Vector(u), Vector(t)

    def owner(ri):
        s0 = np.interp(ri, range(len(rows)), [spine_s(rows, i) for i in range(len(rows))])
        return names[int(np.searchsorted(bounds, s0))]

    def fix(nm, mesh, mat, ri, lift=0.0, sc=1.0, roll=0.0, x=0.0, lean=0.0):
        p, u, t = back(ri, lift)
        jn = owner(ri)
        R = Matrix((Vector((1, 0, 0)), t, u)).transposed().to_4x4() @ Matrix.Rotation(roll, 4, "Y") @ Matrix.Rotation(lean, 4, "X")
        rig.part(nm, mesh, mat, jn, p + Vector((x, 0, 0)) - Vector(joints[jn][1]), R.to_euler(), sc)
    stud = soup_mesh("stud", s_stud(.060, .040, 22))
    studmat = M.plastic(d["top2"], .25, .4)
    if kind not in ("stego", "hibrida", "ankylo"):
        for ri in np.linspace(sp["chest"] - 1.9, sp["chest"] + .55, 4):
            fix("stud", stud, studmat, ri, -.006)
    # ---- collar with a light
    ni = {"trike": sp["neck"][1] - .1, "brachio": sp["neck"][1] + .6}.get(kind, sp["neck"][1] + .25)
    p, u, t = back(ni)
    rw, ru, rd = (np.interp(ni, range(len(rows)), [r[k] for r in rows]) for k in (2, 3, 4))
    c = p - u * ru
    rel = soup.v - np.array(c)                                          # measure the real neck section
    near = np.abs(rel @ np.array(t)) < .035
    hu = rel[near] @ np.array(u)
    near2 = np.abs(hu) < .45
    ru, rd, rw = float(hu[near2].max()), float(-hu[near2].min()), float(np.abs(rel[near][near2][:, 0]).max())
    jn = owner(ni)
    R = Matrix((Vector((1, 0, 0)), -u, t)).transposed().to_4x4()          # right-handed: x, belly, neck axis
    off = c - Vector(joints[jn][1])
    rig.part("collar", soup_mesh("collar", s_torus(1.0, .13, 40, 12).moved(Matrix.Diagonal((rw * 1.01, (ru + rd) / 2 * 1.01, (rw + ru) / 2 * 1.35, 1)))), M.plastic("#23262E", .35, .3), jn, off + Vector(u) * (ru - rd) / 2, R.to_euler())
    tag = s_box(rw * .72, rw * .55, rw * .22, rw * .05)
    a.tag_mat = M.emit("#FFFFFF", 3.0, name=f"tag_{cid}")
    bp = c - u * rd * 1.10
    Rt = Matrix((Vector((1, 0, 0)), Vector(t), Vector(u))).transposed().to_4x4()
    rig.part("tag", soup_mesh("tag", tag), M.plastic("#FFD23F", .25, .4), jn, bp - Vector(joints[jn][1]) + Vector(t) * rw * .05 - Vector(u) * rw * .22, Rt.to_euler())
    rig.part("taglight", soup_mesh("taglight", s_cyl(rw * .17, rw * .10, 20)), a.tag_mat, jn, bp - Vector(joints[jn][1]) + Vector(t) * rw * .30 - Vector(u) * rw * .11, aim_matrix((0, 0, 0), t).to_euler())
    # ---- species extras
    bone = M.plastic("#F3E6C6", .28, .35)
    if d.get("crest") == "jambul":
        cm = M.plastic(d["stripe"], .28, .35)
        for i, (y, zf, ln, r) in enumerate(((.20, 1.00, .17, .038), (.06, 1.00, .21, .046), (-.08, .86, .17, .040))):
            feather = loft([(0, 0, r * .5, r * .5, r * .5), (-.02, ln * .35, r * .8, r, r), (-.08, ln * .75, r * .62, r * .72, r * .72), (-.16, ln * 1.05, r * .1, r * .1, r * .1)], 16, 16)[0]
            rig.part("jambul", soup_mesh("jambul", feather), cm, "crest" if "crest" in joints else "head", (0, y * L, H * zf - .03))
    if kind == "trike":
        horn = soup_mesh("horn", _horn(.50, .058, .30))
        for s in (-1, 1):
            rig.part("horn", horn, bone, "head", (s * W * .62, .24 * L, H * .90), (-.62, s * .10, 0))
        rig.part("nosehorn", soup_mesh("nosehorn", _horn(.20, .052, .2)), bone, "head", (0, .80 * L, H * .44), (-.35, 0, 0))
        hook = loft([(.80 * L, H * .18, W * .42, H * .26, H * .20), (.95 * L, H * .14, W * .36, H * .26, H * .22), (1.06 * L, H * .02, W * .20, H * .20, H * .22), (1.09 * L, -H * .16, W * .05, H * .05, H * .05)], 14, 18)[0]
        rig.part("beak", soup_mesh("beak", hook), M.plastic("#3B2A22", .3, .3), "head")
        n = 13
        fr = [(.57 * math.cos(math.pi * (-.10 + 1.20 * i / (n - 1))), .20 + .50 * math.sin(math.pi * (-.10 + 1.20 * i / (n - 1)))) for i in range(n)]
        lean = Matrix.Translation((0, -.10, 0)) @ Matrix.Rotation(.42, 4, "X")
        shield = s_sphere(1, 36, 20).moved(lean @ Matrix.Translation((0, 0, .20)) @ Matrix.Diagonal((.57, .060, .50, 1)))
        frill = molded("frill", [shield, s_sphere(1, 20, 12).moved(Matrix.Diagonal((.22, .20, .22, 1)))] + [s_sphere(.062, 14, 9).moved(lean @ Matrix.Translation((x, 0, z))) for x, z in fr], .014, 5)
        rig.part("frill", frill, M.plastic(d["top2"], .28, .35), "head", (0, .06 * L, H * .42))
        for x, z in fr[1:-1:2]:
            rig.part("frilldot", soup_mesh("frilldot", s_sphere(.055, 16, 10, 1, .4, 1)), M.plastic("#F7C548", .28, .35), "head", Vector((0, .06 * L, H * .42)) + (lean @ Vector((x * .74, .052, .20 + (z - .20) * .74))), (.42, 0, 0))
    if kind in ("stego", "hibrida"):
        pm = M.plastic(d.get("plate", "#F29A2E" if kind == "stego" else "#F03C96"), .28, .4)
        n = 9 if kind == "stego" else 8
        for i, ri in enumerate(np.linspace(1.6, sp["neck"][0] + .2, n)):
            k = math.sin(math.pi * (i + .9) / (n + .8))
            pl = soup_mesh("plate", _plate(.20 + .18 * k, .14 + .34 * k, .050))
            fix("plate", pl, pm, ri, -.03, 1.0, (.16 if i % 2 else -.16), (.045 if i % 2 else -.045))
    if kind in ("stego", "ankylo", "hibrida"):
        t_end = joints[tails[-1]][1]
        if kind == "stego":
            for s in (-1, 1):
                for y in (-.28, -.10):
                    rig.part("thag", soup_mesh("thag", _horn(.36, .040, .1)), bone, tails[-1], (s * .03, y, .02), (.5, s * 1.15, 0))
        else:
            k = 1.0 if kind == "ankylo" else 1.15
            tip = Vector((0, rows[0][0], rows[0][1])) - Vector(t_end)
            club = molded("club", [s_sphere(.15 * k, 20, 12, 1.0, 1.0, .78).moved(Matrix.Translation((s * .10 * k, .02, 0))) for s in (-1, 1)] + [s_sphere(.13 * k, 20, 12, 1.0, 1.0, .85).moved(Matrix.Translation((0, -.10 * k, 0)))], .014, 4)
            rig.part("club", club, M.plastic(d["claw"] if kind == "ankylo" else d["stripe"], .28, .35), tails[-1], tip)
            for an in range(0, 360, 60):
                q3 = math.radians(an)
                rig.part("clubspike", soup_mesh("clubspike", _horn(.11 * k, .030 * k, 0)), bone, tails[-1], tip + Vector((.19 * k * math.cos(q3), -.03 + .17 * k * math.sin(q3), 0)), aim_matrix((0, 0, 0), (math.cos(q3), math.sin(q3), .1)).to_euler())
    if kind == "ankylo":
        arm = M.plastic(d["top2"], .3, .3)
        for i, ri in enumerate(np.linspace(2.4, sp["neck"][0] + .1, 8)):
            w = np.interp(ri, range(len(rows)), [r[2] for r in rows])
            for xf in (-.62, -.2, .2, .62):
                p, u, t = back(ri)
                zc = -.26 * xf * xf
                fix("scute", soup_mesh("scute", s_lathe([(.075, 0), (.060, .035), (.028, .070), (0, .082)], 12)), bone if abs(xf) > .5 else arm, ri, zc * .8 - .02, 1.0, xf * 1.0, xf * w)
            for s in (-1, 1):
                p, u, t = back(ri)
                jn = owner(ri)
                hu = np.interp(ri, range(len(rows)), [r[3] for r in rows])
                rig.part("sidespike", soup_mesh("sidespike", _horn(.20, .045, .1)), bone, jn, p - u * hu + Vector((s * w * .96, 0, .02)) - Vector(joints[jn][1]), (0, s * 1.45, 0))
    if kind == "hibrida":
        horn = soup_mesh("horn", _horn(.36, .052, .38))
        for s in (-1, 1):
            rig.part("horn", horn, bone, "head", (s * W * .70, .10 * L, H * .92), (.10, s * .30, 0))
            for i, (y, ln) in enumerate(((.00, .20), (-.10, .16))):
                rig.part("spike", soup_mesh("spike", _horn(ln, .034, .2)), bone, "head", (s * W * .86, y * L, H * (.60 - .22 * i)), (.55, s * 1.0, 0))
        rig.part("nosehorn", soup_mesh("nosehorn", _horn(.15, .046, .25)), bone, "head", (0, .82 * L, _w_at(UP, .82, 2) * H * .98), (-.1, 0, 0))
        for i, ri in enumerate((7.3, 7.9, 8.6, 9.3)):
            for s in (-1, 1):
                w = np.interp(ri, range(len(rows)), [r[2] for r in rows])
                hu = np.interp(ri, range(len(rows)), [r[3] for r in rows])
                p, u, t = back(ri)
                jn = owner(ri)
                rig.part("neckspike", soup_mesh("neckspike", _horn(.17, .036, .1)), bone, jn, p - u * hu * .55 + Vector((s * w * .88, 0, 0)) - Vector(joints[jn][1]), (.5, s * 1.05, 0))
    rig.ob.scale = (d["size"],) * 3
    a.height = (hj[2] + H * 1.05 + (.16 if d.get("crest") else 0)) * d["size"]
    a.head_z = (hj[2] + H * .5) * d["size"]
    a.head_y = (hj[1] + L * .45) * d["size"]
    a.head_len = L * d["size"]
    a.length = (rows[-1][0] + L - rows[0][0]) * d["size"]
    a.hip_z = hip_z
    a.joints = joints
    return a
