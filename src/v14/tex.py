"""V14 texture painter (system Python: numpy + Pillow + OpenCV). Everything is drawn from code, no downloads."""
from __future__ import annotations

import math
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .cast_db import FACE_COLS, FACE_ROWS, MOODS, dino, person

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
TITLE_FONT = str(FONT_DIR / "BlackHanSans-Regular.ttf")
TEXT_FONT = str(FONT_DIR / "DMSans-SemiBold.ttf")


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def _ss(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def _mix(a, b, t):
    return a + (b - a) * t[..., None]


def _noise(h, w, cells, seed, octaves=3):
    """Smooth value noise 0..1."""
    rng = np.random.default_rng(seed)
    out, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octaves):
        cy, cx = max(2, int(cells[1] * 2 ** o) + 1), max(2, int(cells[0] * 2 ** o) + 1)
        g = rng.random((cy, cx)).astype(np.float32)
        out += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    return np.clip(out / tot, 0, 1)


def _save(arr, path):
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path)
    return str(path)


# ------------------------------------------------------------------ dinosaur prints
def dino_body(cid, path, W=2048, H=640):
    """u = tail tip..neck, v = back line (top of image) .. belly line (bottom)."""
    d = dino(cid)
    rng = np.random.default_rng(sum(map(ord, cid)))
    u, v = np.meshgrid(np.linspace(0, 1, W, dtype=np.float32), np.linspace(0, 1, H, dtype=np.float32))
    top, top2, belly, st = (rgb(d[k]) for k in ("top", "top2", "belly", "stripe"))
    wob = _noise(H, W, (9, 1.5), 7) - 0.5
    img = _mix(np.broadcast_to(top2, (H, W, 3)), np.broadcast_to(top, (H, W, 3)), _ss(0.02, 0.34, v + wob * 0.12))
    vb = 0.60 + 0.045 * np.sin(u * 38) * (0.4 + wob) + wob * 0.10
    light = top + (belly - top) * 0.30
    img = _mix(img, np.broadcast_to(light, img.shape), _ss(vb - 0.13, vb - 0.02, v) * 0.75)
    img = _mix(img, np.broadcast_to(belly, img.shape), _ss(vb - 0.008, vb + 0.008, v))
    lines = 0.5 + 0.5 * np.cos(u * 2 * math.pi * 62)                                   # belly plates
    img *= (1 - 0.10 * _ss(0.80, 1.0, lines) * _ss(vb + 0.06, vb + 0.16, v))[..., None]
    mask = np.zeros((H, W), np.float32)
    n, L = d.get("n_stripe", 12), d.get("stripe_len", 0.5)
    for k in range(n):
        uc = 0.05 + 0.90 * (k + 0.5) / n + rng.uniform(-0.012, 0.012)
        ln = L * rng.uniform(0.82, 1.15)
        w0 = (0.016 if d.get("pattern") != "band" else 0.024) * rng.uniform(0.8, 1.25)
        t = np.clip(v / ln, 0, 1)
        if d.get("pattern") in ("stripe", "lava"):
            bend = 0.045 * t ** 1.6 + 0.010 * np.sin(v * 22 + k)
            w = w0 * (1 - t ** 1.7) * (1 + 0.35 * np.sin(v * 30 + k * 2))
            m = _ss(0.0016, -0.0016, np.abs(u - uc + bend) - w) * (v < ln)
            uf = uc + 0.030                                                             # forked short stripe
            tf = np.clip(v / (ln * 0.55), 0, 1)
            m = np.maximum(m, _ss(0.0016, -0.0016, np.abs(u - uf + 0.03 * tf) - w0 * 0.55 * (1 - tf ** 1.5)) * (v < ln * 0.55))
        elif d.get("pattern") == "band":
            w = w0 * (1 - 0.55 * t) * (1 + 0.22 * np.sin(v * 26 + k * 3))
            m = _ss(0.0018, -0.0018, np.abs(u - uc + 0.02 * np.sin(v * 9 + k)) - w) * _ss(ln, ln - 0.02, v)
        else:
            m = np.zeros_like(mask)
            for _ in range(7):
                cu, cv, r = uc + rng.uniform(-0.035, 0.035), rng.uniform(0.0, ln), rng.uniform(0.018, 0.050)
                dd = np.sqrt(((u - cu) * W / H * 1.0) ** 2 + (v - cv) ** 2) + (wob * 0.03)
                m = np.maximum(m, _ss(0.004, -0.004, dd - r))
        mask = np.maximum(mask, m)
    img = _mix(img, np.broadcast_to(st, img.shape), mask * 0.96)
    if d.get("pattern") == "lava":                                                     # bright core inside stripes
        core = cv2.erode(mask, np.ones((3, 9), np.uint8), iterations=2)
        img = _mix(img, np.broadcast_to(np.array([255, 190, 230], np.float32), img.shape), core * 0.55)
    img *= (0.97 + 0.06 * _noise(H, W, (60, 16), 3))[..., None]
    return _save(img, path)


