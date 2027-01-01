"""V14 cast of Pulau Brik. Pure data, shared by the texture painter (system Python) and Blender.

All names, looks and logos here are original. Add a character by adding one entry.
"""
from __future__ import annotations

# ------------------------------------------------------------------ dinosaurs
DINOS = {
    "piko": dict(
        nama="Piko", jenis="raptor", size=0.66, angka=1,
        top="#FF8E1C", top2="#F0700F", belly="#FFEFCF", stripe="#1C5B66", eye="#37C8B8", claw="#3A2A24",
        pattern="stripe", n_stripe=11, stripe_len=0.44,
        head=dict(L=0.68, W=0.235, H=0.30, snout=0.78, eye_r=0.118, eye_y=0.30, eye_z=0.60, fwd=52, jaw=0.115, smile=0.9, teeth=3, tooth=0.030, brow=0.5),
        neck=0.86, tail=0.92, fat=1.10, limb=1.12, slit=1.25, pupil=0.50, crest="jambul", brow_col="#1C5B66"),
    "bara": dict(
        nama="Bara", jenis="raptor", size=1.06, angka=80,
        top="#C9302A", top2="#8E1B1E", belly="#F2D9B0", stripe="#2A1214", eye="#FFC22E", claw="#1E1A1A",
        pattern="stripe", n_stripe=14, stripe_len=0.5, slit=2.6, pupil=0.40, brow_col="#3A1214"),
    "toska": dict(
        nama="Toska", jenis="raptor", size=1.0, angka=80,
        top="#159A93", top2="#0C6B72", belly="#E9E4C6", stripe="#0B2F52", eye="#FFD84A", claw="#1E1A1A",
        pattern="band", n_stripe=12, stripe_len=0.42, slit=2.6, pupil=0.40, brow_col="#0B2F52"),
    "zila": dict(
        nama="Zila", jenis="raptor", size=0.97, angka=80,
        top="#7E4BC4", top2="#53309A", belly="#F0DDF2", stripe="#F25CA2", eye="#8CF25C", claw="#241A2E",
        pattern="spot", n_stripe=12, stripe_len=0.46, slit=2.6, pupil=0.40, brow_col="#3A1F6E"),
    "rexo": dict(
        nama="Rexo", jenis="trex", size=2.15, angka=100,
        top="#4E7F38", top2="#34602B", belly="#EAD9A6", stripe="#22401F", eye="#FFB020", claw="#262019",
        pattern="stripe", n_stripe=15, stripe_len=0.5, slit=2.2, pupil=0.42, brow_col="#22401F"),
    "momo": dict(
        nama="Momo", jenis="hibrida", size=2.5, angka=1000,
        top="#4B4FA8", top2="#2C2C72", belly="#E6EAF7", stripe="#F03C96", eye="#FF3B30", claw="#1B1830",
        pattern="lava", n_stripe=13, stripe_len=0.56, slit=2.4, pupil=0.44, brow_col="#1E1E52"),
    "tanduk": dict(
        nama="Tanduk", jenis="trike", size=1.55, angka=60,
        top="#D9772B", top2="#A9521B", belly="#F4E0B8", stripe="#6B2E12", eye="#3A2A18", claw="#3B2A22",
        pattern="band", n_stripe=9, stripe_len=0.40, slit=1.0, pupil=0.55, brow_col="#6B2E12"),
    "pelat": dict(
        nama="Pelat", jenis="stego", size=1.6, angka=55,
        top="#3F8F8A", top2="#2A6A6C", belly="#DDE3C0", stripe="#F29A2E", eye="#3A2A18", claw="#2A2A2A",
        pattern="spot", n_stripe=10, stripe_len=0.5, slit=1.0, pupil=0.55, brow_col="#1F4F52"),
    "leher": dict(
        nama="Bu Leher", jenis="brachio", size=2.6, angka=90,
        top="#6E8FB5", top2="#4C6C94", belly="#DCE6EA", stripe="#37557A", eye="#3A2A18", claw="#3A3A44",
        pattern="spot", n_stripe=12, stripe_len=0.42, slit=1.0, pupil=0.58, brow_col="#37557A"),
    "gada": dict(
        nama="Gada", jenis="ankylo", size=1.3, angka=58,
        top="#8A6A45", top2="#64482C", belly="#E8D3A8", stripe="#3F2C1B", eye="#FFC22E", claw="#2A2018",
        pattern="band", n_stripe=9, stripe_len=0.5, slit=1.6, pupil=0.48, brow_col="#3F2C1B"),
    "telur": dict(nama="Bayi Telur", jenis="telur", size=1.0, angka=1000000, top="#F4B52A", top2="#C97F12", belly="#FFF0C4",
                  stripe="#B8560F", eye="#37C8B8", claw="#3A2A24"),
}

