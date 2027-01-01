---
name: lego-jw-dino-studio
description: Build viral zero-slop 9:16 V13 LEGO Jurassic World-style 3D Dinosaur Shorts with 5 distinct creative story archetypes/voice personas/BGM moods, zero-plain-surface procedural shaders & UV-printed uniforms, automatic diversity rotation (6 dinosaurs, 5 side characters, 6 environments, 6 prop themes), full YouTube packaging kit, RicksClips-grade continuous structured cameras, curved-spine free locomotion, adaptive cross-device Blender Cycles rendering, and multi-model compatibility (Antigravity, Claude, GPT/Codex, Muse, Cursor, Gemini CLI, Helium, Neon, Carbon, Argon, Sonnet 5.6, Opus 5.6, Fable 5.2, Astra 6.3, local LLMs).
---

# LEGO JW Dino Studio V13.0 — Universal Viral Autopilot Skill

Use this skill whenever the user wants to create, research, script, modify, debug, or render a **LEGO Jurassic World-style 3D Dinosaur YouTube Short** (`dino v13`, `dino v12`, `dino fresh`, `bikin dino lego`, `lego jurassic short`, `dino autopilot`).

## 1. Adapt to Device & AI Model First

```bash
python tools/detect_env.py
python tools/model_profile.py --model "<active-model-name>"
```

- Hardware auto-detection picks `OPTIX -> CUDA -> METAL -> HIP -> ONEAPI -> CPU`, Blender path (`BLENDER_EXE`), FFmpeg/FFprobe, `--samples`, and `--res-pct`.
- Model profile resolver supports **Antigravity** (`Helium`, `Neon`, `Carbon`, `Argon`), **Claude** (`Opus 5.6`, `Sonnet 5.6`/`Seonet 5.6`, `Haiku`), **Muse** (`Fable 5.2`), **GPT/Codex** (`Astra 6.3`, `GPT-5`, `o3`, `mini`), **Gemini**, **Cursor**, and **local text-only LLMs**.

## 2. One-Command Fresh Episode (Zero Repeat, Zero Slop, Full YouTube Kit!)

```bash
# Scaffold brand-new non-repeated cast/world/prop + Stage 2 checks + 19-shot grid + YouTube Kit
python src/dino_autopilot.py --auto-fresh --model auto --stage2-only --device auto --samples auto --res-pct auto

# Inspect renders/qa/<slug>_stage2_grid.jpg, then run full render:
python src/dino_autopilot.py --spec stories/<slug>.json --model auto --device auto --samples auto --res-pct auto
```

Optional viral research query:
```bash
python tools/youtube_viral_studio.py --scout "lego jurassic world funny short"
```

## 3. Non-Negotiable V13 Quality Gates

0. **Zero-Plain-Surface World, Dino & Character Detail (`src/v13_detail_materials.py`, `textures_v13/`)**:
   - Procedural Voronoi dino micro-scales + wave stripes + AO crevices + armor plates, UV-printed minifig uniforms (`textures_v13/uniform_<role>.png`), displaced ground + stratified rocks/boulders (90+ scattered 3D rocks), 360° mountain rings + faceted clouds/embers/aurora, multi-tier trees/arches/containers/brick ovens.

1. **Zero-Repeat Cast / World Diversity (`plans/diversity_registry.json`)**:
   - Rotate across **6 dinosaurs** (`rexy`, `blue`, `trike`, `spino`, `stego`, `ankylo`), **5 side characters** (`chef`, `ranger`, `scientist`, `mechanic`, `explorer`), **6 environments** (`jungle_gate`, `volcano_lava`, `arctic_glacier`, `desert_canyon`, `harbor_dock`, `dino_lab`), and **6 prop themes** (`bakso_cart`, `pizza_stand`, `fossil_dig`, `racing_kart`, `meteor_crate`, `ice_cream_truck`).
   - NEVER reuse the same lead dino, side character, environment, or prop station back-to-back!
2. **Creative Non-Template Storytelling + 3-Second Opening Wall (`tools/youtube_viral_studio.py` & `tools/grade_opening_3s.py`)**:
   - Rotate distinct `story_archetype` (`cooking_show_disaster`, `sports_commentary_race`, `noir_mystery_heist`, `rescue_domino_comedy`, `spy_button_sitcom`), `voice_persona`, `voice_style_prompt`, `tts_rate`, `bgm_mood`, and beat counts (`15–17`).
   - Must pass `audit_story_freshness()`, `audit_anti_slop()` (zero AI clichés, zero em-dashes, zero recycled template phrases, zero textbook openers, zero wrap-up morals, sentences `<= 16` words) AND `ABOVE_THE_WALL` (`>= 73.4%` empirical benchmark — mid-action Frame 0, close face, doubter/laughter in `0–3s`, sharp twist/loop in final 2–3s!).
3. **Complete YouTube Packaging Kit (`out/<slug>_youtube_kit/`)**:
   - Always emit `script.md`, `title_options.json` (`<= 45` chars, zero thumbnail word duplication), `description.txt` (`>= 3` chapters starting at `00:00`), `tags.txt`, `pinned_comment.txt`, `thumbnail_brief.json`, and `retention_checklist.md`.
4. **RicksClips Structured Continuous Cameras (`src/camera_choreo_v12.py`)**:
   - **Zero dead/static cameras (`min_dp >= 0.0012m/f`)** using single-bell `_bell_alive(u)` (`peaks <= 1` on non-impact shots), zero consecutive identical scales (`WS -> MCU -> ECU -> CU -> MS -> OTS -> LOW -> HIGH -> TRACK -> DUTCH`), damped impact pulses only on real slams, and macro-cone clearance so passing actors never block prop ECUs!
5. **Curved-Spine Armatures + Aligned Bone Sockets + Free Locomotion (`src/dino_rig_v10.py`, `src/v12_scene_builder.py`)**:
   - Authentic bipedal 3-joint walk OR quadruped diagonal-trot gait with curved-spine S-wave (`spine_bend > 0.04m`), real clearing travel spans (`LEAD >= 3.0m`, `RIVAL >= 4.0m`, `SIDE >= 1.4m`), and hidden legacy caps.
6. **Audio & Log Hygiene**:
   - Uniform voice (`Gemini 2.5 Charon` or `edge-tts`), `1-word ALL-CAPS` captions at `y=0.72`, `-14.0 LUFS ± 1.5 / TP <= -1.0 dBTP`. Redirect verbose Blender logs to `logs/*.log`. Never auto-upload to YouTube without explicit user confirmation.
