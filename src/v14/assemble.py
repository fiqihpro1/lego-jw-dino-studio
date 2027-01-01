"""V14 finishing: grade, bloom, flashes, captions and encoding, streamed straight into ffmpeg."""
from __future__ import annotations

import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .tex import TEXT_FONT, TITLE_FONT

NAMES = {"raka": "#FF9B45", "sinta": "#3ED0C8", "bram": "#B98BFF", "wibi": "#A6EE5C", "nana": "#FF9CC4", "kumis": "#FF5A5F", "boncel": "#FF5A5F", "ujang": "#6BE08A", "dodo": "#6CC8FF"}


# ------------------------------------------------------------------ captions
@lru_cache(512)
def word_image(text, px, col="#FFFFFF"):
    """One caption word: heavy face, black outline, soft drop shadow. Returns premultiplied BGR + alpha."""
    f = ImageFont.truetype(TITLE_FONT, px)
    l, t, r, b = f.getbbox(text)
    o = max(3, int(px * .105))
    pad = o * 3
    im = Image.new("L", (r - l + 2 * pad, int(px * 1.28) + 2 * pad), 0)
    d = ImageDraw.Draw(im)
    pos = (pad - l, pad)
    d.text(pos, text, font=f, fill=255, stroke_width=o, stroke_fill=255)
    edge = np.asarray(im, np.float32) / 255
    sh = np.asarray(im.filter(ImageFilter.GaussianBlur(px * .09)), np.float32) / 255
    sh = np.roll(sh, int(px * .07), 0) * .55
    im2 = Image.new("L", im.size, 0)
    ImageDraw.Draw(im2).text(pos, text, font=f, fill=255)
    fill = np.asarray(im2, np.float32) / 255
    a = np.maximum(edge, sh)
    c = tuple(int(col[i:i + 2], 16) for i in (5, 3, 1))
    grad = np.linspace(1.0, .88, im.size[1])[:, None]
    rgb = np.stack([fill * v * grad for v in c], 2)
    return rgb.astype(np.float32), a.astype(np.float32)


def caption_track(story, tl, plan, upper=True):
    """[(t0, t1, text, colour, emphasis)] one word at a time; words hold until the next one starts."""
    hot = {re.sub(r"\W", "", w).lower() for w in story.get("kata_kunci", [])}
    out = []
    for s in story["adegan"]:
        q = tl["scenes"][s["id"]]
        who = s.get("siapa", "piko")
        col = NAMES.get(who, "#FFFFFF")
        ws = q["words"]
        for i, w in enumerate(ws):
            a = q["t0"] + w["t0"]
            b = q["t0"] + (ws[i + 1]["t0"] if i + 1 < len(ws) else min(w["t1"] + .22, q["dur"]))
            b = min(b, a + 1.1)
            tx = re.sub(r"[.,:;\"]+$|^[\"]+", "", w["w"])
            k = re.sub(r"\W", "", tx).lower() in hot
            out.append((a, b, tx.upper() if upper else tx, "#FFD93B" if k and who not in NAMES else col, k))
    return out


def subtitle_track(story, tl):
    """Long form: short phrases of up to 7 words in sentence case."""
    out = []
    for s in story["adegan"]:
        q = tl["scenes"][s["id"]]
        ws, cur = q["words"], []
        for i, w in enumerate(ws):
            cur.append(w)
            end = i == len(ws) - 1
            if end or len(cur) >= 7 or re.search(r"[.!?,]$", w["w"]) and len(cur) >= 3:
                out.append((q["t0"] + cur[0]["t0"], q["t0"] + (cur[-1]["t1"] + .25 if end else ws[i + 1]["t0"]), " ".join(x["w"] for x in cur), NAMES.get(s.get("siapa", "piko"), "#FFFFFF")))
                cur = []
    return out


@lru_cache(64)
def line_image(text, px, col):
    f = ImageFont.truetype(TEXT_FONT, px)
    l, t, r, b = f.getbbox(text)
    o, pad = max(2, int(px * .07)), int(px * .35)
    im = Image.new("L", (r - l + 2 * pad, int(px * 1.3) + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - l, pad), text, font=f, fill=255, stroke_width=o, stroke_fill=255)
    a = np.asarray(im, np.float32) / 255
    sh = np.asarray(im.filter(ImageFilter.GaussianBlur(px * .12)), np.float32) / 255 * .7
    im2 = Image.new("L", im.size, 0)
    ImageDraw.Draw(im2).text((pad - l, pad), text, font=f, fill=255)
    fill = np.asarray(im2, np.float32) / 255
    c = tuple(int(col[i:i + 2], 16) for i in (5, 3, 1))
    return np.stack([fill * v for v in c], 2).astype(np.float32), np.maximum(a, sh).astype(np.float32)


