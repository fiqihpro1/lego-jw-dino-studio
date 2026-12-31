"""Automated Delivery Verification Suite for V7 Official Smooth Molded LEGO Jurassic World (ZH4lEQqJnEo)."""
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

from src.config import DATA_DIR, OUT_DIR, SCENES_DIR


def test_v7_jw_delivery() -> None:
    mp4 = OUT_DIR / "lego_roblox_dino_short_v7_jw_molded.mp4"
    thumb = OUT_DIR / "thumbnail_short_v7_jw_molded.jpg"
    qc = OUT_DIR / "qc_contact_sheet_v7_jw_molded.jpg"
    blend = SCENES_DIR / "master_lego_dino_v7.blend"
    tl = json.loads((DATA_DIR / "timeline_v6.json").read_text(encoding="utf-8"))
    subs = json.loads((DATA_DIR / "subtitles_v6.json").read_text(encoding="utf-8"))

    for p in (mp4, thumb, qc, blend):
        assert p.exists() and p.stat().st_size > 20_000, f"Missing or tiny deliverable: {p}"

    assert tl["speech_coverage_ratio"] >= 0.92, f"Expected >=92% continuous speech, got {tl['speech_coverage_ratio']}"
    assert tl["max_internal_gap_s"] <= 0.22, f"Internal narration pause too long: {tl['max_internal_gap_s']}s"

    raw = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,duration:format=duration",
        "-of", "json", str(mp4),
    ], text=True)
    info = json.loads(raw)
    vstream = next(s for s in info["streams"] if s["codec_type"] == "video")
    astream = next(s for s in info["streams"] if s["codec_type"] == "audio")

    assert vstream["width"] == 1080 and vstream["height"] == 1920, f"Wrong resolution: {vstream}"
    assert vstream["r_frame_rate"] in ("24/1", "24000/1000"), f"Wrong FPS: {vstream['r_frame_rate']}"
    nb_f = int(vstream["nb_frames"])
    assert nb_f == int(tl["total_frames"]), f"Frame drift: mp4={nb_f} vs timeline={tl['total_frames']}"
    dur_v = float(vstream["duration"])
    dur_a = float(astream["duration"])
    assert abs(dur_v - dur_a) < 0.12, f"A/V drift: video={dur_v}s audio={dur_a}s"

    assert len(subs) == 13, f"Expected 13 subtitles, got {len(subs)}"
    for i, s in enumerate(subs):
        assert s["speaker"] == "narrator"
        assert 0.65 <= s["y_norm"] <= 0.78
        if i > 0:
            assert s["start_s"] >= subs[i - 1]["end_s"] - 0.001

    proc = subprocess.run(
        ["ffmpeg", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    txt = proc.stderr
    summary_idx = txt.rfind("Summary:")
    summary = txt[summary_idx:] if summary_idx != -1 else txt
    m_i = re.findall(r"I:\s*([-0-9.]+)\s*LUFS", summary)
    m_lra = re.findall(r"LRA:\s*([-0-9.]+)\s*LU", summary)
    m_tp = re.findall(r"Peak:\s*([-0-9.]+)\s*dBFS", summary)
    assert m_i and m_lra and m_tp
    i_val, lra_val, tp_val = float(m_i[-1]), float(m_lra[-1]), float(m_tp[-1])
    assert -15.5 <= i_val <= -12.5, f"Integrated loudness out of spec: {i_val} LUFS"
    assert lra_val >= 1.2
    assert tp_val <= -1.0

    with Image.open(thumb) as im_t:
        assert im_t.size == (1080, 1920)
    with Image.open(qc) as im_q:
        assert im_q.size[0] >= 1080 and im_q.size[1] >= 1920

    mb = mp4.stat().st_size / (1024 * 1024)
    print(
        f"ALL V7 SMOOTH MOLDED LEGO JW DELIVERY TESTS PASSED! "
        f"(mp4={mb:.2f}MB, frames={nb_f}, dur={dur_v:.2f}s, "
        f"speech={tl['speech_coverage_ratio']*100:.1f}%, max_gap={tl['max_internal_gap_s']:.3f}s, "
        f"I={i_val:.1f} LUFS, LRA={lra_val:.1f} LU, TP={tp_val:.1f} dBTP, subs=13/13 safe)"
    )


if __name__ == "__main__":
    test_v7_jw_delivery()
