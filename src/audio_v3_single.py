"""V3 Single-Narrator Storyteller Audio Pipeline (100% uniform Charon Gemini TTS + 25-Cut Synced SFX + Warm BGM)."""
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
    _synth_chicken_squawk,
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
from src.config import AUDIO_DIR, DATA_DIR, FPS, VO_DIR, VO_DIR_V2

# 6 Continuous Acts narrated by ONE single storyteller voice (Charon, ZERO voice clipping!)
# Total: 31.50s = 756 frames @ 24fps, tightly synced to 25 dynamic camera cuts!
V3_ACTS = [
    {
        "act_id": "A01",
        "start_s": 0.0,
        "end_s": 5.0,
        "vo_src": VO_DIR_V2 / "V01.wav",  # 4.672s -> 0.15..4.822s (0% clipped)
        "vo_offset_s": 0.15,
        "subtitle": "PREDATOR PALING DITAKUTI... SI T-REX!",
        "highlight": ["SI T-REX!"],
    },
    {
        "act_id": "A02",
        "start_s": 5.0,
        "end_s": 11.2,
        "vo_src": VO_DIR_V2 / "V02.wav",  # 4.373s -> 5.10..9.473s (0% clipped)
        "vo_offset_s": 0.10,
        "subtitle": "TARGETNYA SATU APEL MERAH, TAPI...",
        "highlight": ["APEL MERAH,"],
    },
    {
        "act_id": "A03",
        "start_s": 11.2,
        "end_s": 14.8,
        "vo_src": VO_DIR_V2 / "V04.wav",  # 3.188s -> 11.35..14.538s (0% clipped)
        "vo_offset_s": 0.15,
        "subtitle": "EH... MALAH DICOLONG AYAM GEPREK!",
        "highlight": ["AYAM GEPREK!"],
    },
    {
        "act_id": "A04",
        "start_s": 14.8,
        "end_s": 19.0,
        "vo_src": VO_DIR_V2 / "V05.wav",  # 1.947s -> 14.90..16.847s (0% clipped)
        "vo_offset_s": 0.10,
        "subtitle": "AYAMNYA LANGSUNG RAKIT SKATEBOARD!",
        "highlight": ["RAKIT SKATEBOARD!"],
    },
    {
        "act_id": "A05",
        "start_s": 19.0,
        "end_s": 26.5,
        "vo_src": VO_DIR / "S05.wav",  # 2.384s -> 19.10..21.484s (0% clipped)
        "vo_offset_s": 0.10,
        "subtitle": "GAWAT! METEOR PUNAH—",
        "highlight": ["METEOR"],
    },
    {
        "act_id": "A06",
        "start_s": 26.5,
        "end_s": 31.5,
        "vo_src": VO_DIR / "S08.wav",  # 1.451s -> 26.65..28.101s (0% clipped)
        "vo_offset_s": 0.15,
        "subtitle": "LAH... ITU BUKAN BUKIT?!",
        "highlight": ["BUKAN BUKIT?!"],
    },
]

# Non-overlapping visual-comic captions during pure-slapstick SFX beats (ZERO extra voices!)
V3_SFX_CAPTIONS = [
    {"shot_id": "G01", "speaker": "narrator", "start_s": 9.60, "end_s": 11.12, "text": "TANGANNYA CUMA 2 STUD?!", "highlight_words": ["2 STUD?!"], "y_norm": 0.70},
    {"shot_id": "G02", "speaker": "narrator", "start_s": 17.02, "end_s": 18.92, "text": "WOI! KEJAR AYAMNYA!!", "highlight_words": ["KEJAR AYAMNYA!!"], "y_norm": 0.70},
    {"shot_id": "G03", "speaker": "narrator", "start_s": 22.45, "end_s": 24.35, "text": "EH... TERNYATA PAKET COD!", "highlight_words": ["PAKET COD!"], "y_norm": 0.70},
    {"shot_id": "G04", "speaker": "narrator", "start_s": 24.45, "end_s": 26.38, "text": "SUIT-UP TANGAN CAPIT!", "highlight_words": ["TANGAN CAPIT!"], "y_norm": 0.70},
    {"shot_id": "G05", "speaker": "narrator", "start_s": 28.25, "end_s": 29.55, "text": "HAAA... HAAA...", "highlight_words": ["HAAA..."], "y_norm": 0.70},
    {"shot_id": "G06", "speaker": "narrator", "start_s": 29.62, "end_s": 31.42, "text": "HAAACHIIIM!!", "highlight_words": ["HAAACHIIIM!!"], "y_norm": 0.70},
]


