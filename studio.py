#!/usr/bin/env python3
"""Pulau Brik Studio V14: cerita dinosaurus banyak karakter, short 9:16 dan video panjang 16:9.

  python studio.py daftar                         tokoh, lokasi, aksi, dan gerakan kamera yang tersedia
  python studio.py baru judul_cerita --format short   kerangka cerita baru
  python studio.py cek    stories/v14/cerita.json     audit naskah, suara, gerakan, dan kamera (tanpa render)
  python studio.py lembar stories/v14/cerita.json     satu gambar per shot dalam satu lembar
  python studio.py render stories/v14/cerita.json     video jadi lengkap dengan suara, teks, dan kit YouTube
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)


def cmd_daftar(a):
    from src.v14 import spec
    from src.v14.audio import MOOD, VOICES
    from src.v14.cast_db import DINOS, MOODS, PEOPLE
    print("DINOSAURUS"), [print(f"  {k:11s}{d['nama']:10s} {d['jenis']:8s} angka {d['angka']}") for k, d in DINOS.items()]
    print("MANUSIA"), [print(f"  {k:11s}{p['nama']:15s} {p['peran']}") for k, p in PEOPLE.items() if not k.startswith("tamu")]
    print("  tamu1..tamu12  pengunjung dengan baju dan rambut berbeda")
    print("LOKASI     alun, kandang, lab, jalan, hutan, lobi, sarang, kontrol, dermaga   (tambahkan @siang @senja @malam @hujan @fajar)")
    print("MOOD       " + ", ".join(MOODS))
    print("AKSI       " + ", ".join(sorted(spec.ACTIONS)))
    print("KEJADIAN   " + ", ".join(sorted(spec.SET_EVENTS)))
    print("KAMERA     ukuran " + ", ".join(spec.SIZES) + " | gerak " + ", ".join(spec.MOVES))
    print("LAMPU      " + ", ".join(sorted(spec.LIGHTS)))
    print("MUSIK      " + ", ".join(MOOD))
    print("SUARA      " + ", ".join(k for k in VOICES["id"] if k != "_"))


def cmd_baru(a):
    dst = ROOT / "stories" / "v14" / f"{a.slug}.json"
    if dst.exists():
        sys.exit(f"{dst} sudah ada, pilih nama lain")
    short = a.format == "short"
    ex = {
        "slug": a.slug, "judul": a.judul or a.slug.replace("_", " ").title(), "format": a.format, "bahasa": "id",
        "adegan": [
            {"id": "a1", "siapa": "piko", "kata": "Tulis hook di sini, maksimal sembilan kata.", "musik": "kejar", "set": "jalan@malam", "bab": "Pembuka", "shot": [
                {"cam": {"on": "piko", "size": "MS", "az": 16, "el": -3, "move": "ikut"}, "cast": {"piko": {"at": [0, 8], "dir": 180, "speed": 4.4, "mood": "takut"}, "momo": {"at": [-1.3, 17], "dir": 180, "speed": 4.6, "mood": "marah"}}}]},
            {"id": "a2", "siapa": "piko", "kata": "Lanjutkan ceritanya di kalimat kedua.", "musik": "ceria", "set": "kandang@siang", "bab": "Kandang raptor", "shot": [
                {"cam": {"on": ["bara", "zila"], "size": "MS", "az": 10, "el": 4, "move": "orbit"}, "cast": {"bara": {"at": [-.5, 1.5], "dir": 175, "do": ["bangga"], "mood": "sinis"}, "zila": {"at": [.7, 2.2], "dir": 185, "do": ["ngakak"], "mood": "ngakak"}}}]}]}
    from src.v14 import spec
    spec.save(ex, dst)
    print(f"Kerangka {'short' if short else 'panjang'} dibuat: {dst}\nPanduan isi: docs/v14/FORMAT_CERITA.md")


def _plan(a):
    from src.v14 import pipeline as pl
    c, n = pl.prepare()
    if n:
        print(f"TEKSTUR {n} gambar baru dilukis")
    return pl, pl.make_plan(a.cerita, a.fps)


def cmd_cek(a):
    pl, (story, plan, tl, clips, wd) = _plan(a)
    bad = pl.check(wd, plan, a.paralel)
    print(f"AUDIT {len(plan['shots'])} shot: " + ("semua bergerak dan terbingkai" if not bad else f"{len(bad)} catatan"))
    for b in bad:
        print("  -", b)
    return bad


def cmd_lembar(a):
    pl, (story, plan, tl, clips, wd) = _plan(a)
    ids = set(a.shot.split(",")) if a.shot else None
    sh = [s for s in plan["shots"] if not ids or s["id"] in ids]
    fr = [(int(s["f0"] + (s["f1"] - s["f0"]) * a.posisi), s["id"]) for s in sh]
    keys = [k for k in pl.set_keys(plan) if any(f"{s['set']}@{s['waktu']}" == k for s in sh)]
    for key, rc, log in pl.run_sets(wd, keys, "stills", wd / "lembar", a.paralel, frames=[f for f, _ in fr], scale=50, samples=20, blur=False, force=True, device=a.device):
        for l in log:
            if l.startswith("MASALAH") or "Error" in l or rc:
                print("  ", l)
    short = plan["format"] == "short"
    print("LEMBAR", pl.sheet(wd, plan, fr, wd / "lembar", wd / "lembar.jpg", 10 if short else 5, 190 if short else 380))


def cmd_render(a):
    from src.v14 import assemble
    t0 = time.time()
    pl, (story, plan, tl, clips, wd) = _plan(a)
    fr = wd / f"frame_{a.kualitas}"
    sig = wd / f"frame_{a.kualitas}.plan"
    now = json.dumps(plan["shots"], sort_keys=True)
    if sig.exists() and sig.read_text(encoding="utf-8") != now and fr.exists() and not a.lanjutkan:
        old = {s["id"]: s for s in json.loads(sig.read_text(encoding="utf-8"))}
        keep = {f for s in plan["shots"] if old.get(s["id"]) == s for f in range(s["f0"], s["f1"] + 1)}
        gone = [p for p in fr.glob("f_*.jpg") if int(p.stem[2:]) not in keep]
        for p in gone:
            p.unlink()
        print(f"Cerita berubah: {len(gone)} frame lama dibuang, {len(keep)} frame dipakai lagi")
    bad = [] if a.tanpa_cek else pl.check(wd, plan, a.paralel + 1)
    for b in bad:
        print("  catatan:", b)
    fr.mkdir(parents=True, exist_ok=True)
    sig.write_text(now, encoding="utf-8")
    pl.render_frames(wd, plan, fr, a.paralel, device=a.device, **pl.QUALITY[a.kualitas])
    for b in assemble.check_frames(fr, plan):
        print("  periksa:", b)
    mp4 = pl.finish(story, plan, tl, clips, wd, fr)
    print(f"SELESAI {mp4} ({mp4.stat().st_size / 1e6:.1f} MB) dalam {(time.time() - t0) / 60:.1f} menit")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("daftar").set_defaults(fn=cmd_daftar)
    b = sub.add_parser("baru"); b.add_argument("slug"); b.add_argument("--judul"); b.add_argument("--format", choices=("short", "long"), default="short"); b.set_defaults(fn=cmd_baru)
    for nm, fn in (("cek", cmd_cek), ("lembar", cmd_lembar), ("render", cmd_render)):
        p = sub.add_parser(nm)
        p.add_argument("cerita"); p.add_argument("--fps", type=int, default=30); p.add_argument("--paralel", type=int, default=2); p.add_argument("--device", default="auto")
        if nm == "lembar":
            p.add_argument("--shot"); p.add_argument("--posisi", type=float, default=.55)
        if nm == "render":
            p.add_argument("--kualitas", choices=("kilat", "preview", "tinggi", "maks"), default="tinggi"); p.add_argument("--tanpa-cek", action="store_true"); p.add_argument("--lanjutkan", action="store_true", help="pakai semua frame lama walau cerita berubah")
        p.set_defaults(fn=fn)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
