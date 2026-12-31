"""Episode 02 ('T-Rex Disuruh Makan Bakso!'): Single-Narrator Zero-Gap TTS + Living-World Bakso Soundscape."""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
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
    _synth_boing,
    _synth_hero_ding,
    _synth_impact_boom,
    _synth_mecha_lock,
    _synth_pop,
    _synth_roar,
    _synth_rumble_vine_boom,
    _synth_slide_whistle_fail,
    _synth_stomp,
    _synth_whoosh,
    _two_pass_loudnorm,
    synth_lego_click,
)
from src.audio_v3_single import _synth_v3_warm_bgm
from src.audio_vo import _decode_wav_bytes, _trim_and_write_wav48k
from src.config import AUDIO_DIR, DATA_DIR, FPS

VO_DIR_EP02 = AUDIO_DIR / "vo_ep02"

EP02_BEATS: list[dict] = [
    {
        "shot_id": "S01_SlamCartMock",
        "text": "Rexy nekat membanting gerobak bakso demi semangkuk panas, sementara Raptor Blue ketawa mengejek tangan mungilnya!",
        "sub": "REXY BANTING GEROBAK, BLUE MALAH NGEJEK!",
        "hi": ["BANTING", "GEROBAK,", "NGEJEK!"],
    },
    {
        "shot_id": "S02_SpoonFailBounce",
        "text": "Begitu mau menyeruput kuahnya, loh, tangannya terlalu pendek sampai sendok pun lepas mental!",
        "sub": "TANGAN PENDEK, SENDOK MENTAL!",
        "hi": ["SENDOK", "MENTAL!"],
    },
    {
        "shot_id": "S03_BlueChopstickFlex",
        "text": "Si Blue malah nyengir sombong, langsung pasang kacamata hitam dan nge-flex pakai sumpit turbo!",
        "sub": "BLUE NGE-FLEX SUMPIT TURBO!",
        "hi": ["SUMPIT", "TURBO!"],
    },
    {
        "shot_id": "S04_ChefSecretOffer",
        "text": "Gengsi nggak mau kalah, Chef Minifig langsung turun tangan menawarkan paket rahasia!",
        "sub": "CHEF KASIH PAKET RAHASIA!",
        "hi": ["PAKET", "RAHASIA!"],
    },
    {
        "shot_id": "S05_RobotClawEquip",
        "text": "Rexy langsung pasang tangan capit robot hidrolik super panjang biar bisa menyendok sendiri!",
        "sub": "PASANG CAPIT ROBOT HIDROLIK!",
        "hi": ["CAPIT", "ROBOT"],
    },
    {
        "shot_id": "S06_MeatballLiftTension",
        "text": "Bakso raksasa itu akhirnya terangkat mulus, dan semua penonton ikut menahan napas!",
        "sub": "BAKSO RAKSASA TERANGKAT MULUS!",
        "hi": ["BAKSO", "RAKSASA"],
    },
    {
        "shot_id": "S07_Level100Twist",
        "text": "Tapi tunggu dulu, ternyata di botol merah itu ada stiker rahasia: cabai level seratus!",
        "sub": "STIKER RAHASIA: LEVEL 100!",
        "hi": ["LEVEL", "100!"],
    },
    {
        "shot_id": "S08_SteamEarsPanic",
        "text": "Baru satu gigitan masuk mulut, telinga Rexy langsung memerah dan keluar asap panas!",
        "sub": "MULUT PANAS, KELUAR ASAP!",
        "hi": ["PANAS,", "ASAP!"],
    },
    {
        "shot_id": "S09_DragonFireBlast",
        "text": "BLAAAAR! Mulutnya nyembur api kayak naga sampai gerobak dan Blue gosong konyol!",
        "sub": "BLAAAAR! NYEMBUR API NAGA!",
        "hi": ["BLAAAAR!", "API", "NAGA!"],
    },
    {
        "shot_id": "S10_BukitPunchlineLoop",
        "text": "Eh, Bukit-Saurus tiba-tiba nongol santai lalu nanya, bang, yang nggak pedes ada?",
        "sub": "BANG, YANG NGGAK PEDES ADA?",
        "hi": ["NGGAK", "PEDES", "ADA?"],
    },
]