def _synth_v3_warm_bgm(total_frames: int) -> np.ndarray:
    """Cheerful, warm, kid-friendly marimba & ukulele-style LEGO adventure BGM (130 BPM)."""
    n = int(round(total_frames * SR / float(FPS)))
    total_s = n / float(SR)
    bgm = np.zeros((n, 2), dtype=np.float32)

    step_s = (60.0 / 130.0) * 0.5
    melody = [
        523.25, 0.0, 587.33, 659.25, 783.99, 0.0, 659.25, 587.33,
        523.25, 659.25, 783.99, 0.0, 880.00, 783.99, 659.25, 0.0,
    ]
    bass = [130.81, 0.0, 196.00, 0.0, 146.83, 0.0, 196.00, 164.81]

    num_steps = int(total_s / step_s) + 1
    for k in range(num_steps):
        t_pos = k * step_s
        # Comedic beat pauses right before big punchlines
        if (8.30 <= t_pos <= 8.85) or (21.45 <= t_pos <= 22.35) or (26.60 <= t_pos <= 29.55):
            continue
        if 19.00 <= t_pos < 21.45:
            # Gentle rhythmic suspense bass pulse during meteor descent
            dur = int(0.18 * SR)
            t = np.arange(dur, dtype=np.float32) / SR
            f = 82.41 if (k % 2 == 0) else 87.31
            pulse = np.tanh(1.5 * np.sin(2 * np.pi * f * t)) * np.exp(-t * 8.5)
            _add(bgm, pulse, t_pos, gain=0.40, pan=0.0)
            continue

        mf = melody[k % len(melody)]
        if mf > 0.0:
            dur = int(0.22 * SR)
            t = np.arange(dur, dtype=np.float32) / SR
            marimba = (
                np.sin(2 * np.pi * mf * t) * np.exp(-t * 11.5)
                + 0.24 * np.sin(2 * np.pi * (mf * 2.0) * t) * np.exp(-t * 18.0)
                + 0.16 * np.sin(2 * np.pi * (mf * 3.98) * t) * np.exp(-t * 40.0)
            )
            _add(bgm, marimba, t_pos, gain=0.28, pan=-0.20 if (k % 2 == 0) else 0.20)

        bf = bass[k % len(bass)]
        if bf > 0.0:
            dur = int(0.25 * SR)
            t = np.arange(dur, dtype=np.float32) / SR
            pizz = (np.sin(2 * np.pi * bf * t) + 0.35 * np.sin(4 * np.pi * bf * t)) * np.exp(-t * 10.0)
            _add(bgm, pizz, t_pos, gain=0.32, pan=0.0)

        if k % 4 == 2:
            tick = synth_lego_click(0.024, seed=500 + k, pitch_mult=1.25)
            _add(bgm, tick, t_pos, gain=0.12, pan=0.16 if (k % 8 == 2) else -0.16)

    peak = float(np.max(np.abs(bgm)) + 1e-6)
    return (bgm / peak * 0.44).astype(np.float32)


