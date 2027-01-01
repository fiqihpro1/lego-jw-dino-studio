"""V14 camera director. Every shot moves: push, pull, orbit, follow, truck, crane, whip, crash zoom.

The director frames by subject size, keeps faces above the caption zone, avoids walls and props, and
adds handheld life plus impact shake. A frozen camera is treated as an error by the QA step.
"""
from __future__ import annotations

import math

import numpy as np
from mathutils import Quaternion, Vector

from .bl_anim import _hash, ease, smooth, wob

# subject part, height factor, width factor, screen y of the target, fov portrait, fov landscape
SIZES = {
    "ECU": ("mata", 1.00, .78, .44, 44, 26), "CU": ("kepala", 1.75, 1.18, .42, 48, 30), "MCU": ("kepala", 2.75, 1.50, .40, 52, 32), "MS": ("badan", .98, .74, .44, 54, 34),
    "FS": ("badan", 1.34, 1.10, .50, 58, 38), "WS": ("badan", 2.10, 1.65, .53, 64, 44), "EWS": ("badan", 3.9, 2.6, .56, 68, 50),
}
MOVES = ("dorong", "tarik", "orbit", "ikut", "geser", "naik", "turun", "kejut", "sambar", "udara", "lewat")


def point(tr, part, toward=None):
    """World track of a body part."""
    a = tr.a
    if a.kind == "orang":
        if part in ("kepala", "mata"):
            return tr.fk("head", (0, .1, .22))[0]
        if part == "kaki":
            return tr.world()[0] + np.array([0, 0, .18])
        return tr.fk("torso", (0, 0, .12 if part == "badan" else .34))[0]
    if a.kind == "telur":
        return tr.world()[0] + np.array([0, 0, .28 * a.size])
    h = a.spec["head"]
    if part == "mata":
        side = "R"
        if toward is not None:
            x0, R = tr.fk("head")
            side = "R" if float(np.einsum("ni,ni->n", R[:, :, 0], np.broadcast_to(toward, x0.shape) - x0).mean()) > 0 else "L"
        return tr.fk("eye" + side)[0]
    if part == "kepala":
        return tr.fk("head", (0, h["L"] * .40, h["H"] * .38))[0]
    if part == "kaki":
        return tr.world()[0] + np.array([0, 0, .15 * a.size])
    p = tr.fk("root", (0, .22, .0))[0]
    p[:, 2] = tr.world()[0][:, 2] + a.height * .50
    return p


def _extent(a, part, az):
    """Projected (height, width) of the framed part seen from azimuth az (0 = head on)."""
    s, c = abs(math.sin(az)), abs(math.cos(az))
    if a.kind == "orang":
        return (.56 * a.size, .56 * a.size) if part in ("kepala", "mata") else (a.height, .80 * a.size * (a.spec.get("wide", 1)))
    if a.kind == "telur":
        return .62 * a.size, .5 * a.size
    h = a.spec["head"]
    if part == "mata":
        k = h["eye_r"] * 4.4 * a.size
        return k, k
    if part == "kepala":
        return h["H"] * 1.75 * a.size, (h["L"] * 1.05 * s + h["W"] * 2.3 * c) * a.size
    return a.height, a.length * .92 * s + .75 * a.size * c


def extents(tr, size, number=0.0):
    """World tracks that must stay in frame for this shot size, plus a lateral pad."""
    a, s = tr.a, tr.a.size
    wide = size in ("FS", "WS", "EWS")
    if a.kind == "orang":
        hat = .66 if a.spec.get("hat") or a.spec.get("hair") in ("bun", "wild") else .58
        pts = [tr.fk("head", (0, 0, hat))[0], tr.fk("hips", (0, 0, -.06))[0]]
        if wide:
            pts.append(tr.world()[0])
        pad = .36 * s * a.spec.get("wide", 1)
    elif a.kind == "telur":
        b = tr.world()[0]
        pts, pad = [b + np.array([0, 0, .74]), b], .28
    else:
        h = a.spec["head"]
        horn = .34 if a.spec["jenis"] in ("hibrida", "trike") else .16 if a.spec.get("crest") else .04
        pts = [tr.fk("head", (0, h["L"] * .15, h["H"] * 1.05 + horn * .8))[0], tr.fk("head", (0, h["L"] * 1.02, 0))[0], tr.fk("chest", (0, 0, -.24))[0], tr.fk("root")[0]]
        if wide:
            pts += [tr.world()[0], tr.fk("tail2")[0]]
        if size in ("WS", "EWS"):
            pts.append(tr.fk(f"tail{tr.nt}")[0])
        pad = .22 * s
    if number:
        pts.append(pts[0] + np.array([0, 0, number]))
    return pts, pad


