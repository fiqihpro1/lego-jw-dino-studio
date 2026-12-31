# LEGO JW Dino Studio V11 🦖🎬

Cross-device, multi-agent **Blender 3D YouTube Shorts Autopilot** with **Detailed LEGO Jurassic World-style models**, **Full-Body Curved-Spine Armatures (`V10/V11`)**, **Aligned Bone Sockets**, **Smooth 3-Joint Free Locomotion**, **1-Word Viral Captions**, and **Automated Rig/Audio/Video QA**.

Dirancang supaya bisa diinstall & dipakai di **device apa saja** (Windows / macOS / Linux, NVIDIA OptiX/CUDA, Apple Silicon Metal, AMD HIP, Intel Arc, atau CPU) dan **AI agent/model apa saja** (**Antigravity**, **Claude Code**, **GPT / Codex**, **Muse**, **Cursor**, **Gemini CLI**, hingga model lokal).

---

## Fitur Utama V11

- **Model Detail V5+/V9 LEGO Jurassic World**: Rexy (bergaris coklat, scute dorsal, pelana stud 2×4, soket Technic, capit robot hidrolik), Raptor Blue (kerah leher rapat, kuku sabit tunggal, sumpit turbo, kacamata pas di mata), Bukit-Saurus raksasa (pulau solid tanpa pohon/pagar melayang), Chef Minifigure (topi koki putih bersih + celemek trapesium).
- **Curved-Spine Armature + Aligned Bone Sockets (`src/dino_rig_v10.py`)**: Seluruh torso, leher, dan ekor melengkung organik *S-curve*, sementara kepala & lengan tetap memakai sumbu lokal `Z-up, -Y forward` (terverifikasi otomatis: `dot(claw_dir, rexy_fwd) > +0.50`).
- **True Free Locomotion (`src/v10_scene_builder.py`)**: Karakter benar-benar berlari, berjalan, menghindar, dan melesat melintasi clearing 3D dengan `_apply_weighted_3joint_walk()` dan kamera *single-bell* (`peaks <= 1`).
- **Standalone & Cross-Device**:
  - `src/config.py`: auto-deteksi path Blender (4.x/5.x), FFmpeg, FFprobe di Windows/macOS/Linux.
  - `src/scene_setup.py`: auto-deteksi GPU backend **`OPTIX -> CUDA -> METAL -> HIP -> ONEAPI -> CPU`** + OIDN fallback.
  - `tools/grade_opening_3s.py`: grader hook 3 detik sudah terbundel mandiri di repo (tanpa ketergantungan folder eksternal).
  - `tools/detect_env.py`: cek spek device & rekomendasi otomatis `--samples` / `--res-pct` / `CYCLES_DEVICE`.
- **Audio & Packaging Otomatis**: TTS seragam (`Gemini 2.5 Charon` jika `GEMINI_API_KEY` tersedia, atau fallback gratis seragam `edge-tts id-ID-ArdiNeural`), caption **1 kata `ALL CAPS`** di zona aman `y=0.72`, master `-14.0 LUFS / <= -1.0 dBTP`, thumbnail, contact sheet QC 16 frame, dan `publish_pack.json`.

---

## Prasyarat

- **Python** `3.10+`
- **Blender** `4.2+` / `5.x` (rekomendasi `5.3 LTS` untuk efek `compositor_effects` Aerial Mist)
- **FFmpeg & FFprobe** tersedia di `PATH`
- *(Opsional)* `GEMINI_API_KEY` jika ingin suara `Gemini 2.5 Charon` (tanpa key tetap jalan mulus dengan `edge-tts` gratis!)

---

## Instalasi Satu Perintah (Multi-Agent & Multi-OS)

```bash
git clone https://github.com/fiqihpro1/lego-jw-dino-studio.git
cd lego-jw-dino-studio
```

