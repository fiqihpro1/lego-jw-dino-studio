"""Procedural LEGO ABS SFX synthesizer, comedy BGM arranger, -14 LUFS master mixer & subtitle emitter."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, filtfilt

from src.config import AUDIO_DIR, DATA_DIR

SR = 48000


def _bp(sig: np.ndarray, lo: float, hi: float, order: int = 3) -> np.ndarray:
    nyq = SR * 0.5
    b, a = butter(order, [max(10.0, lo) / nyq, min(nyq - 50.0, hi) / nyq], btype="band")
    return filtfilt(b, a, sig).astype(np.float32)


def _lp(sig: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    nyq = SR * 0.5
    b, a = butter(order, min(nyq - 50.0, cutoff) / nyq, btype="low")
    return filtfilt(b, a, sig).astype(np.float32)


def _add(buf: np.ndarray, sig: np.ndarray, start_s: float, gain: float = 1.0, pan: float = 0.0) -> None:
    """Mix mono or stereo `sig` into stereo `buf` (shape [N, 2]) at `start_s`."""
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or len(sig) == 0:
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf) - i0)
    if n <= 0:
        return
    chunk = sig[:n]
    if chunk.ndim == 1:
        lg = gain * np.sqrt(0.5 * (1.0 - np.clip(pan, -1.0, 1.0)))
        rg = gain * np.sqrt(0.5 * (1.0 + np.clip(pan, -1.0, 1.0)))
        buf[i0 : i0 + n, 0] += chunk * lg
        buf[i0 : i0 + n, 1] += chunk * rg
    else:
        buf[i0 : i0 + n] += chunk * gain


def synth_lego_click(duration_s: float = 0.045, seed: int = 0, pitch_mult: float = 1.0) -> np.ndarray:
    """Crisp dual-band resonant ABS plastic brick snap click."""
    rng = np.random.default_rng(seed)
    n = max(128, int(duration_s * SR))
    t = np.arange(n, dtype=np.float32) / SR
    f1 = 2650.0 * pitch_mult * rng.uniform(0.92, 1.08)
    f2 = 5850.0 * pitch_mult * rng.uniform(0.92, 1.08)
    f3 = 1120.0 * pitch_mult * rng.uniform(0.90, 1.12)
    env_fast = np.exp(-t * 165.0)
    env_body = np.exp(-t * 72.0)
    click = (
        0.55 * np.sin(2 * np.pi * f1 * t) * env_fast
        + 0.35 * np.sin(2 * np.pi * f2 * t) * np.exp(-t * 240.0)
        + 0.30 * np.sin(2 * np.pi * f3 * t) * env_body
        + 0.45 * rng.normal(0.0, 1.0, n).astype(np.float32) * np.exp(-t * 480.0)
    )
    return (click / (np.max(np.abs(click)) + 1e-6)).astype(np.float32)


def synth_snap_build(count: int = 12, duration_s: float = 0.55, seed: int = 10) -> np.ndarray:
    """Rapid rising-pitch LEGO brick snap-assemble cascade."""
    n = int((duration_s + 0.08) * SR)
    out = np.zeros(n, dtype=np.float32)
    for i in range(count):
        t0 = int((i / max(1, count)) * duration_s * SR)
        c = synth_lego_click(0.04, seed=seed + i, pitch_mult=0.82 + 0.48 * (i / max(1, count)))
        m = min(len(c), n - t0)
        if m > 0:
            out[t0 : t0 + m] += c[:m] * (0.75 + 0.25 * (i % 2))
    return out / (np.max(np.abs(out)) + 1e-6)


def synth_stud_scatter(count: int = 40, duration_s: float = 1.1, seed: int = 7) -> np.ndarray:
    """Tumbling shower of tiny plastic LEGO studs bouncing on baseplates."""
    rng = np.random.default_rng(seed)
    n = int((duration_s + 0.12) * SR)
    out = np.zeros(n, dtype=np.float32)
    for i in range(count):
        onset = float(rng.beta(1.2, 2.3) * duration_s)
        c = synth_lego_click(0.032, seed=seed + i * 3, pitch_mult=rng.uniform(1.05, 1.65))
        amp = float(rng.uniform(0.28, 0.95))
        t0 = int(onset * SR)
        m = min(len(c), n - t0)
        if m > 0:
            out[t0 : t0 + m] += c[:m] * amp
    return out / (np.max(np.abs(out)) + 1e-6)


def _synth_stomp(seed: int = 1) -> np.ndarray:
    n = int(0.24 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    freq = 92.0 * np.exp(-t * 14.0) + 36.0
    phase = 2 * np.pi * np.cumsum(freq) / SR
    thud = np.sin(phase) * np.exp(-t * 15.0)
    clack = synth_lego_click(0.05, seed=seed, pitch_mult=0.65)
    out = thud.copy()
    out[: len(clack)] += 0.45 * clack
    return (out / (np.max(np.abs(out)) + 1e-6)).astype(np.float32)


def _synth_roar(duration_s: float = 0.85, pitch: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(22)
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    env = np.sin(np.pi * (t / duration_s)) ** 0.6
    f0 = (135.0 + 75.0 * np.sin(np.pi * t / duration_s) + 18.0 * np.sin(2 * np.pi * 26.0 * t)) * pitch
    phase = 2 * np.pi * np.cumsum(f0) / SR
    buzz = np.tanh(2.8 * (np.sin(phase) + 0.55 * np.sin(2 * phase) + 0.35 * np.sin(3 * phase)))
    grit = _bp(rng.normal(0.0, 1.0, n).astype(np.float32), 250.0, 1800.0)
    sig = (0.72 * buzz + 0.38 * grit) * env
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_record_scratch() -> np.ndarray:
    n = int(0.32 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rng = np.random.default_rng(33)
    f = 420.0 + 1600.0 * np.exp(-((t - 0.09) / 0.05) ** 2) - 240.0 * (t / 0.32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sig = (np.tanh(2.0 * np.sin(ph)) + 0.35 * _bp(rng.normal(0, 1, n).astype(np.float32), 900, 5200))
    sig *= np.exp(-t * 6.5) * np.minimum(1.0, t * 80.0)
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_boing() -> np.ndarray:
    n = int(0.38 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = 220.0 + 190.0 * np.exp(-t * 5.0) * np.sin(2 * np.pi * 11.0 * t) + 120.0 * (1.0 - np.exp(-t * 14.0))
    ph = 2 * np.pi * np.cumsum(f) / SR
    sig = (np.sin(ph) + 0.35 * np.sin(2 * ph)) * np.exp(-t * 5.5)
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_tooth_ting() -> np.ndarray:
    n = int(0.36 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    sig = (
        0.7 * np.sin(2 * np.pi * 2380.0 * t) * np.exp(-t * 11.0)
        + 0.4 * np.sin(2 * np.pi * 4760.0 * t) * np.exp(-t * 16.0)
    )
    click = synth_lego_click(0.03, seed=55, pitch_mult=1.5)
    sig[: len(click)] += 0.45 * click
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_chicken_squawk() -> np.ndarray:
    n = int(0.42 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # Two comedic squawk syllables: "ba-KAWK!"
    env = (
        np.exp(-((t - 0.08) / 0.045) ** 2) * 0.75
        + np.exp(-((t - 0.25) / 0.085) ** 2) * 1.0
    )
    f = 620.0 + 480.0 * np.exp(-((t - 0.23) / 0.06) ** 2) + 60.0 * np.sin(2 * np.pi * 38.0 * t)
    ph = 2 * np.pi * np.cumsum(f) / SR
    raw = np.tanh(3.0 * np.sin(ph) + 1.2 * np.sin(2.5 * ph)) * env
    sig = _bp(raw.astype(np.float32), 450.0, 3800.0)
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_pop() -> np.ndarray:
    n = int(0.11 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = 240.0 + 1100.0 * (t / 0.11) ** 1.4
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.11)
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_meteor_whistle(duration_s: float = 2.0) -> np.ndarray:
    rng = np.random.default_rng(77)
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    u = t / duration_s
    f = 1650.0 * (1.0 - 0.78 * (u ** 1.4))
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.25 + 0.75 * u)
    whoosh = _bp(rng.normal(0, 1, n).astype(np.float32), 300.0, 2400.0) * (u ** 1.5)
    sig = (0.55 * whistle + 0.55 * whoosh) * np.minimum(1.0, t * 8.0)
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_impact_boom() -> np.ndarray:
    rng = np.random.default_rng(88)
    n = int(0.95 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    f = 120.0 * np.exp(-t * 8.0) + 32.0
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.2)
    blast = _lp(rng.normal(0, 1, n).astype(np.float32), 1400.0) * np.exp(-t * 5.8)
    sig = 0.85 * sub + 0.65 * blast
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_bike_bell() -> np.ndarray:
    n = int(0.55 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    out = np.zeros(n, dtype=np.float32)
    for d in (0.0, 0.16):
        dt = np.maximum(0.0, t - d)
        mask = (t >= d).astype(np.float32)
        ring = (
            np.sin(2 * np.pi * 2950.0 * dt)
            + 0.65 * np.sin(2 * np.pi * 4480.0 * dt)
            + 0.35 * np.sin(2 * np.pi * 6220.0 * dt)
        ) * np.exp(-dt * 10.5) * mask
        out += ring
    return (out / (np.max(np.abs(out)) + 1e-6)).astype(np.float32)


def _synth_hero_ding() -> np.ndarray:
    notes = [523.25, 659.25, 783.99, 1046.5]
    n = int(0.75 * SR)
    out = np.zeros(n, dtype=np.float32)
    for idx, freq in enumerate(notes):
        t0 = int(idx * 0.08 * SR)
        m = n - t0
        t = np.arange(m, dtype=np.float32) / SR
        tone = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t)) * np.exp(-t * 6.5)
        out[t0:] += tone
    return (out / (np.max(np.abs(out)) + 1e-6)).astype(np.float32)


def _synth_rumble_vine_boom(duration_s: float = 2.1) -> np.ndarray:
    rng = np.random.default_rng(99)
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    rumble = _lp(rng.normal(0, 1, n).astype(np.float32), 140.0) * np.sin(np.pi * t / duration_s)
    # Vine boom drop at t = 0.28s
    vb = np.zeros(n, dtype=np.float32)
    i0 = int(0.28 * SR)
    tb = np.arange(n - i0, dtype=np.float32) / SR
    fb = 95.0 * np.exp(-tb * 9.0) + 34.0
    vb[i0:] = np.tanh(1.8 * np.sin(2 * np.pi * np.cumsum(fb) / SR)) * np.exp(-tb * 2.4)
    sig = 0.55 * rumble + 0.95 * vb
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_giant_sneeze() -> np.ndarray:
    rng = np.random.default_rng(111)
    n = int(0.88 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # Quick comic inhale ("haa...") then massive sneeze ("CHIIIM!!")
    inhale = _bp(rng.normal(0, 1, n).astype(np.float32), 600.0, 2600.0) * np.exp(-((t - 0.14) / 0.08) ** 2) * 0.45
    blast_t = np.maximum(0.0, t - 0.28)
    blast_mask = (t >= 0.28).astype(np.float32)
    burst_noise = _bp(rng.normal(0, 1, n).astype(np.float32), 280.0, 4800.0) * np.exp(-blast_t * 6.5) * blast_mask
    boom = np.sin(2 * np.pi * (85.0 * np.exp(-blast_t * 7.0) + 35.0) * blast_t) * np.exp(-blast_t * 5.0) * blast_mask
    sig = inhale + 0.95 * burst_noise + 0.75 * boom
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def synth_comedy_bgm(timeline: dict, sr: int = SR) -> np.ndarray:
    """Arrange quirky bouncy marimba + pizzicato comedy LEGO BGM with intentional gag drops."""
    n = int(round(int(timeline["total_frames"]) * sr / float(timeline["fps"])))
    total_s = n / float(sr)
    bgm = np.zeros((n, 2), dtype=np.float32)

    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}
    bpm = 128.0
    beat_s = 60.0 / bpm
    step_s = beat_s * 0.5  # eighth-note groove

    # Playful bouncy C-major / A-minor comedic xylophone/marimba motif
    melody_hz = [
        523.25, 0.0, 659.25, 587.33, 523.25, 783.99, 0.0, 659.25,
        587.33, 0.0, 698.46, 659.25, 587.33, 523.25, 493.88, 0.0,
    ]
    bass_hz = [130.81, 0.0, 196.00, 0.0, 146.83, 0.0, 196.00, 0.0]

    # Define dramatic/comedy silence windows
    s02_drop = (shots["S02"]["start_s"] + 1.0, shots["S02"]["start_s"] + 1.55)
    s05_span = (shots["S05"]["start_s"], shots["S05"]["end_s"])
    s06_drop = (shots["S06"]["start_s"], shots["S06"]["start_s"] + 0.85)
    s08_drop = (shots["S08"]["start_s"] + 0.25, shots["S08"]["end_s"])

    num_steps = int(total_s / step_s) + 1
    for k in range(num_steps):
        t_pos = k * step_s
        if s02_drop[0] <= t_pos <= s02_drop[1]:
            continue
        if s06_drop[0] <= t_pos <= s06_drop[1]:
            continue
        if s08_drop[0] <= t_pos <= s08_drop[1]:
            continue

        # In S05 meteor panic: tense low pulsing bass instead of happy melody!
        if s05_span[0] <= t_pos <= s05_span[1]:
            dur = int(0.18 * sr)
            t = np.arange(dur, dtype=np.float32) / sr
            f = 73.42 if (k % 2 == 0) else 77.78  # D2 -> Eb2 Jaws-like tension!
            pulse = np.tanh(1.7 * np.sin(2 * np.pi * f * t)) * np.exp(-t * 9.0)
            _add(bgm, pulse, t_pos, gain=0.45, pan=0.0)
            continue

        mf = melody_hz[k % len(melody_hz)]
        if mf > 0.0:
            dur = int(0.22 * sr)
            t = np.arange(dur, dtype=np.float32) / sr
            # Bright woody marimba hit
            marimba = (
                np.sin(2 * np.pi * mf * t) * np.exp(-t * 14.0)
                + 0.28 * np.sin(2 * np.pi * (mf * 3.98) * t) * np.exp(-t * 42.0)
            )
            pan = -0.22 if (k % 2 == 0) else 0.22
            _add(bgm, marimba, t_pos, gain=0.28, pan=pan)

        bf = bass_hz[k % len(bass_hz)]
        if bf > 0.0:
            dur = int(0.26 * sr)
            t = np.arange(dur, dtype=np.float32) / sr
            pizz = (np.sin(2 * np.pi * bf * t) + 0.4 * np.sin(4 * np.pi * bf * t)) * np.exp(-t * 11.0)
            _add(bgm, pizz, t_pos, gain=0.34, pan=0.0)

        # Crisp LEGO woodblock/plastic tick on off-beats
        if k % 2 == 1:
            tick = synth_lego_click(0.025, seed=300 + k, pitch_mult=1.25)
            _add(bgm, tick, t_pos, gain=0.10, pan=0.18 if (k % 4 == 1) else -0.18)

    peak = float(np.max(np.abs(bgm)) + 1e-6)
    return (bgm / peak * 0.45).astype(np.float32)


def _read_mono_48k(wav_path: Path) -> np.ndarray:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if nch > 1:
        pcm = pcm.reshape(-1, nch).mean(axis=1)
    assert sr == SR, f"Expected 48kHz VO, got {sr}"
    return pcm


def _two_pass_loudnorm(raw_wav: Path, out_wav: Path) -> None:
    """Two-pass FFmpeg EBU R128 loudnorm targeting -14.0 LUFS / <= -1.8 dBTP."""
    p1 = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(raw_wav),
            "-af", "loudnorm=I=-14.0:TP=-1.8:LRA=6.0:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if m:
        stats = json.loads(m.group(0))
        af = (
            f"loudnorm=I=-14.0:TP=-1.8:LRA=6.0:linear=true:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}"
        )
    else:
        af = "loudnorm=I=-14.0:TP=-1.8:LRA=6.0"

    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-i", str(raw_wav),
            "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )


def build_master_audio_and_subtitles(timeline_path: Path) -> dict:
    """Mix VO + procedural LEGO SFX + dynamic comedy BGM, master to -14 LUFS, and emit subtitles.json."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    fps = float(timeline["fps"])
    n_samples = int(round(total_frames * SR / fps))
    total_s = n_samples / float(SR)

    vo_bus = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float32)
    vo_env_mask = np.zeros(n_samples, dtype=np.float32)
    subtitles = []

    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    # 1. Place all 9 VO tracks & build ducking mask + subtitle entries
    for sh in timeline["shots"]:
        vo_pcm = _read_mono_48k(Path(sh["vo_path"]))
        t_start = float(sh["start_s"]) + float(sh["vo_offset_s"])
        t_end = min(float(sh["end_s"]) - 0.04, t_start + len(vo_pcm) / float(SR))
        gain = 1.05 if sh["speaker"] == "trex" else 0.98
        # Slight comic Doppler fade on S09 flying away shout!
        if sh["shot_id"] == "S09":
            fade = np.linspace(1.1, 0.45, len(vo_pcm), dtype=np.float32)
            vo_pcm = vo_pcm * fade
        _add(vo_bus, vo_pcm, t_start, gain=gain, pan=0.0)

        i0 = max(0, int((t_start - 0.08) * SR))
        i1 = min(n_samples, int((t_end + 0.12) * SR))
        vo_env_mask[i0:i1] = 1.0

        subtitles.append({
            "shot_id": sh["shot_id"],
            "speaker": sh["speaker"],
            "start_s": round(max(float(sh["start_s"]), t_start - 0.06), 3),
            "end_s": round(min(float(sh["end_s"]) - 0.02, max(t_end + 0.18, t_start + 1.15)), 3),
            "text": sh["subtitle"],
            "highlight_words": sh["highlight"],
            "y_norm": 0.70,
        })

    # Smooth ducking envelope (~100 ms ramp)
    win = int(0.10 * SR)
    smooth_mask = np.convolve(vo_env_mask, np.ones(win, dtype=np.float32) / win, mode="same")
    duck_gain = (1.0 - 0.56 * np.clip(smooth_mask, 0.0, 1.0))[:, None]  # ~ -7 dB under VO

    # 2. Choreographed LEGO & Comedy SFX aligned to all 9 shots!
    s1 = shots["S01"]["start_s"]
    _add(sfx_bus, _synth_roar(0.95, 0.92), s1 + 0.04, gain=0.68, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(22, 0.85, seed=11), s1 + 0.55, gain=0.52, pan=-0.25)

    s2 = shots["S02"]["start_s"]
    _add(sfx_bus, _synth_stomp(1), s2 + 0.12, gain=0.72, pan=-0.2)
    _add(sfx_bus, _synth_stomp(2), s2 + 0.55, gain=0.72, pan=0.0)
    _add(sfx_bus, _synth_record_scratch(), s2 + 1.05, gain=0.76, pan=0.0)
    _add(sfx_bus, _synth_boing(), s2 + 1.65, gain=0.58, pan=-0.1)
    _add(sfx_bus, _synth_boing(), s2 + 2.25, gain=0.55, pan=0.1)
    _add(sfx_bus, synth_lego_click(0.05, seed=21, pitch_mult=1.3), s2 + 2.45, gain=0.65, pan=0.0)

    s3 = shots["S03"]["start_s"]
    _add(sfx_bus, _synth_roar(0.52, 1.08), s3 + 0.18, gain=0.58, pan=-0.15)
    _add(sfx_bus, _synth_tooth_ting(), s3 + 0.68, gain=0.82, pan=0.1)
    _add(sfx_bus, _synth_chicken_squawk(), s3 + 1.55, gain=0.78, pan=0.25)
    _add(sfx_bus, synth_lego_click(0.04, seed=31, pitch_mult=1.2), s3 + 2.15, gain=0.60, pan=0.2)

    s4 = shots["S04"]["start_s"]
    _add(sfx_bus, synth_snap_build(14, 0.55, seed=40), s4 + 0.05, gain=0.88, pan=0.25)
    _add(sfx_bus, _synth_chicken_squawk(), s4 + 0.72, gain=0.65, pan=0.35)
    _add(sfx_bus, _synth_pop(), s4 + 1.15, gain=0.85, pan=-0.2)
    _add(sfx_bus, synth_stud_scatter(18, 0.9, seed=44), s4 + 1.25, gain=0.50, pan=-0.15)

    s5 = shots["S05"]["start_s"]
    _add(sfx_bus, _synth_meteor_whistle(min(2.6, shots["S05"]["duration_s"] - 0.1)), s5 + 0.15, gain=0.68, pan=0.15)

    s6 = shots["S06"]["start_s"]
    _add(sfx_bus, _synth_impact_boom(), s6 + 0.04, gain=0.95, pan=0.1)
    _add(sfx_bus, synth_stud_scatter(48, 1.15, seed=60), s6 + 0.10, gain=0.78, pan=0.0)
    _add(sfx_bus, synth_snap_build(8, 0.42, seed=66), s6 + 0.72, gain=0.76, pan=0.15)
    _add(sfx_bus, _synth_bike_bell(), s6 + 1.12, gain=0.68, pan=0.2)

    s7 = shots["S07"]["start_s"]
    _add(sfx_bus, synth_snap_build(16, 0.62, seed=70), s7 + 0.08, gain=0.90, pan=0.0)
    _add(sfx_bus, _synth_hero_ding(), s7 + 0.75, gain=0.65, pan=0.0)
    _add(sfx_bus, synth_lego_click(0.05, seed=79, pitch_mult=0.9), s7 + 1.85, gain=0.70, pan=0.0)

    s8 = shots["S08"]["start_s"]
    _add(sfx_bus, _synth_rumble_vine_boom(min(2.2, shots["S08"]["duration_s"])), s8 + 0.05, gain=0.88, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(25, 1.0, seed=85), s8 + 0.55, gain=0.48, pan=-0.2)

    s9 = shots["S09"]["start_s"]
    _add(sfx_bus, _synth_giant_sneeze(), s9 + 0.02, gain=0.96, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(55, 1.1, seed=95), s9 + 0.30, gain=0.80, pan=0.0)

    # 3. Synthesize comedy BGM & mix stems
    bgm_bus = synth_comedy_bgm(timeline, sr=SR) * duck_gain
    mix = vo_bus * 0.92 + sfx_bus * 0.68 + bgm_bus * 0.58
    peak = float(np.max(np.abs(mix)) + 1e-6)
    if peak > 0.95:
        mix = mix * (0.95 / peak)

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    master_wav = AUDIO_DIR / "master_mix.wav"
    subs_json = DATA_DIR / "subtitles.json"

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw_mix.wav"
        pcm_i16 = (np.clip(mix, -0.999, 0.999) * 32767.0).astype(np.int16)
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        _two_pass_loudnorm(raw_wav, master_wav)

    subs_json.write_text(json.dumps(subtitles, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"master_wav": str(master_wav), "subtitles_json": str(subs_json), "subtitles_count": len(subtitles)}


def _synth_whoosh(duration_s: float = 0.28, pitch_up: bool = True) -> np.ndarray:
    """Fast cinematic camera whip-pan / action whoosh."""
    rng = np.random.default_rng(141 if pitch_up else 142)
    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    u = t / duration_s
    env = np.sin(np.pi * u) ** 1.3
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    lo = _bp(noise, 180.0, 900.0) * (1.0 - 0.5 * u if pitch_up else 0.5 + 0.5 * u)
    hi = _bp(noise, 900.0, 3600.0) * (u if pitch_up else 1.0 - u)
    sig = (lo + hi) * env
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_thunder_crack() -> np.ndarray:
    """Dramatic LEGO Batman lightning bolt crack + rolling thunder."""
    rng = np.random.default_rng(155)
    n = int(1.15 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    raw = rng.normal(0.0, 1.0, n).astype(np.float32)
    crack = _bp(raw, 1200.0, 6500.0) * np.exp(-t * 28.0)
    roll = _lp(raw, 260.0) * np.exp(-t * 2.6) * (0.65 + 0.35 * np.sin(2 * np.pi * 8.0 * t))
    sig = 0.90 * crack + 0.85 * roll
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_slide_whistle_fail() -> np.ndarray:
    """Playful cartoon slide whistle dropping down on tiny-arm realization!"""
    n = int(0.45 * SR)
    t = np.arange(n, dtype=np.float32) / SR
    u = t / 0.45
    f = 980.0 * (1.0 - 0.62 * (u ** 1.3)) + 25.0 * np.sin(2 * np.pi * 18.0 * t)
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * u) ** 0.4
    return (sig / (np.max(np.abs(sig)) + 1e-6)).astype(np.float32)


def _synth_mecha_lock() -> np.ndarray:
    """Crisp LEGO Batman hydraulic suit-up lock + heroic power chime."""
    snap = synth_snap_build(18, 0.58, seed=177)
    ding = _synth_hero_ding()
    n = max(len(snap), len(ding) + int(0.35 * SR))
    out = np.zeros(n, dtype=np.float32)
    out[: len(snap)] += snap * 0.85
    t0 = int(0.32 * SR)
    out[t0 : t0 + len(ding)] += ding * 0.72
    return (out / (np.max(np.abs(out)) + 1e-6)).astype(np.float32)


def synth_v2_comedy_bgm(timeline: dict, sr: int = SR) -> np.ndarray:
    """Energetic LEGO Batman-meets-comedy adventure BGM (132 BPM) synced tightly to V01-V13 beats."""
    n = int(round(int(timeline["total_frames"]) * sr / float(timeline["fps"])))
    total_s = n / float(sr)
    bgm = np.zeros((n, 2), dtype=np.float32)
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    bpm = 132.0
    step_s = (60.0 / bpm) * 0.5
    melody_hz = [
        523.25, 0.0, 659.25, 783.99, 659.25, 587.33, 523.25, 0.0,
        587.33, 659.25, 783.99, 880.00, 783.99, 659.25, 523.25, 0.0,
    ]
    bass_hz = [130.81, 0.0, 196.00, 130.81, 146.83, 0.0, 196.00, 164.81]

    v03_drop = (shots["V03"]["start_s"], shots["V03"]["start_s"] + 0.55)
    v07_span = (shots["V07"]["start_s"], shots["V07"]["end_s"])
    v08_drop = (shots["V08"]["start_s"], shots["V08"]["start_s"] + 0.75)
    v11_drop = (shots["V11"]["start_s"] + 0.10, shots["V12"]["end_s"])

    num_steps = int(total_s / step_s) + 1
    for k in range(num_steps):
        t_pos = k * step_s
        if v03_drop[0] <= t_pos <= v03_drop[1] or v08_drop[0] <= t_pos <= v08_drop[1] or v11_drop[0] <= t_pos <= v11_drop[1]:
            continue
        if v07_span[0] <= t_pos <= v07_span[1]:
            dur = int(0.18 * sr)
            t = np.arange(dur, dtype=np.float32) / sr
            f = 73.42 if (k % 2 == 0) else 77.78
            pulse = np.tanh(2.0 * np.sin(2 * np.pi * f * t)) * np.exp(-t * 8.5)
            _add(bgm, pulse, t_pos, gain=0.48, pan=0.0)
            continue

        mf = melody_hz[k % len(melody_hz)]
        if mf > 0.0:
            dur = int(0.20 * sr)
            t = np.arange(dur, dtype=np.float32) / sr
            # Bright playful marimba + brassy pluck harmonic
            note = (
                np.sin(2 * np.pi * mf * t) * np.exp(-t * 12.5)
                + 0.30 * np.sin(2 * np.pi * (mf * 2.0) * t) * np.exp(-t * 20.0)
                + 0.22 * np.sin(2 * np.pi * (mf * 3.98) * t) * np.exp(-t * 42.0)
            )
            _add(bgm, note, t_pos, gain=0.28, pan=-0.24 if (k % 2 == 0) else 0.24)

        bf = bass_hz[k % len(bass_hz)]
        if bf > 0.0:
            dur = int(0.24 * sr)
            t = np.arange(dur, dtype=np.float32) / sr
            pizz = (np.sin(2 * np.pi * bf * t) + 0.45 * np.sin(4 * np.pi * bf * t)) * np.exp(-t * 10.5)
            _add(bgm, pizz, t_pos, gain=0.35, pan=0.0)

        # Snappy percussion groove
        if k % 4 == 2:
            tick = synth_lego_click(0.028, seed=400 + k, pitch_mult=1.35)
            _add(bgm, tick, t_pos, gain=0.14, pan=0.18 if (k % 8 == 2) else -0.18)

    peak = float(np.max(np.abs(bgm)) + 1e-6)
    return (bgm / peak * 0.46).astype(np.float32)


def build_v2_master_audio_and_subtitles(timeline_path: Path) -> dict:
    """Mix V2 13-beat connected Indonesian VO + cinematic LEGO Batman SFX + BGM -> -14 LUFS."""
    timeline = json.loads(timeline_path.read_text(encoding="utf-8"))
    total_frames = int(timeline["total_frames"])
    fps = float(timeline["fps"])
    n_samples = int(round(total_frames * SR / fps))

    vo_bus = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float32)
    vo_env_mask = np.zeros(n_samples, dtype=np.float32)
    subtitles = []
    shots = {sh["shot_id"]: sh for sh in timeline["shots"]}

    for sh in timeline["shots"]:
        vp = sh.get("vo_path", "")
        if vp and Path(vp).exists():
            vo_pcm = _read_mono_48k(Path(vp))
            t_start = float(sh["start_s"]) + float(sh["vo_offset_s"])
            t_end = min(float(sh["end_s"]) - 0.03, t_start + len(vo_pcm) / float(SR))
            gain = 1.06 if sh["speaker"] == "trex" else 0.98
            if sh["shot_id"] == "V13":
                vo_pcm = vo_pcm * np.linspace(1.12, 0.48, len(vo_pcm), dtype=np.float32)
            _add(vo_bus, vo_pcm, t_start, gain=gain, pan=0.0)
            i0 = max(0, int((t_start - 0.06) * SR))
            i1 = min(n_samples, int((t_end + 0.10) * SR))
            vo_env_mask[i0:i1] = 1.0
        else:
            t_start = float(sh["start_s"]) + 0.08
            t_end = float(sh["end_s"]) - 0.12

        subtitles.append({
            "shot_id": sh["shot_id"],
            "speaker": sh["speaker"],
            "start_s": round(max(float(sh["start_s"]), t_start - 0.05), 3),
            "end_s": round(min(float(sh["end_s"]) - 0.02, max(t_end + 0.12, t_start + 0.90)), 3),
            "text": sh["subtitle"],
            "highlight_words": sh["highlight"],
            "y_norm": 0.70,
        })

    win = int(0.09 * SR)
    smooth_mask = np.convolve(vo_env_mask, np.ones(win, dtype=np.float32) / win, mode="same")
    duck_gain = (1.0 - 0.56 * np.clip(smooth_mask, 0.0, 1.0))[:, None]

    # Rich, tightly choreographed SFX synced to every camera move & action beat!
    v1 = shots["V01"]["start_s"]
    _add(sfx_bus, _synth_roar(0.95, 0.92), v1 + 0.04, gain=0.70, pan=0.0)
    _add(sfx_bus, _synth_whoosh(0.26, True), v1 + shots["V01"]["duration_s"] * 0.55, gain=0.58, pan=-0.2)
    _add(sfx_bus, synth_stud_scatter(26, 0.9, seed=11), v1 + shots["V01"]["duration_s"] * 0.58, gain=0.55, pan=-0.25)

    v2 = shots["V02"]["start_s"]
    _add(sfx_bus, _synth_stomp(1), v2 + 0.15, gain=0.76, pan=-0.2)
    _add(sfx_bus, _synth_stomp(2), v2 + 0.65, gain=0.76, pan=0.0)
    _add(sfx_bus, _synth_stomp(3), v2 + 1.15, gain=0.76, pan=0.15)
    _add(sfx_bus, _synth_whoosh(0.22, False), v2 + shots["V02"]["duration_s"] - 0.25, gain=0.52, pan=0.0)

    v3 = shots["V03"]["start_s"]
    _add(sfx_bus, _synth_record_scratch(), v3 + 0.02, gain=0.80, pan=0.0)
    _add(sfx_bus, _synth_slide_whistle_fail(), v3 + 0.35, gain=0.55, pan=-0.1)
    _add(sfx_bus, _synth_boing(), v3 + 0.95, gain=0.60, pan=0.1)
    _add(sfx_bus, _synth_boing(), v3 + 1.45, gain=0.56, pan=-0.1)

    v4 = shots["V04"]["start_s"]
    _add(sfx_bus, _synth_roar(0.45, 1.08), v4 + 0.12, gain=0.58, pan=-0.2)
    _add(sfx_bus, _synth_tooth_ting(), v4 + 0.52, gain=0.85, pan=0.1)
    _add(sfx_bus, _synth_whoosh(0.20, True), v4 + 1.15, gain=0.50, pan=0.2)
    _add(sfx_bus, _synth_chicken_squawk(), v4 + 1.45, gain=0.80, pan=0.25)

    v5 = shots["V05"]["start_s"]
    _add(sfx_bus, synth_snap_build(16, 0.62, seed=40), v5 + 0.06, gain=0.92, pan=0.2)
    _add(sfx_bus, _synth_hero_ding(), v5 + 0.72, gain=0.50, pan=0.25)  # Cool sunglasses drop!
    _add(sfx_bus, _synth_whoosh(0.30, True), v5 + 1.15, gain=0.62, pan=0.0)

    v6 = shots["V06"]["start_s"]
    _add(sfx_bus, _synth_pop(), v6 + 0.06, gain=0.88, pan=-0.2)
    _add(sfx_bus, _synth_chicken_squawk(), v6 + 0.45, gain=0.66, pan=0.35)
    _add(sfx_bus, synth_stud_scatter(20, 0.85, seed=44), v6 + 0.55, gain=0.52, pan=-0.15)

    v7 = shots["V07"]["start_s"]
    _add(sfx_bus, _synth_thunder_crack(), v7 + 0.05, gain=0.88, pan=0.0)
    _add(sfx_bus, _synth_meteor_whistle(min(2.5, shots["V07"]["duration_s"] - 0.15)), v7 + 0.25, gain=0.72, pan=0.15)

    v8 = shots["V08"]["start_s"]
    _add(sfx_bus, _synth_impact_boom(), v8 + 0.02, gain=0.96, pan=0.05)
    _add(sfx_bus, synth_stud_scatter(52, 1.15, seed=60), v8 + 0.08, gain=0.80, pan=0.0)
    _add(sfx_bus, synth_snap_build(10, 0.42, seed=66), v8 + 0.85, gain=0.78, pan=0.15)

    v9 = shots["V09"]["start_s"]
    _add(sfx_bus, _synth_bike_bell(), v9 + 0.06, gain=0.74, pan=0.2)
    _add(sfx_bus, _synth_whoosh(0.24, True), v9 + 0.45, gain=0.42, pan=-0.1)

    v10 = shots["V10"]["start_s"]
    _add(sfx_bus, _synth_mecha_lock(), v10 + 0.04, gain=0.92, pan=0.0)
    _add(sfx_bus, synth_lego_click(0.05, seed=79, pitch_mult=0.88), v10 + 1.35, gain=0.74, pan=0.0)

    v11 = shots["V11"]["start_s"]
    _add(sfx_bus, _synth_rumble_vine_boom(min(2.3, shots["V11"]["duration_s"])), v11 + 0.04, gain=0.92, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(30, 1.0, seed=85), v11 + 0.55, gain=0.52, pan=-0.2)

    v12 = shots["V12"]["start_s"]
    _add(sfx_bus, _synth_whoosh(0.35, True), v12 + 0.25, gain=0.48, pan=0.2)  # Giant inhale zoom!

    v13 = shots["V13"]["start_s"]
    _add(sfx_bus, _synth_giant_sneeze(), v13 + 0.02, gain=0.98, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(60, 1.15, seed=95), v13 + 0.26, gain=0.84, pan=0.0)
    _add(sfx_bus, _synth_whoosh(0.40, False), v13 + 0.35, gain=0.68, pan=0.0)

    bgm_bus = synth_v2_comedy_bgm(timeline, sr=SR) * duck_gain
    mix = vo_bus * 0.94 + sfx_bus * 0.72 + bgm_bus * 0.56
    peak = float(np.max(np.abs(mix)) + 1e-6)
    if peak > 0.95:
        mix = mix * (0.95 / peak)

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    master_wav = AUDIO_DIR / "master_mix_v2.wav"
    subs_json = DATA_DIR / "subtitles_v2.json"

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw_mix_v2.wav"
        pcm_i16 = (np.clip(mix, -0.999, 0.999) * 32767.0).astype(np.int16)
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        _two_pass_loudnorm(raw_wav, master_wav)

    subs_json.write_text(json.dumps(subtitles, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"master_wav": str(master_wav), "subtitles_json": str(subs_json), "subtitles_count": len(subtitles)}


if __name__ == "__main__":
    res = build_master_audio_and_subtitles(DATA_DIR / "timeline.json")
    print(f"Master audio & subtitles ready: {res}")
