"""V5 Continuous Expressive Single-Narrator Storytelling Audio (100% Charon Gemini TTS, Snappy Pacing, Zero Dead Gaps!)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.audio_sfx_mix import (
    SR,
    _add,
    _read_mono_48k,
    _synth_bike_bell,
    _synth_boing,
    _synth_giant_sneeze,
    _synth_hero_ding,
    _synth_impact_boom,
    _synth_mecha_lock,
    _synth_meteor_whistle,
    _synth_pop,
    _synth_record_scratch,
    _synth_roar,
    _synth_rumble_vine_boom,
    _synth_slide_whistle_fail,
    _synth_stomp,
    _synth_thunder_crack,
    _synth_tooth_ting,
    _synth_whoosh,
    _two_pass_loudnorm,
    synth_lego_click,
    synth_snap_build,
    synth_stud_scatter,
)
from src.audio_v3_single import _synth_v3_warm_bgm
from src.audio_v4_jurassic import _synth_raptor_chirp
from src.config import AUDIO_DIR, DATA_DIR, FPS, VO_DIR

VO_DIR_V5 = AUDIO_DIR / "vo_v5"


def _tighten_and_pace_wav(src_wav: Path, dst_wav: Path, tempo: float = 1.0, max_gap_s: float = 0.20, keep_gap_s: float = 0.12) -> np.ndarray:
    """Tighten internal silences <= max_gap_s and apply clean pitch-preserving tempo polish via FFmpeg atempo."""
    pcm = _read_mono_48k(src_wav)
    win = int(0.020 * SR)
    env = np.sqrt(np.convolve(pcm ** 2, np.ones(win, dtype=np.float32) / win, mode="same") + 1e-10)
    thresh = float(np.max(env)) * 0.048
    silent = env < thresh

    max_gap_n = int(max_gap_s * SR)
    keep_gap_n = int(keep_gap_s * SR)
    xfade = int(0.012 * SR)

    out_chunks: list[np.ndarray] = []
    n = len(pcm)
    i = 0
    while i < n:
        if not silent[i]:
            j = i
            while j < n and not silent[j]:
                j += 1
            out_chunks.append(pcm[i:j])
            i = j
        else:
            j = i
            while j < n and silent[j]:
                j += 1
            if (j - i) > max_gap_n:
                half = keep_gap_n // 2
                left = pcm[i : min(j, i + half)]
                right = pcm[max(i, j - half) : j]
                if len(left) > xfade and len(right) > xfade:
                    ramp = np.linspace(1.0, 0.0, xfade, dtype=np.float32)
                    seam = left[-xfade:] * ramp + right[:xfade] * (1.0 - ramp)
                    out_chunks.append(np.concatenate([left[:-xfade], seam, right[xfade:]]))
                else:
                    out_chunks.append(np.concatenate([left, right]))
            else:
                out_chunks.append(pcm[i:j])
            i = j

    tight = np.concatenate(out_chunks).astype(np.float32) if out_chunks else pcm
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp_in = Path(td) / "in.wav"
        pcm_i16 = (np.clip(tight, -0.99, 0.99) * 32767.0).astype(np.int16)
        with wave.open(str(tmp_in), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        if abs(tempo - 1.0) > 0.01:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(tmp_in), "-af", f"atempo={tempo:.3f}", "-ar", str(SR), "-ac", "1", str(dst_wav)],
                check=True,
            )
        else:
            dst_wav.write_bytes(tmp_in.read_bytes())

    return _read_mono_48k(dst_wav)


def build_v5_storytelling_audio() -> dict:
    """Assemble continuous expressive V5 storytelling VO (100% single Charon voice, tight <=0.20s pauses, exact beat lock!)."""
    VO_DIR_V5.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load & polish our expressive continuous Charon storytelling takes (ZERO dead silence!)
    p1_pcm = _tighten_and_pace_wav(VO_DIR_V5 / "P1_raw.wav", VO_DIR_V5 / "P1_snappy.wav", tempo=1.18, max_gap_s=0.18, keep_gap_s=0.10)
    p2_pcm = _tighten_and_pace_wav(VO_DIR_V5 / "P2_raw.wav", VO_DIR_V5 / "P2_snappy.wav", tempo=1.10, max_gap_s=0.18, keep_gap_s=0.10)
    s05_pcm = _tighten_and_pace_wav(VO_DIR / "S05.wav", VO_DIR_V5 / "P3a_meteor.wav", tempo=1.06, max_gap_s=0.18, keep_gap_s=0.10)
    s08_pcm = _tighten_and_pace_wav(VO_DIR / "S08.wav", VO_DIR_V5 / "P3b_bukit.wav", tempo=1.04, max_gap_s=0.18, keep_gap_s=0.10)

    d1 = len(p1_pcm) / float(SR)
    d2 = len(p2_pcm) / float(SR)
    d3a = len(s05_pcm) / float(SR)
    d3b = len(s08_pcm) / float(SR)

    # Place narration continuously with crisp 0.16s breathing seams + brisk visual punchline beats!
    p1_0 = 0.12
    p1_1 = p1_0 + d1
    p2_0 = p1_1 + 0.18
    p2_1 = p2_0 + d2
    p3a_0 = p2_1 + 0.18
    p3a_1 = p3a_0 + d3a
    # Compact energetic 3.1s visual COD + Robot Claw Suit-Up twist packed with continuous SFX (zero dead quiet!)
    p3b_0 = p3a_1 + 3.10
    p3b_1 = p3b_0 + d3b
    # Crisp 2.15s Giant Yawn + MEGA SNEEZE finale!
    total_s_raw = p3b_1 + 2.15

    total_frames = int(round(total_s_raw * FPS))
    total_s = round(total_frames / float(FPS), 4)
    n_samples = int(round(total_frames * SR / float(FPS)))

    vo_bus = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float32)
    vo_env = np.zeros(n_samples, dtype=np.float32)

    for pcm, t0 in [(p1_pcm, p1_0), (p2_pcm, p2_0), (s05_pcm, p3a_0), (s08_pcm, p3b_0)]:
        _add(vo_bus, pcm, t0, gain=1.0, pan=0.0)
        t1 = t0 + len(pcm) / float(SR)
        vo_env[max(0, int((t0 - 0.04) * SR)) : min(n_samples, int((t1 + 0.06) * SR))] = 1.0

    # 13 Calm, Breathing Cinema Shots (each ~2.0-3.0s, level horizon, synced to exact narration beats!)
    beat_specs = [
        ("S01_GateEstablish",    0.0,                 p1_0 + d1 * 0.25),
        ("S02_RexyHeroRoar",     p1_0 + d1 * 0.25,    p1_0 + d1 * 0.48),
        ("S03_WalkToApple",      p1_0 + d1 * 0.48,    p1_0 + d1 * 0.72),
        ("S04_TinyArmsFail",     p1_0 + d1 * 0.72,    p2_0),
        ("S05_BlueSneaksSteals", p2_0,                p2_0 + d2 * 0.34),
        ("S06_BlueSnapSkate",    p2_0 + d2 * 0.34,    p2_0 + d2 * 0.62),
        ("S07_BlueShadesKickflip", p2_0 + d2 * 0.62,  p2_0 + d2 * 0.82),
        ("S08_RexyEyePopChase",  p2_0 + d2 * 0.82,    p3a_0),
        ("S09_MeteorSkyPanic",   p3a_0,               p3a_1 + 0.12),
        ("S10_ImpactRangerCOD",  p3a_1 + 0.12,        p3a_1 + 1.85),
        ("S11_RobotClawsApple",  p3a_1 + 1.85,        p3b_0),
        ("S12_BukitRisesYawn",   p3b_0,               p3b_1 + 0.75),
        ("S13_MegaSneezeFinale", p3b_1 + 0.75,        total_s),
    ]

    shots_out = []
    cur_f = 0
    for idx, (bid, ts0, ts1) in enumerate(beat_specs):
        sf = cur_f
        ef = total_frames if idx == len(beat_specs) - 1 else max(sf + 24, int(round(ts1 * FPS)))
        cur_f = ef
        shots_out.append({
            "shot_id": bid,
            "speaker": "narrator",
            "camera_mode": "smooth",
            "start_frame": sf,
            "end_frame": ef,
            "start_s": round(sf / float(FPS), 4),
            "end_s": round(ef / float(FPS), 4),
            "duration_s": round((ef - sf) / float(FPS), 4),
            "render_frames": list(range(sf, ef)),
        })

    bm = {s["shot_id"]: s for s in shots_out}

    # 13 Crisp Non-Overlapping Subtitles locked directly to the 13 cinema story beats!
    sub_defs = [
        ("S01_GateEstablish",      "DI BALIK GERBANG JURASSIC PARK...",      ["JURASSIC PARK..."]),
        ("S02_RexyHeroRoar",       "PREDATOR PALING DITAKUTI, SI REXY!",     ["SI REXY!"]),
        ("S03_WalkToApple",        "TARGETNYA CUMA SATU APEL MERAH!",        ["APEL MERAH!"]),
        ("S04_TinyArmsFail",       "LOH?! TANGANNYA CUMA DUA JARI?!",        ["DUA JARI?!"]),
        ("S05_BlueSneaksSteals",   "EH, MALAH DICOLONG RAPTOR BLUE!",        ["RAPTOR BLUE!"]),
        ("S06_BlueSnapSkate",      "BLUE LANGSUNG RAKIT SKATEBOARD!",        ["RAKIT SKATEBOARD!"]),
        ("S07_BlueShadesKickflip", "PASANG KACAMATA, NGEBUT KABUR!",         ["NGEBUT KABUR!"]),
        ("S08_RexyEyePopChase",    "REXY MELOTOT NGAMUK MENGEJAR!",          ["MELOTOT NGAMUK"]),
        ("S09_MeteorSkyPanic",     "GAWAT! METEOR PUNAH—",                   ["METEOR"]),
        ("S10_ImpactRangerCOD",    "EH, TERNYATA KURIR PAKET COD!",          ["PAKET COD!"]),
        ("S11_RobotClawsApple",    "SUIT-UP TANGAN CAPIT ROBOT!",            ["TANGAN CAPIT"]),
        ("S12_BukitRisesYawn",     "LAH... ITU BUKAN BUKIT?! HAAA...",       ["BUKAN BUKIT?!"]),
        ("S13_MegaSneezeFinale",   "HAAACHIIIM!!",                           ["HAAACHIIIM!!"]),
    ]
    subtitles = []
    for sid, txt, hi in sub_defs:
        sh = bm[sid]
        subtitles.append({
            "shot_id": sid,
            "speaker": "narrator",
            "start_s": round(sh["start_s"] + 0.04, 3),
            "end_s": round(sh["end_s"] - 0.04, 3),
            "text": txt,
            "highlight_words": hi,
            "y_norm": 0.72,
        })

    # Crisp Playful SFX tightly synced to EVERY beat!
    _add(sfx_bus, _synth_whoosh(0.32, False), bm["S01_GateEstablish"]["start_s"] + 0.08, gain=0.34, pan=0.0)
    _add(sfx_bus, _synth_roar(0.82, 0.94), bm["S02_RexyHeroRoar"]["start_s"] + 0.22, gain=0.48, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(18, 0.85, seed=12), bm["S02_RexyHeroRoar"]["start_s"] + 0.75, gain=0.34, pan=-0.2)

    tw = bm["S03_WalkToApple"]["start_s"]
    _add(sfx_bus, _synth_stomp(1), tw + 0.18, gain=0.56, pan=-0.15)
    _add(sfx_bus, _synth_stomp(2), tw + 0.85, gain=0.56, pan=0.10)
    _add(sfx_bus, _synth_stomp(3), tw + 1.52, gain=0.56, pan=-0.10)

    tf = bm["S04_TinyArmsFail"]["start_s"]
    _add(sfx_bus, _synth_record_scratch(), tf + 0.08, gain=0.58, pan=0.0)
    _add(sfx_bus, _synth_slide_whistle_fail(), tf + 0.45, gain=0.42, pan=0.0)
    _add(sfx_bus, _synth_boing(), tf + 1.65, gain=0.48, pan=-0.1)
    _add(sfx_bus, _synth_boing(), tf + 2.35, gain=0.46, pan=0.1)

    tb = bm["S05_BlueSneaksSteals"]["start_s"]
    _add(sfx_bus, _synth_tooth_ting(), tb + 0.25, gain=0.62, pan=-0.1)
    _add(sfx_bus, _synth_raptor_chirp(), tb + 1.15, gain=0.66, pan=0.2)

    tsk = bm["S06_BlueSnapSkate"]["start_s"]
    _add(sfx_bus, synth_snap_build(16, 0.82, seed=41), tsk + 0.25, gain=0.72, pan=0.15)

    tsh = bm["S07_BlueShadesKickflip"]["start_s"]
    _add(sfx_bus, _synth_hero_ding(), tsh + 0.15, gain=0.46, pan=0.2)
    _add(sfx_bus, _synth_boing(), tsh + 0.90, gain=0.50, pan=0.1)

    tep = bm["S08_RexyEyePopChase"]["start_s"]
    _add(sfx_bus, _synth_pop(), tep + 0.15, gain=0.72, pan=-0.15)
    _add(sfx_bus, synth_stud_scatter(18, 0.80, seed=45), tep + 0.32, gain=0.38, pan=-0.1)

    tmt = bm["S09_MeteorSkyPanic"]["start_s"]
    _add(sfx_bus, _synth_thunder_crack(), tmt + 0.06, gain=0.54, pan=0.0)
    _add(sfx_bus, _synth_meteor_whistle(max(1.2, bm["S09_MeteorSkyPanic"]["duration_s"] - 0.12)), tmt + 0.18, gain=0.54, pan=0.15)

    tcd = bm["S10_ImpactRangerCOD"]["start_s"]
    _add(sfx_bus, _synth_impact_boom(), tcd + 0.02, gain=0.78, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(42, 0.95, seed=61), tcd + 0.14, gain=0.60, pan=0.0)
    _add(sfx_bus, synth_snap_build(10, 0.42, seed=67), tcd + 0.72, gain=0.64, pan=0.15)
    _add(sfx_bus, _synth_bike_bell(), tcd + 1.25, gain=0.68, pan=0.2)

    tcl = bm["S11_RobotClawsApple"]["start_s"]
    _add(sfx_bus, _synth_mecha_lock(), tcl + 0.12, gain=0.78, pan=0.0)
    _add(sfx_bus, synth_lego_click(0.05, seed=79, pitch_mult=0.90), tcl + 0.88, gain=0.66, pan=0.0)

    tbk = bm["S12_BukitRisesYawn"]["start_s"]
    _add(sfx_bus, _synth_rumble_vine_boom(1.8), tbk + 0.08, gain=0.70, pan=0.0)
    _add(sfx_bus, _synth_whoosh(0.45, True), tbk + bm["S12_BukitRisesYawn"]["duration_s"] * 0.65, gain=0.46, pan=0.15)

    tsn = bm["S13_MegaSneezeFinale"]["start_s"]
    _add(sfx_bus, _synth_giant_sneeze(), tsn + 0.12, gain=0.88, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(52, 1.05, seed=96), tsn + 0.36, gain=0.70, pan=0.0)

    win = int(0.08 * SR)
    smooth_mask = np.convolve(vo_env, np.ones(win, dtype=np.float32) / win, mode="same")
    duck_gain = (1.0 - 0.62 * np.clip(smooth_mask, 0.0, 1.0))[:, None]

    bgm_bus = _synth_v3_warm_bgm(total_frames) * duck_gain
    mix = vo_bus * 1.00 + sfx_bus * 0.64 + bgm_bus * 0.48
    peak = float(np.max(np.abs(mix)) + 1e-6)
    if peak > 0.95:
        mix = mix * (0.95 / peak)

    master_wav = AUDIO_DIR / "master_mix_v5.wav"
    subs_json = DATA_DIR / "subtitles_v5.json"
    tl_json = DATA_DIR / "timeline_v5.json"

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw_mix_v5.wav"
        pcm_i16 = (np.clip(mix, -0.999, 0.999) * 32767.0).astype(np.int16)
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        _two_pass_loudnorm(raw_wav, master_wav)

    speech_ratio = float(np.mean(vo_env > 0.5))
    timeline = {
        "version": 5,
        "fps": FPS,
        "total_frames": total_frames,
        "total_duration_s": total_s,
        "unique_render_frames": total_frames,
        "engine_used": "gemini_single_narrator_charon_continuous",
        "speech_coverage_ratio": round(speech_ratio, 3),
        "shots": shots_out,
    }
    tl_json.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    subs_json.write_text(json.dumps(subtitles, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "timeline": str(tl_json),
        "master_wav": str(master_wav),
        "subtitles": str(subs_json),
        "total_frames": total_frames,
        "total_duration_s": total_s,
        "speech_coverage_pct": round(speech_ratio * 100.0, 1),
        "parts_s": {"P1": round(d1, 2), "P2": round(d2, 2), "P3a": round(d3a, 2), "P3b": round(d3b, 2)},
    }


if __name__ == "__main__":
    print(build_v5_storytelling_audio())
