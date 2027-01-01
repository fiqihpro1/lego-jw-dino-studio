# Dino Studio V14 — Trigger Rule

Whenever a request contains any of these triggers (case-insensitive):
- `dino v14` / `pulau brik` / `piko` / `bikin video dino` / `cerita dinosaurus` / `dino short` / `dino long` / `dino fresh` / `dino autopilot`
- Or asks to script, edit, debug or render videos inside `lego-jw-dino-studio`

Read and follow `skills/lego-jw-dino-studio/SKILL.md`:
1. Write or edit one story JSON in `stories/v14/` using `docs/v14/FORMAT_CERITA.md`.
2. `python studio.py cek <story>` until only intended notes remain.
3. `python studio.py lembar <story>` and look at `out/v14/<slug>/lembar.jpg`.
4. `python studio.py render <story>`.
5. Original characters and logos only. Never commit `out/`, `renders/`, `scenes/`, `audio/`, `logs/` or `.env*`. Never upload without approval.
