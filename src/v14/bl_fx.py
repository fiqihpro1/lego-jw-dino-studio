"""V14 effects: floating numbers, brick physics, glass, dust, sparks, confetti, rain, props and light cues."""
from __future__ import annotations

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import bl_mats as M
from .bl_anim import _hash, ease, smooth, wob
from .bl_core import Builder, Rig, Soup, bake, collection, obj, s_box, s_cyl, s_lathe, s_poly, s_sphere, s_stud, soup_join, soup_mesh
from .bl_dinos import Actor

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "BlackHanSans-Regular.ttf"
HIDE = -300.0


def num_color(v):
    return "#FF3B47" if v < 10 else "#FFC23F" if v < 70 else "#6BFF7E" if v <= 100 else "#FF5AD0" if v < 2000 else "#FFD84A"


def fmt(v):
    return f"{int(v):,}".replace(",", ".")


def _mesh_soup(me):
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
    li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt)
    return Soup(co.reshape(-1, 3), li, lt)


class Curves:
    """Collects per-object values over several shots, then writes them in bulk."""

    def __init__(self):
        self.d, self.cuts = {}, {}

    def put(self, idb, path, i, frames, vals):
        a = self.d.setdefault((idb, path, i), ([], []))
        fr = np.atleast_1d(np.asarray(frames, float))
        a[0].append(fr)
        a[1].append(np.broadcast_to(np.asarray(vals, float), fr.shape))

    def vec(self, idb, path, frames, arr):
        for i in range(arr.shape[1]):
            self.put(idb, path, i, frames, arr[:, i])

    def cut(self, f):
        self.cuts[int(f)] = 1

    def flush(self, hold_all=()):
        for (idb, path, i), (fr, va) in self.d.items():
            f, v = np.concatenate(fr), np.concatenate(va)
            o = np.argsort(f, kind="stable")
            f, v = f[o], v[o]
            keep = np.append(np.diff(f) > 1e-6, True)
            bake(idb, path, i, f[keep], v[keep], self.cuts)
        self.d = {}


def ballistic(p0, v0, t, t0, floor, rot0, spin, g=9.8, bounce=.34, drag=.55):
    """Vectorised toss with one bounce. p0, v0, spin (N,3); t (n,) -> pos, rot (N,n,3)."""
    N, n = len(p0), len(t)
    u = np.maximum(0, t[None] - np.broadcast_to(t0, (N,))[:, None])
    fl = np.broadcast_to(floor, (N,))
    h = np.maximum(0, p0[:, 2] - fl)
    T1 = (v0[:, 2] + np.sqrt(np.maximum(v0[:, 2] ** 2 + 2 * g * h, 0))) / g
    vz2 = bounce * np.sqrt(np.maximum(v0[:, 2] ** 2 + 2 * g * h, 0))
    T2 = 2 * vz2 / g
    a, b = np.minimum(u, T1[:, None]), np.clip(u - T1[:, None], 0, T2[:, None])
    c = np.clip(u - (T1 + T2)[:, None], 0, .25)
    pos = np.empty((N, n, 3))
    for i in range(2):
        pos[:, :, i] = p0[:, i:i + 1] + v0[:, i:i + 1] * (a + drag * b + drag * .35 * (c - 2 * c * c))
    z = p0[:, 2:3] + v0[:, 2:3] * a - .5 * g * a * a
    pos[:, :, 2] = np.where(u < T1[:, None], z, fl[:, None] + vz2[:, None] * b - .5 * g * b * b)
    tot = (T1 + T2)[:, None]
    q = np.round(spin * tot / (math.pi / 2)) * (math.pi / 2)                       # land on a flat side
    q[:, 2] = (spin * tot)[:, 2]
    rot = rot0[:, None] + q[:, None] * (np.minimum(u, tot) / np.maximum(tot, 1e-3))[:, :, None]
    return pos, rot


