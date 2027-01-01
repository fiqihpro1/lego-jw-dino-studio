"""V14 upload kit: title, description with chapters, tags, pinned comment and cover for the finished video."""
from __future__ import annotations

import json
from pathlib import Path

from . import assemble
from .cast_db import nama


def write(story, plan, tl, wd, frames_dir):
    d = Path(wd) / "kit_youtube"
    d.mkdir(exist_ok=True)
    yt = story.get("youtube", {})
    who = []
    for s in plan["shots"]:
        for c in s["cast"]:
            n = nama(c)
            if n not in who and n not in ("Pengunjung", "Penjaga"):
                who.append(n)
    chap = []
    for s in story["adegan"]:
        if s.get("bab"):
            t = int(tl["scenes"][s["id"]]["t0"]) if chap else 0
            chap.append(f"{t // 60:02d}:{t % 60:02d} {s['bab']}")
    first = " ".join(s["kata"] for s in story["adegan"][:2] if s.get("kata"))
    desc = [yt.get("deskripsi", first), ""]
    if len(chap) >= 3:
        desc += ["Bab:"] + chap + [""]
    desc += ["Tokoh: " + ", ".join(who) + ".", "", "Cerita, tokoh, dan dunia Pulau Brik adalah karya orisinal. Animasi dibuat di Blender, musik dan efek suara disintesis sendiri.", ""]
    tags = yt.get("tag", ["dinosaurus", "animasi 3d", "cerita dinosaurus", "pulau brik", "raptor", "t-rex", "cerita anak", "animasi lucu"])
    desc.append(" ".join("#" + t.replace(" ", "").replace("-", "") for t in tags[:3] + (["shorts"] if plan["format"] == "short" else [])))
    (d / "judul.txt").write_text("\n".join([story["judul"]] + yt.get("judul_lain", [])), encoding="utf-8")
    (d / "deskripsi.txt").write_text("\n".join(desc), encoding="utf-8")
    (d / "tag.txt").write_text(", ".join(tags), encoding="utf-8")
    (d / "komentar_sematan.txt").write_text(yt.get("komentar", "Menurut kalian, siapa yang paling berani di cerita ini?"), encoding="utf-8")
    cov = yt.get("sampul", {})
    sh = next((s for s in plan["shots"] if s["id"] == cov.get("shot")), plan["shots"][0])
    n = int(sh["f0"] + (sh["f1"] - sh["f0"]) * float(cov.get("posisi", .5)))
    if (Path(frames_dir) / f"f_{n:05d}.jpg").exists():
        assemble.thumbnail(frames_dir, plan, n, cov.get("teks", story["judul"]), d / "sampul.jpg", cov.get("y"))
    (d / "info.json").write_text(json.dumps(dict(durasi=round(plan["frames"] / plan["fps"], 1), format=plan["format"], ukuran=[plan["w"], plan["h"]], shot=len(plan["shots"]), tokoh=who), ensure_ascii=False, indent=1), encoding="utf-8")
    return d
