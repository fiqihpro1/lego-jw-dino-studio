"""V5 Crisp 2K Official LEGO Jurassic World Print Decals + Dedicated 3D Reptile Eyeball Iris Textures."""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_DIR_V5 = PROJECT_ROOT / "textures_v5"


def generate_reptile_eyeball_texture(
    out_path: Path,
    iris_rgb: tuple[int, int, int] = (248, 206, 36),
    ring_rgb: tuple[int, int, int] = (196, 118, 18),
    sclera_rgb: tuple[int, int, int] = (224, 174, 28),
) -> Path:
    """Spherical equirectangular texture for a real 3D glossy LEGO reptilian eyeball (pupil centered at u=0.5, v=0.5 facing -Y!)."""
    w, h = 1024, 512
    img = Image.new("RGB", (w, h), sclera_rgb)
    draw = ImageDraw.Draw(img)

    cx, cy = w // 2, h // 2
    # Warm golden-amber outer iris gradient
    for r, col in [
        (175, (28, 22, 16)),      # Crisp dark rim around iris edge
        (160, ring_rgb),          # Deep amber outer iris ring
        (135, iris_rgb),          # Bright LEGO Jurassic World yellow iris!
        (102, (254, 224, 62)),    # Bright inner catch glow
    ]:
        draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=col)

    # Razor-sharp vertical reptilian slit pupil!
    draw.ellipse([(cx - 32, cy - 122), (cx + 32, cy + 122)], fill=(12, 12, 14))
    # Tiny crisp toy-gloss catchlight reflection
    draw.ellipse([(cx + 32, cy - 72), (cx + 68, cy - 34)], fill=(255, 255, 252))
    draw.ellipse([(cx - 56, cy + 40), (cx - 38, cy + 58)], fill=(255, 250, 230))

    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def generate_rexy_sculpt_skin(out_path: Path, is_head: bool = False) -> Path:
    """Crisp official LEGO Rexy (98158) printed graphic skin — NO flat sticker eye (real 3D eye sits in sculpted socket!)."""
    w, h = (1024, 1024) if is_head else (2048, 1024)
    # Classic rich Jurassic Park Rexy earth-brown (#6B4F37)
    img = Image.new("RGB", (w, h), (107, 79, 55))
    draw = ImageDraw.Draw(img)

    if is_head:
        # Dark espresso brow crest & crisp dorsal stripes across snout bridge (exact LEGO 98158 graphic print!)
        draw.rectangle([(0, 0), (w, int(h * 0.22))], fill=(64, 46, 32))
        for sx, sw, sh in [(115, 52, 290), (245, 58, 355), (390, 64, 345), (550, 72, 420), (740, 78, 460), (905, 68, 390)]:
            draw.polygon([(sx - sw // 2, 0), (sx + sw // 2, 0), (sx + 16, sh), (sx - 22, int(sh * 0.62))], fill=(46, 33, 22))
        # Subtle warm ochre jawline trim along mouth edge
        draw.rectangle([(0, int(h * 0.85)), (w, h)], fill=(176, 146, 106))
        # Crisp printed scale spots along snout sides
        rng = random.Random(98158)
        for _ in range(42):
            px, py = rng.randint(60, 620), rng.randint(360, 780)
            rx, ry = rng.randint(7, 15), rng.randint(5, 11)
            draw.ellipse([(px - rx, py - ry), (px + rx, py + ry)], fill=(78, 56, 38))
    else:
        # Clean pale cream-sand sculpted belly keel sweeping up at chest!
        belly_pts = [(0, h)]
        for x in range(0, w + 16, 16):
            u = x / float(w)
            chest_lift = 0.28 * math.exp(-((u / 0.20) ** 2))
            y_l = int(h * (0.72 - chest_lift + 0.03 * math.sin(u * math.pi * 5.0)))
            belly_pts.append((x, y_l))
        belly_pts.append((w, h))
        draw.polygon(belly_pts, fill=(216, 196, 156))

        # Bold dark espresso tiger stripes across dorsal back & tail (crisp graphic toy print!)
        rng = random.Random(98159)
        for i in range(18):
            sx = int(w * (0.06 + i * 0.052))
            sw = rng.randint(42, 68)
            sh = rng.randint(int(h * 0.36), int(h * 0.56))
            draw.polygon([(sx - sw // 2, 0), (sx + sw // 2, 0), (sx + 18, sh), (sx - 24, int(sh * 0.56))], fill=(46, 33, 22))
        # Subtle belly rib lines
        for bx in range(40, w - 40, 76):
            draw.line([(bx, int(h * 0.72)), (bx + 14, int(h * 0.96))], fill=(186, 164, 126), width=8)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    img.save(out_path)
    return out_path


def generate_blue_sculpt_skin(out_path: Path, is_head: bool = False) -> Path:
    """1:1 Official LEGO Velociraptor 'Blue' graphic skin matching 12:26 screenshot — NO flat sticker eye (real 3D eye in socket!)."""
    w, h = (1024, 1024) if is_head else (2048, 1024)
    # Exact cool sea-teal / slate-aqua ABS color of Blue from screenshot (#54A296)
    img = Image.new("RGB", (w, h), (84, 162, 150))
    draw = ImageDraw.Draw(img)

    if is_head:
        # Clean pale cream lower cheek/lip edge
        draw.polygon([(0, h), (0, int(h * 0.78)), (int(w * 0.68), int(h * 0.80)), (w, int(h * 0.72)), (w, h)], fill=(228, 220, 186))
        # Signature pure-white + bright cobalt-blue stripe sweeping gracefully behind eye socket down neck!
        draw.polygon([(520, 310), (700, 235), (890, 260), (w, 335), (w, 525), (860, 445), (690, 395), (520, 385)], fill=(244, 248, 245))
        draw.polygon([(550, 330), (705, 264), (885, 286), (w, 358), (w, 492), (860, 416), (695, 370), (550, 362)], fill=(20, 104, 220))
        # Darker teal-green cross-stripes along top snout bridge
        for sx, sw, sh in [(125, 42, 230), (265, 50, 280), (415, 56, 255)]:
            draw.polygon([(sx - sw // 2, 0), (sx + sw // 2, 0), (sx + 10, sh), (sx - 18, int(sh * 0.6))], fill=(42, 98, 92))
        # Tiny pale brow speckles (subtle detail seen on Delta/Blue in screenshot!)
        for bx, by in [(330, 195), (370, 210), (420, 185), (465, 200), (495, 225)]:
            draw.ellipse([(bx - 10, by - 7), (bx + 10, by + 7)], fill=(142, 206, 194))
    else:
        # Broad clean pale-cream sculpted chest keel tapering into belly!
        belly_pts = [(0, h)]
        for x in range(0, w + 16, 16):
            u = x / float(w)
            chest_lift = 0.46 * math.exp(-((u / 0.19) ** 2))
            y_l = int(h * (0.72 - chest_lift + 0.025 * math.sin(u * math.pi * 4.0)))
            belly_pts.append((x, y_l))
        belly_pts.append((w, h))
        draw.polygon(belly_pts, fill=(228, 220, 186))

        # Bold white-bordered electric cobalt-blue stripe along upper back & tail
        pts_wt, pts_wb, pts_bt, pts_bb = [], [], [], []
        for x in range(int(w * 0.15), w + 16, 16):
            u = (x - w * 0.15) / float(w * 0.85)
            cy = h * (0.24 + 0.07 * math.sin(u * math.pi * 1.4))
            hw = h * (0.095 * (1.0 - 0.36 * u))
            hb = hw * 0.66
            pts_wt.append((x, int(cy - hw)))
            pts_wb.append((x, int(cy + hw)))
            pts_bt.append((x, int(cy - hb)))
            pts_bb.append((x, int(cy + hb)))
        draw.polygon(pts_wt + list(reversed(pts_wb)), fill=(244, 248, 245))
        draw.polygon(pts_bt + list(reversed(pts_bb)), fill=(20, 104, 220))

        # Crisp dark teal stripes along upper ridge & tail bands
        for i in range(16):
            sx = int(w * (0.14 + i * 0.055))
            draw.polygon([(sx - 24, 0), (sx + 24, 0), (sx + 8, int(h * 0.18)), (sx - 12, int(h * 0.14))], fill=(36, 86, 82))
            draw.polygon([(sx - 16, int(h * 0.44)), (sx + 16, int(h * 0.44)), (sx, int(h * 0.64))], fill=(44, 98, 92))

    img = img.filter(ImageFilter.GaussianBlur(radius=0.5))
    img.save(out_path)
    return out_path


def generate_thigh_stripe_texture(out_path: Path, base_rgb: tuple[int, int, int], stripe_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int] | None = None) -> Path:
    """Dedicated crisp printed thigh graphic (clean solid color + top tiger stripes, ZERO knee bands!)."""
    w, h = 1024, 1024
    img = Image.new("RGB", (w, h), base_rgb)
    draw = ImageDraw.Draw(img)
    # 3 crisp diagonal tiger stripes on upper half of thigh (matching Blue & Charlie in 12:26 screenshot!)
    for sy, sh in [(90, 82), (240, 74), (390, 62)]:
        draw.polygon([(0, sy), (w, sy + 55), (w, sy + 55 + sh), (0, sy + sh - 10)], fill=stripe_rgb)
    if accent_rgb is not None:
        # Subtle warm cream front shin chevron accent (just like Blue's front ankle accent in 12:26!)
        draw.polygon([(int(w * 0.25), int(h * 0.72)), (int(w * 0.75), int(h * 0.72)), (int(w * 0.50), int(h * 0.90))], fill=accent_rgb)
    img = img.filter(ImageFilter.GaussianBlur(radius=0.5))
    img.save(out_path)
    return out_path


def build_all_v5_textures() -> dict[str, Path]:
    TEX_DIR_V5.mkdir(parents=True, exist_ok=True)
    eye_rexy = generate_reptile_eyeball_texture(TEX_DIR_V5 / "eye_rexy.png", (248, 196, 32), (192, 108, 16), (222, 168, 24))
    eye_blue = generate_reptile_eyeball_texture(TEX_DIR_V5 / "eye_blue.png", (250, 220, 44), (206, 152, 24), (234, 202, 40))
    rexy_h = generate_rexy_sculpt_skin(TEX_DIR_V5 / "rexy_v5_head.png", is_head=True)
    rexy_b = generate_rexy_sculpt_skin(TEX_DIR_V5 / "rexy_v5_body.png", is_head=False)
    rexy_t = generate_thigh_stripe_texture(TEX_DIR_V5 / "rexy_v5_thigh.png", (107, 79, 55), (48, 34, 23))
    blue_h = generate_blue_sculpt_skin(TEX_DIR_V5 / "blue_v5_head.png", is_head=True)
    blue_b = generate_blue_sculpt_skin(TEX_DIR_V5 / "blue_v5_body.png", is_head=False)
    blue_t = generate_thigh_stripe_texture(TEX_DIR_V5 / "blue_v5_thigh.png", (84, 162, 150), (36, 86, 82), (228, 220, 186))
    return {
        "eye_rexy": eye_rexy,
        "eye_blue": eye_blue,
        "rexy_head": rexy_h,
        "rexy_body": rexy_b,
        "rexy_thigh": rexy_t,
        "blue_head": blue_h,
        "blue_body": blue_b,
        "blue_thigh": blue_t,
    }


if __name__ == "__main__":
    print("V5 TEXTURES:", {k: str(v) for k, v in build_all_v5_textures().items()})
