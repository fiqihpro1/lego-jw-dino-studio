"""Global constants, cross-platform tool auto-detection, LEGO LDU-10x dimensions, ABS palette & shot scripts."""
import os
import platform
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def detect_blender_exe() -> Path:
    """Auto-detect Blender across Windows, macOS, Linux (honors BLENDER_EXE env var first)."""
    env_b = os.environ.get("BLENDER_EXE", "").strip()
    if env_b:
        return Path(env_b)
    on_path = shutil.which("blender") or shutil.which("Blender")
    if on_path:
        return Path(on_path)

    sys_name = platform.system().lower()
    candidates: list[Path] = []
    if sys_name == "windows":
        bf = Path(r"C:\Program Files\Blender Foundation")
        if bf.exists():
            # Sort newest version first (5.3, 5.2, 4.5, 4.2, ...)
            candidates.extend(sorted(bf.glob("Blender */blender.exe"), reverse=True))
    elif sys_name == "darwin":
        candidates.extend([
            Path("/Applications/Blender.app/Contents/MacOS/Blender"),
            Path.home() / "Applications/Blender.app/Contents/MacOS/Blender",
        ])
    else:
        candidates.extend([
            Path("/usr/local/bin/blender"),
            Path("/usr/bin/blender"),
            Path("/snap/bin/blender"),
        ])
        candidates.extend(sorted(Path.home().glob("blender*/blender"), reverse=True))

    for c in candidates:
        if c.exists():
            return c
    return Path("blender")


BLENDER_EXE = detect_blender_exe()
FFMPEG_EXE = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE_EXE = shutil.which("ffprobe") or "ffprobe"

# Paths
DATA_DIR = PROJECT_ROOT / "data"
AUDIO_DIR = PROJECT_ROOT / "audio"
VO_DIR = AUDIO_DIR / "vo"
SFX_DIR = AUDIO_DIR / "sfx"
SCENES_DIR = PROJECT_ROOT / "scenes"
RENDERS_DIR = PROJECT_ROOT / "renders"
QA_DIR = RENDERS_DIR / "qa"
FRAMES_DIR = RENDERS_DIR / "frames"
OUT_DIR = PROJECT_ROOT / "out"
LOGS_DIR = PROJECT_ROOT / "logs"

# Video format
FPS = 24
RES_W = 1080
RES_H = 1920

# LEGO dimensions (10x real-world LDU scale in meters for optimal Cycles lighting & DOF)
P = 0.08             # 1 stud pitch (8.0 mm * 10)
PLATE_H = 0.032      # 1 plate height (3.2 mm * 10)
BRICK_H = 0.096      # 1 standard brick = 3 plates (9.6 mm * 10)
STUD_R = 0.024       # stud radius (2.4 mm * 10 -> 4.8 mm diameter)
STUD_H = 0.017       # stud height (1.7 mm * 10)
SEAM_GAP = 0.0012    # micro gap per brick side so seams catch light
BEVEL_W = 0.0016     # micro-bevel width on brick edges


