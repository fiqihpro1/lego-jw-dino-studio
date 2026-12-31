# CLAUDE.md — LEGO JW Dino Studio V11

@AGENTS.md

## Claude-Specific Tips
- Load `skills/lego-jw-dino-studio/SKILL.md` before building or editing episodes.
- **Claude Opus / Sonnet**: Batch related edits cleanly across `src/dino_rig_v10.py`, `src/v10_scene_builder.py`, and `src/ep02_bakso_props.py`; inspect `renders/qa/<slug>_stage2_grid.jpg` and `out/<slug>_qc.jpg` directly via image reading before signing off.
- **Claude Haiku**: Stick to one edit per step, run `python tools/detect_env.py` and `--stage2-only`, rely on the automated Python assertions, and summarize exact printed metrics.
- Never hardcode Windows paths or `OPTIX`; always use `src/config.py`'s `BLENDER_EXE` / `FFMPEG_EXE` and `--device auto --samples auto --res-pct auto`.