def dino_head(cid, path, W=1280, H=960):
    """Side projection: x = -0.25..1.10 head lengths (forward = right), y = 0.62..-0.34 (up = top)."""
    d = dino(cid)
    hd = d.get("head") or dict(L=0.7, W=0.2, H=0.28, eye_y=0.3, eye_z=0.6, eye_r=0.05)
    L = hd["L"]
    x = np.linspace(-0.25, 1.10, W, dtype=np.float32)[None].repeat(H, 0)
    z = np.linspace(0.62, -0.34, H, dtype=np.float32)[:, None].repeat(W, 1)
    top, top2, belly, st = (rgb(d[k]) for k in ("top", "top2", "belly", "stripe"))
    wob = _noise(H, W, (7, 5), 11) - 0.5
    hh = hd["H"] / L
    img = _mix(np.broadcast_to(top, (H, W, 3)), np.broadcast_to(top2, (H, W, 3)), _ss(hh * 0.55, hh * 1.0, z + wob * 0.05))
    line = 0.035 + 0.05 * (1 - np.clip(x, 0, 1)) + wob * 0.025                          # cheek line above the mouth
    light = top + (belly - top) * 0.35
    img = _mix(img, np.broadcast_to(light, img.shape), _ss(line + 0.06, line + 0.01, z))
    img = _mix(img, np.broadcast_to(belly, img.shape), _ss(line + 0.006, line - 0.006, z))
    ex, ez, er = hd["eye_y"], hd["eye_z"] * hh, hd["eye_r"] / L
    mask = np.zeros((H, W), np.float32)
    for k, (cx, a) in enumerate(((-0.16, 0.5), (-0.06, 0.45), (0.05, 0.4))):            # skull stripes
        m = _ss(0.004, -0.004, np.abs(x - cx - (hh - z) * a * 0.5) - 0.020 * np.clip((z - line) / hh, 0, 1)) * (z > line)
        mask = np.maximum(mask, m)
    dx, dz = x - ex, z - ez
    ang = np.arctan2(dz, dx)
    rr = np.hypot(dx, dz * 1.05)
    ring = er * (1.26 + 0.34 * np.exp(-((ang + 0.35) / 0.35) ** 2) * 2.2 + 0.30 * np.exp(-((np.abs(ang) - 2.9) / 0.4) ** 2))
    mask = np.maximum(mask, _ss(0.005, -0.005, rr - ring))                              # eye mask with a cheek streak
    for k in range(3):                                                                  # snout bars
        cx = 0.60 + 0.11 * k
        m = _ss(0.003, -0.003, np.abs(x - cx + (hh - z) * 0.25) - 0.016) * _ss(hh * 0.36, hh * 0.46, z)
        mask = np.maximum(mask, m)
    img = _mix(img, np.broadcast_to(st, img.shape), mask * 0.95)
    return _save(img, path)


def limb_print(cid, path, W=768, H=384):
    d = dino(cid)
    rng = np.random.default_rng(5 + sum(map(ord, cid)))
    u, v = np.meshgrid(np.linspace(0, 1, W, dtype=np.float32), np.linspace(0, 1, H, dtype=np.float32))
    top, top2, belly, st = (rgb(d[k]) for k in ("top", "top2", "belly", "stripe"))
    img = _mix(np.broadcast_to(top, (H, W, 3)), np.broadcast_to(top2, (H, W, 3)), _ss(0.55, 1.0, u) * 0.6)
    img = _mix(img, np.broadcast_to(top + (belly - top) * 0.4, img.shape), _ss(0.62, 0.95, v) * 0.8)
    for k in range(4):
        uc, ln = 0.20 + 0.17 * k, rng.uniform(0.45, 0.62)
        t = np.clip(v / ln, 0, 1)
        m = _ss(0.004, -0.004, np.abs(u - uc + 0.05 * t) - 0.022 * (1 - t ** 1.6)) * (v < ln)
        img = _mix(img, np.broadcast_to(st, img.shape), m * 0.95)
    return _save(img, path)


# ------------------------------------------------------------------ printed faces
class Pen:
    """Antialiased drawing in a 0..100 tile with a 4x supersampled Pillow canvas."""

    def __init__(self, size, bg):
        self.k, self.size = size * 4 / 100.0, size
        self.im = Image.new("RGBA", (size * 4, size * 4), (*[int(c) for c in rgb(bg)], 0))
        self.d = ImageDraw.Draw(self.im)

    def _p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def oval(self, x, y, rx, ry, col, rot=0.0):
        pts = [(rx * math.cos(a), ry * math.sin(a)) for a in np.linspace(0, math.tau, 64)]
        c, s = math.cos(rot), math.sin(rot)
        self.d.polygon(self._p([(x + px * c - py * s, y + px * s + py * c) for px, py in pts]), fill=col)

    def poly(self, pts, col):
        self.d.polygon(self._p(pts), fill=col)

    def curve(self, pts, w, col, taper=False):
        """Smooth stroke through control points."""
        p = np.array(pts, float)
        t = np.linspace(0, 1, 60)
        n = len(p) - 1
        b = sum(np.outer(math.comb(n, i) * t ** i * (1 - t) ** (n - i), p[i]) for i in range(n + 1))
        for i, (x, y) in enumerate(b):
            r = w / 2 * (1 if not taper else 0.35 + 0.65 * math.sin(math.pi * (0.12 + 0.76 * t[i])))
            self.d.ellipse([(x - r) * self.k, (y - r) * self.k, (x + r) * self.k, (y + r) * self.k], fill=col)

    def done(self):
        return self.im.resize((self.size, self.size), Image.Resampling.LANCZOS)


def _hex(h, a=255):
    return (*[int(c) for c in rgb(h)], a)


def _dark(h, f=0.6):
    return tuple(int(c * f) for c in rgb(h)) + (255,)


