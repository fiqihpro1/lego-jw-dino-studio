"""V14 tests without Blender: story format, shot planning, captions, sound, prints. Run: python tests/test_v14_studio.py"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from src.v14 import audio, spec
from src.v14.cast_db import DINOS, FACE_COLS, FACE_ROWS, MOODS, PEOPLE, dino, is_dino, person

STORIES = sorted((ROOT / "stories" / "v14").glob("*.json"))


def fake_timeline(story, per_word=.32):
    """Evenly spaced words, so planning can be tested without any voice service."""
    t, sc = .05, {}
    for s in story["adegan"]:
        if s.get("kata"):
            w = [dict(w=x, t0=round(i * per_word, 3), t1=round(i * per_word + .28, 3)) for i, x in enumerate(s["kata"].split())]
            d = len(w) * per_word + float(s.get("jeda", .07)) + float(s.get("tunda", 0))
        else:
            w, d = [], float(s["durasi"])
        sc[s["id"]] = dict(t0=round(t, 4), dur=round(d, 4), words=w)
        t += d
    return dict(scenes=sc, total=round(t + .3, 4))


class Stories(unittest.TestCase):
    def test_every_story_passes_the_audit_and_plans(self):
        self.assertGreaterEqual(len(STORIES), 2)
        for p in STORIES:
            with self.subTest(p.name):
                st = spec.load(p)
                err, _ = spec.audit_story(st)
                self.assertEqual(err, [])
                plan = spec.make_plan(st, fake_timeline(st))
                f = 1
                for s in plan["shots"]:                              # shots tile the timeline without gaps
                    self.assertEqual(s["f0"], f, s["id"])
                    self.assertGreaterEqual(s["f1"], s["f0"])
                    f = s["f1"] + 1
                self.assertEqual(plan["frames"], f - 1)

    def test_formats(self):
        kinds = {spec.load(p)["format"] for p in STORIES}
        self.assertEqual(kinds, {"short", "long"})
        for p in STORIES:
            st = spec.load(p)
            plan = spec.make_plan(st, fake_timeline(st))
            self.assertEqual((plan["w"], plan["h"]), (1080, 1920) if st["format"] == "short" else (1920, 1080))

    def test_many_characters_and_places(self):
        for p in STORIES:
            st = spec.load(p)
            plan = spec.make_plan(st, fake_timeline(st))
            who = {c.split("#")[0] for s in plan["shots"] for c in s["cast"]}
            self.assertGreaterEqual(len(who), 20, p.name)
            self.assertGreaterEqual(len({s["set"] for s in plan["shots"]}), 5, p.name)
            self.assertTrue(any(is_dino(c) for c in who))

    def test_no_protected_names(self):
        """Own world, own cast: no studio or toy brand names in stories, signs or cast."""
        banned = ("lego", "jurassic", "roblox", "owen", "claire", "indominus", "rexy", "ingen", "isla")
        txt = " ".join(p.read_text(encoding="utf-8").lower() for p in STORIES) + json.dumps([DINOS, PEOPLE]).lower()
        txt += (ROOT / "src" / "v14" / "bl_sets.py").read_text(encoding="utf-8").split("SIGNS = {")[1].split("}\n\n")[0].lower()
        import re
        words = set(re.findall(r"[a-z]+", txt))
        self.assertEqual([b for b in banned if b in words], [])


class Planner(unittest.TestCase):
    base = {"slug": "x", "format": "short", "adegan": [{"id": "a", "siapa": "raka", "kata": "Satu dua tiga empat lima enam", "set": "jalan@malam", "shot": [
        {"cam": {"on": "piko"}, "cast": {"piko": {"at": [0, 5], "dir": 180, "speed": 3}, "raka": {"at": [1, 1]}}},
        {"di": "empat", "lanjut": True, "cam": {"on": "raka", "size": "CU"}}]}]}

    def plan(self, **chg):
        st = copy.deepcopy(self.base)
        st["adegan"][0]["shot"][0].update(chg)
        return spec.make_plan(st, fake_timeline(st))

    def test_cut_on_word(self):
        s = self.plan()["shots"]
        self.assertAlmostEqual(s[1]["f0"] / 30, .05 + 3 * .32 - .04, delta=.07)

    def test_moving_actor_continues_after_the_cut(self):
        a, b = self.plan()["shots"]
        d = (a["f1"] - a["f0"] + 1) / 30
        self.assertAlmostEqual(b["cast"]["piko"]["at"][1], 5 - 3 * d, places=2)

    def test_speaker_gets_speech_windows(self):
        s = self.plan()["shots"][0]
        self.assertEqual(s["speaker"], "raka")
        self.assertTrue(all(b > a for a, b in s["speech"]))

    def test_word_timed_actions_moods_numbers(self):
        p = self.plan(cast={"piko": {"at": [0, 1], "do": ["lompat@dua", "sorak@0.2~tiga"], "mood": "takut>senang@dua", "angka": "1>2000@dua~0.9"}, "raka": {"at": [1, 1]}})["shots"][0]["cast"]["piko"]
        self.assertAlmostEqual(p["do"][0]["t0"], .32 + .05, delta=.03)
        self.assertEqual(p["do"][1]["t0"], .2)
        self.assertEqual(p["mood"], "takut")
        self.assertEqual(p["mood_ke"][0][1], "senang")
        self.assertEqual(p["angka"][0], "naik")
        self.assertEqual(p["angka"][3:], [1, 2000])

    def test_crowd_is_spread_out(self):
        c = {k: v for k, v in self.plan(ramai={"n": 8, "area": [-4, 4, -4, 0], "do": ["sorak"]})["shots"][0]["cast"].items() if k.startswith("tamu")}
        self.assertEqual(len(c), 8)
        q = np.array([v["at"] for v in c.values()])
        d = np.linalg.norm(q[:, None] - q[None], axis=2) + np.eye(8) * 9
        self.assertGreater(d.min(), .45)

    def test_helpful_errors(self):
        for chg, word in (({"cast": {"piko": {"at": [0, 0], "do": ["terbang"]}}}, "terbang"), ({"cast": {"naruto": {"at": [0, 0]}}}, "naruto"), ({"cast": {"piko": {"at": [0, 0], "mood": "galau"}}}, "galau"),
                          ({"cast": {"piko": {"at": [0, 0], "do": ["lompat@sepuluh"]}}}, "sepuluh"), ({"cast": {"piko": {}}}, "posisi")):
            with self.assertRaises(spec.StoryError) as e:
                self.plan(**chg)
            self.assertIn(word, str(e.exception))


class Cast(unittest.TestCase):
    def test_entries_are_complete(self):
        for c in DINOS:
            d = dino(c)
            for k in ("nama", "jenis", "size", "angka", "top", "belly", "stripe", "eye"):
                self.assertIn(k, d, c)
        for c in PEOPLE:
            p = person(c)
            for k in ("skin", "top", "sleeve", "hand", "leg", "shoe", "print", "brow"):
                self.assertIn(k, p, c)
        self.assertEqual(FACE_COLS, len(MOODS))
        self.assertEqual(FACE_ROWS, 4)

    def test_prints_render(self):
        from src.v14 import tex
        with tempfile.TemporaryDirectory() as d:
            for job in ((d, "face", "raka", {}), (d, "torso", "ujang", {}), (d, "limb", "piko", {}), (d, "sign", "awas", {"sign": ("AWAS", {})}), (d, "screen", "dna", {}), (d, "poster", "cari", {})):
                self.assertGreater(Path(tex.paint(job)).stat().st_size, 1500, job[1])


class Sound(unittest.TestCase):
    def test_effects_are_clean(self):
        for n in ("langkah", "hentak", "raung", "cicit", "geram", "rengek", "kwek", "jebol", "kaca", "listrik", "sirene", "cabut", "peti", "konfeti", "tuas", "semak", "wus", "dum", "naik", "blip", "ting", "wahwah", "jantung", "retak"):
            x = audio.sfx(n)
            self.assertTrue(np.isfinite(x).all(), n)
            self.assertAlmostEqual(float(np.abs(x).max()), 1, delta=.02, msg=n)
            self.assertLess(abs(float(x.mean())), .02, n)

    def test_score_has_sound_in_every_bar(self):
        for m in audio.MOOD:
            x = audio.score(m, 4.0)[:4 * audio.SR]
            self.assertTrue(np.isfinite(x).all(), m)
            e = np.sqrt((x.reshape(8, -1) ** 2).mean(1))
            self.assertGreater(e.min(), .004, m)

    def test_limiter_and_loudness(self):
        t = np.arange(audio.SR * 3) / audio.SR
        x = np.stack([np.sin(2 * np.pi * 440 * t)] * 2, 1) * 1.8
        self.assertLessEqual(float(np.abs(audio.limiter(x)).max()), .90)
        self.assertAlmostEqual(audio.lufs(x * .1) - audio.lufs(x * .05), 6.02, delta=.1)
        ref = np.stack([np.sin(2 * np.pi * 997 * np.arange(audio.SR * 5) / audio.SR)] * 2, 1) * 10 ** (-23 / 20)
        self.assertAlmostEqual(audio.lufs(ref), -23.0, delta=.1)       # EBU Tech 3341 style reference tone


class Captions(unittest.TestCase):
    def test_one_word_at_a_time(self):
        from src.v14 import assemble
        st = spec.load(next(p for p in STORIES if spec.load(p)["format"] == "short"))
        tl = fake_timeline(st)
        c = assemble.caption_track(st, tl, None)
        self.assertEqual(len(c), sum(len(s.get("kata", "").split()) for s in st["adegan"]))
        for a, b in zip(c, c[1:]):
            self.assertLessEqual(a[1], b[0] + 1e-6)
        self.assertTrue(all(" " not in x[2] and x[2] == x[2].upper() for x in c))
        rgb, al = assemble.word_image("SERIBU!", 120)
        self.assertEqual(rgb.shape[:2], al.shape)
        self.assertGreater(al.max(), .99)


if __name__ == "__main__":
    unittest.main(verbosity=1)
