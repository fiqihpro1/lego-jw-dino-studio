"""V4 LEGO Jurassic Park Single-Narrator Audio Pipeline (100% uniform Charon Gemini TTS + Raptor Blue lines + SFX)."""
from __future__ import annotations

import json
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
from src.audio_vo import _read_wav_duration, _synth_gemini
from src.config import AUDIO_DIR, DATA_DIR, FPS, VO_DIR, VO_DIR_V2

VO_DIR_V4 = AUDIO_DIR / "vo_v4"


def _synth_raptor_chirp() -> np.ndarray:
    """Playful cheeky Velociraptor Blue chirp/bark SFX (classic Jurassic Park raptor call, kid-friendly!)."""
    dur = int(0.46 * SR)
    t = np.arange(dur, dtype=np.float32) / SR
    # Double cheeky rising-falling bird-raptor bark
    f = 420.0 + 360.0 * np.exp(-((t - 0.10) / 0.055) ** 2) + 460.0 * np.exp(-((t - 0.28) / 0.065) ** 2)
    phase = 2.0 * np.pi * np.cumsum(f) / SR
    sig = (0.65 * np.sin(phase) + 0.30 * np.sin(2.0 * phase) + 0.12 * np.sin(3.0 * phase))
    # Subtle reptilian trill modulation
    trill = 0.78 + 0.22 * np.sin(2.0 * np.pi * 38.0 * t)
    env = (
        np.exp(-((t - 0.10) / 0.065) ** 2) * 0.85
        + np.exp(-((t - 0.28) / 0.085) ** 2) * 1.0
    )
    out = np.tanh(1.5 * sig * trill * env)
    return (out / (np.max(np.abs(out)) + 1e-6) * 0.85).astype(np.float32)


def _ensure_raptor_vo_lines() -> tuple[Path, Path]:
    """Generate the 2 Raptor Blue lines in the EXACT same Charon storyteller voice via Gemini 2.5 Flash TTS."""
    VO_DIR_V4.mkdir(parents=True, exist_ok=True)
    p3 = VO_DIR_V4 / "A03_raptor.wav"
    p4 = VO_DIR_V4 / "A04_raptor.wav"
    specs = [
        (
            p3,
            "Eh... malah dicolong Raptor Blue!",
            "Speak as a warm, cheerful, comedic Indonesian cartoon storyteller in a playful surprised tone (keep it crisp and under 2.8 seconds).",
        ),
        (
            p4,
            "Blue langsung rakit skateboard!",
            "Speak as a warm, energetic, comedic Indonesian cartoon storyteller in an excited funny tone (keep it crisp and under 2.0 seconds).",
        ),
    ]
    for wav_p, txt, emo in specs:
        if not (wav_p.exists() and wav_p.stat().st_size > 10_000):
            dur = _synth_gemini("narrator", txt, emo, wav_p)
            print(f"[V4 VO] Generated {wav_p.name} ({dur:.2f}s): {txt}", flush=True)
        else:
            print(f"[V4 VO] Reused {wav_p.name} ({_read_wav_duration(wav_p):.2f}s)", flush=True)
    return p3, p4