class FX:
    def __init__(self, stage, scene, fps):
        self.S, self.sc, self.fps, self.aspect = stage, scene, fps, None
        self.cv = Curves()
        self.coll = collection("fx")
        self.nums, self.pools, self.props = {}, {}, {}
        self.light0 = {k: o.data.energy for k, o in stage.lights.items()}
        self.wall = None
        self.sounds = []
        self.cv.cut(0)
        self.touched = set()
        k, r = bpy.data.lights.new("kunci", "AREA"), bpy.data.lights.new("tepi", "AREA")
        for l in (k, r):
            l.shape = "DISK"
        self.key, self.rim = bpy.data.objects.new("kunci", k), bpy.data.objects.new("tepi", r)
        for o in (self.key, self.rim):
            self.coll.objects.link(o)
            o.rotation_mode = "QUATERNION"
            o.visible_camera = False
            if hasattr(o, "visible_glossy"):
                o.visible_glossy = False

    def snd(self, name, t, shot, gain=1.0, **k):
        self.sounds.append(dict(nama=name, f=shot["f0"] + t * self.fps, gain=round(float(gain), 3), **k))

    # ------------------------------------------------------------ travelling actor lights
    def actor_lights(self, cam, fr, size, gain=1.0):
        S = self.S
        tp, pos = cam["target"], cam["pos"]
        d = pos - tp
        d[:, 2] = 0
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-3)
        side = np.stack([-d[:, 1], d[:, 0], np.zeros(len(d))], 1)
        k = float(np.clip(size, .8, 5.5))
        for o, off, en, col, dia in ((self.key, d * 1.9 + side * 1.5 + np.array([0, 0, 1.5]), 42 * S.key, S.key_col, 1.5),
                                     (self.rim, -d * 1.9 - side * 1.1 + np.array([0, 0, 1.9]), 78 * S.rim, S.rim_col, 1.1)):
            p = tp + off * k
            p[:, 2] = np.maximum(p[:, 2], .4)
            if S.interior:
                b = S.bounds
                for i in range(3):
                    p[:, i] = np.clip(p[:, i], b[2 * i] - .2, b[2 * i + 1] + .2)
            q = np.array([list((Vector(a) - Vector(c)).to_track_quat("-Z", "Y")) for a, c in zip(tp, p)])
            for i in range(1, len(q)):
                if np.dot(q[i], q[i - 1]) < 0:
                    q[i] *= -1
            self.cv.vec(o, "location", fr, p)
            self.cv.vec(o, "rotation_quaternion", fr, q)
            self.cv.put(o.data, "energy", 0, fr, en * k * k * gain)
            self.cv.put(o.data, "size", 0, fr, dia * k)
            o.data.color = col

    def lights(self, shot, t, fr):
        """Light mode of the location: normal, alarm, mati, korslet (flicker then alarm), redup."""
        mode = shot.get("lampu", "normal")
        S, n = self.S, len(t)
        g = t + shot["f0"] / self.fps
        t0 = float(shot.get("lampu_t", 0))
        on = np.ones(n)
        al = np.zeros(n)
        if mode == "alarm":
            on[:] = .10; al[:] = 1
        elif mode == "mati":
            on[:] = .05
        elif mode == "redup":
            on[:] = .45
        elif mode == "korslet":
            fl = (np.sin(g * 71) * np.sin(g * 43 + 1) > -.1).astype(float)
            on = np.where(t < t0, 1, np.where(t < t0 + .55, .08 + .9 * fl, .10)); al = ease((t - t0 - .5) / .2)
        pulse = .25 + .75 * (.5 + .5 * np.sin(math.tau * 1.35 * g)) ** 1.5
        for k, o in S.lights.items():
            e0 = self.light0[k]
            if k.startswith("alarm"):
                self.cv.put(o.data, "energy", 0, fr, 1500 * al * pulse * (1.0 if k.endswith("1") and not k.endswith("-1") else .8))
            elif k.startswith(("neon", "hangat", "atas")):
                self.cv.put(o.data, "energy", 0, fr, e0 * on)
            elif k == "lampu" or k == "lampu_isi":
                self.cv.put(o.data, "energy", 0, fr, e0 * on * (1 + .05 * wob(g, 5, 3)))
            elif k == "matahari" and shot.get("kilat") is not None:
                u = t - float(shot["kilat"])
                self.cv.put(o.data, "energy", 0, fr, e0 + np.where(u > 0, 7 * np.exp(-u / .06) + 5 * np.exp(-np.abs(u - .17) / .04), 0))
        m = S.objs.get("neon_mat")
        if m:
            self.cv.put(m.node_tree, 'nodes["EMIT"].inputs[1].default_value', 0, fr, 7.0 * on)
        for s in (-1, 1):
            m = S.objs.get(f"sirene{s}")
            if m:
                self.cv.put(m.node_tree, 'nodes["EMIT"].inputs[1].default_value', 0, fr, .2 + 14 * al * pulse)
        if al.max() > .5:
            i = int(np.argmax(al > .4))
            self.snd("sirene", float(t[i]), shot, .5, dur=float(t[-1] - t[i]))

    # ------------------------------------------------------------ numbers
    def _num_obj(self, aid, txt, col):
        key = (aid, txt)
        if key in self.nums:
            return self.nums[key]
        font = bpy.data.fonts.load(str(FONT), check_existing=True)
        parts, mats = [], [M.emit(col, 1.25), M.flat("#07090D", .5)]
        for off, ex, z, mi in ((0, .035, .05, 0), (.050, .030, .0, 1)):
            cu = bpy.data.curves.new("n", "FONT")
            cu.font, cu.body, cu.size, cu.align_x, cu.align_y = font, txt, 1.0, "CENTER", "BOTTOM_BASELINE"
            cu.extrude, cu.offset, cu.resolution_u = ex, off, 4
            o = bpy.data.objects.new("n", cu)
            self.coll.objects.link(o)
            me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            parts.append((_mesh_soup(me).moved(Matrix.Translation((0, 0, z))), mi))
            bpy.data.objects.remove(o); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
        s = soup_join([p for p, _ in parts])
        idx = np.concatenate([np.full(len(p.lt), i, np.int32) for p, i in parts])
        ob = obj(f"angka_{aid}_{txt}", soup_mesh("angka", s, mats, idx, smooth=False), coll=self.coll)
        ob.rotation_mode = "QUATERNION"
        ob.visible_shadow = False
        self.cv.put(ob, "location", 2, [0], HIDE)
        self.nums[key] = ob
        return ob

    def numbers(self, shot, tracks, cam, t, fr):
        used = set()
        aspect = self.sc.render.resolution_x / self.sc.render.resolution_y if self.aspect is None else self.aspect
        on = (shot.get("cam") or {}).get("on")
        for aid, tr in tracks.items():
            if (shot.get("cam") or {}).get("size") == "ECU":
                continue
            seq = shot["cast"][aid].get("angka")
            if seq is None:
                continue
            seq = seq if isinstance(seq, list) else [[0, seq]]
            a = tr.a
            if a.kind == "dino":
                h = a.spec["head"]
                base = tr.fk("head", (0, h["L"] * .22, h["H"] * 1.05))[0]
                gap = (.20 + (.16 if a.spec.get("crest") else 0)) * a.size + .10
                sc = {"piko": .44}.get(a.id.split("#")[0], .36 + .22 * a.size)
            else:
                base = tr.world()[0] + np.array([0, 0, (.60 if a.kind == "telur" else a.height)])
                gap, sc = .16, .34
            sc *= float(shot["cast"][aid].get("angka_skala", 1))
            p = smooth(base, int(self.fps * .22)) + np.array([0, 0, gap])
            g = t + shot["f0"] / self.fps
            p[:, 2] += .035 * sc * np.sin(math.tau * .8 * g)
            steps = self._steps(seq, t)
            p, sc = self._fit(p, np.full(len(t), sc), max((s[0] for s in steps), key=len), cam, aspect)
            for txt, val, a0, a1 in steps:
                ob = self._num_obj(aid, txt, num_color(val))
                used.add(ob)
                on = (t >= a0) & (t < a1)
                w = np.clip((t - a0) / .10, 0, 1) if a0 > 0 else np.ones(len(t))
                pop = 1 + .55 * np.exp(-np.maximum(0, t - a0) / .09) * (a0 > 0)
                k = sc * np.where(on, np.maximum(.25, w) * pop, 0.0) * (1 - .06 * max(0, len(txt) - 4))
                self.cv.vec(ob, "location", fr, np.where(on[:, None], p, np.array([0, 0, HIDE])))
                self.cv.vec(ob, "rotation_quaternion", fr, cam["quat"])
                for i in range(3):
                    self.cv.put(ob, "scale", i, fr, np.maximum(k, 1e-3))
        for ob in self.nums.values():
            if ob not in used:
                self.cv.put(ob, "location", 2, [fr[0], fr[-1]], HIDE)

    def _fit(self, p, sc, txt, cam, aspect):
        """Keep a number readable and inside the picture; hide it when its owner is out of frame."""
        R = np.stack([np.array(Quaternion(q).to_matrix()) for q in cam["quat"]])
        rel = np.einsum("nij,ni->nj", R, p - cam["pos"])
        z = np.maximum(-rel[:, 2], .05)
        H = 2 * z * np.tan(np.radians(cam["fov"]) / 2)
        sc = np.minimum(sc, .105 * H)
        half = .30 * len(txt) * sc
        x, y = rel[:, 0], rel[:, 1]
        seen = (np.abs(x) < .5 * H * aspect + half * .3) & (y < .62 * H) & (y > -.52 * H) & (rel[:, 2] < 0)
        ny = np.minimum(y, .470 * H - .80 * sc)
        lim = np.maximum(0, .485 * H * aspect - half)
        nx = np.clip(x, -lim, lim)
        k = max(1, int(self.fps * .2))
        dx, dy = smooth(nx - x, k), smooth(ny - y, k)
        return p + R[:, :, 0] * dx[:, None] + R[:, :, 1] * dy[:, None], sc * seen

    def _steps(self, seq, t):
        """[[time, value], ...]; ['naik', t0, t1, from, to] counts up."""
        out, T = [], float(t[-1]) + 1
        if seq and seq[0] == "naik":
            _, t0, t1, v0, v1 = seq
            ks = np.linspace(0, 1, 13)
            vals = [v0] + [int(round((v0 + (v1 - v0) * k ** 2.2) / (10 if v1 > 500 else 1)) * (10 if v1 > 500 else 1)) for k in ks[1:]]
            vals[-1] = v1
            ts = [0] + list(np.linspace(t0, t1, 12)) + [T]
            for i, v in enumerate(vals):
                if out and out[-1][0] == fmt(v):                                # same picture: keep showing it
                    out[-1] = (*out[-1][:3], ts[i + 1])
                else:
                    out.append((fmt(v), v, ts[i], ts[i + 1]))
            return out
        for i, (t0, v) in enumerate(seq):
            out.append((fmt(v), v, float(t0), float(seq[i + 1][0]) if i + 1 < len(seq) else T))
        return out

    # ------------------------------------------------------------ particle pools
    def _pool(self, name, n, maker):
        pl = self.pools.setdefault(name, dict(obs=[], busy=[], maker=maker))
        while len(pl["obs"]) < n:
            o = maker(len(pl["obs"]))
            o.location = (0, 0, HIDE)
            pl["obs"].append(o)
            self.cv.put(o, "location", 2, [0], HIDE)
        return pl["obs"][:n]

    def _emit(self, name, n, maker, fr, pos, rot, sc, off=0):
        obs = self._pool(name, off + n, maker)[off:off + n]
        for i, o in enumerate(obs):
            self.cv.vec(o, "location", fr, np.where(sc[i][:, None] > .004, pos[i], np.array([0, 0, HIDE])))
            if rot is not None:
                self.cv.vec(o, "rotation_euler", fr, rot[i])
            for k in range(3):
                self.cv.put(o, "scale", k, fr, np.maximum(sc[i], 1e-3))

    def _hide_pools(self, fr, used):
        for nm, pl in self.pools.items():
            for o in pl["obs"][used.get(nm, 0):]:
                self.cv.put(o, "location", 2, [fr[0], fr[-1]], HIDE)

    def dust(self, steps, t, fr, tone=("#C9B48C", "#E0D0AC", "#A99368")):
        """Brick dust: little round studs kicked up by heavy feet. steps: [(time, pos, power)]."""
        mats = [M.plastic(c, .5, .05) for c in tone]
        st = soup_mesh("debu", s_cyl(.085, .05, 12, .01)) if "debu" not in self.pools else None
        mk = lambda i: obj("debu", st or self.pools["debu"]["obs"][0].data, mats[i % 3], coll=self.coll)
        rng = np.random.default_rng(int(fr[0]))
        P0, V0, T0, K = [], [], [], []
        for s0, p, pw in steps[:16]:
            for _ in range(int(3 + 6 * pw)):
                a = rng.uniform(0, math.tau)
                v = rng.uniform(.8, 1.9) * (.6 + pw)
                P0.append(np.array(p) + [.12 * math.cos(a), .12 * math.sin(a), .03]); V0.append([v * math.cos(a), v * math.sin(a), rng.uniform(1.0, 2.5) * (.5 + .7 * pw)]); T0.append(s0); K.append(rng.uniform(.5, 1.15) * (.55 + .85 * pw))
        if not P0:
            return 0
        P0, V0, T0, K = map(np.array, (P0, V0, T0, K))
        N = len(P0)
        pos, rot = ballistic(P0, V0, t, T0, .012, rng.uniform(0, 3, (N, 3)) * [0, 0, 1], rng.uniform(-9, 9, (N, 3)), 7.5)
        u = t[None] - T0[:, None]
        sc = K[:, None] * np.where(u > 0, ease(u / .05) * (1 - ease((u - .42) / .35)), 0)
        self._emit("debu", N, mk, fr, pos, rot, sc)
        return N

    def burst(self, kind, t0, origin, t, fr, seed=0, power=1.0, off=0):
        """percik (sparks), cairan (liquid studs), kaca (glass), konfeti, bata (loose bricks), daun (leaves)."""
        rng = np.random.default_rng(seed + int(fr[0]))
        o = np.array(origin, float)
        u = t - t0
        if kind == "percik":
            N, mats = 46, [M.emit("#FFE08A", 14.0), M.emit("#FFFFFF", 18.0), M.emit("#FFA63A", 12.0)]
            me = self.pools[kind]["obs"][0].data if kind in self.pools else soup_mesh(kind, s_box(.030, .030, .085, .006, 1))
            d = rng.normal(size=(N, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); d[:, 2] = np.abs(d[:, 2])
            T0 = t0 + rng.uniform(0, .38, N)
            pos, rot = ballistic(np.tile(o, (N, 1)), d * rng.uniform(1.5, 5.2, (N, 1)) * power, t, T0, .02, d, rng.uniform(-12, 12, (N, 3)))
            sc = np.where(t[None] > T0[:, None], 1 - ease((t[None] - T0[:, None] - .25) / .4), 0) * rng.uniform(.6, 1.5, (N, 1))
        elif kind == "kaca":
            N, mats = 64, [M.glass("#D8FBF6", .55), M.glass("#FFFFFF", .7)]
            me = self.pools[kind]["obs"][0].data if kind in self.pools else soup_mesh(kind, s_poly([(-.16, -.12), (.20, -.06), (.05, .22)], .018), weighted=False)
            a, z = rng.uniform(0, math.tau, N), rng.uniform(.7, 4.0, N)
            p0 = np.stack([o[0] + 1.75 * np.cos(a), o[1] + 1.75 * np.sin(a), z], 1)
            v = rng.uniform(2.2, 6.5, N) * power
            v0 = np.stack([v * np.cos(a), v * np.sin(a), rng.uniform(-.5, 3.4, N)], 1)
            pos, rot = ballistic(p0, v0, t, t0, .02, rng.uniform(0, 6, (N, 3)), rng.uniform(-8, 8, (N, 3)))
            sc = np.where(u[None] >= 0, 1.0, 0) * rng.uniform(.6, 1.8, (N, 1))
        elif kind == "cairan":
            N, mats = 90, [M.emit("#37E6D0", 1.3), M.plastic("#37E6D0", .15, .6), M.plastic("#9CF7EA", .15, .6)]
            me = self.pools[kind]["obs"][0].data if kind in self.pools else soup_mesh(kind, soup_join([s_cyl(.10, .07, 14, .015), s_stud(.06, .035, 12).moved(Matrix.Translation((0, 0, .07)))]))
            a, q = rng.uniform(0, math.tau, N), 1.6 * np.sqrt(rng.random(N))
            p0 = np.stack([o[0] + q * np.cos(a), o[1] + q * np.sin(a), rng.uniform(.7, 3.8, N)], 1)
            v = rng.uniform(1.2, 5.2, N) * power
            v0 = np.stack([v * np.cos(a), v * np.sin(a) - 1.2, rng.uniform(0, 3.2, N)], 1)
            pos, rot = ballistic(p0, v0, t, t0 + rng.uniform(0, .12, N), .0, rng.uniform(0, 6, (N, 3)), rng.uniform(-7, 7, (N, 3)))
            sc = np.where(u[None] >= 0, 1.0, 0) * rng.uniform(.7, 1.6, (N, 1))
        elif kind == "bata":
            N, mats = 34, [M.plastic(c, .38, .15) for c in ("#E3C9A0", "#C9A877", "#B98B5A", "#8A97A3")]
            me = self.pools[kind]["obs"][0].data if kind in self.pools else Builder("bata").brick(mats[0], (0, 0, 0), 2, 1, 3).mesh()
            d = rng.normal(size=(N, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True); d[:, 2] = np.abs(d[:, 2])
            pos, rot = ballistic(o + d * .4, d * rng.uniform(2.0, 6.0, (N, 1)) * power, t, t0, .0, rng.uniform(0, 3, (N, 3)), rng.uniform(-9, 9, (N, 3)))
            sc = np.where(u[None] >= 0, 1.0, 0) * rng.uniform(.6, 1.1, (N, 1))
        else:
            leaf = kind == "daun"
            N = 54 if leaf else 150
            mats = [M.foliage("#2F8A34", "#8CC63F")] if leaf else [M.plastic(c, .3, .3) for c in ("#FF4B6E", "#FFD23F", "#45C4FF", "#7CFF8A", "#B06CFF", "#FF8E1C")]
            me = self.pools[kind]["obs"][0].data if kind in self.pools else soup_mesh(kind, s_box(.10, .065, .016, .004, 1) if not leaf else s_poly([(-.10, 0), (0, -.045), (.12, 0), (0, .045)], .012))
            box = np.array([3.4, 3.4, 2.4]) if not leaf else np.array([4.5, 4.5, 2.2])
            p0 = o + rng.uniform(-1, 1, (N, 3)) * box * [1, 1, .5] + [0, 0, 2.3]
            vz = rng.uniform(.9, 1.9, N)
            ph = rng.uniform(0, 6, (N, 3))
            uu = np.maximum(0, u)[None]
            pos = np.empty((N, len(t), 3))
            pop = np.exp(-uu / .5)
            pos[:, :, 0] = p0[:, :1] + .28 * np.sin(2.3 * uu + ph[:, :1]); pos[:, :, 1] = p0[:, 1:2] + .28 * np.cos(2.0 * uu + ph[:, 1:2])
            pos[:, :, 2] = np.maximum(.02, p0[:, 2:3] + (1 - pop) * .5 - vz[:, None] * uu)
            rot = ph[:, None] + uu[:, :, None] * rng.uniform(-7, 7, (N, 1, 3)) * (pos[:, :, 2:] > .03)
            sc = np.where(u[None] >= 0, ease(uu / .12), 0) * rng.uniform(.8, 1.5, (N, 1))
        mk = lambda i: obj(kind, me, mats[i % len(mats)] if kind != "bata" else None, coll=self.coll)
        self._emit(kind, N, mk, fr, pos, rot, sc, off)
        return N

    def tears(self, tr, t, fr, rate=.55, off=0):
        m = M.emit("#A9E6FF", 1.1)
        me = self.pools["tetes"]["obs"][0].data if "tetes" in self.pools else soup_mesh("tetes", s_lathe([(0, 0), (.045, .012), (.055, .05), (.035, .10), (0, .16)], 14))
        k = 1.25 * max(.7, tr.a.size * .62)
        N = 10
        pos, sc = np.empty((N, len(t), 3)), np.zeros((N, len(t)))
        h = tr.a.spec["head"]
        L, R = (tr.fk("eye" + s)[0] for s in "LR")
        g = t + fr[0] / self.fps
        for i in range(N):
            src = (L if i % 2 else R) + np.array([0, 0, -h["eye_r"] * tr.a.size * .9])
            ph = ((g / (rate * N / 2)) + (i // 2) / (N / 2) + (i % 2) * .09) % 1.0
            u = ph * rate * N / 2
            slide = np.minimum(u, .30)
            fall = np.maximum(0, u - .30)
            pos[i] = src
            pos[i, :, 2] -= slide * .35 * k + 4.9 * fall ** 2
            sc[i] = k * ease(u / .18) * (pos[i, :, 2] > .03)
        self._emit("tetes", N, lambda i: obj("tetes", me, m, coll=self.coll), fr, pos, None, sc, off)
        return N

    def rain(self, t, fr, center):
        if "hujan" not in self.props:
            rng = np.random.default_rng(3)
            n = M.N("hujan")
            e = n.new("ShaderNodeEmission"); n.put(e, "Color", (.62, .78, 1, 1)); n.put(e, "Strength", .55)
            tr = n.new("ShaderNodeBsdfTransparent")
            mx = n.new("ShaderNodeMixShader", i0=.42)
            n.nt.links.new(tr.outputs[0], mx.inputs[1]); n.nt.links.new(e.outputs[0], mx.inputs[2]); n.nt.links.new(mx.outputs[0], n.out.inputs[0])
            v, f = [], []
            for i in range(1500):
                x, y, z, ln, a = rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(0, 9), rng.uniform(.25, .55), rng.uniform(0, 3.1)
                dx, dy = .006 * math.cos(a), .006 * math.sin(a)
                k = len(v)
                v += [(x - dx, y - dy, z), (x + dx, y + dy, z), (x + dx + .03, y + dy, z + ln), (x - dx + .03, y - dy, z + ln)]
                f += [k, k + 1, k + 2, k + 3]
            me = soup_mesh("hujan", Soup(v, f, [4] * 1500), [n.mat], weighted=False)
            self.props["hujan"] = [obj("hujan", me, coll=self.coll) for _ in range(2)]
        g = t + fr[0] / self.fps
        for i, o in enumerate(self.props["hujan"]):
            z = (-(g * 11.5) + i * 9) % 18 - 9
            self.cv.vec(o, "location", fr, np.stack([np.full(len(t), center[0]), np.full(len(t), center[1]), z], 1))

    # ------------------------------------------------------------ location events
    def set_event(self, e, shot, tracks, t, fr, used):
        S, a, t0 = self.S, e["a"], float(e.get("t", 0))
        ob = S.objs.get(e.get("o", "")) if e.get("o") else None
        if ob is not None and hasattr(ob, "location") and ob not in self.touched:      # stay home until the event starts
            self.touched.add(ob)
            f = [0, fr[0] - 1]
            self.cv.cut(f[1])
            for i in range(3):
                self.cv.put(ob, "location", i, f, ob.location[i]); self.cv.put(ob, "rotation_euler", i, f, ob.rotation_euler[i])
        if a == "jebol":                                                        # the brick wall explodes inward
            w = S.objs["tembok"]
            p0 = np.array([list(o.matrix_world.translation) for o in w])
            rng = np.random.default_rng(5)
            c = np.array(e.get("pusat", [0, 10.0, 2.2]))
            d = p0 - c
            r = np.hypot(d[:, 0], d[:, 2])
            k = np.clip(1.25 - r / 5.2, .15, 1.2)
            v0 = np.stack([d[:, 0] * 1.9 + rng.normal(0, .9, len(w)), -(1.4 + 5.2 * k) * rng.uniform(.55, 1.2, len(w)), d[:, 2] * .8 + 1.9 * k + rng.normal(0, .7, len(w))], 1)
            fr = np.arange(fr[0], fr[0] + len(fr) + 3 * self.fps)                 # keep falling through the next shots
            t = (fr - fr[0]) / self.fps
            delay = t0 + r * .018
            keep = (r > 2.65) & (rng.random(len(w)) < .62)                       # ragged edge stays standing
            pos, rot = ballistic(p0, v0, t, delay, 0.0, np.zeros((len(w), 3)), rng.uniform(-7, 7, (len(w), 3)))
            for i, o in enumerate(w):
                if keep[i]:
                    continue
                self.cv.vec(o, "location", fr, pos[i]); self.cv.vec(o, "rotation_euler", fr, rot[i])
            self.snd("jebol", t0, shot, 1.2)
        elif a == "pecah_tabung":
            for k in ("tabung", "cairan", "gelembung"):
                o = S.objs[k]
                self.cv.put(o, "location", 2, fr, np.where(t < t0, o.location[2], HIDE))
            used["kaca"] = self.burst("kaca", t0, (0, 4.0, 0), t, fr, 1)
            used["cairan"] = self.burst("cairan", t0, (0, 4.0, 0), t, fr, 2)
            self.snd("kaca", t0, shot, 1.2)
        elif a == "hilang" and ob is not None:
            self.cv.put(ob, "location", 2, fr, np.where(t < t0, ob.location[2], HIDE))
        elif a == "cabut" and ob is not None:
            m = ob.matrix_world.copy()
            out = m.to_3x3() @ Vector((0, -1, .1))
            k = ease((t - t0) / .16)
            j = np.where(t < t0, .018 * np.sin(math.tau * 9 * t), 0)
            x = np.array(m.translation)[None] + np.array(out)[None] * (k * .62 + j)[:, None]
            if e.get("oleh"):                                                   # plug ends up in somebody's hand
                hp = place(tracks, S, e["oleh"])[0] + np.array([0, 0, .06])
                x = x + (hp - x) * k[:, None]
                self.cv.put(ob, "rotation_euler", 2, fr, ob.matrix_world.to_euler()[2] + (0 - ob.matrix_world.to_euler()[2]) * k)
            self.cv.vec(ob, "location", fr, x)
            self.snd("cabut", t0, shot)
        elif a == "buka" and ob is not None:
            k = ease((t - t0) / float(e.get("dur", .7)))
            self.cv.put(ob, "rotation_euler", 0, fr, -1.95 * k + .06 * np.sin(18 * np.maximum(0, t - t0 - .6)) * np.exp(-np.maximum(0, t - t0 - .6) / .15) * (k > .9))
            if "kotak" in S.lights:
                self.cv.put(S.lights["kotak"].data, "energy", 0, fr, 240 * k * (1 + .12 * np.sin(math.tau * 2.1 * t)))
            self.snd("peti", t0, shot)
        elif a == "terbuka" and ob is not None:
            self.cv.put(ob, "rotation_euler", 0, fr, -1.95)
            if "kotak" in S.lights:
                self.cv.put(S.lights["kotak"].data, "energy", 0, fr, 240 * (1 + .12 * np.sin(math.tau * 2.1 * t)))
        elif a == "tuas" and ob is not None:
            self.cv.put(ob, "rotation_euler", 0, fr, ob.rotation_euler[0] + 1.25 * ease((t - t0) / .18)); self.snd("tuas", t0, shot)
        elif a in ("percik", "konfeti", "daun", "bata", "kaca", "cairan"):
            at = e.get("di", [0, 0, 1.5])
            if isinstance(at, str):
                i = int(np.clip(t0 * self.fps, 0, len(t) - 1))
                at = place(tracks, S, at)[0][i]
            used[a] = used.get(a, 0) + self.burst(a, t0, at, t, fr, _hash(e.get("di", 0)), float(e.get("kuat", 1)), used.get(a, 0))
            self.snd({"percik": "listrik", "konfeti": "konfeti", "daun": "semak", "bata": "jebol", "kaca": "kaca", "cairan": "kaca"}[a], t0, shot, .8)

    # ------------------------------------------------------------ hand props
    def prop(self, name, spec, shot, tracks, t, fr):
        """spec: 'raka.tangan' | 'piko.mulut' | [x,y,z] | [[time, place], ...] with soft hand-over."""
        obs = self.props.get(name)
        if obs is None:
            obs = self.props[name] = self._make_prop(name)
        seq = spec if isinstance(spec, list) and spec and isinstance(spec[0], (list, tuple)) else [[0, spec]]
        pos = rot = None
        for i, (t0, pl) in enumerate(seq):
            p, r = place(tracks, self.S, pl)
            if name.startswith("kotak") and r is not None:                   # carried at belly height, not in front of the face
                p = p + np.einsum("nij,j->ni", r, np.array([0, .10, -.36]))
            q = np.array([list(Matrix(m).to_quaternion()) for m in r]) if r is not None else np.tile([1.0, 0, 0, 0], (len(t), 1))
            if pos is None:
                pos, rot = p.copy(), q
            else:
                k = ease((t - float(t0)) / .26)[:, None]
                arc = np.sin(math.pi * k) * .10
                q = np.where((rot * q).sum(1, keepdims=True) < 0, -q, q)
                pos, rot = pos + (p - pos) * k, rot + (q - rot) * k
                pos[:, 2] += arc[:, 0]
        rot /= np.linalg.norm(rot, axis=1, keepdims=True)
        for i in range(1, len(rot)):
            if np.dot(rot[i], rot[i - 1]) < 0:
                rot[i] *= -1
        sq = np.zeros(len(t))
        for s in shot.get("kwek", []):
            sq += .32 * np.exp(-((t - s - .05) / .07) ** 2) - .12 * np.exp(-((t - s - .20) / .07) ** 2)
            self.snd("kwek", s, shot)
        k = self.prop_scale.get(name, 1.0) if hasattr(self, "prop_scale") else 1.0
        for o in obs:
            self.cv.vec(o, "location", fr, pos); self.cv.vec(o, "rotation_quaternion", fr, rot)
            self.cv.put(o, "scale", 0, fr, k * (1 + .5 * sq)); self.cv.put(o, "scale", 1, fr, k * (1 + .5 * sq)); self.cv.put(o, "scale", 2, fr, k * (1 - sq))

    def _make_prop(self, name):
        self.prop_scale = getattr(self, "prop_scale", {})
        out = []
        if name.startswith("bebek"):
            from .bl_people import prop_duck
            out = [obj(name, me, mt, coll=self.coll) for me, mt in prop_duck()]
            self.prop_scale[name] = .78
        elif name.startswith("kotak"):
            from .bl_kit import gold_box
            b, l = gold_box(name, self.coll)
            b.rotation_mode = "QUATERNION"
            self.prop_scale[name] = .82
            return [b]
        elif name.startswith("tongkat"):
            b = Builder(name)
            b.cyl(M.plastic("#15171C", .4, .1), (0, 0, -.35), .035, 1.5, seg=12); b.cyl(M.plastic("#F2B632", .35, .2), (0, 0, .55), .05, .14, seg=12); b.sph(M.emit("#5AC8FF", 12.0), (0, 0, 1.22), .085)
            out = [b.done(self.coll)]
        elif name.startswith("kamera"):
            b = Builder(name)
            b.box(M.plastic("#1C1E24", .35, .2), (0, 0, -.08), (.24, .12, .16), b=.02); b.cyl(M.plastic("#3A3F4A", .2, .5), (0, .05, 0), .055, .10, rot=(-math.pi / 2, 0, 0), seg=18)
            out = [b.done(self.coll)]
        elif name.startswith("papan"):
            b = Builder(name)
            b.box(M.plastic("#8A5A30", .45, .1), (0, 0, -.20), (.34, .03, .42), b=.01); b.box(M.plastic("#F7F6F0", .5, .0), (0, .018, -.18), (.28, .012, .34), b=.004)
            out = [b.done(self.coll)]
        elif name.startswith("megafon"):
            b = Builder(name)
            b.add(s_lathe([(.035, -.10), (.045, 0), (.14, .22), (.15, .23), (.14, .225), (.03, .0)], 22), M.plastic("#E8503A", .3, .3), (0, 0, 0), (-math.pi / 2, 0, 0))
            out = [b.done(self.coll)]
        for o in out:
            o.rotation_mode = "QUATERNION"
            self.cv.put(o, "location", 2, [0], HIDE)
        return out

    def hide_props(self, fr, used):
        for nm, obs in self.props.items():
            if nm not in used:
                for o in obs:
                    self.cv.put(o, "location", 2, [fr[0], fr[-1]], HIDE)


def place(tracks, S, at):
    """Resolve 'actor.part', a mark name or a point to (n,3) positions and optional (n,3,3) rotations."""
    n = len(next(iter(tracks.values())).t) if tracks else 1
    if isinstance(at, str) and "." in at:
        cid, part = at.split(".", 1)
        tr = tracks[cid]
        a = tr.a
        up = np.array([0, 0, 1.0])
        if part in ("tangan", "tangan_kiri"):
            x, R = tr.fk("handR" if part == "tangan" else "handL", (0, .05, -.10))
            head = tr.p.head
            Rz = np.zeros((n, 3, 3)); Rz[:, 0, 0] = np.cos(head); Rz[:, 0, 1] = -np.sin(head); Rz[:, 1, 0] = np.sin(head); Rz[:, 1, 1] = np.cos(head); Rz[:, 2, 2] = 1
            return x, Rz
        if part == "dua_tangan":
            x1, _ = tr.fk("handR", (0, .10, -.06)); x2, _ = tr.fk("handL", (0, .10, -.06))
            head = tr.p.head
            Rz = np.zeros((n, 3, 3)); Rz[:, 0, 0] = np.cos(head); Rz[:, 0, 1] = -np.sin(head); Rz[:, 1, 0] = np.sin(head); Rz[:, 1, 1] = np.cos(head); Rz[:, 2, 2] = 1
            return (x1 + x2) / 2, Rz
        if part == "mulut":
            h = a.spec["head"]
            x, R = tr.fk("jaw", (0, h["L"] * .80, -.02))
            return x, R
        if part == "kepala":
            return tr.fk("head", (0, .1, .2))[0], None
        if part == "depan":
            p, head = tr.world()
            d = a.length * .30 + .25
            return p + np.stack([-np.sin(head) * d, np.cos(head) * d, np.zeros(n)], 1), None
        p = tr.world()[0].copy(); p[:, 2] += a.height * .5
        return p, None
    if isinstance(at, str):
        m = S.marks[at]
        return np.broadcast_to(np.array([*m, 0.0])[:3], (n, 3)).copy(), None
    q = list(at) + [0.0] * (3 - len(at))
    return np.broadcast_to(np.array(q, float), (n, 3)).copy(), None


# ------------------------------------------------------------------ hatching egg
def build_egg(cid, coll_parent=None):
    """Golden egg with a shell cap that lifts to show two curious eyes."""
    coll = collection(f"act_{cid}", coll_parent)
    J = {"root": (None, (0, 0, .03)), "tutup": ("root", (0, 0, .40)), "mata": ("root", (0, 0, .36))}
    rig = Rig(cid, J, coll)
    a = Actor(cid, "telur", rig, 1.0)
    a.joints, a.kind_family, a.spec, a.height = J, "telur", {}, .72
    prof = lambda z: .255 * math.sqrt(max(0, 1 - ((z - .30) / .32) ** 2)) * (1 - .22 * max(0, (z - .30) / .32))
    zs = np.linspace(-.02, .62, 30)
    gold, spot = M.metal("#F4B52A", .2), M.plastic("#B8560F", .3, .3)
    n, seg = 12, 48
    jag = lambda k: .40 + (.035 if k % 4 < 2 else -.035)
    def shell(lower):
        v, rows = [], []
        for i in range(15):
            r = []
            for k in range(seg):
                zc = jag(k * 24 // seg)
                z = -.02 + (zc + .02) * i / 14 if lower else zc + (.62 - zc) * i / 14
                q = prof(z)
                r.append(len(v)); v.append((q * math.cos(math.tau * k / seg), q * math.sin(math.tau * k / seg), z))
            rows.append(r)
        f = [(rows[i][k], rows[i][(k + 1) % seg], rows[i + 1][(k + 1) % seg], rows[i + 1][k]) for i in range(14) for k in range(seg)]
        return Soup(v, [x for q in f for x in q], [4] * len(f))
    rig.part("bawah", soup_mesh("telur_bawah", shell(True)), gold, "root", (0, 0, -.03 + .0))
    rig.part("atas", soup_mesh("telur_atas", shell(False)), gold, "tutup", (0, 0, -.40))
    for i, (an, z) in enumerate(((.5, .22), (1.9, .30), (3.1, .18), (4.3, .28), (5.5, .20), (2.5, .10))):
        q = prof(z)
        rig.part("bintik", soup_mesh("bintik", s_sphere(1, 14, 8, .045, .045, .012)), spot, "root", (q * math.cos(an) * .985, q * math.sin(an) * .985, z - .03), (Vector((math.cos(an), math.sin(an), .1)).to_track_quat("Z", "Y").to_euler()))
    rig.part("isi", soup_mesh("isi", s_sphere(.205, 24, 14, 1, 1, .9)), M.flat("#140D08", .8), "mata", (0, 0, -.06))
    em = M.emit("#7CFFE8", 9.0, name="mata_telur")
    for s in (-1, 1):
        rig.part("mata", soup_mesh("mata", s_sphere(1, 20, 12, .046, .020, .060)), em, "mata", (s * .080, .195, .030))
    return a


class EggTrack:
    """Small stand-in with the same interface as Track."""

    def __new__(cls, actor, path, t, seed=0, t_abs=0.0):
        from .bl_anim import Track

        class _E(Track):
            def base(self, energy=1.0, **_):
                g = self.g
                self.add("root", .05 * wob(g, 3, 1.5), .07 * wob(g, 4, 1.8), .10 * wob(g, 5, .8)); self.off[:, 2] += .004 * np.abs(np.sin(9 * g))
                self.open = np.zeros(self.n)

            def act(self, name, u, w, k):
                if name == "goyang":
                    self.add("root", .10 * np.sin(math.tau * 5.3 * u) * w, .16 * np.sin(math.tau * 4.1 * u) * w); self.off[:, 2] += .03 * np.abs(np.sin(math.tau * 4.1 * u)) * w
                elif name == "retak":
                    self.open = np.maximum(self.open, ease(u / .35) * w)
                elif name == "lompat":
                    self.jmp += .22 * np.clip(1 - ((u - .2) / .18) ** 2, 0, 1)

            def look(self, *a, **k):
                pass

            def face(self, *a, **k):
                pass

            def solve(self):
                o = self.open
                self.add("tutup", -.55 * o + .05 * np.sin(9 * self.g) * o, .10 * o); self.r["mata"][:, 2] += .35 * wob(self.g, 9, .9) * o

            def _bake_extra(self, put):
                put(("o", 'pose.bones["tutup"].location', 2), .115 * self.open + .012 * np.sin(7 * self.g) * self.open)
                put(("o", 'pose.bones["mata"].location', 2), -.10 + .145 * self.open)
        return _E(actor, path, t, seed, t_abs)
