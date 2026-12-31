"""Task 2 tests: Indonesian expressive VO synthesis, edge-tts normalization, and timeline lock."""
import json
import sys
import wave
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audio_vo import build_all_vo_and_timeline, normalize_for_edge_tts


def test_normalize_for_edge_tts_collapses_elongations():
    cleaned = normalize_for_edge_tts("NASIBBBB!! GAWAT— NAAASIBBB!!")
    assert "BBB" not in cleaned
    assert "AAA" not in cleaned
    assert "—" not in cleaned
    assert "NASIB" in cleaned.upper()


def test_build_all_vo_and_timeline_generates_valid_wavs_and_locked_timeline():
    timeline = build_all_vo_and_timeline(engine="auto")

    assert timeline["fps"] == 24
    assert 26.0 <= timeline["total_duration_s"] <= 30.5, (
        f"Total duration out of Shorts range: {timeline['total_duration_s']}"
    )
    shots = timeline["shots"]
    assert len(shots) == 9
    assert shots[0]["start_frame"] == 0

    for idx, sh in enumerate(shots):
        if idx > 0:
            assert sh["start_frame"] == shots[idx - 1]["end_frame"], (
                f"Non-contiguous shot boundary at {sh['shot_id']}"
            )
        dur_frames = sh["end_frame"] - sh["start_frame"]
        assert dur_frames > 0 and dur_frames % 2 == 0, (
            f"{sh['shot_id']} frame count {dur_frames} not positive even (on twos)"
        )
        # Stepped vs smooth render_frames policy
        rframes = sh["render_frames"]
        assert len(rframes) > 0
        if sh["camera_mode"] == "stepped":
            assert all((f - sh["start_frame"]) % 2 == 0 for f in rframes), (
                f"{sh['shot_id']} stepped mode has odd offsets"
            )
            assert len(rframes) == dur_frames // 2
        else:
            assert rframes == list(range(sh["start_frame"], sh["end_frame"]))

        # Verify actual WAV file exists and is non-silent
        vo_path = Path(sh["vo_path"])
        assert vo_path.exists(), f"Missing VO WAV: {vo_path}"
        with wave.open(str(vo_path), "rb") as wf:
            sr = wf.getframerate()
            assert sr in (24000, 48000)
            raw = wf.readframes(wf.getnframes())
            pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            rms = float(np.sqrt(np.mean(pcm ** 2)) + 1e-12)
            rms_db = 20.0 * np.log10(rms)
            assert rms_db > -45.0, f"{sh['shot_id']} VO too silent: {rms_db:.1f} dBFS"

    # Verify timeline.json written to disk
    tl_file = PROJECT_ROOT / "data" / "timeline.json"
    assert tl_file.exists()
    loaded = json.loads(tl_file.read_text(encoding="utf-8"))
    assert loaded["total_frames"] == shots[-1]["end_frame"]


if __name__ == "__main__":
    test_normalize_for_edge_tts_collapses_elongations()
    test_build_all_vo_and_timeline_generates_valid_wavs_and_locked_timeline()
    print("ALL AUDIO VO TESTS PASSED")

