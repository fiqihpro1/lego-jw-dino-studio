# AGENTS.md — LEGO JW Dino Studio V13.0

Universal agent instructions for **Antigravity** (`Helium`, `Neon`, `Carbon`, `Argon`), **Claude Code** (`Opus 5.6`, `Sonnet 5.6`/`Seonet 5.6`, `Haiku`), **Muse** (`Fable 5.2`), **GPT / Codex** (`Astra 6.3`, `GPT-5`, `o3`, `mini`), **Cursor**, **Gemini CLI**, and local LLMs.

## Core V13 Architecture
- **1-Command Autopilot:** `src/dino_autopilot.py` (`--auto-fresh`, `--model`, `--device`, `--samples`, `--res-pct`, `--stage2-only`, `--skip-build`)
- **Viral Research, Anti-Slop, Diversity & 7-File YouTube Kit:** `tools/youtube_viral_studio.py` + `plans/diversity_registry.json`
- **Model & Device Profiles:** `tools/model_profile.py` + `tools/detect_env.py`
- **RicksClips Structured Continuous Cameras:** `src/camera_choreo_v12.py` (zero dead cameras, scale cycling, macro-cone clearance)
- **Zero-Plain-Surface Shaders, Terrain, Scatter & Sky:** `src/v13_detail_materials.py` + `textures_v13/` (host-generated UV-printed minifig uniforms)
- **Modular Cast, Side Chars, Biomes & Props:** `src/cast_world_catalog_v12.py` (6 dinos, 5 side chars, 6 environments, 6 prop stations)
- **Universal Scene Builder & Rig:** `src/v12_scene_builder.py` + `src/dino_rig_v10.py` (legacy V11 bakso kept in `src/v10_scene_builder.py`)
- **Full Skill & Adaptation Matrix:** `skills/lego-jw-dino-studio/SKILL.md` and `docs/MODEL_ADAPTATION.md`

## Rules
1. Always adapt to device (`python tools/detect_env.py`) and model (`python tools/model_profile.py`).
2. Never reuse recent cast/environment/prop themes back-to-back; use `--auto-fresh` or `tools/youtube_viral_studio.py --scaffold-fresh`.
3. Never deliver template/slop scripts or static cameras; pass `audit_story_freshness()`, `audit_anti_slop()`, `grade_opening_3s.py`, `CAM3D`, and `LOCOMOTION` gates.
4. Always run `--stage2-only` and inspect Stage 2 grid before full render; redirect Blender output to `logs/*.log`.
5. Never commit `renders/`, `out/`, `scenes/`, `audio/`, `logs/`, or `.env*` secrets. Do not auto-upload without user approval.
