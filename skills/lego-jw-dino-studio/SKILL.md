---
name: lego-jw-dino-studio
description: Build viral 9:16 V11 LEGO Jurassic World-style 3D Dinosaur Shorts with full-body curved-spine armatures, smooth free locomotion, aligned bone sockets, adaptive cross-device Blender Cycles rendering (OptiX/CUDA/Metal/HIP/oneAPI/CPU), Gemini/Edge-TTS uniform voice, 1-word captions, and automated QA. Works across Antigravity, Claude Code, GPT/Codex, Muse, Cursor, and Gemini CLI.
---

# LEGO JW Dino Studio V11 — Universal Autopilot Skill

Use this skill whenever the user wants to create, modify, debug, or render a **LEGO Jurassic World-style 3D Dinosaur YouTube Short** (`dino v11`, `bikin dino lego`, `lego jurassic short`, `dino autopilot`, or editing any `stories/*.json` / `src/v10_scene_builder.py` episode).

## 1. Environment Adaptation (Always Run First!)

Never assume Windows paths or an NVIDIA RTX GPU. Run:

```bash
python tools/detect_env.py
```

- Auto-detects OS (Windows / macOS / Linux), CPU cores, RAM, GPU, Blender path (`BLENDER_EXE` override), FFmpeg/ffprobe, Python packages, and `GEMINI_API_KEY` presence.
- Respects `CYCLES_DEVICE=OPTIX|CUDA|METAL|HIP|ONEAPI|CPU` (`src/scene_setup.py` probes automatically!).
- **Recommended CLI invocation:**
  - Stage 2 verification (fast pre-render gate + 19-shot audit grid):
    ```bash
    python src/dino_autopilot.py --spec stories/<slug>.json --stage2-only --device auto --samples auto --res-pct auto
    ```
  - Full render + 1-word captions + thumbnail + 16-frame QC + publish pack:
    ```bash
    python src/dino_autopilot.py --spec stories/<slug>.json --device auto --samples auto --res-pct auto
    ```
  - Reuse an already-built `.blend`: add `--skip-build`.

## 2. Model-Adaptive Execution Strategy

Adapt your workflow to the active AI model's context/vision budget (see `docs/MODEL_ADAPTATION.md`):
- **Frontier Reasoning / Vision Models** (`Claude Opus/Sonnet`, `Gemini Helium/Pro`, `GPT-5/o-series`, `Muse Pro`): Inspect the full 19-tile `renders/qa/<slug>_stage2_grid.jpg`, final `out/<slug>_qc.jpg`, and `out/<slug>_thumb.jpg` directly; design full 19-beat locomotion arcs and multi-file edits in parallel batches.
- **Fast / Compact Models** (`Gemini Flash`, `Claude Haiku`, `GPT-mini`, `Muse Fast`, local LLMs): Work step-by-step (1 file per edit), keep `--stage2-only` checks mandatory, rely heavily on the built-in numeric assertions in `src/v10_scene_builder.py`, and delegate visual inspection of large grids to a focused subagent if context is high.
- **Text-Only Models (no image input)**: Never guess visual quality. Run `tests/forensic_ep03_audit.py` / `src/v10_scene_builder.py` numeric gates and report exact metrics + image paths for human visual review.

## 3. Non-Negotiable V11 Quality & Rig Gates

Every episode built with this studio must pass ALL of these checks before delivering:
1. **3-Second Opening Wall (`tools/grade_opening_3s.py`)**: Must return `ABOVE_THE_WALL` (`>= 73.4%` empirical benchmark — mid-action Frame 0, close readable face, doubter/laughter within `0–3s`, fresh device).
2. **Audio Consistency**: Uniform single voice — `Gemini 2.5 Charon` primary when `GEMINI_API_KEY` is set, otherwise uniform `edge-tts id-ID-ArdiNeural` (honest `engine_used` recorded in `tts_meta.json`). Two-pass mastered at **`-14.0 LUFS ± 1.5`**, **`TP <= -1.0 dBTP`**, `speech_coverage >= 80%`.
3. **Aligned Bone Sockets (`src/dino_rig_v10.py`)**: ALWAYS attach rigid heads, arms, Robot Claws, and chopsticks via `_attach_via_aligned_bone_socket()` so local axes remain `Z-up, -Y forward`. Verify **`dot(claw_dir, rexy_fwd) > +0.50`**.
4. **No Legacy Prop Leaks**: Keep Chef's red cap (`Minifig_CapDome/Visor/MF9_Cap*`) permanently hidden via `_hide_chef_red_cap()`, keep `ChefApronV9` tapered flush over `Minifig_Torso`, keep single curved talons/sickle claws (zero duplicate V5 cone claws), keep `BaksoBowl_Hero` parented to `cart["root"]`.
5. **Bukit-Saurus Island Integrity**: All palms and fence bays must stay strictly inside the elliptical dirt clearing + shell (`hypot(x/2.95, y/2.40) <= 0.90`) so zero trunks/posts float.
6. **True Free Smooth Locomotion**: Characters MUST genuinely walk, run, lunge, circle, and flee across the clearing using `_apply_weighted_3joint_walk()` + curved-spine S-wave (`TRex_Root spanX >= 0.90m, path >= 3.0m`, `RaptorBlue_Root spanX >= 1.25m, path >= 4.5m`, `Noob_Root spanX >= 0.55m, path >= 1.8m`), with **single-bell cameras (`peaks <= 1`)**.
7. **SSD / Log Hygiene**: Redirect verbose Blender render stdout/stderr to `logs/*.log` rather than streaming thousands of lines to chat/terminal.

## 4. Visual Style Lock (Official LEGO Jurassic World V5+ / V11)

- Use detailed sculpted molded LEGO Jurassic World silhouettes (angular brows, nasal ridges, Technic cross-pin sockets, 2x4 back studs, dorsal scutes, split-leaflet palms, compound ferns, dappled shadows) — **NOT** tiny stacked voxel bricks and **NOT** plain smooth spheres.
- Keep `1-word ALL-CAPS` viral captions safely at `y=0.72` (`max_width <= 78%`).
- Do **NOT** auto-upload to YouTube without explicit user confirmation.
