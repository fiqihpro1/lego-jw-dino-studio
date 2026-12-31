# LEGO Roblox Dinosaur 3D YouTube Short Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a 26–30 second, 9:16 (`1080×1920`, `24 fps`) 3D Cycles OptiX stop-motion YouTube Short titled *"Raja Hutan LEGO... Katanya"* where 100% of characters, terrain, flora, clouds, water, animals, and FX are procedurally brick-built LEGO geometry in a LEGO Roblox style, paired with expressive Indonesian voiceover, LEGO/comedy SFX, BGM, and punchy Shorts subtitles.

**Architecture:** The project lives at `c:\Users\WINDOWS 11\Downloads\Praktikum Database\lego-roblox-dino-short` as a pure Python + Blender 5.3 headless pipeline. First, expressive Indonesian voiceover lines are generated and measured to lock the exact 9-shot frame timeline (`data/timeline.json`) and mastered audio (`audio/master_mix.wav`). Next, a shared LEGO LDU-scaled brick library (`src/lego_bricks.py` + `src/lego_materials.py`) constructs the 360° static canyon + parented moving BUKIT-SAURUS plateau (`src/lego_world.py`) and articulated brick-built characters/props (`src/lego_characters.py`), passing a Stage 1 Lookdev QA render gate before choreographing all 9 stop-motion shots (`src/animate_shots.py`, Stage 2 9-Shot QA gate) and running the final smart-frame Cycles OptiX render and FFmpeg composite (`src/render_and_composite.py`, Stage 3 decoded MP4 QA gate).

**Tech Stack:** Blender 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, Cycles OptiX on NVIDIA RTX 4050 6 GB), Python 3 (`google-genai`, `edge-tts`, `numpy`, `scipy`, `Pillow`, `pytest`), FFmpeg 8.0.1.

**Spec:** `C:\Users\WINDOWS 11\.gemini\antigravity\brain\219473b3-731e-4711-a1b1-6e93802cddde\lego-roblox-dino-design.md`

## Global Constraints

- **Output format:** `1080×1920` (9:16 vertical), `24 fps` H.264 High Profile (`yuv420p`, `-movflags +faststart`), total duration strictly `26.0–30.0 s`.
- **100% Brick-Built Rule:** Zero smooth organic meshes (no smooth terrain, icosphere trees, flat alpha foliage, or fluid/smoke sims). Every object uses LEGO grid geometry: `P = 0.08 m` (1 stud pitch), `PLATE_H = 0.032 m`, `BRICK_H = 0.096 m`, `STUD_R = 0.024 m`, `STUD_H = 0.017 m`, `SEAM_GAP = 0.0012 m`, `BEVEL_W = 0.0016 m`.
- **Blender 5.3 API compliance:** Use `bpy_extras.anim_utils.action_ensure_channelbag_for_slot(action, slot)` (never `action.fcurves`), Principled BSDF 4.x/5.x sockets (`Subsurface Weight`, `Coat Weight`, `Transmission Weight`, `Emission Color`, `Emission Strength`), `SkyTexture.sun_disc = False` when using a Sun lamp, `scene.render.use_persistent_data = False`, and avoid deprecated `material.use_nodes = True` / `scene.node_tree`.
- **Stop-motion animation policy:** All character, expression, foliage, water, cloud, and stud-scatter animations use `CONSTANT` keyframes stepped every 2 frames (`12 fps` on a `24 fps` timeline). Camera is stepped `12 fps` on S01, S02, S03, S05, S06, S07, S09 and smooth `24 fps` on S04 (tracking) and S08 (crash pullback).
- **Cycles OptiX settings (RTX 4050 6 GB):** `CYCLES` + `OPTIX`, `AgX - Medium High Contrast`, `exposure = 0.15`, adaptive sampling (`threshold = 0.035`, `samples = 32..48`), `OPTIX` denoiser (`ALBEDO_NORMAL`), `max_bounces = 6`, `diffuse = 3`, `glossy = 4`, `transmission = 6`, `transparent_max_bounces = 6`, caustics off, macro DOF (`aperture_fstop = 3.2..4.5`) locked to `Focus_Target`.
- **Audio & Subtitle standards:** Primary VO via `gemini-2.5-flash-preview-tts` (3 voices: Narator `Charon`, T-Rex `Puck`, Roblox Noob `Aoede`), automatic `edge-tts` fallback with phonetic normalization. Master audio normalized to `-14.0 LUFS` (`±1.2 LU`) and `True Peak <= -1.5 dBTP`. Subtitles centered horizontally inside safe vertical band `y = 66%–75%` of frame height.
- **SSD Guard & Platform:** Windows PowerShell 5.1; long Blender render runs MUST redirect stdout/stderr to log files (`*> logs\...log`) and never stream verbose render progress to stdout.

## Review Focus

1. **Blender 5.3 Slotted-Action Stepping Failure:** Setting `CONSTANT` interpolation via deprecated `action.fcurves` crashes Blender 5.3. *Pinned by test in Task 6.*
2. **Expression / Visibility Overlap & Persistent-Data Ghosting:** Two T-Rex face expression collections simultaneously visible (`hide_render == False`) or `use_persistent_data == True` causes corrupted faces across frames. *Pinned by tests in Task 5 & Task 6.*
3. **RTX 4050 6 GB VRAM Exhaustion from Un-instanced Bricks:** Duplicating mesh data per brick explodes VRAM on 2,000+ bricks. Mesh data-block count must remain `<= 90` while object count scales to thousands. *Pinned by tests in Task 1 & Task 4.*
4. **TTS Fallback Phonetic Glitch & Audio-Video Drift / Loudness Violation:** Elongated spelling (`"NASIBBBB!!"`) breaks `edge-tts` pronunciation if fallback triggers, or final MP4 drifts from WAV duration / exceeds `-1.0 dBTP`. *Pinned by tests in Task 2, Task 3 & Task 7.*
5. **Camera Obstruction, Horizon Void on S08 Pullback & Shorts UI Subtitle Overlap:** Trees blocking camera ray to `Focus_Target`, missing canyon backdrop during S08 pullback, or subtitles bleeding into YouTube Shorts bottom UI (`y > 76%`). *Pinned by tests in Task 4, Task 6 & Task 7.*

