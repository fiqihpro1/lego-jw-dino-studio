# Multi-Model & Cross-Device Adaptation Guide

`lego-jw-dino-studio` adapts automatically to **any AI agent/model** and **any computer/GPU**.

## 1. AI Agent / Model Matrix

| Agent / Ecosystem | Instruction File Loaded | Best Workflow Strategy | Image QA Handling |
| :--- | :--- | :--- | :--- |
| **Antigravity** (`Gemini Helium / Pro / Flash`) | `plugin.json`, `rules/AGENTS.md`, `GEMINI.md`, `skills/lego-jw-dino-studio/SKILL.md` | Parallel reads & edits; redirect Blender logs to `logs/*.log` | Read `stage2_grid.jpg`, `qc.jpg`, `thumb.jpg` directly when `<150k` tokens; delegate to subagent if `>150k` |
| **Claude Code** (`Opus / Sonnet / Haiku`) | `CLAUDE.md`, `.claude-plugin/plugin.json`, `skills/lego-jw-dino-studio/SKILL.md` | Opus/Sonnet batch full V11 edits; Haiku runs step-by-step relying on `--stage2-only` assertions | Read `stage2_grid.jpg` and `qc.jpg` before final render/delivery |
| **GPT / Codex CLI** (`GPT-5`, `o-series`, `codex-mini`) | `AGENTS.md`, `skills/lego-jw-dino-studio/SKILL.md` | Keep diffs minimal; verify via `python tools/detect_env.py` + numeric assertions | Read image sheets if multimodal; otherwise cite numeric metrics & ask user to eyeball PNGs |
| **Muse / Cursor** | `AGENTS.md`, `.cursor/rules/lego-jw-dino-studio.mdc`, `skills/lego-jw-dino-studio/SKILL.md` | Scoped rules attach automatically when editing `src/`, `stories/`, `tools/` | Inspect Stage 2 contact sheet prior to committing to full render |
| **Gemini CLI** | `GEMINI.md`, `AGENTS.md`, `skills/lego-jw-dino-studio/SKILL.md` | Same cross-device CLI flags (`--device auto --samples auto --res-pct auto`) | Visual review of Stage 2 + QC sheets |
| **Text-Only / Local LLMs** (`Llama`, `Qwen`, `DeepSeek`, etc.) | `AGENTS.md` | Never guess visual defects; rely strictly on V11 Python gates (`claw_dot`, `CAP`, `LOCOMOTION`, `SPINE`, `CAM3D`, `ebur128`) | Print exact image paths for human review |

## 2. Device & GPU Matrix (`tools/detect_env.py`)

Override anytime with env var `CYCLES_DEVICE=...` or CLI flags `--device`, `--samples`, `--res-pct`:

| Hardware | Auto-Detected Backend | Denoiser | Default Preset |
| :--- | :--- | :--- | :--- |
| **NVIDIA RTX** (Windows/Linux) | `OPTIX` | `OPTIX` | `12 spp @ 75%` (`10 spp` if `<12 GB` RAM) |
| **NVIDIA GTX / non-RTX** | `CUDA` | `OPENIMAGEDENOISE` | `10 spp @ 67%` |
| **Apple Silicon** (M1/M2/M3/M4 macOS) | `METAL` | `OPENIMAGEDENOISE` | `10 spp @ 67%` |
| **AMD Radeon** (Windows/Linux) | `HIP` | `OPENIMAGEDENOISE` | `10 spp @ 67%` |
| **Intel Arc** | `ONEAPI` | `OPENIMAGEDENOISE` | `8 spp @ 55%` |
| **Any CPU / Laptop / Cloud VM** | `CPU` | `OPENIMAGEDENOISE` | `6–8 spp @ 50%` |

## 3. Environment Overrides

```bash
# Custom Blender path (Windows/macOS/Linux)
export BLENDER_EXE="/path/to/blender"

# Force CPU or specific GPU backend
export CYCLES_DEVICE=CPU

# Optional higher-quality Gemini TTS voice (Charon); omit to use free uniform edge-tts!
export GEMINI_API_KEY="your-key-here"
```
