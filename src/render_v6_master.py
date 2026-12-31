"""V6 Master LEGO Batman (2026) Cinema Full Smooth 24fps Frustum-Culled Renderer, Compositor & Unobstructed Thumbnail."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import AUDIO_DIR, BLENDER_EXE, DATA_DIR, LOGS_DIR, OUT_DIR, RENDERS_DIR, RES_H, RES_W, SCENES_DIR
from src.render_and_composite import _load_bold_font, composite_final_video, generate_thumbnail_and_qc_sheet

FRAMES_DIR_V6 = RENDERS_DIR / "frames_v6"


def _render_v6_thumbnail(hero_png: Path, out_thumb: Path) -> None:
    """Create crisp unobstructed 1080x1920 LEGO Batman-style Brick Dinosaur Short thumbnail."""
    im = Image.open(hero_png).convert("RGBA")
    if im.size != (RES_W, RES_H):
        im = im.resize((RES_W, RES_H), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(im)
    font_big = _load_bold_font(120)
    for txt, col, yp in [
        ("T-REX LEGO", (255, 255, 255, 255), 1245),
        ("CAPIT ROBOT?!", (255, 224, 36, 255), 1378),
    ]:
        bb = draw.textbbox((0, 0), txt, font=font_big)
        tw = bb[2] - bb[0]
        x = (RES_W - tw) // 2
        draw.text((x + 6, yp + 8), txt, font=font_big, fill=(0, 0, 0, 195), stroke_width=14, stroke_fill=(0, 0, 0, 195))
        draw.text((x, yp), txt, font=font_big, fill=col, stroke_width=14, stroke_fill=(10, 12, 16, 255))
    out_thumb.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out_thumb, quality=94)


def render_v6_frustum_culled_frames(
    blend_path: Path,
    timeline_path: Path,
    frames_dir: Path,
    samples: int = 16,
    res_pct: int = 75,
    limit: int | None = None,
) -> list[Path]:
    """Render ALL 24fps V6 Cinema frames with per-frame Camera-Frustum Culling."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    all_frames = [f for sh in timeline["shots"] for f in sh["render_frames"]]
    if limit is not None:
        all_frames = all_frames[:limit]

    frames_dir.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    missing = [
        f for f in all_frames
        if not ((frames_dir / f"f_{f:04d}.png").exists() and (frames_dir / f"f_{f:04d}.png").stat().st_size > 15_000)
    ]

    if missing:
        worker_script = LOGS_DIR / "_render_worker_v6.py"
        job_json = LOGS_DIR / "_render_job_v6.json"
        job_json.write_text(
            json.dumps({
                "project_root": str(PROJECT_ROOT),
                "blend_path": str(blend_path),
                "frames_dir": str(frames_dir),
                "frames": missing,
                "samples": int(samples),
                "res_pct": int(res_pct),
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
                "from src.frustum_cull import collect_cullable_environment_objects, apply_camera_frustum_cull",
                "bpy.ops.wm.open_mainfile(filepath=job['blend_path'])",
                "scene = bpy.context.scene",
                "configure_cycles_optix(scene, samples=job['samples'])",
                "scene.view_settings.look = 'AgX - Base Contrast'",
                "scene.view_settings.exposure = 0.08",
                "scene.render.resolution_x = 1080",
                "scene.render.resolution_y = 1920",
                "scene.render.resolution_percentage = job['res_pct']",
                "cam = scene.camera",
                "cull_cands = collect_cullable_environment_objects()",
                "frames = job['frames']",
                "fdir = Path(job['frames_dir'])",
                "t_all = time.time()",
                "cull_sum = 0.0",
                "for idx, fr in enumerate(frames):",
                "    out_p = fdir / f'f_{fr:04d}.png'",
                "    if out_p.exists() and out_p.stat().st_size > 15000:",
                "        continue",
                "    t0 = time.time()",
                "    scene.frame_set(fr)",
                "    bpy.context.view_layer.update()",
                "    st = apply_camera_frustum_cull(scene, cam, cull_cands, margin_xy=0.24)",
                "    cull_sum += st['cull_ratio']",
                "    scene.render.filepath = str(out_p)",
                "    bpy.ops.render.render(write_still=True)",
                "    if (idx + 1) % 30 == 0 or idx < 3 or idx + 1 == len(frames):",
                "        dt = time.time() - t0",
                "        elapsed = time.time() - t_all",
                "        rate = elapsed / (idx + 1)",
                "        eta = rate * (len(frames) - idx - 1)",
                "        print(f'[V6 RENDER] {idx+1}/{len(frames)} f={fr:04d} culled={st[\"cull_ratio\"]*100:.0f}% ({dt:.2f}s, avg={rate:.2f}s/f, ETA={eta/60:.1f}m)', flush=True)",
                "avg_c = (cull_sum / max(1, len(frames))) * 100.0",
                "print(f'[V6 RENDER DONE] {len(frames)} frames in {(time.time()-t_all)/60:.2f}m (avg_culled={avg_c:.1f}%)', flush=True)",
            ]),
            encoding="utf-8",
        )
        log_path = LOGS_DIR / "full_render_v6.log"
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
            raise RuntimeError(f"V6 Blender render failed (exit {proc.returncode}):\n" + "\n".join(tail))

    return [frames_dir / f"f_{f:04d}.png" for f in all_frames]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--res-pct", type=int, default=75)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--skip-composite", action="store_true")
    args = parser.parse_args()

    tl_p = DATA_DIR / "timeline_v6.json"
    bl_p = SCENES_DIR / "master_lego_dino_v6.blend"
    render_v6_frustum_culled_frames(bl_p, tl_p, FRAMES_DIR_V6, samples=args.samples, res_pct=args.res_pct, limit=args.limit)

    if not args.skip_composite and args.limit is None:
        tl = json.loads(tl_p.read_text(encoding="utf-8"))
        # Use epic centered triumphant Robot-Claw Apple Catch roar frame right at S12 start (poster frame #14!)
        s12 = [sh for sh in tl["shots"] if sh["shot_id"] == "S12_BukitRisesYawn"][0]
        hero_f = int(s12["start_frame"] + 6)

        out_mp4 = OUT_DIR / "lego_roblox_dino_short_v6_master.mp4"
        composite_final_video(
            tl_p,
            FRAMES_DIR_V6,
            AUDIO_DIR / "master_mix_v6.wav",
            DATA_DIR / "subtitles_v6.json",
            out_mp4,
        )
        generate_thumbnail_and_qc_sheet(
            out_mp4,
            OUT_DIR / "thumbnail_short_v6_master.jpg",
            OUT_DIR / "qc_contact_sheet_v6_master.jpg",
            hero_frame_png=FRAMES_DIR_V6 / f"f_{hero_f:04d}.png",
        )
        _render_v6_thumbnail(FRAMES_DIR_V6 / f"f_{hero_f:04d}.png", OUT_DIR / "thumbnail_short_v6_master.jpg")
        print("V6 MASTER LEGO BATMAN DINOSAUR RENDER & COMPOSITE COMPLETE:", out_mp4)
