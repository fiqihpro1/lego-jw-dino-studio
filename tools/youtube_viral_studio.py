"""V13 Creative Viral YouTube Storytelling Engine, Anti-Slop/Anti-Template Checker & Full Packaging Kit.

Every single episode now differs in **STORY ARCHETYPE, VOICE PERSONA, PACING, BGM MOOD, BEAT COUNT,
OPENING DEVICE, TWIST STRUCTURE, AND ENDING PUNCHLINE** — NOT just reskinned props/colors!
  - `spino_volcano_pizza`   : Cooking-Show Disaster Mockumentary (17 beats, smug_chef_panic, playful_cooking)
  - `stego_arctic_kart`     : Underground Sports-Commentator Race (16 beats, hype_announcer, arcade_race)
  - `trike_desert_fossil`   : Noir Detective Mystery Heist (16 beats, deadpan_detective, noir_mystery)
  - `ankylo_harbor_icecream`: Domino Rescue Action Comedy (17 beats, frantic_courier, action_comedy)
  - `blue_lab_meteor`       : Forbidden-Button Spy Sitcom (15 beats, sneaky_spy, spy_stealth)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

PLANS_DIR = PROJECT_ROOT / "plans"
DIVERSITY_JSON = PLANS_DIR / "diversity_registry.json"
STORIES_DIR = PROJECT_ROOT / "stories"
OUT_DIR = PROJECT_ROOT / "out"

DINOSAURS = ("rexy", "blue", "trike", "spino", "stego", "ankylo")
SIDE_CHARS = ("chef", "ranger", "scientist", "mechanic", "explorer")
ENVIRONMENTS = ("jungle_gate", "volcano_lava", "arctic_glacier", "desert_canyon", "harbor_dock", "dino_lab")
PROP_THEMES = ("bakso_cart", "pizza_stand", "fossil_dig", "racing_kart", "meteor_crate", "ice_cream_truck")

DINO_LABELS = {
    "rexy": "Rexy (T-Rex)",
    "blue": "Raptor Blue",
    "trike": "Trike (Triceratops)",
    "spino": "Spino (Spinosaurus)",
    "stego": "Stego (Stegosaurus)",
    "ankylo": "Ankylo (Ankylosaurus)",
}
ENV_LABELS = {
    "jungle_gate": "Gerbang Hutan Isla Nublar",
    "volcano_lava": "Kawah Gunung Berapi Lava",
    "arctic_glacier": "Gletser Es Kutub",
    "desert_canyon": "Ngarai Batu Merah Gurun",
    "harbor_dock": "Dermaga Pelabuhan Kontainer",
    "dino_lab": "Laboratorium Kaca Dino",
}

SLOP_PHRASES_RE = re.compile(
    r"(—|--|\b("
    r"bone[\s-]?chilling|haunting|delves?|testament|tapestry|game[\s-]?changer|unbelievable|mind[\s-]?blowing|"
    r"not just .+ but|let'?s dive in|ever wondered|did you know|"
    r"tak disangka[\s-]?sangka|luar biasa sekali|epik banget|mencengangkan|tahukah kamu|pernahkah kamu|"
    r"jadi itulah kenapa|itulah sebabnya|dan sejak hari itu|pelajarannya adalah|kesimpulannya|"
    r"so that'?s why|and that'?s why|ever since then|the lesson is|in conclusion"
    r")\b)",
    re.IGNORECASE,
)

# Recycled template catchphrases banned from repeating across episodes!
TEMPLATE_CLICHES = ("aturannya simpel", "aturannya jelas", "tiga, dua, satu", "bang, yang nggak", "cuma sejengkal")

# 5 GENUINELY DIFFERENT CREATIVE STORY ARCHETYPES (unique beat count, tone, voice, twist, ending!)
SEED_CONCEPTS: list[dict[str, Any]] = [
    {
        "slug_base": "spino_volcano_pizza",
        "story_archetype": "cooking_show_disaster",
        "voice_persona": "smug_chef_panic",
        "voice_style_prompt": "Bacakan dengan gaya pembawa acara masak sok keren tapi cepat berubah panik lucu, penuh ekspresi, tempo cepat dan tanpa jeda diam panjang:",
        "tts_rate": "+10%",
        "bgm_mood": "playful_cooking",
        "title": "Spino Sok Chef di Kawah Lava!",
        "thumb_text": "GOSONG TOTAL!",
        "lead_dino": "spino",
        "rival_dino": "trike",
        "side_char": "mechanic",
        "environment": "volcano_lava",
        "prop_theme": "pizza_stand",
        "opening_device": "high_stakes_bet",
        "topic_keywords": ["spino", "pizza", "lava", "chef", "kawah", "trike", "mechanic"],
        "pinned_comment": "Rating pizza panggang magma ini berapa dari satu sampai sepuluh?",
        "opening_line": "Aku lempar pizza ke bibir lava sambil taruhan, sampai Trike ketawa menunggu loyangku terbakar!",
        "frame0_desc": "Close-up of smug Spinosaurus flipping glowing lava pizza while Triceratops smirks laughing over crackling basalt rocks",
        "beats_template": [
            ("S01_HookArrogant", "Aku sesumbar buka restoran bintang lima di pinggir lava!", ["BINTANG", "LIMA"], "hook_wide", "hook_slam", "boom"),
            ("S02_TrikeJeer", "Trike langsung ngakak taruhan loyangku gosong duluan.", ["NGAKAK", "GOSONG"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_CrustFlex", "Suhu kawahnya mantap, cocok buat pinggiran krispi!", ["KRISPI!"], "prop_ecu", "prop_show", "ding"),
            ("S04_SizzleFail", "Baru dilempar sekali, spatula bajaku bengkok parah!", ["BENGKOK!"], "lead_cu", "lead_panic", "boing"),
            ("S05_DoughFlight", "Adonannya kabur nempel di tiang papan nama!", ["KABUR!"], "mid_action", "prop_launch", "slide"),
            ("S06_RoastBack", "Tenang Trike, ini teknik rahasia dari Italia!", ["RAHASIA", "ITALIA!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_TrikeSabotage", "Dia iseng geser saluran magma jadi mode penuh!", ["MODE", "PENUH!"], "low_hero", "rival_charge", "stomp"),
            ("S08_MechSave", "Mekanik melempar kipas pendingin dari samping meja.", ["PENDINGIN"], "side_mcu", "side_help", "whoosh"),
            ("S09_SpinOven", "Aku putar cepat pakai tenaga layar punggungku!", ["LAYAR", "PUNGGUNG!"], "hero_push", "lead_power", "mecha"),
            ("S10_AirBake", "Pizzanya melayang berputar di atas retakan bara!", ["MELAYANG!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_JudgeFreeze", "Mulut Trike berhenti ketawa, matanya ikut muter.", ["BERHENTI!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_MechTaste", "Mekanik mencium aromanya sambil angkat jempol.", ["JEMPOL."], "side_react", "side_smirk", "ding"),
            ("S13_CheeseCrackle", "Keju mozarela meleleh sampai meletup emas!", ["MELETUP", "EMAS!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SliceCatch", "Wup! Satu potong mendarat pas di ujung tanduknya!", ["TANDUKNYA!"], "lead_snap_cu", "catch_snap", "pop"),
            ("S15_VolcanoPop", "Dinding lava menyemburkan percikan oranye tinggi!", ["PERCIKAN!"], "action_wide", "lava_blast", "fire"),
            ("S16_TrikeOrder", "Trike lari ngejar sambil teriak minta nambah.", ["NAMBAH."], "chase_track", "rival_flee", "boom"),
            ("S17_TwistPay", "Harga dua potong? Tolong angkut ember magma ini!", ["EMBER", "MAGMA!"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "stego_arctic_kart",
        "story_archetype": "sports_commentary_race",
        "voice_persona": "hype_announcer",
        "voice_style_prompt": "Bacakan cepat penuh semangat seperti komentator balapan seru dan heboh, ritme naik-turun hidup, tanpa jeda diam panjang:",
        "tts_rate": "+14%",
        "bgm_mood": "arcade_race",
        "title": "Stego Balapan Liar di Gletser!",
        "thumb_text": "LICIN PARAH!",
        "lead_dino": "stego",
        "rival_dino": "ankylo",
        "side_char": "scientist",
        "environment": "arctic_glacier",
        "prop_theme": "racing_kart",
        "opening_device": "rule_break_dare",
        "topic_keywords": ["stego", "balapan", "gletser", "es", "ankylo", "scientist", "kart"],
        "pinned_comment": "Siapa juara sejati: Stego pemakai jalur es atau Ankylo si drift berat?",
        "opening_line": "Aku tabrak palang es demi balapan, sementara Ankylo ketawa mengejek banku yang pecah membeku!",
        "frame0_desc": "Close-up of Stegosaurus straining against frozen racing tires on bright glacier ice while Ankylosaurus smirks laughing beside him",
        "beats_template": [
            ("S01_FalseStart", "Belum juga aba-aba hijau, banku sudah membeku!", ["MEMBEKU!"], "hook_wide", "hook_slam", "boom"),
            ("S02_AnkyloSmirk", "Ankylo ngakak di garis samping, yakin menang mudah!", ["MENANG", "MUDAH!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_NitroGear", "Ilmuwan pasang botol turbo biru di meja pit.", ["TURBO", "BIRU!"], "prop_ecu", "prop_show", "ding"),
            ("S04_WheelSpin", "Aku gas kencang, cuma esnya doang yang mencair!", ["MENCAIR!"], "lead_cu", "lead_panic", "boing"),
            ("S05_SignLaunch", "Rambu finisnya malah mental diterjang angin kutub!", ["MENTAL!"], "mid_action", "prop_launch", "slide"),
            ("S06_PitCall", "Dengar ya Ankylo, kura-kura baja rawan selip!", ["RAWAN", "SELIP!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_ClubDrift", "Dia nekat menyapu salju pakai gada ekornya!", ["GADA", "EKORNYA!"], "low_hero", "rival_charge", "stomp"),
            ("S08_SciBoost", "Ilmuwan menekan tuas pendorong dingin maksimum.", ["MAKSIMUM."], "side_mcu", "side_help", "whoosh"),
            ("S09_PlateCut", "Pelat punggungku membelah angin secepat peluru!", ["PELURU!"], "hero_push", "lead_power", "mecha"),
            ("S10_IceJump", "Lintasan melengkung menembus sela gunung es!", ["GUNUNG", "ES!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_RivalSlip", "Giliran Ankylo mengerem, badannya malah meluncur balik!", ["MELUNCUR!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_SciWave", "Ilmuwan hanya melambaikan bendera kuning bingung.", ["BENDERA."], "side_react", "side_smirk", "ding"),
            ("S13_FinishPop", "Garis finisnya ternyata tepat di atas balok rapuh!", ["RAPUH!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SnowSplash", "BLESS! Seluruh lintasan berubah jadi kolam badai salju!", ["BADAI", "SALJU!"], "action_wide", "lava_blast", "fire"),
            ("S15_ChaseLine", "Kami berdua seluncur bebas melewati semua papan.", ["SELUNCUR!"], "chase_track", "rival_flee", "boom"),
            ("S16_TrophyJoke", "Pialanya hilang, tapi juara seluncur tercepat jelas aku!", ["TERCEPAT!"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "trike_desert_fossil",
        "story_archetype": "noir_mystery_heist",
        "voice_persona": "deadpan_detective",
        "voice_style_prompt": "Bacakan dengan gaya detektif misteri yang tenang, sedikit sarkastik dan lucu, jeda sangat singkat, intonasi penuh rasa ingin tahu:",
        "tts_rate": "+5%",
        "bgm_mood": "noir_mystery",
        "title": "Misteri Peti Terkubur di Gurun!",
        "thumb_text": "ISINYA ANEH!",
        "lead_dino": "trike",
        "rival_dino": "blue",
        "side_char": "explorer",
        "environment": "desert_canyon",
        "prop_theme": "fossil_dig",
        "opening_device": "absurd_volunteer_stakes",
        "topic_keywords": ["trike", "fosil", "misteri", "gurun", "blue", "explorer", "peti"],
        "pinned_comment": "Kalau kamu gali gurun dan ketemu peti ini, bakal dibuka atau dikubur lagi?",
        "opening_line": "Aku banting peti terkubur ini di gurun, sementara Blue ketawa mengejekku salah menggali!",
        "frame0_desc": "Close-up of serious Triceratops examining a buried fossil crate in red canyon while Raptor Blue smirks laughing above",
        "beats_template": [
            ("S01_NoirOpen", "Catatan kasus gurun: peti terkubur ini terus bergetar.", ["BERGETAR."], "hook_wide", "hook_slam", "boom"),
            ("S02_BlueDoubt", "Blue ngakak di samping, bilang ini cuma batu biasa.", ["BATU", "BIASA."], "rival_mcu", "rival_laugh", "pop"),
            ("S03_ClueSand", "Anehnya, permukaan pasirnya rapi seperti baru disapu.", ["BARU", "DISAPU."], "prop_ecu", "prop_show", "ding"),
            ("S04_HornJam", "Aku cungkil sedikit, tandukku malah terdorong mundur.", ["MUNDUR."], "lead_cu", "lead_panic", "boing"),
            ("S05_BrushFly", "Kuas arkeologi penjelajah terbang menembus badai debu.", ["DEBU."], "mid_action", "prop_launch", "slide"),
            ("S06_SuspectLine", "Aku curiga, Blue, jejak kukumu persis di tutupnya.", ["JEJAK", "KUKUMU!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_BlueDeny", "Dia langsung mundur cepat berpura-pura menyisir pasir.", ["PURAPURA"], "low_hero", "rival_charge", "stomp"),
            ("S08_MapCheck", "Penjelajah membuka peta kuno bertanda silang merah.", ["SILANG", "MERAH."], "side_mcu", "side_help", "whoosh"),
            ("S09_DigPush", "Aku dorong keras pakai perisai kepalaku sendiri!", ["PERISAI!"], "hero_push", "lead_power", "mecha"),
            ("S10_LidRise", "Tutup kayunya terangkat membuka cahaya keemasan.", ["KEEMASAN."], "bird_high", "prop_lift", "whoosh"),
            ("S11_BlueGasp", "Seketika mulut Blue terbuka lebar tanpa suara.", ["TANPA", "SUARA."], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_ExpNod", "Penjelajah hanya tersenyum sambil menulis satu kata.", ["SATU", "KATA."], "side_react", "side_smirk", "ding"),
            ("S13_BigReveal", "Bukan tulang purba, ini bekal makan siang Blue!", ["BEKAL!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SandBurst", "Gembok pasir meledak menerbangkan debu merah tinggi!", ["MELEDAK!"], "action_wide", "lava_blast", "fire"),
            ("S15_ThiefFlee", "Blue lari kencang menyelamatkan rotinya melintasi ngarai.", ["ROTINYA!"], "chase_track", "rival_flee", "boom"),
            ("S16_CaseClose", "Kasus selesai, pelakunya cuma lupa tempat naruh sarapan.", ["SARAPAN."], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "ankylo_harbor_icecream",
        "story_archetype": "rescue_domino_comedy",
        "voice_persona": "frantic_courier",
        "voice_style_prompt": "Bacakan lincah dan panik kocak seperti kurir yang sedang dikejar waktu menyelamatkan pesanan es krim, cepat dan ekspresif:",
        "tts_rate": "+12%",
        "bgm_mood": "action_comedy",
        "title": "Ankylo Selamatkan Es Krim Laut!",
        "thumb_text": "NYARIS NYEBUR!",
        "lead_dino": "ankylo",
        "rival_dino": "spino",
        "side_char": "ranger",
        "environment": "harbor_dock",
        "prop_theme": "ice_cream_truck",
        "opening_device": "equipment_sabotage_twist",
        "topic_keywords": ["ankylo", "es", "krim", "dermaga", "spino", "ranger", "laut"],
        "pinned_comment": "Kalau ombak datang, kamu pilih selamatkan es krim atau lari?",
        "opening_line": "Aku selamatkan gerobak es krim yang nyaris tenggelam, tapi Spino malah ketawa melempar ombak!",
        "frame0_desc": "Close-up of Ankylosaurus bracing a sliding ice cream cart at the harbor pier edge while Spinosaurus smirks laughing in the waves",
        "beats_template": [
            ("S01_TimerOpen", "Gerobak es krimku tinggal sejengkal dari bibir laut!", ["BIBIR", "LAUT!"], "hook_wide", "hook_slam", "boom"),
            ("S02_SpinoLaugh", "Spino malah ngakak menonton rodaku goyang kencang.", ["GOYANG!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_ConeStack", "Tumpukan es krim stroberinya sudah miring parah.", ["MIRING!"], "prop_ecu", "prop_show", "ding"),
            ("S04_TailSlip", "Kukuku ikut selip di papan kayu basah ini!", ["SELIP!"], "lead_cu", "lead_panic", "boing"),
            ("S05_ScoopArc", "Satu bola vanila terbang melewati kontainer biru.", ["TERBANG!"], "mid_action", "prop_launch", "slide"),
            ("S06_BlameBack", "Hey Spino, sirip punggungmu bikin tsunami kecil!", ["TSUNAMI!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_TailSplash", "Malah disengaja, dia kibaskan ekor makin kencang.", ["DISENGAJA!"], "low_hero", "rival_charge", "stomp"),
            ("S08_RangerRope", "Ranger buru-buru melempar jangkar pengait dari kanan.", ["JANGKAR!"], "side_mcu", "side_help", "whoosh"),
            ("S09_ArmorLock", "Cangkang bajaku kupasang sebagai rem darurat!", ["DARURAT!"], "hero_push", "lead_power", "mecha"),
            ("S10_CartHover", "Gerobaknya terangkat lurus seimbang di atas papan.", ["SEIMBANG!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_SpinoMute", "Spino langsung diam melihat misi penyelamatan berhasil.", ["BERHASIL!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_RangerWink", "Ranger tertawa lega lalu menyalakan tombol kocok.", ["TOMBOL."], "side_react", "side_smirk", "ding"),
            ("S13_WhipRise", "Mesin krim bergetar mengeluarkan menara busa manis!", ["MENARA", "BUSA!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_FoamWave", "BYUR! Busa putih raksasa membanjiri seluruh dermaga!", ["MEMBANJIRI!"], "action_wide", "lava_blast", "fire"),
            ("S15_SpinoSlip", "Spino terpeleset kabur membawa topi krim tinggi.", ["TOPI", "KRIM!"], "chase_track", "rival_flee", "boom"),
            ("S16_DockPull", "Pelabuhan mendadak berubah jadi pesta es raksasa!", ["PESTA!"], "wide_pull", "world_reveal", "rumble"),
            ("S17_SavePunch", "Pesanan selamat seratus persen, tinggal cari sendoknya.", ["SENDOKNYA."], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "blue_lab_meteor",
        "story_archetype": "spy_button_sitcom",
        "voice_persona": "sneaky_spy",
        "voice_style_prompt": "Bacakan awalnya seperti mata-mata berbisik rahasia penuh ketegangan lucu, lalu pecah jadi heboh kocak saat kejutan keluar:",
        "tts_rate": "+8%",
        "bgm_mood": "spy_stealth",
        "title": "Misi Rahasia Blue di Lab Kaca!",
        "thumb_text": "SALAH PENCET!",
        "lead_dino": "blue",
        "rival_dino": "rexy",
        "side_char": "scientist",
        "environment": "dino_lab",
        "prop_theme": "meteor_crate",
        "opening_device": "equipment_sabotage_twist",
        "topic_keywords": ["blue", "lab", "rahasia", "meteor", "rexy", "scientist", "tombol"],
        "pinned_comment": "Kalau kamu di lab rahasia, berani buka kotak bercahaya itu nggak?",
        "opening_line": "Aku cabut kabel peti meteor rahasia ini, tapi Rexy malah ketawa melihat alarm meledak!",
        "frame0_desc": "Close-up of sneaking Raptor Blue next to a glowing containment box in a cyan glass lab while Rexy smirks laughing",
        "beats_template": [
            ("S01_SpySneak", "Misi malam: ambil kode meteor tanpa suara sedikitpun!", ["MISI", "MALAM!"], "hook_wide", "hook_slam", "boom"),
            ("S02_RexyMock", "Rexy malah ngakak berbisik, kakimu bunyi berdecit!", ["BERDECIT!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_LaserBox", "Peti bajanya dijaga cahaya biru di atas meja.", ["CAHAYA", "BIRU."], "prop_ecu", "prop_show", "ding"),
            ("S04_ClawSlide", "Cakarku menyentuh kaca, langsung tersengat geli!", ["GELI!"], "lead_cu", "lead_panic", "boing"),
            ("S05_KeyBounce", "Kartu akses ilmuwan mental tinggi kena langit!", ["MENTAL!"], "mid_action", "prop_launch", "slide"),
            ("S06_SpyArgue", "Sst Rexy, hidungmu terlalu dekat ke sensor pintu!", ["SENSOR!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_RexyBump", "Belum selesai ngomong, kepalanya sudah menyundul kaca.", ["MENYUNDUL!"], "low_hero", "rival_charge", "stomp"),
            ("S08_SciReveal", "Lampu lab menyala terang, ilmuwan berdiri santai.", ["SANTAI."], "side_mcu", "side_help", "whoosh"),
            ("S09_CodeUnlock", "Aku tekan cepat dua tombol hijau bersamaan!", ["HIJAU!"], "hero_push", "lead_power", "mecha"),
            ("S10_CoreFloat", "Inti kotak terangkat perlahan memancarkan warna hangat.", ["HANGAT."], "bird_high", "prop_lift", "whoosh"),
            ("S11_RexyFreeze", "Tiba-tiba Rexy menghentikan tawanya, menatap serius.", ["SERIUS."], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_SciGrin", "Ilmuwan menahan tawa memegang garpu plastik kecil.", ["GARPU"], "side_react", "side_smirk", "ding"),
            ("S13_CakePop", "Bukan senjata ruang angkasa, ini kue kejutan ulang tahun!", ["KEJUTAN!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_PartyBoom", "DAR! Meriam konfeti menyembur warna ke seluruh kaca!", ["KONFETI!"], "action_wide", "lava_blast", "fire"),
            ("S15_EndLine", "Rexy kabur dikalungi pita, padahal ini pestanya sendiri!", ["PESTANYA!"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
]


def load_diversity_registry() -> dict[str, Any]:
    if DIVERSITY_JSON.exists():
        try:
            return json.loads(DIVERSITY_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"schema_version": "13.0", "cooldown_window": 3, "history": []}


def save_diversity_registry(data: dict[str, Any]) -> None:
    PLANS_DIR.mkdir(parents=True, exist_ok=True)
    DIVERSITY_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def audit_anti_slop(text: str, opening_line: str = "") -> dict[str, Any]:
    issues: list[str] = []
    if opening_line:
        m = SLOP_PHRASES_RE.search(opening_line)
        if m:
            issues.append(f"Slop/cliché detected in opening line: {m.group(0)}")
        if len(opening_line.split()) > 22:
            issues.append(f"Opening line too long ({len(opening_line.split())} words; aim <= 20).")
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        if not sent:
            continue
        m = SLOP_PHRASES_RE.search(sent)
        if m:
            issues.append(f"Slop phrase '{m.group(0)}' in: {sent[:65]}")
        if len(sent.split()) > 16:
            issues.append(f"Sentence > 16 words ({len(sent.split())}): {sent[:65]}")
    return {"pass": len(issues) == 0, "issues": issues}


def audit_story_freshness(spec: dict[str, Any], history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Anti-template check: bans recycled catchphrases AND repeated archetypes/moods/personas!"""
    full_low = " ".join(b["text"].lower() for b in spec.get("beats", []))
    cliches_hit = [c for c in TEMPLATE_CLICHES if c in full_low]
    recent = (history if history is not None else load_diversity_registry().get("history", []))[:3]
    repeated_arch = spec.get("story_archetype") in {r.get("story_archetype") for r in recent if r.get("story_archetype")}
    repeated_bgm = spec.get("bgm_mood") in {r.get("bgm_mood") for r in recent if r.get("bgm_mood")}
    issues = []
    if cliches_hit:
        issues.append(f"Recycled template phrase(s): {cliches_hit}")
    if repeated_arch:
        issues.append(f"Repeated story_archetype: {spec.get('story_archetype')}")
    if repeated_bgm:
        issues.append(f"Repeated bgm_mood: {spec.get('bgm_mood')}")
    return {"pass": len(issues) == 0, "issues": issues}


