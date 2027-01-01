# GEMINI.md — LEGO JW Dino Studio V12.0

@AGENTS.md

## Antigravity / Gemini Model Guidance (`Helium`, `Neon`, `Carbon`, `Argon`, `Pro`, `Flash`)
- Follow `skills/lego-jw-dino-studio/SKILL.md` and `rules/AGENTS.md`.
- **`Helium` / `Neon` / `Pro`**: `frontier_deep` — batch reads/edits cleanly, inspect `stage2_grid.jpg`, `qc.jpg`, `thumb.jpg` at high res (delegate image inspection to subagent in `>150k` sessions).
- **`Carbon` / `Flash`**: `balanced_studio` — concise batches + Stage 2 verification.
- **`Argon` / `Flash-Lite`**: `fast_compact` — single-step guarded workflow relying on `tests/test_v12_studio.py` & Blender gates.
- Redirect verbose Blender output to `logs/*.log`. On Windows PowerShell 5.1, use `;` (not `&&`/`||`).