def _stamp(fr, img, cx, cy, k=1.0, fade=1.0):
    rgb, a = img
    if abs(k - 1) > .01:
        sz = (max(2, int(a.shape[1] * k)), max(2, int(a.shape[0] * k)))
        rgb, a = cv2.resize(rgb, sz, interpolation=cv2.INTER_LINEAR), cv2.resize(a, sz, interpolation=cv2.INTER_LINEAR)
    h, w = a.shape
    x, y = int(cx - w / 2), int(cy - h / 2)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(fr.shape[1], x + w), min(fr.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    sl = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
    al = a[sl][..., None] * fade
    fr[y0:y1, x0:x1] = fr[y0:y1, x0:x1] * (1 - al) + rgb[sl] * fade


def chapter_track(story, tl):
    """Long form: [(t0, t1, 'BAB 1', title)] shown in the corner when a chapter starts."""
    out = []
    for s in story["adegan"]:
        if s.get("bab"):
            t = tl["scenes"][s["id"]]["t0"] + .25
            out.append((t, t + 2.7, f"BAB {len(out) + 1}", s["bab"].upper()))
    return out


def _chapter(f, c, t, W, H):
    """Slide in from the left, hold, slide out."""
    u, v = t - c[0], c[1] - t
    k = 1 - max(0.0, 1 - u / .28) ** 3 if u < .28 else 1 - max(0.0, 1 - v / .22) ** 3 if v < .22 else 1.0
    a, b = word_image(c[2], int(H * .036), "#FFD93B"), word_image(c[3], int(H * .066))
    x0 = W * .045 - (1 - k) * W * .10
    _stamp(f, a, x0 + a[1].shape[1] / 2, H * .085, 1.0, k)
    _stamp(f, b, x0 + b[1].shape[1] / 2, H * .150, 1.0, k)


# ------------------------------------------------------------------ picture finish
@lru_cache(4)
def _vignette(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x / w - .5) / .72) ** 2 + ((y / h - .5) / .74) ** 2)
    return (1 - .30 * np.clip(r - .45, 0, 1) ** 1.6)[..., None].astype(np.float32)


@lru_cache(2)
def _lut():
    """Gentle S curve with lifted blacks and warm highlights, one table per BGR channel."""
    x = np.linspace(0, 1, 256)
    s = x + .17 * (x - .5) * (1 - (2 * x - 1) ** 2)
    b, g, r = s * .985 + .012 * (1 - x), s, s * 1.012 + .004
    return [np.clip(c * 255, 0, 255).astype(np.uint8) for c in (b, g, r)]


