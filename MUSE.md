# MUSE.md — LEGO JW Dino Studio V13.0

See `AGENTS.md` and `skills/lego-jw-dino-studio/SKILL.md`.
- Supports **Muse** and **Fable 5.2** (`--model "fable 5.2"` -> `frontier_deep` orchestration profile via `tools/model_profile.py`).
- Always scaffold fresh non-repeated cast/world/prop episodes via `--auto-fresh` (`tools/youtube_viral_studio.py`).
- Always verify Stage 2 grid (zero plain surfaces) + `audit_story_freshness` + `audit_anti_slop` + RicksClips continuous camera gates (`peaks <= 1`, `min_dp >= 0.0012`) before rendering.