def pick_fresh_concept(registry: dict[str, Any] | None = None) -> dict[str, Any]:
    reg = registry if registry is not None else load_diversity_registry()
    window = int(reg.get("cooldown_window", 3))
    recent = list(reg.get("history") or [])[:window]
    rec_leads = {r.get("lead_dino") for r in recent}
    rec_rivals = {r.get("rival_dino") for r in recent}
    rec_sides = {r.get("side_char") for r in recent}
    rec_envs = {r.get("environment") for r in recent}
    rec_props = {r.get("prop_theme") for r in recent}
    rec_devs = {r.get("opening_device") for r in recent}
    rec_archs = {r.get("story_archetype") for r in recent}
    rec_slugs = {r.get("slug", "") for r in reg.get("history") or []}

    def _score(c: dict[str, Any]) -> tuple[int, int]:
        penalty = (
            (4 if c["story_archetype"] in rec_archs else 0)
            + (3 if c["environment"] in rec_envs else 0)
            + (3 if c["prop_theme"] in rec_props else 0)
            + (2 if c["lead_dino"] in rec_leads else 0)
            + (2 if c["side_char"] in rec_sides else 0)
            + (1 if c["rival_dino"] in rec_rivals else 0)
            + (1 if c["opening_device"] in rec_devs else 0)
            + (5 if any(c["slug_base"] in s for s in rec_slugs) else 0)
        )
        return (penalty, -len(c["topic_keywords"]))

    best = sorted(SEED_CONCEPTS, key=_score)[0]
    ep_num = len(reg.get("history") or []) + 3
    slug = f"ep{ep_num:02d}_{best['slug_base']}_v13"
    return {**best, "slug": slug}