def face_tile(p, mood, row, size):
    pen = Pen(size, p["skin"])
    blink, talk = row == 1, {2: 1, 3: 2}.get(row, 0)
    ink, white = (22, 16, 16, 255), (255, 255, 255, 255)
    brow, lipc = _hex(p.get("brow", "#2B1B12")), _dark(p["skin"], 0.52)
    if p.get("lips"):
        lipc = _hex(p["lips"])
    ex, ey, bw = 19.0, 46.0, 5.0 * p.get("brow_w", 1.0)
    if p.get("mask"):                                               # burglar mask
        pen.curve([(6, 46), (50, 40), (94, 46)], 27, _hex(p["mask"]))
        for s in (-1, 1):
            pen.oval(50 + s * ex, ey, 11.5, 10.5, _hex(p["skin"]))
    if p.get("stubble"):
        rng = np.random.default_rng(4)
        col = (*_dark(p["skin"], 0.55)[:3], int(150 * p["stubble"]))
        lay = Image.new("RGBA", pen.im.size, (*[int(c) for c in rgb(p["skin"])], 0))
        dl = ImageDraw.Draw(lay)
        for _ in range(520):
            a = rng.uniform(0.05, math.pi - 0.05)
            r = rng.uniform(26, 41)
            x, y = 50 + r * 1.15 * math.cos(a), 58 + r * 0.95 * math.sin(a)
            if 70 < y < 97:
                dl.ellipse([(x - .55) * pen.k, (y - .55) * pen.k, (x + .55) * pen.k, (y + .55) * pen.k], fill=col)
        pen.im.alpha_composite(lay)
    # ---- eyes
    sx, sy = {"takut": (7.0, 8.2), "kaget": (8.2, 9.6), "marah": (5.4, 5.6), "sinis": (5.6, 5.0), "sedih": (6.2, 6.8)}.get(mood, (5.9, 7.0))
    for s in (-1, 1):
        x = 50 + s * ex
        if mood == "ngakak":
            pen.curve([(x - 8, ey + 3), (x, ey - 8), (x + 8, ey + 3)], 3.4, ink)
        elif blink:
            pen.curve([(x - 7.5, ey), (x, ey + 5), (x + 7.5, ey)], 3.2, ink)
        else:
            if mood in ("takut", "kaget"):
                pen.oval(x, ey, sx + 3.2, sy + 3.2, ink)
                pen.oval(x, ey, sx + 1.8, sy + 1.8, white)
                q = 4.0 if mood == "takut" else 4.4
                pen.oval(x, ey, q, q + .6, ink)
                pen.oval(x - 1.5, ey - 1.8, 1.4, 1.5, white)
            else:
                pen.oval(x, ey, sx, sy, ink)
                pen.oval(x - 1.9, ey - 2.6, 2.1, 2.2, white)
                pen.oval(x + 1.9, ey + 2.4, 1.0, 1.0, (255, 255, 255, 200))
            if mood == "marah":
                pen.poly([(x - 10, ey - 12), (x + 10, ey - 12), (x + 10, ey - (6 if s < 0 else 3) + (4 if s < 0 else -1)), (x - 10, ey - (6 if s > 0 else 3) + (4 if s > 0 else -1))], _hex(p["skin"] if not p.get("mask") else p["mask"]))
            if mood == "sinis":
                pen.poly([(x - 9, ey - 10), (x + 9, ey - 10), (x + 9, ey - 1.6), (x - 9, ey - 1.6)], _hex(p["skin"] if not p.get("mask") else p["mask"]))
                pen.curve([(x - 7, ey - 1.6), (x + 7, ey - 1.6)], 2.0, ink)
        if p.get("lash") and mood != "ngakak":
            for k, (a, b) in enumerate(((8.5, -3.5), (7.0, -7.0))):
                pen.curve([(x + s * a * 0.72, ey + b * 0.7), (x + s * (a + 2.6), ey + b - 2.0)], 1.7, ink)
        if mood == "sedih" and not blink:
            pen.oval(x + s * 2, ey + 13, 2.3, 3.4, (120, 200, 255, 235))
    # ---- brows
    by = ey - 15
    B = {"biasa": (0, 0), "senang": (-2.5, 1.5), "ngakak": (-4, 2), "takut": (-6.5, 6.5), "marah": (5.5, -6.5), "sedih": (-2, 6.0), "sinis": (1, -3), "kaget": (-9, 1.5)}[mood]
    for s in (-1, 1):
        x = 50 + s * ex
        off = B[0]
        if mood == "sinis" and s > 0:
            off = -6
        inner, outer = by + off - B[1], by + off + B[1]
        pen.curve([(x - s * 8.5, inner), (x, (inner + outer) / 2 - 3.2), (x + s * 9.5, outer + 1.5)], bw, brow, taper=True)
    # ---- mouth
    my = 74.0
    dark, tongue = (92, 24, 28, 255), (226, 96, 104, 255)

    def open_mouth(w, h, curve=0.0, teeth=True, y=my):
        a = np.linspace(0, math.pi, 30)
        up = [(50 + w * math.cos(t), y - h * 0.34 * math.sin(t) + curve * (abs(math.cos(t)) ** 2)) for t in a]
        lo = [(50 - w * math.cos(t), y + h * 0.95 * math.sin(t) + curve * (abs(math.cos(t)) ** 2)) for t in a]
        pen.poly([(50 + (x - 50) * 1.10, y + (yy - y) * 1.14) for x, yy in up + lo], lipc)
        pen.poly(up + lo, dark)
        pen.oval(50, y + h * 0.66, w * 0.62, h * 0.34, tongue)
        if teeth:
            pen.poly([(50 + (x - 50) * 0.90, yy + h * 0.10) for x, yy in up] + [(50 - w * 0.84, y + h * 0.16 + curve), (50 + w * 0.84, y + h * 0.16 + curve)], white)

    if talk:
        w, h = ((11, 8), (14.5, 15))[talk - 1]
        open_mouth(w, h, {"senang": -3, "ngakak": -4, "marah": 3, "sedih": 3, "takut": 3}.get(mood, 0))
    elif mood == "biasa":
        pen.curve([(39, my), (50, my + 5), (61, my)], 2.9, lipc)
    elif mood == "senang":
        open_mouth(17, 12, -4.5, y=my - 1)
    elif mood == "ngakak":
        open_mouth(19, 20, -5, y=my - 4)
    elif mood == "takut":
        pts = [(50 + 15 * math.cos(t), my + 6.5 * math.sin(t)) for t in np.linspace(0, math.tau, 40)]
        pen.poly([(50 + (x - 50) * 1.13, my + (y - my) * 1.25) for x, y in pts], lipc)
        pen.poly(pts, white)
        for k in range(-3, 4):
            pen.curve([(50 + k * 4.3, my - 5.5), (50 + k * 4.3, my + 5.5)], 1.0, _dark(p["skin"], 0.45))
        pen.curve([(36, my), (64, my)], 1.0, _dark(p["skin"], 0.45))
    elif mood == "marah":
        pen.curve([(37, my + 5), (50, my - 3), (63, my + 5)], 3.4, lipc)
    elif mood == "sedih":
        pen.curve([(39, my + 6), (50, my - 3), (61, my + 6)], 3.0, lipc)
    elif mood == "sinis":
        pen.curve([(39, my + 2), (53, my + 5), (65, my - 6)], 3.1, lipc)
    elif mood == "kaget":
        pen.oval(50, my + 2, 8.6, 11.0, lipc)
        pen.oval(50, my + 2, 6.8, 9.2, dark)
        pen.oval(50, my + 7, 4.4, 3.4, tongue)
    if p.get("mustache"):
        m = _hex(p["mustache"])
        for s in (-1, 1):
            pen.curve([(50, my - 9.5), (50 + s * 12, my - 11.5), (50 + s * 22, my - 4), (50 + s * 27, my - 11)], 6.4, m, taper=True)
    for s in (-1, 1):                                               # cheeks
        if mood in ("senang", "ngakak") or p.get("kid"):
            pen.oval(50 + s * 31, 62, 5.2, 3.6, (236, 120, 96, 70))
    return pen.done()


