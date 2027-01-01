"""V14 acting engine. Vectorised over the frames of a shot; nobody ever stands still.

Layers: root path -> gait with foot IK -> living idle -> actions -> look-at -> moods, blinks, speech.
Angles are radians about the joint's rest axes (x = pitch, y = roll, z = yaw); forward +Y, up +Z.
"""
from __future__ import annotations

import math

import numpy as np

from .bl_core import bake
from .cast_db import FACE_COLS, FACE_ROWS, MOODS

PARK = (0.0, 0.0, -300.0)


# ------------------------------------------------------------------ small math
def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def env(t, a, b, i=.14, o=.16):
    return ease((t - a) / max(i, 1e-3)) * ease((b - t) / max(o, 1e-3))


def wob(t, seed, f=1.0):
    """Smooth pseudo noise in about -1..1."""
    r = np.random.default_rng(int(seed) % 100003)
    p, k = r.uniform(0, math.tau, 4), r.uniform(.8, 1.25, 4)
    return (np.sin(math.tau * f * .53 * k[0] * t + p[0]) + .7 * np.sin(math.tau * f * 1.0 * k[1] * t + p[1]) + .45 * np.sin(math.tau * f * 1.9 * k[2] * t + p[2])) / 2.15


def saccade(t, seed, rate=1.3, snap=.10):
    """Bird-like head targets: quick turns, short holds."""
    r = np.random.default_rng(int(seed) % 100003)
    T = float(t[-1]) + 2
    times = np.concatenate(([-1.0], np.cumsum(r.uniform(.55, 1.5, int(T * rate) + 6) / rate) - .6))
    vals = r.uniform(-1, 1, len(times))
    vals[1::2] *= .55
    out = np.full(len(t), vals[0])
    for k in range(1, len(times)):
        out = out + (vals[k] - vals[k - 1]) * ease((t - times[k]) / snap)
    return out


def smooth(a, n):
    """Centered moving average that keeps the ends."""
    n = int(n)
    if n < 2 or len(a) < 3:
        return a
    k = min(n, len(a))
    pad = np.concatenate([np.repeat(a[:1], k, 0), a, np.repeat(a[-1:], k, 0)])
    ker = np.ones(k) / k
    if pad.ndim == 1:
        return np.convolve(pad, ker, "same")[k:-k]
    return np.stack([np.convolve(pad[:, i], ker, "same")[k:-k] for i in range(pad.shape[1])], 1)


def eul(r):
    """(n,3) XYZ euler -> (n,3,3) with R = Rz Ry Rx."""
    cx, cy, cz = np.cos(r).T
    sx, sy, sz = np.sin(r).T
    m = np.empty((len(r), 3, 3))
    m[:, 0, 0], m[:, 0, 1], m[:, 0, 2] = cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx
    m[:, 1, 0], m[:, 1, 1], m[:, 1, 2] = sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx
    m[:, 2, 0], m[:, 2, 1], m[:, 2, 2] = -sy, cy * sx, cy * cx
    return m


def qaxis(axis, ang):
    h = np.asarray(ang) / 2
    a = np.asarray(axis, float)
    return np.stack([np.cos(h), *(a[i] * np.sin(h) for i in range(3))], -1)


def qmul(a, b):
    w1, x1, y1, z1 = np.moveaxis(a, -1, 0)
    w2, x2, y2, z2 = np.moveaxis(b, -1, 0)
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], -1)


def qmat(q):
    w, x, y, z = np.moveaxis(q, -1, 0)
    m = np.empty((len(w), 3, 3))
    m[:, 0, 0], m[:, 0, 1], m[:, 0, 2] = 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)
    m[:, 1, 0], m[:, 1, 1], m[:, 1, 2] = 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)
    m[:, 2, 0], m[:, 2, 1], m[:, 2, 2] = 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)
    return m


def _hash(*a):
    h = 7
    for s in a:
        for ch in str(s):
            h = (h * 131 + ord(ch)) % 1000003
    return h


# ------------------------------------------------------------------ root path
class Path:
    """World position and heading of one actor over a shot."""

    def __init__(self, t, pts, z=0.0, window=None, ease_io=(0, 0), heading=None):
        n = len(t)
        pts = np.asarray(pts, float).reshape(-1, 2)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1) if len(pts) > 1 else np.array([0.0])
        self.total = float(seg.sum())
        dur = float(t[-1]) + (t[1] - t[0] if n > 1 else .03)
        a, b = window or (0, dur)
        u = np.clip((t - a) / max(b - a, 1e-3), 0, 1)
        ei, eo = ease_io
        if ei and eo:
            u = ease(u)
        elif ei:
            u = u ** 1.8
        elif eo:
            u = 1 - (1 - u) ** 1.8
        self.pos = np.zeros((n, 3))
        self.pos[:, 2] = z
        if self.total < 1e-4:
            self.pos[:, :2] = pts[0]
            self.v = np.zeros(n)
            tan = None
        else:
            cum = np.concatenate(([0], np.cumsum(seg))) / self.total
            dense = np.linspace(0, 1, 160)
            xy = np.stack([np.interp(dense, cum, pts[:, k]) for k in range(2)], 1)
            if len(pts) > 2:
                xy = smooth(xy, 36)
            for k in range(2):
                self.pos[:, k] = np.interp(u, dense, xy[:, k])
            d = np.gradient(self.pos[:, :2], axis=0) / np.gradient(t)[:, None] if n > 1 else np.zeros((1, 2))
            self.v = np.linalg.norm(d, axis=1)
            g = np.gradient(xy, axis=0)
            ang = np.unwrap(np.arctan2(-g[:, 0], g[:, 1]))
            tan = np.interp(u, dense, ang)
        self.head = tan if heading is None else np.broadcast_to(np.asarray(heading, float), (n,)).copy()
        if self.head is None:
            self.head = np.full(n, math.pi)
        self.moving = self.total > 1e-4


