"""Compose V9 RicksClips Preview MP4, Side-by-Side V8-vs-V9 Video, Before/After Sheet & Checker Audit."""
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
V9_FRAMES = RENDERS_DIR / "preview_v9_ricks"
PREVIEW_SHOTS = ("S01_GateEstablish", "S04_TinyArmsFail", "S10_ImpactRangerCOD")
W, H = 540, 960

LEAD_FN = {
    "di", "ke", "si", "yg", "ini", "itu", "tak", "ada", "dan", "pun",
    "cuma", "lagi", "tapi", "loh", "eh", "pas", "jadi", "buat", "satu",
}

HIGHLIGHT_WORDS = {
    "JURASSIC", "PARK...", "REXY!", "LOH?!", "DUA", "JARI?!", "BRAK!", "COD!", "PAKET",
}


def _load_ricks_font(size: int) -> ImageFont.FreeTypeFont:
    for cand in (
        RICKS_ROOT / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        Path(r"C:\Windows\Fonts\ariblk.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf"),
    ):
        if cand.exists():
            return ImageFont.truetype(str(cand), size)
    return ImageFont.load_default()


def _build_kinetic_cards(text: str, f0_out: int, n_frames: int) -> list[dict]:
    """Split shot caption into crisp RicksClips 1-2 word kinetic cards (using LEAD_FN pairing)."""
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
    tot_w = sum(weights)
    cards = []
    cursor = f0_out
    for gi, (g, wt) in enumerate(zip(groups, weights)):
        span = max(8, int(round(n_frames * wt / tot_w)))
        end = f0_out + n_frames if gi == len(groups) - 1 else min(f0_out + n_frames, cursor + span)
        cards.append({"text": g, "f0": cursor, "f1": end})
        cursor = end
    return cards


