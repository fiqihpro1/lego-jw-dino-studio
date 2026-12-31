"""V2 Full Smooth 24fps Delivery Verification Test (MP4 streams, exact 893 frames, loudness, all-13 subtitles, QC)."""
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


def run_v2_verification():
    tl = json.loads((PROJECT_ROOT / "data" / "timeline_v2.json").read_text(encoding="utf-8"))
    subs = json.loads((PROJECT_ROOT / "data" / "subtitles_v2.json").read_text(encoding="utf-8"))
    out_mp4 = PROJECT_ROOT / "out" / "lego_roblox_dino_short_v2_smooth.mp4"
    thumb = PROJECT_ROOT / "out" / "thumbnail_short_v2.jpg"
    qc_sheet = PROJECT_ROOT / "out" / "qc_contact_sheet_v2.jpg"

    assert out_mp4.exists() and out_mp4.stat().st_size > 2_000_000
    assert thumb.exists() and thumb.stat().st_size > 80_000
    assert qc_sheet.exists() and qc_sheet.stat().st_size > 120_000

    # 1. All 13 V2 subtitles stay strictly within Shorts safe zone
    assert len(subs) == 13
    for entry in subs:
        ov = render_subtitle_overlay_png(entry, width=1080, height=1920)
        alpha = np.asarray(ov)[:, :, 3]
        ys, xs = np.where(alpha > 20)
        assert len(ys) > 300, f"Blank subtitle for {entry['shot_id']}"
        y_min, y_max = float(ys.min()) / 1920.0, float(ys.max()) / 1920.0
        x_min, x_max = float(xs.min()) / 1080.0, float(xs.max()) / 1080.0
        assert 0.62 <= y_min and y_max <= 0.77, f"{entry['shot_id']} unsafe Y: {y_min:.3f}..{y_max:.3f}"
        assert 0.03 <= x_min and x_max <= 0.97, f"{entry['shot_id']} clipped X: {x_min:.3f}..{x_max:.3f}"

    # 2. ffprobe exact frame count (893 frames @ 24fps), codec, pixel format, A/V sync
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(out_mp4)],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    aus = next(s for s in info["streams"] if s["codec_type"] == "audio")

    assert int(vs["width"]) == 1080 and int(vs["height"]) == 1920
    assert vs["codec_name"] == "h264"
    assert vs["pix_fmt"] == "yuv420p"
    assert aus["codec_name"] == "aac"
    assert int(vs["nb_frames"]) == int(tl["total_frames"]), (
        f"Exact frame count mismatch: mp4={vs['nb_frames']} vs timeline={tl['total_frames']}"
    )
    num, den = map(int, vs["r_frame_rate"].split("/"))
    assert abs((num / den) - 24.0) < 0.05

    v_dur = float(vs.get("duration") or info["format"]["duration"])
    a_dur = float(aus.get("duration") or info["format"]["duration"])
    assert abs(v_dur - a_dur) <= 0.12, f"A/V drift: v={v_dur:.3f}s a={a_dur:.3f}s"

    # 3. Final MP4 loudness audit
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
    assert -15.2 <= lufs <= -12.8, f"Loudness out of range: {lufs:.2f} LUFS"
    assert tp <= -1.0, f"True Peak too hot: {tp:.2f} dBTP"

    # 4. Thumbnail & QC sheet sanity
    assert Image.open(thumb).size == (1080, 1920)
    arr = np.asarray(Image.open(qc_sheet).convert("RGB"), dtype=np.float32)
    assert float(arr.mean()) > 45.0 and float(arr.std()) > 25.0

    print(
        f"ALL V2 SMOOTH DELIVERY CHECKS PASSED "
        f"(frames={vs['nb_frames']}, dur={v_dur:.2f}s, size={out_mp4.stat().st_size // 1024} KB, "
        f"I={lufs:.2f} LUFS, TP={tp:.2f} dBTP)"
    )


if __name__ == "__main__":
    run_v2_verification()