# ------------------------------------------------------------------ track base
class Track:
    def __init__(self, actor, path, t, seed=0, t_abs=0.0):
        self.a, self.p, self.t, self.n = actor, path, t, len(t)
        self.g = t + t_abs                                    # global time keeps idles continuous across cuts
        self.seed = _hash(actor.id, seed)
        self.J = {k: np.array(v[1], float) for k, v in actor.joints.items()}
        self.par = {k: v[0] for k, v in actor.joints.items()}
        self.r = {k: np.zeros((self.n, 3)) for k in self.J}
        self.q = {}
        self.off = np.zeros((self.n, 3))                      # root bone offset in rig units
        self.jmp = np.zeros(self.n)                           # world height of hops
        self.events = []
        self.mood = np.zeros(self.n, int)
        self.row = np.zeros(self.n, int)

    def add(self, j, x=0.0, y=0.0, z=0.0):
        if j in self.r:
            self.r[j] += np.stack([np.broadcast_to(np.asarray(v, float), (self.n,)) for v in (x, y, z)], 1)

    def to(self, j, xyz, w):
        if j in self.r:
            tg = np.stack([np.broadcast_to(np.asarray(v, float), (self.n,)) for v in xyz], 1)
            self.r[j] += (tg - self.r[j]) * np.broadcast_to(np.asarray(w, float), (self.n,))[:, None]

    def world(self):
        pos = self.p.pos.copy()
        pos[:, 2] += self.jmp
        return pos, self.p.head

    def fk(self, joint, local=(0, 0, 0)):
        """World position (n,3) and rotation (n,3,3) of a rest-space offset attached to ``joint``."""
        chain = []
        j = joint
        while j:
            chain.append(j)
            j = self.par[j]
        pos, head = self.world()
        z = np.zeros(self.n)
        R = eul(np.stack([z, z, head], 1))
        x = pos.copy()
        s = self.a.size
        prev = np.zeros(3)
        for j in chain[::-1]:
            d = np.broadcast_to(self.J[j] - prev, (self.n, 3)).copy()
            if self.par[j] is None:
                d = d + self.off
            x = x + np.einsum("nij,nj->ni", R, d) * s
            R = R @ (qmat(self.q[j]) if j in self.q else eul(self.r[j]))
            prev = self.J[j]
        return x + np.einsum("nij,j->ni", R, np.asarray(local, float)) * s, R

    # ---- baking
    def bake(self, frames, cut):
        a, n = self.a, self.n
        pos, head = self.world()
        ob = a.rig.ob
        st = a.__dict__.setdefault("store", {})

        def put(key, vals):
            st.setdefault(key, ([], []))
            st[key][0].append(frames)
            st[key][1].append(np.broadcast_to(vals, (n,)))
        for i in range(3):
            put(("o", "location", i), pos[:, i])
        put(("o", "rotation_euler", 2), head)
        for j, r in self.r.items():
            if j in self.q:
                continue
            pth = f'pose.bones["{j}"].rotation_euler'
            for i in range(3):
                if np.abs(r[:, i]).max() > 1e-5 or ("o", pth, i) in st:
                    put(("o", pth, i), r[:, i])
        for j, q in self.q.items():
            for i in range(4):
                put(("o", f'pose.bones["{j}"].rotation_quaternion', i), q[:, i])
        for i in range(3):
            put(("o", 'pose.bones["root"].location', i), self.off[:, i])
        self._bake_extra(put)
        a.__dict__.setdefault("cuts", set()).add(int(frames[-1]))

    def _bake_extra(self, put):
        pass


def park(actor, f0):
    """Actor is not in this shot."""
    st = actor.__dict__.setdefault("store", {})
    for i in range(3):
        st.setdefault(("o", "location", i), ([], []))
        st[("o", "location", i)][0].append(np.array([f0]))
        st[("o", "location", i)][1].append(np.array([PARK[i]]))
    actor.__dict__.setdefault("cuts", set()).add(int(f0))


def flush(actor):
    """Write all collected curves of an actor."""
    cuts = actor.__dict__.get("cuts", set())
    for (tgt, path, i), (fr, va) in actor.__dict__.get("store", {}).items():
        idb = actor.rig.ob if tgt == "o" else tgt
        hold = path.startswith("nodes[") and "FACE" in path
        bake(idb, path, i, np.concatenate(fr), np.concatenate(va), None if hold else cuts, "CONSTANT" if hold else "LINEAR")
    actor.store = {}


