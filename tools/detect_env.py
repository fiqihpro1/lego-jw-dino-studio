"""Cross-Device Hardware, Software & AI-Backend Auto-Detector (`tools/detect_env.py`).

Detects OS, CPU arch/cores, RAM, GPU vendor, Blender path/version, FFmpeg/ffprobe,
Python dependencies, and TTS key presence (boolean ONLY — never prints secrets!),
then recommends an optimal Cycles device & render preset for ANY laptop/desktop/Mac/Linux!

Usage:
  python tools/detect_env.py
  python tools/detect_env.py --json
  python tools/detect_env.py --save
"""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import detect_blender_exe


def _total_ram_gb() -> float:
    sys_name = platform.system().lower()
    try:
        if sys_name == "windows":
            class MEMSTAT(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            m = MEMSTAT()
            m.dwLength = ctypes.sizeof(MEMSTAT)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.ullTotalPhys / (1024 ** 3), 1)
        if sys_name == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            return round(int(out) / (1024 ** 3), 1)
        if Path("/proc/meminfo").exists():
            for ln in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if ln.startswith("MemTotal:"):
                    return round(int(ln.split()[1]) / (1024 ** 2), 1)
    except Exception:
        pass
    return 0.0


def _detect_gpu() -> tuple[str, str]:
    """Return (vendor_key, gpu_name) without crashing on headless or driverless systems."""
    sys_name = platform.system().lower()
    arch = platform.machine().lower()
    if sys_name == "darwin" and ("arm" in arch or "aarch64" in arch):
        return ("apple", f"Apple Silicon ({arch})")
    nv = shutil.which("nvidia-smi")
    if nv:
        try:
            name = subprocess.check_output([nv, "--query-gpu=name", "--format=csv,noheader"], text=True, stderr=subprocess.DEVNULL, timeout=5).strip().splitlines()[0]
            return ("nvidia_rtx" if ("RTX" in name.upper()) else "nvidia", name)
        except Exception:
            pass
    if sys_name == "windows":
        try:
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name"],
                text=True, stderr=subprocess.DEVNULL, timeout=8,
            )
            names = [n.strip() for n in out.splitlines() if n.strip()]
            joined = " | ".join(names)
            up = joined.upper()
            if "RTX" in up:
                return ("nvidia_rtx", joined)
            if "NVIDIA" in up or "GEFORCE" in up:
                return ("nvidia", joined)
            if "RADEON" in up or "AMD" in up:
                return ("amd", joined)
            if "ARC" in up or "INTEL" in up:
                return ("intel", joined)
            return ("unknown", joined or "CPU Only")
        except Exception:
            pass
    if sys_name == "linux" and shutil.which("lspci"):
        try:
            out = subprocess.check_output(["lspci"], text=True, stderr=subprocess.DEVNULL, timeout=5)
            vgas = [ln for ln in out.splitlines() if "VGA" in ln or "3D controller" in ln]
            joined = " | ".join(vgas)
            up = joined.upper()
            if "RTX" in up:
                return ("nvidia_rtx", joined)
            if "NVIDIA" in up:
                return ("nvidia", joined)
            if "AMD" in up or "RADEON" in up:
                return ("amd", joined)
            if "INTEL" in up:
                return ("intel", joined)
        except Exception:
            pass
    return ("cpu", "CPU Only / Unknown GPU")


def _blender_version(exe: Path) -> str:
    if not exe.exists() and shutil.which(str(exe)) is None:
        return "MISSING"
    try:
        out = subprocess.check_output([str(exe), "--version"], text=True, stderr=subprocess.DEVNULL, timeout=15)
        return out.splitlines()[0].strip() if out else "FOUND"
    except Exception:
        return "ERROR"


def detect_environment() -> dict:
    blender_exe = detect_blender_exe()
    gpu_key, gpu_name = _detect_gpu()
    ram_gb = _total_ram_gb()
    cores = os.cpu_count() or 4

    # Recommended Cycles render profile tailored to detected hardware!
    if gpu_key == "nvidia_rtx":
        rec = {"tier": "rtx_optix", "cycles_device": "OPTIX", "samples": 12 if ram_gb >= 12 else 10, "res_pct": 75, "note": "RTX OptiX GPU denoising (best speed/quality)."}
    elif gpu_key == "nvidia":
        rec = {"tier": "nvidia_cuda", "cycles_device": "CUDA", "samples": 10, "res_pct": 67, "note": "NVIDIA CUDA + OpenImageDenoise."}
    elif gpu_key == "apple":
        rec = {"tier": "apple_metal", "cycles_device": "METAL", "samples": 10, "res_pct": 67, "note": "Apple Silicon Metal GPU + OpenImageDenoise."}
    elif gpu_key == "amd":
        rec = {"tier": "amd_hip", "cycles_device": "HIP", "samples": 10, "res_pct": 67, "note": "AMD HIP GPU + OpenImageDenoise (falls back to CPU if unsupported)."}
    elif gpu_key == "intel":
        rec = {"tier": "intel_oneapi", "cycles_device": "ONEAPI", "samples": 8, "res_pct": 55, "note": "Intel Arc oneAPI (falls back to CPU if iGPU)."}
    else:
        rec = {"tier": "cpu_portable", "cycles_device": "CPU", "samples": 8 if cores >= 8 else 6, "res_pct": 50, "note": "Portable CPU + OpenImageDenoise preview preset."}

    pkgs = {m: (importlib.util.find_spec(m) is not None) for m in ("numpy", "PIL", "edge_tts", "google.genai")}
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "cpu_cores": cores,
        "ram_gb": ram_gb,
        "gpu_key": gpu_key,
        "gpu_name": gpu_name,
        "blender_exe": str(blender_exe),
        "blender_version": _blender_version(blender_exe),
        "ffmpeg": shutil.which("ffmpeg") or "MISSING",
        "ffprobe": shutil.which("ffprobe") or "MISSING",
        "python_packages": pkgs,
        "has_gemini_api_key": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
        "recommended": rec,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--save", action="store_true", help="Save profile to .env.profile.json (gitignored)")
    args = ap.parse_args()
    info = detect_environment()
    if args.save:
        p = PROJECT_ROOT / ".env.profile.json"
        p.write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return
    r = info["recommended"]
    print("=== LEGO JW Dino Studio V11 — Environment Report ===")
    print(f"OS / Arch     : {info['os']} {info['os_release']} ({info['arch']})")
    print(f"CPU / RAM     : {info['cpu_cores']} cores / {info['ram_gb']} GB RAM")
    print(f"GPU           : {info['gpu_name']}")
    print(f"Blender       : {info['blender_version']} ({info['blender_exe']})")
    print(f"FFmpeg/Probe  : {info['ffmpeg']} | {info['ffprobe']}")
    print(f"Python        : {info['python']} | pkgs={info['python_packages']}")
    print(f"Gemini TTS Key: {'SET (Charon primary)' if info['has_gemini_api_key'] else 'NOT SET (will use free uniform edge-tts!)'}")
    print(f"Recommended   : tier={r['tier']} | CYCLES_DEVICE={r['cycles_device']} | --samples {r['samples']} --res-pct {r['res_pct']}")
    print(f"Note          : {r['note']}")


if __name__ == "__main__":
    main()