class Director:
    def __init__(self, stage, scene, depsgraph, aspect, fps):
        self.S, self.sc, self.dg, self.aspect, self.fps = stage, scene, depsgraph, aspect, fps
        self.portrait = aspect < 1
        self.log = []

    # ---- static obstacle tests (actors are parked far below while solving)
    def _blocked(self, a, b, pad=.30, skip=0.0):
        d = Vector(b) - Vector(a)
        L = d.length
        if L < .2:
            return False
        d.normalize()
        skip = max(.05, float(skip or 0))                      # a prop used as target must not block itself
        o, left = Vector(a) + d * skip, L - .25 - skip
        for _ in range(4):                                      # look through glass
            if left <= 0:
                return False
            hit, loc, _, _, ob, _ = self.sc.ray_cast(self.dg, o, d, distance=left)
            if not hit:
                return False
            nm = ob.name.lower() if ob else ""
            if not any(k in nm for k in ("glass", "gelas", "liquid", "bubble", "tuft")):
                return True
            step = (loc - o).length + .02
            o, left = o + d * step, left - step
        return False

    def _tight(self, p, r=.28):
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (.7, .7, 0), (-.7, .7, 0), (.7, -.7, 0), (-.7, -.7, 0), (0, 0, 1)):
            if self.sc.ray_cast(self.dg, Vector(p), Vector(d), distance=r)[0]:
                return True
        return False

    def solve(self, shot, tracks, t, f0, shakes=(), lock=None):
        """``lock``: (azimuth, elevation) offsets found by an earlier pass, reused after actors turned their heads."""
        c = dict(shot.get("cam") or {})
        n, dur = len(t), float(t[-1]) + 1 / self.fps
        p = (t / dur) if n > 1 else np.array([.5])
        idx = shot["i"]
        rng = np.random.default_rng(_hash(shot["id"], idx))
        on = c.get("on")
        size = c.get("size", "MS")
        part, kh, kw, sy, fp, fl = SIZES[size]
        part = c.get("part", part)
        fov = float(c.get("fov", fp if self.portrait else fl))
        move = c.get("move", "dorong")
        amt = c.get("amt")
        subs = [x for x in (on if isinstance(on, list) else [on]) if isinstance(x, str) and x in tracks]
        if not subs and isinstance(on, list) and len(on) == 3 and not isinstance(on[0], str):
            tgt = np.broadcast_to(np.array(on, float), (n, 3)).copy()
            ext_h, ext_w, head0, moving = float(c.get("h", 1.0)), float(c.get("h", 1.0)), math.pi, False
            multi = False
        else:
            if not subs:
                raise ValueError(f"shot {shot['id']}: cam.on {on!r} is not in the cast {list(tracks)}")
            lead = tracks[subs[0]]
            head0 = float(lead.p.head[n // 2])
            moving = any(float(tracks[s].p.v.max()) > .4 for s in subs)
            multi = len(subs) > 1
            tgt = None
        base = math.pi if c.get("dunia") else head0
        az0 = math.radians(float(c.get("az", rng.choice([-1, 1]) * rng.uniform(18, 42))))
        el0 = math.radians(float(c.get("el", 4)))

        keep = {}

        def frame(az, el):
            """Target track and visible height for this angle."""
            if tgt is not None:
                return tgt, max(ext_h * 1.35, ext_w * 1.25 / self.aspect)
            if not multi and size in ("ECU", "CU", "MCU"):
                a = lead.a
                dirv = np.array([-math.sin(base + az), math.cos(base + az), 0]) * 9
                tp = point(lead, part, tgt_dir(lead, dirv))
                eh, ew = _extent(a, part if part in ("kepala", "mata") else "badan", base + az - head0)
                if part == "dada":
                    eh, ew = eh * .7, ew
                return tp, max(eh * kh, ew * kw / self.aspect) * float(c.get("skala", 1))
            pts, pad = [], 0.0
            for s in subs:
                num = shot["cast"][s].get("angka") is not None
                sz = size if size not in ("ECU", "CU", "MCU") else "MS"
                e, w = extents(tracks[s], sz, (.20 + .36 * tracks[s].a.size ** .6) if num else 0.0)
                if size in ("CU", "MCU"):
                    e = e[:2] + e[len(e) - bool(num):] if num else e[:2]
                pts += e
                pad = max(pad, w)
            P = np.stack(pts, 1)                                   # (n, k, 3)
            right = np.array([math.cos(base + az), math.sin(base + az), 0])
            x, z = P @ right, P[:, :, 2]
            mid = P.mean(1)
            cx, cz = (x.max(1) + x.min(1)) / 2, (z.max(1) + z.min(1)) / 2
            mid = mid + (cx - mid @ right)[:, None] * right
            mid[:, 2] = cz
            hh = np.percentile(z.max(1) - z.min(1), 85) + .10
            ww = np.percentile(x.max(1) - x.min(1), 80) + 2 * pad
            kh2 = {"CU": 1.0, "MCU": 1.06, "MS": 1.12, "FS": 1.15, "WS": 1.5, "EWS": 2.4}[size]
            kw2 = {"CU": .84, "MCU": .92, "MS": .96, "FS": 1.06, "WS": 1.3, "EWS": 2.0}[size]
            keep.update(P=P, pad=pad, fx={"CU": 1.10, "MCU": 1.02, "MS": .97, "FS": .93, "WS": .74, "EWS": .5}[size], fy={"CU": .97, "MCU": .94, "MS": .92, "FS": .90, "WS": .68, "EWS": .45}[size])
            return mid, max(hh * kh2, ww / self.aspect * kw2) * float(c.get("skala", 1))

        def tgt_dir(tr, v):
            return tr.world()[0] + v
        follow = float(c.get("ikut", 1.0 if move == "ikut" else (.72 if moving else 1.0)))
        sxx = float(c.get("sx", .5 if self.portrait else rng.choice([.40, .60]) if size in ("CU", "MCU") and not multi else .5))
        syy = float(c.get("sy", .50 if multi or size in ("MS", "FS", "WS", "EWS") else sy))
        b = self.S.bounds

        def path(az, el, squeeze=1.0):
            tp, Fh = frame(az, el)
            win = int(self.fps * (.18 if moving else .45))
            tp = smooth(tp, win)
            az_t, el_t, k, side, rise = np.full(n, az), np.full(n, el), np.ones(n), np.zeros(n), np.zeros(n)
            lin = p - .5
            if move == "dorong":
                k = 1 - (amt if amt is not None else .20) * lin
            elif move == "tarik":
                k = 1 + (amt if amt is not None else .26) * lin
            elif move == "orbit":
                az_t = az + math.radians(amt if amt is not None else 24) * lin; k = 1 - .10 * lin
            elif move == "lewat":
                az_t = az + math.radians(amt if amt is not None else 80) * lin; k = 1 - .12 * np.cos(math.pi * lin)
            elif move == "ikut":
                k = 1 - (amt if amt is not None else .12) * lin; az_t = az + math.radians(7) * lin * (1 if idx % 2 else -1)
            elif move == "geser":
                side = (amt if amt is not None else .26) * lin * Fh * self.aspect * (1 if idx % 2 else -1); k = 1 - .05 * lin
            elif move == "naik":
                el_t = el + math.radians(amt if amt is not None else 16) * lin; k = 1 - .08 * lin
            elif move == "turun":
                el_t = el - math.radians(amt if amt is not None else 16) * lin; k = 1 - .10 * lin
            elif move == "udara":
                q = 1 - ease(p * 1.05)
                el_t = el + math.radians(amt if amt is not None else 30) * q; k = 1 + .55 * q
            elif move == "kejut":
                q = 1 - (1 - np.clip(t / .30, 0, 1)) ** 3
                k = 1.0 + (amt if amt is not None else .85) * (1 - q) - .07 * p
            elif move == "sambar":
                k = 1 - .14 * lin
            d = Fh * k / (2 * math.tan(math.radians(fov) / 2)) * squeeze
            yaw = base + az_t
            dv = np.stack([-np.sin(yaw) * np.cos(el_t), np.cos(yaw) * np.cos(el_t), np.sin(el_t)], 1)
            right = np.stack([np.cos(yaw + math.pi), np.sin(yaw + math.pi), np.zeros(n)], 1)
            anchor = tp.mean(0) + (tp - tp.mean(0)) * follow
            pos = anchor + dv * d[:, None] + right * side[:, None]
            aim = tp + right * side[:, None] * .65
            if move == "sambar" and c.get("dari") is not None:
                q = ease(t / float(c.get("dur", .26)))
                src = point(tracks[c["dari"]], "kepala") if c["dari"] in tracks else np.broadcast_to(np.array(c["dari"], float), (n, 3))
                aim = src + (aim - src) * q[:, None]
            pos[:, 2] = np.maximum(pos[:, 2], b[4] + .04)
            if "P" in keep and move != "sambar":                    # perspective: pull back until everybody fits
                P = keep["P"]
                look_at = {"udara": {n - 1}, "kejut": {n // 2, (4 * n) // 5}}.get(move, {n // 5, n // 2, (4 * n) // 5})
                for _ in range(6):
                    worst, sh_ = 0.0, np.zeros(3)
                    for i in sorted(look_at):
                        fw = aim[i] - pos[i]; L = np.linalg.norm(fw); fw = fw / L
                        rt = np.cross(fw, [0, 0, 1.0]); rt /= np.linalg.norm(rt); uu = np.cross(rt, fw)
                        r_ = P[i] - pos[i]
                        zz = np.maximum(r_ @ fw, .2)
                        kk = 1 / math.tan(math.radians(fov) / 2)
                        x_, y_ = r_ @ rt * kk / zz / self.aspect, r_ @ uu * kk / zz
                        m_ = keep["pad"] * kk / zz / self.aspect
                        x0_, x1_, y0_, y1_ = (x_ - m_).min(), (x_ + m_).max(), y_.min(), y_.max()
                        worst = max(worst, (x1_ - x0_) / 2 / keep["fx"], (y1_ - y0_) / 2 / keep["fy"])
                        sh_ = sh_ + (rt * (x0_ + x1_) / 2 * L / kk * self.aspect + uu * (y0_ + y1_) / 2 * L / kk) / len(look_at)
                    aim = aim + sh_; pos = pos + sh_ * .6
                    if abs(worst - 1) > .015:
                        g_ = float(np.clip(worst, .72, 1.5))
                        pos = aim + (pos - aim) * g_; d = d * g_; Fh = Fh * g_
                    elif np.linalg.norm(sh_) < .02:
                        break
            q = pos.copy()
            for i in range(3):
                q[:, i] = np.clip(pos[:, i], b[2 * i], b[2 * i + 1])
            return q, aim, Fh * k, d

        def score(pos, aim, Fh):
            bad = 0.0
            for i in sorted({0, n // 2, n - 1}):
                if self._tight(pos[i]):
                    bad += 3
                if self._blocked(aim[i], pos[i], .30, ext_h * .75 if tgt is not None else .9 if multi else 0):
                    bad += 4
                d = np.linalg.norm(pos[i] - aim[i])
                bad += 1.2 * max(0, .62 - d / max(1e-3, Fh[i] / (2 * math.tan(math.radians(min(88, fov * 1.35)) / 2))))
            m = n // 2
            for s, q in tracks.items():                             # other bodies between lens and subject
                if s in subs:
                    continue
                o = q.world()[0][m] + np.array([0, 0, q.a.height * .55])
                ab = aim[m] - pos[m]
                u = float(np.dot(o - pos[m], ab) / max(1e-6, np.dot(ab, ab)))
                if -.10 < u < .80:
                    gap = np.linalg.norm(pos[m] + ab * u - o)
                    bad += 2.2 * max(0, 1 - gap / (.55 * q.a.size + .25)) * (1.6 if u < .25 else 1)
            return bad
        best = None
        fixed = c.get("kunci_sudut")
        for el_o in (0, 7, 15, 26) if lock is None else (lock[1],):
            for az_o in (0, 12, -12, 24, -24, 38, -38, 55, -55, 75, -75, 100, -100) if lock is None else (lock[0],):
                if fixed and lock is None and (az_o or el_o):
                    continue
                pos, aim, Fh, d = path(az0 + math.radians(az_o), el0 + math.radians(el_o))
                sc = score(pos, aim, Fh) + abs(az_o) * .008 + el_o * .012
                if best is None or sc < best[0]:
                    best = (sc, az_o, el_o, pos, aim, Fh, d)
                if sc < .25:
                    break
            if best[0] < .25:
                break
        sc, az_o, el_o, pos, aim, Fh, d = best
        real = np.linalg.norm(pos - aim, axis=1)
        fv = np.degrees(2 * np.arctan(Fh / 2 / np.maximum(real, .05)))
        if move not in ("kejut",):
            fv = fv * (1 - .05 * (p - .5))
        fv = smooth(np.clip(fv, 14, 92), 5)
        # composition: put the target at (sx, sy)
        fwd = aim - pos
        fwd /= np.linalg.norm(fwd, axis=1, keepdims=True)
        rgt = np.cross(fwd, np.array([0, 0, 1.0]))
        rgt /= np.maximum(np.linalg.norm(rgt, axis=1, keepdims=True), 1e-4)
        upv = np.cross(rgt, fwd)
        aim = aim - upv * ((.5 - syy) * Fh)[:, None] + rgt * ((.5 - sxx) * Fh * self.aspect)[:, None]
        # handheld life and shake
        g = t + f0 / self.fps
        hh = float(c.get("goyang", 1.0))
        for i, k in enumerate((1, 2, 3)):
            pos[:, i] += .0045 * hh * real * wob(g, idx * 7 + k, .55)
            aim[:, i] += .0060 * hh * Fh * wob(g, idx * 11 + k, .7)
        sh = np.zeros(n)
        for s0, amp in shakes:
            u = t - s0
            sh += np.where(u >= 0, amp * np.exp(-np.maximum(u, 0) / .13), 0)
        sh = np.minimum(sh, .045)
        for i, k in enumerate((5, 6, 7)):
            aim[:, i] += sh * Fh * np.sin(math.tau * (9.5 + k) * g + k * 1.7)
        pos[:, 2] = np.maximum(pos[:, 2], .10)
        r0, r1 = c.get("roll", (None, None)) if isinstance(c.get("roll"), (list, tuple)) else (None, None)
        if r0 is None:
            m = float(rng.choice([.4, 1.2, 2.6, 3.8])) * (1 if (idx * 7 + 3) % 5 < 3 else -1)
            r0, r1 = -m * .35, m
        roll = np.radians(r0 + (r1 - r0) * p) + sh * 1.2 * np.sin(math.tau * 8 * g)
        quat = []
        last = None
        for i in range(n):
            q = (Vector(aim[i]) - Vector(pos[i])).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), float(roll[i]))
            if last is not None and last.dot(q) < 0:
                q.negate()
            quat.append(q)
            last = q
        quat = np.array([[q.w, q.x, q.y, q.z] for q in quat])
        if lock is not None:
            self.log.pop()
        self.log.append(dict(id=shot["id"], skor=round(float(sc), 2), geser_az=az_o, geser_el=el_o, jarak=round(float(real.mean()), 2), fov=round(float(fv.mean()), 1)))
        return dict(pos=pos, quat=quat, fov=fv, focus=real, aim=aim, Fh=Fh, target=smooth(frame(az0 + math.radians(az_o), el0)[0], 7), score=float(sc), lock=(az_o, el_o))


def project(cam, pts, aspect, i):
    """World points (k,3) -> normalised screen coords (0..1, y down) at frame index i, plus depth."""
    R = np.array(Quaternion(cam["quat"][i]).to_matrix())
    q = (np.asarray(pts) - cam["pos"][i]) @ R
    z = -q[:, 2]
    k = 1 / math.tan(math.radians(cam["fov"][i]) / 2)
    zz = np.maximum(z, 1e-3)
    return np.stack([.5 + .5 * q[:, 0] * k / zz / aspect, .5 - .5 * q[:, 1] * k / zz], 1), z