# ------------------------------------------------------------------ people
class PersonTrack(Track):
    def base(self, energy=1.0, panic=False, sneak=False):
        t, g, s = self.t, self.g, self.seed
        v = smooth(self.p.v, 5) / self.a.size
        L = self.a.leg_h + .03
        A = np.clip(.18 + v * .27, 0, .80 if not sneak else .48) * ease(v / .45)
        stride = 4 * L * np.sin(np.maximum(A, .10))
        ph = np.concatenate(([0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(t) / ((stride[1:] + stride[:-1]) / 2)))) * math.tau + (s % 7)
        self.phase, self.amp = ph, A
        run = ease((v - 2.2) / 1.2)
        sw = A * np.sin(ph)
        self.add("legL", sw); self.add("legR", -sw)
        self.off[:, 2] += -L * (1 - np.cos(sw)) + run * .085 * np.abs(np.cos(ph))
        self.add("armL", -sw * (.75 + .35 * run)); self.add("armR", sw * (.75 + .35 * run))
        for k in "LR":
            self.add("fore" + k, .18 + run * 1.15 + .12 * A)
        self.add("torso", -.05 * ease(v / .6) - .20 * run, .06 * np.sin(ph) * ease(v), .13 * sw)
        self.add("hips", 0, -.05 * np.sin(ph) * ease(v), -.10 * sw)
        self.add("head", .03 + .14 * run + .04 * np.cos(2 * ph) * ease(v), 0, -.08 * sw)
        for i in range(1, self.n):                            # foot falls
            if math.floor(ph[i] / math.pi) != math.floor(ph[i - 1] / math.pi) and v[i] > .5:
                self.events.append(dict(kind="langkah", i=i, heavy=.12 + .12 * float(run[i])))
        # living idle: breathing, weight shifts, glances, little arm moves
        calm = 1 - .75 * ease(v / 1.0)
        e = energy * calm
        self.add("torso", .020 * np.sin(math.tau * .45 * g + s) * e, .050 * wob(g, s + 1, .42) * e, .085 * wob(g, s + 2, .36) * e)
        self.add("hips", 0, -.030 * wob(g, s + 1, .42) * e, .03 * wob(g, s + 3, .3) * e)
        self.off[:, 2] += .012 * np.abs(np.sin(math.tau * .9 * g + s)) * e
        self.add("head", .060 * wob(g, s + 4, .7) * e, .070 * wob(g, s + 5, .5) * e, .24 * saccade(g, s + 6, .8, .16) * e)
        for k, q in (("L", 7), ("R", 9)):
            self.add("arm" + k, .16 * wob(g, s + q, .45) * e, (-.05 if k == "R" else .05) + .05 * wob(g, s + q + 1, .5) * e)
            self.add("fore" + k, (.16 + .16 * wob(g, s + q + 20, .6)) * e)
        if panic:
            w = 1.0
            self.arm("L", (.30, .25 + .30 * np.sin(ph * 1.0), 1), .55 + .35 * np.sin(ph * 2), w)
            self.arm("R", (.30, .25 - .30 * np.sin(ph * 1.0), 1), .55 + .35 * np.cos(ph * 2), w)
            self.add("head", .12 + .10 * np.sin(ph * 2), .10 * np.sin(ph), .22 * np.sin(ph * .5))

    def arm(self, side, d, elbow, w):
        """Point the upper arm along d = (out, forward, up); positive elbow lifts the forearm, negative tucks it in."""
        s = 1 if side == "R" else -1
        dx, dy, dz = (np.broadcast_to(np.asarray(v, float), (self.n,)) for v in d)
        ln = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
        dx, dy, dz = s * dx / ln, dy / ln, dz / ln
        th = np.arccos(np.clip(-dz, -1, 1))                   # 0 down, 90 level, 180 up
        ps = np.where(np.hypot(dx, dy) < 1e-3, 0, np.arctan2(-dx, dy))
        self.to("arm" + side, (th, 0, ps), w)
        self.to("fore" + side, (elbow, 0, 0), w)

    def act(self, name, u, w, k):
        """One action. u = seconds since its start, w = envelope, k = options."""
        g, s, S = self.g, self.seed, self
        if name == "ngobrol":
            a, b = .5 + .5 * wob(g, s + 31, 1.1), .5 + .5 * wob(g, s + 33, .95)
            S.arm("R", (.35, .55 + .3 * a, -.55 + .75 * a), .9 + .5 * b, w * .9); S.arm("L", (.35, .50 + .3 * b, -.70 + .55 * b), .8 + .5 * a, w * .75)
            S.add("head", .07 * np.sin(math.tau * 2.2 * g) * w, .05 * wob(g, s, 1.2) * w); S.add("torso", -.03 * w, 0, .09 * wob(g, s + 3, .8) * w)
        elif name == "tunjuk":
            S.arm("R", (k.get("out", .15), 1.0, k.get("up", .10) + .05 * np.sin(math.tau * 2.4 * u)), .08, w)
            S.arm("L", (.62, -.10, -.70), -1.30, w); S.add("torso", -.07 * w, 0, .16 * w)
        elif name == "ngakak":
            b = np.abs(np.sin(math.tau * 2.6 * u))
            S.add("torso", (.16 - .22 * b) * w); S.add("head", (.20 - .18 * b) * w, .08 * np.sin(math.tau * 1.3 * u) * w); S.off[:, 2] += .035 * b * w
            S.arm("L", (.25, .55, -.60), 1.5, w); S.arm("R", (.30, .75, -.25 + .25 * b), 1.0, w * .85)
        elif name == "tepuk":
            c = np.sin(math.tau * 3.2 * u)
            for q in "LR":
                S.arm(q, (-.20 + .28 * c, 1.0, -.05), .85, w)
            S.off[:, 2] += .03 * np.abs(c) * w
        elif name == "sorak":
            b = np.abs(np.sin(math.tau * 1.55 * u + s % 3))
            S.arm("L", (.42, .10 + .2 * b, 1), .30 * (1 - b), w); S.arm("R", (.42, .10 + .2 * b, 1), .30 * b, w)
            S.jmp += .20 * b * w * S.a.size; S.add("torso", .06 * w, .07 * np.sin(math.tau * .78 * u) * w); S.add("head", .16 * w)
            S.add("legL", .18 * b * w); S.add("legR", -.14 * b * w)
        elif name == "takut":
            sh = np.sin(math.tau * 11 * u)
            S.arm("L", (.05, .85, .18 + .05 * sh), 1.95, w); S.arm("R", (.05, .85, .18 - .05 * sh), 1.95, w)
            S.add("torso", -.10 * w, .018 * sh * w, .022 * sh * w); S.add("head", -.05 * w, .03 * sh * w, .05 * sh * w); S.off[:, 2] -= .03 * w
            S.add("legL", .05 * sh * w); S.add("legR", -.05 * sh * w)
        elif name == "kaget":
            h = np.exp(-((u - .13) / .10) ** 2)
            S.jmp += .26 * h * S.a.size; S.add("torso", .22 * w); S.add("head", .10 * w)
            S.arm("L", (.75, .35, .55), .7, w); S.arm("R", (.75, .35, .55), .7, w)
            S.add("legL", .30 * h); S.add("legR", -.25 * h)
        elif name == "ngendap":
            c = np.sin(S.phase if S.p.moving else math.tau * .8 * u)
            S.add("torso", -.36 * w, .09 * c * w); S.add("head", .30 * w, 0, .38 * np.sin(math.tau * .55 * u) * w)
            S.arm("L", (.10, .80, -.05 + .12 * c), 1.55, w); S.arm("R", (.10, .80, -.05 - .12 * c), 1.55, w); S.off[:, 2] -= .05 * w
        elif name == "jongkok":
            L = S.a.leg_h
            S.to("legL", (1.45, 0, 0), w); S.to("legR", (-.25, 0, 0), w); S.off[:, 2] -= L * .52 * w; S.add("torso", -.16 * w); S.add("head", .06 * w)
        elif name == "kasih":
            S.arm("R", (.02, 1.0, -.08 + .05 * np.sin(math.tau * 1.3 * u)), .25, w); S.arm("L", (.12, .95, -.16), .35, w); S.add("torso", -.10 * w)
        elif name == "pegang":
            S.arm("R", (.02, .80, -.52), .95, w); S.arm("L", (.02, .80, -.52), .95, w)
        elif name == "tarik":
            p = ease(u / .55) if not k.get("loop") else .5 + .5 * np.sin(math.tau * 1.6 * u)
            S.arm("R", (.05, 1.0 - .55 * p, .05), .15 + 1.0 * p, w); S.arm("L", (.05, 1.0 - .55 * p, -.02), .15 + 1.0 * p, w)
            S.add("torso", (-.10 + .42 * p) * w, .03 * np.sin(math.tau * 9 * u) * w); S.add("legR", .30 * w); S.add("legL", -.16 * w)
        elif name == "geleng":
            S.add("head", 0, 0, .42 * np.sin(math.tau * 1.9 * u) * w)
        elif name == "angguk":
            S.add("head", -.24 * np.abs(np.sin(math.tau * 1.3 * u)) * w)
        elif name == "dadah":
            S.arm("R", (.35 + .32 * np.sin(math.tau * 2.3 * u), .15, 1), .15, w); S.add("torso", 0, -.06 * w)
        elif name == "jatuh":
            q = ease(u / .32)
            S.add("root", 1.35 * q * w); S.off[:, 2] += .20 * q * w; S.jmp += .25 * np.exp(-((u - .14) / .10) ** 2)
            S.arm("L", (.8, .1, .6), .3, w); S.arm("R", (.8, .1, .6), .3, w)
            kick = np.sin(math.tau * 2.8 * u) * q
            S.add("legL", (.5 + .4 * kick) * w); S.add("legR", (.5 - .4 * kick) * w)
        elif name == "bahu":
            b = .5 + .5 * np.sin(math.tau * .9 * u)
            for q in "LR":
                S.arm(q, (.62, .45, -.28 + .12 * b), 1.15, w)
            S.add("head", .03 * w, .22 * w)
        elif name == "pinggang":
            for q in "LR":
                S.arm(q, (.74, -.12, -.62), -1.45, w)
            S.add("torso", .06 * w, .03 * np.sin(math.tau * .8 * u) * w)
        elif name == "ketik":
            S.arm("L", (.05, .85, -.42 + .10 * np.sin(math.tau * 5.1 * u)), .55, w); S.arm("R", (.05, .85, -.42 + .10 * np.sin(math.tau * 4.3 * u + 1)), .55, w); S.add("head", -.14 * w, 0, .18 * np.sin(math.tau * .6 * u) * w)
        elif name == "ngumpet":
            sh = np.sin(math.tau * 9 * u)
            S.off[:, 2] -= S.a.leg_h * .45 * w; S.to("legL", (1.3, 0, 0), w); S.to("legR", (1.2, 0, 0), w)
            S.arm("L", (.15, .55, .95), 1.9, w); S.arm("R", (.15, .55, .95), 1.9, w); S.add("torso", -.34 * w, .02 * sh * w); S.add("head", -.05 * w, .03 * sh * w)
        elif name == "peluk":
            S.arm("L", (-.10, 1, .0), .75, w); S.arm("R", (-.10, 1, .12), .75, w); S.add("torso", -.16 * w, .05 * np.sin(math.tau * .8 * u) * w); S.add("head", -.05 * w, .16 * w)
        elif name == "foto":
            f = np.exp(-(((u % 1.1) - .5) / .06) ** 2)
            S.arm("L", (.04, .80, .30), 1.75, w); S.arm("R", (.04, .80, .30), 1.75, w); S.add("torso", (-.06 + .04 * f) * w, .06 * np.sin(math.tau * .7 * u) * w)
        elif name == "joget":
            b = math.tau * 1.9 * u
            S.add("hips", 0, .16 * np.sin(b) * w, .22 * np.sin(b) * w); S.add("torso", 0, -.14 * np.sin(b) * w); S.jmp += .07 * np.abs(np.sin(b)) * w
            S.arm("L", (.5, .5, .55 * np.sin(b)), 1.3, w); S.arm("R", (.5, .5, -.55 * np.sin(b)), 1.3, w)
        elif name == "lompat":
            h = np.clip(1 - ((u - .30) / .26) ** 2, 0, 1)
            S.jmp += .55 * h * S.a.size * k.get("h", 1); S.arm("L", (.45, .2, .9), .2, w * h); S.arm("R", (.45, .2, .9), .2, w * h); S.add("legL", .35 * h); S.add("legR", -.35 * h)
        elif name == "jaga":
            S.arm("R", (-.05, 1, -.10 + .03 * np.sin(math.tau * 1.3 * u)), .18, w); S.arm("L", (-.20, 1, -.12), .45, w); S.add("torso", -.10 * w, 0, .12 * np.sin(math.tau * .5 * u) * w); S.add("legL", .22 * w); S.add("legR", -.22 * w)
        elif name == "nangis":
            b = np.abs(np.sin(math.tau * 2.1 * u))
            S.arm("L", (.02, .70, .55), 2.1, w); S.arm("R", (.02, .70, .55), 2.1, w); S.add("torso", (-.16 - .05 * b) * w); S.add("head", (-.14 - .05 * b) * w)
        elif name == "raih":
            S.arm("R", (.05, 1, .30 + .10 * np.sin(math.tau * 1.5 * u)), .05, w); S.arm("L", (.60, .30, -.45), .8, w); S.add("torso", -.24 * w); S.add("legL", -.30 * w); S.add("legR", .25 * w)
        elif name == "bangga":
            for q in "LR":
                S.arm(q, (.74, -.12, -.62), -1.45, w)
            S.add("torso", .13 * w); S.add("head", .12 * w, .05 * np.sin(math.tau * .7 * u) * w)
        elif name == "putar":
            S.p.head = S.p.head + math.tau * ease(u / .7)
        elif name == "buka":
            p = ease(u / .8)
            S.arm("L", (.05, .95, -.30 + .45 * p), .45, w); S.arm("R", (.05, .95, -.30 + .45 * p), .45, w); S.add("torso", (-.18 + .12 * p) * w); S.add("head", -.12 * w)

    def look(self, target, w=1.0):
        """Turn torso and head towards a world point (3,) or (n,3)."""
        x, _ = self.fk("head", (0, 0, .2))
        d = np.broadcast_to(target, (self.n, 3)) - x
        yaw = np.arctan2(-d[:, 0], d[:, 1]) - self.p.head
        yaw = (yaw + math.pi) % math.tau - math.pi
        pit = np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))
        k = np.clip(1.6 - np.abs(yaw) / 1.9, .25, 1) * w
        yaw, pit = smooth(np.clip(yaw, -1.45, 1.45) * k, 7), smooth(np.clip(pit, -.6, .75) * k, 7)
        self.add("torso", 0, 0, yaw * .30); self.add("head", pit * .85, 0, yaw * .66)

    def face(self, mood, speech=(), blink=True):
        """speech: list of (start, end) word intervals in shot seconds."""
        self.mood[:] = MOODS.index(mood) if mood in MOODS else 0
        r = np.random.default_rng(self.seed)
        if blink and mood != "ngakak":
            c = r.uniform(.2, 2.4)
            T = self.g[-1]
            x = c
            while x < T:
                self.row[(self.g >= x) & (self.g < x + .11)] = 1
                x += r.uniform(1.3, 3.2)
        for a, b in speech:
            m = (self.t >= a) & (self.t < b)
            syl = ((self.t - a) / .085).astype(int)
            self.row[m] = np.where(syl[m] % 2 == 0, 3 if (b - a) > .22 else 2, 2)

    def _bake_extra(self, put):
        nt = self.a.face_node.node_tree
        put((nt, 'nodes["FACE"].inputs[1].default_value', 0), self.mood / FACE_COLS)
        put((nt, 'nodes["FACE"].inputs[1].default_value', 1), (FACE_ROWS - 1 - self.row) / FACE_ROWS)


