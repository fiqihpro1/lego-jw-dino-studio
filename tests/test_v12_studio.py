"""Automated Verification Suite for LEGO JW Dino Studio V12.0 (`tests/test_v12_studio.py`).

Tests ALL V12 subsystems cleanly on host Python (no GPU required!):
  1. Zero-repeat Diversity Picker rotates across cast/side/env/prop (NEVER repeats recent ep03/ep04!)
  2. Strict Anti-Slop Linter rejects AI clichés, em-dashes, textbook openers & >16-word sentences
  3. Complete 7-file YouTube Packaging Kit (script, titles, SEO description + 00:00 chapters, tags, pinned comment, thumb brief, retention checklist)
  4. RicksClips Structured Camera Choreography (peaks <= 1, min_dp >= 0.0015 zero dead frames, zero consecutive same scale, macro-cone clearance)
  5. Universal AI / Model Profile Resolver covers Helium, Neon, Carbon, Argon, Sonnet 5.6 / Seonet 5.6, Opus 5.6, Fable 5.2, Astra 6.3, Muse, Claude, GPT & local LLMs
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.camera_choreo_v12 import audit_camera_sequence, keep_actor_clear_of_macro_cone
from tools.grade_opening_3s import grade_opening_and_script
from tools.model_profile import resolve_model_profile
from tools.youtube_viral_studio import (
    SEED_CONCEPTS,
    audit_anti_slop,
    audit_story_freshness,
    build_story_spec,
    generate_youtube_kit,
    load_diversity_registry,
    pick_fresh_concept,
)


def main() -> None:
    # 1. Zero-repeat Diversity Check against seeded ep03/ep04 registry!
    reg = load_diversity_registry()
    c1 = pick_fresh_concept(reg)
    assert c1["lead_dino"] != "rexy", f"Expected non-rexy lead, got {c1['lead_dino']}"
    assert c1["environment"] != "jungle_gate", f"Expected non-jungle env, got {c1['environment']}"
    assert c1["prop_theme"] != "bakso_cart", f"Expected non-bakso prop, got {c1['prop_theme']}"
    assert c1["side_char"] != "chef", f"Expected non-chef side char, got {c1['side_char']}"
    spec1 = build_story_spec(c1)

    # Simulate picking a SECOND consecutive episode -> must rotate again!
    reg2 = {"schema_version": "12.0", "cooldown_window": 3, "history": [
        {"slug": spec1["slug"], "lead_dino": spec1["lead_dino"], "rival_dino": spec1["rival_dino"], "side_char": spec1["side_char"], "environment": spec1["environment"], "prop_theme": spec1["prop_theme"], "opening_device": spec1["opening_device"]},
        *reg["history"],
    ]}
    c2 = pick_fresh_concept(reg2)
    assert c2["environment"] != c1["environment"], "Second episode repeated environment!"
    assert c2["lead_dino"] != c1["lead_dino"], "Second episode repeated lead dino!"
    print(f"[PASS] Diversity rotation: ep_a=({c1['lead_dino']},{c1['environment']},{c1['prop_theme']}) -> ep_b=({c2['lead_dino']},{c2['environment']},{c2['prop_theme']})")

    # 2. Anti-Slop Linter Check
    bad = audit_anti_slop("Tahukah kamu? Ini adalah sebuah game-changer — luar biasa sekali dan sejak hari itu semua berubah.", "Tahukah kamu?")
    assert not bad["pass"] and len(bad["issues"]) >= 3, f"Slop linter missed clichés: {bad}"
    good = audit_anti_slop(" ".join(b["text"] for b in spec1["beats"]), spec1["opening_line"])
    assert good["pass"], f"Fresh V12 spec failed anti-slop: {good['issues']}"
    print("[PASS] Anti-slop linter caught clichés and passed fresh V12 script")

    # 3. Complete 7-File YouTube Packaging Kit Check
    with tempfile.TemporaryDirectory() as td:
        kdir = generate_youtube_kit(spec1, timeline={"total_duration_s": 38.0}, out_dir=Path(td))
        req = ["script.md", "title_options.json", "description.txt", "tags.txt", "pinned_comment.txt", "thumbnail_brief.json", "retention_checklist.md"]
        for fn in req:
            p = kdir / fn
            assert p.exists() and p.stat().st_size > 15, f"Missing/empty kit file: {fn}"
        desc = (kdir / "description.txt").read_text(encoding="utf-8")
        assert "00:00 " in desc, "Description missing 00:00 chapter!"
        to = json.loads((kdir / "title_options.json").read_text(encoding="utf-8"))
        assert all(o["len_ok"] for o in to["options"]), f"Title > 45 chars: {to}"
    print("[PASS] Complete 7-file YouTube Packaging Kit verified")

    # 4. RicksClips Structured Camera Choreography + Macro-Cone Clearance Check
    presets = [b["preset"] for b in spec1["beats"]]
    cam_res = audit_camera_sequence(presets, n_frames_per_shot=30, table_top_z=0.72)
    assert cam_res["pass"], f"Camera choreography failed: {cam_res}"
    cleared = keep_actor_clear_of_macro_cone((-0.10, -0.40), (0.0, -1.30), (0.0, 0.14), min_lateral_m=1.05)
    assert abs(cleared[0]) >= 1.00, f"Macro cone guard failed: {cleared}"
    print(f"[PASS] RicksClips structured camera audit: {cam_res}")

    # 5. Universal Multi-AI / Multi-Model Profile Resolver Check
    expectations = {
        "helium": "frontier_deep", "hellium": "frontier_deep", "neon": "frontier_deep",
        "carbon": "balanced_studio", "argon": "fast_compact",
        "sonnet 5.6": "balanced_studio", "seonet 5.6": "balanced_studio",
        "opus 5.6": "frontier_deep", "fable 5.2": "frontier_deep",
        "astra 6.3": "frontier_deep", "muse": "balanced_studio",
        "claude": "balanced_studio", "gpt": "balanced_studio",
        "local llama": "text_only_safe", "unknown-future-9.9": "balanced_studio",
    }
    for m, tier in expectations.items():
        got = resolve_model_profile(m)
        assert got["tier"] == tier, f"{m}: expected {tier}, got {got['tier']}"
    print(f"[PASS] Model profile resolver verified across {len(expectations)} model/agent aliases!")

    # 6. V13 Creative Storytelling & Zero-Plain-Template Freshness Check
    archs = {c["story_archetype"] for c in SEED_CONCEPTS}
    personas = {c["voice_persona"] for c in SEED_CONCEPTS}
    moods = {c["bgm_mood"] for c in SEED_CONCEPTS}
    beat_counts = {len(c["beats_template"]) for c in SEED_CONCEPTS}
    assert len(archs) == len(SEED_CONCEPTS), f"Duplicate story_archetype: {archs}"
    assert len(personas) == len(SEED_CONCEPTS), f"Duplicate voice_persona: {personas}"
    assert len(moods) == len(SEED_CONCEPTS), f"Duplicate bgm_mood: {moods}"
    assert len(beat_counts) >= 3, f"Beat counts look too uniform: {beat_counts}"
    for c in SEED_CONCEPTS:
        sp = build_story_spec({**c, "slug": f"test_{c['slug_base']}"})
        sl = audit_anti_slop(" ".join(b["text"] for b in sp["beats"]), sp["opening_line"])
        assert sl["pass"], f"{c['slug_base']} failed anti-slop: {sl['issues']}"
        fr = audit_story_freshness(sp, history=[])
        assert fr["pass"], f"{c['slug_base']} failed freshness: {fr['issues']}"
        cm = audit_camera_sequence([b["preset"] for b in sp["beats"]], n_frames_per_shot=30, table_top_z=0.72)
        assert cm["pass"], f"{c['slug_base']} failed camera audit: {cm}"
        hk = grade_opening_and_script(sp["opening_line"], sp["frame0_desc"], " ".join(b["text"] for b in sp["beats"]), recent_devices=[])
        assert hk["verdict"] == "ABOVE_THE_WALL", f"{c['slug_base']} failed 3s wall: {hk}"
    cliche_spec = {**spec1, "beats": [{"text": "Tiga, dua, satu! Aturannya simpel banget."}]}
    cliche_chk = audit_story_freshness(cliche_spec, history=[{"story_archetype": spec1["story_archetype"], "bgm_mood": spec1["bgm_mood"]}])
    assert not cliche_chk["pass"] and len(cliche_chk["issues"]) >= 2, f"Freshness check missed template repeats: {cliche_chk}"
    print(f"[PASS] V13 creative freshness verified across {len(SEED_CONCEPTS)} distinct archetypes (beats={sorted(beat_counts)})!")
    print("ALL V13 STUDIO TESTS PASSED!")


if __name__ == "__main__":
    main()