---

## File Map

| File | Responsibility |
| :--- | :--- |
| `src/config.py` | LEGO dimension constants, ABS linear RGB palette, shot scripts, paths, and `ShotTiming` schema. |
| `src/lego_materials.py` | Cached Blender 5.3 opaque & translucent ABS plastic shaders with subtle micro-roughness/mold bump. |
| `src/lego_bricks.py` | Instanced `bmesh` brick primitive cache (bricks, plates, tiles, slopes, wedges, rounds, cones, grass, flowers, wheels) and grid placement API. |
| `src/audio_vo.py` | Gemini 2.5 TTS + `edge-tts` fallback VO synthesizer and `data/timeline.json` frame-range builder. |
| `src/audio_sfx_mix.py` | Procedural LEGO ABS click/clack & comedy SFX synthesizer, comedy BGM arranger, 2-pass `-14 LUFS` FFmpeg mixer, and `data/subtitles.json` emitter. |
| `src/lego_world.py` | 360° static brick canyon + volcano ring, parented moving `BUKIT-SAURUS` Ankylosaurus plateau, brick trees/grass/flowers/mushrooms/stream/clouds. |
| `src/lego_characters.py` | Articulated brick-built T-Rex (with 6 swappable expressions + loose tooth + claw sockets), Ayam + snap-build Skateboard, Roblox Noob + COD box, background animals, meteor & stud scatter pool. |
| `src/scene_setup.py` | Blender 5.3 Cycles OptiX render/world/sun/DOF configuration and Stage 1 Lookdev QA multi-panel renderer. |
| `src/animate_shots.py` | 9-shot stop-motion choreography (`S01`–`S09`), Blender 5.3 slotted-action keyframing, master `.blend` exporter, and Stage 2 9-shot keyframe grid generator. |
| `src/render_and_composite.py` | Resumable Cycles OptiX smart-frame renderer, 24fps frame expander, PIL/FFmpeg punchy subtitle compositor, final MP4/thumbnail/16-frame QC contact sheet generator & audit. |

---

### Task 1: Project Scaffold, Constants & Instanced LEGO Brick/Material Engine

**Files:**
- Create: `lego-roblox-dino-short/src/__init__.py`
- Create: `lego-roblox-dino-short/src/config.py`
- Create: `lego-roblox-dino-short/src/lego_materials.py`
- Create: `lego-roblox-dino-short/src/lego_bricks.py`
- Test: `lego-roblox-dino-short/tests/test_lego_bricks_blender.py`

**Interfaces:**
- Consumes: None (foundation module).
- Produces:
  - `src/config.py`: `PROJECT_ROOT`, `BLENDER_EXE`, `P = 0.08`, `PLATE_H = 0.032`, `BRICK_H = 0.096`, `STUD_R = 0.024`, `STUD_H = 0.017`, `SEAM_GAP = 0.0012`, `BEVEL_W = 0.0016`, `FPS = 24`, `RES_W = 1080`, `RES_H = 1920`, `LEGO_COLORS: dict[str, tuple[float, float, float]]`, `TRANS_COLORS: dict[str, tuple[float, float, float, float]]`, `SHOT_SCRIPTS: list[dict]`.
  - `src/lego_materials.py`: `get_lego_material(color_name: str) -> bpy.types.Material`, `clear_material_cache() -> None`.
  - `src/lego_bricks.py`: `clear_mesh_cache() -> None`, `get_brick_mesh(kind: str, sx: int = 1, sy: int = 1, plates: int = 3, studs: bool = True) -> bpy.types.Mesh`, `place_brick(collection: bpy.types.Collection, kind: str, color_name: str, gx: float, gy: float, gp: float, sx: int = 1, sy: int = 1, plates: int = 3, studs: bool = True, rot_z_deg: float = 0.0, parent: bpy.types.Object | None = None, name: str | None = None) -> bpy.types.Object`, `grid_to_world(gx: float, gy: float, gp: float) -> tuple[float, float, float]`.

- [ ] **Step 1: Create directory layout and write failing Blender test `tests/test_lego_bricks_blender.py`**

