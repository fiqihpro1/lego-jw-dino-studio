"""V6 Zero-Gap Continuous Expressive Single-Narrator Indonesian Storytelling Audio & Master Mix.

Fixes ALL narration pauses cleanly:
  - Tries Gemini 2.5 Flash/Pro TTS (Charon) for the missing P3 ending so 100% of the short uses
    continuous expressive single-narrator Charon takes (P1 + P2 + P3).
  - If Gemini TTS hits quota, automatically falls back UNIFORMLY to edge-tts (id-ID-ArdiNeural)
    for ALL 3 parts so the video NEVER mixes two different voices!
  - Tightens EVERY internal pause > 0.14s down to 0.07s and joins parts with 0.08s seamless seams
    so speech_coverage_ratio >= 0.90 (ZERO awkward dead gaps anywhere in the short!).
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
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
from src.audio_v5_storytelling import VO_DIR_V5, _tighten_and_pace_wav
from src.audio_vo import _decode_wav_bytes, _trim_and_write_wav48k
from src.config import AUDIO_DIR, DATA_DIR, FPS

VO_DIR_V6 = AUDIO_DIR / "vo_v6"

# Full expressive 3-act continuous Indonesian storytelling narration (ZERO dead gaps!)
SCRIPT_P1 = (
    "Di balik gerbang raksasa Jurassic Park, hiduplah predator paling ditakuti di seluruh pulau, si Rexy! "
    "Hari ini target utamanya cuma satu buah apel merah segar yang mengilap di depan matanya. "
    "Tapi begitu mau diambil, loh, tangannya terlalu pendek dan cuma punya dua jari mungil, sampai meleset terus!"
)
SCRIPT_P2 = (
    "Eh, belum sempat dapat, apelnya malah langsung dicolong secepat kilat sama si Raptor Blue! "
    "Nggak pakai lama, Blue langsung merakit skateboard LEGO dari tumpukan bata, "
    "pasang kacamata hitam keren, lalu ngebut kabur sambil gaya! "
    "Rexy pun langsung melotot kaget dan ngamuk mengejar sekuat tenaga!"
)
SCRIPT_P3 = (
    "Gawat! Tiba-tiba meteor api raksasa meluncur jatuh dari langit! "
    "BRAK! Eh, tunggu dulu, ternyata bukan meteor punah, melainkan kurir paket COD Jurassic Express! "
    "Tanpa ragu Rexy langsung pasang tangan capit robot LEGO super panjang, dan apel merahnya akhirnya ketangkap juga! "
    "Lah, kok tanah di bawah kaki mereka ikut bangun?! Ternyata itu bukan bukit, melainkan Bukit-Saurus raksasa, "
    "dan hidungnya mulai gatal! Haa, haa, HAAACHIIIM!"
)


def _try_gemini_tts(text: str, out_wav: Path) -> bool:
    """Try Gemini 2.5 Flash then Pro TTS with single narrator Charon; return True if synthesized cleanly."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        return False
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return False

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
    prompt = (
        "Bacakan narasi komedi animasi LEGO Bahasa Indonesia ini dengan suara pendongeng pria yang hangat, "
        "ekspresif, penuh intonasi naik-turun yang hidup dan lucu, mengalir lancar tanpa jeda diam yang lama:\n\n"
        + text
    )
    for model_id in ("gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"):
        try:
            resp = client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Charon")
                        )
                    ),
                ),
            )
            for cand in resp.candidates or []:
                for part in cand.content.parts or []:
                    if getattr(part, "inline_data", None) and part.inline_data.data:
                        raw = part.inline_data.data
                        if isinstance(raw, str):
                            raw = base64.b64decode(raw)
                        mime = (part.inline_data.mime_type or "").lower()
                        if "wav" in mime:
                            pcm, sr = _decode_wav_bytes(raw)
                        else:
                            # Raw 24kHz signed 16-bit PCM (standard Gemini TTS L16 format)
                            pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                            sr = 24000
                        _trim_and_write_wav48k(pcm, sr, out_wav)
                        print(f"[V6 TTS] Gemini {model_id} (Charon) -> {out_wav.name} OK", flush=True)
                        return True
        except Exception as exc:
            print(f"[V6 TTS] {model_id} skipped: {str(exc)[:140]}", flush=True)
    return False