# ------------------------------------------------------------------ dinosaurs
#        lid close deg, tilt (front down +), brow lift, brow tilt, pupil, jaw, head pitch, crouch
DMOOD = {"biasa": (0, 0, 0, 0, 1.0, .02, 0, 0), "senang": (6, -.10, .25, -.20, 1.12, .20, .06, 0), "ngakak": (84, -.14, .34, -.20, 1.0, .40, .18, 0),
         "takut": (-6, -.28, .55, -.42, .62, .14, -.10, .10), "marah": (26, .46, -.30, .48, .80, .14, -.06, .04), "sedih": (24, -.44, .22, -.50, 1.15, .03, -.26, .05),
         "sinis": (32, .22, -.10, .26, .9, .05, .03, 0), "kaget": (-10, -.06, .90, -.10, .50, .26, .08, 0)}


class DinoTrack(Track):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.nt = sum(1 for j in self.J if j.startswith("tail"))
        self.jaw = np.zeros(self.n)
        self.lid = np.zeros(self.n)
        self.tilt = np.zeros(self.n)
        self.blink = np.zeros(self.n)
        self.browz = np.zeros(self.n)
        self.browt = np.zeros(self.n)
        self.pupil = np.ones(self.n)
        self.glow = np.zeros(self.n)
        self.gaze = np.zeros((self.n, 2))
        self.iris = None
        self.foot = {}                                         # leg -> (n,5): x, y, z offsets, heel lift, toe pitch
        self.sc = self.a.size

    def base(self, energy=1.0, **_):
        t, g, s, a = self.t, self.g, self.seed, self.a
        v = smooth(self.p.v, 5) / self.sc
        mv = ease(v / .35)
        stride = .35 + .75 * np.maximum(v, .05) ** .60
        if a.kind_family == "quad":
            stride *= .82
        duty = np.clip(.68 - .07 * v, .36, .66)
        ph = np.concatenate(([0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(t) / ((stride[1:] + stride[:-1]) / 2)))) + (s % 10) / 10
        self.phase, self.mv, self.v = ph, mv, v
        run = ease((v - 2.0) / 1.6)
        self.run = run
        phases = {"hL": 0.0, "hR": .5} if a.kind_family == "biped" else {"hL": 0.0, "fL": .25, "hR": .5, "fR": .75}
        for leg, p0 in phases.items():
            p = (ph + p0) % 1.0
            S = stride * duty
            st = p < duty
            u = np.where(st, p / duty, (p - duty) / (1 - duty))
            y = np.where(st, S / 2 * (1 - 2 * u), -S / 2 + S * ease(u))
            z = np.where(st, 0, (.10 + .16 * run + .05 * np.minimum(v, 2)) * np.sin(math.pi * u) ** .8)
            heel = np.where(st, .75 * ease((u - .70) / .30), .75 * (1 - ease(u / .5)))
            lift = .10 + .16 * run + .05 * np.minimum(v, 2)
            toe = np.where(st, 0, np.where(u < .5, -np.minimum(.75, lift * 2.5) * np.sin(math.tau * u), .28 * np.sin(math.tau * (u - .5))))
            idle = np.maximum(0, np.sin(math.tau * .31 * g + (0 if leg[1] == "L" else math.pi) + s)) ** 6 * .045 * (1 - mv) * energy
            self.foot[leg] = np.stack([np.zeros(self.n), y * mv, z * mv + idle, heel * mv + idle * 4, toe * mv - idle * 3], 1)
            for i in range(1, self.n):
                if st[i] and not st[i - 1] and mv[i] > .5:
                    self.events.append(dict(kind="hentak" if self.sc > 1.8 else "langkah", i=i, heavy=min(1.0, .10 + .30 * max(0, self.sc - .5)), leg=leg))
        bob = np.cos(2 * math.tau * ph)
        self.off[:, 2] += (-.035 * mv - .045 * run) + (.022 * mv + .040 * run) * bob
        self.add("root", (-.05 * run + .03 * bob * run) * mv, .050 * np.sin(math.tau * ph) * mv, .060 * np.sin(math.tau * ph) * mv)
        self.add("chest", -.03 * bob * mv, 0, -.07 * np.sin(math.tau * ph) * mv)
        self.add("neck1", (-.18 * run) * mv, 0, 0); self.add("neck2", -.06 * run + .05 * bob * mv); self.add("head", .24 * run - .05 * bob * mv)
        if "arm1L" in self.J:
            sw = np.sin(math.tau * ph) * mv
            for k, q in (("L", 1), ("R", -1)):
                self.add("arm1" + k, .25 * q * sw + .10 * wob(g, s + 40 + q, .8) + .10, 0, 0); self.add("arm2" + k, .20 + .25 * wob(g, s + 44 + q, .9) + .20 * run)
        # living idle
        calm = (1 - .6 * mv) * energy
        slow = 1.0 if self.sc < 1.8 else .62
        self.off[:, 2] += .012 * np.sin(math.tau * .55 * slow * g + s) * calm
        self.add("root", .014 * np.sin(math.tau * .55 * slow * g + s) * calm, .028 * wob(g, s + 1, .4 * slow) * calm, .040 * wob(g, s + 2, .32 * slow) * calm)
        self.add("chest", .020 * np.sin(math.tau * .55 * slow * g + s + .6) * calm, 0, .05 * wob(g, s + 3, .4 * slow) * calm)
        sac = saccade(g, s + 4, 1.15 * slow, .11 / slow)
        nod = saccade(g, s + 5, .9 * slow, .12 / slow)
        for j, k in (("neck1", .20), ("neck2", .28), ("head", .42)):
            self.add(j, .16 * nod * k * calm, (.10 * wob(g, s + 6, .5) if j == "head" else 0) * calm, .55 * sac * k * calm)
        f = .55 * slow
        for i in range(self.nt):
            lag = i * .75
            amp = (.085 + .030 * i) * (1 + .7 * mv)
            self.add(f"tail{i + 1}", .030 * np.sin(math.tau * .7 * slow * g + s - lag) + .03 * bob * mv, 0,
                     amp * (np.sin(math.tau * f * g + s - lag) * (1 - mv) + np.sin(math.tau * ph - lag) * mv) * (.7 + .3 * energy))
        self.gaze[:, 0] += .22 * saccade(g, s + 8, 1.2, .05); self.gaze[:, 1] += .10 * saccade(g, s + 9, 1.0, .05)

    def neck(self, x=0.0, y=0.0, z=0.0, w=1.0):
        for j, k in (("neck1", .30), ("neck2", .30), ("head", .40)):
            self.add(j, np.asarray(x) * k * w, np.asarray(y) * k * w, np.asarray(z) * k * w)

    def act(self, name, u, w, k):
        g, s, S = self.g, self.seed, self
        big = S.sc > 1.8
        if name == "raung":
            p = ease(u / .28)
            sh = np.sin(math.tau * 13 * u) * p
            S.jaw += (.62 * p + .05 * sh) * w; S.neck((-.25 * (1 - p) + .34 * p) + .03 * sh, 0, .05 * np.sin(math.tau * 1.7 * u), w); S.add("chest", .10 * p * w); S.add("root", -.06 * p * w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", .07 * p * w, 0, .06 * np.sin(math.tau * 2 * u - i) * w)
            for q in "LR":
                S.add("arm1" + q, .5 * p * w, (-.5 if q == "R" else .5) * p * w)
            S.glow += .9 * p * w if S.a.id.startswith("momo") else 0
        elif name == "ngakak":
            b = np.abs(np.sin(math.tau * 2.7 * u + s % 3))
            S.jaw += (.20 + .34 * b) * w; S.neck(.26 - .20 * b, .10 * np.sin(math.tau * 1.35 * u), 0, w); S.off[:, 2] -= .040 * b * w; S.add("chest", .06 * b * w)
            for q in "LR":
                S.add("arm1" + q, (.35 + .25 * b) * w)
        elif name == "takut":
            sh = np.sin(math.tau * 10.5 * u)
            S.off[:, 2] -= .13 * w; S.off[:, 1] -= .05 * w; S.add("root", .05 * w, .014 * sh * w, .012 * sh * w); S.neck(-.26, .05 * sh, .04 * sh, w); S.add("head", .24 * w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", -.13 * w, 0, .03 * sh * w)
            for q in "LR":
                S.add("arm1" + q, .55 * w, (.25 if q == "R" else -.25) * w); S.add("arm2" + q, .7 * w)
            S.jaw += .05 * np.abs(sh) * w
        elif name == "kaget":
            h = np.exp(-((u - .12) / .09) ** 2)
            S.jmp += .34 * h * S.sc * (.5 if big else 1); S.neck(.24, 0, 0, w); S.jaw += .22 * w; S.add("root", .10 * w)
            for q in "LR":
                S.add("arm1" + q, .8 * w, (-.6 if q == "R" else .6) * w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", .10 * w)
        elif name == "sedih":
            S.neck(-.62 + .03 * np.sin(math.tau * .5 * u), .06 * np.sin(math.tau * .35 * u), 0, w); S.add("head", -.12 * w); S.off[:, 2] -= .05 * w
            for i in range(S.nt):
                S.add(f"tail{i + 1}", -.09 * w)
        elif name == "miring":
            S.add("head", 0, k.get("s", 1) * (.44 + .05 * np.sin(math.tau * 1.1 * u)) * w, .10 * w); S.add("neck2", 0, k.get("s", 1) * .14 * w)
        elif name == "endus":
            S.neck(-.85, 0, .18 * np.sin(math.tau * .6 * u), w); S.add("head", (.28 + .07 * np.sin(math.tau * 4.6 * u)) * w); S.add("root", -.14 * w); S.off[:, 2] -= .10 * w; S.jaw += .04 * np.abs(np.sin(math.tau * 4.6 * u)) * w
        elif name == "lompat":
            pre, h = np.exp(-((u - .08) / .07) ** 2), np.clip(1 - ((u - .36) / .26) ** 2, 0, 1)
            S.off[:, 2] -= .16 * pre; S.jmp += .75 * h * S.sc * k.get("h", 1); S.add("root", .12 * h - .10 * pre)
            for lg in S.foot:
                S.foot[lg][:, 2] += .16 * h; S.foot[lg][:, 3] += .5 * h; S.foot[lg][:, 4] -= .5 * h
            for q in "LR":
                S.add("arm1" + q, .9 * h, (-.7 if q == "R" else .7) * h)
        elif name == "geleng":
            S.neck(0, 0, .62 * np.sin(math.tau * 1.8 * u), w)
        elif name == "angguk":
            S.neck(-.40 * np.abs(np.sin(math.tau * 1.25 * u)), 0, 0, w)
        elif name == "bangga":
            S.neck(.20 + .03 * np.sin(math.tau * .8 * u), 0, .10 * np.sin(math.tau * .45 * u), w); S.add("chest", .12 * w); S.add("root", .05 * w); S.off[:, 2] += .02 * w; S.add("head", -.36 * w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", .07 * w, 0, .05 * np.sin(math.tau * .8 * u - i * .7) * w)
        elif name == "terkam":
            a, b = np.exp(-((u - .14) / .12) ** 2), np.exp(-((u - .42) / .15) ** 2)
            S.neck(.45 * a - .42 * b, 0, 0); S.jaw += .55 * np.exp(-((u - .32) / .14) ** 2); S.off[:, 1] += (-.16 * a + .34 * b); S.off[:, 2] -= .10 * b; S.add("root", .08 * a - .22 * b)
        elif name == "tidur":
            S.off[:, 2] -= .52 * w; S.neck(-1.05 + .03 * np.sin(math.tau * .35 * u), .12, .25, w); S.add("head", .55 * w); S.lid += 200 * w; S.jaw += .03 * (1 + np.sin(math.tau * .35 * u)) * w
            for lg in S.foot:
                S.foot[lg][:, 1] += .10 * w
        elif name == "nangis":
            b = np.abs(np.sin(math.tau * 1.9 * u))
            S.neck(-.30 - .10 * b, .04 * np.sin(math.tau * .8 * u), 0, w); S.jaw += (.10 + .22 * b) * w; S.off[:, 2] -= (.05 + .025 * b) * w; S.add("chest", -.05 * b * w)
        elif name == "hentak":
            p = (u % .62) / .62
            for lg, o in (("hL", 0), ("hR", .31)):
                q = ((u + o) % .62) / .62
                S.foot[lg][:, 2] += .30 * np.clip(np.sin(math.pi * np.clip(q / .55, 0, 1)), 0, 1) * w
            S.off[:, 2] -= .05 * np.exp(-((p - .55) / .08) ** 2) * w; S.neck(-.10, .07 * np.sin(math.tau * u / .62), 0, w)
        elif name == "kibas":
            for i in range(S.nt):
                S.add(f"tail{i + 1}", .04 * w, 0, (.34 + .06 * i) * np.sin(math.tau * (2.2 if not big else 1.0) * u - i * .55) * w)
            S.add("root", 0, 0, -.10 * np.sin(math.tau * (2.2 if not big else 1.0) * u) * w)
        elif name == "intip":
            q = k.get("s", 1)
            S.neck(.05, -.30 * q + .04 * np.sin(math.tau * 1.2 * u), .35 * q + .12 * np.sin(math.tau * .7 * u), w); S.off[:, 2] -= (.16 - .05 * np.sin(math.tau * .7 * u)) * w
        elif name == "ngumpet":
            sh = np.sin(math.tau * 9 * u)
            S.off[:, 2] -= .30 * w; S.neck(-.55, .03 * sh, .04 * sh, w); S.add("head", .42 * w); S.add("root", -.05 * w, .010 * sh * w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", -.10 * w, 0, (.20 + .01 * sh) * w)
            for q in "LR":
                S.add("arm1" + q, .9 * w, (.3 if q == "R" else -.3) * w); S.add("arm2" + q, .9 * w)
        elif name == "peluk":
            S.neck(-.28 + .05 * np.sin(math.tau * .8 * u), .34 + .08 * np.sin(math.tau * .8 * u), .12, w); S.lid += 46 * w; S.jaw += .03 * w
        elif name == "joget":
            b = math.tau * 1.9 * u
            S.add("root", 0, .12 * np.sin(b) * w, .16 * np.sin(b) * w); S.off[:, 2] += (.05 * np.abs(np.sin(b)) - .05) * w; S.neck(.18 * np.abs(np.sin(b)), -.14 * np.sin(b), .25 * np.sin(b), w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", 0, 0, .20 * np.sin(b - i * .6) * w)
            for lg, o in (("hL", 0), ("hR", math.pi)):
                S.foot[lg][:, 2] += .12 * np.maximum(0, np.sin(b + o)) * w
        elif name == "merunduk":                               # deep bow: a giant brings its face down to you
            S.off[:, 2] -= .44 * w; S.add("root", (-.30 + .012 * np.sin(math.tau * .4 * u)) * w); S.neck(-.78 + .03 * np.sin(math.tau * .5 * u), .05 * np.sin(math.tau * .33 * u), 0, w); S.add("head", .62 * w)
            for i in range(S.nt):
                S.add(f"tail{i + 1}", .07 * w)
            for q in "LR":
                S.add("arm1" + q, .5 * w, (-.25 if q == "R" else .25) * w)
        elif name == "kasih":
            S.neck(-.34 + .04 * np.sin(math.tau * 1.0 * u), 0, 0, w); S.add("head", .28 * w); S.off[:, 2] -= .06 * w; S.off[:, 1] += .06 * w
        elif name == "ngos":
            b = np.abs(np.sin(math.tau * 1.7 * u))
            S.jaw += (.16 + .12 * b) * w; S.add("chest", .06 * b * w); S.neck(-.16 + .08 * b, 0, 0, w); S.off[:, 2] -= .02 * b * w
        elif name == "putar":
            S.p.head = S.p.head + math.tau * ease(u / .8)
        elif name == "dongak":
            S.neck(.55, 0, .10 * np.sin(math.tau * .5 * u), w)
        elif name == "jatuh":
            q = ease(u / .35)
            S.add("root", 0, 1.15 * q * w); S.off[:, 2] -= .58 * q * w; S.off[:, 0] += .25 * q * w
            for lg in S.foot:
                S.foot[lg][:, 2] += (.35 + .15 * np.sin(math.tau * 2.4 * u + (0 if lg[1] == "L" else 2))) * q * w
        elif name == "ngobrol":
            b = np.abs(wob(g, s + 31, 2.4))
            S.neck(.05 * np.sin(math.tau * 2 * g), .08 * wob(g, s + 3, 1), .14 * wob(g, s + 2, .8), w)
        elif name == "dadah":
            S.add("arm1R", 1.25 * w, -.5 * w); S.add("arm2R", (.8 + .55 * np.sin(math.tau * 2.6 * u)) * w); S.neck(.10, .12 * np.sin(math.tau * 1.3 * u), 0, w)
        elif name in ("tunjuk", "raih"):
            S.neck(-.06, 0, 0, w); S.add("arm1R", 1.2 * w); S.add("arm2R", .1 * w)
        elif name in ("sorak", "tepuk"):
            b = np.abs(np.sin(math.tau * 1.5 * u + s % 3))
            S.jmp += .22 * b * S.sc * w * (.3 if big else 1); S.neck(.28, .06 * np.sin(math.tau * .75 * u), 0, w); S.jaw += .25 * b * w
            for q in "LR":
                S.add("arm1" + q, 1.1 * w, (-.5 if q == "R" else .5) * w)

    def look(self, target, w=1.0):
        x, _ = self.fk("neck1")
        d = np.broadcast_to(target, (self.n, 3)) - x
        d = d - np.stack([np.zeros(self.n), np.zeros(self.n), np.full(self.n, (self.J["head"][2] - self.J["neck1"][2]) * self.sc)], 1)
        yaw = np.arctan2(-d[:, 0], d[:, 1]) - self.p.head
        yaw = (yaw + math.pi) % math.tau - math.pi
        pit = np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))
        k = np.clip(1.7 - np.abs(yaw) / 1.8, .3, 1) * w
        ny = int(6 if self.sc < 1.8 else 11)
        yaw, pit = smooth(np.clip(yaw, -1.7, 1.7) * k, ny), smooth(np.clip(pit, -1.0, .9) * k, ny)
        self.neck(pit * .80, 0, yaw * .88); self.add("chest", 0, 0, yaw * .10)
        self.gaze[:, 0] += np.clip(yaw, -.5, .5) * .25; self.gaze[:, 1] += np.clip(pit, -.5, .5) * .25

    def face(self, mood, speech=(), blink=True):
        m = DMOOD.get(mood, DMOOD["biasa"])
        e = ease(self.t / .12 + .4)
        self.lid += m[0] * e; self.tilt += m[1] * e; self.browz += m[2] * e; self.browt += m[3] * e; self.pupil *= 1 + (m[4] - 1) * e
        self.jaw += m[5] * e; self.neck(m[6], 0, 0, e); self.off[:, 2] -= m[7] * e
        if blink:
            r = np.random.default_rng(self.seed + 3)
            x = r.uniform(.3, 1.8)
            while x < self.g[-1] + .2:
                self.blink = np.maximum(self.blink, np.exp(-((self.g - x) / .050) ** 2))
                x += r.uniform(1.1, 2.8)
        for a, b in speech:
            m2 = (self.t >= a) & (self.t < b)
            self.jaw[m2] += .05 + .20 * np.abs(np.sin(math.tau * 5.2 * (self.t[m2] - a)))

    def solve(self):
        """Foot IK, jaw, eyelids, brows and gaze -> joint rotations."""
        a = self.a
        Rinv = np.transpose(eul(self.r["root"]), (0, 2, 1))
        J0 = self.J["root"]
        for leg, tg in self.foot.items():
            g = a.legs[leg]
            sd, nm = leg[1], leg[0]
            hip, toe = np.array(g["hip"]), np.array((g["hip"][0], *g["toe"]))
            kn, an = np.array(g["knee"]), np.array(g["ankle"])
            p = np.stack([np.full(self.n, toe[0]), toe[1] + tg[:, 1], toe[2] + tg[:, 2]], 1)
            loc = np.einsum("nij,nj->ni", Rinv, p - J0 - self.off) + J0                    # into the root bone frame
            px, py = self.r["root"][:, 0], self.r["root"][:, 1]
            if nm == "f":                                                               # front legs hang from the chest
                Jc = self.J["chest"]
                loc = np.einsum("nij,nj->ni", np.transpose(eul(self.r["chest"]), (0, 2, 1)), loc - Jc) + Jc
                px, py = px + self.r["chest"][:, 0], py + self.r["chest"][:, 1]
            h = hip[1:]
            lt, ls = np.linalg.norm(kn - h), np.linalg.norm(an - kn)
            mv = np.array([toe[1] - an[0], toe[2] - an[1]])
            lift = tg[:, 3]                                                              # heel lift turns the metatarsus
            c, s = np.cos(-lift * .9), np.sin(-lift * .9)
            ank = np.stack([loc[:, 1] - (mv[0] * c - mv[1] * s), loc[:, 2] - (mv[0] * s + mv[1] * c)], 1)
            d = ank - h
            D = np.clip(np.linalg.norm(d, axis=1), abs(lt - ls) + 1e-3, (lt + ls) * .999)
            base = np.arctan2(d[:, 1], d[:, 0])
            al = np.arccos(np.clip((lt ** 2 + D ** 2 - ls ** 2) / (2 * lt * D), -1, 1))
            restd = an - h
            side = 1 if (restd[0] * (kn - h)[1] - restd[1] * (kn - h)[0]) > 0 else -1
            th = base + side * al
            k2 = h + np.stack([np.cos(th), np.sin(th)], 1) * lt
            e2 = h + np.stack([np.cos(base), np.sin(base)], 1) * D[:, None]
            sh = np.arctan2(e2[:, 1] - k2[:, 1], e2[:, 0] - k2[:, 0])
            wrap = lambda q: (q + math.pi) % math.tau - math.pi
            r1 = wrap(th - math.atan2(*(kn - h)[::-1]))
            r2 = wrap(sh - math.atan2(*(an - kn)[::-1]))
            t2 = loc[:, 1:] - e2
            r3 = wrap(np.arctan2(t2[:, 1], t2[:, 0]) - math.atan2(mv[1], mv[0]))
            abd = -np.arctan2(loc[:, 0] - hip[0], np.maximum(.2, h[1] - loc[:, 2]))
            self.r[f"{nm}1{sd}"] = np.stack([r1, abd, 0 * r1], 1)
            self.r[f"{nm}2{sd}"][:, 0] = r2 - r1
            self.r[f"{nm}3{sd}"][:, 0] = r3 - r2
            self.r[f"{nm}4{sd}"] = np.stack([tg[:, 4] - r3 - px, -abd - py, 0 * r1], 1)
        self.r["jaw"][:, 0] = -np.clip(self.jaw * (.72 if a.id.startswith("piko") else 1.0), 0, .80)
        op = a.lid_open
        for sd, s in (("L", -1), ("R", 1)):
            e = a.eyes[sd]
            f, u, sx = (np.array(e[k]) for k in "fus")
            close = np.clip(self.lid, -14, op + 48)
            close = close + (op + 48 - close) * np.clip(self.blink, 0, 1)
            # closing swings the cap from above towards the gaze: rotate about -s axis
            q = qmul(qaxis(f, -s * self.tilt), qaxis(sx, np.radians(close)))
            self.q["lid" + sd] = q
            self.q["brow" + sd] = qaxis(f, -s * self.browt)
            self.q["eye" + sd] = qmul(qaxis(u, np.clip(self.gaze[:, 0], -.6, .6)), qaxis(sx, -np.clip(self.gaze[:, 1], -.45, .45)))

    def _bake_extra(self, put):
        for sd in "LR":
            e = self.a.eyes[sd]
            for i in range(3):
                put(("o", f'pose.bones["brow{sd}"].location', i), np.array(e["u"])[i] * self.browz * e["r"] * .55)
        nt = self.a.eye_mat.node_tree
        sp = self.a.spec
        put((nt, 'nodes["PUPIL"].outputs[0].default_value', 0), np.clip(sp.get("pupil", .42) * self.pupil, .08, .70))
        put((nt, 'nodes["GLOW"].outputs[0].default_value', 0), self.glow)
        if self.a.id.startswith("momo"):
            c = self.iris if self.iris is not None else np.array([1.0, .045, .03])
            for i in range(3):
                put((nt, 'nodes["IRIS"].outputs[0].default_value', i), np.broadcast_to(c, (self.n, 3))[:, i])
            put((nt, 'nodes["SLIT"].outputs[0].default_value', 0), np.full(self.n, 1.12 if self.iris is not None else 2.4))


ONESHOT = {"lompat": .75, "kaget": 1.1, "terkam": .9, "putar": .9}


def apply_actions(tr, acts, dur):
    """acts: list of dicts {a, t0, t1, ...options}."""
    for k in acts:
        nm = k["a"]
        t0 = k.get("t0", -.5 if nm not in ONESHOT else 0.05)
        t1 = k.get("t1", t0 + ONESHOT[nm] if nm in ONESHOT else dur + .6)
        w = env(tr.t, t0, t1, .18 if nm not in ("kaget", "raung") else .07, .22)
        tr.act(nm, np.maximum(0, tr.t - t0), w * k.get("w", 1.0), k)