Create folders `src/`, `tests/`, `data/`, `audio/vo/`, `audio/sfx/`, `scenes/`, `renders/qa/`, `renders/frames/`, `out/`, `logs/` under `lego-roblox-dino-short/`. Write `tests/test_lego_bricks_blender.py` (executed inside Blender `--background --python`) asserting:
- `grid_to_world(1, 2, 3)` returns `(0.08, 0.16, 0.096)` within `1e-6`.
- `get_brick_mesh` supports kinds `"brick"`, `"tile"`, `"round"`, `"slope45"`, `"cheese"`, `"curved"`, `"inv_slope"`, `"wedge_l"`, `"wedge_r"`, `"cone"`, `"grass"`, `"flower"`, `"dome"`, `"wheel"`, `"cylinder"` with non-zero beveled geometry and raised studs where `studs=True`.
- Placing 200 bricks of 6 kinds produces `200` scene objects sharing `<= 12` unique `bpy.data.meshes` (pins Review Focus #3: instanced mesh cache for 6 GB VRAM).
- `get_lego_material("bright_green")` has Principled BSDF with `IOR == 1.46`, `Coat Weight >= 0.20`, `Subsurface Weight > 0`, and `get_lego_material("trans_light_blue")` has `Transmission Weight >= 0.85`.

- [ ] **Step 2: Run test in Blender to verify it fails**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_lego_bricks_blender.py"`
Expected: FAIL with `ModuleNotFoundError: No module named 'src.config'`.

- [ ] **Step 3: Implement `src/config.py`, `src/lego_materials.py`, and `src/lego_bricks.py`**

- `src/config.py`: Define exact LEGO LDU-10× constants, full LEGO/Roblox color palette (`bright_green`, `dark_green`, `lime`, `sand_yellow`, `bright_yellow`, `bright_red`, `dark_red`, `bright_blue`, `medium_blue`, `reddish_brown`, `dark_brown`, `dark_tan`, `tan`, `light_bluish_gray`, `dark_bluish_gray`, `white`, `black`, `bright_orange`, `pink`, `magenta`, plus translucent `trans_light_blue`, `trans_medium_blue`, `trans_clear`, `trans_orange`, `trans_yellow`, `trans_red`), and the 9 shot script specs (`S01`–`S09` with speaker, Indonesian spoken text, fallback normalized text, subtitle chunks, camera mode `"stepped"` or `"smooth"`).
- `src/lego_materials.py`: Build Blender 5.3 Principled BSDF materials without deprecated `material.use_nodes = True`; opaque ABS uses subtle `ShaderNodeTexNoise` routed into `Roughness` (`0.14–0.21`) and `ShaderNodeBump` (`strength=0.014`), `IOR=1.46`, `Coat Weight=0.25`, `Subsurface Weight=0.06`. Translucent ABS uses `Transmission Weight=0.88`, `Roughness=0.06`, `IOR=1.49`, plus soft `Emission Strength` (`1.2–2.2`) on `trans_orange`/`trans_yellow`/`trans_red`.
- `src/lego_bricks.py`: Build cached `bmesh` generators for all 15 brick kinds. Inset outer brick footprint by `SEAM_GAP = 0.0012 m` per side, bevel edges (`width=BEVEL_W, segments=2`), add top stud cylinders (`STUD_R=0.024, STUD_H=0.017`, 16-gon smooth cylinder sides + beveled top lip) for every `(ix, iy)` stud position when `studs=True`, and keep planar faces flat / cylinder sides smooth. Cache by `(kind, sx, sy, plates, studs)` in `_MESH_CACHE`.

- [ ] **Step 4: Run Blender test to verify it passes**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_lego_bricks_blender.py"`
Expected: PASS (`ALL BRICK ENGINE TESTS PASSED`), exit code `0`.

---

### Task 2: Expressive Indonesian Voiceover & Master Shot Timeline Lock

**Files:**
- Create: `lego-roblox-dino-short/src/audio_vo.py`
- Test: `lego-roblox-dino-short/tests/test_audio_vo.py`
- Outputs: `lego-roblox-dino-short/audio/vo/S01.wav..S09.wav`, `lego-roblox-dino-short/data/timeline.json`

**Interfaces:**
- Consumes: `src.config.SHOT_SCRIPTS`, `src.config.FPS`, `src.config.PROJECT_ROOT`.
- Produces:
  - `src/audio_vo.py`: `normalize_for_edge_tts(text: str) -> str`, `synthesize_shot_vo(shot_id: str, speaker: str, text: str, emotion: str, out_wav: Path, engine: str = "auto") -> dict`, `build_all_vo_and_timeline(engine: str = "auto") -> dict`.
  - `data/timeline.json`: `{ "fps": 24, "total_frames": int, "total_duration_s": float, "engine_used": str, "shots": [{ "shot_id", "speaker", "text", "start_frame", "end_frame", "start_s", "end_s", "duration_s", "vo_path", "vo_offset_s", "vo_duration_s", "camera_mode", "render_frames": list[int] }] }`.

- [ ] **Step 1: Write failing test `tests/test_audio_vo.py`**

Test assertions:
- `normalize_for_edge_tts("NASIBBBB!! GAWAT—")` collapses repeated consonant/vowel runs (`>=3` identical letters -> `1` or natural word `"NASIB!"`) and strips em-dashes so `edge-tts` never stutters (pins Review Focus #4).
- `build_all_vo_and_timeline()` produces 9 readable WAV files (`24000` or `48000` Hz mono/stereo, non-silent RMS > `-45 dBFS`) and valid `data/timeline.json`.
- Contiguous shot coverage: `shots[0]["start_frame"] == 0`, `shots[i]["start_frame"] == shots[i-1]["end_frame"]`, all shot frame counts are even integers (aligned to *on twos* grid!), `26.0 <= total_duration_s <= 30.0`.
- For `"stepped"` shots (`S01, S02, S03, S05, S06, S07, S09`), `render_frames` contains only even offsets (`(f - start) % 2 == 0`); for `"smooth"` shots (`S04, S08`), `render_frames` contains every frame `[start_frame .. end_frame - 1]`.

- [ ] **Step 2: Run pytest to verify it fails**

Run: `pytest "lego-roblox-dino-short\tests\test_audio_vo.py" -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `src/audio_vo.py`**

- Load `GEMINI_API_KEY` from environment (or workspace `.env` fallback if needed). Primary engine: `google.genai.Client()` calling `gemini-2.5-flash-preview-tts` with `response_modalities=["AUDIO"]`, per-speaker voice config (`narrator -> "Charon"`, `trex -> "Puck"`, `noob -> "Aoede"`) and acting direction prefix in Indonesian (e.g. dramatic trailer voice for S01, confused/angry shouting for S02/S04, panicked cutoff for S05, deadpan cheerful courier for S06, proud boasting for S07, receding yell for S09).
- Automatically trim leading/trailing silence (`< -42 dBFS`) via `numpy`, resample to `48000 Hz` mono 16-bit PCM WAV, and if Gemini fails (429/network), uniformly fall back to `edge-tts` (`id-ID-ArdiNeural` / `id-ID-GadisNeural`) with `normalize_for_edge_tts()` + FFmpeg pitch/tempo comedy shaping so one video never mixes voices inconsistently.
- Compute shot durations by taking `max(target_min_s, vo_duration_s + pad_pre + pad_post)` rounded to an even frame count (`24 fps`), clamping total duration within `26.0–30.0 s`, and write `data/timeline.json`.

- [ ] **Step 4: Run pytest & generate real VO + `data/timeline.json`**

Run: `pytest "lego-roblox-dino-short\tests\test_audio_vo.py" -v`
Expected: PASS; `audio/vo/S01.wav..S09.wav` and `data/timeline.json` exist with total duration `26.0–30.0 s`.

---

### Task 3: Procedural LEGO SFX, Comedy BGM, `-14 LUFS` Master Mix & Subtitle Track

**Files:**
- Create: `lego-roblox-dino-short/src/audio_sfx_mix.py`
- Test: `lego-roblox-dino-short/tests/test_audio_mix.py`
- Outputs: `lego-roblox-dino-short/audio/master_mix.wav`, `lego-roblox-dino-short/data/subtitles.json`

**Interfaces:**
- Consumes: `data/timeline.json`, `audio/vo/S01.wav..S09.wav`.
- Produces:
  - `src/audio_sfx_mix.py`: `synth_lego_click(duration_s: float, seed: int) -> np.ndarray`, `synth_stud_scatter(count: int, duration_s: float, seed: int) -> np.ndarray`, `synth_comedy_bgm(timeline: dict, sr: int = 48000) -> np.ndarray`, `build_master_audio_and_subtitles(timeline_path: Path) -> dict`.
  - `data/subtitles.json`: `list[{ "shot_id", "speaker", "start_s", "end_s", "text", "highlight_words": list[str], "y_norm": float }]`.

- [ ] **Step 1: Write failing test `tests/test_audio_mix.py`**

Test assertions:
- `build_master_audio_and_subtitles()` writes `audio/master_mix.wav` (`48000 Hz`, stereo) whose duration matches `timeline["total_duration_s"]` within `±0.05 s`.
- FFmpeg `ebur128` loudness audit on `audio/master_mix.wav` confirms Integrated Loudness in `[-15.2, -12.8] LUFS` and `True Peak <= -1.5 dBTP` (pins Review Focus #4).
- `data/subtitles.json` covers all 9 shots with non-empty text, `0.66 <= y_norm <= 0.75` (pins Review Focus #5: Shorts safe zone above bottom UI), and `start_s < end_s <= total_duration_s`.

- [ ] **Step 2: Run pytest to verify it fails**

Run: `pytest "lego-roblox-dino-short\tests\test_audio_mix.py" -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `src/audio_sfx_mix.py`**

- Synthesize authentic tactile **ABS plastic LEGO SFX** in `numpy`/`scipy` (`48000 Hz`): crisp high-Q dual-band resonant plastic clicks (`2.8 kHz + 6.4 kHz` decay bursts for brick snap), rapid cascading *snap-build* arpeggio clicks (S04 skateboard & S07 robot arms), multi-grain tumbling stud scatter (S01 leaves, S06 meteor explosion, S09 sneeze rain), hollow plastic *stomp* thuds (S02), T-Rex comedic brassy roar + tooth *ting!* bell (S01/S03), comedic *record scratch* & *boing* (S02), chicken *squawk* + plastic rolling wheels + eye *pop* (S03/S04), meteor whistle + impact *boom* + courier bike bell (S05/S06), heroic *ding!* (S07), deep canyon *rumble* + *vine boom* (S08), and giant comedic *HAAACHIIIM!* sneeze + receding Doppler echo on T-Rex's S09 shout.
- Synthesize playful quirky marimba/pizzicato/bass comedy BGM (`124 BPM`) with intentional *music-drop silences* at S02 (*record scratch*), S05 (dramatic low drone tension), S06 (courier deadpan pause), and S08 (earthquake shock stop).
- Duck BGM `-6 dB` under active VO, mix stereo stems, apply 2-pass FFmpeg `loudnorm=I=-14.0:TP=-1.8:LRA=6.0`, and emit `data/subtitles.json` synced to each shot's `vo_offset_s` & `vo_duration_s` at `y_norm = 0.70`.

- [ ] **Step 4: Run pytest to verify it passes**

Run: `pytest "lego-roblox-dino-short\tests\test_audio_mix.py" -v`
Expected: PASS; `audio/master_mix.wav` clears `-14 LUFS` / `<= -1.5 dBTP` and `data/subtitles.json` is validated.

---

### Task 4: 100% Brick-Built 360° Canyon, BUKIT-SAURUS & Lush LEGO Environment

**Files:**
- Create: `lego-roblox-dino-short/src/lego_world.py`
- Test: `lego-roblox-dino-short/tests/test_lego_world_blender.py`

**Interfaces:**
- Consumes: `src.config`, `src.lego_bricks.place_brick`, `src.lego_bricks.grid_to_world`.
- Produces:
  - `src/lego_world.py`: `build_world() -> dict` returning handles:
    - `"canyon_col"`, `"plateau_parent"` (`Empty` at world origin, rises `+2.4 m` in S08), `"bukit_saurus"` (`dict` with `root`, `head`, `jaw`, `neck`, `eyelid_l`, `eyelid_r`, `legs: [FL, FR, BL, BR]`, `tail`, `shell_root`), `"falling_leaves": list[Object]` (8 animated brick leaf plates under hero tree), `"stream_ripples": list[Object]` (trans-clear/white ripple studs), `"clouds": list[Object]` (12 brick-built white cloud clusters), `"apple_pedestal_world": tuple[float, float, float]`, `"tree_bird_perch_world": tuple[float, float, float]`, `"frog_spot_world": tuple[float, float, float]`.

- [ ] **Step 1: Write failing Blender test `tests/test_lego_world_blender.py`**

Test assertions:
- `handles = build_world()` creates `plateau_parent`, `bukit_saurus` with 4 legs + head + tail, `>= 8` falling leaves, `>= 12` stream ripples, `>= 10` brick clouds, and `>= 1,200` total brick objects.
- Instancing VRAM check: unique `len(bpy.data.meshes) <= 90` (pins Review Focus #3).
- 360° horizon coverage check: canyon ring cliffs + volcano enclose `[-16 m, +16 m]` across all 4 quadrants so zero camera angle sees void beneath or behind the rising plateau (pins Review Focus #5).
- Moving `plateau_parent.location.z = 2.4` lifts all plateau trees, grass, flowers, mushrooms, stream tiles, and the apple pedestal upward together while static canyon floor/cliffs/volcano remain at `z <= 0`.

- [ ] **Step 2: Run Blender test to verify it fails**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_lego_world_blender.py"`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `src/lego_world.py`**

- **Static 360° Canyon & Volcano Ring (`Canyon_Static`):** Deep dark-tan & bluish-gray stepped brick canyon floor (`z = -2.4 m` beneath the plateau pocket, stepping up to outer perimeter cliffs `z = +3.5..+7.5 m` in 360° ring built from large `2x4` / `2x6` bricks and `45°` gray/brown slopes, plus a towering brick volcano in the back-right horizon topped with glowing `trans_orange`/`trans_yellow` lava studs!).
- **BUKIT-SAURUS Ankylosaurus Giant (`BukitSaurus_Root`):** Built directly underneath and merged into `Plateau_Parent`:
  - Wide stepped green domed brick shell (`~64 × 56 studs` plateau surface at `z = 0.0 m`, contoured with `bright_green`, `dark_green`, `lime`, `dark_tan` stepped plates + dense studs), rimmed with dark-green armored spikes (`slope45`).
  - **4 colossal articulated brick pillar legs** folded tucked beneath the canyon pocket during S01–S07 and extending downward as `Plateau_Parent` rises `+2.4 m` in S08!
  - **Colossal brick neck, armored Ankylosaurus head** (with sleepy `2x2` round tile eyes + hinged eyelids + wide brick snout/nostrils for the S09 sneeze!), and **spiked brick club tail** emerging from the opposite side in S08.
- **Lush 100% LEGO Surface Details (all parented to `Plateau_Parent`):**
  - **7 Hero & Midground Brick Trees:** Stacked `2x2` brown cylinder/brick trunks + root slopes + multi-tiered overlapping green `2x4`/`2x2`/`wedge` brick canopies packed with studs (zero spheres!), plus 8 separable leaf plates on the main hero tree (`falling_leaves`).
  - **Dense LEGO Flora:** 80+ 3-prong `grass` stems, 45+ colorful 5-petal `flower` clusters (`bright_yellow`, `bright_red`, `pink`, `bright_blue`), 12 brick fern bushes, and 8 red-and-white brick `mushroom` clusters.
  - **LEGO Stream & Pond:** Stepped recess filled with `trans_light_blue` and `trans_medium_blue` tiles/plates + 16 animated `trans_clear`/`white` 1×1 round ripple studs + stepped gray rock banks.
  - **Apple Stone Pedestal:** Clear playable stage center-right (`gx=10, gy=-2`) with clean walking lane for T-Rex and skateboarding lane for Chicken.
  - **12 Brick-Built White Clouds:** Floating at `z = 5.5..9.5 m`, assembled from stepped `2x4`, `2x2`, `curved` slopes, and white `round` plates.

- [ ] **Step 4: Run Blender test to verify it passes**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_lego_world_blender.py"`
Expected: PASS (`ALL WORLD TESTS PASSED`).

---

### Task 5: Brick-Built Hero Characters, Props, Cycles Lookdev Setup & Stage 1 Visual QA Gate

**Files:**
- Create: `lego-roblox-dino-short/src/lego_characters.py`
- Create: `lego-roblox-dino-short/src/scene_setup.py`
- Test: `lego-roblox-dino-short/tests/test_stage1_lookdev_blender.py`
- Outputs: `lego-roblox-dino-short/renders/qa/stage1_trex_closeup.png`, `stage1_environment.png`, `stage1_chicken_noob.png`, `stage1_bukit_saurus.png`

**Interfaces:**
- Consumes: `src.config`, `src.lego_bricks`, `src.lego_materials`, `src.lego_world.build_world`.
- Produces:
  - `src/lego_characters.py`: `build_all_characters_and_props(plateau_parent: bpy.types.Object) -> dict` returning `"trex"` (rig with `root, body, neck, head, jaw, loose_tooth, arm_l, arm_r, claw_l, claw_r, leg_l, leg_r, tail_segs[4], expressions: dict[str, list[Object]], eye_pop_l, eye_pop_r`), `"chicken"` (`root, body, head, beak, wing_l, wing_r, leg_l, leg_r, eyebrow_smug`), `"skateboard"` (`root, parts: list[Object]` for snap-build), `"noob"` (`root, body, head, arm_l, arm_r, leg_l, leg_r, cap`), `"apple"`, `"cod_box"`, `"meteor"` (`root, shell_l, shell_r, fire_studs`), `"birds": list[dict]`, `"frog": dict`, `"butterflies": list[dict]`, `"mark_question"`, `"mark_exclaim"`, `"stud_pool": list[Object]` (80 brick studs for dust/explosion/sneeze FX), and helper `set_trex_expression(trex: dict, expr_name: str, frame: int | None = None) -> None`.
  - `src/scene_setup.py`: `configure_cycles_optix(scene: bpy.types.Scene, samples: int = 36) -> None`, `setup_lighting_and_sky(scene: bpy.types.Scene) -> dict` (returns `sun, world_nodes, focus_target, camera`), `set_sky_mood(light_rig: dict, mood: str, frame: int | None = None) -> None` (`"daylight"` vs `"meteor_doom"`).

- [ ] **Step 1: Write failing Blender test & Stage 1 QA renderer `tests/test_stage1_lookdev_blender.py`**

Test assertions:
- `build_all_characters_and_props()` creates T-Rex (`>= 75` bricks), Chicken (`>= 12` bricks), Skateboard (`>= 10` snap-parts), Roblox Noob (`>= 20` bricks), Meteor, Apple, COD Box, Robot Claws, Birds, Frog, Butterflies, `?`/`!` brick signs, and `>= 70` scatter studs.
- `set_trex_expression(trex, "shock")` sets `hide_render=False` on ONLY `"shock"` face objects and `hide_render=True` on all other 5 expression sets (`fierce, confused, angry, smug, doom`) — pins Review Focus #2!
- `configure_cycles_optix(scene)` sets `scene.render.engine == 'CYCLES'`, `scene.render.use_persistent_data == False`, `AgX` + `AgX - Medium High Contrast`, `transmission_bounces >= 6`, and `sun_disc == False` on any Sky node.
- Renders 4 Stage 1 Lookdev QA PNGs (`720×960` fast high-clarity Cycles OptiX preview) to `renders/qa/stage1_*.png` and asserts each file exists and is `> 50 KB`.

- [ ] **Step 2: Run Blender test to verify it fails**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_stage1_lookdev_blender.py"`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `src/lego_characters.py` and `src/scene_setup.py`**

- `src/lego_characters.py`:
  - **T-Rex ("REX-01"):** Iconic LEGO Creator × Roblox stud-heavy T-Rex (~1.45 m tall in 10× LDU scale = ~15 bricks tall!): chunky studded torso (`bright_green` + `sand_yellow` belly plates + `dark_green` dorsal slope spines), muscular multi-tiered brick thighs/shins + 3 white `cheese` slope claws per foot, 4-segment articulated studded tail, **hilariously tiny 2-stud arms** (`arm_l`, `arm_r`), big blocky-sloped head with **hinged lower jaw**, upper/lower rows of white `cheese` slope teeth (1 front tooth is separate `loose_tooth`!), 6 swappable brick eye/eyebrow expression groups (`fierce, confused, shock, angry, smug, doom`) + pop-out eyeball tiles (`eye_pop_l/r`), and hidden-by-default **giant silver/yellow LEGO Robot Grabber Claws** parented to `arm_l/arm_r` for S07!
  - **Ayam LEGO:** 14-brick adorable/smug white chicken with red `cheese`/plate comb, yellow beak, hinged wings, yellow feet, and thick black tiltable smug eyebrow tile.
  - **Skateboard LEGO:** 12-part brick deck (bright red/yellow tiles + 4 black rubber/stud wheels + axles) stored cleanly so S04 snaps each part from ground onto the board!
  - **Roblox Noob LEGO:** Classic R6 blocky proportions built from bricks with prominent studs on head & shoulders (yellow head + printed brick eyes/smile tiles, blue torso, yellow arms, green legs, red/white brick courier cap) + brown brick COD package box.
  - **Background LEGO Wildlife & FX:** 2 colorful 5-brick birds perched in tree, 1 lime 5-brick frog by the trans-blue stream, 2 3-brick butterflies, glossy red brick apple with green 1×1 stem & leaf, giant gray-brick Meteor with 2 hinged halves + glowing `trans_orange`/`trans_yellow`/`trans_red` flame cones/studs, brick `?` and `!` signs, and 80 colorful `1x1` round studs for dust/angry steam/explosion/sneeze scatter.
- `src/scene_setup.py`: Enable OptiX GPU device cleanly (`prefs.compute_device_type = 'OPTIX'`, enable RTX GPU, fallback CUDA/CPU gracefully if needed), configure `AgX - Medium High Contrast`, `exposure = 0.15`, `use_persistent_data = False`, painted vertical sky gradient + `Sun` lamp (`angle = radians(2.8)`, warm daylight `energy = 4.2`, shifting to ominous dim red-amber `energy = 1.6` on `"meteor_doom"`), plus `Camera` (`1080×1920`, `dof.use_dof = True`, `focus_object = Focus_Target`, `aperture_fstop = 3.6`).

- [ ] **Step 4: Run Stage 1 test & visually inspect all 4 Lookdev QA renders!**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_stage1_lookdev_blender.py" *> "lego-roblox-dino-short\logs\stage1_lookdev.log"; Get-Content "lego-roblox-dino-short\logs\stage1_lookdev.log" -Tail 30`
Expected: PASS and 4 PNGs written. Inspect all 4 `renders/qa/stage1_*.png` via `read_file` (or subagent if context is heavy) to verify 100% brick detail, ABS plastic gloss, zero clipping, readable T-Rex face/tiny arms, lush LEGO trees/grass/flowers/clouds/stream, Ayam/Noob, and BUKIT-SAURUS. Fix any visual flaw before proceeding to Task 6!

---

### Task 6: 9-Shot Stop-Motion Choreography, Master Scene & Stage 2 Keyframe QA Gate

**Files:**
- Create: `lego-roblox-dino-short/src/animate_shots.py`
- Test: `lego-roblox-dino-short/tests/test_stage2_animation_blender.py`
- Outputs: `lego-roblox-dino-short/scenes/master_lego_dino.blend`, `lego-roblox-dino-short/renders/qa/stage2_9shots_grid.jpg`

**Interfaces:**
- Consumes: `data/timeline.json`, `src.lego_world.build_world`, `src.lego_characters.build_all_characters_and_props`, `src.lego_characters.set_trex_expression`, `src.scene_setup`.
- Produces:
  - `src/animate_shots.py`: `key_stepped(obj, data_path: str, frame: int) -> None`, `key_smooth(obj, data_path: str, frame: int) -> None`, `animate_full_movie(timeline_path: Path, save_blend_path: Path) -> dict`, `render_stage2_9shot_grid(blend_path: Path, timeline_path: Path, out_grid: Path) -> Path`.

- [ ] **Step 1: Write failing Blender test `tests/test_stage2_animation_blender.py`**

Test assertions:
- `animate_full_movie()` saves `scenes/master_lego_dino.blend` and sets `scene.frame_start == 0`, `scene.frame_end == timeline["total_frames"] - 1`, `scene.render.fps == 24`.
- Blender 5.3 Slotted-Action Check: inspecting `trex["body"].animation_data.action` via `anim_utils.action_ensure_channelbag_for_slot` verifies all location/rotation keyframes have `interpolation == 'CONSTANT'` (pins Review Focus #1).
- Expression Mutual-Exclusion Sweep: across all 9 shot midpoints, exactly ONE T-Rex expression group is visible (`hide_render == False`) at every tested frame (pins Review Focus #2).
- Camera Obstruction Raycast Sweep: across all 9 shot midpoints, casting a Blender `scene.ray_cast()` from `camera.matrix_world.translation` toward `Focus_Target` confirms the camera is NOT occluded by a tree trunk or cliff brick blocking the subject (pins Review Focus #5).
- Renders 1 keyframe per shot (`S01`–`S09`) and stitches `renders/qa/stage2_9shots_grid.jpg` (`3×3` labeled contact sheet).

- [ ] **Step 2: Run Blender test to verify it fails**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_stage2_animation_blender.py"`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `src/animate_shots.py`**

Choreograph all 9 shots tightly synchronized to `data/timeline.json` (all character/prop/environment poses stepped every 2 frames via Blender 5.3 slotted-action `CONSTANT` keyframes; ambient stream ripples, brick clouds, and butterfly motion animated *on twos* across the whole timeline):
- **S01 (Hook Roar):** Frame 0 opens mid-roar! Low-angle dramatic hero camera. T-Rex jaws wide, tail whipping, hero tree shaking stepped, 8 brick leaf plates tumbling down, 2 brick birds launching away in stepped arcs.
- **S02 (Tiny-Arm Fail):** Side three-quarter shot. T-Rex stomps toward the glossy red LEGO Apple (dust studs popping at feet), reaches forward — 2-stud arms fall hilariously short! T-Rex tiptoes/hops frantically, swaps to `confused` expression, 3D brick `?` pops above head.
- **S03 (Chicken Heist + Loose Tooth):** Two-shot with Ayam LEGO strolling out. T-Rex roars (`fierce`) → `loose_tooth` pops out and bounces onto grass! Ayam unbothered, hops onto pedestal, grabs apple in beak, tilts smug eyebrow.
- **S04 (Snap-Build Skateboard Escape):** Smooth `24 fps` lateral tracking camera! In 0.5s, 12 skateboard brick pieces snap from scattered ground positions into assembled Skateboard under Ayam; Ayam zips across the flower/grass meadow; T-Rex swaps to `shock` + `angry`, eyeballs (`eye_pop_l/r`) pop 2 studs forward and snap back, red steam studs puff from head!
- **S05 (Meteor Doom):** Sky shifts to `"meteor_doom"` dramatic lighting! Worm's-eye look past brick clouds as giant flaming brick Meteor descends; quick cut to T-Rex (`doom`), Ayam, and Frog by stream all looking straight up wide-eyed.
- **S06 (COD Courier Twist):** Meteor smashes onto Ayam — 40+ stud explosion scatters everywhere, Ayam launches into bushes, apple bounces right next to T-Rex! Meteor halves hinge open *stepped* (`shell_l/r`), lighting returns to `"daylight"`, Roblox Noob steps out coolly holding the brick COD box!
- **S07 (Robot Claw Snap-Build):** Front hero shot. COD box bursts and snap-builds onto T-Rex's tiny arms as giant silver/yellow LEGO Robot Grabber Claws! T-Rex swaps to `smug`, extends claws effortlessly, picks up the red apple, raises it in triumph.
- **S08 (BUKIT-SAURUS Reveal — Smooth 24fps Crash Pullback):** Just as T-Rex opens jaw to bite apple, camera pulls back high & fast (`24 fps` smooth!) as `Plateau_Parent` rises `+2.4 m` with rumble shake! 4 colossal pillar legs unfold standing on the 360° LEGO canyon floor, and BUKIT-SAURUS's giant sleepy brick head & spiked club tail extend out from beneath the forest hill!
- **S09 (Mega Sneeze Finale):** BUKIT-SAURUS inhales (head tilts back), then sneezes *HAAACHIIIM!* — 60+ white/`trans_light_blue` sneeze studs blast forward, launching T-Rex + claws + apple + Roblox Noob + Ayam + brick leaves tumbling straight toward camera, ending on a `0.4 s` comedic freeze-frame with spinning studs right in front of lens!

- [ ] **Step 4: Run Stage 2 test & visually inspect `renders/qa/stage2_9shots_grid.jpg`**

Run: `& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "lego-roblox-dino-short\tests\test_stage2_animation_blender.py" *> "lego-roblox-dino-short\logs\stage2_anim.log"; Get-Content "lego-roblox-dino-short\logs\stage2_anim.log" -Tail 30`
Expected: PASS (`ALL STAGE 2 TESTS PASSED`). Inspect `renders/qa/stage2_9shots_grid.jpg` via `read_file` to confirm every shot S01–S09 has crystal-clear framing, zero obstruction, hilarious storytelling, and 100% LEGO detail before committing to the full render!

---

### Task 7: Full Cycles OptiX Render, 24fps Composite, Punchy Subtitles & Stage 3 Final QA

**Files:**
- Create: `lego-roblox-dino-short/src/render_and_composite.py`
- Test: `lego-roblox-dino-short/tests/test_final_delivery.py`
- Outputs:
  - `lego-roblox-dino-short/out/lego_roblox_dino_short_final.mp4`
  - `lego-roblox-dino-short/out/thumbnail_short.jpg`
  - `lego-roblox-dino-short/out/qc_contact_sheet.jpg`

**Interfaces:**
- Consumes: `scenes/master_lego_dino.blend`, `data/timeline.json`, `audio/master_mix.wav`, `data/subtitles.json`.
- Produces:
  - `src/render_and_composite.py`: `render_unique_frames(blend_path: Path, timeline_path: Path, frames_dir: Path, samples: int = 36) -> list[Path]`, `render_subtitle_overlay_png(entry: dict, width: int = 1080, height: int = 1920) -> Image.Image`, `composite_final_video(timeline_path: Path, frames_dir: Path, audio_wav: Path, subs_json: Path, out_mp4: Path) -> dict`, `generate_thumbnail_and_qc_sheet(out_mp4: Path, thumb_path: Path, qc_sheet_path: Path) -> dict`.

- [ ] **Step 1: Write failing test `tests/test_final_delivery.py`**

Test assertions:
- `out/lego_roblox_dino_short_final.mp4` exists, decodes cleanly via `ffprobe`: `width == 1080`, `height == 1920`, `fps == 24`, video codec `h264`, pixel format `yuv420p`, audio codec `aac`, duration `26.0–30.0 s`, and audio/video duration delta `<= 0.15 s` (pins Review Focus #4).
- Final MP4 loudness (`ffmpeg -af ebur128`) clears `[-15.2, -12.8] LUFS` and `True Peak <= -1.0 dBTP`.
- Subtitle bounding-box check (`render_subtitle_overlay_png` alpha bounds) confirms all rendered subtitle pixels stay strictly inside `y = [64%, 77%]` and `x = [6%, 94%]` (pins Review Focus #5: zero YouTube Shorts UI overlap).
- `out/thumbnail_short.jpg` (`1080×1920`, `> 80 KB`) and `out/qc_contact_sheet.jpg` (4×4 grid of 16 decoded frames from final MP4, zero black/corrupt frames!) exist and pass brightness/variance checks.

- [ ] **Step 2: Run pytest to verify it fails**

Run: `pytest "lego-roblox-dino-short\tests\test_final_delivery.py" -v`
Expected: FAIL because `src/render_and_composite.py` and final MP4 do not exist yet.

- [ ] **Step 3: Implement `src/render_and_composite.py` and run full Cycles OptiX render + composite**

- **Smart Frame Render:** Invoke Blender 5.3 headless (with SSD-guard stdout/stderr redirect to `logs/full_render.log` and `NotificationTimeoutSeconds: 900`) rendering ONLY the unique `render_frames` list from `data/timeline.json` (~390–460 frames total at `1080×1920`, `36–40 samples` Cycles OptiX + denoiser, auto-skipping already-valid PNGs for instant resume). Benchmark first 3 frames first to verify per-frame render time (`~1.5–2.2s/frame` -> `~12–16 min` total!).
- **24fps Assembly + Punchy Subtitles:** Build an FFmpeg concat list mapping every stepped frame to duration `2/24 s` (`0.083333 s`) and every smooth frame to `1/24 s` (`0.041667 s`) so the output is an exact `24 fps` CFR video with zero duplicate PNGs on disk. Render crisp bold uppercase Indonesian subtitles via `PIL` (`Impact` / `Arial Black` / bold system TTF, white text + thick `8px` black stroke + vibrant yellow/red highlight on punchline keywords, strictly within `y = 66%–74%`) and composite over video + `audio/master_mix.wav` into `out/lego_roblox_dino_short_final.mp4` (`-c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart`).
- **Thumbnail & QC Sheet:** Export the crispest hero frame (S01 roar or S08 twist reveal) with punchy borderless framing to `out/thumbnail_short.jpg`, and decode 16 evenly-spaced frames from the finished MP4 into `out/qc_contact_sheet.jpg`.

- [ ] **Step 4: Run final automated delivery test & visual inspection of `out/qc_contact_sheet.jpg` and `out/thumbnail_short.jpg`**

Run: `pytest "lego-roblox-dino-short\tests\test_final_delivery.py" -v`
Expected: PASS (`ALL FINAL DELIVERY CHECKS PASSED`). Visually inspect `out/qc_contact_sheet.jpg` and `out/thumbnail_short.jpg` via `read_file` to verify zero visual glitches, sharp subtitles, 100% LEGO detail from frame 0 to finale, and full playback readiness before delivering to the user!
