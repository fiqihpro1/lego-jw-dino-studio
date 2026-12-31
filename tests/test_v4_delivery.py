"""V4 LEGO Jurassic Park Delivery Verification Gate: MP4 specs, loudness, single-narrator subtitles & artifacts."""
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
    tl_p = DATA_DIR / "timeline_v4.json"
    subs_p = DATA_DIR / "subtitles_v4.json"
    mp4_p = OUT_DIR / "lego_roblox_dino_short_v4_jurassic.mp4"
    thumb_p = OUT_DIR / "thumbnail_short_v4_jurassic.jpg"
    qc_p = OUT_DIR / "qc_contact_sheet_v4_jurassic.jpg"

    tl = json.loads(tl_p.read_text(encoding="utf-8"))
    assert tl["version"] == 4 and tl["fps"] == 24 and tl["total_frames"] == 756
    assert tl["engine_used"] == "gemini_single_narrator_charon"
    assert all(sh["speaker"] == "narrator" and sh["camera_mode"] == "smooth" for sh in tl["shots"])
    for sh in tl["shots"]:
        assert Path(sh["vo_path"]).exists(), f"Missing VO WAV: {sh['vo_path']}"

    subs = json.loads(subs_p.read_text(encoding="utf-8"))
    assert len(subs) == 12
    assert any("RAPTOR BLUE" in s["text"] for s in subs), "Expected Raptor Blue subtitle in V4!"
    for i, s in enumerate(subs):
        assert s["speaker"] == "narrator"
        assert 0.66 <= float(s["y_norm"]) <= 0.74
        if i > 0:
            assert subs[i - 1]["end_s"] <= s["start_s"], f"Overlap: {subs[i-1]['shot_id']} vs {s['shot_id']}"
        ov = render_subtitle_overlay_png(s)
        bbox = ov.getchannel("A").getbbox()
        assert bbox is not None
        _, y0, _, y1 = bbox
        assert y0 >= int(1920 * 0.56) and y1 <= int(1920 * 0.80)

    assert mp4_p.exists() and mp4_p.stat().st_size > 2_000_000
    info = _probe_json(mp4_p)
    vs = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    as_ = [s for s in info["streams"] if s["codec_type"] == "audio"][0]
    assert int(vs["width"]) == 1080 and int(vs["height"]) == 1920
    assert vs["codec_name"] == "h264" and vs["pix_fmt"] == "yuv420p"
    assert vs["r_frame_rate"] == "24/1" and int(vs["nb_frames"]) == 756
    dur = float(info["format"]["duration"])
    assert abs(dur - 31.50) <= 0.15
    assert as_["codec_name"] == "aac" and int(as_["sample_rate"]) == 48000 and int(as_["channels"]) == 2

    lufs, lra, tp = _measure_ebur128(mp4_p)
    assert -15.5 <= lufs <= -12.5, f"Loudness out of range: {lufs}"
    assert lra >= 1.5, f"LRA too flat: {lra}"
    assert tp <= -1.0, f"True peak exceeds -1.0: {tp}"

    assert thumb_p.exists() and qc_p.exists()
    with Image.open(thumb_p) as im_t:
        assert im_t.size == (1080, 1920)
    with Image.open(qc_p) as im_q:
        assert im_q.size == (1440, 2560)

    print(
        f"ALL V4 JURASSIC PARK DELIVERY TESTS PASSED! "
        f"(mp4={mp4_p.stat().st_size/1e6:.2f}MB, frames=756, dur={dur:.2f}s, "
        f"I={lufs:.1f} LUFS, LRA={lra:.1f} LU, TP={tp:.1f} dBTP, subs=12/12 safe)"
    )


if __name__ == "__main__":
    run_tests()