def _srgb(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert 0-255 sRGB color to Blender linear RGB tuple."""
    def ch(v: int) -> float:
        x = v / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (ch(r), ch(g), ch(b))


# Official vibrant LEGO & Roblox ABS plastic opaque palette (linear RGB)
LEGO_COLORS: dict[str, tuple[float, float, float]] = {
    "bright_green": _srgb(16, 168, 66),
    "dark_green": _srgb(18, 92, 46),
    "lime": _srgb(154, 206, 38),
    "olive_green": _srgb(122, 130, 62),
    "sand_yellow": _srgb(228, 205, 138),
    "bright_yellow": _srgb(252, 208, 12),
    "bright_red": _srgb(218, 32, 32),
    "dark_red": _srgb(124, 18, 24),
    "bright_blue": _srgb(18, 102, 214),
    "medium_blue": _srgb(88, 158, 224),
    "azure": _srgb(28, 168, 222),
    "reddish_brown": _srgb(112, 62, 34),
    "dark_brown": _srgb(66, 38, 22),
    "medium_nougat": _srgb(184, 122, 68),
    "dark_tan": _srgb(156, 136, 98),
    "tan": _srgb(226, 206, 154),
    "light_bluish_gray": _srgb(168, 174, 178),
    "dark_bluish_gray": _srgb(94, 100, 106),
    "charcoal": _srgb(42, 45, 50),
    "white": _srgb(244, 244, 242),
    "cloud_white": _srgb(252, 252, 255),
    "black": _srgb(24, 26, 30),
    "bright_orange": _srgb(248, 128, 18),
    "pink": _srgb(244, 126, 176),
    "magenta": _srgb(192, 36, 124),
    "metallic_silver": _srgb(188, 194, 202),
    # V3 Kid-Friendly Soft Warm Pastel / Natural LEGO Movie Palette (easy on kids' eyes!)
    "sage_green": _srgb(94, 156, 98),
    "moss_green": _srgb(66, 114, 72),
    "meadow_green": _srgb(112, 168, 96),
    "fern_green": _srgb(82, 134, 78),
    "olive_soft": _srgb(138, 158, 92),
    "warm_cream": _srgb(234, 218, 178),
    "soft_ivory": _srgb(242, 238, 224),
    "butter_yellow": _srgb(236, 202, 98),
    "coral_red": _srgb(206, 86, 76),
    "terracotta": _srgb(176, 98, 72),
    "warm_walnut": _srgb(122, 84, 58),
    "bark_brown": _srgb(86, 58, 40),
    "soft_sand": _srgb(196, 176, 142),
    "stone_warm": _srgb(154, 152, 146),
    "slate_soft": _srgb(104, 108, 114),
    "powder_blue": _srgb(104, 158, 206),
    "denim_blue": _srgb(74, 118, 172),
    "peach_pink": _srgb(232, 152, 166),
    "lavender": _srgb(168, 146, 202),
    "soft_orange": _srgb(228, 148, 76),
    "soft_charcoal": _srgb(52, 54, 58),
    "cloud_cream": _srgb(246, 244, 238),
}

# Translucent ABS plastic palette: (r, g, b, emission_strength)
TRANS_COLORS: dict[str, tuple[float, float, float, float]] = {
    "trans_light_blue": (*_srgb(72, 196, 246), 0.0),
    "trans_medium_blue": (*_srgb(32, 136, 228), 0.0),
    "trans_clear": (*_srgb(236, 246, 255), 0.0),
    "trans_orange": (*_srgb(255, 118, 14), 2.1),
    "trans_yellow": (*_srgb(255, 224, 34), 2.4),
    "trans_red": (*_srgb(244, 32, 24), 1.8),
    # V3 Soft kid-friendly translucent colors
    "trans_aqua": (*_srgb(112, 188, 214), 0.0),
    "trans_amber": (*_srgb(236, 146, 68), 1.15),
    "trans_gold": (*_srgb(244, 206, 104), 1.25),
}

# 9-Shot comedy storyboard specification (locked durations finalized by src/audio_vo.py)
SHOT_SCRIPTS: list[dict] = [
    {
        "shot_id": "S01",
        "speaker": "narrator",
        "text": "Kenalin... Raja Hutan paling seram.",
        "subtitle": "KENALIN... RAJA HUTAN PALING SERAM!",
        "highlight": ["RAJA HUTAN", "SERAM!"],
        "emotion": "Speak in Indonesian with a deep, overly epic movie-trailer narrator voice, dramatic pause after Kenalin.",
        "camera_mode": "stepped",
        "target_min_s": 2.9,
        "pad_pre_s": 0.25,
        "pad_post_s": 0.35,
    },
    {
        "shot_id": "S02",
        "speaker": "trex",
        "text": "Eh bentar... kok tanganku nggak nyampe?!",
        "subtitle": "EH BENTAR... KOK NGGAK NYAMPE?!",
        "highlight": ["NGGAK NYAMPE?!"],
        "emotion": "Speak in Indonesian with a funny, confused, slightly high-pitched cartoon dinosaur voice realizing his tiny arms can't reach.",
        "camera_mode": "stepped",
        "target_min_s": 3.4,
        "pad_pre_s": 0.35,
        "pad_post_s": 0.35,
    },
    {
        "shot_id": "S03",
        "speaker": "narrator",
        "text": "Malah dicolong ayam geprek...",
        "subtitle": "MALAH DICOLONG AYAM GEPREK...",
        "highlight": ["AYAM GEPREK..."],
        "emotion": "Speak in Indonesian with dry, deadpan sarcastic comedic timing.",
        "camera_mode": "stepped",
        "target_min_s": 3.3,
        "pad_pre_s": 0.45,
        "pad_post_s": 0.45,
    },
    {
        "shot_id": "S04",
        "speaker": "trex",
        "text": "WOI! BALIKIN APEL GUE!!",
        "subtitle": "WOI! BALIKIN APEL GUE!!",
        "highlight": ["WOI!", "APEL GUE!!"],
        "emotion": "Shout angrily and hilariously in Indonesian like a furious cartoon T-Rex chasing a thief, high energy!",
        "camera_mode": "smooth",
        "target_min_s": 3.4,
        "pad_pre_s": 0.55,
        "pad_post_s": 0.45,
    },
    {
        "shot_id": "S05",
        "speaker": "narrator",
        "text": "GAWAT! METEOR PUNAH!",
        "subtitle": "GAWAT! METEOR PUNAH—",
        "highlight": ["GAWAT!", "METEOR"],
        "emotion": "Speak in Indonesian with urgent, dramatic panic as if an apocalypse meteor is falling right now!",
        "camera_mode": "stepped",
        "target_min_s": 3.4,
        "pad_pre_s": 0.45,
        "pad_post_s": 0.55,
    },
    {
        "shot_id": "S06",
        "speaker": "noob",
        "text": "Permisi bang, paket COD!",
        "subtitle": "PERMISI BANG, PAKET COD!",
        "highlight": ["PAKET COD!"],
        "emotion": "Speak in Indonesian with a super cheerful, casual, innocent delivery courier voice, completely unfazed by chaos.",
        "camera_mode": "stepped",
        "target_min_s": 3.4,
        "pad_pre_s": 0.85,
        "pad_post_s": 0.45,
    },
    {
        "shot_id": "S07",
        "speaker": "trex",
        "text": "AKHIRNYA! INI BARU RAJA!",
        "subtitle": "AKHIRNYA! INI BARU RAJA—",
        "highlight": ["AKHIRNYA!", "RAJA—"],
        "emotion": "Speak in Indonesian with loud, smug, triumphant cartoon pride!",
        "camera_mode": "stepped",
        "target_min_s": 3.2,
        "pad_pre_s": 0.50,
        "pad_post_s": 0.35,
    },
    {
        "shot_id": "S08",
        "speaker": "narrator",
        "text": "LAH... ITU BUKAN BUKIT?!",
        "subtitle": "LAH... ITU BUKAN BUKIT?!",
        "highlight": ["BUKAN BUKIT?!"],
        "emotion": "Speak in Indonesian with genuine hilarious disbelief and shock!",
        "camera_mode": "smooth",
        "target_min_s": 2.9,
        "pad_pre_s": 0.40,
        "pad_post_s": 0.35,
    },
    {
        "shot_id": "S09",
        "speaker": "trex",
        "text": "Aduh, nasib gue!",
        "subtitle": "ADUH, NASIB GUE!!",
        "highlight": ["NASIB GUE!!"],
        "emotion": "Yell comically and dramatically in Indonesian as if being launched flying far away through the air!",
        "camera_mode": "stepped",
        "target_min_s": 2.1,
        "pad_pre_s": 0.45,
        "pad_post_s": 0.45,
    },
]

# V2 LEGO Batman Smooth Edition: 13 connected story VO lines driving 16 kinetic 24fps micro-shots!
VO_DIR_V2 = AUDIO_DIR / "vo_v2"
SHOT_SCRIPTS_V2: list[dict] = [
    {
        "shot_id": "V01",
        "speaker": "narrator",
        "text": "Di hutan LEGO, berdirilah predator paling ditakuti... Si T-Rex!",
        "subtitle": "PREDATOR PALING DITAKUTI... SI T-REX!",
        "highlight": ["T-REX!"],
        "emotion": "Speak in Indonesian with a deep, dramatic, punchy movie-trailer narrator voice, brisk energetic pace.",
        "target_min_s": 2.9,
        "pad_pre_s": 0.15,
        "pad_post_s": 0.25,
    },
    {
        "shot_id": "V02",
        "speaker": "narrator",
        "text": "Targetnya hari ini cuma satu apel merah, tapi baru mau ngambil...",
        "subtitle": "TARGETNYA SATU APEL MERAH, TAPI...",
        "highlight": ["APEL MERAH,"],
        "emotion": "Speak in Indonesian with lively animated storytelling energy, building comedic suspense.",
        "target_min_s": 2.6,
        "pad_pre_s": 0.15,
        "pad_post_s": 0.15,
    },
    {
        "shot_id": "V03",
        "speaker": "trex",
        "text": "LAH?! Kok tangan gue cuma segini doang?!",
        "subtitle": "LAH?! KOK TANGAN GUE CUMA SEGINI?!",
        "highlight": ["TANGAN GUE", "SEGINI?!"],
        "emotion": "Speak in Indonesian with hilarious panicked disbelief like a goofy cartoon T-Rex staring at his tiny arms!",
        "target_min_s": 2.2,
        "pad_pre_s": 0.15,
        "pad_post_s": 0.20,
    },
    {
        "shot_id": "V04",
        "speaker": "narrator",
        "text": "Belum sempat mikir, eh... malah dicolong ayam geprek!",
        "subtitle": "EH... MALAH DICOLONG AYAM GEPREK!",
        "highlight": ["AYAM GEPREK!"],
        "emotion": "Speak in Indonesian with snappy sarcastic comedic timing, punchy delivery on ayam geprek.",
        "target_min_s": 2.8,
        "pad_pre_s": 0.35,
        "pad_post_s": 0.25,
    },
    {
        "shot_id": "V05",
        "speaker": "narrator",
        "text": "Parahnya lagi, ayamnya langsung rakit skateboard!",
        "subtitle": "AYAMNYA LANGSUNG RAKIT SKATEBOARD!",
        "highlight": ["RAKIT SKATEBOARD!"],
        "emotion": "Speak in Indonesian with fast amazed comedic excitement!",
        "target_min_s": 2.3,
        "pad_pre_s": 0.20,
        "pad_post_s": 0.15,
    },
    {
        "shot_id": "V06",
        "speaker": "trex",
        "text": "WOI AYAM! BALIKIN APEL GUE!!",
        "subtitle": "WOI AYAM! BALIKIN APEL GUE!!",
        "highlight": ["WOI AYAM!", "APEL GUE!!"],
        "emotion": "Shout furiously and hilariously in Indonesian like a cartoon dinosaur chasing a runaway chicken!",
        "target_min_s": 2.1,
        "pad_pre_s": 0.15,
        "pad_post_s": 0.20,
    },
    {
        "shot_id": "V07",
        "speaker": "narrator",
        "text": "GAWAT! METEOR PUNAH!",
        "subtitle": "GAWAT! METEOR PUNAH—",
        "highlight": ["GAWAT!", "METEOR"],
        "emotion": "Urgent panic!",
        "reuse_v1": "S05",
        "target_min_s": 2.9,
        "pad_pre_s": 0.25,
        "pad_post_s": 0.25,
    },
    {
        "shot_id": "V08",
        "speaker": "sfx",
        "text": "",
        "subtitle": "*DUAAAR!!*",
        "highlight": ["*DUAAAR!!*"],
        "emotion": "",
        "target_min_s": 1.75,
        "pad_pre_s": 0.10,
        "pad_post_s": 0.10,
    },
    {
        "shot_id": "V09",
        "speaker": "noob",
        "text": "Permisi bang, paket COD!",
        "subtitle": "PERMISI BANG, PAKET COD!",
        "highlight": ["PAKET COD!"],
        "emotion": "Cheerful courier",
        "reuse_v1": "S06",
        "target_min_s": 2.25,
        "pad_pre_s": 0.18,
        "pad_post_s": 0.20,
    },
    {
        "shot_id": "V10",
        "speaker": "trex",
        "text": "AKHIRNYA! INI BARU RAJA!",
        "subtitle": "AKHIRNYA! INI BARU RAJA—",
        "highlight": ["AKHIRNYA!", "RAJA—"],
        "emotion": "Triumphant pride",
        "reuse_v1": "S07",
        "target_min_s": 3.05,
        "pad_pre_s": 0.48,
        "pad_post_s": 0.18,
    },
    {
        "shot_id": "V11",
        "speaker": "narrator",
        "text": "LAH... ITU BUKAN BUKIT?!",
        "subtitle": "LAH... ITU BUKAN BUKIT?!",
        "highlight": ["BUKAN BUKIT?!"],
        "emotion": "Shock disbelief",
        "reuse_v1": "S08",
        "target_min_s": 2.55,
        "pad_pre_s": 0.40,
        "pad_post_s": 0.25,
    },
    {
        "shot_id": "V12",
        "speaker": "sfx",
        "text": "",
        "subtitle": "HAAA... HAAA...",
        "highlight": ["HAAA..."],
        "emotion": "",
        "target_min_s": 1.35,
        "pad_pre_s": 0.10,
        "pad_post_s": 0.10,
    },
    {
        "shot_id": "V13",
        "speaker": "trex",
        "text": "Aduh, nasib gue!",
        "subtitle": "HAAACHIIIM!! ADUH, NASIB GUE!!",
        "highlight": ["HAAACHIIIM!!", "NASIB GUE!!"],
        "emotion": "Flying yell",
        "reuse_v1": "S09",
        "target_min_s": 2.75,
        "pad_pre_s": 0.32,
        "pad_post_s": 0.18,
    },
]