def finish(im, sat=1.13, bloom=.20):
    """uint8 BGR -> float32 BGR with grade, bloom and vignette."""
    h, w = im.shape[:2]
    b, g, r = cv2.split(im)
    L = _lut()
    im = cv2.merge([cv2.LUT(b, L[0]), cv2.LUT(g, L[1]), cv2.LUT(r, L[2])])
    f = im.astype(np.float32)
    lum = f @ np.array([.114, .587, .299], np.float32)
    f = lum[..., None] + (f - lum[..., None]) * sat
    sm = cv2.resize(im, (w // 4, h // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
    hi = np.clip(sm - 176, 0, None) * (sm.max(2, keepdims=True) > 205)
    gl = cv2.GaussianBlur(hi, (0, 0), w / 190) + .7 * cv2.GaussianBlur(hi, (0, 0), w / 55)
    f += cv2.resize(gl, (w, h), interpolation=cv2.INTER_LINEAR) * bloom * 2.2
    return f * _vignette(w, h)


def _flashes(plan):
    """White pops on explosions and crash zooms: {frame: strength}."""
    out = {}
    for s in plan["shots"]:
        for e in s.get("aksi", []):
            if e["a"] in ("jebol", "pecah_tabung"):
                f = s["f0"] + int(e.get("t", 0) * plan["fps"])
                for k, v in enumerate((.75, .45, .22, .10)):
                    out[f + k] = v
        if s["cam"].get("move") == "kejut":
            for k, v in enumerate((.30, .12)):
                out[s["f0"] + k] = max(out.get(s["f0"] + k, 0), v)
    return out


def render_video(story, plan, tl, frames_dir, audio, dst, crf=17, preset="medium", captions=True, f0=1, f1=None, scale=None):
    """Compose every frame and encode with the mixed sound."""
    fps, W, H = plan["fps"], plan["w"], plan["h"]
    f1 = f1 or plan["frames"]
    short = plan["format"] == "short"
    caps = caption_track(story, tl, plan) if short else subtitle_track(story, tl)
    flash = _flashes(plan)
    chap = [] if short else chapter_track(story, tl)
    px = int(W * (.118 if short else .030))
    cap_y = {n: s["teks_y"] for s in plan["shots"] if s.get("teks_y") for n in range(s["f0"], s["f1"] + 1)}
    fd = Path(frames_dir)

    def compose(n):
        p = fd / f"f_{n:05d}.jpg"
        im = cv2.imread(str(p)) if p.exists() else None
        if im is None:
            arr = np.fromfile(p, np.uint8) if p.exists() else None
            im = cv2.imdecode(arr, cv2.IMREAD_COLOR) if arr is not None else np.zeros((H, W, 3), np.uint8)
        if im.shape[:2] != (H, W):
            im = cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4)
            im = cv2.addWeighted(im, 1.55, cv2.GaussianBlur(im, (0, 0), 1.3), -.55, 0)      # crisp up the upscale
        f = finish(im)
        if n in flash:
            f += (255 - f) * flash[n]
        for c in chap:
            if c[0] <= (n - .5) / fps < c[1]:
                _chapter(f, c, (n - .5) / fps, W, H)
        if captions:
            t = (n - .5) / fps
            for c in caps:
                if c[0] <= t < c[1]:
                    if short:
                        u = t - c[0]
                        size = px
                        img = word_image(c[2], size, c[3])
                        while img[1].shape[1] > W * .94:
                            size = int(size * .9)
                            img = word_image(c[2], size, c[3])
                        pop = 1 + .22 * max(0.0, 1 - u / .09) + (.08 if c[4] else 0)
                        _stamp(f, img, W / 2, H * cap_y.get(n, .715), pop)
                    else:
                        _stamp(f, line_image(c[2], px, c[3]), W / 2, H * .905, 1.0, min(1, (t - c[0]) / .08 + .2))
                    break
        return np.clip(f, 0, 255).astype(np.uint8).tobytes()
    vf = ["-vf", f"scale={scale}:flags=lanczos"] if scale else []
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-ss", f"{(f0 - 1) / fps:.4f}", "-i", str(audio)]
    cmd += vf + ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-t", f"{(f1 - f0 + 1) / fps:.4f}"]
    cmd += ["-movflags", "+faststart", str(dst)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with ThreadPoolExecutor(8) as ex:
        it = iter(range(f0, f1 + 1))
        pend = [ex.submit(compose, n) for _, n in zip(range(24), it)]
        while pend:
            pr.stdin.write(pend.pop(0).result())
            n = next(it, None)
            if n is not None:
                pend.append(ex.submit(compose, n))
    pr.stdin.close()
    if pr.wait() != 0:
        raise RuntimeError("ffmpeg gagal menyusun video")
    return dst


def check_frames(frames_dir, plan, f0=1, f1=None):
    """Missing, black, blown or frozen frames. Returns a list of problems."""
    f1 = f1 or plan["frames"]
    cuts = {s["f0"] for s in plan["shots"]}
    fd, bad = Path(frames_dir), []
    miss = [n for n in range(f0, f1 + 1) if not (fd / f"f_{n:05d}.jpg").exists()]
    if miss:
        bad.append(f"{len(miss)} frame belum ada, mulai {miss[0]}")

    def load(n):
        p = fd / f"f_{n:05d}.jpg"
        if not p.exists():
            return None
        a = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_REDUCED_GRAYSCALE_8)
        return None if a is None else a.astype(np.float32)
    with ThreadPoolExecutor(8) as ex:
        ims = list(ex.map(load, range(f0, f1 + 1)))
    still = 0
    for i, a in enumerate(ims):
        n = f0 + i
        if a is None:
            continue
        if a.mean() < 9:
            bad.append(f"frame {n} hampir hitam")
        if a.mean() > 236:
            bad.append(f"frame {n} terlalu putih")
        if i and ims[i - 1] is not None and n not in cuts:
            still = still + 1 if np.abs(a - ims[i - 1]).mean() < .10 else 0
            if still == int(plan["fps"] * .3):
                bad.append(f"gambar diam di sekitar frame {n}")
    return bad


def thumbnail(frames_dir, plan, n, text, dst, y=None):
    """Cover picture from a rendered frame plus a short headline. ``y`` places the first line (0 top, 1 bottom)."""
    W, H = plan["w"], plan["h"]
    im = cv2.imdecode(np.fromfile(Path(frames_dir) / f"f_{n:05d}.jpg", np.uint8), cv2.IMREAD_COLOR)
    f = finish(cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4), 1.22, .24)
    f = 255 * np.clip(f / 255, 0, 1) ** .80                         # covers are seen tiny, so lift the midtones
    y = y or (.74 if W < H else .72)
    lines = text.upper().split("|")
    px = int(W * (.185 if W < H else .105))
    for i, ln in enumerate(lines):
        size = px
        img = word_image(ln, size, "#FFD93B" if i % 2 else "#FFFFFF")
        while img[1].shape[1] > W * .95:
            size = int(size * .92)
            img = word_image(ln, size, "#FFD93B" if i % 2 else "#FFFFFF")
        _stamp(f, img, W / 2, H * y + i * size * 1.02)
    cv2.imencode(".jpg", np.clip(f, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tofile(str(dst))
    return dst


def save_srt(story, tl, dst):
    def ts(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    rows = [f"{i + 1}\n{ts(a)} --> {ts(b)}\n{tx}\n" for i, (a, b, tx, _) in enumerate(subtitle_track(story, tl))]
    Path(dst).write_text("\n".join(rows), encoding="utf-8")
    return dst


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))