def build_v3_single_narrator_audio() -> dict:
    """Build timeline_v3.json (31.50s = 756f @ 24fps), 100% single-narrator master_mix_v3.wav & subtitles_v3.json."""
    total_s = 31.5
    total_frames = int(round(total_s * FPS))  # 756 frames exact!
    n_samples = int(round(total_frames * SR / float(FPS)))

    vo_bus = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float32)
    vo_env = np.zeros(n_samples, dtype=np.float32)
    subtitles = []
    acts_out = []

    for act in V3_ACTS:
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

        subtitles.append({
            "shot_id": act["act_id"],
            "speaker": "narrator",
            "start_s": round(max(float(act["start_s"]), t0 - 0.05), 3),
            "end_s": round(min(float(act["end_s"]) - 0.05, t1 + 0.06), 3),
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

    for cap in V3_SFX_CAPTIONS:
        subtitles.append(cap)
    subtitles.sort(key=lambda x: x["start_s"])

    # Assert strictly non-overlapping subtitles!
    for idx in range(len(subtitles) - 1):
        assert subtitles[idx]["end_s"] <= subtitles[idx + 1]["start_s"], (
            f"Subtitle overlap: {subtitles[idx]['shot_id']} ({subtitles[idx]['end_s']}) "
            f"> {subtitles[idx+1]['shot_id']} ({subtitles[idx+1]['start_s']})"
        )

    # Smooth ducking under single narrator voice
    win = int(0.09 * SR)
    smooth_mask = np.convolve(vo_env, np.ones(win, dtype=np.float32) / win, mode="same")
    duck_gain = (1.0 - 0.56 * np.clip(smooth_mask, 0.0, 1.0))[:, None]

    # Rich, playful SFX synced tightly to ALL 25 camera cuts & slapstick beats!
    # A01 (0.0-5.0): Crane-down -> Hero Roar -> Whip-pan Leaves & Birds
    _add(sfx_bus, _synth_whoosh(0.35, False), 0.12, gain=0.44, pan=0.0)
    _add(sfx_bus, _synth_roar(0.85, 0.96), 1.85, gain=0.62, pan=0.0)
    _add(sfx_bus, _synth_whoosh(0.24, True), 3.45, gain=0.52, pan=-0.2)
    _add(sfx_bus, synth_stud_scatter(24, 0.95, seed=12), 3.55, gain=0.50, pan=-0.25)

    # A02 (5.0-11.2): 2-Joint Stomp -> Apple Dolly -> Crash-Zoom Tiny Arms -> Dutch Hops
    _add(sfx_bus, _synth_stomp(1), 5.25, gain=0.72, pan=-0.2)
    _add(sfx_bus, _synth_stomp(2), 5.85, gain=0.72, pan=0.0)
    _add(sfx_bus, _synth_stomp(3), 6.45, gain=0.72, pan=0.15)
    _add(sfx_bus, _synth_record_scratch(), 8.35, gain=0.76, pan=0.0)
    _add(sfx_bus, _synth_slide_whistle_fail(), 8.75, gain=0.56, pan=0.0)
    _add(sfx_bus, _synth_boing(), 9.75, gain=0.62, pan=-0.1)
    _add(sfx_bus, _synth_boing(), 10.25, gain=0.60, pan=0.1)
    _add(sfx_bus, _synth_boing(), 10.75, gain=0.56, pan=-0.1)

    # A03 (11.2-14.8): Roar -> Loose Tooth Bounce -> Worm's-Eye Smug Ayam
    _add(sfx_bus, _synth_roar(0.45, 1.06), 11.30, gain=0.54, pan=-0.15)
    _add(sfx_bus, _synth_tooth_ting(), 12.35, gain=0.84, pan=0.1)
    _add(sfx_bus, _synth_whoosh(0.20, True), 13.45, gain=0.48, pan=0.2)
    _add(sfx_bus, _synth_chicken_squawk(), 13.65, gain=0.76, pan=0.25)

    # A04 (14.8-19.0): Snap-Build Skateboard -> Cool Shades -> Kickflip Jump -> Eye Pop Chase
    _add(sfx_bus, synth_snap_build(16, 0.72, seed=41), 14.95, gain=0.90, pan=0.2)
    _add(sfx_bus, _synth_hero_ding(), 16.15, gain=0.52, pan=0.25)
    _add(sfx_bus, _synth_boing(), 17.25, gain=0.56, pan=0.15)
    _add(sfx_bus, _synth_pop(), 18.10, gain=0.86, pan=-0.2)
    _add(sfx_bus, synth_stud_scatter(20, 0.85, seed=45), 18.25, gain=0.48, pan=-0.15)

    # A05 (19.0-26.5): Meteor Sky -> Panic Cuts -> BOOM! -> Meteor Opens -> Noob COD -> Suit-Up -> Grip Apple!
    _add(sfx_bus, _synth_thunder_crack(), 19.05, gain=0.66, pan=0.0)
    _add(sfx_bus, _synth_meteor_whistle(2.25), 19.20, gain=0.66, pan=0.15)
    _add(sfx_bus, _synth_impact_boom(), 21.55, gain=0.88, pan=0.05)
    _add(sfx_bus, synth_stud_scatter(50, 1.10, seed=61), 21.65, gain=0.76, pan=0.0)
    _add(sfx_bus, synth_snap_build(10, 0.45, seed=67), 22.65, gain=0.76, pan=0.15)
    _add(sfx_bus, _synth_bike_bell(), 23.75, gain=0.74, pan=0.2)
    _add(sfx_bus, _synth_mecha_lock(), 24.75, gain=0.90, pan=0.0)
    _add(sfx_bus, synth_lego_click(0.05, seed=79, pitch_mult=0.90), 25.85, gain=0.74, pan=0.0)

    # A06 (26.5-31.5): BUKIT-SAURUS Rises -> Yawn & Inhale -> MEGA SNEEZE Slow-Mo Finale!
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
    master_wav = AUDIO_DIR / "master_mix_v3.wav"
    subs_json = DATA_DIR / "subtitles_v3.json"
    tl_json = DATA_DIR / "timeline_v3.json"

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw_mix_v3.wav"
        pcm_i16 = (np.clip(mix, -0.999, 0.999) * 32767.0).astype(np.int16)
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        _two_pass_loudnorm(raw_wav, master_wav)

    timeline = {
        "version": 3,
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
    print(build_v3_single_narrator_audio())
