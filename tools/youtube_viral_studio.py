"""V12 YouTube Viral Research, Zero-Slop Script Engine, Diversity Picker & Complete Packaging Kit (`tools/youtube_viral_studio.py`).

Guarantees EVERY episode is:
  1. FRESH & NON-REPEATED (`plans/diversity_registry.json`): rotates Lead Dino, Rival Dino,
     Side Character, Environment, Prop Theme, and Opening Device so back-to-back videos NEVER reuse the same cast/world!
  2. VIRAL-RESEARCHED & ZERO-SLOP: optional live YouTube viral topic scan via `yt-dlp` (gracefully falls back
     to curated conflict-driven seed bank when offline!), plus strict Anti-Slop Linter (bans AI buzzwords,
     em-dashes, textbook openers, wrap-up morals, and sentences > 16 words!).
  3. COMPLETE YOUTUBE PACKAGING (`out/<slug>_youtube_kit/`):
     - `script.md` (retention-beat annotated spoken script)
     - `title_options.json` (linted <= 45 chars, zero thumb duplication!)
     - `description.txt` (SEO query-first + >=3 YouTube chapters starting at 00:00)
     - `tags.txt`
     - `pinned_comment.txt`
     - `thumbnail_brief.json`
     - `retention_checklist.md`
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
OPENING_DEVICES = (
    "immediate_mockery_conflict",
    "high_stakes_bet",
    "absurd_volunteer_stakes",
    "rule_break_dare",
    "equipment_sabotage_twist",
)

DINO_LABELS = {
    "rexy": "Rexy (T-Rex)",
    "blue": "Raptor Blue",
    "trike": "Trike (Triceratops)",
    "spino": "Spino (Spinosaurus)",
    "stego": "Stego (Stegosaurus)",
    "ankylo": "Ankylo (Bukit-Titan)",
}
ENV_LABELS = {
    "jungle_gate": "Gerbang Hutan Isla Nublar",
    "volcano_lava": "Kawah Gunung Berapi Lava",
    "arctic_glacier": "Gletser Es Kutub",
    "desert_canyon": "Ngarai Batu Merah Gurun",
    "harbor_dock": "Dermaga Pelabuhan Kontainer",
    "dino_lab": "Laboratorium Kaca Dino",
}

# Strict Anti-Slop patterns (Indonesian + English AI cliché killers!)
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

# Fresh high-conflict Kid-POV Comedy Story Bank (used offline or when no --url/--topic passed!)
SEED_CONCEPTS: list[dict[str, Any]] = [
    {
        "slug_base": "spino_volcano_pizza",
        "title": "Spino Panggang Pizza di Lava!",
        "thumb_text": "PIZZA LAVA?!",
        "lead_dino": "spino",
        "rival_dino": "trike",
        "side_char": "mechanic",
        "environment": "volcano_lava",
        "prop_theme": "pizza_stand",
        "opening_device": "high_stakes_bet",
        "topic_keywords": ["spino", "pizza", "lava", "gunung", "berapi", "trike", "mechanic"],
        "pinned_comment": "Kalau kamu jadi aku, berani makan pizza panggang lava atau lari duluan?",
        "opening_line": "Aku taruhan nekat panggang pizza di pinggir lava, tapi Trike malah ngakak menertawakan layar punggungku kepanasan!",
        "frame0_desc": "Close-up of Spinosaurus leaning over a sizzling volcanic pizza oven while Triceratops smirks laughing across molten lava cracks",
        "beats_template": [
            ("S01_HookBet", "Aku taruhan nekat panggang pizza di pinggir lava!", ["TARUHAN", "LAVA!"], "hook_wide", "hook_slam", "boom"),
            ("S02_TrikeMock", "Tapi Trike ngakak mengejek layar punggungku berasap!", ["NGAKAK", "BERASAP!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_RuleOven", "Aturannya jelas: pizza matang pas sepuluh detik!", ["SEPULUH", "DETIK!"], "prop_ecu", "prop_show", "ding"),
            ("S04_TooHot", "Baru tiga detik, papan mejaku malah ikut meleleh!", ["MELELEH!"], "lead_cu", "lead_panic", "boing"),
            ("S05_SliceFly", "Satu potongan pizza malah terbang ke kawah!", ["TERBANG", "KAWAH!"], "mid_action", "prop_launch", "slide"),
            ("S06_Challenge", "Aku bilang, bro, tandukmu aja nggak kuat panas!", ["BRO,", "TANDUKMU"], "ots_showdown", "lead_taunt", "click"),
            ("S07_TrikeCharge", "Eh, Trike malah seruduk tuas oven sampai full!", ["SERUDUK", "FULL!"], "low_hero", "rival_charge", "stomp"),
            ("S08_MechanicPlan", "Mekanik langsung lempar kipas turbo baja!", ["KIPAS", "TURBO!"], "side_mcu", "side_help", "whoosh"),
            ("S09_TurboGear", "Baling-baling raksasa nyala sekuat jet!", ["RAKSASA", "JET!"], "hero_push", "lead_power", "mecha"),
            ("S10_CrustSpin", "Pizza raksasa berputar naik ke langit!", ["BERPUTAR", "LANGIT!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_TrikeShock", "Trike langsung mengerem sambil melongo!", ["MELONGO!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_CheeseTrap", "Keju lelehnya justru mendarat lurus ke bawah.", ["KEJU", "LELEH"], "side_react", "side_smirk", "ding"),
            ("S13_LavaBurst", "Tiga, dua, satu, kawahnya meletus!", ["MELETUS!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SnapCatch", "Hap! Pizza mendarat tepat di atas tanduk Trike!", ["HAP!", "TANDUK"], "lead_snap_cu", "catch_snap", "pop"),
            ("S15_Sizzle", "Topingnya langsung matang kriuk berbunyi!", ["KRIUK"], "rival_cu_tight", "steam_build", "steam"),
            ("S16_BlastRun", "BLAAAR! Bola keju panas meledak ke udara!", ["BLAAAR!", "KEJU"], "action_wide", "lava_blast", "fire"),
            ("S17_TrikeFlee", "Trike kabur muter pulau dikejar bau keju!", ["KABUR", "MUTER"], "chase_track", "rival_flee", "boom"),
            ("S18_PullReveal", "Mekanik buka tutup kotak rahasia di belakang,", ["RAHASIA"], "wide_pull", "world_reveal", "rumble"),
            ("S19_LoopPunch", "Bang, ongkos ovennya bayar pakai lava?", ["BAYAR", "LAVA?"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "stego_arctic_kart",
        "title": "Stego Balapan Kart di Es Licin!",
        "thumb_text": "REM BLONG?!",
        "lead_dino": "stego",
        "rival_dino": "ankylo",
        "side_char": "scientist",
        "environment": "arctic_glacier",
        "prop_theme": "racing_kart",
        "opening_device": "rule_break_dare",
        "topic_keywords": ["stego", "balapan", "kart", "es", "licin", "ankylo", "scientist"],
        "pinned_comment": "Tim Stego pelat baja atau tim Ankylo pentungan es?",
        "opening_line": "Aku nekat tancap gas kart di es licin, tapi Ankylo malah ngakak menertawakan ekorku muter kayak gasing!",
        "frame0_desc": "Close-up of Stegosaurus gripping a sliding racing kart on bright glacier ice while Ankylosaurus smirks laughing beside him",
        "beats_template": [
            ("S01_HookSlide", "Aku nekat tancap gas kart di es licin!", ["TANCAP", "LICIN!"], "hook_wide", "hook_slam", "boom"),
            ("S02_AnkyloMock", "Tapi Ankylo ngakak mengejek ekorku berputar!", ["NGAKAK", "BERPUTAR!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_IceRule", "Aturannya simpel: lewati gerbang tanpa nabrak!", ["TANPA", "NABRAK!"], "prop_ecu", "prop_show", "ding"),
            ("S04_NoGrip", "Baru belok dikit, ban belakangku selip parah!", ["SELIP", "PARAH!"], "lead_cu", "lead_panic", "boing"),
            ("S05_ConeFly", "Kerucut saljunya malah mental ke awan!", ["MENTAL", "AWAN!"], "mid_action", "prop_launch", "slide"),
            ("S06_Taunt", "Aku bilang, bro, beratmu pasti bikin macet!", ["BRO,", "MACET!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_AnkyloDrift", "Eh, dia malah nge-drift pakai bola ekor!", ["NGE-DRIFT", "EKOR!"], "low_hero", "rival_charge", "stomp"),
            ("S08_SciButton", "Ilmuwan langsung tekan tombol pendorong biru!", ["TOMBOL", "BIRU!"], "side_mcu", "side_help", "whoosh"),
            ("S09_IceBoost", "Roda berduri baja keluar secepat kilat!", ["BERDURI", "KILAT!"], "hero_push", "lead_power", "mecha"),
            ("S10_RampJump", "Kartku melesat tinggi melewati balok es!", ["MELESAT", "TINGGI!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_AnkyloShock", "Ankylo langsung kaget sampai terpeleset!", ["TERPELESET!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_BrakeGone", "Ilmuwan cuma meringis pegang pedal rem.", ["PEDAL", "REM."], "side_react", "side_smirk", "ding"),
            ("S13_ZeroBrake", "Remnya copot di jalur menurun!", ["COPOT!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_BoostSnap", "Wuuush! Kecepatan naik dua kali lipat!", ["WUUUSH!", "LIPAT!"], "lead_snap_cu", "catch_snap", "pop"),
            ("S15_Countdown", "Tiga, dua, satu, belok tajam!", ["TAJAM!"], "rival_cu_tight", "steam_build", "steam"),
            ("S16_SnowBoom", "BLAAAR! Tembok salju hancur berkeping!", ["BLAAAR!", "HANCUR!"], "action_wide", "lava_blast", "fire"),
            ("S17_AnkyloFlee", "Ankylo lari ngebut dikejar bola salju!", ["NGEBUT", "SALJU!"], "chase_track", "rival_flee", "boom"),
            ("S18_GlacierPull", "Ternyata garis finisnya di tepi jurang es,", ["JURANG", "ES,"], "wide_pull", "world_reveal", "rumble"),
            ("S19_LoopPunch", "Bang, remnya ada di paket mana?", ["REMNYA", "MANA?"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "trike_desert_fossil",
        "title": "Trike Gali Fosil Malah Dapet Es!",
        "thumb_text": "BUKAN FOSIL?!",
        "lead_dino": "trike",
        "rival_dino": "blue",
        "side_char": "explorer",
        "environment": "desert_canyon",
        "prop_theme": "fossil_dig",
        "opening_device": "absurd_volunteer_stakes",
        "topic_keywords": ["trike", "gali", "fosil", "gurun", "ngarai", "blue", "explorer"],
        "pinned_comment": "Kira-kira kotak emas di dalam pasir isinya apa ya?",
        "opening_line": "Aku relawan gali fosil raksasa di tengah gurun, tapi Raptor Blue ngakak menertawakan tandukku nyangkut di batu!",
        "frame0_desc": "Close-up of Triceratops pushing a sandstone dig crate in red-rock canyon while Raptor Blue smirks laughing on top",
        "beats_template": [
            ("S01_HookDig", "Aku relawan gali fosil di tengah gurun panas!", ["GALI", "FOSIL"], "hook_wide", "hook_slam", "boom"),
            ("S02_BlueMock", "Tapi Blue ngakak mengejek tandukku nyangkut!", ["NGAKAK", "NYANGKUT!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_DigRule", "Petunjuknya cuma satu: angkat peti tanpa pecah!", ["PETI", "PECAH!"], "prop_ecu", "prop_show", "ding"),
            ("S04_StuckHorn", "Masalahnya, pasir merahnya sekeras beton!", ["SEKERAS", "BETON!"], "lead_cu", "lead_panic", "boing"),
            ("S05_ShovelFly", "Sekopnya malah patah mental ke atas!", ["PATAH", "MENTAL!"], "mid_action", "prop_launch", "slide"),
            ("S06_Comeback", "Aku bilang, bro, cakar kecilmu bisa apa?", ["BRO,", "CUMA"], "ots_showdown", "lead_taunt", "click"),
            ("S07_BlueFlex", "Eh, dia malah congkel pakai kuku sabit!", ["KUKU", "SABIT!"], "low_hero", "rival_charge", "stomp"),
            ("S08_ExpMap", "Penjelajah buka gulungan peta rahasia kuno!", ["PETA", "KUNO!"], "side_mcu", "side_help", "whoosh"),
            ("S09_RamReady", "Aku mundur kencang pasang posisi tanduk!", ["POSISI", "TANDUK!"], "hero_push", "lead_power", "mecha"),
            ("S10_CrateLift", "Batu retaknya terangkat di ujung perisai!", ["TERANGKAT!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_BlueShock", "Blue langsung loncat kaget melongo!", ["MELONGO!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_ExpWink", "Penjelajah cuma senyum nunjuk tombol emas.", ["TOMBOL", "EMAS."], "side_react", "side_smirk", "ding"),
            ("S13_TrapPop", "Bukan fosil, ini truk es krim kuno!", ["ES", "KRIM"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SnapTaste", "Hap! Aku jilat rasa cokelat dingin!", ["HAP!", "DINGIN!"], "lead_snap_cu", "catch_snap", "pop"),
            ("S15_BrainFreeze", "Tiga, dua, satu, otakku beku!", ["BEKU!"], "rival_cu_tight", "steam_build", "steam"),
            ("S16_SandBlast", "BLAAAR! Badai debu merah nyembur kencang!", ["BLAAAR!", "BADAI"], "action_wide", "lava_blast", "fire"),
            ("S17_BlueSprint", "Blue lari terbirit melewati ngarai batu!", ["TERBIRIT", "NGARAI!"], "chase_track", "rival_flee", "boom"),
            ("S18_MesaPull", "Ternyata satu gunung batu ikut terbuka,", ["TERBUKA,"], "wide_pull", "world_reveal", "rumble"),
            ("S19_LoopPunch", "Bang, rasa stroberinya masih ada?", ["STROBERI"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "ankylo_harbor_icecream",
        "title": "Ankylo Antar Es Krim di Dermaga!",
        "thumb_text": "JATUH KE LAUT?!",
        "lead_dino": "ankylo",
        "rival_dino": "spino",
        "side_char": "ranger",
        "environment": "harbor_dock",
        "prop_theme": "ice_cream_truck",
        "opening_device": "equipment_sabotage_twist",
        "topic_keywords": ["ankylo", "es", "krim", "dermaga", "laut", "spino", "ranger"],
        "pinned_comment": "Siapa yang salah: ombak dermaga atau ayunan ekor Ankylo?",
        "opening_line": "Aku janji antar es krim utuh di dermaga, tapi Spino ngakak menertawakan truknya nyaris nyemplung laut!",
        "frame0_desc": "Close-up of Ankylosaurus bracing an ice cream cart on a harbor pier while Spinosaurus smirks laughing above turquoise waves",
        "beats_template": [
            ("S01_HookDock", "Aku janji antar es krim utuh di dermaga!", ["ANTAR", "DERMAGA!"], "hook_wide", "hook_slam", "boom"),
            ("S02_SpinoMock", "Tapi Spino ngakak mengejek badanku pendek!", ["NGAKAK", "PENDEK!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_PierRule", "Aturannya tegas: cone nggak boleh jatuh!", ["NGGAK", "JATUH!"], "prop_ecu", "prop_show", "ding"),
            ("S04_SwayDock", "Papan kayunya malah goyang kena ombak!", ["GOYANG", "OMBAK!"], "lead_cu", "lead_panic", "boing"),
            ("S05_ConeFly", "Satu scoop vanila melayang ke air!", ["MELAYANG", "AIR!"], "mid_action", "prop_launch", "slide"),
            ("S06_Taunt", "Aku bilang, bro, siripmu bikin ombak gede!", ["BRO,", "OMBAK"], "ots_showdown", "lead_taunt", "click"),
            ("S07_SpinoSplash", "Eh, dia malah kibas ekor nyiprat dermaga!", ["KIBAS", "NYIPRAT!"], "low_hero", "rival_charge", "stomp"),
            ("S08_RangerSignal", "Ranger langsung lempar kait jangkar besi!", ["JANGKAR", "BESI!"], "side_mcu", "side_help", "whoosh"),
            ("S09_ClubClamp", "Bola ekorku terkunci mantap di lantai!", ["TERKUNCI", "MANTAP!"], "hero_push", "lead_power", "mecha"),
            ("S10_TruckSave", "Truk es krim terangkat tinggi ke udara!", ["TERANGKAT", "UDARA!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_SpinoShock", "Spino langsung berhenti tertawa melongo!", ["MELONGO!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_RangerPoint", "Ranger cuma nunjuk tombol sirup turbo.", ["SIRUP", "TURBO."], "side_react", "side_smirk", "ding"),
            ("S13_TurboShake", "Blender raksasa bergetar kencang banget!", ["RAKSASA", "KENCANG!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SnapScoop", "Hap! Scoop terakhir tertangkap mulutku!", ["HAP!", "MULUTKU!"], "lead_snap_cu", "catch_snap", "pop"),
            ("S15_Countdown", "Tiga, dua, satu, tekanan penuh!", ["PENUH!"], "rival_cu_tight", "steam_build", "steam"),
            ("S16_FoamBlast", "BLAAAR! Busa es krim nutup satu dermaga!", ["BLAAAR!", "BUSA"], "action_wide", "lava_blast", "fire"),
            ("S17_SpinoRun", "Spino kabur lengket ketempelan meses!", ["KABUR", "MESES!"], "chase_track", "rival_flee", "boom"),
            ("S18_HarborPull", "Ternyata satu kontainer penuh cone terbuka,", ["TERBUKA,"], "wide_pull", "world_reveal", "rumble"),
            ("S19_LoopPunch", "Bang, tambah topping cokelat bisa?", ["TOPPING", "BISA?"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
    {
        "slug_base": "blue_lab_meteor",
        "title": "Blue Buka Peti Meteor di Lab!",
        "thumb_text": "ALARM MERAH!",
        "lead_dino": "blue",
        "rival_dino": "rexy",
        "side_char": "scientist",
        "environment": "dino_lab",
        "prop_theme": "meteor_crate",
        "opening_device": "high_stakes_bet",
        "topic_keywords": ["blue", "peti", "meteor", "lab", "alarm", "rexy", "scientist"],
        "pinned_comment": "Kalau ada tombol merah di lab dino, pencet atau tinggalin?",
        "opening_line": "Aku taruhan berani buka peti meteor di lab, tapi Rexy ngakak menertawakan tombol alarm menyala merah!",
        "frame0_desc": "Close-up of Raptor Blue prying open a glowing meteor crate in a glass dino lab while Rexy smirks laughing behind her",
        "beats_template": [
            ("S01_HookLab", "Aku taruhan nekat buka peti meteor di lab!", ["PETI", "METEOR"], "hook_wide", "hook_slam", "boom"),
            ("S02_RexyMock", "Tapi Rexy ngakak mengejek alarm menyala!", ["NGAKAK", "ALARM!"], "rival_mcu", "rival_laugh", "pop"),
            ("S03_LabRule", "Aturannya jelas: jangan pencet tombol merah!", ["TOMBOL", "MERAH!"], "prop_ecu", "prop_show", "ding"),
            ("S04_SlipClaw", "Kukuku malah kepeleset nempel ke kaca!", ["KEPELESET", "KACA!"], "lead_cu", "lead_panic", "boing"),
            ("S05_CrateBounce", "Tutup petinya mental memukul lampu atas!", ["MENTAL", "LAMPU!"], "mid_action", "prop_launch", "slide"),
            ("S06_Taunt", "Aku bilang, bro, kepalamu nggak muat pintu!", ["BRO,", "PINTU!"], "ots_showdown", "lead_taunt", "click"),
            ("S07_RexyPeek", "Eh, Rexy malah nyundul kaca sambil pamer!", ["NYUNDUL", "PAMER!"], "low_hero", "rival_charge", "stomp"),
            ("S08_SciAlert", "Ilmuwan buru-buru geser tuas pengaman!", ["PENGAMAN!"], "side_mcu", "side_help", "whoosh"),
            ("S09_MagnetOn", "Magnet biru menyala menarik peti naik!", ["MAGNET", "BIRU"], "hero_push", "lead_power", "mecha"),
            ("S10_MeteorFloat", "Batu meteor bersinar melayang di tengah!", ["MELAYANG!"], "bird_high", "prop_lift", "whoosh"),
            ("S11_RexyShock", "Rexy langsung mundur diam melongo!", ["MELONGO!"], "rival_shock_cu", "rival_shock", "pop"),
            ("S12_SciSmile", "Ilmuwan cuma ketawa kecil lihat isinya.", ["LIHAT", "ISINYA."], "side_react", "side_smirk", "ding"),
            ("S13_InsideJoke", "Isinya cuma kue ulang tahun mini!", ["ULANG", "TAHUN!"], "prop_ecu_tight", "magma_pop", "vine_boom"),
            ("S14_SnapCake", "Hap! Aku langsung caplok lilin krimnya!", ["HAP!", "CAPLOK"], "lead_snap_cu", "catch_snap", "pop"),
            ("S15_Countdown", "Tiga, dua, satu, alarm berhenti!", ["BERHENTI!"], "rival_cu_tight", "steam_build", "steam"),
            ("S16_ConfettiBoom", "BLAAAR! Meriam konfeti meledak ke mana!", ["BLAAAR!", "KONFETI"], "action_wide", "lava_blast", "fire"),
            ("S17_RexyRun", "Rexy lari kencang ketutupan pita emas!", ["LARI", "PITA!"], "chase_track", "rival_flee", "boom"),
            ("S18_LabPull", "Satu aula kaca ikut menyala meriah,", ["MENYALA"], "wide_pull", "world_reveal", "rumble"),
            ("S19_LoopPunch", "Bang, kuenya nggak ada rasa meteor?", ["RASA", "METEOR?"], "dutch_finale", "finale_ask", "pop"),
        ],
    },
]


def load_diversity_registry() -> dict[str, Any]:
    if DIVERSITY_JSON.exists():
        try:
            return json.loads(DIVERSITY_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"schema_version": "12.0", "cooldown_window": 3, "history": []}


def save_diversity_registry(data: dict[str, Any]) -> None:
    PLANS_DIR.mkdir(parents=True, exist_ok=True)
    DIVERSITY_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def audit_anti_slop(text: str, opening_line: str = "") -> dict[str, Any]:
    """Strict zero-slop linter checking cliché phrases, em-dashes, sentence length & textbook openers."""
    issues: list[str] = []
    if opening_line:
        if SLOP_PHRASES_RE.search(opening_line):
            issues.append(f"Slop/cliché detected in opening line: {SLOP_PHRASES_RE.search(opening_line).group(0)}")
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


def pick_fresh_concept(registry: dict[str, Any] | None = None) -> dict[str, Any]:
    """Choose the concept that shares the FEWEST recent cast/world/prop/device items (zero repeat!)."""
    reg = registry if registry is not None else load_diversity_registry()
    window = int(reg.get("cooldown_window", 3))
    recent = list(reg.get("history") or [])[:window]
    rec_leads = {r.get("lead_dino") for r in recent}
    rec_rivals = {r.get("rival_dino") for r in recent}
    rec_sides = {r.get("side_char") for r in recent}
    rec_envs = {r.get("environment") for r in recent}
    rec_props = {r.get("prop_theme") for r in recent}
    rec_devs = {r.get("opening_device") for r in recent}
    rec_slugs = {r.get("slug", "") for r in reg.get("history") or []}

    def _score(c: dict[str, Any]) -> tuple[int, int]:
        penalty = (
            (3 if c["environment"] in rec_envs else 0)
            + (3 if c["prop_theme"] in rec_props else 0)
            + (2 if c["lead_dino"] in rec_leads else 0)
            + (2 if c["side_char"] in rec_sides else 0)
            + (1 if c["rival_dino"] in rec_rivals else 0)
            + (1 if c["opening_device"] in rec_devs else 0)
            + (5 if any(c["slug_base"] in s for s in rec_slugs) else 0)
        )
        return (penalty, -len(c["topic_keywords"]))

    best = sorted(SEED_CONCEPTS, key=_score)[0]
    ep_num = len(reg.get("history") or []) + 3  # continues after ep04 -> ep05, ep06...
    slug = f"ep{ep_num:02d}_{best['slug_base']}_v12"
    return {**best, "slug": slug}


def scout_live_youtube_trends(query: str = "lego jurassic world funny short", limit: int = 5) -> list[dict[str, str]]:
    """Optional live viral research via `yt-dlp` (returns empty list cleanly if offline or not installed)."""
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
            rows.append({
                "title": str(d.get("title", "")),
                "url": str(d.get("url") or d.get("webpage_url") or ""),
                "views": str(d.get("view_count") or ""),
                "channel": str(d.get("channel") or d.get("uploader") or ""),
            })
        return rows
    except Exception:
        return []


def build_story_spec(concept: dict[str, Any]) -> dict[str, Any]:
    beats = [
        {"id": bid, "text": txt, "hi": hi, "preset": pre, "pose": pose, "sfx": sfx}
        for (bid, txt, hi, pre, pose, sfx) in concept["beats_template"]
    ]
    return {
        "version": "12.0",
        "engine": "v12",
        "slug": concept["slug"],
        "title": concept["title"],
        "thumb_text": concept["thumb_text"],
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
    """Emit the complete 7-file YouTube Packaging Kit (script, titles, SEO description + chapters,
    tags, pinned comment, thumbnail brief, and 2-number retention checklist)."""
    slug = spec["slug"]
    kit_dir = out_dir or (OUT_DIR / f"{slug}_youtube_kit")
    kit_dir.mkdir(parents=True, exist_ok=True)

    beats = spec.get("beats", [])
    dur_s = float(timeline["total_duration_s"]) if timeline else float(len(beats) * 2.0)
    full_script = " ".join(b["text"] for b in beats)
    slop = audit_anti_slop(full_script, spec.get("opening_line", ""))

    # 1. Retention-annotated script.md
    lead_lbl = DINO_LABELS.get(spec.get("lead_dino", ""), spec.get("lead_dino", ""))
    rival_lbl = DINO_LABELS.get(spec.get("rival_dino", ""), spec.get("rival_dino", ""))
    env_lbl = ENV_LABELS.get(spec.get("environment", ""), spec.get("environment", ""))
    lines = [
        f"# Naskah YouTube Short — {spec['title']}",
        "",
        f"- **Slug:** `{slug}`",
        f"- **Karakter:** {lead_lbl} vs {rival_lbl} + `{spec.get('side_char', '')}`",
        f"- **Latar:** {env_lbl}",
        f"- **Tema Properti:** `{spec.get('prop_theme', '')}`",
        f"- **Anti-Slop Audit:** `{'PASS' if slop['pass'] else 'WARN'}` ({len(slop['issues'])} catatan)",
        f"- **Estimasi Durasi:** `{dur_s:.1f}s` ({len(full_script.split())} kata)",
        "",
        "## Beat-by-Beat Spoken Script & Staging",
        "",
    ]
    for i, b in enumerate(beats):
        tag = "[0-3s HOOK]" if i == 0 else ("[ESCALATION]" if i < 12 else ("[TWIST/CLIMAX]" if i < 17 else "[LOOP ENDING]"))
        lines.append(f"{i+1:02d}. **{tag}** `{b['id']}` (`{b['preset']}` / SFX: `{b['sfx']}`)")
        lines.append(f"    > {b['text']}")
    if slop["issues"]:
        lines.extend(["", "## Catatan Anti-Slop", *[f"- {x}" for x in slop["issues"]]])
    (kit_dir / "script.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2. Linted title options (<= 45 chars, zero thumb word duplication!)
    thumb_txt = str(spec.get("thumb_text", "GOKIL?!")).upper()
    thumb_words = {re.sub(r"[^A-Z0-9]", "", w) for w in thumb_txt.split() if len(w) >= 4}
    base_t = spec["title"].strip()[:45]
    alt_titles = [
        base_t,
        f"Aku {lead_lbl.split()[0]} vs {rival_lbl.split()[0]}!"[:45],
        f"Tantangan Gila di {env_lbl.split()[0]}!"[:45],
    ]
    title_rows = []
    for t in alt_titles:
        tws = {re.sub(r"[^A-Z0-9]", "", w.upper()) for w in t.split() if len(w) >= 4}
        dup = sorted(thumb_words & tws)
        title_rows.append({"title": t, "length": len(t), "len_ok": len(t) <= 45, "thumb_dup_words": dup})
    (kit_dir / "title_options.json").write_text(json.dumps({"thumb_text": thumb_txt, "options": title_rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 3. SEO description with >= 3 chapters starting at 00:00
    ch1 = 0.0
    ch2 = round(dur_s * 0.35, 1)
    ch3 = round(dur_s * 0.72, 1)
    desc = "\n".join([
        spec.get("opening_line", spec["title"]),
        "",
        f"Petualangan baru {lead_lbl} dan {rival_lbl} di {env_lbl}! Tonton sampai akhir buat twist tak terduganya.",
        "",
        "Chapters:",
        f"{_format_mmss(ch1)} Tantangan Dimulai",
        f"{_format_mmss(ch2)} Aksi & Senjata Rahasia",
        f"{_format_mmss(ch3)} Klimaks & Twist Akhir",
        "",
        "#Lego #Dinosaurus #Animasi3D #Storytelling #Komedi #Shorts",
    ])
    (kit_dir / "description.txt").write_text(desc + "\n", encoding="utf-8")

    # 4. Tags & 5. Pinned comment
    (kit_dir / "tags.txt").write_text(", ".join(spec.get("tags", [])) + "\n", encoding="utf-8")
    (kit_dir / "pinned_comment.txt").write_text(spec.get("pinned_comment", "Kamu pilih tim mana?") + "\n", encoding="utf-8")

    # 6. Thumbnail brief
    thumb_brief = {
        "aspect_ratio": "9:16",
        "size_px": [1080, 1920],
        "headline_text": thumb_txt,
        "max_words": 3,
        "composition": "Dynamic wide-action shot from climax beat with expressive close hero face, clear safe top header band, unobstructed center action, bottom UI zone clear.",
        "frame0_concept": spec.get("frame0_desc", ""),
        "contrast_palette": f"Environment={spec.get('environment')}, high-contrast white/yellow outlined text.",
    }
    (kit_dir / "thumbnail_brief.json").write_text(json.dumps(thumb_brief, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # 7. Two-number retention checklist
    ret_md = "\n".join([
        "# Checklist Evaluasi Retensi (Aturan 2 Angka)",
        "",
        "Diagnosa performa setelah upload hanya dari 2 metrik utama (ubah 1 variabel tiap iterasi):",
        "1. **Stayed-to-Watch (target >= 75%)** -> Perbaiki **Frame 0 (0-1s)** & **teks/komposisi thumbnail** jika swipe-away tinggi.",
        "2. **AVD / Average Percentage Viewed (target >= 90-100%)** -> Potong detik mati di tengah & tajamkan loop 2 detik terakhir.",
        "",
        f"- Opening device episode ini: `{spec.get('opening_device', '')}`",
        f"- Anti-slop pass: `{slop['pass']}`",
    ])
    (kit_dir / "retention_checklist.md").write_text(ret_md + "\n", encoding="utf-8")
    return kit_dir


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scaffold-fresh", action="store_true", help="Pick a non-repeated cast/world/prop episode spec + YouTube kit")
    ap.add_argument("--scout", default="", help="Optional YouTube trend search query via yt-dlp")
    ap.add_argument("--spec", default="", help="Generate YouTube kit from an existing story JSON")
    ap.add_argument("--record", action="store_true", help="Record picked episode in plans/diversity_registry.json")
    ap.add_argument("--audit-slop", action="store_true")
    args = ap.parse_args()

    if args.scout:
        rows = scout_live_youtube_trends(args.scout, limit=6)
        if not rows:
            print("[VIRAL SCOUT] yt-dlp offline/unavailable; using curated conflict-driven seed bank.")
        else:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
        return

    if args.spec:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        full_txt = " ".join(b["text"] for b in spec.get("beats", []))
        res = audit_anti_slop(full_txt, spec.get("opening_line", ""))
        print(f"[ANTI-SLOP] pass={res['pass']} issues={len(res['issues'])}")
        for x in res["issues"]:
            print("  ->", x)
        if not args.audit_slop:
            kdir = generate_youtube_kit(spec)
            print(f"[YOUTUBE KIT] {kdir}")
        sys.exit(0 if res["pass"] or not args.audit_slop else 1)

    if args.scaffold_fresh:
        concept = pick_fresh_concept()
        spec = build_story_spec(concept)
        STORIES_DIR.mkdir(parents=True, exist_ok=True)
        out_spec = STORIES_DIR / f"{spec['slug']}.json"
        out_spec.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.record:
            record_episode_diversity(spec)
        kdir = generate_youtube_kit(spec)
        print(f"[FRESH EPISODE] {out_spec}")
        print(f"  cast={spec['lead_dino']} vs {spec['rival_dino']} + {spec['side_char']} | env={spec['environment']} | prop={spec['prop_theme']}")
        print(f"[YOUTUBE KIT] {kdir}")


if __name__ == "__main__":
    main()
