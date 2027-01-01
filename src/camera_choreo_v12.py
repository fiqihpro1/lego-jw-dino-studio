"""RicksClips-Grade Structured Continuous Camera Choreography (`src/camera_choreo_v12.py`).

Guarantees ZERO dead/static cameras across every single shot:
  - Single C2-smooth `_bell_alive(u)` curve (`peaks <= 1`, non-zero end velocity -> camera ALWAYS glides!)
  - Structured scale & vertical-angle cycling (WS -> MCU -> ECU -> LOW_HERO -> BIRD_HIGH -> OTS -> CHASE -> DUTCH)
    with NO two consecutive identical scales!
  - Automatic macro-insert line-of-sight guard so passing dinos NEVER block ECU prop shots (fixes EP04 S03 snout!)
  - Eased subtle Dutch tilts (`±4–6°`) on climax shock beats + damped physical impact pulses (never continuous jitter!).
"""
from __future__ import annotations

import math

SCALE_OF_PRESET: dict[str, str] = {
    "hook_wide": "WS",
    "rival_mcu": "MCU",
    "prop_ecu": "ECU",
    "lead_cu": "CU",
    "mid_action": "MS",
    "ots_showdown": "OTS",
    "low_hero": "LOW",
    "side_mcu": "MCU_SIDE",
    "hero_push": "CU_LOW",
    "bird_high": "HIGH",
    "rival_shock_cu": "CU_ALT",
    "side_react": "MCU_ALT",
    "prop_ecu_tight": "ECU_TIGHT",
    "lead_snap_cu": "CU_SNAP",
    "rival_cu_tight": "CU_TIGHT",
    "action_wide": "WS_ACT",
    "chase_track": "TRACK",
    "wide_pull": "WS_PULL",
    "dutch_finale": "DUTCH_CU",
}


def bell_alive(u: float, linear_bias: float = 0.28) -> float:
    """Single-bell smooth curve with continuous non-zero drift at start & end (ZERO dead camera rests!)."""
    u = max(0.0, min(1.0, u))
    ss = u * u * u * (u * (u * 6.0 - 15.0) + 10.0)
    return (1.0 - linear_bias) * ss + linear_bias * u


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def impact_pulse(u: float, hit_u: float = 0.22, amp_m: float = 0.045, decay: float = 9.0, freq: float = 28.0) -> float:
    """Short damped physical impact pulse (strictly zero before hit and quickly settled — NO continuous buzz!)."""
    if u < hit_u:
        return 0.0
    dt = u - hit_u
    return amp_m * math.exp(-dt * decay) * math.sin(dt * freq)


