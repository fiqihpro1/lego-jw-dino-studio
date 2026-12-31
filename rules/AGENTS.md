# LEGO JW Dino Studio V11 — Trigger Rule

Whenever a user request contains any of these triggers (case-insensitive):
- `dino v11` / `dino autopilot` / `bikin dino lego` / `lego jurassic short` / `buatkan video dino`
- Or asks to modify, fix, debug, or render episodes inside `lego-jw-dino-studio` / `lego-roblox-dino-short`

Read and follow `skills/lego-jw-dino-studio/SKILL.md`:
1. Run `python tools/detect_env.py` first to adapt Blender path, Cycles backend (`OPTIX`/`CUDA`/`METAL`/`HIP`/`ONEAPI`/`CPU`), samples, and resolution to the current machine.
2. Adapt batching and visual QA steps to the active model (`docs/MODEL_ADAPTATION.md`).
3. Run `--stage2-only` and inspect `renders/qa/<slug>_stage2_grid.jpg` before starting any full render.
4. Preserve all V11 regression gates (`dot(claw_dir, rexy_fwd) > +0.50`, hidden Chef red cap, true locomotion spans, `spine_bend > 0.04m`, `CAM3D peaks <= 1`, `-14.0 LUFS / <= -1.0 dBTP`).
5. Never commit/push `renders/`, `out/`, `scenes/`, `audio/`, `logs/`, or `.env*` secrets.