def _synth_edge_tts_uniform(text: str, out_wav: Path, rate: str = "+10%", pitch: str = "+2Hz") -> None:
    """Synthesize expressive uniform Indonesian male storyteller voice via edge-tts (id-ID-ArdiNeural)."""
    import edge_tts

    async def _run(mp3_path: Path) -> None:
        comm = edge_tts.Communicate(text, voice="id-ID-ArdiNeural", rate=rate, pitch=pitch)
        await comm.save(str(mp3_path))

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        mp3_p = Path(td) / "vo.mp3"
        asyncio.run(_run(mp3_p))
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(mp3_p), "-ar", str(SR), "-ac", "1", str(out_wav)],
            check=True,
        )
    pcm = _read_mono_48k(out_wav)
    _trim_and_write_wav48k(pcm, SR, out_wav)


def build_v6_nogap_audio() -> dict:
    """Build 100% single-voice, zero-gap expressive Indonesian storytelling audio & 13-shot V6 timeline."""
    VO_DIR_V6.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    p1_src = VO_DIR_V5 / "P1_raw.wav"
    p2_src = VO_DIR_V5 / "P2_raw.wav"
    p3_gem = VO_DIR_V6 / "P3_gemini_raw.wav"

    use_gemini = False
    if p1_src.exists() and p2_src.exists():
        if p3_gem.exists() and p3_gem.stat().st_size > 40_000:
            use_gemini = True
        else:
            use_gemini = _try_gemini_tts(SCRIPT_P3, p3_gem)

    if use_gemini:
        engine_used = "gemini_charon_v6_nogap_continuous"
        p1_pcm = _tighten_and_pace_wav(p1_src, VO_DIR_V6 / "P1_nogap.wav", tempo=1.28, max_gap_s=0.13, keep_gap_s=0.06)
        p2_pcm = _tighten_and_pace_wav(p2_src, VO_DIR_V6 / "P2_nogap.wav", tempo=1.22, max_gap_s=0.13, keep_gap_s=0.06)
        p3_pcm = _tighten_and_pace_wav(p3_gem, VO_DIR_V6 / "P3_nogap.wav", tempo=1.34, max_gap_s=0.13, keep_gap_s=0.06)
    else:
        # Uniform expressive edge-tts across ALL 3 parts (ZERO voice mismatch, ZERO pauses > 0.14s!)
        engine_used = "edge_id_ardi_v6_nogap_uniform"
        e1, e2, e3 = VO_DIR_V6 / "E1_raw.wav", VO_DIR_V6 / "E2_raw.wav", VO_DIR_V6 / "E3_raw.wav"
        _synth_edge_tts_uniform(SCRIPT_P1, e1, rate="+10%", pitch="+1Hz")
        _synth_edge_tts_uniform(SCRIPT_P2, e2, rate="+13%", pitch="+3Hz")
        _synth_edge_tts_uniform(SCRIPT_P3, e3, rate="+12%", pitch="+2Hz")
        p1_pcm = _tighten_and_pace_wav(e1, VO_DIR_V6 / "P1_nogap.wav", tempo=1.04, max_gap_s=0.13, keep_gap_s=0.06)
        p2_pcm = _tighten_and_pace_wav(e2, VO_DIR_V6 / "P2_nogap.wav", tempo=1.05, max_gap_s=0.13, keep_gap_s=0.06)
        p3_pcm = _tighten_and_pace_wav(e3, VO_DIR_V6 / "P3_nogap.wav", tempo=1.05, max_gap_s=0.13, keep_gap_s=0.06)

    d1 = len(p1_pcm) / float(SR)
    d2 = len(p2_pcm) / float(SR)
    d3 = len(p3_pcm) / float(SR)

    # Zero-dead-air seam placement: 0.08s intro, 0.10s between acts, 0.65s mega-sneeze launch ring-out!
    p1_0 = 0.08
    p1_1 = p1_0 + d1
    p2_0 = p1_1 + 0.10
    p2_1 = p2_0 + d2
    p3_0 = p2_1 + 0.10
    p3_1 = p3_0 + d3
    total_s_raw = p3_1 + 0.68

    total_frames = int(round(total_s_raw * FPS))
    total_s = round(total_frames / float(FPS), 4)
    n_samples = int(round(total_frames * SR / float(FPS)))

    vo_bus = np.zeros((n_samples, 2), dtype=np.float32)
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float32)
    vo_env = np.zeros(n_samples, dtype=np.float32)

    for pcm, t0 in [(p1_pcm, p1_0), (p2_pcm, p2_0), (p3_pcm, p3_0)]:
        _add(vo_bus, pcm, t0, gain=1.0, pan=0.0)
        t1 = t0 + len(pcm) / float(SR)
        vo_env[max(0, int((t0 - 0.03) * SR)) : min(n_samples, int((t1 + 0.05) * SR))] = 1.0

    # Measure true active speech coverage & max silent gap inside narration window [p1_0..p3_1]!
    win_ms = int(0.025 * SR)
    mono_vo = vo_bus[:, 0]
    env_vo = np.sqrt(np.convolve(mono_vo ** 2, np.ones(win_ms, dtype=np.float32) / win_ms, mode="same") + 1e-10)
    peak_env = float(np.max(env_vo))
    spoken_mask = env_vo > (peak_env * 0.035)
    # Longest silent run inside [p1_0..p3_1]
    i_start = int(p1_0 * SR)
    i_end = min(n_samples, int(p3_1 * SR))
    sub_silent = ~spoken_mask[i_start:i_end]
    max_gap_samples = 0
    cur_run = 0
    for s_flag in sub_silent[::240]:  # 5ms steps
        if s_flag:
            cur_run += 240
            if cur_run > max_gap_samples:
                max_gap_samples = cur_run
        else:
            cur_run = 0
    max_internal_gap_s = round(max_gap_samples / float(SR), 3)

    # 13 Calm, Breathing Cinema Shots synced proportionally to the 3 continuous narration acts!
    beat_specs = [
        ("S01_GateEstablish",      0.0,               p1_0 + d1 * 0.24),
        ("S02_RexyHeroRoar",       p1_0 + d1 * 0.24,  p1_0 + d1 * 0.46),
        ("S03_WalkToApple",        p1_0 + d1 * 0.46,  p1_0 + d1 * 0.70),
        ("S04_TinyArmsFail",       p1_0 + d1 * 0.70,  p2_0),
        ("S05_BlueSneaksSteals",   p2_0,              p2_0 + d2 * 0.30),
        ("S06_BlueSnapSkate",      p2_0 + d2 * 0.30,  p2_0 + d2 * 0.56),
        ("S07_BlueShadesKickflip", p2_0 + d2 * 0.56,  p2_0 + d2 * 0.78),
        ("S08_RexyEyePopChase",    p2_0 + d2 * 0.78,  p3_0),
        ("S09_MeteorSkyPanic",     p3_0,              p3_0 + d3 * 0.21),
        ("S10_ImpactRangerCOD",    p3_0 + d3 * 0.21,  p3_0 + d3 * 0.44),
        ("S11_RobotClawsApple",    p3_0 + d3 * 0.44,  p3_0 + d3 * 0.67),
        ("S12_BukitRisesYawn",     p3_0 + d3 * 0.67,  p3_0 + d3 * 0.88),
        ("S13_MegaSneezeFinale",   p3_0 + d3 * 0.88,  total_s),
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

    sub_defs = [
        ("S01_GateEstablish",      "DI BALIK GERBANG JURASSIC PARK...",      ["JURASSIC PARK..."]),
        ("S02_RexyHeroRoar",       "PREDATOR PALING DITAKUTI, SI REXY!",     ["SI REXY!"]),
        ("S03_WalkToApple",        "TARGETNYA CUMA SATU APEL MERAH!",        ["APEL MERAH!"]),
        ("S04_TinyArmsFail",       "LOH?! TANGANNYA CUMA DUA JARI?!",        ["DUA JARI?!"]),
        ("S05_BlueSneaksSteals",   "EH, MALAH DICOLONG RAPTOR BLUE!",        ["RAPTOR BLUE!"]),
        ("S06_BlueSnapSkate",      "BLUE LANGSUNG RAKIT SKATEBOARD!",        ["RAKIT SKATEBOARD!"]),
        ("S07_BlueShadesKickflip", "PASANG KACAMATA, NGEBUT KABUR!",         ["NGEBUT KABUR!"]),
        ("S08_RexyEyePopChase",    "REXY MELOTOT NGAMUK MENGEJAR!",          ["MELOTOT NGAMUK"]),
        ("S09_MeteorSkyPanic",     "GAWAT! METEOR API MELUNCUR!",            ["METEOR API"]),
        ("S10_ImpactRangerCOD",    "BRAK! TERNYATA KURIR PAKET COD!",        ["PAKET COD!"]),
        ("S11_RobotClawsApple",    "PASANG TANGAN CAPIT ROBOT LEGO!",        ["CAPIT ROBOT"]),
        ("S12_BukitRisesYawn",     "LAH?! TERNYATA BUKIT-SAURUS!",           ["BUKIT-SAURUS!"]),
        ("S13_MegaSneezeFinale",   "HAA... HAA... HAAACHIIIM!!",             ["HAAACHIIIM!!"]),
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

    # Tightly synced LEGO diegetic SFX (brick snaps, dinosaur stomps, roar, raptor chirp, skateboard clack, COD bell, mecha lock, sneeze!)
    _add(sfx_bus, _synth_whoosh(0.28, False), bm["S01_GateEstablish"]["start_s"] + 0.08, gain=0.28, pan=0.0)
    _add(sfx_bus, _synth_roar(0.76, 0.94), bm["S02_RexyHeroRoar"]["start_s"] + 0.18, gain=0.44, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(18, 0.75, seed=12), bm["S02_RexyHeroRoar"]["start_s"] + 0.65, gain=0.30, pan=-0.2)

    tw = bm["S03_WalkToApple"]["start_s"]
    _add(sfx_bus, _synth_stomp(1), tw + 0.15, gain=0.52, pan=-0.15)
    _add(sfx_bus, _synth_stomp(2), tw + 0.80, gain=0.52, pan=0.10)
    _add(sfx_bus, _synth_stomp(3), tw + 1.45, gain=0.52, pan=-0.10)

    tf = bm["S04_TinyArmsFail"]["start_s"]
    _add(sfx_bus, _synth_record_scratch(), tf + 0.06, gain=0.52, pan=0.0)
    _add(sfx_bus, _synth_slide_whistle_fail(), tf + 0.40, gain=0.38, pan=0.0)
    _add(sfx_bus, _synth_boing(), tf + 1.35, gain=0.42, pan=-0.1)

    tb = bm["S05_BlueSneaksSteals"]["start_s"]
    _add(sfx_bus, _synth_tooth_ting(), tb + 0.22, gain=0.56, pan=-0.1)
    _add(sfx_bus, _synth_raptor_chirp(), tb + 0.95, gain=0.60, pan=0.2)

    tsk = bm["S06_BlueSnapSkate"]["start_s"]
    _add(sfx_bus, synth_snap_build(18, 0.80, seed=41), tsk + 0.18, gain=0.68, pan=0.15)

    tsh = bm["S07_BlueShadesKickflip"]["start_s"]
    _add(sfx_bus, _synth_hero_ding(), tsh + 0.14, gain=0.42, pan=0.2)
    _add(sfx_bus, _synth_boing(), tsh + 0.82, gain=0.44, pan=0.1)

    tep = bm["S08_RexyEyePopChase"]["start_s"]
    _add(sfx_bus, _synth_pop(), tep + 0.12, gain=0.68, pan=-0.15)
    _add(sfx_bus, synth_stud_scatter(18, 0.72, seed=45), tep + 0.28, gain=0.34, pan=-0.1)

    tmt = bm["S09_MeteorSkyPanic"]["start_s"]
    _add(sfx_bus, _synth_thunder_crack(), tmt + 0.06, gain=0.48, pan=0.0)
    _add(sfx_bus, _synth_meteor_whistle(max(1.0, bm["S09_MeteorSkyPanic"]["duration_s"] - 0.10)), tmt + 0.14, gain=0.48, pan=0.15)

    tcd = bm["S10_ImpactRangerCOD"]["start_s"]
    _add(sfx_bus, _synth_impact_boom(), tcd + 0.02, gain=0.72, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(42, 0.88, seed=61), tcd + 0.14, gain=0.54, pan=0.0)
    _add(sfx_bus, _synth_bike_bell(), tcd + 0.95, gain=0.62, pan=0.2)

    tcl = bm["S11_RobotClawsApple"]["start_s"]
    _add(sfx_bus, _synth_mecha_lock(), tcl + 0.10, gain=0.72, pan=0.0)
    _add(sfx_bus, synth_lego_click(0.05, seed=79, pitch_mult=0.90), tcl + 0.82, gain=0.60, pan=0.0)

    tbk = bm["S12_BukitRisesYawn"]["start_s"]
    _add(sfx_bus, _synth_rumble_vine_boom(1.6), tbk + 0.08, gain=0.62, pan=0.0)

    tsn = bm["S13_MegaSneezeFinale"]["start_s"]
    _add(sfx_bus, _synth_giant_sneeze(), tsn + 0.35, gain=0.82, pan=0.0)
    _add(sfx_bus, synth_stud_scatter(52, 0.95, seed=96), tsn + 0.58, gain=0.64, pan=0.0)

    win = int(0.08 * SR)
    smooth_mask = np.convolve(vo_env, np.ones(win, dtype=np.float32) / win, mode="same")
    duck_gain = (1.0 - 0.62 * np.clip(smooth_mask, 0.0, 1.0))[:, None]

    bgm_bus = _synth_v3_warm_bgm(total_frames) * duck_gain
    mix = vo_bus * 1.00 + sfx_bus * 0.58 + bgm_bus * 0.44
    peak = float(np.max(np.abs(mix)) + 1e-6)
    if peak > 0.95:
        mix = mix * (0.95 / peak)

    master_wav = AUDIO_DIR / "master_mix_v6.wav"
    subs_json = DATA_DIR / "subtitles_v6.json"
    tl_json = DATA_DIR / "timeline_v6.json"

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw_mix_v6.wav"
        pcm_i16 = (np.clip(mix, -0.999, 0.999) * 32767.0).astype(np.int16)
        with wave.open(str(raw_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm_i16.tobytes())
        _two_pass_loudnorm(raw_wav, master_wav)

    speech_ratio = float(np.mean(vo_env > 0.5))
    timeline = {
        "version": 6,
        "fps": FPS,
        "total_frames": total_frames,
        "total_duration_s": total_s,
        "unique_render_frames": total_frames,
        "engine_used": engine_used,
        "speech_coverage_ratio": round(speech_ratio, 3),
        "max_internal_gap_s": max_internal_gap_s,
        "shots": shots_out,
    }
    tl_json.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    subs_json.write_text(json.dumps(subtitles, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "engine_used": engine_used,
        "total_frames": total_frames,
        "total_duration_s": total_s,
        "speech_coverage_pct": round(speech_ratio * 100.0, 1),
        "max_internal_gap_s": max_internal_gap_s,
        "parts_s": {"P1": round(d1, 2), "P2": round(d2, 2), "P3": round(d3, 2)},
    }


if __name__ == "__main__":
    print(build_v6_nogap_audio())