### Windows (PowerShell)
```powershell
.\install.ps1              # auto-deteksi agent yang terinstall
.\install.ps1 -Target all  # install ke Antigravity, Claude, Codex, Gemini, Cursor & Muse
```

### macOS / Linux
```bash
chmod +x install.sh
./install.sh               # auto-deteksi agent yang terinstall
./install.sh --target all  # install ke semua agent sekaligus
```

### Pilih Agent Spesifik / Preview (`--dry-run`)
```bash
python scripts/install.py --target antigravity,claude,codex,muse --dry-run
python scripts/install.py --uninstall
```

---

## Penggunaan Cepat

```bash
# 1. Cek device, GPU, Blender, FFmpeg, dan rekomendasi render otomatis
python tools/detect_env.py

# 2. Build Stage 2 + jalankan semua verifikasi otomatis + buat grid 19 shot (cepat)
python src/dino_autopilot.py --spec stories/ep04_bakso_free_v11.json --stage2-only --device auto --samples auto --res-pct auto

# 3. Inspeksi visual renders/qa/ep04_bakso_free_v11_stage2_grid.jpg lalu render penuh!
python src/dino_autopilot.py --spec stories/ep04_bakso_free_v11.json --device auto --samples auto --res-pct auto
```

Override manual bila perlu:
```bash
# Contoh: paksa CPU render ringan di laptop tanpa GPU
python src/dino_autopilot.py --spec stories/ep04_bakso_free_v11.json --device CPU --samples 6 --res-pct 50

# Contoh: custom path Blender
export BLENDER_EXE="/Applications/Blender.app/Contents/MacOS/Blender"   # macOS/Linux
$env:BLENDER_EXE="C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"  # Windows PS
```

---

## Kompatibilitas Multi-Agent & Multi-Model

| Platform / Agent | File Integrasi |
| :--- | :--- |
| **Antigravity** | `plugin.json`, `rules/AGENTS.md`, `GEMINI.md`, `skills/lego-jw-dino-studio/SKILL.md` |
| **Claude Code** | `CLAUDE.md`, `.claude-plugin/plugin.json`, `skills/lego-jw-dino-studio/SKILL.md` |
| **GPT / Codex CLI** | `AGENTS.md`, `skills/lego-jw-dino-studio/SKILL.md` |
| **Muse / Cursor** | `AGENTS.md`, `.cursor/rules/lego-jw-dino-studio.mdc`, `skills/lego-jw-dino-studio/SKILL.md` |
| **Gemini CLI** | `GEMINI.md`, `AGENTS.md`, `skills/lego-jw-dino-studio/SKILL.md` |

Detail adaptasi model (frontier vs compact vs text-only/lokal) ada di [`docs/MODEL_ADAPTATION.md`](docs/MODEL_ADAPTATION.md).

---

## Struktur Repositori

```text
lego-jw-dino-studio/
├── src/                      # Pipeline V11, rig curved-spine, model LEGO, world, audio, config
├── tools/                    # detect_env.py & standalone grade_opening_3s.py
├── stories/                  # Spesifikasi JSON episode (ep03, ep04 V11)
├── textures_v4/ v5/ ep02/    # Tekstur cetak LEGO & label kecil (<1 MB)
├── tests/                    # Audit rig, kontak, tulang lengkung & delivery test
├── skills/lego-jw-dino-studio/SKILL.md
├── rules/AGENTS.md
├── .claude-plugin/plugin.json
├── .cursor/rules/lego-jw-dino-studio.mdc
├── plugin.json
├── AGENTS.md / CLAUDE.md / GEMINI.md
├── docs/MODEL_ADAPTATION.md
├── scripts/install.py
├── install.ps1 / install.sh
└── requirements.txt
```

> Catatan: Folder output berat (`renders/`, `out/`, `scenes/`, `audio/`, `logs/`, `assets_ext/`) dan file `.env*` otomatis dikecualikan melalui `.gitignore`.

## Lisensi

[MIT](LICENSE)
