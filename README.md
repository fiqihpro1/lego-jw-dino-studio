# LEGO JW Dino Studio V13.0 🦖🎬

Cross-device, all-AI **Blender 3D YouTube Shorts Viral Studio** — kini **kreatif dari cerita hingga detail terkecil**: 5 arketipe cerita & pembawaan suara berbeda (tanpa naskah template berulang!), shader sisik/belang/strata/retakan lava, tanah bergelombang + 90+ detail batuan/kerikil 3D, langit 360° + awan/bara/aurora, seragam cetak minifigure, kamera bergerak terstruktur ala RicksClips, dan profil adaptasi semua AI & model.

---

## Apa yang Baru di V13.0?

1. **Kreativitas Cerita & Pembawaan Sejati (`tools/youtube_viral_studio.py`)**
   - Setiap episode berbeda dalam **arketipe cerita, jumlah beat (15–17), persona suara TTS (`voice_style_prompt`, `tts_rate`), dan mood BGM (`bgm_mood`)**:
     - `spino_volcano_pizza` — *Cooking-Show Disaster Mockumentary* (`smug_chef_panic`, `playful_cooking`)
     - `stego_arctic_kart` — *Underground Sports-Commentator Race* (`hype_announcer`, `arcade_race`)
     - `trike_desert_fossil` — *Noir Detective Mystery Heist* (`deadpan_detective`, `noir_mystery`)
     - `ankylo_harbor_icecream` — *Rescue Domino Action Comedy* (`frantic_courier`, `action_comedy`)
     - `blue_lab_meteor` — *Forbidden-Button Spy Sitcom* (`sneaky_spy`, `spy_stealth`)
   - **`audit_story_freshness()`** memblokir frase template daur ulang (*"Aturannya..."*, *"Tiga, dua, satu"*, *"Bang, ..."*) serta arketipe/mood berulang!
2. **Zero Plain Surface — Detail Tanah, Batuan, Langit, Pohon, Tembok, Karakter & Dino (`src/v13_detail_materials.py`, `src/cast_world_catalog_v12.py`)**
   - **Dinosaurus**: shader Voronoi micro-scales + belang diagonal + AO crevices + roughness/bump + pelat perut, kerah sendi, pelindung lutut/paha, punuk hidung, tepi *frill* bertonjolan, dan tutup tulang layar *Spino*.
   - **Minifigure Pendamping**: seragam cetak UV (`textures_v13/uniform_<role>.png`) dengan saku, ritsleting, dasi, pulpen, lencana ID, sabuk, noda oli, helm berlampu depan, kacamata lab cyan, hingga topi pith *explorer* (tanpa balok polos!).
   - **Tanah, Batuan, Tembok & Langit**: medan bergelombang (*displaced terrain*), shader tanah retak/kerikil Voronoi + AO, pilar basalt heksagonal retak lava bercahaya, gunung es berlapis + pohon pinus 3 tingkat, mesa berlapis + kaktus bercabang, papan dermaga satu per satu + kontainer bergelombang, rangka baja lab + lampu peringatan, cincin pegunungan 360°, awan *faceted*/aurora/bara api melayang, dan **90+ batu/kerikil 3D tersebar per bioma**!
   - **Properti**: sudut kayu *bevel*, atap *awning* bergaris, oven batu menyala dengan cerobong & tumpukan kotak pizza!
3. **Warisan V12.0 Penuh**: Paket YouTube **7 file** (`out/<slug>_youtube_kit/`), rotasi anti-repeat, kamera kontinu RicksClips (`min_dp >= 0.0012`, `peaks <= 1`, *macro-cone guard*), *curved-spine free locomotion*, auto-deteksi device (`OPTIX/CUDA/METAL/HIP/ONEAPI/CPU`), dan profil semua AI/model (`Antigravity` `Helium`/`Neon`/`Carbon`/`Argon`, `Claude` `Opus 5.6`/`Sonnet 5.6`/`Haiku`, `Muse` `Fable 5.2`, `GPT/Codex` `Astra 6.3`, `Cursor`, `Gemini CLI`, lokal). Lihat [`docs/MODEL_ADAPTATION.md`](docs/MODEL_ADAPTATION.md).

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
