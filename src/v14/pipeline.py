"""V14 pipeline: story -> voice clock -> shot plan -> Blender (one process per location) -> video."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import audio, spec
from .prep import CACHE, prepare  # noqa: F401  (studio.py calls pipeline.prepare)

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out" / "v14"


def blender_exe():
    sys.path.insert(0, str(ROOT))
    from src.config import BLENDER_EXE
    return str(BLENDER_EXE)


def work_dir(slug):
    d = OUT / slug
    d.mkdir(parents=True, exist_ok=True)
    return d


def make_plan(story_path, fps=spec.FPS, quiet=False):
    """Audit the story, speak it, and turn it into a shot plan."""
    story = spec.load(story_path)
    err, warn = spec.audit_story(story)
    for w in warn:
        print("CATATAN", w)
    if err:
        raise spec.StoryError("; ".join(err))
    wd = work_dir(story["slug"])
    tl, clips = audio.timeline(story, CACHE / "suara", wd / "vo_sendiri")
    plan = spec.make_plan(story, tl, fps)
    (wd / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    (wd / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    if not quiet:
        n = len(plan["shots"])
        d = plan["frames"] / fps
        who = {c.split("#")[0] for s in plan["shots"] for c in s["cast"]}
        print(f"RENCANA {story['slug']}: {d:.1f} detik, {plan['frames']} frame, {n} shot (rata-rata {d / n:.2f}s), {len(who)} karakter, {len({s['set'] for s in plan['shots']})} lokasi")
    return story, plan, tl, clips, wd


def set_keys(plan):
    out = []
    for s in plan["shots"]:
        k = f"{s['set']}@{s['waktu']}"
        if k not in out:
            out.append(k)
    return out


def blender_job(wd, key, mode, out, **opt):
    """Run one location in its own Blender. Returns (key, return code, interesting log lines)."""
    jd = wd / "kerja"
    jd.mkdir(exist_ok=True)
    tag = f"{key.replace('@', '_')}_{mode}{opt.pop('suffix', '')}"
    job = dict(plan=str(wd / "plan.json"), cache=str(CACHE), out=str(out), report=str(wd / "laporan"), set=key, mode=mode, **opt)
    jp, lp = jd / f"{tag}.json", jd / f"{tag}.log"
    jp.write_text(json.dumps(job), encoding="utf-8")
    with open(lp, "w", encoding="utf-8", errors="replace") as log:
        rc = subprocess.run([blender_exe(), "-b", "--factory-startup", "-P", str(ROOT / "src" / "v14" / "bl_build.py"), "--", str(jp)], stdout=log, stderr=subprocess.STDOUT).returncode
    txt = lp.read_text(encoding="utf-8", errors="replace").splitlines()
    keep = [l for l in txt if l.startswith(("SET", "ANIM", "MASALAH", "DONE", "Traceback", "RuntimeError", "KeyError", "ValueError", "TypeError", "IndexError", "AttributeError", "NameError", "ZeroDivision")) or "Error:" in l and "HIPEW" not in l]
    if not any(l.startswith("DONE") for l in txt) and mode != "check":
        i = next((k for k, l in enumerate(txt) if l.startswith("Traceback")), None)
        keep += txt[i:i + 14] if i is not None else txt[-6:]
    elif any(l.startswith("Traceback") for l in txt):
        i = next(k for k, l in enumerate(txt) if l.startswith("Traceback"))
        keep += txt[i:i + 14]
    return key, rc, keep


def run_sets(wd, keys, mode, out, workers=3, **opt):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda k: blender_job(wd, k, mode, out, **dict(opt)), keys))


def sheet(wd, plan, frames, src, dst, cols=10, width=180, label=True):
    """Contact sheet: one tile per frame number."""
    from PIL import Image, ImageDraw
    asp = plan["h"] / plan["w"]
    h = int(width * asp)
    rows = (len(frames) + cols - 1) // cols
    im = Image.new("RGB", (cols * (width + 4), rows * (h + 4)), (18, 18, 22))
    d = ImageDraw.Draw(im)
    for i, (fr, lab) in enumerate(frames):
        p = Path(src) / f"f_{fr:05d}.jpg"
        x, y = (i % cols) * (width + 4), (i // cols) * (h + 4)
        if p.exists():
            im.paste(Image.open(p).convert("RGB").resize((width, h), Image.Resampling.LANCZOS), (x, y))
        if label:
            d.rectangle([x, y, x + 7 * len(lab) + 6, y + 13], fill=(0, 0, 0))
            d.text((x + 3, y + 1), lab, fill=(255, 226, 64))
    im.save(dst, quality=90)
    return dst


def reports(wd, plan):
    out = []
    for k in set_keys(plan):
        p = wd / "laporan" / f"qa_{k.replace('@', '_')}.json"
        if p.exists():
            out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


# ------------------------------------------------------------------ full render
def check(wd, plan, workers=3):
    """Build and animate every location without rendering. Returns the list of problems."""
    bad = []
    for key, rc, log in run_sets(wd, set_keys(plan), "check", wd / "cek", workers):
        bad += [l[8:] for l in log if l.startswith("MASALAH")]
        if rc != 0 or any(l.startswith("Traceback") for l in log):
            raise RuntimeError(f"{key} gagal:\n" + "\n".join(log))
    return bad


def tasks(plan, frames_dir, chunk=150):
    """(set key, first frame, last frame, missing frames), biggest locations first. Short chunks keep memory low."""
    out = []
    for k in set_keys(plan):
        mine = [f for s in plan["shots"] if f"{s['set']}@{s['waktu']}" == k for f in range(s["f0"], s["f1"] + 1)]
        todo = [f for f in mine if not (Path(frames_dir) / f"f_{f:05d}.jpg").exists()]
        for i in range(0, len(todo), chunk):
            q = todo[i:i + chunk]
            out.append((k, q[0], q[-1], len(q)))
    return sorted(out, key=lambda t: -t[3])


def render_frames(wd, plan, frames_dir, workers=2, log=print, **opt):
    """Render all missing frames with a small pool of Blender processes. Safe to stop and resume.

    A chunk that dies (usually out of memory) is tried again with one process before giving up."""
    jobs = tasks(plan, frames_dir)
    total = sum(j[3] for j in jobs)
    if not total:
        return 0
    log(f"RENDER {total} frame dalam {len(jobs)} bagian, {workers} proses Blender")
    t0 = time.time()

    def one(j):
        k, a, b, n = j
        r = blender_job(wd, k, "frames", frames_dir, suffix=f"_{a}", range=[a, b], **opt)
        done = total - sum(t[3] for t in tasks(plan, frames_dir))
        el = time.time() - t0
        word = "selesai" if r[1] == 0 else "TERHENTI, akan diulang"
        log(f"  {k} {a}-{b} {word} | {done}/{total} frame | sisa sekitar {el / max(1, done) * (total - done) / 60:.0f} menit")
        return r
    left = total
    for attempt in range(4):
        with ThreadPoolExecutor(workers) as ex:
            res = list(ex.map(one, jobs))
        jobs = tasks(plan, frames_dir)
        now = sum(j[3] for j in jobs)
        if not jobs:
            return total
        bad = next((r for r in res if r[1] != 0 or any(l.startswith("Traceback") for l in r[2])), res[-1])
        if now == left or attempt == 3:
            raise RuntimeError(f"{bad[0]} gagal, {now} frame belum jadi:\n" + "\n".join(bad[2]))
        log(f"ULANG {now} frame yang belum jadi, sekarang satu proses saja")
        left, workers = now, 1


QUALITY = {"kilat": dict(samples=12, scale=40, noise=.08, blur=False), "preview": dict(samples=20, scale=67, noise=.05), "tinggi": dict(samples=24, scale=75, noise=.045), "maks": dict(samples=40, scale=100, noise=.03)}


def finish(story, plan, tl, clips, wd, frames_dir, crf=17):
    """Mix the sound, compose the picture, write every side file. Returns the video path."""
    from . import assemble, kit
    wav = wd / "suara.wav"
    info = audio.mix(story, plan, tl, clips, reports(wd, plan), CACHE / "suara", wav)
    print(f"SUARA {info['lufs']} LUFS, puncak {info['puncak_db']} dB")
    mp4 = wd / f"{story['slug']}.mp4"
    assemble.render_video(story, plan, tl, frames_dir, wav, mp4, crf=crf)
    assemble.save_srt(story, tl, wd / f"{story['slug']}.srt")
    kit.write(story, plan, tl, wd, frames_dir)
    return mp4
