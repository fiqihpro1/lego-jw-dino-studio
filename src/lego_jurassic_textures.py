"""Generate crisp 2K graphic toy-print decals & jungle ground maps for V4 LEGO Jurassic Park Edition."""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEX_DIR_V4 = PROJECT_ROOT / "textures_v4"


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in (
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _draw_reptile_eye(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    rx: int,
    ry: int,
    iris_col: tuple[int, int, int] = (238, 194, 42),
    rim_col: tuple[int, int, int] = (28, 22, 16),
    lid_col: tuple[int, int, int] = (74, 58, 42),
) -> None:
    """Paint crisp official LEGO Jurassic World reptilian eye with sharp vertical slit pupil & upper brow lid."""
    # Dark outer socket outline
    draw.ellipse([(cx - rx - 8, cy - ry - 8), (cx + rx + 8, cy + ry + 8)], fill=rim_col)
    # Bright golden-yellow reptilian iris
    draw.ellipse([(cx - rx, cy - ry), (cx + rx, cy + ry)], fill=iris_col)
    # Inner amber ring
    draw.ellipse([(cx - int(rx * 0.72), cy - int(ry * 0.72)), (cx + int(rx * 0.72), cy + int(ry * 0.72))], outline=(204, 134, 24), width=5)
    # Razor-sharp vertical slit pupil
    draw.ellipse([(cx - int(rx * 0.22), cy - int(ry * 0.84)), (cx + int(rx * 0.22), cy + int(ry * 0.84))], fill=(14, 14, 16))
    # Crisp toy specular highlight dot
    draw.ellipse([(cx + int(rx * 0.22), cy - int(ry * 0.48)), (cx + int(rx * 0.48), cy - int(ry * 0.16))], fill=(255, 255, 252))
    # Angled upper eyelid fold (classic fierce LEGO Jurassic Park look!)
    draw.polygon([
        (cx - rx - 14, cy - ry - 14),
        (cx + rx + 14, cy - ry - 14),
        (cx + rx + 14, cy - int(ry * 0.15)),
        (cx - rx - 14, cy - int(ry * 0.42)),
    ], fill=lid_col)
    draw.line([(cx - rx - 10, cy - int(ry * 0.42)), (cx + rx + 10, cy - int(ry * 0.15))], fill=rim_col, width=7)


def generate_rexy_side_texture(out_path: Path) -> Path:
    """2K side-projected graphic print for Official LEGO Jurassic Park T-Rex ('Rexy' olive-brown + espresso stripes + cream belly)."""
    w, h = 2048, 1024
    # Base warm Jurassic Park olive-brown ABS plastic (#6E573F)
    img = Image.new("RGB", (w, h), (112, 88, 63))
    draw = ImageDraw.Draw(img)

    # Warm cream-tan underbelly & lower jaw zone (bottom ~30% with organic scalloped wave!)
    belly_pts = [(0, h)]
    for x in range(0, w + 16, 16):
        u = x / float(w)
        # Higher cream sweep along chest/neck & lower jaw, tapering along tail
        y_line = int(h * (0.68 + 0.05 * math.sin(u * math.pi * 6.0) + 0.06 * math.cos(u * math.pi * 2.0)))
        belly_pts.append((x, y_line))
    belly_pts.append((w, h))
    draw.polygon(belly_pts, fill=(214, 192, 152))

    # Subtle warmer tan transition band right above belly
    tan_pts = []
    for x in range(0, w + 16, 16):
        u = x / float(w)
        y_line = int(h * (0.60 + 0.04 * math.sin(u * math.pi * 6.0)))
        tan_pts.append((x, y_line))
    for x in range(w, -1, -16):
        u = x / float(w)
        y_line = int(h * (0.69 + 0.05 * math.sin(u * math.pi * 6.0) + 0.06 * math.cos(u * math.pi * 2.0)))
        tan_pts.append((x, y_line))
    draw.polygon(tan_pts, fill=(144, 114, 82))

    # Crisp dark espresso-brown tiger stripes along dorsal ridge (classic LEGO Rexy printing!)
    stripe_col = (56, 42, 30)
    rng = random.Random(98158)
    for i in range(18):
        sx = int(w * (0.04 + i * 0.054))
        sw = rng.randint(36, 62)
        sh = rng.randint(int(h * 0.34), int(h * 0.56))
        lean = rng.randint(-28, 18)
        pts = [
            (sx - sw // 2, 0),
            (sx + sw // 2, 0),
            (sx + sw // 3 + lean, int(sh * 0.55)),
            (sx + lean // 2, sh),
            (sx - sw // 3 + lean, int(sh * 0.52)),
        ]
        draw.polygon(pts, fill=stripe_col)

    # Secondary darker brown mottling spots along flanks (official Jurassic Park print detail)
    for i in range(36):
        px = rng.randint(40, w - 40)
        py = rng.randint(int(h * 0.12), int(h * 0.54))
        rx = rng.randint(14, 34)
        ry = rng.randint(8, 20)
        draw.ellipse([(px - rx, py - ry), (px + rx, py + ry)], fill=(72, 54, 38))

    # Subtle cream belly horizontal rib bands
    for bx in range(40, w - 40, 74):
        draw.line([(bx, int(h * 0.72)), (bx + 18, int(h * 0.96))], fill=(188, 165, 126), width=8)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def generate_rexy_head_texture(out_path: Path) -> Path:
    """2K side-projected graphic print for Official LEGO Rexy Head (eye socket, stripes, nostrils, cream lip)."""
    w, h = 1024, 1024
    # UV x: 0 = snout tip (-Y), 1 = back of skull (+Y); UV y: 0 = bottom of upper jaw, 1 = crown top
    img = Image.new("RGB", (w, h), (112, 88, 63))
    draw = ImageDraw.Draw(img)

    # Dark dorsal crown shading & tiger stripes across nose bridge
    draw.rectangle([(0, 0), (w, int(h * 0.24))], fill=(72, 55, 40))
    for sx, sw, sh in [(120, 48, 300), (260, 56, 360), (410, 62, 340), (580, 68, 410), (770, 74, 460), (920, 66, 380)]:
        draw.polygon([(sx - sw // 2, 0), (sx + sw // 2, 0), (sx + 14, sh), (sx - 24, int(sh * 0.6))], fill=(52, 38, 27))

    # Warm cream-tan upper lip trim along bottom edge
    lip_pts = [(0, h)]
    for x in range(0, w + 16, 16):
        y_l = int(h * (0.84 + 0.03 * math.sin(x * 0.025)))
        lip_pts.append((x, y_l))
    lip_pts.append((w, h))
    draw.polygon(lip_pts, fill=(198, 174, 134))

    # Sculpted dark nostril near snout tip (x ~ 0.16, y ~ 0.34 from top)
    draw.ellipse([(130, 305), (192, 358)], fill=(38, 28, 20))
    draw.ellipse([(144, 316), (182, 348)], fill=(20, 15, 11))

    # Crisp reptilian amber-yellow eye positioned boldly on sculpted orbital socket so it reads strongly in 3/4 view!
    _draw_reptile_eye(draw, cx=595, cy=388, rx=74, ry=62, iris_col=(246, 202, 36), lid_col=(62, 46, 32))

    # Subtle scale dots on cheek & snout
    rng = random.Random(102)
    for _ in range(40):
        px = rng.randint(60, 540)
        py = rng.randint(390, 740)
        r = rng.randint(5, 12)
        draw.ellipse([(px - r, py - r), (px + r, py + r)], fill=(92, 70, 49))

    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    img.save(out_path)
    return out_path


def generate_blue_raptor_texture(out_path: Path, is_head: bool = False) -> Path:
    """2K crisp graphic print for Official LEGO Velociraptor 'Blue' (matching 12:26 video screenshot!)."""
    w, h = (1024, 1024) if is_head else (2048, 1024)
    # Exact slate-teal / sea-green body color of Blue from screenshot (#549A93)
    img = Image.new("RGB", (w, h), (86, 154, 145))
    draw = ImageDraw.Draw(img)

    if is_head:
        # Pale cream lower cheek & jaw line (bottom 24%)
        draw.polygon([(0, h), (0, int(h * 0.76)), (int(w * 0.65), int(h * 0.80)), (w, int(h * 0.72)), (w, h)], fill=(224, 214, 180))
        # Iconic pure-white border + bright cobalt-blue racing stripe curving from behind eye down neck!
        stripe_outer = [
            (540, 290), (690, 240), (880, 260), (w, 330),
            (w, 520), (840, 440), (670, 395), (540, 360),
        ]
        draw.polygon(stripe_outer, fill=(242, 245, 242))
        stripe_inner = [
            (565, 312), (695, 266), (875, 286), (w, 355),
            (w, 488), (840, 412), (675, 370), (565, 342),
        ]
        draw.polygon(stripe_inner, fill=(24, 106, 214))

        # Darker teal snout cross-bands
        for sx, sw, sh in [(125, 42, 240), (265, 52, 290), (415, 56, 260)]:
            draw.polygon([(sx - sw // 2, 0), (sx + sw // 2, 0), (sx + 10, sh), (sx - 18, int(sh * 0.6))], fill=(46, 98, 94))

        # Nostril + crisp yellow vertical-slit Raptor eye!
        draw.ellipse([(110, 345), (156, 382)], fill=(34, 68, 66))
        _draw_reptile_eye(draw, cx=565, cy=385, rx=64, ry=46, iris_col=(246, 214, 42), lid_col=(62, 122, 114))
    else:
        # Clean pale-cream chest at front (u < 0.28) tapering cleanly along lower belly (1:1 like 12:26 screenshot!)
        belly_pts = [(0, h)]
        for x in range(0, w + 16, 16):
            u = x / float(w)
            chest_lift = 0.44 * math.exp(-((u / 0.18) ** 2))
            y_l = int(h * (0.72 - chest_lift + 0.03 * math.sin(u * math.pi * 4.0)))
            belly_pts.append((x, y_l))
        belly_pts.append((w, h))
        draw.polygon(belly_pts, fill=(226, 218, 184))

        # Iconic white-bordered electric cobalt-blue stripe STRICTLY along upper flank & back (starts behind chest!)
        pts_w_top, pts_w_bot = [], []
        pts_b_top, pts_b_bot = [], []
        for x in range(int(w * 0.16), w + 16, 16):
            u = (x - w * 0.16) / float(w * 0.84)
            cy = h * (0.24 + 0.08 * math.sin(u * math.pi * 1.4))
            half_w = h * (0.095 * (1.0 - 0.38 * u))
            half_b = half_w * 0.66
            pts_w_top.append((x, int(cy - half_w)))
            pts_w_bot.append((x, int(cy + half_w)))
            pts_b_top.append((x, int(cy - half_b)))
            pts_b_bot.append((x, int(cy + half_b)))
        draw.polygon(pts_w_top + list(reversed(pts_w_bot)), fill=(242, 245, 242))
        draw.polygon(pts_b_top + list(reversed(pts_b_bot)), fill=(22, 104, 216))

        # Dark teal-green tiger stripes along upper back & tail
        for i in range(15):
            sx = int(w * (0.14 + i * 0.058))
            draw.polygon([(sx - 24, 0), (sx + 24, 0), (sx + 8, int(h * 0.18)), (sx - 12, int(h * 0.14))], fill=(38, 86, 82))
            draw.polygon([(sx - 16, int(h * 0.42)), (sx + 16, int(h * 0.42)), (sx, int(h * 0.62))], fill=(46, 98, 94))

    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    img.save(out_path)
    return out_path


def generate_ranger_minifig_textures(face_path: Path, torso_path: Path) -> tuple[Path, Path]:
    """2K official LEGO Minifigure Ranger (Owen-inspired) face & printed safari vest torso decals."""
    # 1. Classic cylindrical LEGO head wrap (front face centered around u = 0.5)
    fw, fh = 1024, 512
    fimg = Image.new("RGB", (fw, fh), (242, 198, 54))  # Classic warm LEGO yellow!
    fd = ImageDraw.Draw(fimg)

    cx, cy = fw // 2, int(fh * 0.48)
    # Friendly Owen-style thick dark-brown eyebrows
    fd.rounded_rectangle([(cx - 108, cy - 82), (cx - 32, cy - 58)], radius=10, fill=(78, 50, 30))
    fd.rounded_rectangle([(cx + 32, cy - 82), (cx + 108, cy - 58)], radius=10, fill=(78, 50, 30))
    # Classic glossy black LEGO eyes + crisp white catchlight dots!
    for ex in (cx - 68, cx + 68):
        fd.ellipse([(ex - 26, cy - 30), (ex + 26, cy + 28)], fill=(18, 18, 20))
        fd.ellipse([(ex - 12, cy - 22), (ex + 4, cy - 6)], fill=(255, 255, 255))
        fd.ellipse([(ex + 6, cy + 6), (ex + 14, cy + 14)], fill=(255, 255, 255))
    # Cheerful confident LEGO grin
    fd.arc([(cx - 72, cy + 18), (cx + 72, cy + 104)], start=12, end=168, fill=(22, 18, 16), width=12)
    # Light friendly cheek stubble dots (just like Owen in The Secret Exhibit!)
    rng = random.Random(77)
    for _ in range(55):
        sx = cx + rng.randint(-125, 125)
        sy = cy + rng.randint(68, 138)
        fd.ellipse([(sx - 3, sy - 3), (sx + 3, sy + 3)], fill=(168, 124, 52))
    fimg.save(face_path)

    # 2. Classic LEGO Jurassic Park Ranger printed torso (front face)
    tw, th = 1024, 1024
    timg = Image.new("RGB", (tw, th), (82, 124, 166))  # Soft slate-blue Ranger shirt
    td = ImageDraw.Draw(timg)
    # Open dark leather Jurassic Ranger vest left & right panels
    td.rectangle([(0, 0), (350, th)], fill=(104, 72, 46))
    td.rectangle([(tw - 350, 0), (tw, th)], fill=(104, 72, 46))
    # Collar V-neck + undershirt
    td.polygon([(350, 0), (674, 0), (512, 230)], fill=(232, 224, 206))
    td.line([(350, 0), (350, th)], fill=(66, 44, 28), width=14)
    td.line([(tw - 350, 0), (tw - 350, th)], fill=(66, 44, 28), width=14)
    # Vest stitching & safari pockets
    for px0, px1 in [(65, 295), (tw - 295, tw - 65)]:
        td.rounded_rectangle([(px0, 260), (px1, 460)], radius=14, fill=(88, 60, 38), outline=(56, 36, 22), width=8)
        td.rectangle([(px0, 260), (px1, 318)], fill=(118, 84, 54), outline=(56, 36, 22), width=8)
        td.rounded_rectangle([(px0, 520), (px1, 740)], radius=14, fill=(88, 60, 38), outline=(56, 36, 22), width=8)
    # Mini yellow-red Jurassic Express badge on left chest!
    td.ellipse([(115, 110), (245, 230)], fill=(242, 198, 42), outline=(198, 56, 42), width=12)
    # Leather utility belt & metallic silver buckle at bottom
    td.rectangle([(0, 820), (tw, 940)], fill=(58, 40, 26))
    td.rounded_rectangle([(430, 810), (594, 950)], radius=14, fill=(186, 192, 198), outline=(60, 64, 70), width=10)
    timg.save(torso_path)
    return face_path, torso_path


def generate_jp_gate_and_cod_signs(gate_path: Path, cod_path: Path) -> tuple[Path, Path]:
    """Generate iconic crisp LEGO printed 'JURASSIC PARK' gate banner & 'PAKET COD' crate sticker."""
    # 1. JURASSIC PARK Gate Arch Sign (warm stone-black plaque + vibrant yellow-red bold text!)
    gw, gh = 1024, 256
    gimg = Image.new("RGB", (gw, gh), (34, 32, 30))
    gd = ImageDraw.Draw(gimg)
    gd.rectangle([(12, 12), (gw - 12, gh - 12)], outline=(218, 172, 46), width=12)
    gd.rectangle([(26, 26), (gw - 26, gh - 26)], outline=(188, 52, 36), width=6)
    font = _load_font(124)
    txt = "JURASSIC PARK"
    bb = gd.textbbox((0, 0), txt, font=font)
    tx = (gw - (bb[2] - bb[0])) // 2
    ty = (gh - (bb[3] - bb[1])) // 2 - 12
    gd.text((tx + 5, ty + 5), txt, font=font, fill=(14, 12, 10))
    gd.text((tx, ty), txt, font=font, fill=(246, 206, 52), stroke_width=6, stroke_fill=(186, 48, 34))
    gimg.save(gate_path)

    # 2. COD Package Printed LEGO Tile
    cw, ch = 512, 512
    cimg = Image.new("RGB", (cw, ch), (236, 232, 222))
    cd = ImageDraw.Draw(cimg)
    cd.rectangle([(14, 14), (cw - 14, ch - 14)], outline=(44, 44, 48), width=10)
    cd.rectangle([(24, 24), (cw - 24, 170)], fill=(208, 66, 48))
    f_big = _load_font(96)
    f_sm = _load_font(44)
    cd.text((135, 38), "COD", font=f_big, fill=(255, 250, 240))
    cd.text((54, 205), "JURASSIC EXPRESS", font=f_sm, fill=(36, 36, 40))
    # Printed barcode lines
    for bx in range(56, cw - 56, 18):
        bw = 6 if (bx // 18) % 3 == 0 else 10
        cd.rectangle([(bx, 290), (bx + bw, 445)], fill=(24, 24, 28))
    cimg.save(cod_path)
    return gate_path, cod_path


def generate_jungle_ground_textures(albedo_path: Path, bump_path: Path) -> tuple[Path, Path]:
    """Generate realistic stylized Isla Nublar jungle dirt, pebble, twig & moss textures (matching 12:26 screenshot!)."""
    w, h = 1024, 1024
    rng = random.Random(2029)
    # Warm rich jungle soil base (#5D4E3B)
    img = Image.new("RGB", (w, h), (94, 78, 58))
    bump = Image.new("L", (w, h), 118)
    ad = ImageDraw.Draw(img)
    bd = ImageDraw.Draw(bump)

    # Soft organic moss & darker damp soil patches
    for _ in range(180):
        px, py = rng.randint(0, w), rng.randint(0, h)
        rx, ry = rng.randint(24, 96), rng.randint(24, 96)
        if rng.random() < 0.42:
            col = (rng.randint(68, 96), rng.randint(94, 122), rng.randint(44, 62))  # natural jungle moss
        else:
            col = (rng.randint(64, 112), rng.randint(52, 90), rng.randint(36, 66))  # rich earth variation
        ad.ellipse([(px - rx, py - ry), (px + rx, py + ry)], fill=col)
    img = img.filter(ImageFilter.GaussianBlur(radius=14))
    ad = ImageDraw.Draw(img)

    # Hundreds of crisp small pebbles, gravel specks & twigs (signature of LEGO Jurassic World ground!)
    for _ in range(1600):
        px, py = rng.randint(0, w - 1), rng.randint(0, h - 1)
        r = rng.randint(3, 12)
        tone = rng.randint(96, 178)
        pcol = (tone, int(tone * 0.90), int(tone * 0.74))
        ad.ellipse([(px - r, py - int(r * 0.8)), (px + r, py + int(r * 0.8))], fill=pcol, outline=(52, 42, 32))
        bd.ellipse([(px - r, py - int(r * 0.8)), (px + r, py + int(r * 0.8))], fill=min(255, 165 + r * 6))

    # Scattered dried jungle twigs & leaf litter
    for _ in range(220):
        x0, y0 = rng.randint(0, w), rng.randint(0, h)
        ang = rng.uniform(0, math.pi * 2)
        ln = rng.randint(14, 48)
        x1, y1 = int(x0 + ln * math.cos(ang)), int(y0 + ln * math.sin(ang))
        ad.line([(x0, y0), (x1, y1)], fill=(122, 94, 62), width=rng.randint(2, 5))
        bd.line([(x0, y0), (x1, y1)], fill=205, width=3)

    bump = bump.filter(ImageFilter.GaussianBlur(radius=1.2))
    img.save(albedo_path)
    bump.save(bump_path)
    return albedo_path, bump_path


def build_all_v4_textures() -> dict[str, Path]:
    TEX_DIR_V4.mkdir(parents=True, exist_ok=True)
    rexy_body = generate_rexy_side_texture(TEX_DIR_V4 / "rexy_body_print.png")
    rexy_head = generate_rexy_head_texture(TEX_DIR_V4 / "rexy_head_print.png")
    blue_body = generate_blue_raptor_texture(TEX_DIR_V4 / "blue_body_print.png", is_head=False)
    blue_head = generate_blue_raptor_texture(TEX_DIR_V4 / "blue_head_print.png", is_head=True)
    r_face, r_torso = generate_ranger_minifig_textures(
        TEX_DIR_V4 / "ranger_face_print.png",
        TEX_DIR_V4 / "ranger_torso_print.png",
    )
    gate_sign, cod_sign = generate_jp_gate_and_cod_signs(
        TEX_DIR_V4 / "jp_gate_sign.png",
        TEX_DIR_V4 / "cod_label_print.png",
    )
    g_alb, g_bmp = generate_jungle_ground_textures(
        TEX_DIR_V4 / "jungle_ground_albedo.png",
        TEX_DIR_V4 / "jungle_ground_bump.png",
    )
    return {
        "rexy_body": rexy_body,
        "rexy_head": rexy_head,
        "blue_body": blue_body,
        "blue_head": blue_head,
        "ranger_face": r_face,
        "ranger_torso": r_torso,
        "jp_gate_sign": gate_sign,
        "cod_label": cod_sign,
        "jungle_albedo": g_alb,
        "jungle_bump": g_bmp,
    }


if __name__ == "__main__":
    out = build_all_v4_textures()
    print("V4 TEXTURES GENERATED:", {k: str(v) for k, v in out.items()})