def build_v4_jurassic_audio() -> dict:
    """Build timeline_v4.json (31.50s = 756f @ 24fps), 100% single-narrator Charon WAV & subtitles_v4.json."""
    a03_wav, a04_wav = _ensure_raptor_vo_lines()

    v4_acts = [
        {
            "act_id": "A01",
            "start_s": 0.0,
            "end_s": 5.0,
            "vo_src": VO_DIR_V2 / "V01.wav",
            "vo_offset_s": 0.15,
            "subtitle": "PREDATOR PALING DITAKUTI... SI T-REX!",
            "highlight": ["SI T-REX!"],
        },
        {
            "act_id": "A02",
            "start_s": 5.0,
            "end_s": 11.2,
            "vo_src": VO_DIR_V2 / "V02.wav",
            "vo_offset_s": 0.10,
            "subtitle": "TARGETNYA SATU APEL MERAH, TAPI...",
            "highlight": ["APEL MERAH,"],
        },
        {
            "act_id": "A03",
            "start_s": 11.2,
            "end_s": 14.8,
            "vo_src": a03_wav,
            "vo_offset_s": 0.15,
            "subtitle": "EH... MALAH DICOLONG RAPTOR BLUE!",
            "highlight": ["RAPTOR BLUE!"],
        },
        {
            "act_id": "A04",
            "start_s": 14.8,
            "end_s": 19.0,
            "vo_src": a04_wav,
            "vo_offset_s": 0.10,
            "subtitle": "BLUE LANGSUNG RAKIT SKATEBOARD!",
            "highlight": ["RAKIT SKATEBOARD!"],
        },
        {
            "act_id": "A05",
            "start_s": 19.0,
            "end_s": 26.5,
            "vo_src": VO_DIR / "S05.wav",
            "vo_offset_s": 0.10,
            "subtitle": "GAWAT! METEOR PUNAH—",
            "highlight": ["METEOR"],
        },
        {
            "act_id": "A06",
            "start_s": 26.5,
            "end_s": 31.5,
            "vo_src": VO_DIR / "S08.wav",
            "vo_offset_s": 0.15,
            "subtitle": "LAH... ITU BUKAN BUKIT?!",
            "highlight": ["BUKAN BUKIT?!"],
        },
    ]

    v4_sfx_captions = [
        {"shot_id": "G01", "speaker": "narrator", "start_s": 9.60, "end_s": 11.12, "text": "TANGANNYA CUMA 2 STUD?!", "highlight_words": ["2 STUD?!"], "y_norm": 0.70},
        {"shot_id": "G02", "speaker": "narrator", "start_s": 17.02, "end_s": 18.92, "text": "WOI! KEJAR SI BLUE!!", "highlight_words": ["SI BLUE!!"], "y_norm": 0.70},
        {"shot_id": "G03", "speaker": "narrator", "start_s": 22.45, "end_s": 24.35, "text": "EH... TERNYATA PAKET COD!", "highlight_words": ["PAKET COD!"], "y_norm": 0.70},
        {"shot_id": "G04", "speaker": "narrator", "start_s": 24.45, "end_s": 26.38, "text": "SUIT-UP TANGAN CAPIT!", "highlight_words": ["TANGAN CAPIT!"], "y_norm": 0.70},
        {"shot_id": "G05", "speaker": "narrator", "start_s": 28.25, "end_s": 29.55, "text": "HAAA... HAAA...", "highlight_words": ["HAAA..."], "y_norm": 0.70},
        {"shot_id": "G06", "speaker": "narrator", "start_s": 29.62, "end_s": 31.42, "text": "HAAACHIIIM!!", "highlight_words": ["HAAACHIIIM!!"], "y_norm": 0.70},
    ]

    total_s = 31.5
    total_frames = int(round(total_s * FPS))  # 756 frames exact
    n_samples = int(round(total_frames * SR / float(FPS)))

    vo_bus = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float32)
    vo_env = np.zeros(n_samples, dtype=np.float32)
    subtitles = []
    acts_out = []

    for act in v4_acts:
        vo_pcm = _read_mono_48k(act["vo_src"])
        t0 = float(act["start_s"]) + float(act["vo_offset_s"])
        max_len_s = float(act["end_s"]) - t0 - 0.10
        if len(vo_pcm) / float(SR) > max_len_s:
            vo_pcm = vo_pcm[: int(max_len_s * SR)]
        t1 = t0 + len(vo_pcm) / float(SR)
        _add(vo_bus, vo_pcm, t0, gain=1.0, pan=0.0)

        i0 = max(0, int((t0 - 0.05) * SR))
        i1 = min(n_samples, int((t1 + 0.08) * SR))
        vo_env[i0:i1] = 1.0

        # Ensure act subtitle ends strictly before any slapstick caption
        sub_end = round(min(float(act["end_s"]) - 0.05, t1 + 0.06), 3)
        if act["act_id"] == "A04":
            sub_end = min(sub_end, 16.95)
        subtitles.append({
            "shot_id": act["act_id"],
            "speaker": "narrator",
            "start_s": round(max(float(act["start_s"]), t0 - 0.05), 3),
            "end_s": sub_end,
            "text": act["subtitle"],
            "highlight_words": act["highlight"],
            "y_norm": 0.70,
        })
        acts_out.append({
            "shot_id": act["act_id"],
            "speaker": "narrator",
            "camera_mode": "smooth",
            "start_frame": int(round(act["start_s"] * FPS)),
            "end_frame": int(round(act["end_s"] * FPS)),
            "start_s": act["start_s"],
            "end_s": act["end_s"],
            "duration_s": round(act["end_s"] - act["start_s"], 4),
            "vo_path": str(act["vo_src"]),
            "render_frames": list(range(int(round(act["start_s"] * FPS)), int(round(act["end_s"] * FPS)))),
        })

    for cap in v4_sfx_captions:
        subtitles.append(cap)
    subtitles.sort(key=lambda x: x["start_s"])

    for idx in range(len(subtitles) - 1):
        assert subtitles[idx]["end_s"] <= subtitles[idx + 1]["start_s"], (
            f"Subtitle overlap: {subtitles[idx]['shot_id']} ({subtitles[idx]['end_s']}) "
            f"> {subtitles[idx+1]['shot_id']} ({subtitles[idx+1]['start_s']})"
        )

    win = int(0.09 * SR)
    smooth_mask = np.convolve(vo_env, np.ones(win, dtype=np.float32) / win, mode="same")
    duck_gain = (1.0 - 0.56 * np.clip(smooth_mask, 0.0, 1.0))[:, None]

    # 25-cut Jurassic Park Comedy SFX!
    _add(sfx_bus, _synth_whoosh(0.35, False), 0.12, gain=0.44, pan=0.0)
    _add(sfx_bus, _synth_roar(0.88, 0.94), 1.85, gain=0.64, pan=0.0)
    _add(sfx_bus, _synth_whoosh(0.24, True), 3.45, gain=0.52, pan=-0.2)
    _add(sfx_bus, synth_stud_scatter(24, 0.95, seed=12), 3.55, gain=0.50, pan=-0.25)

    _add(sfx_bus, _synth_stomp(1), 5.25, gain=0.72, pan=-0.2)
    _add(sfx_bus, _synth_stomp(2), 5.85, gain=0.72, pan=0.0)
    _add(sfx_bus, _synth_stomp(3), 6.45, gain=0.72, pan=0.15)
    _add(sfx_bus, _synth_record_scratch(), 8.35, gain=0.76, pan=0.0)
    _add(sfx_bus, _synth_slide_whistle_fail(), 8.75, gain=0.56, pan=0.0)
    _add(sfx_bus, _synth_boing(), 9.75, gain=0.62, pan=-0.1)
    _add(sfx_bus, _synth_boing(), 10.25, gain=0.60, pan=0.1)
    _add(sfx_bus, _synth_boing(), 10.75, gain=0.56, pan=-0.1)

    _add(sfx_bus, _synth_roar(0.45, 1.06), 11.30, gain=0.54, pan=-0.15)
    _add(sfx_bus, _synth_tooth_ting(), 12.35, gain=0.84, pan=0.1)
    _add(sfx_bus, _synth_whoosh(0.20, True), 13.45, gain=0.48, pan=0.2)
    _add(sfx_bus, _synth_raptor_chirp(), 13.65, gain=0.80, pan=0.25)

    _add(sfx_bus, synth_snap_build(16, 0.72, seed=41), 14.95, gain=0.90, pan=0.2)
    _add(sfx_bus, _synth_hero_ding(), 16.15, gain=0.52, pan=0.25)
    _add(sfx_bus, _synth_boing(), 17.25, gain=0.56, pan=0.15)
    _add(sfx_bus, _synth_pop(), 18.10, gain=0.86, pan=-0.2)
    _add(sfx_bus, synth_stud_scatter(20, 0.85, seed=45), 18.25, gain=0.48, pan=-0.15)

    _add(sfx_bus, _synth_thunder_crack(), 19.05, gain=0.66, pan=0.0)
    _add(sfx_bus, _synth_meteor_whistle(2.25), 19.20, gain=0.66, pan=0.15)
    _add(sfx_bus, _synth_impact_boom(), 21.55, gain=0.88, pan=0.05)
    _add(sfx_bus, synth_stud_scatter(50, 1.10, seed=61), 21.65, gain=0.76, pan=0.0)
    _add(sfx_bus, synth_snap_build(10, 0.45, seed=67), 22.65, gain=0.76, pan=0.15)
    _add(sfx_bus, _synth_bike_bell(), 23.75, gain=0.74, pan=0.2)
    _add(sfx_bus, _synth_mecha_lock(), 24.75, gain=0.90, pan=0.0)
    _add(sfx_bus, synth_lego_click(0.05, seed=79, pitch_mult=0.90), 25.85, gain=0.74, pan=0.0)

    _add(sfx_bus, _synth_rumble_vine_boom(2.0), 26.60, gain=0.84, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(28, 1.0, seed=86), 27.05, gain=0.48, pan=-0.2)
    _add(sfx_bus, _synth_whoosh(0.45, True), 28.25, gain=0.48, pan=0.2)
    _add(sfx_bus, _synth_giant_sneeze(), 29.62, gain=0.94, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(58, 1.15, seed=96), 29.90, gain=0.80, pan=0.0)

    bgm_bus = _synth_v3_warm_bgm(total_frames) * duck_gain
    mix = vo_bus * 0.94 + sfx_bus * 0.72 + bgm_bus * 0.56
    peak = float(np.max(np.abs(mix)) + 1e-6)
    if peak > 0.95:
        mix = mix * (0.95 / peak)

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    master_wav = AUDIO_DIR / "master_mix_v4.wav"
    subs_json = DATA_DIR / "subtitles_v4.json"
    tl_json = DATA_DIR / "timeline_v4.json"

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw_mix_v4.wav"
        pcm_i16 = (np.clip(mix, -0.999, 0.999) * 32767.0).astype(np.int16)
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        _two_pass_loudnorm(raw_wav, master_wav)

    timeline = {
        "version": 4,
        "fps": FPS,
        "total_frames": total_frames,
        "total_duration_s": total_s,
        "unique_render_frames": total_frames,
        "engine_used": "gemini_single_narrator_charon",
        "shots": acts_out,
    }
    tl_json.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    subs_json.write_text(json.dumps(subtitles, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"timeline": str(tl_json), "master_wav": str(master_wav), "subtitles": str(subs_json), "total_frames": total_frames}


if __name__ == "__main__":
    print(build_v4_jurassic_audio())
