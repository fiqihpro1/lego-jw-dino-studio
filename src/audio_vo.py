"""Indonesian expressive VO synthesis (Gemini 2.5 Flash TTS + uniform edge-tts fallback) & timeline lock."""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from src.config import DATA_DIR, FPS, SHOT_SCRIPTS, SHOT_SCRIPTS_V2, VO_DIR, VO_DIR_V2

GEMINI_TTS_MODEL = "gemini-2.5-flash-preview-tts"
GEMINI_VOICES = {
    "narrator": "Charon",
    "trex": "Puck",
    "noob": "Aoede",
}

EDGE_PROFILES = {
    "narrator": {"voice": "id-ID-ArdiNeural", "rate": "+4%", "pitch": "-4Hz"},
    "trex": {"voice": "id-ID-ArdiNeural", "rate": "+12%", "pitch": "+18Hz"},
    "noob": {"voice": "id-ID-GadisNeural", "rate": "+8%", "pitch": "+6Hz"},
}


def normalize_for_edge_tts(text: str) -> str:
    """Normalize elongated comic spellings & em-dashes so edge-tts speaks cleanly."""
    s = text.replace("—", ", ").replace("–", ", ").replace("...", ", ")
    # Collapse 3+ repeated ASCII letters (e.g. NASIBBBB -> NASIB, NAAASIB -> NASIB)
    s = re.sub(r"([A-Za-z])\1{2,}", r"\1", s)
    # Collapse multiple exclamation/question punctuation runs
    s = re.sub(r"!{2,}", "!", s)
    s = re.sub(r"\?{2,}", "?", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _trim_and_write_wav48k(pcm_f32: np.ndarray, src_sr: int, out_wav: Path) -> float:
    """Trim leading/trailing silence, normalize peak to -3 dBFS, resample to 48 kHz mono WAV."""
    if src_sr != 48000:
        from math import gcd
        g = gcd(48000, src_sr)
        pcm_f32 = resample_poly(pcm_f32, 48000 // g, src_sr // g).astype(np.float32)

    # Envelope-based trim (< -40 dBFS)
    win = 480  # 10 ms
    abs_sig = np.abs(pcm_f32)
    if len(abs_sig) > win:
        kernel = np.ones(win, dtype=np.float32) / win
        env = np.convolve(abs_sig, kernel, mode="same")
        active = np.where(env > 0.010)[0]
        if len(active) > 0:
            margin = int(0.045 * 48000)
            i0 = max(0, int(active[0]) - margin)
            i1 = min(len(pcm_f32), int(active[-1]) + margin)
            pcm_f32 = pcm_f32[i0:i1]

    peak = float(np.max(np.abs(pcm_f32)) + 1e-9)
    target_peak = 10.0 ** (-3.0 / 20.0)
    pcm_f32 = np.clip(pcm_f32 * (target_peak / peak), -0.99, 0.99)

    # Short 8 ms fade in/out to avoid clicks
    fade_n = min(384, len(pcm_f32) // 4)
    if fade_n > 1:
        ramp = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        pcm_f32[:fade_n] *= ramp
        pcm_f32[-fade_n:] *= ramp[::-1]

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    pcm_i16 = (pcm_f32 * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        wf.writeframes(pcm_i16.tobytes())

    return len(pcm_i16) / 48000.0


def _decode_wav_bytes(data: bytes) -> tuple[np.ndarray, int]:
    import io
    with wave.open(io.BytesIO(data), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if nch > 1:
        pcm = pcm.reshape(-1, nch).mean(axis=1)
    return pcm, sr


def _synth_gemini(speaker: str, text: str, emotion: str, out_wav: Path) -> float:
    import time
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not found in environment")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    voice_name = GEMINI_VOICES.get(speaker, "Charon")
    clean_fallback = normalize_for_edge_tts(text)

    last_err: Exception | None = None
    for attempt in range(3):
        spoken = text if attempt < 2 else clean_fallback
        model_id = GEMINI_TTS_MODEL
        prompt = (
            f"{emotion}\n"
            f"Read this short Indonesian voice line aloud cleanly and expressively: {spoken}"
        )
        try:
            resp = client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                        )
                    ),
                ),
            )
            buf = bytearray()
            mime = ""
            for cand in (resp.candidates or []):
                content = getattr(cand, "content", None)
                parts = getattr(content, "parts", None) if content else None
                for part in (parts or []):
                    inl = getattr(part, "inline_data", None)
                    if inl and getattr(inl, "data", None):
                        buf.extend(base64.b64decode(inl.data) if isinstance(inl.data, str) else inl.data)
                        if not mime and getattr(inl, "mime_type", None):
                            mime = str(inl.mime_type)
            if buf:
                raw_bytes = bytes(buf)
                mime_l = mime.lower()
                if raw_bytes[:4] == b"RIFF":
                    pcm, sr = _decode_wav_bytes(raw_bytes)
                else:
                    rate_match = re.search(r"rate=(\d+)", mime_l)
                    sr = int(rate_match.group(1)) if rate_match else 24000
                    pcm = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
                return _trim_and_write_wav48k(pcm, sr, out_wav)
            last_err = RuntimeError(f"Empty audio candidate on attempt {attempt + 1} for {spoken!r}")
        except Exception as exc:
            last_err = exc
            if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                if "PerDay" in str(exc):
                    raise
                time.sleep(22.0)
                continue
        time.sleep(2.0 + attempt)

    raise RuntimeError(f"Gemini TTS failed after retries: {last_err}")


def _synth_edge(speaker: str, text: str, out_wav: Path) -> float:
    import edge_tts

    prof = EDGE_PROFILES.get(speaker, EDGE_PROFILES["narrator"])
    clean_text = normalize_for_edge_tts(text)

    async def _run(mp3_path: Path) -> None:
        comm = edge_tts.Communicate(
            clean_text,
            prof["voice"],
            rate=prof["rate"],
            pitch=prof["pitch"],
        )
        await comm.save(str(mp3_path))

    with tempfile.TemporaryDirectory() as td:
        mp3_tmp = Path(td) / "vo.mp3"
        wav_tmp = Path(td) / "vo_raw.wav"
        asyncio.run(_run(mp3_tmp))
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(mp3_tmp), "-ac", "1", "-ar", "48000", str(wav_tmp)],
            check=True,
            capture_output=True,
            text=True,
        )
        pcm, sr = _decode_wav_bytes(wav_tmp.read_bytes())
    return _trim_and_write_wav48k(pcm, sr, out_wav)