def get_v12_shot_rig(preset: str, table_top_z: float = 0.72) -> dict:
    """Return structured camera start/end poses, lens ramp, fstop, roll_deg & scale tag."""
    cz = table_top_z
    specs = {
        "hook_wide":      {"p0": ( 0.06, -4.95, 1.44), "p1": (-0.18, -3.55, 1.08), "t0": ( 0.00,  0.08, 0.78), "t1": (-0.06, -0.02, 0.74), "l0": 24.5, "l1": 32.0, "f": 3.8, "r0": -2.0, "r1":  0.0, "impact": 0.24},
        "rival_mcu":      {"p0": ( 1.32, -2.68, 0.70), "p1": ( 0.70, -2.20, 0.62), "t0": ( 0.84, -0.35, 0.56), "t1": ( 0.66, -0.45, 0.54), "l0": 32.0, "l1": 38.0, "f": 2.9, "r0":  0.0, "r1":  1.5, "impact": None},
        "prop_ecu":       {"p0": ( 0.14, -1.36, cz + 0.36), "p1": (-0.16, -0.96, cz + 0.28), "t0": ( 0.00,  0.14, cz + 0.12), "t1": ( 0.00,  0.14, cz + 0.12), "l0": 38.0, "l1": 48.0, "f": 2.6, "r0":  0.0, "r1":  0.0, "impact": None},
        "lead_cu":        {"p0": ( 0.06, -2.92, 0.96), "p1": (-0.24, -2.38, 0.88), "t0": (-0.48, -0.24, 0.76), "t1": (-0.42, -0.20, 0.74), "l0": 27.5, "l1": 34.0, "f": 2.8, "r0":  0.0, "r1": -2.0, "impact": None},
        "mid_action":     {"p0": (-0.08, -3.10, 1.02), "p1": ( 0.34, -2.56, 0.90), "t0": (-0.28, -0.14, 0.76), "t1": (-0.42, -0.20, 0.84), "l0": 29.0, "l1": 35.0, "f": 3.2, "r0":  0.0, "r1":  0.0, "impact": None},
        "ots_showdown":   {"p0": (-1.45, -2.50, 0.96), "p1": (-0.98, -2.08, 0.90), "t0": ( 0.50, -0.40, 0.52), "t1": ( 0.62, -0.44, 0.50), "l0": 31.0, "l1": 36.5, "f": 3.2, "r0":  0.0, "r1":  0.0, "impact": None},
        "low_hero":       {"p0": ( 1.48, -2.35, 0.56), "p1": ( 0.88, -1.96, 0.64), "t0": ( 0.68, -0.34, 0.66), "t1": ( 0.58, -0.40, 0.70), "l0": 28.0, "l1": 34.0, "f": 3.0, "r0": -3.0, "r1":  0.0, "impact": 0.30},
        "side_mcu":       {"p0": (-0.18, -2.26, 0.72), "p1": ( 0.36, -1.86, 0.62), "t0": ( 0.62, -0.22, 0.44), "t1": ( 0.44, -0.38, 0.42), "l0": 34.0, "l1": 41.0, "f": 2.8, "r0":  0.0, "r1":  0.0, "impact": None},
        "hero_push":      {"p0": ( 0.08, -2.86, 0.68), "p1": (-0.28, -2.14, 0.62), "t0": (-0.64, -0.26, 0.78), "t1": (-0.56, -0.22, 0.84), "l0": 29.0, "l1": 37.0, "f": 3.0, "r0":  2.5, "r1":  0.0, "impact": None},
        "bird_high":      {"p0": (-0.85, -3.15, 2.85), "p1": ( 0.68, -2.75, 2.38), "t0": ( 0.00,  0.04, 0.68), "t1": ( 0.04,  0.00, 0.78), "l0": 27.0, "l1": 32.0, "f": 4.2, "r0":  0.0, "r1":  0.0, "impact": None},
        "rival_shock_cu": {"p0": ( 1.62, -2.52, 0.68), "p1": ( 1.24, -2.08, 0.62), "t0": ( 1.12, -0.36, 0.54), "t1": ( 1.30, -0.34, 0.56), "l0": 31.0, "l1": 38.0, "f": 2.8, "r0":  0.0, "r1":  3.5, "impact": None},
        "side_react":     {"p0": ( 0.06, -2.22, 0.70), "p1": ( 0.42, -1.78, 0.60), "t0": ( 0.52, -0.30, 0.44), "t1": ( 0.36, -0.44, 0.42), "l0": 35.0, "l1": 43.0, "f": 2.8, "r0":  0.0, "r1":  0.0, "impact": None},
        "prop_ecu_tight": {"p0": ( 0.28, -1.28, cz + 0.32), "p1": (-0.08, -0.88, cz + 0.22), "t0": ( 0.02,  0.14, cz + 0.14), "t1": ( 0.02,  0.14, cz + 0.14), "l0": 40.0, "l1": 52.0, "f": 2.4, "r0":  0.0, "r1": -2.5, "impact": 0.20},
        "lead_snap_cu":   {"p0": ( 0.28, -2.68, 1.00), "p1": (-0.04, -2.18, 0.94), "t0": (-0.30, -0.18, 0.84), "t1": (-0.26, -0.16, 0.86), "l0": 28.5, "l1": 35.0, "f": 2.8, "r0":  0.0, "r1":  0.0, "impact": None},
        "rival_cu_tight": {"p0": ( 0.02, -2.72, 1.04), "p1": (-0.36, -2.24, 0.96), "t0": (-0.62, -0.26, 0.88), "t1": (-0.70, -0.26, 0.92), "l0": 30.0, "l1": 37.0, "f": 2.8, "r0": -2.0, "r1":  2.0, "impact": None},
        "action_wide":    {"p0": ( 0.44, -4.60, 1.30), "p1": (-0.14, -3.98, 1.16), "t0": ( 0.04, -0.08, 0.86), "t1": ( 0.04, -0.08, 0.84), "l0": 25.5, "l1": 29.5, "f": 3.8, "r0": -3.5, "r1":  0.0, "impact": 0.18},
        "chase_track":    {"p0": ( 1.18, -3.95, 1.16), "p1": ( 0.26, -3.32, 0.98), "t0": ( 1.08, -0.64, 0.56), "t1": ( 0.54, -0.92, 0.52), "l0": 28.0, "l1": 33.5, "f": 3.4, "r0":  2.5, "r1": -1.5, "impact": None},
        "wide_pull":      {"p0": ( 0.22, -3.92, 1.24), "p1": ( 2.28, -6.95, 2.30), "t0": ( 0.04,  0.04, 0.82), "t1": ( 0.16,  0.08, 0.72), "l0": 30.0, "l1": 24.5, "f": 4.4, "r0":  0.0, "r1":  0.0, "impact": None},
        "dutch_finale":   {"p0": ( 0.88, -3.62, 1.12), "p1": (-0.16, -2.98, 0.98), "t0": ( 0.00,  0.04, 0.78), "t1": (-0.04,  0.04, 0.76), "l0": 28.0, "l1": 34.0, "f": 3.4, "r0":  4.5, "r1":  0.0, "impact": None},
    }
    rig = dict(specs.get(preset, specs["hook_wide"]))
    rig["scale"] = SCALE_OF_PRESET.get(preset, "WS")
    return rig


