"""Automated Delivery Verification Suite for EP02 ('T-Rex Disuruh Makan Bakso!')."""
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


def test_ep02_delivery() -> None:
    mp4 = OUT_DIR / "ep02_bakso_trex_final.mp4"
    thumb = OUT_DIR / "ep02_bakso_trex_thumb.jpg"
    qc = OUT_DIR / "ep02_bakso_trex_qc.jpg"
    blend = SCENES_DIR / "ep02_bakso_trex.blend"
    tl = json.loads((DATA_DIR / "ep02_timeline.json").read_text(encoding="utf-8"))
    for p in (mp4, thumb, qc, blend):
        assert p.exists() and p.stat().st_size > 20_000, f"Missing/tiny: {p}"

    assert tl["speech_coverage_ratio"] >= 0.88
    assert tl["max_internal_gap_s"] <= 0.22

    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,nb_frames,duration", "-of", "json", str(mp4),
    ], text=True))
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    aus = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert vs["width"] == 1080 and vs["height"] == 1920
    assert vs["r_frame_rate"] in ("24/1", "24000/1000")
    assert int(vs["nb_frames"]) == int(tl["total_frames"])
    assert abs(float(vs["duration"]) - float(aus["duration"])) < 0.12

    proc = subprocess.run(["ffmpeg", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, check=True)
    idx = proc.stderr.rfind("Summary:")
    summ = proc.stderr[idx:] if idx != -1 else proc.stderr
    i_val = float(re.findall(r"I:\s*([-0-9.]+)\s*LUFS", summ)[-1])
    lra_val = float(re.findall(r"LRA:\s*([-0-9.]+)\s*LU", summ)[-1])
    tp_val = float(re.findall(r"Peak:\s*([-0-9.]+)\s*dBFS", summ)[-1])
    assert -15.5 <= i_val <= -12.5
    assert lra_val >= 1.2
    assert tp_val <= -1.0

    with Image.open(thumb) as it:
        assert it.size == (1080, 1920)
    with Image.open(qc) as iq:
        assert iq.size == (1440, 2560)

    print(
        f"ALL EP02 BAKSO T-REX DELIVERY TESTS PASSED! "
        f"(mp4={mp4.stat().st_size/1024/1024:.2f}MB, frames={vs['nb_frames']}, dur={float(vs['duration']):.2f}s, "
        f"speech={tl['speech_coverage_ratio']*100:.1f}%, max_gap={tl['max_internal_gap_s']:.3f}s, "
        f"I={i_val:.1f} LUFS, LRA={lra_val:.1f} LU, TP={tp_val:.1f} dBTP)"
    )


if __name__ == "__main__":
    test_ep02_delivery()
