"""Task 7 test: final 1080x1920 24fps MP4 decode, loudness, subtitle safe zone, thumbnail & 16-frame QC."""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.render_and_composite import render_subtitle_overlay_png


def test_subtitle_safe_zone_bounds():
    """Verify rendered subtitle overlay pixels stay strictly within YouTube Shorts safe zone (Review Focus #5)."""
    sample = {
        "shot_id": "S04",
        "speaker": "trex",
        "text": "WOI! BALIKIN APEL GUE!!",
        "highlight_words": ["WOI!", "APEL GUE!!"],
        "y_norm": 0.70,
    }
    ov = render_subtitle_overlay_png(sample, width=1080, height=1920)
    assert ov.size == (1080, 1920)
    alpha = np.asarray(ov)[:, :, 3]
    ys, xs = np.where(alpha > 20)
    assert len(ys) > 500, "Subtitle rendered blank!"
    y_min_pct = float(ys.min()) / 1920.0
    y_max_pct = float(ys.max()) / 1920.0
    x_min_pct = float(xs.min()) / 1080.0
    x_max_pct = float(xs.max()) / 1080.0
    assert 0.62 <= y_min_pct and y_max_pct <= 0.77, (
        f"Subtitle vertical bounds unsafe: {y_min_pct:.3f}..{y_max_pct:.3f}"
    )
    assert 0.04 <= x_min_pct and x_max_pct <= 0.96, (
        f"Subtitle horizontal bounds clipped: {x_min_pct:.3f}..{x_max_pct:.3f}"
    )


def test_final_mp4_thumbnail_and_qc_sheet():
    tl = json.loads((PROJECT_ROOT / "data" / "timeline.json").read_text(encoding="utf-8"))
    out_mp4 = PROJECT_ROOT / "out" / "lego_roblox_dino_short_final.mp4"
    thumb = PROJECT_ROOT / "out" / "thumbnail_short.jpg"
    qc_sheet = PROJECT_ROOT / "out" / "qc_contact_sheet.jpg"

    assert out_mp4.exists() and out_mp4.stat().st_size > 1_000_000, f"Missing/tiny MP4: {out_mp4}"
    assert thumb.exists() and thumb.stat().st_size > 80_000, f"Missing/tiny thumbnail: {thumb}"
    assert qc_sheet.exists() and qc_sheet.stat().st_size > 120_000, f"Missing/tiny QC sheet: {qc_sheet}"

    # 1. ffprobe stream & sync verification (Review Focus #4)
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(out_mp4),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    v_streams = [s for s in info["streams"] if s["codec_type"] == "video"]
    a_streams = [s for s in info["streams"] if s["codec_type"] == "audio"]
    assert len(v_streams) == 1 and len(a_streams) == 1
    vs, aus = v_streams[0], a_streams[0]

    assert int(vs["width"]) == 1080 and int(vs["height"]) == 1920
    assert vs["codec_name"] == "h264"
    assert vs["pix_fmt"] == "yuv420p"
    assert aus["codec_name"] == "aac"
    assert int(vs["nb_frames"]) == int(tl["total_frames"]), (
        f"Exact frame count mismatch (Important #4): mp4={vs['nb_frames']} vs timeline={tl['total_frames']}"
    )
    num, den = map(int, vs["r_frame_rate"].split("/"))
    assert abs((num / den) - 24.0) < 0.05, f"Unexpected FPS: {vs['r_frame_rate']}"

    v_dur = float(vs.get("duration") or info["format"]["duration"])
    a_dur = float(aus.get("duration") or info["format"]["duration"])
    assert 26.0 <= v_dur <= 30.5, f"Video dur out of range: {v_dur:.2f}s"
    assert abs(v_dur - a_dur) <= 0.15, f"A/V drift: video={v_dur:.3f}s vs audio={a_dur:.3f}s"
    assert abs(v_dur - tl["total_duration_s"]) <= 0.15, (
        f"MP4 dur {v_dur:.3f}s != timeline {tl['total_duration_s']:.3f}s"
    )

    # 2. Loudness audit on FINAL encoded MP4 (including AAC true-peak headroom!)
    eb = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(out_mp4), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    m_i = re.findall(r"I:\s*(-?\d+\.\d+)\s*LUFS", eb.stderr)
    m_tp = re.findall(r"Peak:\s*(-?\d+\.\d+)\s*dBFS", eb.stderr)
    assert m_i and m_tp
    lufs, tp = float(m_i[-1]), float(m_tp[-1])
    assert -15.2 <= lufs <= -12.8, f"Final MP4 loudness out of range: {lufs:.2f} LUFS"
    assert tp <= -1.0, f"Final MP4 AAC true peak too hot: {tp:.2f} dBTP"

    # 3. Thumbnail & 16-frame QC sheet pixel integrity (non-black, high contrast)
    im_t = Image.open(thumb).convert("RGB")
    assert im_t.size == (1080, 1920)
    arr_qc = np.asarray(Image.open(qc_sheet).convert("RGB"), dtype=np.float32)
    assert float(arr_qc.mean()) > 45.0 and float(arr_qc.std()) > 25.0, "QC sheet looks black/corrupt!"

    print(
        f"ALL FINAL DELIVERY CHECKS PASSED (dur={v_dur:.2f}s, size={out_mp4.stat().st_size // 1024} KB, "
        f"I={lufs:.2f} LUFS, TP={tp:.2f} dBTP)"
    )


if __name__ == "__main__":
    test_subtitle_safe_zone_bounds()
    test_final_mp4_thumbnail_and_qc_sheet()
