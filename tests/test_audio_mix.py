"""Task 3 test: procedural LEGO ABS SFX, comedy BGM, -14 LUFS mastering & safe-zone subtitles."""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audio_sfx_mix import build_master_audio_and_subtitles


def _measure_ebur128(wav_path: Path) -> tuple[float, float]:
    cmd = [
        "ffmpeg", "-hide_banner", "-i", str(wav_path),
        "-af", "ebur128=peak=true", "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    text = res.stderr
    m_i = re.findall(r"I:\s*(-?\d+\.\d+)\s*LUFS", text)
    m_tp = re.findall(r"Peak:\s*(-?\d+\.\d+)\s*dBFS", text)
    assert m_i, f"Could not parse Integrated LUFS from ebur128 output:\n{text[-600:]}"
    assert m_tp, f"Could not parse True Peak from ebur128 output:\n{text[-600:]}"
    return float(m_i[-1]), float(m_tp[-1])


def test_audio_mix_and_subtitles():
    tl_path = PROJECT_ROOT / "data" / "timeline.json"
    assert tl_path.exists(), "timeline.json must exist before Task 3"
    tl = json.loads(tl_path.read_text(encoding="utf-8"))

    res = build_master_audio_and_subtitles(tl_path)
    master_wav = Path(res["master_wav"])
    subs_path = Path(res["subtitles_json"])
    assert master_wav.exists(), f"Missing {master_wav}"
    assert subs_path.exists(), f"Missing {subs_path}"

    with wave.open(str(master_wav), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 2
        dur_s = wf.getnframes() / float(wf.getframerate())
    assert abs(dur_s - tl["total_duration_s"]) <= 0.06, (
        f"Master WAV dur {dur_s:.3f}s != timeline {tl['total_duration_s']:.3f}s"
    )

    lufs, tp = _measure_ebur128(master_wav)
    assert -15.2 <= lufs <= -12.8, f"Loudness out of range: {lufs:.2f} LUFS"
    assert tp <= -1.4, f"True Peak too hot: {tp:.2f} dBTP"

    subs = json.loads(subs_path.read_text(encoding="utf-8"))
    assert len(subs) == 9
    for sub in subs:
        assert sub["text"].strip()
        assert 0.66 <= sub["y_norm"] <= 0.75, f"Unsafe subtitle Y: {sub['y_norm']}"
        assert 0.0 <= sub["start_s"] < sub["end_s"] <= tl["total_duration_s"] + 0.05

    print(f"ALL AUDIO MIX TESTS PASSED (dur={dur_s:.2f}s, I={lufs:.2f} LUFS, TP={tp:.2f} dBTP)")


if __name__ == "__main__":
    test_audio_mix_and_subtitles()
