"""V14 sound: multi-voice narration with a word clock, adaptive synthesized score, synthesized effects, final mix.

Every sound is generated here or spoken by edge-tts, so there are no samples and no music claims.
Drop your own recording at <work>/vo_sendiri/<scene id>.mp3 to replace a line (words are aligned with faster-whisper).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, resample_poly, sosfilt

SR = 48000
TAU = math.tau

# voice, rate, pitch, tape (resample factor: > 1 is smaller and younger), gain dB
VOICES = {
    "id": {
        "piko": ("id-ID-ArdiNeural", "+12%", "+18Hz", 1.13, 0), "raka": ("en-US-BrianMultilingualNeural", "+10%", "+0Hz", 1.0, 0), "sinta": ("id-ID-GadisNeural", "+14%", "+0Hz", 1.0, 0),
        "bram": ("id-ID-ArdiNeural", "+10%", "-16Hz", .96, 0), "wibi": ("id-ID-ArdiNeural", "+34%", "+38Hz", .94, 0), "nana": ("en-US-AvaMultilingualNeural", "+10%", "+8Hz", 1.0, 0),
        "kumis": ("en-US-BrianMultilingualNeural", "+8%", "-20Hz", .95, 0), "boncel": ("id-ID-ArdiNeural", "+6%", "+30Hz", 1.07, 0), "ujang": ("id-ID-ArdiNeural", "+12%", "+4Hz", 1.0, 0),
        "jaga1": ("en-AU-WilliamMultilingualNeural", "+14%", "-6Hz", 1.0, 0), "dodo": ("id-ID-GadisNeural", "+12%", "+30Hz", 1.10, 0), "_": ("id-ID-GadisNeural", "+12%", "+10Hz", 1.0, 0)},
    "en": {
        "piko": ("en-US-AndrewMultilingualNeural", "+5%", "+18Hz", 1.12, 0), "raka": ("en-US-BrianMultilingualNeural", "+8%", "+0Hz", 1.0, 0), "sinta": ("en-US-AvaMultilingualNeural", "+8%", "+0Hz", 1.0, 0),
        "bram": ("en-GB-OliverNeural", "+6%", "-12Hz", .97, 0), "wibi": ("en-AU-WilliamMultilingualNeural", "+12%", "+20Hz", 1.04, 0), "nana": ("en-US-EmmaMultilingualNeural", "+8%", "+6Hz", 1.0, 0),
        "kumis": ("en-US-ChristopherNeural", "+6%", "-10Hz", .96, 0), "boncel": ("en-US-EricNeural", "+6%", "+20Hz", 1.06, 0), "_": ("en-US-EmmaMultilingualNeural", "+8%", "+0Hz", 1.0, 0)},
}


# ------------------------------------------------------------------ io
def decode(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def write_wav(path, x):
    import wave
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if y.ndim == 1 else 2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())


def db(g):
    return 10 ** (g / 20)


def bp(x, lo, hi, o=2):
    return sosfilt(butter(o, [max(10, lo), min(hi, SR * .49)], "band", fs=SR, output="sos"), x)


def lp(x, f, o=2):
    return sosfilt(butter(o, min(f, SR * .49), "low", fs=SR, output="sos"), x)


def hp(x, f, o=2):
    return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)


# ------------------------------------------------------------------ speech
async def _edge(text, v, out, tries=5):
    import edge_tts
    last = None
    for k in range(tries):
        try:
            words = []
            c = edge_tts.Communicate(text, v[0], rate=v[1], pitch=v[2], boundary="WordBoundary")
            with open(out, "wb") as f:
                async for e in c.stream():
                    if e["type"] == "audio":
                        f.write(e["data"])
                    elif e["type"] == "WordBoundary":
                        words.append([e["text"], e["offset"] / 1e7, (e["offset"] + e["duration"]) / 1e7])
            if words:
                return words
        except Exception as ex:
            last = ex
        await asyncio.sleep(.7 * (k + 1))
    raise RuntimeError(f"edge-tts failed for {v[0]}: {last}")


def _align(path, text):
    """Word times for a user recording."""
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=8)
    seg, _ = m.transcribe(str(path), word_timestamps=True, initial_prompt=text)
    got = [(w.word.strip(), w.start, w.end) for s in seg for w in s.words]
    ref = text.split()
    if len(got) == len(ref):
        return [[r, g[1], g[2]] for r, g in zip(ref, got)]
    a, b = got[0][1], got[-1][2]
    ln = np.cumsum([0] + [len(r) + 1 for r in ref]) / sum(len(r) + 1 for r in ref)
    return [[r, a + (b - a) * ln[i], a + (b - a) * ln[i + 1] - .02] for i, r in enumerate(ref)]


def voice_of(who, lang, over=None):
    t = {**VOICES[lang], **{k: tuple(v) for k, v in (over or {}).items()}}
    return t.get(who.split("#")[0], t["_"])


def speak(lines, cache, lang="id", over=None, own=None):
    """lines: [(id, who, text)] -> {id: (mono audio, words)}. Cached by content."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    jobs, meta = [], {}
    for sid, who, text in lines:
        v = voice_of(who, lang, over)
        mine = Path(own) / f"{sid}.mp3" if own else None
        if mine and mine.exists():
            meta[sid] = (mine, None, v, text)
            continue
        say = re.sub(r"\[.*?\]", "", text).strip()
        h = hashlib.sha1(json.dumps([say, v[:3]]).encode()).hexdigest()[:16]
        mp3 = cache / f"{h}.mp3"
        meta[sid] = (mp3, mp3.with_suffix(".json"), v, say)
        if not mp3.with_suffix(".json").exists():
            jobs.append((say, v, mp3))

    async def run():
        sem = asyncio.Semaphore(4)

        async def one(say, v, mp3):
            async with sem:
                w = await _edge(say, v, mp3)
                mp3.with_suffix(".json").write_text(json.dumps(w), encoding="utf-8")
        await asyncio.gather(*[one(*j) for j in {str(j[2]): j for j in jobs}.values()])
    if jobs:
        asyncio.run(run())
    out = {}
    for sid, (mp3, js, v, text) in meta.items():
        x = decode(mp3)
        words = json.loads(js.read_text(encoding="utf-8")) if js else _align(mp3, text)
        k = v[3] if js else 1.0
        if abs(k - 1) > 1e-3:                                   # tape speed: pitch and formants together
            q = 1000
            x = resample_poly(x, q, int(round(q * k)))
            words = [[w, a / k, b / k] for w, a, b in words]
        words = _punct(words, text)
        on = np.nonzero(np.abs(x) > .012)[0]
        a = max(0, on[0] - int(.012 * SR)) if len(on) else 0
        b = min(len(x), on[-1] + int(.05 * SR)) if len(on) else len(x)
        x = x[a:b]
        words = [[w, max(0, p - a / SR), max(.03, q - a / SR)] for w, p, q in words]
        x = hp(x, 85)
        x = x + .18 * bp(x, 2600, 6500)                         # presence
        x = x / (np.sqrt(np.mean(x[np.abs(x) > .02] ** 2)) + 1e-9) * .145 * db(v[4])
        x = np.tanh(x * 1.5) / 1.5
        out[sid] = (x, words)
    return out


