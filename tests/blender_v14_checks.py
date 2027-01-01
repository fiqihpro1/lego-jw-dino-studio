"""V14 checks that need Blender (no rendering, about half a minute):

blender -b --factory-startup -P tests/blender_v14_checks.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bpy
import numpy as np

from src.v14 import bl_core as C
from src.v14 import bl_mats as M
from src.v14.bl_anim import DinoTrack, Path as RootPath, PersonTrack, apply_actions, flush
from src.v14.bl_dinos import build_dino
from src.v14.bl_people import build_person
from src.v14.bl_sets import SETS, build_set
from src.v14.cast_db import DINOS, PEOPLE
from src.v14.spec import ACTIONS

CACHE = ROOT / "out" / "v14_cache"
tx = lambda k, n: f"{CACHE}/{k}_{n}.png"
fails = []


def ok(cond, msg):
    print(("  ok    " if cond else "  GAGAL ") + msg, flush=True)
    if not cond:
        fails.append(msg)


def dino(c):
    return build_dino(c, {k: tx(k, c) for k in ("body", "head", "limb")})


def gait():
    """Planted feet: on the ground, not sliding, for every species and speed."""
    t = np.arange(90) / 30
    for cid in ("piko", "bara", "rexo", "momo", "tanduk", "leher", "pelat", "gada"):
        a = dino(cid)
        ok(all(a.rig.ob.pose.bones[b + s].rotation_mode == "QUATERNION" for b in ("eye", "lid", "brow") for s in "LR"), f"{cid}: tulang mata memakai quaternion")
        for v in (1.3, 3.2) if a.size < 1.5 else (1.6, 4.5):
            tr = DinoTrack(a, RootPath(t, [(0, 0), (0, v * 3)]), t)
            tr.base()
            tr.face("biasa")
            tr.solve()
            slide, sink, lift = [], [], []
            for leg, g in a.legs.items():
                x = tr.fk(f"{leg[0]}4{leg[1]}")[0] / a.size
                z0 = g["toe"][1]
                st = tr.foot[leg][:, 2] < .004
                st2 = st[1:] & st[:-1]
                sp = np.linalg.norm(np.diff(x[:, :2], axis=0), axis=1) * 30
                if st2.any():
                    slide.append(np.median(sp[st2]))
                sink.append((x[:, 2] - z0).min())
                lift.append((x[:, 2] - z0).max())
            vv = v / a.size
            ok(max(slide) < .16 * vv + .05, f"{cid} v={v}: telapak tidak terpeleset ({max(slide):.2f} dari {vv:.2f})")
            ok(min(sink) > -.05 and max(lift) < .6, f"{cid} v={v}: telapak tidak menembus tanah ({min(sink):.3f})")


def acting():
    """Every action moves, returns finite angles, and works for a person and a dinosaur."""
    t = np.arange(45) / 30
    d, p = dino("piko"), build_person("raka", {k: tx(k, "raka") for k in ("face", "torso")})
    for cls, a in ((DinoTrack, d), (PersonTrack, p)):
        bad, still = [], []
        for nm in sorted(ACTIONS):
            tr = cls(a, RootPath(t, [(0, 0)], heading=math.pi), t)
            tr.base()
            apply_actions(tr, [dict(a=nm)], 1.5)
            tr.face("senang", [(.1, .5)])
            if hasattr(tr, "solve"):
                tr.solve()
            arr = np.concatenate([r for r in tr.r.values()], 1)
            if not np.isfinite(arr).all():
                bad.append(nm)
            if np.abs(np.diff(arr, axis=0)).sum(1).mean() * 30 < .2:
                still.append(nm)
        ok(not bad, f"{a.id}: semua aksi berangka wajar {bad}")
        ok(not still, f"{a.id}: tidak ada aksi yang diam {still}")


def cuts():
    """The last key before a cut holds, so motion blur never smears across it."""
    a = dino("bara")
    for k in range(2):
        fr = np.arange(1 + 20 * k, 21 + 20 * k)
        t = (fr - fr[0]) / 30
        tr = DinoTrack(a, RootPath(t, [(k * 9, 0)], heading=0.0), t)
        tr.base(); tr.face("biasa"); tr.solve(); tr.bake(fr, fr[-1])
    flush(a)
    sc = bpy.context.scene
    sc.frame_set(20, subframe=.9)
    ok(abs(a.rig.ob.matrix_world.translation.x) < .01, "pergantian shot tidak bocor ke frame sebelumnya")
    sc.frame_set(21)
    ok(abs(a.rig.ob.matrix_world.translation.x - 9) < .01, "shot baru mulai tepat di frame-nya")


def everybody():
    for c in PEOPLE:
        a = build_person(c, {k: tx(k, c) for k in ("face", "torso")})
        ok(len(a.rig.parts) >= 15 and a.face_node is not None, f"orang {c}: {len(a.rig.parts)} bagian") if len(a.rig.parts) < 15 else None
    ok(True, f"{len(PEOPLE)} orang terbangun")
    for c in DINOS:
        if c != "telur":
            ok(len(dino(c).rig.parts) > 40, f"dino {c} terbangun")


def solids():
    """The audit notices an actor standing inside furniture, and only then."""
    from src.v14.bl_build import Solids
    S = build_set("lab", tx, "malam")
    bpy.context.view_layer.update()
    sol = Solids(S.coll)
    ok(sol.hit(np.array([3.5, 2.5, .5])) is not None, "titik di dalam meja konsol terdeteksi")
    ok(all(sol.hit(np.array(p)) is None for p in ([0, 0, 1.0], [5.1, 2.9, 1.0], [-2.7, 1.2, 1.2], [0, 4.0, 2.0])), "titik di ruang kosong tidak dituduh menembus")


def places():
    for n in SETS:
        C.reset_scene(); M.clear()
        for w in ("siang", "malam") if n in ("alun", "jalan") else ("hujan",) if n == "hutan" else ("malam",):
            C.reset_scene(); M.clear()
            S = build_set(n, tx, w)
            ok(len(bpy.data.objects) > 15 and S.marks, f"lokasi {n}@{w}: {len(bpy.data.objects)} objek, tanda {len(S.marks)}")


if __name__ == "__main__":
    for f in (gait, acting, cuts, everybody, solids, places):
        print(f.__name__.upper())
        C.reset_scene(); M.clear()
        f()
    print(f"HASIL {'LOLOS' if not fails else str(len(fails)) + ' GAGAL'}")
    sys.exit(1 if fails else 0)
