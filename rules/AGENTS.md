# LEGO JW Dino Studio V13.0 — Trigger Rule

Whenever a user request contains any of these triggers (case-insensitive):
- `dino v13` / `dino v12` / `dino fresh` / `dino v11` / `dino autopilot` / `bikin dino lego` / `lego jurassic short` / `buatkan video dino`
- Or asks to research, script, package, modify, or render episodes inside `lego-jw-dino-studio`

Read and follow `skills/lego-jw-dino-studio/SKILL.md`:
1. Run `python tools/detect_env.py` and `python tools/model_profile.py --model "<active-model>"` first.
2. Scaffold fresh non-repeated cast/world/prop episodes via `--auto-fresh` (`plans/diversity_registry.json`).
3. Ensure creative non-template storytelling (`audit_story_freshness`, `audit_anti_slop`), unique `voice_persona`/`bgm_mood`, `ABOVE_THE_WALL` 3s hook, zero-plain-surface V13 detailing, and full 7-file `out/<slug>_youtube_kit/`.
4. Use RicksClips continuous structured cameras (`peaks <= 1`, `min_dp >= 0.0012`) and macro-cone clearance.
5. Run `--stage2-only` and visually inspect `renders/qa/<slug>_stage2_grid.jpg` before any full render.
6. Never commit `renders/`, `out/`, `scenes/`, `audio/`, `logs/`, or `.env*` secrets.