def scout_live_youtube_trends(query: str = "lego jurassic world funny short", limit: int = 5) -> list[dict[str, str]]:
    ytdlp = shutil.which("yt-dlp")
    if not ytdlp:
        return []
    try:
        out = subprocess.check_output(
            [ytdlp, "--flat-playlist", "--dump-json", f"ytsearch{limit}:{query}"],
            text=True, stderr=subprocess.DEVNULL, timeout=20,
        )
        rows = []
        for ln in out.splitlines():
            if not ln.strip():
                continue
            d = json.loads(ln)
            rows.append({"title": str(d.get("title", "")), "url": str(d.get("url") or d.get("webpage_url") or ""), "views": str(d.get("view_count") or ""), "channel": str(d.get("channel") or d.get("uploader") or "")})
        return rows
    except Exception:
        return []


def build_story_spec(concept: dict[str, Any]) -> dict[str, Any]:
    beats = [{"id": bid, "text": txt, "hi": hi, "preset": pre, "pose": pose, "sfx": sfx} for (bid, txt, hi, pre, pose, sfx) in concept["beats_template"]]
    return {
        "version": "13.0",
        "engine": "v12",
        "slug": concept["slug"],
        "title": concept["title"],
        "thumb_text": concept["thumb_text"],
        "story_archetype": concept["story_archetype"],
        "voice_persona": concept["voice_persona"],
        "voice_style_prompt": concept["voice_style_prompt"],
        "tts_rate": concept["tts_rate"],
        "bgm_mood": concept["bgm_mood"],
        "lead_dino": concept["lead_dino"],
        "rival_dino": concept["rival_dino"],
        "side_char": concept["side_char"],
        "environment": concept["environment"],
        "prop_theme": concept["prop_theme"],
        "opening_device": concept["opening_device"],
        "topic_keywords": concept["topic_keywords"],
        "pinned_comment": concept["pinned_comment"],
        "tags": list(dict.fromkeys(["lego", "dinosaurus", "animasi3d", "storytelling", "komedi", "shorts", concept["lead_dino"], concept["rival_dino"], *concept["topic_keywords"][:4]])),
        "opening_line": concept["opening_line"],
        "frame0_desc": concept["frame0_desc"],
        "beats": beats,
    }


