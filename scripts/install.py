"""Cross-Platform, Multi-Agent Installer for LEGO JW Dino Studio V11 (`scripts/install.py`).

Installs the `lego-jw-dino-studio` skill and rules cleanly into any detected AI coding agent:
  - Antigravity   (`~/.gemini/config/plugins/lego-jw-dino-studio/` + `~/.gemini/config/skills/`)
  - Claude Code   (`~/.claude/skills/lego-jw-dino-studio/`)
  - GPT / Codex   (`~/.codex/skills/lego-jw-dino-studio/`)
  - Gemini CLI    (`~/.gemini/skills/lego-jw-dino-studio/`)
  - Cursor        (`~/.cursor/skills/lego-jw-dino-studio/` + `~/.cursor/rules/`)
  - Muse          (`~/.muse/skills/lego-jw-dino-studio/`)

Also checks/installs Python dependencies (`requirements.txt`) and prints `detect_env.py` report!

Usage:
  python scripts/install.py
  python scripts/install.py --target all
  python scripts/install.py --target claude,codex,muse --dry-run
  python scripts/install.py --uninstall
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SKILL_SRC = PROJECT_ROOT / "skills" / "lego-jw-dino-studio"
RULE_SRC = PROJECT_ROOT / "rules" / "AGENTS.md"
CURSOR_RULE_SRC = PROJECT_ROOT / ".cursor" / "rules" / "lego-jw-dino-studio.mdc"
PLUGIN_JSON = PROJECT_ROOT / "plugin.json"
MUSE_MD = PROJECT_ROOT / "MUSE.md"


def _targets_map() -> dict[str, list[tuple[str, Path, Path]]]:
    """Return mapping agent -> list of (kind, src, dst)."""
    h = Path.home()
    return {
        "antigravity": [
            ("dir", SKILL_SRC, h / ".gemini" / "config" / "plugins" / "lego-jw-dino-studio" / "skills" / "lego-jw-dino-studio"),
            ("file", RULE_SRC, h / ".gemini" / "config" / "plugins" / "lego-jw-dino-studio" / "rules" / "AGENTS.md"),
            ("file", PLUGIN_JSON, h / ".gemini" / "config" / "plugins" / "lego-jw-dino-studio" / "plugin.json"),
        ],
        "claude": [
            ("dir", SKILL_SRC, h / ".claude" / "skills" / "lego-jw-dino-studio"),
        ],
        "codex": [
            ("dir", SKILL_SRC, h / ".codex" / "skills" / "lego-jw-dino-studio"),
        ],
        "gemini": [
            ("dir", SKILL_SRC, h / ".gemini" / "skills" / "lego-jw-dino-studio"),
        ],
        "cursor": [
            ("dir", SKILL_SRC, h / ".cursor" / "skills" / "lego-jw-dino-studio"),
            ("file", CURSOR_RULE_SRC, h / ".cursor" / "rules" / "lego-jw-dino-studio.mdc"),
        ],
        "muse": [
            ("dir", SKILL_SRC, h / ".muse" / "skills" / "lego-jw-dino-studio"),
            ("file", MUSE_MD, h / ".muse" / "MUSE.md"),
        ],
    }


def _detect_agents() -> list[str]:
    h = Path.home()
    found = []
    if (h / ".gemini" / "config").exists():
        found.append("antigravity")
    if (h / ".claude").exists():
        found.append("claude")
    if (h / ".codex").exists():
        found.append("codex")
    if (h / ".gemini").exists():
        found.append("gemini")
    if (h / ".cursor").exists():
        found.append("cursor")
    if (h / ".muse").exists():
        found.append("muse")
    return found or ["antigravity", "claude", "codex"]


def _copy_entry(kind: str, src: Path, dst: Path, dry_run: bool) -> None:
    if dry_run:
        print(f"  [DRY-RUN] COPY {kind}: {src.name} -> {dst}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if kind == "dir":
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)
    print(f"  [OK] Installed -> {dst}")


def _remove_entry(kind: str, dst: Path, dry_run: bool) -> None:
    if not dst.exists():
        return
    if dry_run:
        print(f"  [DRY-RUN] REMOVE: {dst}")
        return
    if kind == "dir":
        shutil.rmtree(dst)
    else:
        dst.unlink()
    print(f"  [REMOVED] {dst}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="auto", help="auto | all | comma-separated: antigravity,claude,codex,gemini,cursor,muse")
    ap.add_argument("--skip-pip", action="store_true", help="Skip installing Python dependencies")
    ap.add_argument("--dry-run", action="store_true", help="Preview actions without modifying disk")
    ap.add_argument("--uninstall", action="store_true", help="Remove installed skills/rules")
    args = ap.parse_args()

    tmap = _targets_map()
    if args.target.lower() == "auto":
        chosen = _detect_agents()
    elif args.target.lower() == "all":
        chosen = list(tmap.keys())
    else:
        chosen = [t.strip().lower() for t in args.target.split(",") if t.strip()]
        bad = [t for t in chosen if t not in tmap]
        if bad:
            raise SystemExit(f"Unknown target(s): {bad}. Valid: {', '.join(tmap.keys())}")

    print(f"=== LEGO JW Dino Studio V13.0 Installer | targets={chosen} | dry_run={args.dry_run} ===")
    for name in chosen:
        print(f"[{name}]")
        for kind, src, dst in tmap[name]:
            if args.uninstall:
                _remove_entry(kind, dst, args.dry_run)
            else:
                _copy_entry(kind, src, dst, args.dry_run)

    if args.uninstall:
        return

    req = PROJECT_ROOT / "requirements.txt"
    if not args.skip_pip and req.exists():
        if args.dry_run:
            print(f"[DRY-RUN] Would run: {sys.executable} -m pip install -r {req}")
        else:
            print("\nInstalling Python dependencies...")
            subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(req)], check=False)

    print("\nRunning hardware/software auto-detection...")
    det = PROJECT_ROOT / "tools" / "detect_env.py"
    if det.exists():
        cmd = [sys.executable, str(det)] + ([] if args.dry_run else ["--save"])
        subprocess.run(cmd, check=False)

    print("\nDone! Next steps (V12.0 fresh zero-repeat episode):")
    print("  1. python src/dino_autopilot.py --auto-fresh --model auto --stage2-only --device auto --samples auto --res-pct auto")
    print("  2. Inspect renders/qa/<slug>_stage2_grid.jpg and out/<slug>_youtube_kit/")
    print("  3. python src/dino_autopilot.py --spec stories/<slug>.json --model auto --device auto --samples auto --res-pct auto")


if __name__ == "__main__":
    main()
