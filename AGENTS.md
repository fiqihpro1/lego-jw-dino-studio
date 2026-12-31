# AGENTS.md — LEGO JW Dino Studio V11

Universal agent instructions for **Antigravity**, **Codex / GPT**, **Claude Code**, **Muse**, **Cursor**, **Gemini CLI**, and **OpenCode**.

## Quick Orientation
- **Core Pipeline:** `src/dino_autopilot.py` (1-command hook gate -> audio -> Blender scene -> Stage 2 grid -> device-adaptive Cycles render -> 1-word captions -> thumbnail -> QC -> publish pack).
- **V11 Scene & Rig:** `src/v10_scene_builder.py` (free 3-joint locomotion + 19-shot choreography + automated gates) and `src/dino_rig_v10.py` (full-body curved-spine armatures + aligned bone sockets).
- **Models & World:** `src/lego_jw_models_v9.py`, `src/lego_jw_world_v9.py`, `src/ep02_bakso_props.py`, `src/lego_jurassic_world.py`.
- **Cross-Device Config:** `src/config.py` (auto-detects Blender/FFmpeg/FFprobe across Windows/macOS/Linux), `src/scene_setup.py` (auto-detects `OPTIX -> CUDA -> METAL -> HIP -> ONEAPI -> CPU`), `tools/detect_env.py`.
- **Standalone Hook Grader:** `tools/grade_opening_3s.py`.
- **Story Specs:** `stories/ep04_bakso_free_v11.json` (latest V11 reference).
- **Detailed Skill & Model Guide:** `skills/lego-jw-dino-studio/SKILL.md` and `docs/MODEL_ADAPTATION.md`.

## Mandatory Commands & Hygiene
1. Run `python tools/detect_env.py` before rendering on any new device.
2. Always run `--stage2-only` before full render:
   `python src/dino_autopilot.py --spec stories/<slug>.json --stage2-only --device auto --samples auto --res-pct auto`
3. Redirect verbose Blender logs to `logs/*.log` (do not flood stdout).
4. Never commit API keys, `.env`, `renders/`, `out/`, `scenes/`, `audio/`, or `logs/`.
5. Do not auto-upload rendered videos to YouTube unless explicitly requested.
6. Run `pytest tests/test_v10_spine_curve.py` (or Blender `--background`) and inspect Stage 2 + QC grids before claiming visual fixes are complete.