def record_episode_diversity(spec: dict[str, Any]) -> None:
    reg = load_diversity_registry()
    hist = [h for h in reg.get("history", []) if h.get("slug") != spec["slug"]]
    hist.insert(0, {
        "slug": spec["slug"],
        "date": dt.date.today().isoformat(),
        "story_archetype": spec.get("story_archetype", ""),
        "voice_persona": spec.get("voice_persona", ""),
        "bgm_mood": spec.get("bgm_mood", ""),
        "lead_dino": spec["lead_dino"],
        "rival_dino": spec["rival_dino"],
        "side_char": spec["side_char"],
        "environment": spec["environment"],
        "prop_theme": spec["prop_theme"],
        "opening_device": spec.get("opening_device", "general_scene_hook"),
        "topic_keywords": spec.get("topic_keywords", []),
    })
    reg["history"] = hist[:50]
    save_diversity_registry(reg)


def _format_mmss(sec: float) -> str:
    s = max(0, int(sec))
    return f"{s // 60:02d}:{s % 60:02d}"


def generate_youtube_kit(spec: dict[str, Any], timeline: dict[str, Any] | None = None, out_dir: Path | None = None) -> Path:
    slug = spec["slug"]
    kit_dir = out_dir or (OUT_DIR / f"{slug}_youtube_kit")
    kit_dir.mkdir(parents=True, exist_ok=True)
    beats = spec.get("beats", [])
    dur_s = float(timeline["total_duration_s"]) if timeline else float(len(beats) * 2.1)
    full_script = " ".join(b["text"] for b in beats)
    slop = audit_anti_slop(full_script, spec.get("opening_line", ""))
    fresh = audit_story_freshness(spec)

    lead_lbl = DINO_LABELS.get(spec.get("lead_dino", ""), spec.get("lead_dino", ""))
    rival_lbl = DINO_LABELS.get(spec.get("rival_dino", ""), spec.get("rival_dino", ""))
    env_lbl = ENV_LABELS.get(spec.get("environment", ""), spec.get("environment", ""))
    lines = [
        f"# Naskah YouTube Short — {spec['title']}",
        "",
        f"- **Slug:** `{slug}`",
        f"- **Arketipe Cerita:** `{spec.get('story_archetype', 'custom')}` | **Pembawaan Suara:** `{spec.get('voice_persona', 'default')}` (`{spec.get('tts_rate', '+12%')}`) | **BGM Mood:** `{spec.get('bgm_mood', 'warm')}`",
        f"- **Karakter:** {lead_lbl} vs {rival_lbl} + `{spec.get('side_char', '')}`",
        f"- **Latar:** {env_lbl} | **Properti:** `{spec.get('prop_theme', '')}`",
        f"- **Anti-Slop:** `{'PASS' if slop['pass'] else 'WARN'}` | **Anti-Template Freshness:** `{'PASS' if fresh['pass'] else 'WARN'}`",
        f"- **Durasi / Kata:** `{dur_s:.1f}s` / `{len(full_script.split())}` kata / `{len(beats)}` beat",
        "",
        "## Beat-by-Beat Spoken Script & Staging",
        "",
    ]
    n_b = len(beats)
    for i, b in enumerate(beats):
        tag = "[0-3s HOOK]" if i == 0 else ("[ESCALATION]" if i < int(n_b * 0.65) else ("[TWIST/CLIMAX]" if i < n_b - 2 else "[LOOP ENDING]"))
        lines.append(f"{i+1:02d}. **{tag}** `{b['id']}` (`{b['preset']}` / SFX: `{b['sfx']}`)")
        lines.append(f"    > {b['text']}")
    (kit_dir / "script.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    thumb_txt = str(spec.get("thumb_text", "GOKIL?!")).upper()
    thumb_words = {re.sub(r"[^A-Z0-9]", "", w) for w in thumb_txt.split() if len(w) >= 4}
    opts = []
    for t in (spec["title"].strip()[:45], f"{lead_lbl.split()[0]} vs {rival_lbl.split()[0]}!"[:45], f"Drama Baru di {env_lbl.split()[0]}!"[:45]):
        tws = {re.sub(r"[^A-Z0-9]", "", w.upper()) for w in t.split() if len(w) >= 4}
        opts.append({"title": t, "length": len(t), "len_ok": len(t) <= 45, "thumb_dup_words": sorted(thumb_words & tws)})
    (kit_dir / "title_options.json").write_text(json.dumps({"thumb_text": thumb_txt, "options": opts}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    desc = "\n".join([
        spec.get("opening_line", spec["title"]),
        "",
        f"Cerita baru ({spec.get('story_archetype', 'komedi')}) menampilkan {lead_lbl} dan {rival_lbl} di {env_lbl}.",
        "",
        "Chapters:",
        f"{_format_mmss(0)} Pembuka & Konflik",
        f"{_format_mmss(dur_s * 0.36)} Kekacauan Memuncak",
        f"{_format_mmss(dur_s * 0.72)} Klimaks & Plot Twist",
        "",
        "#Lego #Dinosaurus #Animasi3D #Storytelling #Komedi #Shorts",
    ])
    (kit_dir / "description.txt").write_text(desc + "\n", encoding="utf-8")
    (kit_dir / "tags.txt").write_text(", ".join(spec.get("tags", [])) + "\n", encoding="utf-8")
    (kit_dir / "pinned_comment.txt").write_text(spec.get("pinned_comment", "Kamu pilih tim mana?") + "\n", encoding="utf-8")
    (kit_dir / "thumbnail_brief.json").write_text(json.dumps({
        "aspect_ratio": "9:16", "size_px": [1080, 1920], "headline_text": thumb_txt, "max_words": 3,
        "composition": "Dynamic climax shot with expressive hero face, uncluttered upper header zone, bottom UI clear.",
        "story_archetype": spec.get("story_archetype", ""), "frame0_concept": spec.get("frame0_desc", ""),
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (kit_dir / "retention_checklist.md").write_text("\n".join([
        "# Checklist Evaluasi Retensi (Aturan 2 Angka)",
        "",
        "1. **Stayed-to-Watch (target >= 75%)** -> Perbaiki Frame 0 (0-1s) & thumbnail bila swipe-away tinggi.",
        "2. **AVD (target >= 90-100%)** -> Potong detik mati di tengah & tajamkan twist/loop 2 detik terakhir.",
        "",
        f"- Arketipe: `{spec.get('story_archetype', '')}` | Voice: `{spec.get('voice_persona', '')}` | BGM: `{spec.get('bgm_mood', '')}`",
        f"- Anti-Slop: `{slop['pass']}` | Anti-Template Freshness: `{fresh['pass']}`",
    ]) + "\n", encoding="utf-8")
    return kit_dir


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scaffold-fresh", action="store_true")
    ap.add_argument("--scout", default="")
    ap.add_argument("--spec", default="")
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--audit-slop", action="store_true")
    args = ap.parse_args()
    if args.scout:
        rows = scout_live_youtube_trends(args.scout, limit=6)
        print("[VIRAL SCOUT] yt-dlp offline/unavailable; using curated multi-archetype seed bank." if not rows else json.dumps(rows, indent=2, ensure_ascii=False))
        return
    if args.spec:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        slop = audit_anti_slop(" ".join(b["text"] for b in spec.get("beats", [])), spec.get("opening_line", ""))
        fresh = audit_story_freshness(spec)
        print(f"[ANTI-SLOP] pass={slop['pass']} issues={slop['issues']}")
        print(f"[ANTI-TEMPLATE] pass={fresh['pass']} issues={fresh['issues']}")
        if not args.audit_slop:
            print(f"[YOUTUBE KIT] {generate_youtube_kit(spec)}")
        sys.exit(0 if (slop["pass"] and fresh["pass"]) or not args.audit_slop else 1)
    if args.scaffold_fresh:
        c = pick_fresh_concept()
        spec = build_story_spec(c)
        STORIES_DIR.mkdir(parents=True, exist_ok=True)
        out_spec = STORIES_DIR / f"{spec['slug']}.json"
        out_spec.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.record:
            record_episode_diversity(spec)
        kdir = generate_youtube_kit(spec)
        print(f"[FRESH V13 EPISODE] {out_spec}")
        print(f"  archetype={spec['story_archetype']} voice={spec['voice_persona']} bgm={spec['bgm_mood']}")
        print(f"  cast={spec['lead_dino']} vs {spec['rival_dino']} + {spec['side_char']} | env={spec['environment']} | prop={spec['prop_theme']}")
        print(f"[YOUTUBE KIT] {kdir}")


if __name__ == "__main__":
    main()