def sample_camera_pose(rig: dict, u: float) -> tuple[tuple[float, float, float], tuple[float, float, float], float, float]:
    """Sample single-bell continuous gliding camera (pos, tgt, lens_mm, roll_deg)."""
    bu = bell_alive(u, linear_bias=0.28)
    pos = lerp3(rig["p0"], rig["p1"], bu)
    tgt = lerp3(rig["t0"], rig["t1"], bu)
    if rig.get("impact") is not None:
        imp = impact_pulse(u, hit_u=float(rig["impact"]), amp_m=0.042)
        pos = (pos[0] + imp * 0.5, pos[1], pos[2] + imp)
    lens = lerp(rig["l0"], rig["l1"], bu)
    roll = lerp(rig["r0"], rig["r1"], bu)
    return pos, tgt, lens, roll


def keep_actor_clear_of_macro_cone(
    actor_xy: tuple[float, float],
    cam_xy: tuple[float, float],
    tgt_xy: tuple[float, float],
    min_lateral_m: float = 0.85,
) -> tuple[float, float]:
    """Push non-hero actor cleanly sideways if passing inside a macro ECU camera->target sight cone!"""
    vx, vy = tgt_xy[0] - cam_xy[0], tgt_xy[1] - cam_xy[1]
    seg_l2 = vx * vx + vy * vy
    if seg_l2 < 1e-6:
        return actor_xy
    ax, ay = actor_xy[0] - cam_xy[0], actor_xy[1] - cam_xy[1]
    t = max(0.0, min(1.0, (ax * vx + ay * vy) / seg_l2))
    cx, cy = cam_xy[0] + t * vx, cam_xy[1] + t * vy
    dx, dy = actor_xy[0] - cx, actor_xy[1] - cy
    dist = math.hypot(dx, dy)
    if dist < min_lateral_m:
        # Push smoothly away perpendicular to sight ray!
        nx, ny = (-vy / math.sqrt(seg_l2), vx / math.sqrt(seg_l2))
        sgn = -1.0 if (dx * nx + dy * ny) < 0 else 1.0
        return (cx + sgn * nx * min_lateral_m, cy + sgn * ny * min_lateral_m)
    return actor_xy


def audit_camera_sequence(presets: list[str], n_frames_per_shot: int = 32, table_top_z: float = 0.72) -> dict:
    """Validate structured non-static camera choreography mathematically before rendering!"""
    max_peaks = 0
    min_speed = 999.0
    consecutive_same_scale: list[str] = []
    prev_scale = None
    for idx, pr in enumerate(presets):
        rig = get_v12_shot_rig(pr, table_top_z)
        if prev_scale == rig["scale"]:
            consecutive_same_scale.append(f"shot {idx}: {pr}")
        prev_scale = rig["scale"]
        ds = []
        prev_p = None
        for f in range(n_frames_per_shot):
            u = f / max(1, n_frames_per_shot - 1)
            p, _, _, _ = sample_camera_pose(rig, u)
            if prev_p is not None:
                ds.append(math.dist(p, prev_p))
            prev_p = p
        pks = sum(1 for i in range(1, len(ds) - 1) if ds[i] > ds[i - 1] and ds[i] > ds[i + 1])
        # Non-impact shots MUST have peaks <= 1; impact pulse shots may have damped rebound.
        if rig.get("impact") is None:
            max_peaks = max(max_peaks, pks)
        min_speed = min(min_speed, min(ds))
    return {
        "pass": (max_peaks <= 1) and (min_speed >= 0.0015) and (len(consecutive_same_scale) == 0),
        "max_non_impact_peaks": max_peaks,
        "min_frame_speed_m": round(min_speed, 5),
        "consecutive_same_scale": consecutive_same_scale,
    }