def face_atlas(cid, path, tile=320):
    p = person(cid)
    im = Image.new("RGBA", (tile * FACE_COLS, tile * FACE_ROWS), (*[int(c) for c in rgb(p["skin"])], 0))
    for c, mood in enumerate(MOODS):
        for r in range(FACE_ROWS):
            im.paste(face_tile(p, mood, r, tile), (c * tile, r * tile))
    im.save(path)
    return str(path)


# ------------------------------------------------------------------ torso prints
def torso(cid, path, S=640):
    """Front print of the torso trapezoid (x = -0.34..0.34, z = 0..0.58)."""
    p = person(cid)
    k = S * 3
    im = Image.new("RGBA", (k, k), (*[int(c) for c in rgb(p["top"])], 0))
    d = ImageDraw.Draw(im)
    u = k / 100.0

    def P(*pts):
        return [(x * u, y * u) for x, y in pts]

    def line(a, b, w, col):
        d.line(P(a, b), fill=col, width=int(w * u))
        for x, y in P(a, b):
            d.ellipse([x - w * u / 2, y - w * u / 2, x + w * u / 2, y + w * u / 2], fill=col)

    def rect(x0, y0, x1, y1, col, r=1.5, out=None):
        d.rounded_rectangle([x0 * u, y0 * u, x1 * u, y1 * u], r * u, fill=col, outline=out, width=int(0.7 * u))

    skin, kind, top = _hex(p["skin"]), p["print"], p["top"]
    shade = _dark(top, 0.72)
    neck = P((38, 0), (62, 0), (56, 12), (50, 16), (44, 12))
    if kind == "vest":
        v, vd, vl = _hex(p["vest"]), _dark(p["vest"], 0.66), tuple(min(255, int(c * 1.16)) for c in rgb(p["vest"])) + (255,)
        d.polygon(neck, fill=skin)
        d.polygon(P((38, 0), (30, 0), (44, 20), (50, 16)), fill=_hex("#FFF8E8")); d.polygon(P((62, 0), (70, 0), (56, 20), (50, 16)), fill=_hex("#FFF8E8"))
        for s in (0, 1):
            f = (lambda x: 100 - x) if s else (lambda x: x)
            d.polygon(P((f(0), 0), (f(29), 0), (f(41), 34), (f(39), 100), (f(0), 100)), fill=v)
            line((f(29), 0), (f(41), 34), 1.6, vd); line((f(41), 34), (f(39), 100), 1.6, vd)
            rect(min(f(10), f(33)), 50, max(f(10), f(33)), 74, vl, 2, vd); rect(min(f(10), f(33)), 50, max(f(10), f(33)), 57, v, 2, vd)
            d.ellipse([(f(21.5) - 1.6) * u, 58.4 * u, (f(21.5) + 1.6) * u, 61.6 * u], fill=_hex("#F4D06A"))
            line((f(8), 26), (f(30), 26), 1.2, vd)
        rect(12, 30, 30, 42, _hex("#2E8B57"), 2)                     # badge
        d.ellipse([18 * u, 32 * u, 26 * u, 40 * u], fill=_hex("#FFD84A"))
        for y in (30, 46, 62, 78):
            d.ellipse([48.6 * u, y * u, 51.4 * u, (y + 2.8) * u], fill=_dark(top, 0.6))
    elif kind == "field":
        d.polygon(P((30, 0), (70, 0), (50, 26)), fill=_hex(p["hat_col"]))
        line((50, 24), (50, 100), 1.4, shade)
        for x0 in (12, 60):
            rect(x0, 44, x0 + 26, 68, _dark(top, 0.92), 2, shade); rect(x0, 44, x0 + 26, 52, _dark(top, 0.84), 2, shade)
        rect(62, 26, 86, 38, _hex("#C43B3B"), 2)
        rect(72, 27.5, 76, 36.5, (255, 255, 255, 255), .6); rect(69, 30, 79, 34, (255, 255, 255, 255), .6)
        rect(0, 84, 100, 93, _hex("#5A3B22"), 0); rect(43, 82, 57, 95, _hex("#E0B23C"), 2)
    elif kind == "suit":
        d.polygon(P((36, 0), (64, 0), (53, 52), (47, 52)), fill=(250, 250, 250, 255))
        t = _hex(p["tie"])
        d.polygon(P((46, 4), (54, 4), (52, 12), (48, 12)), fill=t); d.polygon(P((48, 12), (52, 12), (55.5, 42), (50, 50), (44.5, 42)), fill=t)
        lap = tuple(min(255, int(c * 1.28)) for c in rgb(top)) + (255,)
        d.polygon(P((36, 0), (26, 0), (30, 26), (47, 54), (47, 44)), fill=lap); d.polygon(P((64, 0), (74, 0), (70, 26), (53, 54), (53, 44)), fill=lap)
        line((50, 54), (50, 100), 1.3, shade)
        for y in (62, 78):
            d.ellipse([52 * u, y * u, 56 * u, (y + 4) * u], fill=_hex("#F2B632"))
        rect(68, 32, 84, 35, shade, 1); d.polygon(P((70, 32), (76, 24), (80, 32)), fill=_hex("#F2B632"))
    elif kind == "lab":
        d.polygon(P((30, 0), (70, 0), (58, 100), (42, 100)), fill=_hex(p["inner"]))
        for y in range(8, 100, 9):
            line((40, y), (60, y), 0.8, _dark(p["inner"], 0.82))
        d.polygon(P((30, 0), (22, 0), (32, 30), (42, 52), (39, 24)), fill=_hex("#FFFFFF")); d.polygon(P((70, 0), (78, 0), (68, 30), (58, 52), (61, 24)), fill=_hex("#FFFFFF"))
        g = (176, 184, 196, 255)
        for a, b in (((30, 0), (42, 52)), ((42, 52), (42, 100)), ((70, 0), (58, 52)), ((58, 52), (58, 100)), ((22, 0), (32, 30)), ((78, 0), (68, 30))):
            line(a, b, 1.1, g)
        rect(8, 56, 32, 76, (238, 241, 246, 255), 2, g); rect(68, 56, 92, 76, (238, 241, 246, 255), 2, g)
        for i, c in enumerate(("#E23B3B", "#2C6FD1", "#1C1C22")):
            rect(12 + i * 5, 48, 14.6 + i * 5, 60, _hex(c), 1)
        rect(69, 30, 89, 46, _hex("#2C6FD1"), 1.5); rect(71, 32, 78, 41, _hex(p["skin"]), 1)
        for y in (33, 36.5, 40):
            line((80.5, y), (87, y), 1.0, (255, 255, 255, 255))
    elif kind == "stripes":
        st = _hex(p.get("stripe", "#23242B"))
        d.polygon(neck, fill=skin)
        for i in range(6):
            d.rectangle([0, (10 + i * 16) * u, k, (18 + i * 16) * u], fill=st)
    elif kind == "apron":
        d.polygon(neck, fill=skin)
        rect(18, 22, 82, 100, (250, 248, 240, 255), 3); line((20, 24), (34, 0), 3.4, (250, 248, 240, 255)); line((80, 24), (66, 0), 3.4, (250, 248, 240, 255))
        f = ImageFont.truetype(TITLE_FONT, int(15 * u)); d.text((50 * u, 44 * u), "BAKSO", font=f, fill=_hex("#C9302A"), anchor="mm")
        rect(28, 60, 72, 82, (236, 230, 214, 255), 3, (190, 180, 160, 255))
    elif kind == "guard":
        for s in (0, 1):
            f = (lambda x: 100 - x) if s else (lambda x: x)
            rect(min(f(4), f(42)), 6, max(f(4), f(42)), 90, _hex("#FF8A1E"), 3)
            for y in (40, 62):
                rect(min(f(4), f(42)), y, max(f(4), f(42)), y + 10, _hex("#F4F6DC"), 0)
        line((20, 0), (26, 34), 5, _hex("#FF8A1E")); line((80, 0), (74, 34), 5, _hex("#FF8A1E"))
        rect(30, 13, 70, 26, _hex("#FFE14A"), 1.5)
        f = ImageFont.truetype(TITLE_FONT, int(8.5 * u)); d.text((50 * u, 19 * u), "JAGA", font=f, fill=(20, 20, 24, 255), anchor="mm")
        rect(0, 90, 100, 100, _hex("#0C0E13"), 0)
    elif kind == "dino_tee":
        d.polygon(neck, fill=skin)
        c = (255, 255, 255, 255)                                     # little long neck dino
        d.ellipse([28 * u, 52 * u, 66 * u, 76 * u], fill=c)
        for x in (34, 42, 52, 59):
            rect(x, 68, x + 5, 84, c, 1.5)
        line((62, 60), (72, 36), 6.5, c); d.ellipse([68 * u, 29 * u, 84 * u, 40 * u], fill=c); line((30, 62), (16, 74), 4, c)
        d.ellipse([76 * u, 32 * u, 78.6 * u, 34.6 * u], fill=(30, 30, 30, 255))
    elif kind == "tourist":
        rng = np.random.default_rng(sum(map(ord, cid)))
        for _ in range(16):
            x, y, r = rng.uniform(4, 96), rng.uniform(6, 96), rng.uniform(4, 7)
            col = [_hex("#FFF3C4"), _hex("#FFFFFF"), _hex("#FFD84A"), _hex("#FF7F6E")][rng.integers(4)]
            for a in range(5):
                q = a * math.tau / 5 + r
                d.ellipse([(x + r * .6 * math.cos(q) - r * .42) * u, (y + r * .6 * math.sin(q) - r * .42) * u, (x + r * .6 * math.cos(q) + r * .42) * u, (y + r * .6 * math.sin(q) + r * .42) * u], fill=col)
            d.ellipse([(x - r * .3) * u, (y - r * .3) * u, (x + r * .3) * u, (y + r * .3) * u], fill=_hex("#E8503A"))
        d.polygon(neck, fill=skin); line((50, 16), (50, 100), 1.2, shade)
        line((30, 0), (44, 52), 2.2, (30, 30, 34, 255)); line((70, 0), (56, 52), 2.2, (30, 30, 34, 255))
        rect(34, 50, 66, 74, (34, 36, 42, 255), 3); d.ellipse([41 * u, 53 * u, 59 * u, 71 * u], fill=(90, 96, 110, 255)); d.ellipse([45 * u, 57 * u, 55 * u, 67 * u], fill=(20, 24, 40, 255))
    elif kind == "pocket":
        d.polygon(neck, fill=skin); line((50, 16), (50, 100), 1.3, shade)
        for y in (28, 46, 64, 82):
            d.ellipse([48.4 * u, y * u, 51.6 * u, (y + 3.2) * u], fill=(255, 255, 255, 255))
        rect(62, 34, 84, 56, _dark(top, 0.9), 2, shade)
    else:
        d.polygon(neck, fill=skin); rect(20, 44, 80, 58, _dark(top, 0.75), 2)
    im.resize((S, S), Image.Resampling.LANCZOS).save(path)
    return str(path)