DINOS["momokecil"] = {**DINOS["momo"], "nama": "Momo", "size": 0.86}
DINOS["ibu"] = {**DINOS["leher"], "nama": "Ibu Kuning", "size": 11.0, "angka": 1000000000, "top": "#E2A322", "top2": "#A8670F", "belly": "#FFF0C8", "stripe": "#7A3A0C",
                "eye": "#37C8B8", "brow_col": "#7A3A0C", "pattern": "stripe", "slit": 1.8}

RAPTOR_HEAD = dict(L=0.66, W=0.150, H=0.205, snout=1.0, eye_r=0.072, eye_y=0.30, eye_z=0.64, fwd=36, jaw=0.085, smile=0.35,
                   teeth=8, tooth=0.026, brow=1.0)
TREX_HEAD = dict(L=0.86, W=0.225, H=0.315, snout=1.12, eye_r=0.084, eye_y=0.27, eye_z=0.70, fwd=42, jaw=0.15, smile=0.35,
                 teeth=8, tooth=0.050, brow=0.95)
HYBRID_HEAD = dict(L=0.84, W=0.235, H=0.330, snout=1.0, eye_r=0.108, eye_y=0.29, eye_z=0.64, fwd=48, jaw=0.15, smile=0.3,
                   teeth=7, tooth=0.050, brow=0.8)


def dino(cid):
    d = dict(DINOS[cid])
    if d["jenis"] in ("raptor", "trex", "hibrida"):
        base = {"raptor": RAPTOR_HEAD, "trex": TREX_HEAD, "hibrida": HYBRID_HEAD}[d["jenis"]]
        d["head"] = {**base, **d.get("head", {})}
    return {"id": cid, "neck": 1.0, "tail": 1.0, "fat": 1.0, "limb": 1.0, "crest": None, **d}


# ------------------------------------------------------------------ people
# hair: messy, spiky, side, bob, bun, pony, wild, curly, short, bald   hat: cap, beanie, helm, hardhat, fedora, straw, hijab, chef, none
PEOPLE = {
    "raka": dict(nama="Bang Raka", peran="pelatih raptor", skin="#B87847", hair="messy", hair_col="#1D1614", hat="bandana", hat_col="#2E8B57",
                 top="#F3E7CF", vest="#D9762B", sleeve="#F3E7CF", hand="#B87847", leg="#7B6A48", shoe="#3B2A20", print="vest",
                 brow="#1D1614", brow_w=1.25, stubble=0.35),
    "sinta": dict(nama="Dokter Sinta", peran="dokter dinosaurus", skin="#D9A577", hat="hijab", hat_col="#157F86", hair=None, hair_col="#157F86",
                  top="#E8D9B5", sleeve="#E8D9B5", hand="#D9A577", leg="#28405E", shoe="#2A2A33", print="field", brow="#3A241A", lash=True, lips="#B5544A"),
    "bram": dict(nama="Pak Bram", peran="direktur pulau", skin="#E2AE85", hair="side", hair_col="#8C8F96", hat=None,
                 top="#5B2C86", sleeve="#5B2C86", hand="#E2AE85", leg="#3D1E5C", shoe="#17131C", print="suit", tie="#F2B632",
                 brow="#4A3A34", brow_w=1.5, mustache="#4A3A34", wide=1.10),
    "wibi": dict(nama="Profesor Wibi", peran="ilmuwan", skin="#EBC19C", hair="wild", hair_col="#F1F1EC", hat="goggles", hat_col="#2B2F36",
                 top="#F7F8FA", sleeve="#F7F8FA", hand="#F08A24", leg="#39424E", shoe="#1E2228", print="lab", inner="#7AC943", brow="#D8D8D2", brow_w=1.5),
    "nana": dict(nama="Nana", peran="asisten lab", skin="#C98E61", hair="bun", hair_col="#5A2F1B", hat=None,
                 top="#F7F8FA", sleeve="#F7F8FA", hand="#C98E61", leg="#4D3B6B", shoe="#2B2233", print="lab", inner="#F07CA8", glasses="#23252B",
                 brow="#4A2717", lash=True, lips="#B5544A"),
    "kumis": dict(nama="Bos Kumis", peran="maling", skin="#DDA980", hair=None, hair_col="#15151A", hat="beanie", hat_col="#23242B",
                  top="#F2F2F2", sleeve="#23242B", hand="#3A3B44", leg="#23242B", shoe="#0F0F12", print="stripes", stripe="#23242B",
                  brow="#15151A", brow_w=1.3, mustache="#15151A", mask="#1A1A20"),
    "boncel": dict(nama="Boncel", peran="anak buah maling", skin="#C9905F", hair=None, hair_col="#15151A", hat="beanie", hat_col="#B3282D",
                   top="#F2F2F2", sleeve="#B3282D", hand="#3A3B44", leg="#2E3138", shoe="#0F0F12", print="stripes", stripe="#B3282D",
                   brow="#2B1B12", mask="#1A1A20", wide=1.28, short=True),
    "ujang": dict(nama="Mang Ujang", peran="penjual bakso", skin="#B87F52", hair="short", hair_col="#17120F", hat="chef", hat_col="#FFFFFF",
                  top="#2F8F4E", sleeve="#2F8F4E", hand="#B87F52", leg="#33415C", shoe="#4A3324", print="apron", brow="#17120F", mustache="#17120F"),
    "jaga1": dict(nama="Penjaga", peran="penjaga", skin="#C08A5E", hair=None, hair_col="#15151A", hat="helm", hat_col="#3E6BB0", top="#34588F",
                  sleeve="#34588F", hand="#14161B", leg="#2A4570", shoe="#0E1016", print="guard", brow="#1C1512"),
    "jaga2": dict(nama="Penjaga", peran="penjaga", skin="#E2B48C", hair=None, hair_col="#15151A", hat="helm", hat_col="#3E6BB0", top="#34588F",
                  sleeve="#34588F", hand="#14161B", leg="#2A4570", shoe="#0E1016", print="guard", brow="#5A3A20", stubble=0.4),
    "jaga3": dict(nama="Penjaga", peran="penjaga", skin="#8F5E3C", hair=None, hair_col="#15151A", hat="helm", hat_col="#3E6BB0", top="#34588F",
                  sleeve="#34588F", hand="#14161B", leg="#2A4570", shoe="#0E1016", print="guard", brow="#17110D"),
    "dodo": dict(nama="Dodo", peran="anak pengunjung", skin="#D39B6C", hair="messy", hair_col="#2B1B12", hat="cap", hat_col="#E23B3B",
                 top="#3FA7E0", sleeve="#3FA7E0", hand="#D39B6C", leg="#E8B93A", shoe="#F2F2F2", print="dino_tee", brow="#2B1B12", short=True, kid=True),
}