LEAD_FN = {"di", "ke", "si", "yg", "ini", "itu", "tak", "ada", "dan", "pun", "mau", "pun", "tapi", "loh", "eh", "bang", "yang", "bisa", "lagi", "ikut"}


def _try_gemini_tts(full_text: str, out_wav: Path) -> bool:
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
        "Bacakan cerita komedi animasi LEGO Bahasa Indonesia ini dengan SATU suara pendongeng pria yang "
        "ekspresif, lincah, penuh intonasi lucu naik-turun, dan mengalir rapat tanpa jeda diam lama:\n\n"
        + full_text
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
                            pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                            sr = 24000
                        _trim_and_write_wav48k(pcm, sr, out_wav)
                        print(f"[EP02 TTS] Gemini {model_id} (Charon) -> {out_wav.name} OK", flush=True)
                        return True
        except Exception as exc:
            print(f"[EP02 TTS] {model_id} skipped: {str(exc)[:140]}", flush=True)
    return False


def _synth_edge_tts(full_text: str, out_wav: Path) -> None:
    import edge_tts

    async def _run(mp3_p: Path) -> None:
        comm = edge_tts.Communicate(full_text, voice="id-ID-ArdiNeural", rate="+12%", pitch="+3Hz")
        await comm.save(str(mp3_p))

    with tempfile.TemporaryDirectory() as td:
        mp3_p = Path(td) / "ep02.mp3"
        asyncio.run(_run(mp3_p))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3_p), "-ar", str(SR), "-ac", "1", str(out_wav)], check=True)
    _trim_and_write_wav48k(_read_mono_48k(out_wav), SR, out_wav)


def _tighten_gaps(pcm: np.ndarray, max_gap_s: float = 0.14, keep_gap_s: float = 0.065) -> np.ndarray:
    win = int(0.015 * SR)
    n_blk = len(pcm) // win
    if n_blk < 4:
        return pcm
    rms = np.array([float(np.sqrt(np.mean(pcm[i * win:(i + 1) * win] ** 2))) for i in range(n_blk)])
    thr = max(0.008, float(np.percentile(rms, 75)) * 0.085)
    voiced = rms > thr
    # Trim leading/trailing silence (<= 0.05s tail for crisp RicksClips loop!)
    v_idx = np.where(voiced)[0]
    if len(v_idx) == 0:
        return pcm
    start_i = max(0, (int(v_idx[0]) - 2) * win)
    end_i = min(len(pcm), (int(v_idx[-1]) + 4) * win)
    pcm = pcm[start_i:end_i]
    n_blk = len(pcm) // win
    rms = np.array([float(np.sqrt(np.mean(pcm[i * win:(i + 1) * win] ** 2))) for i in range(n_blk)])
    voiced = rms > thr

    out_chunks = []
    i = 0
    max_b = max(1, int(round(max_gap_s / 0.015)))
    keep_b = max(1, int(round(keep_gap_s / 0.015)))
    while i < n_blk:
        if voiced[i]:
            out_chunks.append(pcm[i * win:(i + 1) * win])
            i += 1
        else:
            j = i
            while j < n_blk and not voiced[j]:
                j += 1
            if (j - i) > max_b:
                out_chunks.append(pcm[i * win:(i + keep_b) * win] * 0.25)
            else:
                out_chunks.append(pcm[i * win:j * win])
            i = j
    rem = pcm[n_blk * win:]
    if len(rem):
        out_chunks.append(rem)
    return np.concatenate(out_chunks)


