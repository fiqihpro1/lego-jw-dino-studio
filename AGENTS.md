# AGENTS.md — Dino Studio V14 (Pulau Brik)

Universal agent instructions for Claude Code, Antigravity, Codex/GPT, Gemini CLI, Cursor, Muse and local LLMs.

## Use V14 for every new video
- **CLI:** `studio.py` (`daftar`, `baru`, `cek`, `lembar`, `render`). One story JSON in `stories/v14/` becomes one finished video, short 9:16 or long 16:9.
- **Story reference:** `docs/v14/FORMAT_CERITA.md`. Write stories only through this format; do not write per-video Blender scripts.
- **Engine (`src/v14/`):**
  - Plain Python: `spec.py` (story to shot plan), `audio.py` (voices, score, effects, mix), `tex.py` (prints, faces, skies), `assemble.py` (grade, captions, encode), `kit.py`, `pipeline.py`, `cast_db.py` (all characters).
  - Blender side: `bl_core.py` (meshes, rig, keyframes), `bl_mats.py`, `bl_dinos.py`, `bl_people.py`, `bl_kit.py`, `bl_sets.py` (locations), `bl_anim.py` (acting), `bl_cam.py` (camera director), `bl_fx.py`, `bl_build.py` (entry point).
- **Extend it:** new character = one entry in `cast_db.py`; new location = one function in `bl_sets.py` plus `SETS`; new action = one branch in `bl_anim.py` plus `spec.ACTIONS`.

## Rules
1. Order of work: `cek` until only intended notes remain, then `lembar` and look at the sheet, then `render`.
2. Nothing stands still. The audit reports frozen cameras and idle characters; fix the story or the engine, never skip the audit.
3. Use original characters, names and logos only. Never add LEGO, Jurassic World or Roblox characters, logos or plots.
4. Do not edit `src/v14/bl_*.py` or `cast_db.py` while a render is running: every render chunk starts a new Blender that loads them again.
5. Run `python tests/test_v14_studio.py` and `blender -b --factory-startup -P tests/blender_v14_checks.py` after engine changes.
6. Never commit `renders/`, `out/`, `scenes/`, `audio/`, `logs/` or `.env*`. Never upload a video without the user's approval.

## Legacy V13
`src/dino_autopilot.py` with `tools/youtube_viral_studio.py`, `src/v12_scene_builder.py`, `src/v13_detail_materials.py` and `plans/diversity_registry.json` still works for single-location, three-character shorts. Details are at the end of `skills/lego-jw-dino-studio/SKILL.md` and in `docs/MODEL_ADAPTATION.md`.