def _punct(words, text):
    """Give the spoken tokens back their punctuation so captions read well."""
    ref = text.split()
    out, i = [], 0
    for w, a, b in words:
        n = re.sub(r"\W", "", w.lower())
        for j in range(i, min(i + 4, len(ref))):
            if re.sub(r"\W", "", ref[j].lower()).startswith(n[:4]) or n.startswith(re.sub(r"\W", "", ref[j].lower())[:4] or "~"):
                w, i = ref[j], j + 1
                break
        out.append([w, a, b])
    return out


def timeline(story, cache, own=None):
    """Lay all lines on one clock. Returns (timeline dict, [(t0, audio)])."""
    short = story.get("format", "short") == "short"
    lang = story.get("bahasa", "id")
    lines = [(s["id"], s.get("siapa", "piko"), s["kata"]) for s in story["adegan"] if s.get("kata")]
    vo = speak(lines, cache, lang, story.get("suara"), own)
    t, scenes, clips = float(story.get("awal", .05)), {}, []
    for s in story["adegan"]:
        gap = float(s.get("jeda", .07 if short else .28))
        lead = float(s.get("tunda", 0))
        if s.get("kata"):
            x, w = vo[s["id"]]
            d = lead + len(x) / SR + gap
            d = max(d, float(s.get("min", 0)))
            clips.append((t + lead, x * float(s.get("keras", 1))))
            words = [dict(w=a, t0=round(lead + p, 3), t1=round(lead + q, 3)) for a, p, q in w]
        else:
            d, words = float(s["durasi"]), []
        scenes[s["id"]] = dict(t0=round(t, 4), dur=round(d, 4), words=words)
        t += d
    return dict(scenes=scenes, total=round(t + float(story.get("akhir", .35)), 4)), clips


# ------------------------------------------------------------------ synth basics
def env(n, a=.005, d=.2, s=0.0, r=.05, hold=0.0):
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-5), np.where(t < a + hold, 1, s + (1 - s) * np.exp(-(t - a - hold) / max(d, 1e-4))))
    k = min(n, int(r * SR))
    if k > 1:
        e[-k:] *= np.linspace(1, 0, k)
    return e


def sweep(f):
    return np.cumsum(f) / SR * TAU


def noise(n, seed=0):
    return np.random.default_rng(seed).normal(0, 1, n)


@lru_cache(None)
def _ir(sec=1.6, bright=5200, seed=1):
    n = int(sec * SR)
    t = np.arange(n) / SR
    out = []
    for c in range(2):
        x = noise(n, seed + c) * np.exp(-t * 6.9 / sec)
        x[:int(.012 * SR)] *= .2
        out.append(lp(hp(x, 180), bright))
    ir = np.stack(out, 1)
    return ir / np.sqrt((ir ** 2).sum(0))


def reverb(x, sec=1.6, wet=.25, bright=5200):
    st = np.stack([x, x], 1) if x.ndim == 1 else x
    ir = _ir(sec, bright)
    w = np.stack([fftconvolve(st[:, c], ir[:, c]) for c in range(2)], 1)
    y = np.zeros_like(w)
    y[:len(st)] += st
    return y + w * wet


# ------------------------------------------------------------------ effects
def _clicks(n, count, lo, hi, seed, dec=(.006, .03), spread=None):
    rng = np.random.default_rng(seed)
    y = np.zeros(n)
    for _ in range(count):
        a = int((rng.random() if spread is None else min(.98, rng.exponential(spread))) * n * .9)
        m = int(rng.uniform(.03, .09) * SR)
        f, t = rng.uniform(lo, hi), np.arange(m) / SR
        c = np.sin(TAU * f * t) * np.exp(-t / rng.uniform(*dec)) * rng.uniform(.3, 1)
        y[a:a + m] += c[:max(0, n - a)]
    return y


