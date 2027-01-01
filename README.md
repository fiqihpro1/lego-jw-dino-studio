# LEGO JW Dino Studio V12.0 🦖🎬

Cross-device, all-AI **Blender 3D YouTube Shorts Viral Studio** — kini lengkap dengan **riset viral & anti-slop**, **paket metadata YouTube penuh (7 file)**, **rotasi otomatis karakter/dinosaurus/latar/properti (zero repeat)**, **kamera bergerak terstruktur ala RicksClips (zero dead camera)**, **rig tulang lengkung penuh & gerak bebas**, serta **profil adaptasi untuk semua AI & model**.

---

## Apa yang Baru di V12.0?

### 1. Paket YouTube Lengkap + Riset Viral Anti-Slop (`tools/youtube_viral_studio.py`)
- Scout tren YouTube opsional via `yt-dlp` (otomatis fallback ke bank cerita konflik tinggi jika offline).
- **Anti-Slop Linter ketat**: menolak klise AI (*tak disangka-sangka, luar biasa sekali, tahukah kamu, game-changer, bone-chilling, not just X but Y, jadi itulah kenapa, dan sejak hari itu*), em-dash (`—`), serta kalimat `> 16` kata.
- **Strong Kid-POV 5-Act Storytelling** + **3-Second Opening Wall (`tools/grade_opening_3s.py`)** wajib `ABOVE_THE_WALL` (`>= 73,4%`).
- Setiap episode otomatis menghasilkan folder lengkap **`out/<slug>_youtube_kit/`** berisi 7 file siap upload:
  1. `script.md` (naskah bertanda beat retensi `[0-3s HOOK]`, `[ESCALATION]`, `[TWIST/CLIMAX]`, `[LOOP ENDING]`)
  2. `title_options.json` (linted `<= 45` karakter, bebas duplikasi teks thumbnail)
  3. `description.txt` (SEO query-first + `>= 3` chapter mulai `00:00`)
  4. `tags.txt`
  5. `pinned_comment.txt`
  6. `thumbnail_brief.json`
  7. `retention_checklist.md` (evaluasi 2 angka: Stayed-to-Watch & AVD)

### 2. Variasi Karakter, Dinosaurus, Latar & Properti Tanpa Pengulangan (`plans/diversity_registry.json` + `src/cast_world_catalog_v12.py`)
Setiap episode baru **wajib berbeda** dari episode sebelumnya:
- **6 Dinosaurus LEGO-JW**: `rexy` (*T-Rex*), `blue` (*Velociraptor*), `spino` (*Spinosaurus* bersirip layar merah-emas), `trike` (*Triceratops* 3 tanduk + perisai frill), `stego` (*Stegosaurus* pelat berlian + thagomizer), `ankylo` (*Ankylosaurus* zirah + ekor gada). Mendukung jalan **bipedal 3-sendi** maupun **quadruped diagonal-trot**!
- **5 Karakter Pendamping Minifigure**: `chef`, `ranger`, `scientist`, `mechanic`, `explorer` (masing-masing dengan topi, pakaian, dan properti unik).
- **6 Latar Lingkungan 3D Berbeda**: `jungle_gate`, `volcano_lava` (sungai magma + kolom basalt), `arctic_glacier` (gunung es + pinus beku), `desert_canyon` (mesa merah + kaktus), `harbor_dock` (dermaga + laut + kontainer), `dino_lab` (aula baja + lampu telemetry cyan).
- **6 Tema Properti**: `bakso_cart`, `pizza_stand`, `fossil_dig`, `racing_kart`, `meteor_crate`, `ice_cream_truck`.

### 3. Kamera Terstruktur Kontinu ala RicksClips (`src/camera_choreo_v12.py`)
- **Zero kamera diam/mati**: kurva `_bell_alive(u)` menjaga kamera terus meluncur mulus (`min_dp >= 0.0012m/frame`, `peaks <= 1` di shot non-impact).
- **Rotasi skala & sudut vertikal**: tidak pernah ada 2 skala sama berurutan (`WS -> MCU -> ECU -> CU -> MS -> OTS -> LOW -> HIGH -> TRACK -> DUTCH`), plus *impact pulse* teredam hanya saat benturan nyata.
- **Macro-Cone Obstruction Guard**: karakter non-hero otomatis menyingkir dari jalur lensa saat *close-up* properti (`ECU`) agar tidak menghalangi kamera.

### 4. Kompatibel di Segala Device & Semua AI / Model (`tools/detect_env.py`, `tools/model_profile.py`)
- **Device/GPU**: Windows / macOS / Linux — auto-deteksi **`OPTIX -> CUDA -> METAL -> HIP -> ONEAPI -> CPU`** + OIDN + Blender 4.x/5.x + FFmpeg/FFprobe.
- **AI & Model**: **Antigravity** (`Helium`/`Hellium`, `Neon`, `Carbon`, `Argon`), **Claude Code** (`Opus 5.6`, `Sonnet 5.6`/`Seonet 5.6`, `Haiku`), **Muse** (`Fable 5.2`), **GPT/Codex** (`Astra 6.3`, `GPT-5`, `o3`, `mini`), **Cursor**, **Gemini CLI**, dan **local LLMs** (`Llama`, `Qwen`, `DeepSeek`). Lihat [`docs/MODEL_ADAPTATION.md`](docs/MODEL_ADAPTATION.md).

---

## Instalasi Satu Perintah

```bash
git clone https://github.com/fiqihpro1/lego-jw-dino-studio.git
cd lego-jw-dino-studio

# Windows (PowerShell)
.\install.ps1              # auto-deteksi agent yang terinstall
.\install.ps1 -Target all  # install ke Antigravity, Claude, Codex, Gemini, Cursor & Muse

# macOS / Linux
chmod +x install.sh
./install.sh --target all
```

---

## Cara Pakai V12.0 (Otomatis Episode Baru!)

```bash
# 1. Cek hardware & profil AI/model
python tools/detect_env.py
python tools/model_profile.py --list

# 2. Buat episode BARU (otomatis beda dino/karakter/latar/properti!) + YouTube Kit + Stage 2 grid
python src/dino_autopilot.py --auto-fresh --model auto --stage2-only --device auto --samples auto --res-pct auto

# 3. Inspeksi renders/qa/<slug>_stage2_grid.jpg lalu render penuh!
python src/dino_autopilot.py --spec stories/<slug>.json --model auto --device auto --samples auto --res-pct auto

# Opsional: riset tren YouTube via yt-dlp & uji semua sistem V12
python tools/youtube_viral_studio.py --scout "lego jurassic world funny short"
python tests/test_v12_studio.py
```

## Lisensi

[MIT](LICENSE)