def _draw_ricks_caption(img: Image.Image, out_idx: int, cards: list[dict], base_size: int = 58) -> Image.Image:
    act = next((c for c in cards if c["f0"] <= out_idx < c["f1"]), None)
    if not act:
        return img
    age = out_idx - act["f0"]
    pop = 1.14 - 0.14 * min(1.0, age / 3.0) if age < 3 else 1.0
    txt = act["text"]
    clean_toks = {re.sub(r"[^A-Z0-9?!.]", "", t) for t in txt.split()}
    is_hi = any(t in HIGHLIGHT_WORDS for t in clean_toks)
    col = (255, 226, 36, 255) if is_hi else (254, 254, 254, 255)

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
    font = _load_ricks_font(22)
    bb = d.textbbox((0, 0), label, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.rounded_rectangle([16, 16, 16 + tw + 26, 16 + th + 18], radius=10, fill=bg)
    d.text((29, 24), label, font=font, fill=(255, 255, 255, 255))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def _read_wav_stereo(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    pcm = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if nch == 1:
        return np.stack([pcm, pcm], axis=1), sr
    return pcm.reshape(-1, nch)[:, :2], sr


def _write_wav_stereo(path: Path, data: np.ndarray, sr: int) -> None:
    clipped = np.clip(data, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _add_stereo(buf: np.ndarray, mono: np.ndarray, start_i: int, pan: float = 0.0, gain: float = 1.0) -> None:
    th = (np.clip(pan, -1.0, 1.0) + 1.0) * np.pi * 0.25
    l_g, r_g = np.cos(th) * np.sqrt(2.0) * gain, np.sin(th) * np.sqrt(2.0) * gain
    a, b = max(0, start_i), min(buf.shape[0], start_i + len(mono))
    if b > a:
        sl = mono[a - start_i: b - start_i]
        buf[a:b, 0] += sl * l_g
        buf[a:b, 1] += sl * r_g


def _build_audio_tracks(shots: dict) -> tuple[Path, Path]:
    src, sr = _read_wav_stereo(AUDIO_DIR / "master_mix_v6.wav")
    v8_chunks, v9_chunks = [], []
    rng = np.random.default_rng(42)

    for sid in PREVIEW_SHOTS:
        sh = shots[sid]
        a = int(round((sh["start_frame"] / float(FPS)) * sr))
        b = int(round((sh["end_frame"] / float(FPS)) * sr))
        seg = src[a:b].copy()
        n = seg.shape[0]
        v8_chunks.append(seg)

        # RicksClips living-world upgrade: subtle jungle breeze + stereo birds + synced stomps + impact punch!
        seg9 = seg.copy()
        t = np.arange(n, dtype=np.float32) / float(sr)

        # Soft tropical breeze (moving-average pink-ish noise bed)
        wn = rng.standard_normal(n).astype(np.float32)
        k = 28
        breeze = np.convolve(wn, np.ones(k, dtype=np.float32) / k, mode="same")
        breeze *= (0.018 + 0.008 * np.sin(2.0 * np.pi * 0.45 * t))
        seg9[:, 0] += breeze * 0.92
        seg9[:, 1] += np.roll(breeze, 310) * 1.05

        # Gentle distant jungle bird chirps (panned left/right)
        for bt, pan, f0_b in ((0.45, -0.55, 2450.0), (1.85, 0.62, 2850.0)):
            if bt + 0.14 < n / float(sr):
                bn = int(0.11 * sr)
                tt = np.arange(bn, dtype=np.float32) / float(sr)
                chirp = np.sin(2.0 * np.pi * (f0_b + 550.0 * np.sin(tt * 28.0)) * tt) * np.sin(np.pi * tt / 0.11) * 0.018
                _add_stereo(seg9, chirp, int(bt * sr), pan=pan)

        if sid == "S01_GateEstablish":
            # Synced heavy Rexy stereo stomps matching Yutapon dust puffs (f+14, f+32, f+50)
            for sf, pan in ((14, -0.25), (32, 0.20), (50, -0.05)):
                sn = int(0.24 * sr)
                tt = np.arange(sn, dtype=np.float32) / float(sr)
                thump = np.sin(2.0 * np.pi * (78.0 * np.exp(-tt * 14.0) + 36.0) * tt) * np.exp(-tt * 12.0) * 0.24
                _add_stereo(seg9, thump, int((sf / float(FPS)) * sr), pan=pan)

        elif sid == "S04_TinyArmsFail":
            # Synced frustrated foot stomps (f+14, f+44)
            for sf, pan in ((14, -0.35), (44, -0.25)):
                sn = int(0.20 * sr)
                tt = np.arange(sn, dtype=np.float32) / float(sr)
                thump = np.sin(2.0 * np.pi * (86.0 * np.exp(-tt * 16.0) + 42.0) * tt) * np.exp(-tt * 14.0) * 0.19
                _add_stereo(seg9, thump, int((sf / float(FPS)) * sr), pan=pan)

        elif sid == "S10_ImpactRangerCOD":
            # Dramatic meteor crash punch + brief 0.22s anticipation dip before COD reveal pop!
            in_n = int(0.32 * sr)
            tt = np.arange(in_n, dtype=np.float32) / float(sr)
            boom = np.sin(2.0 * np.pi * (105.0 * np.exp(-tt * 12.0) + 34.0) * tt) * np.exp(-tt * 8.5) * 0.30
            _add_stereo(seg9, boom, 0, pan=0.18)
            dip_a, dip_b = int(0.24 * sr), int(0.46 * sr)
            if dip_b < n:
                seg9[dip_a:dip_b] *= 0.62
            pn = int(0.14 * sr)
            tp = np.arange(pn, dtype=np.float32) / float(sr)
            pop_s = np.sin(2.0 * np.pi * (420.0 + 480.0 * tp / 0.14) * tp) * np.exp(-tp * 18.0) * 0.12
            _add_stereo(seg9, pop_s, int(0.48 * sr), pan=0.28)

        # Tiny 15ms click-free fade at clip seams
        fn = min(int(0.015 * sr), n // 4)
        seg9[:fn] *= np.linspace(0.0, 1.0, fn)[:, None]
        seg9[-fn:] *= np.linspace(1.0, 0.0, fn)[:, None]
        v9_chunks.append(seg9)

    v8_audio = OUT_DIR / "_tmp_preview_v8.wav"
    v9_audio = OUT_DIR / "_tmp_preview_v9.wav"
    _write_wav_stereo(v8_audio, np.concatenate(v8_chunks, axis=0), sr)
    v9_full = np.concatenate(v9_chunks, axis=0)
    pk = float(np.max(np.abs(v9_full))) or 1.0
    if pk > 0.89:
        v9_full *= 0.89 / pk
    _write_wav_stereo(v9_audio, v9_full, sr)
    return v8_audio, v9_audio


def _pipe_encode(out_mp4: Path, size: tuple[int, int], audio_wav: Path, frames_iter) -> None:
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-",
        "-i", str(audio_wav),
        "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for im in frames_iter:
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg encode failed ({rc}) for {out_mp4}")


def main() -> None:
    tl = json.loads((DATA_DIR / "timeline_v6.json").read_text(encoding="utf-8"))
    subs = {s["shot_id"]: s for s in json.loads((DATA_DIR / "subtitles_v6.json").read_text(encoding="utf-8"))}
    shots = {s["shot_id"]: s for s in tl["shots"]}

    v8_wav, v9_wav = _build_audio_tracks(shots)

    # Prebuild static V8 subtitle overlays & kinetic V9 cards
    v8_sub_ovs = {sid: render_subtitle_overlay_png(subs[sid]).resize((W, H), Image.Resampling.LANCZOS) for sid in PREVIEW_SHOTS}
    v9_cards: list[dict] = []
    seq: list[tuple[str, int, int]] = []  # (shot_id, global_frame, out_idx)
    out_i = 0
    for sid in PREVIEW_SHOTS:
        f0, f1 = shots[sid]["start_frame"], shots[sid]["end_frame"]
        v9_cards.extend(_build_kinetic_cards(subs[sid]["text"], out_i, f1 - f0))
        for gf in range(f0, f1):
            seq.append((sid, gf, out_i))
            out_i += 1

    v8_frames_mem: list[Image.Image] = []
    v9_frames_mem: list[Image.Image] = []
    sbs_frames_mem: list[Image.Image] = []

    for sid, gf, oi in seq:
        im8 = Image.open(V8_FRAMES / f"f_{gf:04d}.png").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        im8_clean = Image.alpha_composite(im8.convert("RGBA"), v8_sub_ovs[sid]).convert("RGB")
        im9 = Image.open(V9_FRAMES / f"f_{gf:04d}.png").convert("RGB")
        if im9.size != (W, H):
            im9 = im9.resize((W, H), Image.Resampling.LANCZOS)
        im9_cap = _draw_ricks_caption(im9, oi, v9_cards)

        v8_frames_mem.append(im8_clean)
        v9_frames_mem.append(im9_cap)

        sbs = Image.new("RGB", (W * 2, H), (14, 16, 20))
        sbs.paste(_draw_tag(im8_clean, "V8 SAAT INI", (38, 42, 52, 210)), (0, 0))
        sbs.paste(_draw_tag(im9_cap, "V9 + RICKSCLIPS", (22, 134, 62, 230)), (W, 0))
        sbs_frames_mem.append(sbs)

    v8_mp4 = OUT_DIR / "_tmp_v8_3clips.mp4"
    v9_mp4 = OUT_DIR / "preview_v9_ricks_standalone.mp4"
    sbs_mp4 = OUT_DIR / "preview_v9_side_by_side.mp4"
    _pipe_encode(v8_mp4, (W, H), v8_wav, v8_frames_mem)
    _pipe_encode(v9_mp4, (W, H), v9_wav, v9_frames_mem)
    _pipe_encode(sbs_mp4, (W * 2, H), v9_wav, sbs_frames_mem)

    # Save crisp 3-row Before/After sheet (pick peak moment of each clip!)
    picks = [
        ("S01", 34),
        ("S04", 67 + 22),
        ("S10", 67 + 84 + 14),
    ]
    # Also add courier reveal row from S10!
    picks.append(("S10_COD", 67 + 84 + 54))
    row_w, row_h = W * 2, H
    sheet = Image.new("RGB", (row_w, row_h * len(picks)), (14, 16, 20))
    for ri, (lbl, idx) in enumerate(picks):
        sheet.paste(sbs_frames_mem[idx], (0, ri * row_h))
    sheet_p = OUT_DIR / "preview_v9_before_after.jpg"
    sheet.resize((900, 3200), Image.Resampling.LANCZOS).save(sheet_p, quality=92)

    print(f"PREVIEW COMPLETE: {len(seq)} frames ({len(seq)/FPS:.2f}s)")
    print(f"  STANDALONE : {v9_mp4}")
    print(f"  SIDEBYSIDE : {sbs_mp4}")
    print(f"  SHEET      : {sheet_p}")

    # Run RicksClips smooth_camera & still_frame checkers on BOTH exact same 3 clips!
    for label, mp4_p in (("V8_3CLIPS", v8_mp4), ("V9_RICKS_3CLIPS", v9_mp4)):
        print(f"\n=== CHECKER: {label} ===")
        for chk in ("smooth_camera.py", "still_frame.py"):
            proc = subprocess.run([sys.executable, str(RICKS_ROOT / "checkers" / chk), str(mp4_p)], capture_output=True, text=True)
            print(f"[{chk} exit={proc.returncode}]")
            print((proc.stdout + proc.stderr).strip())


if __name__ == "__main__":
    main()
