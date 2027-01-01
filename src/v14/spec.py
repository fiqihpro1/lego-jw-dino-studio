"""V14 story format -> frame accurate shot plan. Pure Python, no Blender.

A story is a list of scenes ("adegan"). Every scene has one spoken line and one or more shots; shots cut on
words of that line. See docs/v14/FORMAT_CERITA.md for the full reference.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

from .cast_db import DINOS, MOODS, PEOPLE, is_dino

FPS = 30
SIZES = ("ECU", "CU", "MCU", "MS", "FS", "WS", "EWS")
MOVES = ("dorong", "tarik", "orbit", "ikut", "geser", "naik", "turun", "kejut", "sambar", "udara", "lewat")
ACTIONS = {"ngobrol", "tunjuk", "ngakak", "tepuk", "sorak", "takut", "kaget", "ngendap", "jongkok", "kasih", "pegang", "tarik", "geleng", "angguk", "dadah", "jatuh", "bahu",
           "pinggang", "ketik", "ngumpet", "peluk", "foto", "joget", "lompat", "jaga", "nangis", "raih", "bangga", "putar", "buka", "panik", "raung", "sedih", "miring", "endus",
           "terkam", "tidur", "hentak", "kibas", "intip", "ngos", "dongak", "goyang", "retak", "merunduk"}
SET_EVENTS = {"jebol", "pecah_tabung", "hilang", "cabut", "buka", "terbuka", "tuas", "percik", "konfeti", "daun", "bata", "kaca", "cairan"}
LIGHTS = {"normal", "alarm", "mati", "korslet", "redup"}
TIMES = {"siang", "senja", "malam", "hujan", "fajar"}


class StoryError(ValueError):
    pass


def norm(w):
    return re.sub(r"[^0-9a-zà-ÿ]+", "", w.lower())


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(story, path):
    """Readable JSON: one line per shot, so a story can be edited by hand."""
    j = lambda v: json.dumps(v, ensure_ascii=False)
    head = [f'  {j(k)}: {j(v)},' for k, v in story.items() if k != "adegan"]
    scenes = []
    for s in story["adegan"]:
        top = ", ".join(f"{j(k)}: {j(v)}" for k, v in s.items() if k != "shot")
        shots = ",\n".join("      " + j(x) for x in s["shot"])
        scenes.append(f'    {{{top}, "shot": [\n{shots}]}}')
    Path(path).write_text("{\n" + "\n".join(head) + '\n  "adegan": [\n' + ",\n".join(scenes) + "\n  ]\n}\n", encoding="utf-8")


# ------------------------------------------------------------------ timing helpers
class Clock:
    """Word clock of one scene, in seconds from the start of the scene."""

    def __init__(self, sid, words, dur):
        self.sid, self.words, self.dur = sid, words, dur

    def word(self, token, after=0.0):
        """'seribu' or 'angka#2' (second time it is spoken)."""
        tok, _, k = token.partition("#")
        k = int(k or 1)
        n = norm(tok)
        for w in self.words:
            if norm(w["w"]) == n:
                k -= 1
                if k == 0:
                    return max(0.0, w["t0"])
        raise StoryError(f"adegan {self.sid}: kata '{token}' tidak ada di kalimatnya. Kata yang ada: {[w['w'] for w in self.words]}")

    def at(self, v):
        """Seconds, '50%' of the scene, or a spoken word."""
        if isinstance(v, (int, float)):
            return float(v)
        v = str(v).strip()
        if re.fullmatch(r"-?\d+(\.\d+)?", v):
            return float(v)
        if v.endswith("%"):
            return self.dur * float(v[:-1]) / 100
        m = re.fullmatch(r"(.+?)([+-]\d+(?:\.\d+)?)", v)
        if m and not re.fullmatch(r"-?\d+(\.\d+)?", m[1]):
            return self.word(m[1]) + float(m[2])
        return self.word(v)


def parse_actions(items, clk, t_shot):
    """'raung@seribu' | 'sorak@0.3~1.2' | 'ngobrol' | {'a': 'tunjuk', 'up': .4, 't': 'kata'} -> dicts in shot time."""
    out = []
    for it in [items] if isinstance(items, (str, dict)) else (items or []):
        k = dict(it) if isinstance(it, dict) else {}
        nm = k.pop("a", None) if isinstance(it, dict) else it
        t = k.pop("t", None)
        if "@" in nm:
            nm, _, t = nm.partition("@")
        if nm not in ACTIONS:
            raise StoryError(f"adegan {clk.sid}: aksi '{nm}' tidak dikenal. Pilihan: {sorted(ACTIONS)}")
        d = {"a": nm, **k}
        if t is not None:
            a, _, b = str(t).partition("~")
            d["t0"] = round(clk.at(a) - (t_shot if not _num(a) else 0), 3)
            if b:
                d["t1"] = round(clk.at(b) - (t_shot if not _num(b) else 0), 3)
        out.append(d)
    return out


def _num(s):
    return bool(re.fullmatch(r"-?\d+(\.\d+)?", str(s).strip()))


def rel(v, clk, t_shot):
    """Event time inside the shot: numbers are seconds from the cut, words are looked up."""
    return round(float(v) if _num(v) else clk.at(v) - t_shot, 3)


def parse_event(e, clk, t_shot):
    d = dict(e) if isinstance(e, dict) else {"a": e}
    if "@" in d["a"]:
        d["a"], _, t = d["a"].partition("@")
        d["t"] = t
    if ":" in d["a"]:
        d["a"], _, d["o"] = d["a"].partition(":")
    if d["a"] not in SET_EVENTS:
        raise StoryError(f"adegan {clk.sid}: kejadian '{d['a']}' tidak dikenal. Pilihan: {sorted(SET_EVENTS)}")
    d["t"] = rel(d.get("t", 0), clk, t_shot)
    return d


def parse_mood(m, clk, t_shot):
    """'takut' or 'takut>senang@bebek' -> base mood, [[t, mood]]."""
    parts = str(m).split(">")
    base, ch = parts[0].strip(), []
    for p in parts[1:]:
        nm, _, t = p.partition("@")
        ch.append([rel(t or .5, clk, t_shot), nm.strip()])
    for q in [base] + [c[1] for c in ch]:
        if q not in MOODS:
            raise StoryError(f"adegan {clk.sid}: mood '{q}' tidak dikenal. Pilihan: {MOODS}")
    return base, ch


def parse_number(v, cid, clk, t_shot):
    """True -> number from the cast, 5 -> fixed, '1>2000@bunyi~2.0' -> counts up."""
    if v is None or v is False:
        return None
    if v is True:
        return [[0, DINOS[cid.split("#")[0]]["angka"]]]
    if isinstance(v, (int, float)):
        return [[0, int(v)]]
    m = re.fullmatch(r"(\d+)>(\d+)(?:@([^~]+))?(?:~(\d+(?:\.\d+)?))?", str(v))
    if not m:
        raise StoryError(f"adegan {clk.sid}: format angka '{v}' salah, contoh: '1>2000@bunyi~1.8'")
    t0 = rel(m[3] or 0.2, clk, t_shot)
    return ["naik", t0, round(t0 + float(m[4] or 1.4), 3), int(m[1]), int(m[2])]


# ------------------------------------------------------------------ crowds
def crowd(spec, sid, taken, seed):
    """{"n": 8, "area": [x0, x1, y0, y1], "do": [...], "mood": [...]} -> individual cast entries."""
    rng = np.random.default_rng(seed)
    pool = spec.get("ids") or [f"tamu{i}" for i in range(1, 13)]
    x0, x1, y0, y1 = spec["area"]
    out, pts = {}, [tuple(t) for t in taken]
    do = spec.get("do", "sorak")
    do = [do] if isinstance(do, str) else do
    mood = spec.get("mood", "senang")
    mood = [mood] if isinstance(mood, str) else mood
    gap = float(spec.get("jarak", .80))
    for i in range(int(spec["n"])):
        best, bd = None, -1
        for _ in range(60):
            p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
            d = min([math.hypot(p[0] - q[0], p[1] - q[1]) for q in pts] or [9])
            if d > bd:
                best, bd = p, d
            if d > gap:
                break
        pts.append(best)
        cid = pool[(i + int(spec.get("mulai", 0))) % len(pool)]
        if cid in out:
            cid = f"{cid}#{i}"
        e = {"at": [round(best[0], 2), round(best[1], 2)], "do": [do[i % len(do)]], "mood": mood[i % len(mood)], "boleh_tembus": True}
        for k in ("dir", "look", "speed", "z"):
            if k in spec:
                e[k] = spec[k]
        if "speed" in e:
            e["speed"] = round(float(e["speed"]) * rng.uniform(.88, 1.12), 2)
            e["dir"] = float(e.get("dir", 180)) + rng.uniform(-7, 7)
        elif isinstance(e.get("dir"), (int, float)):
            e["dir"] = float(e["dir"]) + rng.uniform(-22, 22)
        out[cid] = e
    return out


# ------------------------------------------------------------------ plan
def make_plan(story, timeline, fps=FPS, size=None):
    """timeline: {"scenes": {id: {"t0", "dur", "words": [{"w","t0","t1"}]}}, "total"} from audio.py."""
    short = story.get("format", "short") == "short"
    w, h = size or ((1080, 1920) if short else (1920, 1080))
    shots, prev = [], None
    total = int(round(timeline["total"] * fps))
    for sc in story["adegan"]:
        tl = timeline["scenes"][sc["id"]]
        clk = Clock(sc["id"], tl["words"], tl["dur"])
        starts = []
        for j, sh in enumerate(sc["shot"]):
            if j == 0:
                starts.append(0.0)
            else:
                v = sh.get("di", f"{100 * j / len(sc['shot'])}%")
                starts.append(max(starts[-1] + .30, clk.at(v) - (.04 if not _num(v) else 0)))
        starts.append(tl["dur"])
        if starts[-2] > tl["dur"] - .25:
            raise StoryError(f"adegan {sc['id']}: shot terakhir mulai {starts[-2]:.2f}s, terlalu dekat dengan akhir {tl['dur']:.2f}s")
        for j, sh in enumerate(sc["shot"]):
            a, b = tl["t0"] + starts[j], tl["t0"] + starts[j + 1]
            f0 = int(round(a * fps)) + 1 if shots else 1
            f1 = int(round(b * fps))
            if shots:
                f0 = shots[-1]["f1"] + 1                         # no gaps, no overlaps
            t_shot = (f0 - 1) / fps - tl["t0"]
            sd = sh.get("set", sc.get("set") or (prev or {}).get("_set"))
            name, _, waktu = sd.partition("@")
            shot = dict(id=f"{sc['id']}{chr(97 + j)}" if len(sc["shot"]) > 1 else sc["id"], i=len(shots), set=name, waktu=waktu or "siang", f0=f0, f1=f1, _set=sd, seed=sh.get("seed", 0))
            dur = (f1 - f0 + 1) / fps
            base = {}
            if sh.get("lanjut") and prev and prev["_set"] == sd:
                base = {c: _carry(e, prev["_dur"], dur) for c, e in prev["_raw"].items()}
                for k in ("lampu", "props"):
                    if k in prev and k not in sh:
                        shot[k] = prev[k] if k != "lampu" else ("alarm" if prev[k] == "korslet" else prev[k])
            raw = dict(base)
            for cid, e in (sh.get("cast") or {}).items():
                if e is None:
                    raw.pop(cid, None)
                    continue
                raw[cid] = {**raw.get(cid, {}), **e} if cid in raw and "at" not in e else dict(e)
            groups = sh.get("ramai")
            for g, sp in enumerate([groups] if isinstance(groups, dict) else (groups or [])):
                taken = [e["at"] for e in raw.values() if isinstance(e.get("at"), list)]
                for c, e in crowd(sp, sc["id"], taken, len(shots) * 13 + g).items():
                    while c in raw:
                        c += "#x"
                    raw[c] = e
            cast = {}
            for cid, e in raw.items():
                b0 = cid.split("#")[0]
                if b0 not in DINOS and b0 not in PEOPLE:
                    raise StoryError(f"adegan {sc['id']}: karakter '{cid}' tidak ada di cast_db.py")
                if "at" not in e:
                    raise StoryError(f"adegan {sc['id']}: karakter '{cid}' belum punya posisi 'at'")
                d = {k: v for k, v in e.items() if k not in ("do", "mood", "angka")}
                d["do"] = parse_actions(e.get("do"), clk, t_shot)
                d["mood"], ch = parse_mood(e.get("mood", "biasa"), clk, t_shot)
                if ch:
                    d["mood_ke"] = ch
                num = parse_number(e.get("angka", True if b0 in DINOS and e.get("angka") is not False else None), cid, clk, t_shot)
                if num:
                    d["angka"] = num
                cast[cid] = d
            shot["cast"] = cast
            cam = dict(sh.get("cam") or {})
            if cam.get("size", "MS") not in SIZES or cam.get("move", "dorong") not in MOVES:
                raise StoryError(f"adegan {sc['id']}: cam size/move tidak dikenal: {cam}")
            if "on" not in cam:
                cam["on"] = next(iter(cast))
            shot["cam"] = cam
            ev = [parse_event(x, clk, t_shot) for x in sh.get("aksi", [])]
            if ev:
                shot["aksi"] = ev
            if sh.get("lampu"):
                m, _, t = str(sh["lampu"]).partition("@")
                if m not in LIGHTS:
                    raise StoryError(f"adegan {sc['id']}: lampu '{m}' tidak dikenal")
                shot["lampu"], shot["lampu_t"] = m, rel(t or 0, clk, t_shot)
            if sh.get("props"):
                shot["props"] = {k: _prop(v, clk, t_shot) for k, v in sh["props"].items()}
            for k in ("kwek", "guncang"):
                if sh.get(k) is not None:
                    shot[k] = [rel(x, clk, t_shot) for x in (sh[k] if isinstance(sh[k], list) else [sh[k]])]
            if sh.get("kilat") is not None:
                shot["kilat"] = rel(sh["kilat"], clk, t_shot)
            if sh.get("sfx"):
                shot["sfx"] = [_sfx(x, clk, t_shot) for x in sh["sfx"]]
            for k in ("air_mata", "tanpa_debu", "terang", "teks_y"):
                if sh.get(k) is not None:
                    shot[k] = sh[k]
            who = sc.get("siapa", "narator")
            if who in cast:
                shot["speaker"] = who
                shot["speech"] = [[round(x["t0"] - t_shot, 3), round(x["t1"] - t_shot, 3)] for x in tl["words"] if x["t1"] > t_shot and x["t0"] < t_shot + dur]
            shot["_raw"], shot["_dur"] = raw, dur
            shots.append(shot)
            prev = shot
    if shots:
        shots[-1]["f1"] = max(shots[-1]["f1"], total)
    for s in shots:
        for k in ("_raw", "_dur", "_set"):
            s.pop(k, None)
    return dict(slug=story["slug"], judul=story.get("judul", story["slug"]), format="short" if short else "long", fps=fps, w=w, h=h, frames=shots[-1]["f1"], shots=shots)


def _carry(e, d0, d1):
    """Continue a moving actor from where the previous shot ended."""
    e = {k: v for k, v in e.items() if k not in ("window",)}
    if isinstance(e.get("at"), list):
        if e.get("speed"):
            a = math.radians(float(e.get("dir", 180)))
            e["at"] = [e["at"][0] - math.sin(a) * e["speed"] * d0, e["at"][1] + math.cos(a) * e["speed"] * d0]
        elif isinstance(e.get("to"), list):
            v = [(e["to"][k] - e["at"][k]) / d0 for k in (0, 1)]
            far = math.hypot(*v) > .8
            e["at"] = list(e["to"])
            if far:
                e["to"] = [e["at"][k] + v[k] * d1 for k in (0, 1)]
            else:
                e.pop("to")
            e.pop("via", None)
    return e


def _sfx(x, clk, t_shot):
    """'retak@0.1:0.8' -> name, time (seconds or word), loudness."""
    nm, _, r = x.partition("@")
    r, _, g = r.partition(":")
    return dict(a=nm, t=rel(r or 0, clk, t_shot), g=float(g or .45))


def _prop(v, clk, t_shot):
    if isinstance(v, str) and ">" in v:
        a, _, rest = v.partition(">")
        out = [[0, a.strip()]]
        for p in rest.split(">"):
            pl, _, t = p.partition("@")
            out.append([rel(t or .4, clk, t_shot), pl.strip()])
        return out
    return v


# ------------------------------------------------------------------ audits
SLOP = ("di era modern", "tahukah kamu", "pernahkah kamu", "halo guys", "hai teman-teman", "jangan lupa subscribe", "pada akhirnya kita", "pesan moral", "mari kita")


def audit_story(story):
    """Cheap checks before any voice or render work. Returns (errors, warnings)."""
    err, warn = [], []
    sc = story.get("adegan", [])
    if not sc:
        return ["cerita kosong"], []
    ids = [s["id"] for s in sc]
    if len(set(ids)) != len(ids):
        err.append("id adegan ada yang kembar")
    text = " ".join(s.get("kata", "") for s in sc)
    words = len(text.split())
    short = story.get("format", "short") == "short"
    who, sets, nshot, dino_lead = set(), set(), 0, 0
    for s in sc:
        for sh in s["shot"]:
            nshot += 1
            who |= {c.split("#")[0] for c in (sh.get("cast") or {})}
            sets.add((sh.get("set") or s.get("set") or "").split("@")[0])
            on = (sh.get("cam") or {}).get("on")
            on = on[0] if isinstance(on, list) else on
            dino_lead += bool(isinstance(on, str) and is_dino(on))
        ln = s.get("kata", "")
        for q in re.split(r"[.!?]+", ln):
            if len(q.split()) > 18:
                warn.append(f"{s['id']}: kalimat {len(q.split())} kata, pecah supaya enak didengar")
        for b in SLOP:
            if b in ln.lower():
                err.append(f"{s['id']}: frasa pasaran '{b}'")
        if "—" in ln:
            err.append(f"{s['id']}: pakai koma atau titik, bukan tanda pisah panjang")
    sets.discard("")
    if short and not 60 <= words <= 230:
        warn.append(f"{words} kata; short enak di 90 sampai 190 kata")
    if short and len(sc[0].get("kata", "").split()) > 9:
        warn.append("kalimat pembuka lebih dari 9 kata, hook-nya kurang cepat")
    if len(who) < (8 if short else 12):
        warn.append(f"baru {len(who)} karakter bernama; target minimal {8 if short else 12}")
    if len(sets) < (4 if short else 5):
        warn.append(f"baru {len(sets)} lokasi; target minimal {4 if short else 5}")
    if dino_lead < nshot * .4:
        warn.append(f"dinosaurus hanya memimpin {dino_lead}/{nshot} shot")
    return err, warn
