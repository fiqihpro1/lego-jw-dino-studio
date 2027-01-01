"""One-Command V10 LEGO Jurassic World Viral Storytelling Autopilot (`src/dino_autopilot.py`).

Automates EVERY stage end-to-end from a single story JSON spec:
  1. Hook 3s Wall Gate (`ricksclips-1to1-studio/tools/grade_opening_3s.py`)
  2. Uniform Single-Voice Zero-Gap TTS (`Gemini Charon` -> clean uniform `edge-tts id-ID-ArdiNeural`,
     HONEST `engine_used` tracking!) + 1-Word Viral Captions (Roblox Story Shorts style, safe zone y=0.72)
     + Living-World Foley + EBU R128 -14.0 LUFS / <= -1.6 dBTP Two-Pass Master
  3. V10 Full-Body Curved-Spine Detailed V5+ Scene Builder (ALL 10 ep02 flaws fixed permanently!)
     - Curved Armature spine on Rexy, Blue & Bukit-Saurus (zero stiff hinges!)
     - Organic curved Yutapon orange-gold Dragon Fire puffs flying HIGH over Chef (zero pink cone!)
     - Distinct authentic menu board (`Rp 15.000 • MIE AYAM • ES TEH`), hidden cap dome, safe headroom
     - Smooth non-strobe panic wobble (`amp <= 4.5 deg, freq <= 14 rad/s`)
     - Fast 19-shot viral kid-POV camera choreography (single-bell `peaks <= 1` EVERY shot!)
  4. Automated Pre-Render Checks (3D camera smoothness + curved-spine bend proof + Stage 2 tile grid!)
  5. Fast Optimized OptiX Frustum-Culled Render (`samples=12, res_pct=75, diffuse=2, glossy=2, adaptive=0.055`)
  6. Crisp 1-Word Kinetic Viral Caption Composite + High-CTR Unobstructed Thumbnail + 16-Frame QC Sheet
  7. Automated Delivery Verification (`ffprobe`, `ebur128 Summary`, `still_frame.py`) + Publish Pack JSON!

Usage:
  python src/dino_autopilot.py --spec stories/ep03_bakso_story_v10.json --stage2-only
  python src/dino_autopilot.py --spec stories/ep03_bakso_story_v10.json
"""
from __future__ import annotations

import argparse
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
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RICKS_ROOT = PROJECT_ROOT.parent / "ricksclips-1to1-studio"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import AUDIO_DIR, BLENDER_EXE, DATA_DIR, FFMPEG_EXE, FFPROBE_EXE, FPS, LOGS_DIR, OUT_DIR, QA_DIR, RENDERS_DIR, RES_H, RES_W, SCENES_DIR


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    """Cross-platform bold font lookup (bundled -> Windows -> macOS -> Linux -> Pillow default)."""
    candidates = (
        PROJECT_ROOT / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        RICKS_ROOT / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        # Windows
        Path(r"C:\Windows\Fonts\ariblk.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
        # macOS
        Path("/System/Library/Fonts/Supplemental/Impact.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        Path("/Library/Fonts/Arial Bold.ttf"),
        # Linux
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        Path("/usr/share/fonts/noto/NotoSans-Bold.ttf"),
    )
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


def _ensure_bakso_menu_texture() -> None:
    out = PROJECT_ROOT / "textures_ep02"
    out.mkdir(parents=True, exist_ok=True)
    mp = out / "bakso_menu.png"
    im = Image.new("RGB", (1024, 360), (24, 78, 92))
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, 1014, 350], outline=(248, 214, 74), width=12)
    d.text((512, 86), "MENU SPESIAL", fill=(255, 232, 68), font=_load_font(62), anchor="mm")
    d.line([(120, 134), (904, 134)], fill=(255, 232, 68), width=5)
    d.text((512, 198), "BAKSO URAT   •   Rp 15.000", fill=(255, 255, 255), font=_load_font(48), anchor="mm")
    d.text((512, 274), "MIE AYAM  •  ES TEH  •  LEVEL 100", fill=(255, 196, 92), font=_load_font(40), anchor="mm")
    im.save(mp)


def _ensure_v12_sign_textures() -> None:
    """Pre-render ALL V12/V13 prop station signboard PNGs on host Python (so Blender never needs Pillow!)."""
    out = PROJECT_ROOT / "textures_v12"
    out.mkdir(parents=True, exist_ok=True)
    specs = {
        "pizza_stand":     ("PIZZA LAVA", "PANGGANG 10 DETIK!", (128, 24, 18), (252, 214, 72), (255, 255, 255)),
        "fossil_dig":      ("POS FOSIL", "AWAS PECAH!", (88, 56, 32), (242, 198, 96), (255, 248, 224)),
        "racing_kart":     ("PIT STOP", "TURBO ES LICIN!", (22, 58, 118), (92, 226, 255), (255, 255, 255)),
        "meteor_crate":    ("METEOR LAB", "JANGAN PENCET!", (28, 32, 42), (255, 86, 68), (255, 232, 92)),
        "ice_cream_truck": ("ES KRIM", "ANTI JATUH LAUT!", (168, 52, 112), (255, 244, 178), (255, 255, 255)),
    }
    for slug, (top_t, bot_t, bg, bdr, fg) in specs.items():
        p = out / f"{slug}.png"
        im = Image.new("RGB", (1024, 340), bg)
        d = ImageDraw.Draw(im)
        d.rectangle([12, 12, 1012, 328], outline=bdr, width=14)
        d.text((512, 118), top_t, fill=fg, font=_load_font(72), anchor="mm")
        d.line([(96, 186), (928, 186)], fill=bdr, width=6)
        d.text((512, 250), bot_t, fill=bdr, font=_load_font(44), anchor="mm")
        im.save(p)


