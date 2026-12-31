# GEMINI.md — LEGO JW Dino Studio V11

@AGENTS.md

## Gemini / Antigravity Tips
- Follow `skills/lego-jw-dino-studio/SKILL.md` and `rules/AGENTS.md`.
- Always inspect `renders/qa/<slug>_stage2_grid.jpg`, `out/<slug>_qc.jpg`, and `out/<slug>_thumb.jpg` visually at high resolution (in long sessions >150k tokens, delegate image inspection to a subagent returning text-only findings).
- Redirect verbose Blender output to `logs/*.log` (`*> logs/run.log` on PowerShell, `> logs/run.log 2>&1` on bash).
- On Windows PowerShell 5.1, use `;` (not `&&`/`||`).