# ------------------------------------------------------------------ skies
SKY = {
    "siang": dict(top="#1F6FD6", mid="#5FB0F0", low="#CBE8F7", lit="#FFFFFF", shade="#9DB6D6", n=25, sun=(-.55, -.75), haze="#E6F3F4"),
    "senja": dict(top="#3A3F86", mid="#E0696A", low="#FFC36B", lit="#FFB36B", shade="#8A4F86", n=20, sun=(.2, .75), haze="#FFD58A"),
    "malam": dict(top="#050B22", mid="#0E2250", low="#26508C", lit="#5C7FB8", shade="#101C40", n=9, sun=(-.5, -.8), haze="#3563A0"),
    "hujan": dict(top="#1B2534", mid="#334154", low="#5D6C7C", lit="#75879A", shade="#27323F", n=48, sun=(-.2, -.9), haze="#66788A"),
    "fajar": dict(top="#3E63B8", mid="#9DB4EA", low="#FFD9B8", lit="#FFF0DC", shade="#A78FBE", n=20, sun=(.3, .5), haze="#FFE6C8"),
}


def sky(kind, path, W=5120):
    """Equirect painted sky: gradient plus volumetric looking cumulus built from sphere clusters."""
    c, H = SKY[kind], W // 2
    K = int(H * .54)                                                  # only paint down to just below the horizon
    rng = np.random.default_rng(sum(map(ord, kind)))
    el = ((0.5 - (np.arange(H) + .5) / H) * 180.0).astype(np.float32)
    t, m, lw, hz = rgb(c["top"]), rgb(c["mid"]), rgb(c["low"]), rgb(c["haze"])
    g = np.where(el[:, None] > 34, m + (t - m) * _ss(34, 88, el)[:, None], lw + (m - lw) * _ss(0, 34, el)[:, None])
    g = np.where(el[:, None] < 0, lw * .55 + hz * .25, g).astype(np.float32)
    img = np.repeat(g[:K, None], W, 1)
    f = W / 4096
    if kind == "malam":
        for _ in range(1700):
            e, x = math.degrees(math.asin(rng.uniform(.03, 1))), rng.integers(0, W)
            b, r = rng.uniform(70, 235), rng.choice([1, 1, 1, 2])
            cv2.circle(img, (int(x), int((.5 - e / 180) * H)), int(r), (float(b * .92), float(b * .96), float(b)), -1, cv2.LINE_AA)
        mx, my, R = int(W * .30), int((.5 - 34 / 180) * H), int(52 * f)
        pad = R * 7
        ys, xs = slice(max(0, my - pad), min(K, my + pad)), slice(mx - pad, mx + pad)
        yy, xx = np.mgrid[ys, xs].astype(np.float32)
        d = np.hypot(xx - mx, yy - my)
        img[ys, xs] += np.exp(-(d / (R * 1.9)) ** 1.25)[..., None] * np.array([96, 128, 200], np.float32)
        tone = .84 + .16 * _noise(*d.shape, (26, 26), 5)
        img[ys, xs] = _mix(img[ys, xs], np.array([250, 246, 226], np.float32) * tone[..., None], _ss(R + 1, R - 1, d))
    wp = [cv2.resize(_noise(K // 4, W // 4, (100, 31), q, 3) - .5, (W, K), interpolation=cv2.INTER_LINEAR) for q in (21, 22)]
    sl = np.array([*c["sun"], .62])
    sl /= np.linalg.norm(sl)
    lit, shd = rgb(c["lit"]), rgb(c["shade"])
    order = sorted([(rng.uniform(4, 46) if kind != "hujan" else rng.uniform(3, 62), rng.uniform(0, W)) for _ in range(c["n"])], key=lambda q: q[0])
    for e, x0 in order:
        size = (26 + 4.2 * min(e, 40)) * rng.uniform(.7, 1.35) * f
        st = 1 / max(.3, math.cos(math.radians(e)))
        bw, bh = int(size * 4.6 * st), int(size * 2.6)
        y0 = int((.5 - e / 180) * H) - int(bh * .70)
        ys, xs = np.clip(np.arange(y0, y0 + bh), 0, K - 1), (np.arange(bw) + int(x0)) % W
        yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
        ix = np.ix_(ys, xs)
        X, Y = xx + wp[0][ix] * size * .95, yy + wp[1][ix] * size * .95
        h2 = np.zeros((bh, bw), np.float32)
        for _ in range(34):
            u = rng.normal(0, .36)
            if abs(u) > .88:
                continue
            r = size * (.62 * (1 - abs(u)) + .18) * rng.uniform(.55, 1.05)
            px, py = bw / 2 + u * bw * .46, bh * .72 - rng.uniform(.1, 1.0) * r * (1.25 - abs(u))
            m2, mx2 = int(r * 1.5), int(r * 1.5 * st)
            sy, sx_ = slice(max(0, int(py) - m2), min(bh, int(py) + m2)), slice(max(0, int(px) - mx2), min(bw, int(px) + mx2))
            if sy.stop <= sy.start or sx_.stop <= sx_.start:
                continue
            h2[sy, sx_] = np.maximum(h2[sy, sx_], r * r - (((X[sy, sx_] - px) / st) ** 2 + (Y[sy, sx_] - py) ** 2))
        hm = np.sqrt(h2)
        al = _ss(0, size * .20, hm) * _ss(bh * .80, bh * .70, Y * .5 + yy * .5)
        q = max(1, int(size * .035))
        hs = cv2.blur(cv2.blur(hm, (2 * q + 1, 2 * q + 1)), (2 * q + 1, 2 * q + 1))
        gy, gx = np.gradient(hs)
        nz = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
        lam = np.clip((-gx * sl[0] - gy * sl[1] + sl[2]) * nz, 0, 1)
        k = np.clip(.18 + .95 * lam - .30 * _ss(bh * .35, bh * .80, yy), 0, 1)
        col = shd + (lit - shd) * k[..., None]
        fade = float(_ss(-1, 12, e))
        col = col * (.45 + .55 * fade) + hz * (.55 * (1 - fade))
        cur = img[ix]
        img[ix] = cur + (col - cur) * (al * (.95 if kind != "malam" else .7))[..., None]
    img += (hz - img) * (np.exp(-np.abs(el[:K]) / 5.5)[:, None, None] * .55).astype(np.float32)
    low = np.repeat(g[K:, None], W, 1)
    return _save(np.concatenate([img, low]), path)


# ------------------------------------------------------------------ signs and screens
def _font(path, px):
    return ImageFont.truetype(path, int(px))


def _fit(d, text, font, maxw, px):
    while px > 8:
        f = _font(font, px)
        if d.textlength(text, font=f) <= maxw:
            return f
        px *= .94
    return _font(font, px)


def sign(text, path, w=1024, h=320, bg="#1B2A3C", fg="#FFD23F", edge="#F2F2EC", sub=None, stripes=False, grad=None):
    im = Image.new("RGB", (w, h), edge)
    d = ImageDraw.Draw(im)
    e = int(h * .055)
    d.rounded_rectangle([e, e, w - e, h - e], int(h * .09), fill=bg)
    if grad:
        a = np.array(im).astype(np.float32)
        t = np.linspace(0, 1, h)[:, None, None]
        box = np.zeros((h, w, 1), np.float32)
        box[e:h - e, e:w - e] = 1
        im = Image.fromarray((a * (1 - box) + (rgb(bg) * (1 - t) + rgb(grad) * t) * box).astype(np.uint8))
        d = ImageDraw.Draw(im)
    if stripes:
        for k in range(-h, w, int(h * .30)):
            for y0, y1 in ((e, int(h * .17)), (int(h * .83), h - e)):
                d.polygon([(k, y1), (k + h * .15, y1), (k + h * .15 + (y1 - y0), y0), (k + (y1 - y0), y0)], fill="#1A1A1A")
        d.rectangle([0, 0, w, e], fill=edge); d.rectangle([0, h - e, w, h], fill=edge)
    f = _fit(d, text, TITLE_FONT, w * .88, h * (.50 if sub else .60))
    cy = h * (.42 if sub else .5)
    d.text((w / 2 + h * .015, cy + h * .02), text, font=f, fill="#0A0A0A", anchor="mm")
    d.text((w / 2, cy), text, font=f, fill=fg, anchor="mm")
    if sub:
        d.text((w / 2, h * .77), sub, font=_fit(d, sub, TEXT_FONT, w * .84, h * .17), fill="#FFFFFF", anchor="mm")
    im.save(path)
    return str(path)


def board(rows, path, title="PAPAN ANGKA", w=1024, h=1280, warn=10):
    """Glowing score board: rows = [(name, number, colour)]."""
    im = Image.new("RGB", (w, h), "#060B14")
    d = ImageDraw.Draw(im)
    for y in range(0, h, 6):
        d.line([(0, y), (w, y)], fill="#0A1322")
    d.rectangle([0, 0, w, h * .15], fill="#0E2A4A")
    d.text((w / 2, h * .077), title, font=_fit(d, title, TITLE_FONT, w * .9, h * .10), fill="#FFD23F", anchor="mm")
    n = len(rows)
    rh = h * .83 / n
    for i, (nm, num, col) in enumerate(rows):
        y = h * .16 + rh * (i + .5)
        low = num < warn
        d.rounded_rectangle([w * .04, y - rh * .42, w * .96, y + rh * .42], 18, fill="#3A0B12" if low else "#0D1B30", outline="#FF3B47" if low else "#1F3E66", width=6)
        d.ellipse([w * .10, y - rh * .22, w * .10 + rh * .44, y + rh * .22], fill=col)
        d.text((w * .13 + rh * .44, y), nm.upper(), font=_font(TITLE_FONT, rh * .50), fill="#FF6A72" if low else "#EAF2FF", anchor="lm")
        d.text((w * .885, y), str(num), font=_font(TITLE_FONT, rh * .68), fill="#FF3B47" if low else "#7CFF8A", anchor="rm")
    im.save(path)
    return str(path)


def screen(kind, path, w=1024, h=640):
    """Lab and control room monitors."""
    im = Image.new("RGB", (w, h), "#04101C")
    d = ImageDraw.Draw(im)
    cy, rng = (64, 224, 255), np.random.default_rng(len(kind) * 7 + 1)
    for x in range(0, w, 40):
        d.line([(x, 0), (x, h)], fill="#08263A")
    for y in range(0, h, 40):
        d.line([(0, y), (w, y)], fill="#08263A")
    if kind == "dna":
        for i in range(0, w, 12):
            a = i / 60
            y1, y2 = h / 2 + 170 * math.sin(a), h / 2 - 170 * math.sin(a)
            if i % 48 == 0:
                d.line([(i, y1), (i, y2)], fill=(240, 60, 150), width=7)
            for y, c in ((y1, cy), (y2, (255, 210, 63))):
                d.ellipse([i - 13, y - 13, i + 13, y + 13], fill=c)
        d.text((40, 34), "DNA CAMPURAN", font=_font(TITLE_FONT, 62), fill=(255, 255, 255))
    elif kind in ("seribu", "bahaya"):
        bad = kind == "bahaya"
        if bad:
            im.paste((70, 4, 10), (0, 0, w, h)); d = ImageDraw.Draw(im)
        c = (255, 70, 70) if bad else (124, 255, 138)
        d.text((w / 2, 110), "LEPAS!" if bad else "ANGKA DINO", font=_font(TITLE_FONT, 108), fill=(255, 255, 255), anchor="mm")
        d.text((w / 2, h * .58), "1000", font=_font(TITLE_FONT, 330), fill=c, anchor="mm")
    elif kind == "cctv":
        for k in range(4):
            x, y = (k % 2) * w / 2 + 12, (k // 2) * h / 2 + 12
            d.rectangle([x, y, x + w / 2 - 24, y + h / 2 - 24], fill=(18, 60, 66), outline=(90, 200, 190), width=3)
            for _ in range(7):
                a, b = rng.uniform(x + 20, x + w / 2 - 130), rng.uniform(y + 60, y + h / 2 - 90)
                d.rectangle([a, b, a + rng.uniform(30, 110), b + rng.uniform(20, 60)], fill=(40, 120, 116))
            d.text((x + 14, y + 10), f"KAMERA {k + 1}", font=_font(TITLE_FONT, 34), fill=(160, 255, 220))
    elif kind == "grafik":
        pts = [(i, h * .6 - 150 * math.sin(i / 70) * math.exp(-((i % 260) - 130) ** 2 / 3000) - 12 * rng.random()) for i in range(0, w, 6)]
        d.line(pts, fill=(124, 255, 138), width=8)
        for i in range(8):
            v = rng.uniform(40, 190)
            d.rectangle([60 + i * 115, h - 40 - v, 130 + i * 115, h - 40], fill=cy)
        d.text((40, 30), "DETAK JANTUNG", font=_font(TITLE_FONT, 58), fill=(255, 255, 255))
    elif kind == "peta":
        d.polygon([(w * .5 + 330 * math.cos(a) * (1 + .18 * math.sin(a * 3)), h * .52 + 220 * math.sin(a) * (1 + .14 * math.cos(a * 5))) for a in np.linspace(0, math.tau, 60)], fill=(40, 130, 84), outline=(200, 240, 200))
        for nm, x, y in (("LAB", .40, .36), ("KANDANG", .60, .44), ("GEDUNG", .44, .62), ("DERMAGA", .66, .70)):
            d.ellipse([w * x - 13, h * y - 13, w * x + 13, h * y + 13], fill=(255, 80, 80)); d.text((w * x + 20, h * y), nm, font=_font(TITLE_FONT, 36), fill=(255, 255, 255), anchor="lm")
        d.text((40, 24), "PULAU BRIK", font=_font(TITLE_FONT, 64), fill=(255, 210, 63))
    a = np.array(im).astype(np.float32)
    a *= (.90 + .10 * np.cos(np.arange(h) * math.pi / 2.0))[:, None, None]
    return _save(a, path)


def poster(kind, path, w=640, h=900):
    """Flat graphic wall posters and banners."""
    pal = {"rex": ("#0F5B4B", "#F2B632"), "raptor": ("#8E2A1E", "#FFE0A8"), "trike": ("#274B8C", "#F7C548"), "cari": ("#F0E2BE", "#2A1B12")}[kind]
    im = Image.new("RGB", (w, h), pal[0])
    d = ImageDraw.Draw(im)
    d.rectangle([24, 24, w - 24, h - 24], outline=pal[1], width=8)
    if kind == "cari":
        d.text((w / 2, 110), "DICARI", font=_font(TITLE_FONT, 150), fill="#9E1E1E", anchor="mm")
        for s in (-1, 1):
            d.rounded_rectangle([w / 2 + s * 140 - 105, 250, w / 2 + s * 140 + 105, 520], 40, fill="#E0B58A")
            d.rectangle([w / 2 + s * 140 - 105, 330, w / 2 + s * 140 + 105, 390], fill="#1A1A20")
            for q in (-1, 1):
                d.ellipse([w / 2 + s * 140 + q * 44 - 20, 340, w / 2 + s * 140 + q * 44 + 20, 380], fill="#FFFFFF")
        d.text((w / 2, 650), "DUA MALING", font=_fit(d, "DUA MALING", TITLE_FONT, w * .82, 92), fill=pal[1], anchor="mm")
        d.text((w / 2, 770), "HADIAH: BAKSO", font=_font(TITLE_FONT, 64), fill=pal[1], anchor="mm")
    else:
        d.ellipse([w * .14, h * .18, w * .86, h * .18 + w * .72], fill=pal[1])
        c, X = pal[0], lambda x, y: (w * x, h * y)
        if kind == "trike":
            d.pieslice([w * .22, h * .24, w * .66, h * .24 + w * .44], 120, 330, fill=c)
            d.polygon([X(.36, .42), X(.62, .38), X(.86, .52), X(.70, .56), X(.44, .54)], fill=c)
            d.polygon([X(.52, .40), X(.74, .24), X(.60, .42)], fill=c); d.polygon([X(.72, .46), X(.82, .36), X(.79, .49)], fill=c)
        else:
            k = 1.0 if kind == "rex" else .8
            d.polygon([X(.24, .40), X(.34, .30), X(.56, .29), X(.84, .37 if kind == "rex" else .40), X(.82, .43), X(.56, .44), X(.80, .50), X(.56, .53), X(.44, .50), X(.46, .58), X(.24, .58)], fill=c)
            d.ellipse([w * .43, h * .33, w * .49, h * .33 + w * .06 * k], fill=pal[1])
            for q in range(6):
                d.polygon([X(.58 + q * .038, .435), X(.60 + q * .038, .435), X(.59 + q * .038, .465)], fill="#FFFFFF")
        nm = {"rex": "REXO", "raptor": "RAPTOR", "trike": "TANDUK"}[kind]
        d.text((w / 2, h * .82), nm, font=_fit(d, nm, TITLE_FONT, w * .80, 150), fill=pal[1], anchor="mm")
    im.save(path)
    return str(path)


def window(path, w=900, h=990):
    """Evening jungle seen through a paned window."""
    yy = np.linspace(0, 1, h)[:, None, None]
    img = rgb("#16305F") * (1 - yy) + rgb("#5E86BE") * yy
    img = np.repeat(img, w, 1).astype(np.float32)
    rng = np.random.default_rng(8)
    for layer, (col, base, n, r0) in enumerate((("#1E4A5A", .55, 16, .10), ("#173C40", .68, 14, .13), ("#0E2A2A", .82, 12, .17))):
        for _ in range(n):
            x, y = rng.uniform(0, w), h * (base + rng.uniform(-.05, .10))
            for _ in range(7):
                q = r0 * h * rng.uniform(.4, .8)
                cv2.circle(img, (int(x + rng.normal(0, q)), int(y + rng.normal(0, q * .6))), int(q), tuple(float(c) for c in rgb(col)), -1, cv2.LINE_AA)
        img[int(h * (base + .10)):] = rgb(col)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for k in range(4):
        d.rectangle([k * w / 3 - 15, 0, k * w / 3 + 15, h], fill="#4A2D16")
    for k in range(4):
        d.rectangle([0, k * h / 3 - 15, w, k * h / 3 + 15], fill="#4A2D16")
    im.save(path)
    return str(path)


# ------------------------------------------------------------------ cache front end
def texture_path(cache, kind, key):
    return str(Path(cache) / f"{kind}_{key}.png")


def paint(job):
    """(cache, kind, key, extra) -> path. Skips files that already exist."""
    cache, kind, key, extra = job
    path = texture_path(cache, kind, key)
    if os.path.exists(path) and not extra.get("force"):
        return path
    tmp = path[:-4] + f".{os.getpid()}.tmp.png"
    if kind == "sign":
        text, kw = extra["sign"]
        sign(text, tmp, **kw)
    elif kind == "board":
        board(extra["rows"], tmp)
    elif kind == "window":
        window(tmp)
    else:
        {"sky": sky, "screen": screen, "poster": poster, "body": dino_body, "head": dino_head, "limb": limb_print, "face": face_atlas, "torso": torso}[kind](key, tmp)
    os.replace(tmp, path)
    return path