def synthesize_shot_vo(
    shot_id: str,
    speaker: str,
    text: str,
    emotion: str,
    out_wav: Path,
    engine: str = "auto",
) -> dict:
    """Synthesize a single shot's Indonesian VO line and return metadata."""
    if engine == "gemini":
        dur = _synth_gemini(speaker, text, emotion, out_wav)
        used = "gemini"
    elif engine == "edge":
        dur = _synth_edge(speaker, text, out_wav)
        used = "edge"
    else:
        try:
            dur = _synth_gemini(speaker, text, emotion, out_wav)
            used = "gemini"
        except Exception:
            dur = _synth_edge(speaker, text, out_wav)
            used = "edge"
    return {"shot_id": shot_id, "engine": used, "vo_path": str(out_wav), "vo_duration_s": round(dur, 4)}


def _read_wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def build_all_vo_and_timeline(engine: str = "auto", force: bool = False) -> dict:
    """Synthesize all 9 shots with a uniform TTS engine and write locked data/timeline.json."""
    VO_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tl_path = DATA_DIR / "timeline.json"

    # Reuse existing VO if already generated and force=False
    existing_ok = (
        not force
        and tl_path.exists()
        and all((VO_DIR / f"{s['shot_id']}.wav").exists() for s in SHOT_SCRIPTS)
    )
    if existing_ok:
        data = json.loads(tl_path.read_text(encoding="utf-8"))
        if len(data.get("shots", [])) == len(SHOT_SCRIPTS):
            return data

    # Try Gemini uniformly first when engine in ("auto", "gemini"); on any failure fall back uniformly to edge-tts
    used_engine = "gemini" if engine in ("auto", "gemini") else "edge"
    vo_results: list[dict] = []

    if used_engine == "gemini":
        try:
            for s in SHOT_SCRIPTS:
                out_wav = VO_DIR / f"{s['shot_id']}.wav"
                if not force and out_wav.exists() and out_wav.stat().st_size > 10_000:
                    dur = _read_wav_duration(out_wav)
                else:
                    dur = _synth_gemini(s["speaker"], s["text"], s["emotion"], out_wav)
                vo_results.append({"shot_id": s["shot_id"], "vo_path": out_wav, "vo_duration_s": dur})
        except Exception as exc:
            if engine == "gemini":
                raise
            print(f"[audio_vo] Gemini TTS fallback triggered ({exc}); synthesizing uniformly with edge-tts...")
            used_engine = "edge"
            vo_results.clear()

    if used_engine == "edge":
        for s in SHOT_SCRIPTS:
            out_wav = VO_DIR / f"{s['shot_id']}.wav"
            dur = _synth_edge(s["speaker"], s["text"], out_wav)
            vo_results.append({"shot_id": s["shot_id"], "vo_path": out_wav, "vo_duration_s": dur})

    # Compute raw durations & enforce 26.0 - 30.0 s Shorts window with even frame counts
    raw_durs = []
    for s, vr in zip(SHOT_SCRIPTS, vo_results):
        need = vr["vo_duration_s"] + s["pad_pre_s"] + s["pad_post_s"]
        raw_durs.append(max(s["target_min_s"], need))

    total_raw = sum(raw_durs)
    # Gently compress padding if > 29.8s, or extend if < 26.4s
    if total_raw > 29.6:
        excess = total_raw - 29.2
        reducible = [max(0.0, d - (vr["vo_duration_s"] + 0.35)) for d, vr in zip(raw_durs, vo_results)]
        sum_red = sum(reducible) + 1e-6
        raw_durs = [d - excess * (r / sum_red) for d, r in zip(raw_durs, reducible)]
    elif total_raw < 26.4:
        deficit = 27.2 - total_raw
        raw_durs = [d + deficit / len(raw_durs) for d in raw_durs]

    shots_out = []
    cursor_frame = 0
    for s, vr, d_s in zip(SHOT_SCRIPTS, vo_results, raw_durs):
        # Round to nearest even number of frames (minimum 36 frames = 1.5s)
        n_frames = max(36, int(round((d_s * FPS) / 2.0)) * 2)
        start_f = cursor_frame
        end_f = start_f + n_frames
        actual_dur_s = n_frames / float(FPS)
        vo_dur = vr["vo_duration_s"]
        # Ensure VO fits cleanly inside the shot
        vo_offset = min(s["pad_pre_s"], max(0.08, actual_dur_s - vo_dur - 0.12))

        if s["camera_mode"] == "stepped":
            rframes = list(range(start_f, end_f, 2))
        else:
            rframes = list(range(start_f, end_f))

        shots_out.append({
            "shot_id": s["shot_id"],
            "speaker": s["speaker"],
            "text": s["text"],
            "subtitle": s["subtitle"],
            "highlight": s["highlight"],
            "camera_mode": s["camera_mode"],
            "start_frame": start_f,
            "end_frame": end_f,
            "start_s": round(start_f / float(FPS), 4),
            "end_s": round(end_f / float(FPS), 4),
            "duration_s": round(actual_dur_s, 4),
            "vo_path": str(vr["vo_path"]),
            "vo_offset_s": round(vo_offset, 4),
            "vo_duration_s": round(vo_dur, 4),
            "render_frames": rframes,
        })
        cursor_frame = end_f

    timeline = {
        "fps": FPS,
        "total_frames": cursor_frame,
        "total_duration_s": round(cursor_frame / float(FPS), 4),
        "unique_render_frames": sum(len(sh["render_frames"]) for sh in shots_out),
        "engine_used": used_engine,
        "shots": shots_out,
    }
    tl_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    return timeline


