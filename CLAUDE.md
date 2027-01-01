# CLAUDE.md — LEGO JW Dino Studio V13.0

@AGENTS.md

## Claude Model Guidance (`Opus 5.6`, `Sonnet 5.6` / `Seonet 5.6`, `Haiku`)
- Load `skills/lego-jw-dino-studio/SKILL.md` before creating or modifying episodes.
- **`Opus 5.6` / `Opus`**: `frontier_deep` — batch edits across `src/v13_detail_materials.py`, `src/cast_world_catalog_v12.py`, `src/v12_scene_builder.py`, and `src/camera_choreo_v12.py`; visually inspect Stage 2 + QC grids directly.
- **`Sonnet 5.6` / `Sonnet`**: `balanced_studio` — clean targeted batches + Stage 2 verification before full render.
- **`Haiku`**: `fast_compact` — stepwise edits leaning heavily on `tests/test_v12_studio.py` and V12 Blender assertions.
- Run with `--auto-fresh --model "opus 5.6"` (or `"sonnet 5.6"`) and `--device auto --samples auto --res-pct auto`.
