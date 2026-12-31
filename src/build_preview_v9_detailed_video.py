"""Compose 4-Shot V9 Detailed-V5 + RicksClips Preview MP4, Side-by-Side V8-vs-V9 Video & Comparison Sheet."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RICKS_ROOT = PROJECT_ROOT.parent / "ricksclips-1to1-studio"
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import AUDIO_DIR, DATA_DIR, FPS, OUT_DIR, RENDERS_DIR
from src.render_and_composite import render_subtitle_overlay_png

V8_FRAMES = RENDERS_DIR / "frames_v8"
V9_FRAMES = RENDERS_DIR / "preview_v9d_ricks"
PREVIEW_SHOTS = ("S01_GateEstablish", "S04_TinyArmsFail", "S10_ImpactRangerCOD", "S12_BukitRisesYawn")
W, H = 540, 960

LEAD_FN = {"di", "ke", "si", "yg", "ini", "itu", "tak", "ada", "dan", "pun", "cuma", "lagi", "tapi", "loh", "eh", "pas", "jadi", "buat", "satu"}
HI_WORDS = {"JURASSIC", "PARK...", "REXY!", "LOH?!", "DUA", "JARI?!", "BRAK!", "COD!", "PAKET", "BUKIT-SAURUS!", "TERNYATA"}


def _load_ricks_font(size: int) -> ImageFont.FreeTypeFont:
    for cand in (RICKS_ROOT / "assets" / "fonts" / "Montserrat-ExtraBold.ttf", Path(r"C:\Windows\Fonts\ariblk.ttf")):
        if cand.exists():
            return ImageFont.truetype(str(cand), size)
    return ImageFont.load_default()


def _build_cards(text: str, f0_out: int, n_frames: int) -> list[dict]:
    words = text.strip().upper().split()
    groups: list[str] = []
    i = 0
    while i < len(words):
        w = words[i]
        cw = re.sub(r"[.,!?;:]+$", "", w).lower()
        if i + 1 < len(words) and cw in LEAD_FN and len(w) + 1 + len(words[i + 1]) <= 13:
            groups.append(f"{w} {words[i + 1]}")
            i += 2
        else:
            groups.append(w)
            i += 1
    weights = [max(1, len(g.replace(" ", ""))) for g in groups]
    tot = sum(weights)
    cards, cur = [], f0_out
    for gi, (g, wt) in enumerate(zip(groups, weights)):
        sp = max(8, int(round(n_frames * wt / tot)))
        en = f0_out + n_frames if gi == len(groups) - 1 else min(f0_out + n_frames, cur + sp)
        cards.append({"text": g, "f0": cur, "f1": en})
        cur = en
    return cards


def _draw_cap(img: Image.Image, out_idx: int, cards: list[dict], base_size: int = 56) -> Image.Image:
    act = next((c for c in cards if c["f0"] <= out_idx < c["f1"]), None)
    if not act:
        return img
    age = out_idx - act["f0"]
    pop = 1.13 - 0.13 * min(1.0, age / 3.0) if age < 3 else 1.0
    txt = act["text"]
    toks = {re.sub(r"[^A-Z0-9?!.\-]", "", t) for t in txt.split()}
    col = (255, 226, 36, 255) if any(t in HI_WORDS for t in toks) else (254, 254, 254, 255)
    font = _load_ricks_font(int(round(base_size * pop)))
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx, cy = img.size[0] // 2, int(img.size[1] * 0.695)
    sw = max(4, int(round(8 * pop)))
    d.text((cx, cy + 5), txt, fill=(10, 8, 16, 180), font=font, anchor="mm", stroke_width=sw, stroke_fill=(10, 8, 16, 180))
    d.text((cx, cy), txt, fill=col, font=font, anchor="mm", stroke_width=sw, stroke_fill=(20, 16, 24, 255))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def _draw_tag(img: Image.Image, label: str, bg: tuple[int, int, int, int]) -> Image.Image:
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    font = _load_ricks_font(20)
    bb = d.textbbox((0, 0), label, font=font)
    d.rounded_rectangle([14, 14, 14 + (bb[2] - bb[0]) + 24, 14 + (bb[3] - bb[1]) + 16], radius=10, fill=bg)
    d.text((26, 21), label, font=font, fill=(255, 255, 255, 255))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr, nch = wf.getframerate(), wf.getnchannels()
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    return (np.stack([pcm, pcm], axis=1) if nch == 1 else pcm.reshape(-1, nch)[:, :2]), sr


def _write_wav(path: Path, data: np.ndarray, sr: int) -> None:
    pcm = (np.clip(data, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(pcm.tobytes())


def _add_st(buf: np.ndarray, mono: np.ndarray, s_i: int, pan: float = 0.0) -> None:
    th = (np.clip(pan, -1.0, 1.0) + 1.0) * np.pi * 0.25
    lg, rg = np.cos(th) * np.sqrt(2.0), np.sin(th) * np.sqrt(2.0)
    a, b = max(0, s_i), min(buf.shape[0], s_i + len(mono))
    if b > a:
        sl = mono[a - s_i: b - s_i]
        buf[a:b, 0] += sl * lg
        buf[a:b, 1] += sl * rg


def _build_audio(shots: dict) -> Path:
    src, sr = _read_wav(AUDIO_DIR / "master_mix_v6.wav")
    rng = np.random.default_rng(7)
    chunks = []
    for sid in PREVIEW_SHOTS:
        sh = shots[sid]
        a = int(round((sh["start_frame"] / float(FPS)) * sr))
        b = int(round((sh["end_frame"] / float(FPS)) * sr))
        seg = src[a:b].copy()
        n = seg.shape[0]
        t = np.arange(n, dtype=np.float32) / float(sr)
        breeze = np.convolve(rng.standard_normal(n).astype(np.float32), np.ones(28, dtype=np.float32) / 28.0, mode="same")
        breeze *= (0.017 + 0.007 * np.sin(2.0 * np.pi * 0.45 * t))
        seg[:, 0] += breeze * 0.92
        seg[:, 1] += np.roll(breeze, 310) * 1.04
        for bt, pan, fb in ((0.45, -0.55, 2450.0), (1.90, 0.60, 2820.0)):
            if bt + 0.14 < n / float(sr):
                bn = int(0.11 * sr); tt = np.arange(bn, dtype=np.float32) / float(sr)
                _add_st(seg, np.sin(2 * np.pi * (fb + 520 * np.sin(tt * 28)) * tt) * np.sin(np.pi * tt / 0.11) * 0.016, int(bt * sr), pan)
        if sid == "S01_GateEstablish":
            for sf, pan in ((12, -0.25), (30, 0.20), (48, -0.05)):
                sn = int(0.24 * sr); tt = np.arange(sn, dtype=np.float32) / float(sr)
                _add_st(seg, np.sin(2 * np.pi * (78 * np.exp(-tt * 14) + 36) * tt) * np.exp(-tt * 12) * 0.22, int(sf / FPS * sr), pan)
        elif sid == "S04_TinyArmsFail":
            for sf, pan in ((34, -0.35), (56, -0.20)):
                sn = int(0.20 * sr); tt = np.arange(sn, dtype=np.float32) / float(sr)
                _add_st(seg, np.sin(2 * np.pi * (86 * np.exp(-tt * 16) + 42) * tt) * np.exp(-tt * 14) * 0.18, int(sf / FPS * sr), pan)
        elif sid == "S10_ImpactRangerCOD":
            in_n = int(0.32 * sr); tt = np.arange(in_n, dtype=np.float32) / float(sr)
            _add_st(seg, np.sin(2 * np.pi * (105 * np.exp(-tt * 12) + 34) * tt) * np.exp(-tt * 8.5) * 0.28, 0, 0.16)
            if int(0.46 * sr) < n:
                seg[int(0.24 * sr):int(0.46 * sr)] *= 0.62
        elif sid == "S12_BukitRisesYawn":
            rn = int(1.6 * sr); tt = np.arange(rn, dtype=np.float32) / float(sr)
            rumble = np.sin(2 * np.pi * (46 + 8 * np.sin(tt * 9)) * tt) * np.sin(np.pi * tt / 1.6) * 0.18
            _add_st(seg, rumble, int(0.15 * sr), 0.0)
        fn = min(int(0.015 * sr), n // 4)
        seg[:fn] *= np.linspace(0.0, 1.0, fn)[:, None]
        seg[-fn:] *= np.linspace(1.0, 0.0, fn)[:, None]
        chunks.append(seg)
    full = np.concatenate(chunks, axis=0)
    pk = float(np.max(np.abs(full))) or 1.0
    if pk > 0.89:
        full *= 0.89 / pk
    out_w = OUT_DIR / "_tmp_preview_v9d.wav"
    _write_wav(out_w, full, sr)
    return out_w


def _encode(out_mp4: Path, size: tuple[int, int], audio_wav: Path, frames: list[Image.Image]) -> None:
    proc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-",
        "-i", str(audio_wav), "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for im in frames:
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on {out_mp4}")


def main() -> None:
    tl = json.loads((DATA_DIR / "timeline_v6.json").read_text(encoding="utf-8"))
    subs = {s["shot_id"]: s for s in json.loads((DATA_DIR / "subtitles_v6.json").read_text(encoding="utf-8"))}
    shots = {s["shot_id"]: s for s in tl["shots"]}
    wav = _build_audio(shots)

    v8_ovs = {sid: render_subtitle_overlay_png(subs[sid]).resize((W, H), Image.Resampling.LANCZOS) for sid in PREVIEW_SHOTS}
    cards, seq, oi = [], [], 0
    for sid in PREVIEW_SHOTS:
        f0, f1 = shots[sid]["start_frame"], shots[sid]["end_frame"]
        cards.extend(_build_cards(subs[sid]["text"], oi, f1 - f0))
        for gf in range(f0, f1):
            seq.append((sid, gf, oi)); oi += 1

    v9_list, sbs_list = [], []
    for sid, gf, idx in seq:
        im8 = Image.open(V8_FRAMES / f"f_{gf:04d}.png").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        im8 = Image.alpha_composite(im8.convert("RGBA"), v8_ovs[sid]).convert("RGB")
        im9 = Image.open(V9_FRAMES / f"f_{gf:04d}.png").convert("RGB")
        if im9.size != (W, H):
            im9 = im9.resize((W, H), Image.Resampling.LANCZOS)
        im9 = _draw_cap(im9, idx, cards)
        v9_list.append(im9)
        sbs = Image.new("RGB", (W * 2, H), (14, 16, 20))
        sbs.paste(_draw_tag(im8, "V8 LAMA", (44, 48, 58, 215)), (0, 0))
        sbs.paste(_draw_tag(im9, "V9 V5+ DETAIL & RICKSCLIPS", (22, 134, 62, 232)), (W, 0))
        sbs_list.append(sbs)

    mp4_solo = OUT_DIR / "preview_v9_detailed_ricks.mp4"
    mp4_sbs = OUT_DIR / "preview_v9_detailed_side_by_side.mp4"
    _encode(mp4_solo, (W, H), wav, v9_list)
    _encode(mp4_sbs, (W * 2, H), wav, sbs_list)

    picks = [34, 67 + 26, 67 + 84 + 12, 67 + 84 + 54, 67 + 84 + 91 + 56]
    sheet = Image.new("RGB", (W * 2, H * len(picks)), (14, 16, 20))
    for ri, pi in enumerate(picks):
        sheet.paste(sbs_list[pi], (0, ri * H))
    sheet_p = OUT_DIR / "preview_v9_detailed_sheet.jpg"
    sheet.resize((900, 4000), Image.Resampling.LANCZOS).save(sheet_p, quality=92)

    print(f"V9D PREVIEW OK: {len(seq)} frames ({len(seq)/FPS:.2f}s)")
    print(f"  SOLO  : {mp4_solo}")
    print(f"  SBS   : {mp4_sbs}")
    print(f"  SHEET : {sheet_p}")
    proc = subprocess.run([sys.executable, str(RICKS_ROOT / "checkers" / "still_frame.py"), str(mp4_solo)], capture_output=True, text=True)
    print(f"\n[still_frame.py exit={proc.returncode}]\n{(proc.stdout + proc.stderr).strip()}")


if __name__ == "__main__":
    main()