def _compute_mouth_envelope(wav_path: Path, fps: int = FPS) -> list[float]:
    """Compute per-frame normalized 0..1 speech loudness envelope for smooth LEGO lip-sync!"""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    spf = max(1, int(round(sr / float(fps))))
    n_f = max(1, len(pcm) // spf)
    env = []
    for i in range(n_f):
        chunk = pcm[i * spf : (i + 1) * spf]
        rms = float(np.sqrt(np.mean(chunk ** 2)) + 1e-9)
        env.append(rms)
    peak = max(env) + 1e-6
    return [round(min(1.0, (v / peak) ** 0.7), 3) for v in env]


def build_v2_vo_and_timeline(engine: str = "auto", force: bool = False) -> dict:
    """Synthesize all 13 connected V2 comedy VO lines in parallel + compute 24fps lip-sync timeline."""
    from concurrent.futures import ThreadPoolExecutor

    VO_DIR_V2.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tl_path = DATA_DIR / "timeline_v2.json"

    if (
        not force
        and tl_path.exists()
        and all((VO_DIR_V2 / f"{s['shot_id']}.wav").exists() for s in SHOT_SCRIPTS_V2)
    ):
        data = json.loads(tl_path.read_text(encoding="utf-8"))
        if len(data.get("shots", [])) == len(SHOT_SCRIPTS_V2):
            return data

    # Build uniform Gemini 2.5 Flash TTS V2 voice tracks (reusing matching V1 Gemini clips when configured + SFX beats)
    import shutil
    import time as _time
    vo_results = []
    for s in SHOT_SCRIPTS_V2:
        if s["speaker"] == "sfx" or not s["text"].strip():
            vo_results.append({
                "shot_id": s["shot_id"],
                "vo_path": "",
                "vo_duration_s": 0.0,
                "mouth_env": [],
            })
            continue
        out_wav = VO_DIR_V2 / f"{s['shot_id']}.wav"
        reuse_id = s.get("reuse_v1")
        if reuse_id and not (out_wav.exists() and out_wav.stat().st_size > 10_000):
            src_v1 = VO_DIR / f"{reuse_id}.wav"
            if src_v1.exists() and src_v1.stat().st_size > 10_000:
                shutil.copy2(src_v1, out_wav)
        if not force and out_wav.exists() and out_wav.stat().st_size > 10_000:
            dur = _read_wav_duration(out_wav)
        else:
            dur = _synth_gemini(s["speaker"], s["text"], s["emotion"], out_wav)
            _time.sleep(18.0)
        vo_results.append({
            "shot_id": s["shot_id"],
            "vo_path": out_wav,
            "vo_duration_s": dur,
            "mouth_env": _compute_mouth_envelope(out_wav, FPS),
        })

    raw_durs = []
    for s, vr in zip(SHOT_SCRIPTS_V2, vo_results):
        need = vr["vo_duration_s"] + s["pad_pre_s"] + s["pad_post_s"]
        raw_durs.append(max(s["target_min_s"], need))

    # Keep total crisp & energetic around 28-32s (full smooth 24fps!)
    shots_out = []
    cursor_frame = 0
    for s, vr, d_s in zip(SHOT_SCRIPTS_V2, vo_results, raw_durs):
        n_frames = max(32, int(round(d_s * FPS)))
        start_f = cursor_frame
        end_f = start_f + n_frames
        actual_dur_s = n_frames / float(FPS)
        vo_dur = vr["vo_duration_s"]
        vo_offset = min(s["pad_pre_s"], max(0.06, actual_dur_s - vo_dur - 0.08))

        shots_out.append({
            "shot_id": s["shot_id"],
            "speaker": s["speaker"],
            "text": s["text"],
            "subtitle": s["subtitle"],
            "highlight": s["highlight"],
            "camera_mode": "smooth",  # V2 LEGO Batman Smooth Edition: EVERY frame is 24fps smooth!
            "start_frame": start_f,
            "end_frame": end_f,
            "start_s": round(start_f / float(FPS), 4),
            "end_s": round(end_f / float(FPS), 4),
            "duration_s": round(actual_dur_s, 4),
            "vo_path": str(vr["vo_path"]),
            "vo_offset_s": round(vo_offset, 4),
            "vo_duration_s": round(vo_dur, 4),
            "mouth_env": vr["mouth_env"],
            "render_frames": list(range(start_f, end_f)),
        })
        cursor_frame = end_f

    timeline = {
        "version": 2,
        "fps": FPS,
        "total_frames": cursor_frame,
        "total_duration_s": round(cursor_frame / float(FPS), 4),
        "unique_render_frames": cursor_frame,
        "engine_used": "gemini",
        "shots": shots_out,
    }
    tl_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    return timeline


if __name__ == "__main__":
    tl = build_all_vo_and_timeline(engine="auto", force=False)
    print(f"Engine: {tl['engine_used']} | Total: {tl['total_duration_s']}s ({tl['total_frames']}f, {tl['unique_render_frames']} unique)")
    for sh in tl["shots"]:
        print(f"  {sh['shot_id']} [{sh['start_s']:.2f}-{sh['end_s']:.2f}s] VO={sh['vo_duration_s']:.2f}s ({sh['speaker']}): {sh['text']}")