@lru_cache(None)
def sfx(name, variant=0):
    """Mono or stereo effect, peak about 1."""
    v = variant
    if name == "langkah":
        n = int(.09 * SR); t = np.arange(n) / SR
        y = bp(noise(n, v), 1400, 5200) * np.exp(-t / .008) * .6 + np.sin(TAU * (190 + 14 * v) * t) * np.exp(-t / .018)
    elif name == "hentak":
        n = int(.62 * SR); t = np.arange(n) / SR
        y = np.sin(sweep(34 + 58 * np.exp(-t / .06))) * np.exp(-t / .16) * 1.2 + lp(noise(n, v), 190) * np.exp(-t / .12) * 1.6 + bp(noise(n, v + 9), 900, 3000) * np.exp(-t / .02) * .12
        y = np.tanh(y * 1.5)
    elif name == "raung":
        n = int((1.9 - .12 * (v % 3)) * SR); t = np.arange(n) / SR; T = t[-1]
        k = 1 + .09 * v
        f = k * (62 + 88 * np.exp(-((t - .34) / .30) ** 2) + 22 * np.exp(-((t - .95) / .4) ** 2)) * (1 + .035 * lp(noise(n, v), 22) / .02 * .02)
        ph = sweep(f)
        src = sum(np.sin(ph * h + h) / h ** .75 for h in range(1, 15)) + .7 * sum(np.sin(ph * .5 * h) / h for h in range(1, 7))
        am = .62 + .38 * np.sin(sweep(27 + 9 * np.sin(TAU * .9 * t)))
        air = bp(noise(n, v + 3), 320, 3400) * (.55 + .45 * am)
        e = np.minimum(1, t / .07) * np.clip((T - t) / .75, 0, 1) ** .8
        y = np.tanh((bp(src, 90, 620) * 1.1 + bp(src, 620, 1500) * .9 + air * .55) * am * 1.5) * e
        scr = np.sin(sweep(k * (620 + 420 * np.exp(-((t - .3) / .25) ** 2)) * (1 + .03 * np.sin(TAU * 31 * t)))) * np.exp(-((t - .36) / .30) ** 2)
        y = y + .22 * np.tanh(scr * 2) + .5 * np.sin(sweep(44 + 20 * np.exp(-t / .3))) * e
    elif name == "cicit":
        n = int(.34 * SR); t = np.arange(n) / SR; y = np.zeros(n)
        for a, f0, f1 in ((0, 980, 1650), (.15, 1250, 2050)):
            m = int(.13 * SR); q = np.arange(m) / SR
            f = f0 + (f1 - f0) * np.sin(math.pi * np.minimum(1, q / .11)) * (1 + .05 * v)
            c = np.sin(sweep(f) + 1.8 * np.sin(TAU * 62 * q)) * np.sin(math.pi * q / q[-1]) ** .7
            i = int(a * SR); y[i:i + m] += c
    elif name == "geram":
        n = int(.8 * SR); t = np.arange(n) / SR
        ph = sweep(85 + 20 * np.sin(TAU * 1.6 * t))
        y = bp(sum(np.sin(ph * h) / h ** .6 for h in range(1, 18)) * (.5 + .5 * np.sin(TAU * 24 * t)), 120, 1300) * np.sin(math.pi * t / t[-1]) ** .6
    elif name == "rengek":                                      # big baby whimper
        n = int(1.1 * SR); t = np.arange(n) / SR
        f = 300 + 130 * np.sin(math.pi * np.minimum(1, t / .5)) - 90 * np.clip((t - .5) / .6, 0, 1) + 9 * np.sin(TAU * 6.5 * t)
        ph = sweep(f)
        y = (np.sin(ph) + .55 * np.sin(2 * ph) + .3 * np.sin(3 * ph) + .12 * bp(noise(n, 4), 500, 2500)) * np.sin(math.pi * np.clip(t / t[-1], 0, 1)) ** .8
    elif name == "kwek":
        n = int(.36 * SR); t = np.arange(n) / SR; y = np.zeros(n)
        for a, m, f0, f1, g in ((0, .15, 820, 1180, 1), (.18, .12, 1020, 760, .6)):
            k = int(m * SR); q = np.arange(k) / SR; f = f0 + (f1 - f0) * (q / q[-1]) ** .6
            ph = sweep(f); c = np.tanh(3 * np.sin(ph)) * .6 + .5 * np.sin(2 * ph) + .25 * np.sin(3.01 * ph)
            i = int(a * SR); y[i:i + k] += bp(c, 600, 5200) * np.sin(math.pi * np.minimum(1, q / q[-1])) ** .45 * g
    elif name == "jebol":
        n = int(2.2 * SR); t = np.arange(n) / SR
        y = 1.5 * np.sin(sweep(30 + 70 * np.exp(-t / .09))) * np.exp(-t / .34) + 1.1 * lp(noise(n, 1), 900) * np.exp(-t / .16) + .5 * bp(noise(n, 2), 900, 6000) * np.exp(-t / .09)
        y = np.tanh(y * 1.3) + .62 * _clicks(n, 170, 700, 3600, 3, (.005, .022), .22)
    elif name == "kaca":
        n = int(1.9 * SR); t = np.arange(n) / SR
        y = hp(noise(n, 1), 2500) * np.exp(-t / .07) * .9 + .9 * _clicks(n, 150, 2200, 9500, 5, (.012, .09), .16) + .7 * np.sin(sweep(40 + 60 * np.exp(-t / .07))) * np.exp(-t / .2)
        y += .5 * bp(noise(n, 8), 300, 1800) * np.exp(-((t - .28) / .2) ** 2)
    elif name == "listrik":
        n = int(.9 * SR); t = np.arange(n) / SR; r = np.random.default_rng(v)
        g = np.repeat(r.random(n // 480 + 1) > .5, 480)[:n] * np.exp(-t / .42)
        y = (np.sign(np.sin(TAU * 100 * t)) * .35 + hp(noise(n, 3), 1800) * .9) * g + _clicks(n, 30, 1500, 7000, v, (.002, .008), .3)
    elif name == "sirene":
        n = int(4 * SR); t = np.arange(n) / SR
        k = .5 + .5 * np.sin(TAU * 1.35 * t - math.pi / 2)
        y = lp(np.tanh(2.2 * np.sin(sweep(520 + 330 * k))), 2400)
    elif name == "cabut":
        n = int(.35 * SR); t = np.arange(n) / SR
        y = np.sin(sweep(240 + 760 * np.exp(-t / .018))) * np.exp(-t / .045) + .6 * _clicks(n, 8, 1200, 4000, 2, (.004, .015), .2)
    elif name in ("peti", "konfeti"):
        n = int(1.7 * SR); t = np.arange(n) / SR; y = np.zeros(n)
        if name == "peti":
            y += bp(np.tanh(3 * np.sin(sweep(70 + 46 * np.sin(TAU * 2.1 * t) + 30 * t))) * (.5 + .5 * np.sin(TAU * 17 * t)), 250, 1700) * np.exp(-((t - .28) / .24) ** 2) * .55
        else:
            y += hp(noise(n, 2), 900) * np.exp(-t / .03) + np.sin(sweep(150 + 300 * np.exp(-t / .02))) * np.exp(-t / .07)
        for i, h in enumerate((0, 4, 7, 11, 12, 16, 19, 24)):
            a = int((.16 + i * .062) * SR); q = np.arange(n - a) / SR; f = 1046.5 * 2 ** (h / 12)
            y[a:] += .26 * (np.sin(TAU * f * q) + .4 * np.sin(TAU * 2.76 * f * q)) * np.exp(-q / .38)
    elif name == "tuas":
        n = int(.3 * SR); t = np.arange(n) / SR
        y = _clicks(n, 6, 500, 1800, 3, (.01, .03), .12) + np.sin(TAU * 130 * t) * np.exp(-t / .05)
    elif name == "semak":
        n = int(.7 * SR); t = np.arange(n) / SR
        y = bp(noise(n, v), 1600, 7500) * (.4 + .6 * np.abs(np.sin(TAU * 7 * t))) * np.sin(math.pi * t / t[-1]) ** .8
    elif name == "wus":
        n = int(.46 * SR); t = np.arange(n) / SR; k = np.sin(math.pi * t / t[-1]) ** 1.6
        y = (bp(noise(n, v), 260, 1100) * 1.4 + bp(noise(n, v + 1), 1100, 4200) * k) * k
    elif name == "dum":
        n = int(1.5 * SR); t = np.arange(n) / SR
        y = np.tanh(1.6 * np.sin(sweep(33 + 46 * np.exp(-t / .10))) * np.exp(-t / .42)) + .3 * lp(noise(n, 1), 500) * np.exp(-t / .05)
    elif name == "naik":                                        # riser
        n = int(1.5 * SR); t = np.arange(n) / SR; k = (t / t[-1]) ** 2.2
        y = bp(noise(n, 1), 500, 6000) * k * .7 + np.sin(sweep(180 + 900 * k)) * k * .35
    elif name == "blip":
        n = int(.12 * SR); t = np.arange(n) / SR; f = 660 * 2 ** (v / 12)
        y = (np.sin(TAU * f * t) + .35 * np.sin(TAU * 2 * f * t) + .15 * np.sin(TAU * 3 * f * t)) * np.exp(-t / .035)
    elif name == "ting":
        n = int(1.6 * SR); t = np.arange(n) / SR
        y = sum(a * np.sin(TAU * f * t) * np.exp(-t / d) for f, a, d in ((1318.5, 1, .55), (2637, .5, .35), (3559, .30, .22), (1975.5, .4, .45), (5274, .15, .12)))
    elif name == "wahwah":                                      # comic brass fall
        n = int(1.25 * SR); y = np.zeros(n)
        for i, (a, m, f) in enumerate(((0, .26, 233), (.28, .26, 220), (.56, .66, 207.6))):
            k = int(m * SR); q = np.arange(k) / SR; ph = sweep(f * (1 - .05 * (i == 2) * q / q[-1]) * (1 + .012 * np.sin(TAU * 6 * q) * (i == 2)))
            c = np.tanh(sum(np.sin(ph * h) / h for h in range(1, 12)))
            w = .5 + .5 * np.sin(math.pi * np.minimum(1, q / .2) - math.pi / 2)
            i0 = int(a * SR); y[i0:i0 + k] += (lp(c, 520) * (1 - w) + bp(c, 500, 1700) * w * 1.4) * env(k, .02, 1.5, .5, .09)
    elif name == "jantung":
        n = int(.9 * SR); t = np.arange(n) / SR
        y = sum(g * np.sin(sweep(46 + 26 * np.exp(-np.maximum(0, t - a) / .03))) * np.exp(-np.maximum(0, t - a) / .07) * (t >= a) for a, g in ((0, 1), (.24, .7)))
    elif name == "retak":
        n = int(.5 * SR); y = _clicks(n, 26, 900, 5200, 7 + v, (.002, .010), .16)
    else:
        raise KeyError(name)
    y = y - y.mean()
    return y / (np.abs(y).max() + 1e-9)


CROWD = {
    "tawa": (["Hahahaha!", "Ha ha ha ha ha!", "Hahaha, lucu!"], 6), "teriak": (["Aaaaa!", "Tolooong!", "Lariii!", "Aaaa, kabur!"], 8), "sorak": (["Horeee!", "Yeaaay!", "Hebat!", "Horeee, Piko!"], 8),
}


def crowd_bank(cache):
    """Layered crowd reactions spoken by the free voices, pitched apart."""
    bank = {}
    vs = ["id-ID-ArdiNeural", "id-ID-GadisNeural", "en-US-BrianMultilingualNeural", "en-US-AvaMultilingualNeural", "en-US-EmmaMultilingualNeural"]
    lines, ov = [], {}
    for k, (txt, n) in CROWD.items():
        for i in range(n):
            who = f"_{k}{i}"
            ov[who] = (vs[i % 5], ["+15%", "+30%", "+5%"][i % 3], ["+0Hz", "+25Hz", "+45Hz", "-10Hz"][i % 4], [1.0, 1.12, .94, 1.2][i % 4], 0)
            lines.append((who, who, txt[i % len(txt)]))
    vo = speak(lines, cache, "id", ov)
    for k, (txt, n) in CROWD.items():
        rng = np.random.default_rng(3)
        L = int(2.1 * SR)
        y = np.zeros((L, 2))
        for i in range(n):
            x = vo[f"_{k}{i}"][0]
            for rep in range(2):
                a = int(rng.uniform(0, .35 + .75 * rep) * SR)
                m = min(len(x), L - a)
                p = rng.uniform(.15, .85)
                y[a:a + m] += np.stack([x[:m] * math.cos(p * 1.57), x[:m] * math.sin(p * 1.57)], 1) * rng.uniform(.5, 1)
        y[-int(.5 * SR):] *= np.linspace(1, 0, int(.5 * SR))[:, None]
        bank[k] = y / np.abs(y).max()
    return bank


# ------------------------------------------------------------------ ambience
def ambience(kind, n, seed=0):
    rng = np.random.default_rng(seed + 5)
    t = np.arange(n) / SR
    wind = lp(noise(n, seed), 420) * (.6 + .4 * np.sin(TAU * .13 * t + seed))
    y = np.stack([wind, np.roll(wind, 3100)], 1) * .5
    def chirps(count, lo, hi, ln, fm):
        for _ in range(int(count * n / SR)):
            a, f, m = int(rng.random() * n), rng.uniform(lo, hi), int(rng.uniform(*ln) * SR)
            q = np.arange(m) / SR
            c = np.sin(TAU * f * q + rng.uniform(2, 6) * np.sin(TAU * rng.uniform(*fm) * q)) * np.sin(math.pi * q / max(q[-1], 1e-3)) ** 2 * rng.uniform(.1, .5)
            m = min(m, n - a); p = rng.random()
            y[a:a + m] += np.stack([c[:m] * (1 - p), c[:m] * p], 1)
    if kind in ("alun", "kandang", "dermaga"):
        chirps(2.2, 2300, 5200, (.06, .22), (9, 26)); chirps(.25, 900, 1500, (.2, .5), (4, 9))
    elif kind in ("jalan", "hutan"):
        cr = np.sin(TAU * 4300 * t) * (np.sin(TAU * 23 * t) > .2) * (np.sin(TAU * 1.9 * t) > -.1) * .10
        y += np.stack([cr, np.roll(cr, 9000)], 1); chirps(.5, 500, 900, (.1, .3), (18, 30))
    elif kind in ("lab", "kontrol"):
        y = y * .3 + np.stack([.22 * np.sin(TAU * 60 * t) + .12 * np.sin(TAU * 120.4 * t) + .05 * bp(noise(n, 2), 200, 900)] * 2, 1); chirps(.8, 1400, 2400, (.05, .07), (0, 1))
    elif kind == "lobi":
        y = y * .5 + np.stack([bp(noise(n, 3), 220, 900) * .10 * (.6 + .4 * np.sin(TAU * .7 * t))] * 2, 1)
    elif kind == "sarang":
        y = y * .8; chirps(.5, 700, 1400, (.03, .05), (0, 1))
    return y


def rain(n):
    y = hp(noise(n, 4), 900) * .5 + lp(noise(n, 6), 300) * .8
    return np.stack([y, np.roll(y, 5000)], 1)


# ------------------------------------------------------------------ score
NOTE = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def i_strings(f, n, v=1.0, bright=2600, a=.10):
    t = np.arange(n) / SR
    y = sum(((t * f * d + p) % 1 - .5) for d, p in ((1, 0), (1.006, .3), (.9945, .7), (2.003, .1)))
    return lp(y * (1 + .1 * np.sin(TAU * 5.2 * t)), bright) * env(n, a, 9, .8, min(.18, n / SR * .4)) * .32 * v


def i_stac(f, n, v=1.0):
    m = min(n, int(.24 * SR)); t = np.arange(m) / SR
    y = sum(((t * f * d + p) % 1 - .5) for d, p in ((1, 0), (1.005, .4), (.5, .2)))
    return np.pad(lp(y, 1500 + 1800 * v) * env(m, .006, .085, 0, .03) * .55 * v, (0, n - m))


def i_brass(f, n, v=1.0):
    t = np.arange(n) / SR
    y = np.tanh(1.6 * sum(np.sin(TAU * f * h * t + .2 * h) / h for h in range(1, 10)))
    return (lp(y, 900) + bp(y, 800, 2600) * np.minimum(1, t / .09) * .8) * env(n, .035, 1.2, .55, .10) * .42 * v


def i_pizz(f, n, v=1.0):
    m = min(n, int(.5 * SR)); t = np.arange(m) / SR
    y = (np.sin(TAU * f * t) + .5 * np.sin(TAU * 2 * f * t) * np.exp(-t / .05) + .25 * np.sin(TAU * 3 * f * t) * np.exp(-t / .03)) * np.exp(-t / .13)
    return np.pad((y + bp(noise(m, 1), 900, 3000) * np.exp(-t / .004) * .3) * .6 * v, (0, n - m))


def i_marimba(f, n, v=1.0):
    m = min(n, int(.6 * SR)); t = np.arange(m) / SR
    return np.pad((np.sin(TAU * f * t) * np.exp(-t / .16) + .35 * np.sin(TAU * 3.93 * f * t) * np.exp(-t / .03)) * .6 * v, (0, n - m))


def i_bell(f, n, v=1.0):
    m = int(max(n, 1.3 * SR)); t = np.arange(m) / SR
    return (np.sin(TAU * f * t + 1.3 * np.exp(-t / .25) * np.sin(TAU * 3.5 * f * t)) * np.exp(-t / .55) + .25 * np.sin(TAU * 2 * f * t) * np.exp(-t / .3)) * .42 * v


def i_bass(f, n, v=1.0):
    t = np.arange(n) / SR
    return (np.sin(TAU * f * t) + .45 * np.sin(TAU * 2 * f * t) + .2 * np.sin(TAU * 3 * f * t)) * env(n, .01, .5, .45, .05) * .55 * v


def i_choir(f, n, v=1.0):
    t = np.arange(n) / SR
    y = sum(((t * f * d * (1 + .0025 * np.sin(TAU * (4.6 + d) * t)) + p) % 1 - .5) for d, p in ((1, 0), (1.004, .4), (.997, .8)))
    return (bp(y, 420, 820) + .6 * bp(y, 950, 1350)) * env(n, .22, 9, .9, .25) * .8 * v


def d_taiko(v=1.0):
    n = int(.55 * SR); t = np.arange(n) / SR
    return (np.sin(sweep(52 + 52 * np.exp(-t / .035))) * np.exp(-t / .15) + .35 * lp(noise(n, 1), 700) * np.exp(-t / .03)) * v


def d_snare(v=1.0):
    n = int(.20 * SR); t = np.arange(n) / SR
    return (bp(noise(n, 2), 900, 7000) * np.exp(-t / .045) * .55 + np.sin(TAU * 190 * t) * np.exp(-t / .04) * .5) * v


def d_hat(v=1.0):
    n = int(.06 * SR); t = np.arange(n) / SR
    return hp(noise(n, 3), 6500) * np.exp(-t / .013) * .35 * v


def d_wood(v=1.0, f=880):
    n = int(.09 * SR); t = np.arange(n) / SR
    return np.sin(TAU * f * t) * np.exp(-t / .014) * v


# mood: bpm, chords (root, type) one per bar, arranger
CH = {"m": (0, 3, 7), "M": (0, 4, 7), "5": (0, 7, 12), "s": (0, 5, 7), "d": (0, 3, 6), "7": (0, 4, 10), "M7": (0, 4, 11), "m9": (0, 3, 14)}
MOOD = {
    "kejar": (152, [(38, "m"), (38, "m"), (34, "M"), (33, "M")]), "ceria": (118, [(41, "M"), (38, "m"), (34, "M"), (36, "M")]), "kocak": (112, [(41, "M"), (36, "7"), (41, "M"), (36, "7")]),
    "misteri": (96, [(38, "m"), (39, "M"), (38, "m"), (37, "d")]), "ngendap": (104, [(40, "m"), (40, "m"), (45, "m"), (47, "7")]), "tegang": (132, [(38, "m"), (39, "M"), (38, "m"), (39, "M")]),
    "haru": (76, [(41, "M"), (40, "m"), (38, "m9"), (34, "M7")]), "sedih": (70, [(38, "m9"), (34, "M7"), (41, "M"), (36, "s")]), "menang": (126, [(41, "M"), (36, "M"), (38, "m"), (34, "M")]),
    "gantung": (88, [(38, "m"), (38, "m"), (37, "d"), (39, "M")]),
}


def score(mood, dur, seed=0):
    """Render ``dur`` seconds of a mood, stereo."""
    bpm, prog = MOOD[mood]
    beat = 60 / bpm
    N = int((dur + 2.5) * SR)
    dry, wet = np.zeros((N, 2)), np.zeros((N, 2))
    rng = np.random.default_rng(seed + len(mood))

    def put(x, t, pan=.5, send=.3, g=1.0):
        a = int(t * SR)
        if a >= N or t < 0:
            return
        m = min(len(x), N - a)
        s = np.stack([x[:m] * math.cos(pan * 1.571), x[:m] * math.sin(pan * 1.571)], 1) * 1.25 * g
        dry[a:a + m] += s
        wet[a:a + m] += s * send
    bar, k = beat * 4, 0
    while k * bar < dur:
        t0 = k * bar
        root, ty = prog[k % len(prog)]
        ch = [root + 12 + c for c in CH[ty]]
        nb = int(bar * SR)
        q8, q16 = beat / 2, beat / 4
        if mood in ("kejar", "tegang"):
            pat = [0, 0, 1, 0, 0, 2, 0, 1] if mood == "kejar" else [0, 1, 0, 1, 0, 1, 0, 1]
            for i in range(16):
                put(i_stac(hz(ch[pat[i % 8]] + 12), int(q16 * SR * 1.6), .95 if i % 4 == 0 else .6), t0 + i * q16, .35 + .3 * (i % 2), .25, .85)
            for i in range(8):
                put(i_bass(hz(root), int(q8 * SR), 1 if i % 2 == 0 else .6), t0 + i * q8, .5, .05, .8)
            for i, v in ((0, 1), (1.5, .7), (2, .9), (3, .8), (3.5, .6)):
                put(d_taiko(v), t0 + i * beat, .45, .3, .95)
            for i in range(8):
                put(d_hat(.8 if i % 2 else .5), t0 + i * q8, .65, .1, .8)
            put(d_snare(.9), t0 + beat, .55, .3, .6); put(d_snare(1), t0 + 3 * beat, .55, .3, .6)
            for c in ch:
                put(i_strings(hz(c + 12), nb, .6, 3000, .04), t0, .3 + .2 * (c % 3), .5, .5)
            if k % 2 == 0 or mood == "kejar":
                for i, d in ((0, 1.4), (1.5, .45), (2, 1.6)):
                    put(i_brass(hz(ch[0 if i < 2 else 1] + 12), int(d * beat * SR), .9), t0 + i * beat, .6, .4, .55)
        elif mood in ("ceria", "kocak", "menang"):
            mel = {"ceria": [7, 9, 12, 9, 7, 4, 2, 4], "kocak": [0, 4, 7, 4, 9, 7, 4, 2], "menang": [12, 12, 14, 16, 16, 14, 12, 19]}[mood]
            key = 65
            for i in range(8):
                if rng.random() < .88:
                    put(i_marimba(hz(key + mel[(i + 3 * (k % 2)) % 8]), int(q8 * SR), .9 if i % 2 == 0 else .65), t0 + i * q8, .6, .25, .75)
                put(i_pizz(hz(ch[[0, 2, 1, 2][i % 4]] + 12), int(q8 * SR), .8), t0 + i * q8, .35, .25, .65)
                put(d_hat(.6 if i % 2 else .35), t0 + i * q8, .7, .1, .7)
            for i in (0, 2):
                put(i_bass(hz(root), int(beat * SR), 1), t0 + i * beat, .5, .05, .85); put(i_bass(hz(root + 7), int(beat * SR), .7), t0 + (i + 1) * beat, .5, .05, .8)
                put(d_taiko(.6), t0 + i * beat, .5, .15, .6); put(d_snare(.55) if mood != "kocak" else d_wood(.5), t0 + (i + 1) * beat, .55, .2, .55)
            if mood == "menang":
                for c in ch:
                    put(i_strings(hz(c + 12), nb, .8, 3600), t0, .3 + .2 * (c % 3), .5, .75); put(i_choir(hz(c + 12), nb, .6), t0, .6, .6, .5)
                for i, c in ((0, ch[2] + 12), (1, ch[2] + 12), (1.5, ch[2] + 12), (2, ch[0] + 24), (3, ch[2] + 12)):
                    put(i_brass(hz(c), int(beat * .9 * SR), .9), t0 + i * beat, .55, .45, .6)
                for i in range(8):
                    put(d_taiko(.5 + .5 * (i % 4 == 0)), t0 + i * q8, .45, .25, .55)
            elif mood == "ceria":
                for c in ch:
                    put(i_strings(hz(c + 12), nb, .5, 2400), t0, .4, .5, .55)
        elif mood in ("ngendap", "misteri", "gantung"):
            walk = [0, 3, 5, 6, 7, 6, 5, 3] if mood != "misteri" else [0, 7, 12, 7, 1, 8, 13, 8]
            for i in range(8):
                if mood == "ngendap" or i % 2 == 0 or mood == "misteri":
                    put(i_pizz(hz(root + 12 + walk[i]), int(q8 * SR), .95 if i % 2 == 0 else .6), t0 + i * q8, .42, .35, .95)
            put(i_bass(hz(root), int(beat * 2 * SR), .8), t0, .5, .1, .8)
            for c in ch:
                trem = i_strings(hz(c + 24), nb, .5, 3800, .2) * (.55 + .45 * np.sin(TAU * 11 * np.arange(nb) / SR))
                put(trem, t0, .3 + .2 * (c % 3), .6, .42)
            if mood == "ngendap":
                for i in range(4):
                    put(d_wood(.5, 980 if i % 2 else 740), t0 + (i + .5) * beat, .7, .3, .4)
            if mood == "misteri":
                for i, c in enumerate((ch[2] + 24, ch[1] + 24, ch[0] + 36)):
                    put(i_bell(hz(c), int(beat * SR), .6), t0 + (i + .5) * beat, .65, .6, .5)
            if mood == "gantung":
                put(d_taiko(1), t0, .5, .5, .9); put(d_taiko(.6), t0 + .35 * beat, .5, .5, .8); put(i_choir(hz(ch[0] + 12), nb, .8), t0, .5, .6, .7)
        else:                                                   # haru, sedih
            arp = [0, 1, 2, 1, 2, 1, 0, 1]
            for i in range(8):
                put(i_bell(hz(ch[arp[i] % 3] + 24 + (12 if i == 4 else 0)), int(q8 * SR), .75 if i % 4 == 0 else .5), t0 + i * q8, .6, .55, .62)
            for c in ch:
                put(i_strings(hz(c + 12), nb, .8, 2000 if mood == "sedih" else 2800, .30), t0, .3 + .2 * (c % 3), .6, .75)
            put(i_bass(hz(root), nb, .7), t0, .5, .15, .7)
            if mood == "haru":
                mel = [12, 11, 9, 7][k % 4]
                put(i_strings(hz(65 + mel), nb, .9, 3400, .18), t0, .55, .6, .7); put(i_choir(hz(ch[1] + 12), nb, .7), t0, .5, .6, .6)
        k += 1
    w = np.stack([fftconvolve(wet[:, c], _ir(2.2, 4800, 7)[:, c])[:N] for c in range(2)], 1)
    y = dry + w * 1.6
    y = y / (np.sqrt(np.mean(y[:int(dur * SR)] ** 2)) + 1e-9) * .1
    return np.tanh(y * 1.4) / 1.4


# ------------------------------------------------------------------ mix
def _add(bus, x, t, g=1.0, pan=.5):
    a = int(round(t * SR))
    if x.ndim == 1:
        x = np.stack([x * math.cos(pan * 1.571), x * math.sin(pan * 1.571)], 1) * 1.25
    if a < 0:
        x, a = x[-a:], 0
    m = min(len(x), len(bus) - a)
    if m > 0:
        bus[a:a + m] += x[:m] * g


def _bed(n, segs, make, fade=.30):
    """Crossfaded segments [(t0, t1, key)]."""
    out = np.zeros((n, 2))
    i = 0
    while i < len(segs):
        t0, t1, key = segs[i]
        while i + 1 < len(segs) and segs[i + 1][2] == key:
            i += 1
            t1 = segs[i][1]
        if key:
            L = int((t1 - t0 + 2 * fade) * SR)
            x = make(key, t1 - t0 + 2 * fade)[:L]
            f = min(int(fade * SR), L // 3)
            e = np.ones(len(x))
            e[:f] = np.linspace(0, 1, f) ** .7
            e[-f * 2:] = np.minimum(e[-f * 2:], np.linspace(1, 0, f * 2) ** .8)
            _add(out, x * e[:, None], t0 - (fade if t0 > .1 else 0))
        i += 1
    return out


def mix(story, plan, tl, clips, reports, cache, out_wav):
    """Voice + score + ambience + effects, ducked and mastered to about -14 LUFS."""
    fps = plan["fps"]
    dur = plan["frames"] / fps
    n = int(round(dur * SR))
    vo, fx, mus, amb = (np.zeros((n, 2)) for _ in range(4))
    for t, x in clips:
        _add(vo, x, t)
    lead = {s["id"]: s for s in story["adegan"]}
    segs, last = [], None
    for s in story["adegan"]:
        q = tl["scenes"][s["id"]]
        last = s.get("musik", last)
        segs.append((q["t0"], q["t0"] + q["dur"], last))
    segs[-1] = (segs[-1][0], dur, segs[-1][2])
    mus += _bed(n, segs, lambda k, d: score(k, d))
    amb += _bed(n, [((s["f0"] - 1) / fps, s["f1"] / fps, s["set"]) for s in plan["shots"]], lambda k, d: ambience(k, int(d * SR)), .12)
    if any(s["waktu"] == "hujan" for s in plan["shots"]):
        amb += _bed(n, [((s["f0"] - 1) / fps, s["f1"] / fps, "hujan" if s["waktu"] == "hujan" else None) for s in plan["shots"]], lambda k, d: rain(int(d * SR)) * .9, .12)
    bank = crowd_bank(cache)
    ends = []                                                    # a roar must not leak into the next location
    for s in plan["shots"]:
        if ends and ends[-1][1] == s["set"]:
            ends[-1][0] = s["f1"] / fps
        else:
            ends.append([s["f1"] / fps, s["set"]])

    def here(x, t):
        """Trim a long effect shortly after the picture leaves its location."""
        room = next((e for e, _ in ends if e > t), dur) - t + .30
        m = int(room * SR)
        if len(x) <= m:
            return x
        f = min(m, int(.28 * SR))
        x = x[:m].copy()
        x[-f:] *= np.linspace(1, 0, f)[:, None] if x.ndim == 2 else np.linspace(1, 0, f)
        return x
    rng = np.random.default_rng(1)
    k = 0
    for ev in sorted((e for r in reports for e in r["events"]), key=lambda e: e["f"]):
        t, h = (ev["f"] - 1) / fps, ev["heavy"]
        big = ev["kind"] == "hentak"
        _add(fx, sfx("hentak" if big else "langkah", k % 4), t, (.20 + .34 * h) if big else .035 + .07 * h, rng.uniform(.35, .65))
        k += 1
    gains = dict(jebol=.74, kaca=.66, listrik=.42, sirene=.13, cabut=.6, peti=.55, konfeti=.5, tuas=.5, semak=.35, kwek=.62)
    for e in (e for r in reports for e in r["sounds"]):
        x = sfx(e["nama"])
        if e["nama"] == "sirene":
            m = int(min(e.get("dur", 2), 12) * SR)
            x = np.tile(x, 1 + m // len(x))[:m]
            f = min(m // 4, int(.2 * SR)); x = x * np.minimum(1, np.minimum(np.arange(m), np.arange(m)[::-1]) / max(1, f))
        x = reverb(x, 1.3, .22)
        _add(fx, here(x, (e["f"] - 1) / fps), (e["f"] - 1) / fps, gains.get(e["nama"], .5) * e.get("gain", 1))
    voiced = {"raung": ("raung", .78), "ngakak": ("geram", .0), "terkam": ("raung", .55), "nangis": ("rengek", .42)}
    for i, s in enumerate(plan["shots"]):
        t0 = (s["f0"] - 1) / fps
        mv = s["cam"].get("move")
        if mv in ("sambar", "kejut", "lewat", "udara"):
            _add(fx, reverb(sfx("wus", i % 3), .9, .2), t0 - .06, .34)
        if mv == "kejut":
            _add(fx, sfx("dum"), t0, .42)
        people = [c for c in s["cast"] if c.split("#")[0] not in ("piko",)]
        laugh = sum(any(a["a"] == "ngakak" for a in c["do"]) for c in s["cast"].values())
        scream = sum(any(a["a"] == "panik" for a in c["do"]) for c in s["cast"].values())
        cheer = sum(any(a["a"] == "sorak" for a in c["do"]) for c in s["cast"].values())
        for cnt, nm, g in ((laugh, "tawa", .20), (scream, "teriak", .22), (cheer, "sorak", .20)):
            if cnt >= 2:
                _add(fx, here(reverb(bank[nm], 1.4, .25), t0 + .03), t0 + .03, g * min(1.5, .6 + .12 * cnt))
        for cid, c in s["cast"].items():
            b0 = cid.split("#")[0]
            for a in c["do"]:
                if a["a"] in voiced and b0 in ("rexo", "momo", "bara", "toska", "zila", "piko", "tanduk", "gada", "pelat"):
                    nm, g = voiced[a["a"]]
                    if g:
                        x = sfx(nm, {"momo": 0, "rexo": 2}.get(b0, 5)) if b0 != "piko" else sfx("cicit")
                        _add(fx, here(reverb(x, 2.0, .35, 3800), t0 + max(0, a.get("t0", 0))), t0 + max(0, a.get("t0", 0)), g)
                if b0 == "piko" and a["a"] in ("kaget", "lompat", "miring", "takut", "angguk"):
                    _add(fx, reverb(sfx("cicit", len(cid) % 2), 1.0, .2), t0 + max(0, a.get("t0", 0)) + .04, .16)
            num = c.get("angka")
            if num and num[0] == "naik":
                ts = np.linspace(num[1], num[2], 12)
                for j, q in enumerate(ts):
                    _add(fx, sfx("blip", [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 28][j]), t0 + q, .30)
                _add(fx, reverb(sfx("ting"), 1.8, .35), t0 + num[2], .42)
        for q in s.get("sfx", []):
            _add(fx, reverb(bank[q["a"]] if q["a"] in bank else sfx(q["a"]), 1.3, .25), t0 + q["t"], q["g"])
    # ducking: the score leans back while somebody talks
    e = np.abs(vo).max(1)
    step = SR // 100
    e = np.maximum.reduceat(e, np.arange(0, n, step))
    a = np.zeros(len(e)); lv = 0.0
    for i, q in enumerate(e):
        tg = 1.0 if q > .03 else 0.0
        lv += (tg - lv) * (.35 if tg > lv else .045)
        a[i] = lv
    duck = np.interp(np.arange(n), np.arange(len(a)) * step, a)[:, None]
    M = vo * 1.0 + mus * (1.02 - .58 * duck) * float(story.get("volume_musik", 1)) + fx * (.95 - .58 * duck) + amb * .055
    M = np.stack([hp(M[:, c], 28) for c in range(2)], 1)
    pk = np.abs(M).max(1)                                       # gentle bus compression, then loudness
    lvl = np.sqrt(np.interp(np.arange(n), np.arange(0, n, 480), [np.mean(pk[i:i + 2400] ** 2) for i in range(0, n, 480)]))
    M *= (1 / np.maximum(1, (lvl / .22)) ** .35)[:, None]
    f = int(.02 * SR)
    M[:f] *= np.linspace(0, 1, f)[:, None]; M[-f * 4:] *= np.linspace(1, 0, f * 4)[:, None]
    for _ in range(3):
        L = lufs(M)
        M = limiter(M * db(-14.0 - L))
    write_wav(out_wav, M)
    return dict(lufs=round(lufs(M), 2), puncak_db=round(20 * math.log10(np.abs(M).max()), 2), durasi=round(dur, 2))


def limiter(x, ceil=.86):
    """Look-ahead peak limiter (about -1.3 dBFS)."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    p = maximum_filter1d(np.abs(x).max(1), int(.006 * SR))
    g = np.minimum(1, ceil / np.maximum(p, 1e-6))
    g = -maximum_filter1d(-g, int(.010 * SR))
    return x * uniform_filter1d(g, int(.008 * SR))[:, None]


def lufs(x):
    """Integrated loudness after ITU-R BS.1770-4 (K weighting for 48 kHz, two stage gating)."""
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0)
    y = lfilter([1.0, -2.0, 1.0], [1, -1.99004745483398, .99007225036621], y, axis=0)
    w, h = int(.4 * SR), int(.1 * SR)
    c = np.cumsum(np.vstack([np.zeros((1, 2)), y ** 2]), 0)
    i = np.arange(0, max(1, len(y) - w), h)
    z = ((c[np.minimum(i + w, len(y))] - c[i]) / w).sum(1)
    L = -.691 + 10 * np.log10(z + 1e-12)
    k = L > -70
    if not k.any():
        return -70.0
    r = -.691 + 10 * np.log10(z[k].mean()) - 10
    k &= L > r
    return float(-.691 + 10 * np.log10(z[k].mean()))
