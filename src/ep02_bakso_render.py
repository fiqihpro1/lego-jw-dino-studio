"""Episode 02 ('T-Rex Disuruh Makan Bakso!'): Full Frustum-Culled OptiX Renderer + Kinetic Compositor + QC."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RICKS_ROOT = PROJECT_ROOT.parent / "ricksclips-1to1-studio"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import AUDIO_DIR, BLENDER_EXE, DATA_DIR, FPS, LOGS_DIR, OUT_DIR, RENDERS_DIR, RES_H, RES_W, SCENES_DIR

FRAMES_DIR_EP02 = RENDERS_DIR / "frames_ep02_bakso"
OUT_MP4 = OUT_DIR / "ep02_bakso_trex_final.mp4"
OUT_THUMB = OUT_DIR / "ep02_bakso_trex_thumb.jpg"
OUT_QC = OUT_DIR / "ep02_bakso_trex_qc.jpg"
BLEND_PATH = SCENES_DIR / "ep02_bakso_trex.blend"


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for p in (
        RICKS_ROOT / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        Path(r"C:\Windows\Fonts\ariblk.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
    ):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _draw_kinetic_cap(im: Image.Image, frame_i: int, cards: list[dict]) -> Image.Image:
    act = next((c for c in cards if c["f0"] <= frame_i < c["f1"]), None)
    if not act:
        return im
    age = frame_i - act["f0"]
    pop = 1.13 - 0.13 * min(1.0, age / 3.0) if age < 3 else 1.0
    txt = act["text"]
    hi_set = {re.sub(r"[^A-Z0-9?!.\-]", "", w.upper()) for h in act.get("hi_tokens", []) for w in h.split()}
    toks = {re.sub(r"[^A-Z0-9?!.\-]", "", t.upper()) for t in txt.split()}
    col = (255, 226, 36, 255) if (toks & hi_set) else (254, 254, 254, 255)
    fnt = _load_font(int(round(104 * pop)))
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx, cy = im.size[0] // 2, int(im.size[1] * 0.70)
    sw = max(8, int(round(15 * pop)))
    d.text((cx, cy + 8), txt, fill=(10, 8, 16, 185), font=fnt, anchor="mm", stroke_width=sw, stroke_fill=(10, 8, 16, 185))
    d.text((cx, cy), txt, fill=col, font=fnt, anchor="mm", stroke_width=sw, stroke_fill=(20, 16, 24, 255))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def render_ep02_frames(samples: int = 14, res_pct: int = 75) -> None:
    tl = json.loads((DATA_DIR / "ep02_timeline.json").read_text(encoding="utf-8"))
    all_frames = list(range(int(tl["total_frames"])))
    FRAMES_DIR_EP02.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    missing = [
        f for f in all_frames
        if not ((FRAMES_DIR_EP02 / f"f_{f:04d}.png").exists() and (FRAMES_DIR_EP02 / f"f_{f:04d}.png").stat().st_size > 15_000)
    ]
    if not missing:
        return
    job_json = LOGS_DIR / "_ep02_job.json"
    worker = LOGS_DIR / "_ep02_worker.py"
    job_json.write_text(json.dumps({
        "project_root": str(PROJECT_ROOT),
        "blend_path": str(BLEND_PATH),
        "frames_dir": str(FRAMES_DIR_EP02),
        "frames": missing,
        "samples": int(samples),
        "res_pct": int(res_pct),
    }), encoding="utf-8")
    worker.write_text("\n".join([
        "import json, sys, time",
        "from pathlib import Path",
        "import bpy",
        f"job = json.loads(Path(r'{job_json}').read_text(encoding='utf-8'))",
        "sys.path.insert(0, job['project_root'])",
        "from src.scene_setup import configure_cycles_optix",
        "from src.frustum_cull import collect_cullable_environment_objects, apply_camera_frustum_cull",
        "bpy.ops.wm.open_mainfile(filepath=job['blend_path'])",
        "scene = bpy.context.scene",
        "configure_cycles_optix(scene, samples=job['samples'])",
        "scene.view_settings.view_transform = 'AgX'",
        "scene.view_settings.look = 'AgX - Medium High Contrast'",
        "scene.view_settings.exposure = 0.14",
        "scene.render.resolution_x = 1080",
        "scene.render.resolution_y = 1920",
        "scene.render.resolution_percentage = job['res_pct']",
        "cam = scene.camera",
        "cands = collect_cullable_environment_objects()",
        "frames = job['frames']",
        "fdir = Path(job['frames_dir'])",
        "t0 = time.time(); cs = 0.0",
        "for idx, fr in enumerate(frames):",
        "    op = fdir / f'f_{fr:04d}.png'",
        "    if op.exists() and op.stat().st_size > 15000: continue",
        "    scene.frame_set(fr); bpy.context.view_layer.update()",
        "    st = apply_camera_frustum_cull(scene, cam, cands, margin_xy=0.24)",
        "    cs += st['cull_ratio']",
        "    scene.render.filepath = str(op)",
        "    bpy.ops.render.render(write_still=True)",
        "    if (idx + 1) % 40 == 0 or idx < 2 or idx + 1 == len(frames):",
        "        el = time.time() - t0; rate = el / (idx + 1)",
        "        print(f'[EP02 RENDER] {idx+1}/{len(frames)} f={fr:04d} culled={st[\"cull_ratio\"]*100:.0f}% avg={rate:.2f}s/f ETA={rate*(len(frames)-idx-1)/60:.1f}m', flush=True)",
        "print(f'[EP02 RENDER DONE] {len(frames)}f in {(time.time()-t0)/60:.2f}m avg_culled={cs/max(1,len(frames))*100:.1f}%', flush=True)",
    ]), encoding="utf-8")
    log_p = LOGS_DIR / "ep02_full_render.log"
    with open(log_p, "wb") as lf:
        proc = subprocess.run([str(BLENDER_EXE), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(worker)], stdout=lf, stderr=subprocess.STDOUT)
    if proc.returncode != 0:
        raise RuntimeError("EP02 render failed:\n" + "\n".join(log_p.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]))


def composite_ep02() -> None:
    tl = json.loads((DATA_DIR / "ep02_timeline.json").read_text(encoding="utf-8"))
    cards = json.loads((DATA_DIR / "ep02_captions.json").read_text(encoding="utf-8"))
    total_f = int(tl["total_frames"])
    audio_wav = AUDIO_DIR / "ep02_master_mix.wav"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RES_W}x{RES_H}", "-r", str(FPS), "-i", "-",
        "-i", str(audio_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "16M", "-bufsize", "32M",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        str(OUT_MP4),
    ], stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for f in range(total_f):
        im = Image.open(FRAMES_DIR_EP02 / f"f_{f:04d}.png").convert("RGB")
        if im.size != (RES_W, RES_H):
            im = im.resize((RES_W, RES_H), Image.Resampling.LANCZOS)
        proc.stdin.write(_draw_kinetic_cap(im, f, cards).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("EP02 ffmpeg encode failed!")

    # Thumbnail from S09 Dragon Fire Blast hero frame!
    s09 = next(s for s in tl["shots"] if s["shot_id"] == "S09_DragonFireBlast")
    hero_f = int(s09["start_frame"] + 26)
    th = Image.open(FRAMES_DIR_EP02 / f"f_{hero_f:04d}.png").convert("RGBA").resize((RES_W, RES_H), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(th)
    fb = _load_font(104)
    for txt, col, yp in [("BAKSO PEDAS", (255, 255, 255, 255), 74), ("LEVEL 100!!", (255, 224, 36, 255), 188)]:
        bb = d.textbbox((0, 0), txt, font=fb)
        x = (RES_W - (bb[2] - bb[0])) // 2
        d.text((x + 6, yp + 8), txt, font=fb, fill=(0, 0, 0, 210), stroke_width=14, stroke_fill=(0, 0, 0, 210))
        d.text((x, yp), txt, font=fb, fill=col, stroke_width=14, stroke_fill=(12, 10, 14, 255))
    th.convert("RGB").save(OUT_THUMB, quality=94)

    # 16-frame QC contact sheet decoded straight from final MP4!
    tw, th_h = 360, 640
    sheet = Image.new("RGB", (tw * 4, th_h * 4), (16, 18, 22))
    ds = ImageDraw.Draw(sheet)
    for i in range(16):
        fr = min(total_f - 1, int(round((i + 0.5) * total_f / 16.0)))
        raw = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(OUT_MP4), "-vf", f"select=eq(n\\,{fr}),scale={tw}:{th_h}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ])
        tile = Image.frombytes("RGB", (tw, th_h), raw)
        x, y = (i % 4) * tw, (i // 4) * th_h
        sheet.paste(tile, (x, y))
        ds.rectangle([x + 6, y + 6, x + 130, y + 32], fill=(0, 0, 0))
        ds.text((x + 12, y + 12), f"#{i+1:02d} {fr/FPS:.1f}s", fill=(255, 226, 40))
    sheet.save(OUT_QC, quality=92)
    print(f"EP02 FINAL DELIVERY READY: {OUT_MP4} ({OUT_MP4.stat().st_size/1024/1024:.2f} MB)")


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=14)
    ap.add_argument("--res-pct", type=int, default=75)
    args = ap.parse_args()
    render_ep02_frames(samples=args.samples, res_pct=args.res_pct)
    composite_ep02()