def _find_beat_cuts(pcm: np.ndarray, texts: list[str]) -> list[int]:
    """Find natural quiet boundaries closest to proportional character positions."""
    total_n = len(pcm)
    lens = [len(t) for t in texts]
    tot_c = sum(lens)
    win = int(0.02 * SR)
    rms = np.array([float(np.sqrt(np.mean(pcm[i * win:min(total_n, (i + 1) * win)] ** 2))) for i in range(total_n // win)])
    cuts = [0]
    acc = 0
    for ln in lens[:-1]:
        acc += ln
        target = int(round((acc / tot_c) * total_n))
        lo = max(cuts[-1] + int(1.6 * SR), target - int(0.85 * SR))
        hi = min(total_n - int(1.6 * SR), target + int(0.85 * SR))
        if hi <= lo:
            cuts.append(target)
        else:
            b0, b1 = lo // win, max(lo // win + 1, hi // win)
            min_b = b0 + int(np.argmin(rms[b0:b1]))
            cuts.append(min_b * win)
    cuts.append(total_n)
    return cuts


def _measure_gaps(pcm: np.ndarray) -> tuple[float, float]:
    win = int(0.02 * SR)
    n_blk = len(pcm) // win
    rms = np.array([float(np.sqrt(np.mean(pcm[i * win:(i + 1) * win] ** 2))) for i in range(n_blk)])
    thr = max(0.008, float(np.percentile(rms, 75)) * 0.085)
    voiced = rms > thr
    cov = float(np.mean(voiced))
    max_g, cur = 0, 0
    for v in voiced:
        if not v:
            cur += 1
            max_g = max(max_g, cur)
        else:
            cur = 0
    return cov, max_g * 0.02


def _synth_soup_boil(dur_s: float, rng: np.random.Generator) -> np.ndarray:
    n = int(dur_s * SR)
    buf = np.zeros(n, dtype=np.float32)
    for _ in range(int(dur_s * 14)):
        p = int(rng.integers(0, max(1, n - 4000)))
        bl = int(rng.integers(1200, 3200))
        tt = np.arange(bl, dtype=np.float32) / SR
        f0 = float(rng.uniform(260, 560))
        bub = np.sin(2 * np.pi * (f0 + 380 * (tt / (bl / SR))) * tt) * np.sin(np.pi * tt / (bl / SR))
        buf[p:p + bl] += bub * float(rng.uniform(0.04, 0.09))
    return buf


def _synth_fire_blast(dur_s: float, rng: np.random.Generator) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    noise = rng.standard_normal(n).astype(np.float32)
    # Soft roaring band-limited noise + sweeping sub boom!
    roar_n = np.convolve(noise, np.ones(18, dtype=np.float32) / 18.0, mode="same")
    sub = np.sin(2 * np.pi * (95.0 * np.exp(-t * 2.2) + 42.0) * t) * 0.45
    env = np.sin(np.clip(t / dur_s, 0.0, 1.0) * np.pi) ** 0.55
    return (roar_n * 0.95 + sub) * env * 0.78


def _build_kinetic_cards(beats: list[dict], shots: list[dict]) -> list[dict]:
    cards: list[dict] = []
    for beat, sh in zip(beats, shots):
        words = beat["text"].upper().replace(":", "").split()
        groups: list[str] = []
        i = 0
        while i < len(words):
            w = words[i]
            cw = re.sub(r"[.,!?;:]+$", "", w).lower()
            if i + 1 < len(words) and cw in LEAD_FN and len(w) + 1 + len(words[i + 1]) <= 14:
                groups.append(f"{w} {words[i + 1]}")
                i += 2
            else:
                groups.append(w)
                i += 1
        f0, f1 = sh["start_frame"], sh["end_frame"]
        wts = [max(1, len(g.replace(" ", ""))) for g in groups]
        tot = sum(wts)
        cur = f0
        for gi, (g, wt) in enumerate(zip(groups, wts)):
            sp = max(6, int(round((f1 - f0) * wt / tot)))
            en = f1 if gi == len(groups) - 1 else min(f1, cur + sp)
            cards.append({"shot_id": beat["shot_id"], "text": g, "f0": cur, "f1": en, "hi_tokens": beat["hi"]})
            cur = en
    return cards


def build_ep02_bakso_audio() -> dict:
    VO_DIR_EP02.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_wav = VO_DIR_EP02 / "ep02_full_raw.wav"
    nogap_wav = VO_DIR_EP02 / "ep02_full_nogap.wav"

    full_text = " ".join(b["text"] for b in EP02_BEATS)
    engine_used = "gemini_charon_ep02_nogap"
    if not (raw_wav.exists() and raw_wav.stat().st_size > 80_000):
        ok = _try_gemini_tts(full_text, raw_wav)
        if not ok:
            print("[EP02 TTS] Falling back uniformly to edge-tts id-ID-ArdiNeural", flush=True)
            _synth_edge_tts(full_text, raw_wav)
            engine_used = "edge_ardi_ep02_nogap"

    pcm = _tighten_gaps(_read_mono_48k(raw_wav))
    _trim_and_write_wav48k(pcm, SR, nogap_wav)
    pcm = _read_mono_48k(nogap_wav)

    cov, max_gap_s = _measure_gaps(pcm)
    cuts = _find_beat_cuts(pcm, [b["text"] for b in EP02_BEATS])
    total_dur_s = len(pcm) / float(SR)
    total_frames = int(round(total_dur_s * FPS))
    dur_exact = total_frames / float(FPS)
    n_total = int(round(dur_exact * SR))

    shots, subs = [], []
    for idx, beat in enumerate(EP02_BEATS):
        s0 = cuts[idx] / float(SR)
        s1 = cuts[idx + 1] / float(SR)
        f0 = 0 if idx == 0 else shots[-1]["end_frame"]
        f1 = total_frames if idx == len(EP02_BEATS) - 1 else max(f0 + 28, int(round(s1 * FPS)))
        shots.append({
            "shot_id": beat["shot_id"],
            "speaker": "narrator",
            "camera_mode": "smooth",
            "start_frame": f0,
            "end_frame": f1,
            "start_s": round(f0 / FPS, 4),
            "end_s": round(f1 / FPS, 4),
            "duration_s": round((f1 - f0) / FPS, 4),
            "render_frames": list(range(f0, f1)),
        })
        subs.append({
            "shot_id": beat["shot_id"],
            "speaker": "narrator",
            "start_s": round(f0 / FPS + 0.04, 3),
            "end_s": round(f1 / FPS - 0.04, 3),
            "text": beat["sub"],
            "highlight_words": beat["hi"],
            "y_norm": 0.70,
        })

    # Mix VO + BGM + Rich Stereo Living-World Bakso Foley!
    vo_buf = np.zeros((n_total, 2), dtype=np.float32)
    vo_mono = np.zeros(n_total, dtype=np.float32)
    vo_mono[:min(n_total, len(pcm))] = pcm[:min(n_total, len(pcm))]
    vo_mono /= max(1e-4, float(np.max(np.abs(vo_mono))))
    vo_mono *= 0.88
    vo_buf[:, 0] = vo_mono
    vo_buf[:, 1] = vo_mono

    bgm_raw = np.asarray(_synth_v3_warm_bgm(dur_exact), dtype=np.float32)
    if bgm_raw.ndim == 1:
        bgm_raw = np.stack([bgm_raw, bgm_raw], axis=1)
    elif bgm_raw.shape[0] == 2 and bgm_raw.shape[1] > 2:
        bgm_raw = bgm_raw.T
    bgm = bgm_raw[:n_total] if len(bgm_raw) >= n_total else np.pad(bgm_raw, ((0, n_total - len(bgm_raw)), (0, 0)))

    bgm_env = np.ones(n_total, dtype=np.float32) * 0.145
    # Brief dramatic comedic silence dip right before BLAAAAR! fire blast (S09 start)!
    s09_f0 = shots[8]["start_frame"]
    da, db = max(0, int((s09_f0 / FPS - 0.28) * SR)), min(n_total, int((s09_f0 / FPS + 0.05) * SR))
    bgm_env[da:db] *= 0.22
    sfx_buf = np.zeros((n_total, 2), dtype=np.float32)
    rng = np.random.default_rng(2026)

    # Tropical stereo breeze + boiling bakso soup bubbling bed!
    breeze = np.convolve(rng.standard_normal(n_total).astype(np.float32), np.ones(28, dtype=np.float32) / 28.0, mode="same")
    boil = _synth_soup_boil(dur_exact, rng)
    sfx_buf[:, 0] += breeze * 0.030 + boil * 0.17
    sfx_buf[:, 1] += np.roll(breeze, 310) * 0.034 + np.roll(boil, 180) * 0.17

    # Gentle stereo bird chirps
    for bi_i, bt in enumerate((0.9, 6.2, 13.8, 22.1)):
        if bt + 0.2 < dur_exact:
            bn = int(0.11 * SR); tt = np.arange(bn, dtype=np.float32) / SR
            _add(sfx_buf, np.sin(2 * np.pi * (2550 + 520 * np.sin(tt * 28)) * tt) * np.sin(np.pi * tt / 0.11), bt, 0.045, pan=-0.5 if bi_i % 2 == 0 else 0.5)

    # Beat-synced comedy Foley!
    sh_map = {s["shot_id"]: s for s in shots}
    _add(sfx_buf, _synth_impact_boom(), sh_map["S01_SlamCartMock"]["start_s"] + 0.10, 0.34, pan=0.0)
    _add(sfx_buf, _synth_stomp(), sh_map["S01_SlamCartMock"]["start_s"] + 0.65, 0.28, pan=-0.2)
    _add(sfx_buf, _synth_boing(), sh_map["S02_SpoonFailBounce"]["start_s"] + 1.15, 0.28, pan=0.1)
    _add(sfx_buf, _synth_slide_whistle_fail(), sh_map["S02_SpoonFailBounce"]["start_s"] + 1.45, 0.22, pan=0.2)
    for k in range(5):
        _add(sfx_buf, synth_lego_click(0.85), sh_map["S03_BlueChopstickFlex"]["start_s"] + 0.6 + k * 0.22, 0.24, pan=0.35)
    _add(sfx_buf, _synth_hero_ding(), sh_map["S04_ChefSecretOffer"]["start_s"] + 0.45, 0.26, pan=0.2)
    _add(sfx_buf, _synth_mecha_lock(), sh_map["S05_RobotClawEquip"]["start_s"] + 0.35, 0.32, pan=-0.15)
    _add(sfx_buf, _synth_whoosh(0.45), sh_map["S06_MeatballLiftTension"]["start_s"] + 0.20, 0.24, pan=0.0)
    _add(sfx_buf, _synth_pop(), sh_map["S07_Level100Twist"]["start_s"] + 1.10, 0.30, pan=0.25)
    _add(sfx_buf, _synth_rumble_vine_boom(), sh_map["S07_Level100Twist"]["start_s"] + 1.55, 0.28, pan=0.0)
    _add(sfx_buf, _synth_whoosh(0.70), sh_map["S08_SteamEarsPanic"]["start_s"] + 0.55, 0.26, pan=-0.1)
    _add(sfx_buf, _synth_roar(), sh_map["S09_DragonFireBlast"]["start_s"] + 0.05, 0.34, pan=-0.1)
    _add(sfx_buf, _synth_fire_blast(1.95, rng), sh_map["S09_DragonFireBlast"]["start_s"] + 0.12, 0.42, pan=0.1)
    _add(sfx_buf, _synth_rumble_vine_boom(), sh_map["S10_BukitPunchlineLoop"]["start_s"] + 0.15, 0.32, pan=0.0)
    _add(sfx_buf, _synth_pop(), sh_map["S10_BukitPunchlineLoop"]["start_s"] + 1.85, 0.24, pan=0.0)

    mix_st = np.clip(vo_buf + bgm * bgm_env[:, None] + sfx_buf, -0.98, 0.98)
    raw_mix = VO_DIR_EP02 / "_ep02_premaster.wav"
    pcm16 = (mix_st * 32767.0).astype(np.int16)
    with wave.open(str(raw_mix), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(pcm16.tobytes())
    final_mix = AUDIO_DIR / "ep02_master_mix.wav"
    _two_pass_loudnorm(raw_mix, final_mix)

    cards = _build_kinetic_cards(EP02_BEATS, shots)
    tl = {
        "episode": "ep02_bakso_trex",
        "fps": FPS,
        "total_frames": total_frames,
        "total_duration_s": round(dur_exact, 4),
        "engine_used": engine_used,
        "speech_coverage_ratio": round(cov, 4),
        "max_internal_gap_s": round(max_gap_s, 3),
        "shots": shots,
    }
    (DATA_DIR / "ep02_timeline.json").write_text(json.dumps(tl, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "ep02_subtitles.json").write_text(json.dumps(subs, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / "ep02_captions.json").write_text(json.dumps(cards, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"EP02 AUDIO COMPLETE: {dur_exact:.2f}s ({total_frames}f) engine={engine_used} speech={cov*100:.1f}% max_gap={max_gap_s:.3f}s")
    return tl


if __name__ == "__main__":
    build_ep02_bakso_audio()
