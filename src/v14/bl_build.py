"""V14 Blender entry point.

blender -b --factory-startup -P src/v14/bl_build.py -- job.json

job: {plan, cache, out, set: "jalan@malam", mode: "stills"|"frames", frames?, range?, scale, samples, device, blend?}
Builds one location, plays every shot that happens there on the global timeline, audits it, renders it.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from src.v14 import bl_core as C
from src.v14 import bl_mats as M
from src.v14.bl_anim import DinoTrack, Path as RootPath, PersonTrack, apply_actions, ease, flush, park
from src.v14.bl_cam import Director, point, project
from src.v14.bl_dinos import build_dino
from src.v14.bl_fx import EggTrack, FX, build_egg, num_color
from src.v14.bl_people import build_person
from src.v14.bl_sets import build_set
from src.v14.cast_db import DINOS, is_dino


def setup_render(sc, job, plan):
    r = sc.render
    r.engine = "CYCLES"
    dev = job.get("device", "auto").upper()
    cy = sc.cycles
    pr = bpy.context.preferences.addons["cycles"].preferences
    picked = "CPU"
    if dev != "CPU":
        for k in ([dev] if dev not in ("AUTO", "") else []) + ["OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"]:
            try:
                pr.compute_device_type = k
                pr.get_devices()
            except Exception:
                continue
            ds = [d for d in pr.devices if d.type == k]
            if ds:
                for d in pr.devices:
                    d.use = d.type == k
                picked = k
                break
    cy.device = "GPU" if picked != "CPU" else "CPU"
    cy.samples = int(job.get("samples", 32))
    cy.use_adaptive_sampling, cy.adaptive_threshold = True, float(job.get("noise", .035))
    cy.use_denoising = True
    try:
        cy.denoiser = job.get("denoiser", "OPTIX" if picked == "OPTIX" else "OPENIMAGEDENOISE")
        cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        if cy.denoiser == "OPENIMAGEDENOISE" and hasattr(cy, "denoising_use_gpu"):
            cy.denoising_use_gpu = picked != "CPU"
    except TypeError:
        pass
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 5, 3, 2, 2, 10
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.sample_clamp_indirect, cy.sample_clamp_direct, cy.blur_glossy = 3.0, 12.0, .6
    cy.use_light_tree = True
    r.use_persistent_data = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = plan["w"], plan["h"], int(job.get("scale", 100))
    r.fps = plan["fps"]
    r.use_motion_blur = bool(job.get("blur", True))
    r.motion_blur_shutter = .42
    if hasattr(r, "motion_blur_position"):
        r.motion_blur_position = "START"
    elif hasattr(cy, "motion_blur_position"):
        cy.motion_blur_position = "START"
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 96
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            continue
    return picked


def heading_to(a, b):
    d = np.asarray(b, float)[..., :2] - np.asarray(a, float)[..., :2]
    return np.arctan2(-d[..., 0], d[..., 1])


# set pieces an actor may overlap: plants, glass, backdrops, loose plates
SOFT = ("terrain", "mountains", "bt", "sc", "lt", "lf", "banner", "glass", "gelas", "tabung", "cairan", "gelembung", "liquid", "bubble", "semak", "potplant", "plates", "outside",
        "nightback", "card", "face", "win", "wb", "kabel")


class Solids:
    """Answers one question: is this point inside a solid piece of the set?"""

    def __init__(self, coll, reach=14.0):
        self.items = []
        for o in coll.objects:
            nm = o.name.lower()
            if o.type != "MESH" or nm.startswith(SOFT) or any(k in nm for k in ("glass", "liquid", "bubble")):
                continue
            bb = np.array([list(o.matrix_world @ Vector(c)) for c in o.bound_box])
            lo, hi = bb.min(0), bb.max(0)
            if lo[0] > reach or hi[0] < -reach or len(o.data.polygons) < 5:
                continue
            bm = BVHTree.FromPolygons([v.co[:] for v in o.data.vertices], [p.vertices[:] for p in o.data.polygons])
            self.items.append((o.name.split(".")[0], lo, hi, o.matrix_world.inverted(), bm))

    def hit(self, p):
        """Name of the piece that encloses ``p`` or None: rays leaving a solid meet its faces from behind."""
        for nm, lo, hi, inv, bm in self.items:
            if (p < lo).any() or (p > hi).any():
                continue
            q, back = inv @ Vector(p), 0
            for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                _, n, _, _ = bm.ray_cast(q, Vector(d))
                back += n is not None and n.dot(Vector(d)) > 0
            if back >= 5:
                return nm
        return None


class Maker:
    def __init__(self, plan, key, cache):
        self.plan, self.fps = plan, plan["fps"]
        self.set_name, self.waktu = key.split("@")
        self.sc = C.reset_scene()
        M.clear()
        self.sc.render.fps = self.fps
        self.tx = lambda kind, k: f"{cache}/{kind}_{k}.png"
        t0 = time.time()
        self.S = build_set(self.set_name, self.tx, self.waktu)
        bpy.context.view_layer.update()                          # world matrices before measuring
        self.solids = Solids(self.S.coll)
        self.shots = [s for s in plan["shots"] if s["set"] == self.set_name and s["waktu"] == self.waktu]
        ids = []
        for s in self.shots:
            ids += [c for c in s["cast"] if c not in ids]
        self.actors = {c: self._actor(c) for c in ids}
        for a in self.actors.values():
            a.rig.ob.location = (0, 0, -300)
        bpy.context.view_layer.update()
        self.fx = FX(self.S, self.sc, self.fps)
        self.fx.aspect = plan["w"] / plan["h"]
        cam = bpy.data.cameras.new("kamera")
        cam.sensor_fit, cam.sensor_height, cam.clip_start, cam.clip_end = "VERTICAL", 24, .03, 700
        cam.dof.use_dof = True
        self.cam = bpy.data.objects.new("kamera", cam)
        self.sc.collection.objects.link(self.cam)
        self.cam.rotation_mode = "QUATERNION"
        self.sc.camera = self.cam
        self.qa, self.events = [], []
        print(f"SET {key} actors={len(ids)} objects={len(bpy.data.objects)} build={time.time() - t0:.1f}s", flush=True)

    def _actor(self, cid):
        b = cid.split("#")[0]
        if b == "telur":
            return build_egg(cid)
        if is_dino(cid):
            a = build_dino(cid, {k: self.tx(k, b) for k in ("body", "head", "limb")})
            col = C.lin(num_color(DINOS[b]["angka"]))
            a.tag_mat.node_tree.nodes["EMIT"].inputs[0].default_value = col
            return a
        return build_person(cid, {k: self.tx(k, b) for k in ("face", "torso")})

    def pt(self, v, tracks=None):
        """Mark name, actor id or coordinates -> (x, y[, z])."""
        if isinstance(v, str):
            if v in self.S.marks:
                return np.array(self.S.marks[v], float)
            if tracks and v in tracks:
                return tracks[v].world()[0]
            raise KeyError(f"unknown place '{v}' in {self.set_name}; marks: {list(self.S.marks)}")
        return np.array(v, float)

    # ------------------------------------------------------------ one shot
    def solve(self, sh, director):
        fr = np.arange(sh["f0"], sh["f1"] + 1)
        t = (fr - sh["f0"]) / self.fps
        dur = len(fr) / self.fps
        tracks, cast = {}, sh["cast"]
        starts = {}
        for cid, c in cast.items():
            starts[cid] = self.pt(c["at"])[:2]
        for cid, c in cast.items():
            a = self.actors[cid]
            pts = [starts[cid]] + [self.pt(q)[:2] for q in c.get("via", [])] + ([self.pt(c["to"])[:2]] if c.get("to") is not None else [])
            if c.get("speed"):
                ang = math.radians(float(c.get("dir", 180)))
                pts = [starts[cid], starts[cid] + np.array([-math.sin(ang), math.cos(ang)]) * float(c["speed"]) * dur]
            hd = None
            d = c.get("dir")
            if len(pts) == 1:
                if d is None:
                    hd = math.pi
                elif isinstance(d, (int, float)):
                    hd = math.radians(d)
                else:
                    hd = float(heading_to(starts[cid], starts[d] if d in starts else self.pt(d)))
            elif c.get("mundur"):
                hd = float(heading_to(pts[-1], pts[0]))
            elif isinstance(d, (int, float)) and not c.get("speed"):
                hd = math.radians(d)
            z = float(c.get("z", 0))
            p = RootPath(t, pts, z, c.get("window"), tuple(c.get("ease", (0, 0))), hd)
            if c.get("z_ke") is not None:                                    # rise or sink during the shot
                p.pos[:, 2] = z + (float(c["z_ke"]) - z) * ease(t / max(dur, .1))
            cls = EggTrack if a.kind == "telur" else DinoTrack if a.kind == "dino" else PersonTrack
            tr = cls(a, p, t, sh.get("seed", 0), sh["f0"] / self.fps)
            tr.base(float(c.get("energi", 1.0)), panic=any(q["a"] == "panik" for q in c.get("do", [])))
            apply_actions(tr, [q for q in c.get("do", []) if q["a"] != "panik"], dur)
            tr.face(c.get("mood", "biasa"), [tuple(w) for w in sh.get("speech", [])] if sh.get("speaker") == cid else ())
            for q in c.get("mood_ke", []):                                   # mood changes inside the shot
                self._mood_switch(tr, q, c, sh)
            if c.get("iris") and a.id.startswith("momo"):
                tr.iris = np.array(C.lin(c["iris"])[:3])
            tracks[cid] = tr
        heads = {k: (point(tr, "kepala") if tr.a.kind != "telur" else point(tr, "badan")) for k, tr in tracks.items()}
        shakes = []
        for k, tr in tracks.items():
            for e in tr.events:
                if e["kind"] == "hentak":
                    shakes.append((t[e["i"]], .010 * e["heavy"]))
        for e in sh.get("aksi", []):
            if e["a"] in ("jebol", "pecah_tabung", "bata", "kaca"):
                shakes.append((float(e.get("t", 0)), .040))
        for s0 in sh.get("guncang", []):
            shakes.append((float(s0), .030))
        for cid, c in cast.items():
            if any(q["a"] == "raung" for q in c.get("do", [])):
                q0 = next(q for q in c["do"] if q["a"] == "raung").get("t0", 0)
                for k in range(7):
                    if q0 + .2 + k * .14 < dur:
                        shakes.append((max(0, q0) + .2 + k * .14, .010))
        cam = director.solve(sh, tracks, t, sh["f0"], shakes)                    # first pass: where will the lens be?
        on = (sh.get("cam") or {}).get("on")
        focus = (on[0] if isinstance(on, list) else on) if on else None
        for cid, tr in tracks.items():
            c = cast[cid]
            lk = c.get("look")
            if lk is None:
                lk = sh.get("speaker") if sh.get("speaker") not in (None, cid) and sh.get("speaker") in tracks else None
            if lk is None and tr.p.v.max() < .4 and focus in tracks and focus != cid:
                lk = focus
            if lk is None or lk == "bebas":
                continue
            tg = cam["pos"] if lk == "kamera" else heads[lk] if isinstance(lk, str) and lk in heads else self.pt(lk)
            tg = np.asarray(tg, float)
            if tg.ndim == 1 and len(tg) == 2:
                tg = np.array([*tg, 1.2])
            tr.look(tg, float(c.get("look_w", .92)))
        cam = director.solve(sh, tracks, t, sh["f0"], shakes, cam["lock"])       # second pass: heads have turned
        for tr in tracks.values():
            if hasattr(tr, "solve"):
                tr.solve()
        return fr, t, tracks, cam

    def _mood_switch(self, tr, q, c, sh):
        t0, mood = float(q[0]), q[1]
        k = ease((tr.t - t0) / .12)
        if isinstance(tr, PersonTrack):
            from src.v14.cast_db import MOODS
            tr.mood[tr.t >= t0] = MOODS.index(mood)
            return
        from src.v14.bl_anim import DMOOD
        a, b = DMOOD[c.get("mood", "biasa")], DMOOD[mood]
        tr.lid += (b[0] - a[0]) * k; tr.tilt += (b[1] - a[1]) * k; tr.browz += (b[2] - a[2]) * k; tr.browt += (b[3] - a[3]) * k
        tr.pupil *= 1 + (b[4] / a[4] - 1) * k; tr.jaw += (b[5] - a[5]) * k; tr.neck((b[6] - a[6]) * k); tr.off[:, 2] -= (b[7] - a[7]) * k

    def run(self):
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        plan = self.plan
        director = Director(self.S, self.sc, dg, plan["w"] / plan["h"], self.fps)
        solved = [(sh, *self.solve(sh, director)) for sh in self.shots]            # ray casts see an empty stage
        cv = self.fx.cv
        for sh, fr, t, tracks, cam in solved:
            for cid, a in self.actors.items():
                if cid in tracks:
                    tracks[cid].bake(fr, fr[-1])
                else:
                    park(a, int(fr[0]))
            cv.cut(fr[-1])
            cv.vec(self.cam, "location", fr, cam["pos"]); cv.vec(self.cam, "rotation_quaternion", fr, cam["quat"])
            lens = 12 / np.tan(np.radians(cam["fov"]) / 2)
            cv.put(self.cam.data, "lens", 0, fr, lens)
            cv.put(self.cam.data, "dof.focus_distance", 0, fr, cam["focus"])
            cv.put(self.cam.data, "dof.aperture_fstop", 0, fr, np.clip(lens / (9.0 * cam["focus"]), .08, 22))
            on = (sh.get("cam") or {}).get("on")
            subs = [x for x in (on if isinstance(on, list) else [on]) if x in tracks]
            size = max([tracks[s].a.height / 1.85 for s in subs] or [1.0])
            self.fx.actor_lights(cam, fr, min(size, float(np.mean(cam["Fh"])) / 1.3), float(sh.get("terang", 1)))
            self.fx.lights(sh, t, fr)
            self.fx.numbers(sh, tracks, cam, t, fr)
            used = {}
            steps = []
            for cid, tr in tracks.items():
                w = tr.world()[0]
                for e in tr.events:
                    x = w[e["i"]].copy()
                    if "leg" in e:
                        g = tr.a.legs[e["leg"]]
                        h = tr.p.head[e["i"]]
                        lx, ly = g["hip"][0] * tr.a.size, (g["toe"][0] + tr.foot[e["leg"]][e["i"], 1]) * tr.a.size
                        x[:2] += [lx * math.cos(h) - ly * math.sin(h), lx * math.sin(h) + ly * math.cos(h)]
                    self.events.append(dict(kind=e["kind"], f=int(fr[e["i"]]), heavy=round(float(e["heavy"]), 3), who=cid, shot=sh["id"]))
                    if (e["heavy"] > .3 or tr.p.v.max() > 2.6) and not self.S.interior or e["heavy"] > .5:
                        steps.append((t[e["i"]], x, min(1.0, .25 + e["heavy"])))
            if steps and not sh.get("tanpa_debu"):
                n = self.fx.dust(steps, t, fr, ("#B9C0C6", "#D5DADD", "#98A1A8") if self.S.interior or self.set_name == "jalan" else ("#C9B48C", "#E0D0AC", "#A99368"))
                used["debu"] = n
            for e in sh.get("aksi", []):
                self.fx.set_event(e, sh, tracks, t, fr, used)
            for cid in sh.get("air_mata", []):
                used["tetes"] = used.get("tetes", 0) + self.fx.tears(tracks[cid], t, fr, off=used.get("tetes", 0))
            if self.waktu == "hujan":
                self.fx.rain(t, fr, cam["target"].mean(0))
            for nm, spec in (sh.get("props") or {}).items():
                self.fx.prop(nm, spec, sh, tracks, t, fr)
            self.fx.hide_props(fr, set(sh.get("props") or {}))
            self.fx._hide_pools(fr, used)
            self._audit(sh, fr, t, tracks, cam)
        for a in self.actors.values():
            flush(a)
        cv.flush()
        for l in director.log:
            print("CAM", json.dumps(l), flush=True)

    # ------------------------------------------------------------ audit
    def _audit(self, sh, fr, t, tracks, cam):
        asp = self.plan["w"] / self.plan["h"]
        n = len(fr)
        q = dict(id=sh["id"], f0=int(fr[0]), f1=int(fr[-1]), skor_kamera=round(cam["score"], 2), masalah=[])
        if n > 1:
            dp = np.linalg.norm(np.diff(cam["pos"], axis=0), axis=1) / cam["Fh"][1:]
            dr = 2 * np.arccos(np.clip(np.abs((cam["quat"][1:] * cam["quat"][:-1]).sum(1)), 0, 1))
            mv = dp + dr
            q["kamera_gerak"] = round(float(np.median(mv)) * self.fps, 4)
            still = mv < 4e-4
            run = best = 0
            for s in still:
                run = run + 1 if s else 0
                best = max(best, run)
            if best > self.fps * .2:
                q["masalah"].append(f"kamera diam {best} frame")
        vis = []
        for cid, tr in tracks.items():
            pts = [point(tr, "kepala")[n // 2] if tr.a.kind != "telur" else point(tr, "badan")[n // 2], point(tr, "badan")[n // 2]]
            sc, z = project(cam, np.array(pts), asp, n // 2)
            on = bool(((z > 0) & (sc[:, 0] > -.05) & (sc[:, 0] < 1.05) & (sc[:, 1] > -.05) & (sc[:, 1] < 1.05)).any())
            if on:
                vis.append(cid)
            if n > 1 and on:
                j = sum(float(np.abs(np.diff(r, axis=0)).sum(1).mean()) for r in tr.r.values()) * self.fps
                w = np.linalg.norm(np.diff(tr.world()[0], axis=0), axis=1).mean() * self.fps
                if j + w < .20:
                    q["masalah"].append(f"{cid} terlalu diam ({j + w:.2f})")
        q["terlihat"] = vis
        on = (sh.get("cam") or {}).get("on")
        for s in [x for x in (on if isinstance(on, list) else [on]) if x in tracks]:
            hp = point(tracks[s], "kepala") if tracks[s].a.kind != "telur" else point(tracks[s], "badan")
            for i, lab in ((0, "awal"), (n // 2, "tengah"), (n - 1, "akhir")):
                xy, z = project(cam, hp[i:i + 1], asp, i)
                x, y = xy[0]
                if z[0] <= 0 or not (.02 < x < .98 and .02 < y < .92):
                    q["masalah"].append(f"{s} keluar bingkai di {lab} ({x:.2f},{y:.2f})")
                elif asp < 1 and lab == "tengah" and (y > .80 or abs(y - sh.get("teks_y", .715)) < .06):
                    q["masalah"].append(f"wajah {s} tertutup zona teks ({y:.2f})")
            if (sh.get("cam") or {}).get("move") == "sambar":
                q["masalah"] = [m for m in q["masalah"] if "awal" not in m]
        for cid, tr in tracks.items():
            if cid not in vis or tr.a.kind == "telur" or sh["cast"][cid].get("boleh_tembus"):
                continue
            parts = (("head", (0, .05, .2)), ("torso", (0, 0, .30)), ("hips", (0, 0, -.05))) if tr.a.kind == "orang" else (("head", (0, .2, .1)), ("neck1", (0, 0, 0)), ("chest", (0, 0, 0)), ("root", (0, 0, 0)))
            hits = {self.solids.hit(tr.fk(j, o)[0][i]) for j, o in parts for i in (0, n // 2, n - 1)} - {None}
            if hits:
                q["masalah"].append(f"{cid} menembus {', '.join(sorted(hits))}")
        ids = list(tracks)
        for a in range(len(ids)):
            for b in range(a + 1, len(ids)):
                A, B = tracks[ids[a]], tracks[ids[b]]
                if A.a.kind == "telur" or B.a.kind == "telur" or sh["cast"][ids[a]].get("boleh_tembus") or sh["cast"][ids[b]].get("boleh_tembus"):
                    continue
                ra, rb = ((.27 if q_.a.kind == "orang" else .30) * q_.a.size for q_ in (A, B))
                pa = A.world()[0] if A.a.kind == "orang" else A.fk("chest")[0]
                pb = B.world()[0] if B.a.kind == "orang" else B.fk("chest")[0]
                d = np.linalg.norm((pa - pb)[:, :2], axis=1).min()
                if d < (ra + rb) * .85 and ids[a] in vis and ids[b] in vis:
                    q["masalah"].append(f"{ids[a]} x {ids[b]} berdempetan ({d:.2f} < {ra + rb:.2f})")
        if cam["score"] > 1.2 and not (sh.get("cam") or {}).get("kunci_sudut"):
            q["masalah"].append(f"pandangan kamera terhalang (skor {cam['score']:.1f})")
        self.qa.append(q)


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    plan = json.loads(Path(job["plan"]).read_text(encoding="utf-8"))
    out = Path(job["out"])
    out.mkdir(parents=True, exist_ok=True)
    mk = Maker(plan, job["set"], job["cache"])
    t0 = time.time()
    mk.run()
    sc = mk.sc
    tag = job["set"].replace("@", "_")
    rep = Path(job.get("report", out))
    rep.mkdir(parents=True, exist_ok=True)
    (rep / f"qa_{tag}.json").write_text(json.dumps(dict(shots=mk.qa, events=mk.events, sounds=mk.fx.sounds), ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [f"{q['id']}: {m}" for q in mk.qa for m in q["masalah"]]
    print(f"ANIM {tag} shots={len(mk.shots)} bake={time.time() - t0:.1f}s masalah={len(bad)}", flush=True)
    for b in bad:
        print("MASALAH", b, flush=True)
    dev = setup_render(sc, job, plan)
    if job.get("blend"):
        bpy.ops.wm.save_as_mainfile(filepath=job["blend"], compress=True)
    if job["mode"] == "check":
        return
    mine = [f for s in mk.shots for f in range(s["f0"], s["f1"] + 1)]
    if job.get("frames"):
        want = set(job["frames"])
        mine = [f for f in mine if f in want]
    if job.get("range"):
        mine = [f for f in mine if job["range"][0] <= f <= job["range"][1]]
    todo = [f for f in mine if job.get("force") or not (out / f"f_{f:05d}.jpg").exists()]
    t0 = time.time()
    for k, f in enumerate(todo):
        sc.frame_set(f)
        sc.render.filepath = str(out / f"f_{f:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        if (k + 1) % 25 == 0 or k + 1 == len(todo):
            el = time.time() - t0
            print(f"RENDER {tag} {k + 1}/{len(todo)} {el / (k + 1):.2f}s/f sisa={el / (k + 1) * (len(todo) - k - 1) / 60:.1f}m {dev}", flush=True)
    print("DONE", tag, flush=True)


if __name__ == "__main__":
    main()
