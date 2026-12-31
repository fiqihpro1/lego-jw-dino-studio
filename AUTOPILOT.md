# V10 LEGO Jurassic World Viral Storytelling Autopilot

Satu perintah untuk membuat video YouTube Short **gaya Roblox *Kid-POV* Storytelling** dengan **model V9/V5+ super detail + tulang lengkung penuh (`V10` Curved-Spine Armature) + seluruh sistem RicksClips**:

```powershell
# 1) Cek hook + audio + scene + grid 19 adegan dulu (cepat ~30 detik)
python src/dino_autopilot.py --spec stories/ep03_bakso_story_v10.json --stage2-only

# 2) Build + render penuh 1080x1920 + caption 1 kata + thumbnail + QC + publish pack
python src/dino_autopilot.py --spec stories/ep03_bakso_story_v10.json --samples 12 --res-pct 75
```

## Yang Otomatis Dijalankan
1. **Hook 3 Detik (`grade_opening_3s.py`)** — wajib `ABOVE_THE_WALL` (`>= 73,4%`).
2. **Audio Seragam Tanpa Jeda** — `Gemini Charon` (fallback seragam `edge-tts id-ID-ArdiNeural` dengan label `engine_used` jujur!), *word-clock* **1 kata `ALL CAPS`** (`y=0.72`), soundscape hidup + *music dip* sebelum klimaks, master **-14,0 LUFS / <= -1,0 dBTP**.
3. **Model V5+ Super Detail + Tulang Lengkung Penuh (`src/dino_rig_v10.py`)** — `Rexy` (`33` mesh), `Blue` (`17` mesh), dan `Bukit-Saurus` (`3`-tulang leher) melengkung organik *S-curve* penuh tanpa merusak bentuk kepala/mata/gigi.
4. **Koreografi 19 Shot Cepat (`src/v10_scene_builder.py`)** — *single-bell* `peaks <= 1`, api *Yutapon* oranye-emas melengkung di atas Chef, menu cart asli `Rp 15.000`, `still_frame.py`, thumbnail bersih, contact sheet QC 16 frame, dan `publish_pack.json`!
