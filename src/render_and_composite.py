"""Resumable Cycles OptiX 1080x1920 smart-frame renderer, 24fps rawvideo subtitle compositor & QC suite."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import AUDIO_DIR, BLENDER_EXE, DATA_DIR, FPS, FRAMES_DIR, LOGS_DIR, OUT_DIR, RES_H, RES_W, SCENES_DIR


def _load_bold_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\ariblk.ttf",
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _wrap_tokens(tokens: list[str], draw: ImageDraw.ImageDraw, font: ImageFont.FreeTypeFont, max_w: int) -> list[list[str]]:
    """Wrap uppercase subtitle words into at most 2 balanced lines within max_w."""
    full_str = " ".join(tokens)
    if draw.textbbox((0, 0), full_str, font=font)[2] <= max_w:
        return [tokens]
    # Try balanced 2-line split
    best_split = max(1, len(tokens) // 2)
    best_score = 10**9
    for idx in range(1, len(tokens)):
        l1 = " ".join(tokens[:idx])
        l2 = " ".join(tokens[idx:])
        w1 = draw.textbbox((0, 0), l1, font=font)[2]
        w2 = draw.textbbox((0, 0), l2, font=font)[2]
        overflow = max(0, w1 - max_w) + max(0, w2 - max_w)
        score = overflow * 100 + abs(w1 - w2)
        if score < best_score:
            best_score = score
            best_split = idx
    return [tokens[:best_split], tokens[best_split:]]


def render_subtitle_overlay_png(entry: dict, width: int = RES_W, height: int = RES_H) -> Image.Image:
    """Render crisp borderless Shorts subtitle overlay strictly inside safe vertical zone y=66%-75%."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    text = entry["text"].strip().upper()
    highlights = [h.upper() for h in entry.get("highlight_words", [])]
    highlight_tokens = set()
    for h in highlights:
        for tok in h.split():
            highlight_tokens.add(tok.strip(".,"))

    speaker = entry.get("speaker", "narrator")
    accent_color = (255, 226, 36, 255)  # Vibrant LEGO yellow
    if speaker == "trex" and ("WOI" in text or "NASIB" in text):
        accent_color = (255, 76, 56, 255)  # Fiery red-orange for T-Rex yells
    elif speaker == "noob":
        accent_color = (82, 232, 255, 255)  # Bright cyan-blue for Roblox Noob COD!

    tokens = text.split()
    max_w = int(width * 0.86)

    # Auto-fit font size so 1-2 lines stay neatly inside max_w and vertical safe band
    font_size = 70
    font = _load_bold_font(font_size)
    lines = _wrap_tokens(tokens, draw, font, max_w)
    while font_size > 46:
        max_line_w = max(draw.textbbox((0, 0), " ".join(ln), font=font)[2] for ln in lines)
        if max_line_w <= max_w and len(lines) <= 2:
            break
        font_size -= 4
        font = _load_bold_font(font_size)
        lines = _wrap_tokens(tokens, draw, font, max_w)

    stroke_w = max(6, font_size // 8)
    line_gap = int(font_size * 0.22)
    line_h = font_size + stroke_w
    total_h = len(lines) * line_h + (len(lines) - 1) * line_gap

    y_center = int(height * float(entry.get("y_norm", 0.70)))
    y_cursor = y_center - total_h // 2

    space_w = draw.textbbox((0, 0), " ", font=font)[2] + 4

    for ln in lines:
        word_widths = [draw.textbbox((0, 0), w, font=font)[2] for w in ln]
        row_w = sum(word_widths) + space_w * max(0, len(ln) - 1)
        x_cursor = (width - row_w) // 2

        for word, ww in zip(ln, word_widths):
            clean_w = word.strip(".,")
            is_hi = clean_w in highlight_tokens or any(clean_w in h for h in highlights if len(clean_w) >= 3)
            fill_col = accent_color if is_hi else (255, 255, 255, 255)
            # Soft shadow + crisp heavy black outline
            draw.text(
                (x_cursor + 4, y_cursor + 6),
                word,
                font=font,
                fill=(0, 0, 0, 175),
                stroke_width=stroke_w,
                stroke_fill=(0, 0, 0, 175),
            )
            draw.text(
                (x_cursor, y_cursor),
                word,
                font=font,
                fill=fill_col,
                stroke_width=stroke_w,
                stroke_fill=(12, 14, 18, 255),
            )
            x_cursor += ww + space_w
        y_cursor += line_h + line_gap

    return img


def render_unique_frames(
    blend_path: Path,
    timeline_path: Path,
    frames_dir: Path,
    samples: int = 32,
    limit: int | None = None,
) -> list[Path]:
    """Render all unique stepped/smooth frames via Blender 5.3 Cycles OptiX (resumable, SSD-safe logging)."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    unique_frames = [f for sh in timeline["shots"] for f in sh["render_frames"]]
    if limit is not None:
        unique_frames = unique_frames[:limit]

    frames_dir.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    missing = [
        f for f in unique_frames
        if not ((frames_dir / f"f_{f:04d}.png").exists() and (frames_dir / f"f_{f:04d}.png").stat().st_size > 20_000)
    ]

    if missing:
        worker_script = LOGS_DIR / "_render_worker.py"
        job_json = LOGS_DIR / "_render_job.json"
        job_json.write_text(
            json.dumps({
                "project_root": str(PROJECT_ROOT),
                "blend_path": str(blend_path),
                "frames_dir": str(frames_dir),
                "frames": missing,
                "samples": int(samples),
            }),
            encoding="utf-8",
        )
        worker_script.write_text(
            "\n".join([
                "import json, sys, time",
                "from pathlib import Path",
                "import bpy",
                f"job = json.loads(Path(r'{job_json}').read_text(encoding='utf-8'))",
                "sys.path.insert(0, job['project_root'])",
                "from src.scene_setup import configure_cycles_optix",
                "bpy.ops.wm.open_mainfile(filepath=job['blend_path'])",
                "scene = bpy.context.scene",
                "configure_cycles_optix(scene, samples=job['samples'])",
                "scene.render.resolution_x = 1080",
                "scene.render.resolution_y = 1920",
                "scene.render.resolution_percentage = 100",
                "frames = job['frames']",
                "fdir = Path(job['frames_dir'])",
                "t_all = time.time()",
                "for idx, fr in enumerate(frames):",
                "    out_p = fdir / f'f_{fr:04d}.png'",
                "    if out_p.exists() and out_p.stat().st_size > 20000:",
                "        continue",
                "    t0 = time.time()",
                "    scene.frame_set(fr)",
                "    scene.render.filepath = str(out_p)",
                "    bpy.ops.render.render(write_still=True)",
                "    if (idx + 1) % 20 == 0 or idx < 3 or idx + 1 == len(frames):",
                "        dt = time.time() - t0",
                "        elapsed = time.time() - t_all",
                "        rate = elapsed / (idx + 1)",
                "        eta = rate * (len(frames) - idx - 1)",
                "        print(f'[RENDER] {idx+1}/{len(frames)} f={fr:04d} ({dt:.2f}s, avg={rate:.2f}s/f, ETA={eta/60:.1f}m)', flush=True)",
                "print(f'[RENDER DONE] {len(frames)} frames in {(time.time()-t_all)/60:.2f}m', flush=True)",
            ]),
            encoding="utf-8",
        )
        log_path = LOGS_DIR / "full_render.log"
        with open(log_path, "wb") as lf:
            proc = subprocess.run(
                [
                    str(BLENDER_EXE),
                    "--background",
                    "--factory-startup",
                    "--python-exit-code", "1",
                    "--python", str(worker_script),
                ],
                stdout=lf,
                stderr=subprocess.STDOUT,
            )
        if proc.returncode != 0:
            tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
            raise RuntimeError(f"Blender render failed (exit {proc.returncode}):\n" + "\n".join(tail))

    return [frames_dir / f"f_{f:04d}.png" for f in unique_frames]


def composite_final_video(
    timeline_path: Path,
    frames_dir: Path,
    audio_wav: Path,
    subs_json: Path,
    out_mp4: Path,
) -> dict:
    """Pipe 24fps expanded LEGO frames + cached PIL subtitle overlays directly into FFmpeg H.264 + AAC."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    subs = json.loads(subs_json.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])

    # Build frame -> source rendered PNG mapping (stepped shots hold each frame 2x -> exact 24fps!)
    frame_map: list[Path] = []
    for sh in timeline["shots"]:
        rframes = sh["render_frames"]
        if sh["camera_mode"] == "stepped":
            for rf in rframes:
                p = frames_dir / f"f_{rf:04d}.png"
                frame_map.append(p)
                frame_map.append(p)
        else:
            for rf in rframes:
                frame_map.append(frames_dir / f"f_{rf:04d}.png")
    assert len(frame_map) == total_frames, f"Frame map len {len(frame_map)} != {total_frames}"

    # Pre-render 9 subtitle RGBA overlays once in memory
    sub_overlays = [
        (float(s["start_s"]), float(s["end_s"]), render_subtitle_overlay_png(s, RES_W, RES_H))
        for s in subs
    ]

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{RES_W}x{RES_H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(audio_wav),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    cached_src: tuple[Path | None, Image.Image | None] = (None, None)

    try:
        for f_idx, src_path in enumerate(frame_map):
            if cached_src[0] != src_path:
                base_im = Image.open(src_path).convert("RGBA")
                if base_im.size != (RES_W, RES_H):
                    base_im = base_im.resize((RES_W, RES_H), Image.Resampling.LANCZOS)
                cached_src = (src_path, base_im)
            else:
                base_im = cached_src[1]
            assert base_im is not None

            t_s = f_idx / float(FPS)
            active_ov = None
            for s0, s1, ov in sub_overlays:
                if s0 <= t_s <= s1:
                    active_ov = ov
                    break

            if active_ov is not None:
                comp = Image.alpha_composite(base_im, active_ov).convert("RGB")
            else:
                comp = base_im.convert("RGB")

            proc.stdin.write(comp.tobytes())
    finally:
        proc.stdin.close()

    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg composite failed with exit code {ret}")
    return {"out_mp4": str(out_mp4), "total_frames": total_frames, "size_bytes": out_mp4.stat().st_size}


def generate_thumbnail_and_qc_sheet(
    out_mp4: Path,
    thumb_path: Path,
    qc_sheet_path: Path,
    hero_frame_png: Path | None = None,
) -> dict:
    """Create 1080x1920 Short thumbnail and 4x4 decoded-MP4 16-frame QC contact sheet."""
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    qc_sheet_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Decode 16 evenly spaced frames directly from the final encoded MP4!
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp4)],
        capture_output=True,
        text=True,
        check=True,
    )
    dur_s = float(probe.stdout.strip())

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        tiles = []
        for idx in range(16):
            ts = max(0.04, min(dur_s - 0.08, (idx + 0.5) * dur_s / 16.0))
            out_f = tdir / f"qc_{idx:02d}.jpg"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", f"{ts:.3f}", "-i", str(out_mp4), "-frames:v", "1", "-q:v", "2", str(out_f)],
                check=True,
            )
            im = Image.open(out_f).convert("RGB").resize((360, 640), Image.Resampling.LANCZOS)
            d = ImageDraw.Draw(im)
            d.rectangle([(0, 0), (140, 32)], fill=(12, 14, 18))
            d.text((8, 6), f"#{idx+1:02d} {ts:.1f}s", fill=(255, 224, 48))
            tiles.append(im)

        qc = Image.new("RGB", (360 * 4, 640 * 4))
        for i, im in enumerate(tiles):
            qc.paste(im, ((i % 4) * 360, (i // 4) * 640))
        qc.save(qc_sheet_path, quality=92)

        # 2. High-CTR 1080x1920 Thumbnail from clean hero roar frame (S01 f=16) with punchy borderless title
        if hero_frame_png is not None and hero_frame_png.exists():
            th_im = Image.open(hero_frame_png).convert("RGBA")
            if th_im.size != (RES_W, RES_H):
                th_im = th_im.resize((RES_W, RES_H), Image.Resampling.LANCZOS)
        else:
            hero_jpg = tdir / "hero.jpg"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", "0.65", "-i", str(out_mp4), "-frames:v", "1", "-q:v", "1", str(hero_jpg)],
                check=True,
            )
            th_im = Image.open(hero_jpg).convert("RGBA")

        draw = ImageDraw.Draw(th_im)
        font_big = _load_bold_font(126)
        line1 = "RAJA HUTAN"
        line2 = "LEGO?!"
        for li, (txt, col, y_pos) in enumerate([
            (line1, (255, 255, 255, 255), 145),
            (line2, (255, 224, 36, 255), 285),
        ]):
            bbox = draw.textbbox((0, 0), txt, font=font_big)
            tw = bbox[2] - bbox[0]
            x = (RES_W - tw) // 2
            draw.text((x + 6, y_pos + 8), txt, font=font_big, fill=(0, 0, 0, 180), stroke_width=14, stroke_fill=(0, 0, 0, 180))
            draw.text((x, y_pos), txt, font=font_big, fill=col, stroke_width=14, stroke_fill=(10, 12, 16, 255))
        th_im.convert("RGB").save(thumb_path, quality=94)

    return {"thumb_path": str(thumb_path), "qc_sheet_path": str(qc_sheet_path), "duration_s": dur_s}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--limit", type=int, default=None, help="Optional frame limit for quick benchmark")
    parser.add_argument("--skip-composite", action="store_true")
    args = parser.parse_args()

    tl_p = DATA_DIR / "timeline.json"
    bl_p = SCENES_DIR / "master_lego_dino.blend"
    render_unique_frames(bl_p, tl_p, FRAMES_DIR, samples=args.samples, limit=args.limit)

    if not args.skip_composite and args.limit is None:
        out_mp4 = OUT_DIR / "lego_roblox_dino_short_final.mp4"
        composite_final_video(tl_p, FRAMES_DIR, AUDIO_DIR / "master_mix.wav", DATA_DIR / "subtitles.json", out_mp4)
        generate_thumbnail_and_qc_sheet(
            out_mp4,
            OUT_DIR / "thumbnail_short.jpg",
            OUT_DIR / "qc_contact_sheet.jpg",
            hero_frame_png=FRAMES_DIR / "f_0016.png",
        )
        print("FULL RENDER & COMPOSITE COMPLETE:", out_mp4)