_SK = ["#F0C9A2", "#E2B48C", "#D39B6C", "#B87F52", "#8F5E3C", "#C98E61"]
_TOP = ["#E8503A", "#2F9E6E", "#F2B632", "#3C7DD9", "#E277A8", "#7A5BD1", "#F28C38", "#33B5B0", "#F4F1E6", "#9CCB3B"]
_LEG = ["#33415C", "#7B6A48", "#2D2D33", "#4D6FA8", "#8A4B3A", "#E8E2D0"]
_HC = ["#1D1614", "#5A2F1B", "#8C4A1F", "#D9A441", "#2B1B12", "#B9B9B4"]
_HS = ["messy", "bob", "side", "pony", "curly", "short", "bun", "spiky"]
_HAT = [None, None, "cap", "straw", None, "fedora", "hijab", None]
_PR = ["tourist", "plain", "dino_tee", "pocket", "stripes", "tourist"]

for _i in range(12):
    PEOPLE[f"tamu{_i + 1}"] = dict(
        nama="Pengunjung", peran="pengunjung", skin=_SK[(_i * 5 + 1) % 6], hair=_HS[(_i * 3) % 8], hair_col=_HC[(_i * 7 + 2) % 6],
        hat=_HAT[(_i * 3 + 1) % 8], hat_col=_TOP[(_i * 7 + 3) % 10], top=_TOP[(_i * 3) % 10], sleeve=_TOP[(_i * 3) % 10], hand=_SK[(_i * 5 + 1) % 6],
        leg=_LEG[(_i * 5) % 6], shoe=["#2A2A33", "#F2F2F2", "#8A4B3A"][_i % 3], print=_PR[_i % 6], stripe=_TOP[(_i * 3 + 5) % 10],
        brow=_HC[(_i * 7 + 2) % 6], lash=_i % 2 == 1, short=_i % 4 == 3, kid=_i % 4 == 3, tie="#F2B632")


def person(cid):
    p = {"id": cid, "wide": 1.0, "short": False, "kid": False, "brow_w": 1.0, **PEOPLE[cid]}
    return p


def is_dino(cid):
    return cid.split("#")[0] in DINOS


def nama(cid):
    c = cid.split("#")[0]
    return (DINOS.get(c) or PEOPLE.get(c) or {"nama": c})["nama"]


# face atlas layout: columns = mood, rows (top to bottom) = base, blink, talk small, talk wide
MOODS = ["biasa", "senang", "ngakak", "takut", "marah", "sedih", "sinis", "kaget"]
FACE_COLS, FACE_ROWS = len(MOODS), 4
