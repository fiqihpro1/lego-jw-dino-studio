"""V3 Delivery Verification Gate: MP4 specs, loudness, single-narrator subtitles, safe-zone & artifacts."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DATA_DIR, OUT_DIR
from src.render_and_composite import render_subtitle_overlay_png


def _probe_json(path: Path) -> dict:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        text=True,
    )
    return json.loads(out)


def _measure_ebur128(path: Path) -> tuple[float, float, float]:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    stderr = proc.stderr
    m_i = re.findall(r"Integrated loudness:\s*\r?\n\s*I:\s*([-0-9.]+)\s*LUFS", stderr)
    m_lra = re.findall(r"Loudness range:\s*\r?\n\s*LRA:\s*([-0-9.]+)\s*LU", stderr)
    m_tp = re.findall(r"True peak:\s*\r?\n\s*Peak:\s*([-0-9.]+)\s*dBFS", stderr)
    assert m_i and m_lra and m_tp, f"Failed to parse ebur128 output:\n{stderr[-600:]}"
    return float(m_i[-1]), float(m_lra[-1]), float(m_tp[-1])


def run_tests() -> None:
    tl_p = DATA_DIR / "timeline_v3.json"
    subs_p = DATA_DIR / "subtitles_v3.json"
    mp4_p = OUT_DIR / "lego_roblox_dino_short_v3_micro.mp4"
    thumb_p = OUT_DIR / "thumbnail_short_v3.jpg"
    qc_p = OUT_DIR / "qc_contact_sheet_v3.jpg"

    # 1. Timeline & Single-Narrator Integrity
    tl = json.loads(tl_p.read_text(encoding="utf-8"))
    assert tl["fps"] == 24
    assert tl["total_frames"] == 756, f"Expected 756 frames, got {tl['total_frames']}"
    assert tl["engine_used"] == "gemini_single_narrator_charon"
    assert all(sh["speaker"] == "narrator" and sh["camera_mode"] == "smooth" for sh in tl["shots"])
    for sh in tl["shots"]:
        assert Path(sh["vo_path"]).exists(), f"Missing VO WAV: {sh['vo_path']}"

    # 2. Subtitles: Single Voice, Zero Overlap, Shorts Safe Zone
    subs = json.loads(subs_p.read_text(encoding="utf-8"))
    assert len(subs) == 12, f"Expected 12 V3 subtitles, got {len(subs)}"
    for i, s in enumerate(subs):
        assert s["speaker"] == "narrator", f"Non-narrator speaker found: {s}"
        assert 0.66 <= float(s["y_norm"]) <= 0.74, f"Unsafe y_norm: {s}"
        if i > 0:
            assert subs[i - 1]["end_s"] <= s["start_s"], f"Overlap between {subs[i-1]['shot_id']} and {s['shot_id']}"
        ov = render_subtitle_overlay_png(s)
        alpha = ov.getchannel("A")
        bbox = alpha.getbbox()
        assert bbox is not None, f"Empty subtitle overlay: {s}"
        _, y0, _, y1 = bbox
        assert y0 >= int(1920 * 0.56), f"Subtitle too high (y0={y0}): {s['text']}"
        assert y1 <= int(1920 * 0.80), f"Subtitle encroaches bottom Shorts UI (y1={y1}): {s['text']}"

    # 3. Final Encoded MP4 Specs
    assert mp4_p.exists() and mp4_p.stat().st_size > 2_000_000, f"Invalid MP4: {mp4_p}"
    info = _probe_json(mp4_p)
    v_streams = [s for s in info["streams"] if s["codec_type"] == "video"]
    a_streams = [s for s in info["streams"] if s["codec_type"] == "audio"]
    assert len(v_streams) == 1 and len(a_streams) == 1
    vs, as_ = v_streams[0], a_streams[0]
    assert int(vs["width"]) == 1080 and int(vs["height"]) == 1920, f"Wrong resolution: {vs}"
    assert vs["codec_name"] == "h264" and vs["pix_fmt"] == "yuv420p"
    assert vs["r_frame_rate"] == "24/1"
    assert int(vs["nb_frames"]) == 756, f"Expected exact 756 frames, got {vs['nb_frames']}"
    dur = float(info["format"]["duration"])
    assert abs(dur - 31.50) <= 0.15, f"Duration drift: {dur}s"
    assert as_["codec_name"] == "aac" and int(as_["sample_rate"]) == 48000 and int(as_["channels"]) == 2

    # 4. Decoded MP4 Loudness (YouTube Shorts Target: -14 LUFS, <= -1.0 dBTP)
    lufs, lra, tp = _measure_ebur128(mp4_p)
    assert -15.5 <= lufs <= -12.5, f"Loudness out of range: {lufs} LUFS"
    assert lra >= 1.5, f"Dynamic range too flat: {lra} LU"
    assert tp <= -1.0, f"True peak exceeds -1.0 dBTP: {tp} dBFS"

    # 5. Thumbnail & QC Sheet Dimensions
    assert thumb_p.exists() and qc_p.exists()
    with Image.open(thumb_p) as im_t:
        assert im_t.size == (1080, 1920), f"Bad thumb size: {im_t.size}"
    with Image.open(qc_p) as im_q:
        assert im_q.size == (1440, 2560), f"Bad QC sheet size: {im_q.size}"

    print(
        f"ALL V3 DELIVERY TESTS PASSED! "
        f"(mp4={mp4_p.stat().st_size/1e6:.2f}MB, frames=756, dur={dur:.2f}s, "
        f"I={lufs:.1f} LUFS, LRA={lra:.1f} LU, TP={tp:.1f} dBTP, subs=12/12 safe)"
    )


if __name__ == "__main__":
    run_tests()