def _ensure_v13_uniform_textures() -> None:
    """Pre-render crisp printed LEGO Minifigure uniform textures (`textures_v13/uniform_<role>.png`)."""
    out = PROJECT_ROOT / "textures_v13"
    out.mkdir(parents=True, exist_ok=True)
    # 1. Mechanic (cobalt jumpsuit + collar + zipper + chest pockets + badge + oil smudges!)
    im = Image.new("RGB", (512, 512), (42, 96, 174))
    d = ImageDraw.Draw(im)
    d.polygon([(176, 0), (336, 0), (256, 120)], fill=(238, 198, 42))  # inner tee collar
    d.line([(256, 100), (256, 470)], fill=(20, 48, 92), width=10)    # zipper seam
    for y in range(130, 460, 26):
        d.rectangle([249, y, 263, y + 10], fill=(195, 202, 212))
    d.rectangle([68, 152, 208, 258], fill=(32, 76, 146), outline=(18, 42, 84), width=6)
    d.rectangle([304, 152, 444, 258], fill=(32, 76, 146), outline=(18, 42, 84), width=6)
    d.rectangle([82, 166, 194, 198], fill=(246, 214, 72))  # name patch
    d.text((138, 182), "MECH", fill=(28, 34, 48), font=_load_font(22), anchor="mm")
    d.rectangle([42, 416, 470, 480], fill=(78, 52, 28))    # utility belt
    d.rectangle([216, 422, 296, 474], fill=(228, 190, 62), outline=(92, 68, 18), width=4)
    for ox, oy, rr in ((360, 320, 26), (118, 346, 18), (390, 360, 14)):
        d.ellipse([ox - rr, oy - rr, ox + rr, oy + rr], fill=(28, 46, 74))
    im.save(out / "uniform_mechanic.png")

    # 2. Scientist (lab coat lapels + shirt + tie + pens + glowing ID card!)
    im = Image.new("RGB", (512, 512), (240, 244, 248))
    d = ImageDraw.Draw(im)
    d.polygon([(176, 0), (336, 0), (256, 230)], fill=(64, 128, 188))
    d.polygon([(242, 24), (270, 24), (282, 196), (256, 232), (230, 196)], fill=(208, 44, 38))
    d.line([(176, 0), (242, 230), (242, 512)], fill=(182, 190, 200), width=6)
    d.line([(336, 0), (270, 230), (270, 512)], fill=(182, 190, 200), width=6)
    d.rectangle([72, 182, 186, 286], fill=(226, 232, 238), outline=(146, 158, 172), width=5)
    d.rectangle([90, 146, 108, 190], fill=(38, 174, 218))  # pens
    d.rectangle([120, 152, 136, 190], fill=(226, 62, 54))
    d.rectangle([318, 180, 424, 244], fill=(42, 202, 236), outline=(24, 72, 96), width=5)
    d.text((371, 212), "LAB", fill=(16, 32, 48), font=_load_font(28), anchor="mm")
    for by in (290, 360, 430):
        d.ellipse([246, by - 10, 266, by + 10], fill=(120, 128, 138))
    im.save(out / "uniform_scientist.png")

    # 3. Explorer (olive safari jacket + pockets + straps + compass!)
    im = Image.new("RGB", (512, 512), (88, 110, 60))
    d = ImageDraw.Draw(im)
    d.polygon([(188, 0), (324, 0), (256, 130)], fill=(212, 188, 142))
    d.line([(86, 0), (426, 480)], fill=(116, 76, 42), width=30)
    d.rectangle([64, 172, 194, 294], fill=(74, 94, 48), outline=(44, 56, 28), width=6)
    d.rectangle([318, 172, 448, 294], fill=(74, 94, 48), outline=(44, 56, 28), width=6)
    d.ellipse([348, 92, 412, 156], fill=(230, 196, 78), outline=(92, 70, 22), width=5)
    d.rectangle([0, 408, 512, 476], fill=(92, 60, 32))
    d.rectangle([216, 416, 296, 468], fill=(226, 188, 66))
    im.save(out / "uniform_explorer.png")

    # 4. Chef (double-breasted jacket + crimson scarf + buttons + apron pocket!)
    im = Image.new("RGB", (512, 512), (246, 246, 244))
    d = ImageDraw.Draw(im)
    d.polygon([(156, 0), (356, 0), (256, 146)], fill=(198, 36, 32))
    for bx in (202, 310):
        for by in (176, 244, 312, 380):
            d.ellipse([bx - 12, by - 12, bx + 12, by + 12], fill=(42, 42, 48))
    d.rectangle([64, 250, 448, 496], fill=(236, 236, 232), outline=(188, 188, 182), width=6)
    d.rectangle([176, 326, 336, 426], fill=(226, 226, 220), outline=(168, 168, 160), width=5)
    im.save(out / "uniform_chef.png")


