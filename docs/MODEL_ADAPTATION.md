# Multi-Model & Cross-Device Adaptation Guide (V13.0)

> This guide covers the legacy V13 autopilot. V14 (`studio.py`) needs no model flags: every AI writes the same story JSON, and the graphics card is detected by Blender at render time. See `docs/v14/FORMAT_CERITA.md`.

`lego-jw-dino-studio` adapts cleanly to **any device/GPU/OS** and **any AI agent or model family**, including future/custom model names.

> **Transparency note:** Named model entries map to practical orchestration profiles (`frontier_deep`, `balanced_studio`, `fast_compact`, `text_only_safe`) controlling batch size, visual QA mode, and rewrite passes (`tools/model_profile.py`). No proprietary vendor benchmark numbers are assumed.

## 1. AI Agent & Model Family Matrix

| Ecosystem | Model Names / Aliases | Profile Tier | Workflow Strategy |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `Helium` (`Hellium`), `Neon` | `frontier_deep` | Parallel edits (up to 8), direct high-res Stage 2 & QC vision audits, 2 review rounds |
| **Antigravity** | `Carbon` | `balanced_studio` | Targeted batches (up to 5), medium-res visual QA, 2 review rounds |
| **Antigravity** | `Argon` | `fast_compact` | Step-by-step small batches (2 edits), contact-sheet/delegated QA, strict numeric gates |
| **Claude Code** | `Opus 5.6` / `Claude Opus` | `frontier_deep` | Full parallel pipeline edits + deep story rewrite & visual QA |
| **Claude Code** | `Sonnet 5.6` (`Seonet 5.6`) / `Claude Sonnet` | `balanced_studio` | Clean balanced builds, Stage 2 inspection, fast iteration |
| **Claude Code** | `Haiku` | `fast_compact` | Small step-by-step edits leaning heavily on Python assertions |
| **Muse** | `Fable 5.2` / `Fable` | `frontier_deep` | Deep storytelling + multi-file scene & camera orchestration |
| **Muse / Cursor** | `Muse` / `Cursor` | `balanced_studio` | Scoped `.cursor/rules/` + `MUSE.md` + `AGENTS.md` |
| **GPT / Codex** | `Astra 6.3` / `Astra`, `GPT-5`, `o3` | `frontier_deep` | Minimal clean diffs, strong camera/diversity verification |
| **GPT / Codex** | `GPT-mini`, `Codex-mini`, `Flash-Lite` | `fast_compact` | Stepwise `--stage2-only` workflow with strict numeric gates |
| **Local / Open LLMs** | `Llama`, `Qwen`, `DeepSeek`, `Mistral`, `Ollama` | `text_only_safe` | Numeric gates only (`claw_dot`, `CAM3D`, `LOCOMOTION`, `ANTI-SLOP`); output image paths for human review |

Run anytime:
```bash
python tools/model_profile.py --list
python tools/model_profile.py --model "fable 5.2"
python tools/model_profile.py --model "astra 6.3"
python src/dino_autopilot.py --auto-fresh --model "opus 5.6" --stage2-only
```

## 2. Device & GPU Matrix (`tools/detect_env.py`)

| Hardware | Auto-Detected Backend | Denoiser | Default Preset |
| :--- | :--- | :--- | :--- |
| **NVIDIA RTX** (Windows/Linux) | `OPTIX` | `OPTIX` | `12 spp @ 75%` (`10 spp` if `<12 GB` RAM) |
| **NVIDIA GTX / non-RTX** | `CUDA` | `OPENIMAGEDENOISE` | `10 spp @ 67%` |
| **Apple Silicon** (M1–M4 macOS) | `METAL` | `OPENIMAGEDENOISE` | `10 spp @ 67%` |
| **AMD Radeon** (Windows/Linux) | `HIP` | `OPENIMAGEDENOISE` | `10 spp @ 67%` |
| **Intel Arc** | `ONEAPI` | `OPENIMAGEDENOISE` | `8 spp @ 55%` |
| **Any CPU / Laptop / Cloud VM** | `CPU` | `OPENIMAGEDENOISE` | `6–8 spp @ 50%` |