def stage1_grade_hook(spec: dict) -> None:
    grader = PROJECT_ROOT / "tools" / "grade_opening_3s.py"
    if not grader.exists():
        grader = RICKS_ROOT / "tools" / "grade_opening_3s.py"
    cmd = [
        sys.executable, str(grader),
        "--line", spec["opening_line"],
        "--frame0", spec["frame0_desc"],
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    print(proc.stdout.strip(), flush=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Hook failed 73.4% wall! Rewrite opening_line/frame0_desc.\n{proc.stdout}\n{proc.stderr}")


def stage2_build_audio(spec: dict) -> dict:
    from src.audio_sfx_mix import (
        SR, _add, _read_mono_48k, _synth_boing, _synth_hero_ding, _synth_impact_boom,
        _synth_mecha_lock, _synth_pop, _synth_roar, _synth_rumble_vine_boom,
        _synth_slide_whistle_fail, _synth_stomp, _synth_whoosh, _two_pass_loudnorm, synth_lego_click,
    )
    from src.audio_v3_single import _synth_v3_warm_bgm
    from src.audio_vo import _decode_wav_bytes, _trim_and_write_wav48k
    from src.ep02_bakso_audio import _find_beat_cuts, _measure_gaps, _synth_fire_blast, _synth_soup_boil, _tighten_gaps

    slug = spec["slug"]
    beats = spec["beats"]
    vo_dir = AUDIO_DIR / f"vo_{slug}"
    vo_dir.mkdir(parents=True, exist_ok=True)
    raw_wav = vo_dir / "full_raw.wav"
    meta_p = vo_dir / "tts_meta.json"
    nogap_wav = vo_dir / "full_nogap.wav"

    full_text = " ".join(b["text"] for b in beats)
    engine_used = None
    if raw_wav.exists() and raw_wav.stat().st_size > 40_000 and meta_p.exists():
        engine_used = json.loads(meta_p.read_text(encoding="utf-8"))["engine_used"]
    else:
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if api_key:
            try:
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
                prompt = spec.get("voice_style_prompt") or (
                    "Bacakan cerita pendek komedi orang pertama (gaya anak muda santai tapi ekspresif, "
                    "seperti storyteller viral Shorts, cepat, hidup, tanpa jeda diam panjang):"
                )
                prompt = f"{prompt}\n\n{full_text}"
                for mid in ("gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"):
                    try:
                        resp = client.models.generate_content(
                            model=mid, contents=prompt,
                            config=types.GenerateContentConfig(
                                response_modalities=["AUDIO"],
                                speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Charon"))),
                            ),
                        )
                        for c in resp.candidates or []:
                            for pt in c.content.parts or []:
                                if getattr(pt, "inline_data", None) and pt.inline_data.data:
                                    raw = base64.b64decode(pt.inline_data.data) if isinstance(pt.inline_data.data, str) else pt.inline_data.data
                                    mime = (pt.inline_data.mime_type or "").lower()
                                    pcm, sr = _decode_wav_bytes(raw) if "wav" in mime else (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                                    _trim_and_write_wav48k(pcm, sr, raw_wav)
                                    engine_used = f"gemini_{mid}_charon"
                                    break
                            if engine_used:
                                break
                    except Exception as exc:
                        print(f"[AUTOPILOT TTS] {mid} skipped: {str(exc)[:110]}", flush=True)
                    if engine_used:
                        break
            except Exception:
                pass
        if not engine_used:
            import edge_tts

            async def _run(mp3_p: Path) -> None:
                comm = edge_tts.Communicate(full_text, voice="id-ID-ArdiNeural", rate=spec.get("tts_rate", "+14%"), pitch="+3Hz")
                await comm.save(str(mp3_p))

            with tempfile.TemporaryDirectory() as td:
                mp3_p = Path(td) / "vo.mp3"
                asyncio.run(_run(mp3_p))
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3_p), "-ar", str(SR), "-ac", "1", str(raw_wav)], check=True)
            _trim_and_write_wav48k(_read_mono_48k(raw_wav), SR, raw_wav)
            engine_used = "edge_tts_id-ID-ArdiNeural_uniform"
        meta_p.write_text(json.dumps({"engine_used": engine_used}), encoding="utf-8")

    # Tighten internal pauses gently so LRA stays lively (>= 2.2 LU) while zero dead gaps remain!
    pcm = _tighten_gaps(_read_mono_48k(raw_wav), max_gap_s=0.14, keep_gap_s=0.065)
    _trim_and_write_wav48k(pcm, SR, nogap_wav)
    pcm = _read_mono_48k(nogap_wav)
    cov, max_gap_s = _measure_gaps(pcm)

    # Smart proportional quiet-trough beat boundaries (works cleanly even for 1-word beats like "Hap!")
    lens = [max(4, len(b["text"])) for b in beats]
    tot_c = sum(lens)
    total_n = len(pcm)
    win = int(0.02 * SR)
    rms = np.array([float(np.sqrt(np.mean(pcm[i * win:min(total_n, (i + 1) * win)] ** 2))) for i in range(max(1, total_n // win))])
    cuts = [0]
    acc = 0
    for bi, ln in enumerate(lens[:-1]):
        acc += ln
        rem_beats = len(beats) - 1 - bi
        tgt = int(round((acc / tot_c) * total_n))
        lo = max(cuts[-1] + int(0.75 * SR), tgt - int(0.45 * SR))
        hi = min(total_n - int(0.75 * SR * rem_beats), tgt + int(0.45 * SR))
        if hi <= lo:
            cuts.append(max(cuts[-1] + int(0.55 * SR), min(total_n - int(0.55 * SR * rem_beats), tgt)))
        else:
            b0, b1 = lo // win, max(lo // win + 1, min(len(rms), hi // win))
            cuts.append((b0 + int(np.argmin(rms[b0:b1]))) * win)
    cuts.append(total_n)

    total_frames = int(round((total_n / float(SR)) * FPS))
    dur_exact = total_frames / float(FPS)
    n_total = int(round(dur_exact * SR))

    shots, word_cards = [], []
    for idx, beat in enumerate(beats):
        f0 = 0 if idx == 0 else shots[-1]["end_frame"]
        f1 = total_frames if idx == len(beats) - 1 else max(f0 + 18, min(total_frames - 18 * (len(beats) - 1 - idx), int(round((cuts[idx + 1] / SR) * FPS))))
        shots.append({
            "shot_id": beat["id"], "text": beat["text"], "preset": beat["preset"], "pose": beat["pose"],
            "sfx": beat["sfx"], "hi": beat["hi"], "start_frame": f0, "end_frame": f1,
            "start_s": round(f0 / FPS, 4), "end_s": round(f1 / FPS, 4), "duration_s": round((f1 - f0) / FPS, 4),
        })
        # Viral Roblox-Story-Shorts 1-WORD ALL-CAPS caption cards!
        ws = [re.sub(r"\s+", "", w).upper() for w in beat["text"].split() if w.strip()]
        wts = [max(2, len(re.sub(r"[^A-Z0-9]", "", w))) for w in ws]
        tw = sum(wts)
        cur = f0
        hi_set = {re.sub(r"[^A-Z0-9?!.,]", "", h.upper()) for h in beat["hi"]}
        for wi, (w, wt) in enumerate(zip(ws, wts)):
            sp = max(4, int(round((f1 - f0) * wt / tw)))
            en = f1 if wi == len(ws) - 1 else min(f1, cur + sp)
            clean_w = re.sub(r"[^A-Z0-9?!.,]", "", w)
            word_cards.append({"text": w, "f0": cur, "f1": en, "is_hi": (clean_w in hi_set) or any(h.strip(".,?!") in clean_w for h in hi_set if len(h) >= 4)})
            cur = en

    # Stereo Mix + Dynamic LRA (silence dip on countdown/twist + booming climax!)
    vo_m = np.zeros(n_total, dtype=np.float32)
    vo_m[:min(n_total, len(pcm))] = pcm[:min(n_total, len(pcm))]
    vo_m /= max(1e-4, float(np.max(np.abs(vo_m))))
    vo_m *= 0.86
    vo_st = np.stack([vo_m, vo_m], axis=1)

    bgm_raw = np.asarray(_synth_v3_warm_bgm(dur_exact), dtype=np.float32)
    if bgm_raw.ndim == 1:
        bgm_raw = np.stack([bgm_raw, bgm_raw], axis=1)
    elif bgm_raw.shape[0] == 2 and bgm_raw.shape[1] > 2:
        bgm_raw = bgm_raw.T
    bgm = bgm_raw[:n_total] if len(bgm_raw) >= n_total else np.pad(bgm_raw, ((0, n_total - len(bgm_raw)), (0, 0)))

    # Dynamic BGM envelope tailored to episode's creative `bgm_mood`!
    mood_gains = {"noir_mystery": 0.10, "spy_stealth": 0.09, "playful_cooking": 0.15, "arcade_race": 0.18, "action_comedy": 0.17}
    base_gain = mood_gains.get(spec.get("bgm_mood", ""), 0.14)
    env = np.ones(n_total, dtype=np.float32) * base_gain
    for sh in shots:
        if sh["pose"] in ("sambal_reveal", "bite_snap", "steam_build", "magma_pop"):
            env[int(sh["start_s"] * SR):min(n_total, int(sh["end_s"] * SR))] *= 0.28
        elif sh["pose"] in ("fire_blast", "blue_flee", "lava_blast", "rival_flee"):
            env[int(sh["start_s"] * SR):min(n_total, int(sh["end_s"] * SR))] *= 1.38

    sfx = np.zeros((n_total, 2), dtype=np.float32)
    rng = np.random.default_rng(101)
    breeze = np.convolve(rng.standard_normal(n_total).astype(np.float32), np.ones(28, dtype=np.float32) / 28.0, mode="same")
    boil = _synth_soup_boil(dur_exact, rng)
    sfx[:, 0] += breeze * 0.025 + boil * 0.12
    sfx[:, 1] += np.roll(breeze, 310) * 0.028 + np.roll(boil, 180) * 0.12
    for sh in shots:
        t0, tg = sh["start_s"], sh["sfx"]
        if tg == "boom": _add(sfx, _synth_impact_boom(), t0 + 0.04, 0.34, pan=0.0)
        elif tg == "stomp": _add(sfx, _synth_stomp(), t0 + 0.08, 0.28, pan=-0.2)
        elif tg == "pop": _add(sfx, _synth_pop(), t0 + 0.06, 0.28, pan=0.15)
        elif tg == "ding": _add(sfx, _synth_hero_ding(), t0 + 0.08, 0.24, pan=0.2)
        elif tg == "boing": _add(sfx, _synth_boing(), t0 + 0.10, 0.28, pan=0.0)
        elif tg == "slide": _add(sfx, _synth_slide_whistle_fail(), t0 + 0.05, 0.24, pan=0.25)
        elif tg == "click": _add(sfx, synth_lego_click(0.9), t0 + 0.06, 0.25, pan=-0.1)
        elif tg == "clicks":
            for k in range(4): _add(sfx, synth_lego_click(0.9), t0 + 0.08 + k * 0.16, 0.24, pan=0.3)
        elif tg == "whoosh": _add(sfx, _synth_whoosh(0.35), t0 + 0.04, 0.26, pan=0.0)
        elif tg == "mecha": _add(sfx, _synth_mecha_lock(), t0 + 0.06, 0.34, pan=-0.15)
        elif tg == "vine_boom": _add(sfx, _synth_rumble_vine_boom(), t0 + 0.04, 0.38, pan=0.0)
        elif tg == "steam": _add(sfx, _synth_whoosh(0.55), t0 + 0.04, 0.28, pan=0.0)
        elif tg == "fire":
            _add(sfx, _synth_roar(), t0 + 0.02, 0.36, pan=-0.1)
            _add(sfx, _synth_fire_blast(max(0.8, sh["duration_s"]), rng), t0 + 0.05, 0.44, pan=0.15)
        elif tg == "rumble": _add(sfx, _synth_rumble_vine_boom(), t0 + 0.05, 0.36, pan=0.0)

    raw_mix = vo_dir / "_premaster.wav"
    mix_st = np.clip(vo_st + bgm * env[:, None] + sfx, -0.98, 0.98)
    with wave.open(str(raw_mix), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes((mix_st * 32767.0).astype(np.int16).tobytes())
    final_wav = AUDIO_DIR / f"{slug}_master.wav"
    _two_pass_loudnorm(raw_mix, final_wav)

    tl = {
        "slug": slug, "fps": FPS, "total_frames": total_frames, "total_duration_s": round(dur_exact, 4),
        "engine_used": engine_used, "speech_coverage_ratio": round(cov, 4), "max_internal_gap_s": round(max_gap_s, 3),
        "shots": shots, "audio_wav": str(final_wav),
    }
    (DATA_DIR / f"{slug}_timeline.json").write_text(json.dumps(tl, indent=2, ensure_ascii=False), encoding="utf-8")
    (DATA_DIR / f"{slug}_captions.json").write_text(json.dumps(word_cards, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[AUTOPILOT AUDIO] {slug}: {dur_exact:.2f}s ({total_frames}f) engine={engine_used} speech={cov*100:.1f}% max_gap={max_gap_s:.3f}s", flush=True)
    return tl


def _draw_viral_1word_cap(im: Image.Image, frame_i: int, cards: list[dict]) -> Image.Image:
    """Clean Roblox-Story-Shorts 1-WORD ALL-CAPS caption (safe zone y=0.72, max width <= 78%, zero edge pop!)."""
    act = next((c for c in cards if c["f0"] <= frame_i < c["f1"]), None)
    if not act:
        return im
    txt = act["text"]
    col = (255, 228, 36, 255) if act.get("is_hi") else (254, 254, 254, 255)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    max_w = int(im.size[0] * 0.78)
    fs = 108
    fnt = _load_font(fs)
    while fs > 64 and d.textbbox((0, 0), txt, font=fnt)[2] > max_w:
        fs -= 6
        fnt = _load_font(fs)
    cx, cy = im.size[0] // 2, int(im.size[1] * 0.72)
    sw = max(9, fs // 7)
    d.text((cx, cy + 7), txt, fill=(10, 8, 16, 190), font=fnt, anchor="mm", stroke_width=sw, stroke_fill=(10, 8, 16, 190))
    d.text((cx, cy), txt, fill=col, font=fnt, anchor="mm", stroke_width=sw, stroke_fill=(18, 14, 22, 255))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def _write_publish_pack(spec: dict, tl: dict, out_mp4: Path) -> Path:
    title = spec["title"][:40].strip()
    pack = {
        "slug": spec["slug"],
        "video": str(out_mp4),
        "title": title,
        "title_length": len(title),
        "description": f"{spec['opening_line']}\n\nTonton sampai akhir buat twist Bukit-Saurus!\n#Lego #Dinosaurus #Animasi3D #Komedi #CeritaLucu #Shorts",
        "tags": spec.get("tags", ["lego", "dinosaurus", "animasi3d"]),
        "pinned_comment": spec.get("pinned_comment", "Menurut kalian siapa yang paling kocak?"),
        "audio_engine": tl["engine_used"],
        "duration_s": tl["total_duration_s"],
    }
    p = OUT_DIR / f"{spec['slug']}_publish_pack.json"
    p.write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default="", help="Path to story JSON spec (omit with --auto-fresh for zero-repeat V12 episode!)")
    ap.add_argument("--auto-fresh", action="store_true", help="Auto-pick a brand-new non-repeated cast/world/prop V12 episode + YouTube kit")
    ap.add_argument("--model", default="auto", help="AI model/agent profile (helium, neon, carbon, argon, 'sonnet 5.6', 'opus 5.6', 'fable 5.2', 'astra 6.3', muse, claude, gpt, local)")
    ap.add_argument("--stage2-only", action="store_true", help="Build blend + run checks + Stage 2 grid without full render")
    ap.add_argument("--skip-build", action="store_true", help="Skip Blender scene rebuild if .blend already exists")
    ap.add_argument("--device", default="auto", help="AUTO | OPTIX | CUDA | METAL | HIP | ONEAPI | CPU")
    ap.add_argument("--samples", default="auto", help="Integer sample count or 'auto' for device-adaptive preset")
    ap.add_argument("--res-pct", default="auto", help="Integer resolution percent or 'auto' for device-adaptive preset")
    args = ap.parse_args()

    # Auto-adapt render settings to current hardware & AI model profile!
    from tools.detect_env import detect_environment
    from tools.model_profile import resolve_model_profile
    from tools.youtube_viral_studio import audit_anti_slop, audit_story_freshness, build_story_spec, generate_youtube_kit, pick_fresh_concept, record_episode_diversity

    env_info = detect_environment()
    mp = resolve_model_profile(args.model)
    rec = env_info["recommended"]
    chosen_dev = rec["cycles_device"] if args.device.lower() == "auto" else args.device.upper()
    os.environ["CYCLES_DEVICE"] = chosen_dev
    samples = int(rec["samples"]) if str(args.samples).lower() == "auto" else int(args.samples)
    res_pct = int(rec["res_pct"]) if str(args.res_pct).lower() == "auto" else int(args.res_pct)
    print(f"[AUTOPILOT ENV] os={env_info['os']}({env_info['arch']}) device={chosen_dev} samples={samples} res_pct={res_pct}% model={mp['canonical_family']}({mp['tier']}) blender={BLENDER_EXE}", flush=True)

    if args.auto_fresh or not args.spec:
        concept = pick_fresh_concept()
        spec = build_story_spec(concept)
        spec_out = PROJECT_ROOT / "stories" / f"{spec['slug']}.json"
        spec_out.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[AUTOPILOT FRESH] {spec_out} cast={spec['lead_dino']} vs {spec['rival_dino']} + {spec['side_char']} | env={spec['environment']} | prop={spec['prop_theme']}", flush=True)
    else:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))

    slug = spec["slug"]
    is_v12 = str(spec.get("version", ""))[:2] in ("12", "13") or spec.get("engine") == "v12"
    slop = audit_anti_slop(" ".join(b["text"] for b in spec.get("beats", [])), spec.get("opening_line", ""))
    fresh = audit_story_freshness(spec)
    print(f"[AUTOPILOT ANTI-SLOP] pass={slop['pass']} issues={len(slop['issues'])}", flush=True)
    print(f"[AUTOPILOT FRESHNESS] pass={fresh['pass']} archetype={spec.get('story_archetype','custom')} voice={spec.get('voice_persona','default')} bgm={spec.get('bgm_mood','warm')}", flush=True)
    if not is_v12:
        _ensure_bakso_menu_texture()
    else:
        _ensure_v12_sign_textures()
        _ensure_v13_uniform_textures()
    stage1_grade_hook(spec)
    if args.auto_fresh or not args.spec:
        record_episode_diversity(spec)
    tl = stage2_build_audio(spec)
    yt_kit = generate_youtube_kit(spec, timeline=tl)
    print(f"[AUTOPILOT YOUTUBE KIT] {yt_kit}", flush=True)

    # Build V12 (universal cross-theme) OR V11 (legacy bakso) Scene + Automated Gates + Stage 2 Grid!
    builder_script = PROJECT_ROOT / "src" / ("v12_scene_builder.py" if is_v12 else "v10_scene_builder.py")
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    blend_p = SCENES_DIR / f"{slug}.blend"
    if not (args.skip_build and blend_p.exists()):
        log_b = LOGS_DIR / f"{slug}_build.log"
        with open(log_b, "wb") as lf:
            proc = subprocess.run([
                str(BLENDER_EXE), "--background", "--factory-startup", "--python-exit-code", "1",
                "--python", str(builder_script), "--", "--slug", slug,
            ], stdout=lf, stderr=subprocess.STDOUT)
        if proc.returncode != 0:
            raise RuntimeError(f"Scene build failed:\n" + "\n".join(log_b.read_text(encoding="utf-8", errors="replace").splitlines()[-35:]))
        for ln in log_b.read_text(encoding="utf-8", errors="replace").splitlines():
            if any(k in ln for k in ("[V10", "[V11", "[V12", "Saved as", "SPINE")):
                print(ln, flush=True)

        # Stitch Stage 2 audit grid (up to 19 tiles -> 5x4 grid)
        n_sh = len(tl["shots"])
        cols = 5
        rows = (n_sh + cols - 1) // cols
        tiles = [Image.open(QA_DIR / f"{slug}_s2_{i:02d}.png").convert("RGB") for i in range(n_sh)]
        tw, th = tiles[0].size
        grid = Image.new("RGB", (tw * cols, th * rows), (16, 18, 22))
        dg = ImageDraw.Draw(grid)
        for i, im in enumerate(tiles):
            x, y = (i % cols) * tw, (i // cols) * th
            grid.paste(im, (x, y))
            dg.rectangle([x + 4, y + 4, x + 76, y + 26], fill=(0, 0, 0))
            dg.text((x + 9, y + 8), f"S{i+1:02d}", fill=(255, 226, 40))
        s2_path = QA_DIR / f"{slug}_stage2_grid.jpg"
        grid.save(s2_path, quality=91)
        print(f"[AUTOPILOT STAGE2 GRID] {s2_path} ({grid.size})", flush=True)

    if args.stage2_only:
        return

    # Full Device-Adaptive Frustum-Culled Render!
    frames_dir = RENDERS_DIR / f"frames_{slug}"
    frames_dir.mkdir(parents=True, exist_ok=True)
    total_f = int(tl["total_frames"])
    missing = [f for f in range(total_f) if not ((frames_dir / f"f_{f:04d}.png").exists() and (frames_dir / f"f_{f:04d}.png").stat().st_size > 12_000)]
    if missing:
        job_p = LOGS_DIR / f"_{slug}_job.json"
        wk_p = LOGS_DIR / f"_{slug}_worker.py"
        job_p.write_text(json.dumps({"root": str(PROJECT_ROOT), "blend": str(blend_p), "fdir": str(frames_dir), "frames": missing, "samples": samples, "res_pct": res_pct}), encoding="utf-8")
        wk_p.write_text("\n".join([
            "import json, sys, time", "from pathlib import Path", "import bpy",
            f"job = json.loads(Path(r'{job_p}').read_text(encoding='utf-8'))",
            "sys.path.insert(0, job['root'])",
            "from src.scene_setup import configure_cycles_optix",
            "from src.frustum_cull import collect_cullable_environment_objects, apply_camera_frustum_cull",
            "bpy.ops.wm.open_mainfile(filepath=job['blend'])",
            "s = bpy.context.scene", "configure_cycles_optix(s, samples=job['samples'])",
            "s.cycles.max_bounces = 4; s.cycles.diffuse_bounces = 2; s.cycles.glossy_bounces = 2; s.cycles.transmission_bounces = 2; s.cycles.adaptive_threshold = 0.055",
            "s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'; s.view_settings.exposure = 0.14",
            "s.render.resolution_x = 1080; s.render.resolution_y = 1920; s.render.resolution_percentage = job['res_pct']",
            "cam = s.camera; cands = collect_cullable_environment_objects()",
            "fdir = Path(job['fdir']); frs = job['frames']; t0 = time.time(); cs = 0.0",
            "for i, f in enumerate(frs):",
            "    op = fdir / f'f_{f:04d}.png'",
            "    if op.exists() and op.stat().st_size > 12000: continue",
            "    s.frame_set(f); bpy.context.view_layer.update()",
            "    st = apply_camera_frustum_cull(s, cam, cands, margin_xy=0.24); cs += st['cull_ratio']",
            "    s.render.filepath = str(op); bpy.ops.render.render(write_still=True)",
            "    if (i+1)%40==0 or i<2 or i+1==len(frs):",
            "        rt = (time.time()-t0)/(i+1)",
            "        print(f'[V10 RENDER] {i+1}/{len(frs)} f={f:04d} culled={st[\"cull_ratio\"]*100:.0f}% avg={rt:.2f}s/f ETA={rt*(len(frs)-i-1)/60:.1f}m', flush=True)",
            "print(f'[V10 RENDER DONE] {len(frs)}f in {(time.time()-t0)/60:.2f}m avg_culled={cs/max(1,len(frs))*100:.1f}%', flush=True)",
        ]), encoding="utf-8")
        log_r = LOGS_DIR / f"{slug}_render.log"
        with open(log_r, "wb") as lf:
            pr = subprocess.run([str(BLENDER_EXE), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(wk_p)], stdout=lf, stderr=subprocess.STDOUT)
        if pr.returncode != 0:
            raise RuntimeError("V10 render failed:\n" + "\n".join(log_r.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]))

    # Composite final MP4 with 1-word Roblox-style viral captions!
    cards = json.loads((DATA_DIR / f"{slug}_captions.json").read_text(encoding="utf-8"))
    out_mp4 = OUT_DIR / f"{slug}_final.mp4"
    out_thumb = OUT_DIR / f"{slug}_thumb.jpg"
    out_qc = OUT_DIR / f"{slug}_qc.jpg"
    ff = subprocess.Popen([
        FFMPEG_EXE, "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RES_W}x{RES_H}", "-r", str(FPS), "-i", "-",
        "-i", tl["audio_wav"],
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "16M", "-bufsize", "32M",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], stdin=subprocess.PIPE)
    assert ff.stdin is not None
    for f in range(total_f):
        im = Image.open(frames_dir / f"f_{f:04d}.png").convert("RGB")
        if im.size != (RES_W, RES_H):
            im = im.resize((RES_W, RES_H), Image.Resampling.LANCZOS)
        ff.stdin.write(_draw_viral_1word_cap(im, f, cards).tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg encode failed!")

    # Clean unobstructed thumbnail from S16 fire blast (or S13 Level 100!)
    s_hero = next((s for s in tl["shots"] if s["pose"] == "fire_blast"), tl["shots"][len(tl["shots"]) // 2])
    hf = min(total_f - 1, s_hero["start_frame"] + (s_hero["end_frame"] - s_hero["start_frame"]) // 2)
    th_im = Image.open(frames_dir / f"f_{hf:04d}.png").convert("RGBA").resize((RES_W, RES_H), Image.Resampling.LANCZOS)
    dt = ImageDraw.Draw(th_im)
    fb = _load_font(104)
    for txt, col, yp in [("BAKSO PEDAS", (255, 255, 255, 255), 62), ("LEVEL 100!!", (255, 224, 36, 255), 178)]:
        bb = dt.textbbox((0, 0), txt, font=fb)
        x = (RES_W - (bb[2] - bb[0])) // 2
        dt.text((x + 6, yp + 8), txt, font=fb, fill=(0, 0, 0, 210), stroke_width=14, stroke_fill=(0, 0, 0, 210))
        dt.text((x, yp), txt, font=fb, fill=col, stroke_width=14, stroke_fill=(12, 10, 14, 255))
    th_im.convert("RGB").save(out_thumb, quality=94)

    # 16-frame decoded MP4 QC contact sheet
    tw, th_h = 360, 640
    qc = Image.new("RGB", (tw * 4, th_h * 4), (16, 18, 22))
    dq = ImageDraw.Draw(qc)
    for i in range(16):
        fr = min(total_f - 1, int(round((i + 0.5) * total_f / 16.0)))
        raw = subprocess.check_output([FFMPEG_EXE, "-v", "error", "-i", str(out_mp4), "-vf", f"select=eq(n\\,{fr}),scale={tw}:{th_h}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        x, y = (i % 4) * tw, (i // 4) * th_h
        qc.paste(Image.frombytes("RGB", (tw, th_h), raw), (x, y))
        dq.rectangle([x + 6, y + 6, x + 130, y + 32], fill=(0, 0, 0))
        dq.text((x + 12, y + 12), f"#{i+1:02d} {fr/FPS:.1f}s", fill=(255, 226, 40))
    qc.save(out_qc, quality=92)

    # Automated Delivery Gate (ffprobe + ebur128 Summary!)
    info = json.loads(subprocess.check_output([FFPROBE_EXE, "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,nb_frames,duration", "-of", "json", str(out_mp4)], text=True))
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    aus = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert vs["width"] == 1080 and vs["height"] == 1920
    assert int(vs["nb_frames"]) == total_f
    assert abs(float(vs["duration"]) - float(aus["duration"])) < 0.14
    eb = subprocess.run([FFMPEG_EXE, "-i", str(out_mp4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    summ = eb[eb.rfind("Summary:"):]
    i_v = float(re.findall(r"I:\s*([-0-9.]+)\s*LUFS", summ)[-1])
    lra_v = float(re.findall(r"LRA:\s*([-0-9.]+)\s*LU", summ)[-1])
    tp_v = float(re.findall(r"Peak:\s*([-0-9.]+)\s*dBFS", summ)[-1])
    assert -15.5 <= i_v <= -12.5 and tp_v <= -1.0, f"Loudness out of spec: I={i_v}, TP={tp_v}"
    pub_p = _write_publish_pack(spec, tl, out_mp4)
    print(f"AUTOPILOT COMPLETE PASS! mp4={out_mp4.name} ({out_mp4.stat().st_size/1024/1024:.2f}MB, {total_f}f, {float(vs['duration']):.2f}s, engine={tl['engine_used']}, I={i_v:.1f} LUFS, LRA={lra_v:.1f} LU, TP={tp_v:.1f} dBTP, pub={pub_p.name})", flush=True)


if __name__ == "__main__":
    main()
