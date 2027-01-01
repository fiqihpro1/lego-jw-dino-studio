"""Universal AI Agent & Model-Tier Adaptation Resolver (`tools/model_profile.py`).

Supports ANY ecosystem and ANY named model generation cleanly without fake benchmarks:
  - Ecosystems : antigravity, claude, gpt, codex, muse, gemini, cursor, opencode, local
  - Model tiers: helium, neon, carbon, argon, sonnet-5.6 (alias: seonet-5.6), opus-5.6,
                 fable-5.2, astra-6.3, plus standard claude/gpt/gemini/muse/llama/qwen names!

Each model resolves to a practical orchestration profile controlling edit batching,
Stage 2 visual QA mode, review rounds, script chunking, and hardware-adaptive defaults.

Usage:
  python tools/model_profile.py --model "opus 5.6"
  python tools/model_profile.py --model "helium" --json
  python tools/model_profile.py --list
"""
from __future__ import annotations

import argparse
import json
import os
import re

PROFILES: dict[str, dict] = {
    "frontier_deep": {
        "tier": "frontier_deep",
        "description": "Deep multi-file planning, parallel edits, direct high-res Stage 2 & QC vision audits.",
        "max_parallel_edits": 8,
        "max_chunk_lines": 800,
        "vision_mode": "direct_high_res",
        "qa_delegation": "optional_over_150k_tokens",
        "stage2_review_rounds": 2,
        "story_rewrite_passes": 2,
        "recommended_mode": "full_parallel_autopilot",
    },
    "balanced_studio": {
        "tier": "balanced_studio",
        "description": "Fast high-quality balanced coding & storytelling with targeted batching and Stage 2 checks.",
        "max_parallel_edits": 5,
        "max_chunk_lines": 600,
        "vision_mode": "direct_medium_res",
        "qa_delegation": "recommended_over_120k_tokens",
        "stage2_review_rounds": 2,
        "story_rewrite_passes": 2,
        "recommended_mode": "standard_autopilot",
    },
    "fast_compact": {
        "tier": "fast_compact",
        "description": "Low-latency step-by-step execution leaning on numeric V12 assertions to stay razor accurate.",
        "max_parallel_edits": 2,
        "max_chunk_lines": 350,
        "vision_mode": "delegate_or_contact_sheet",
        "qa_delegation": "always_for_bulk_images",
        "stage2_review_rounds": 1,
        "story_rewrite_passes": 1,
        "recommended_mode": "stepwise_guarded_autopilot",
    },
    "text_only_safe": {
        "tier": "text_only_safe",
        "description": "No vision input assumed; relies strictly on numeric rig/camera/audio/slop gates and reports PNG paths for human check.",
        "max_parallel_edits": 2,
        "max_chunk_lines": 300,
        "vision_mode": "none_numeric_gates_only",
        "qa_delegation": "human_visual_review",
        "stage2_review_rounds": 1,
        "story_rewrite_passes": 1,
        "recommended_mode": "numeric_gate_only",
    },
}

# Explicit alias table matching user ecosystems & named model families (case-insensitive normalized!)
MODEL_PATTERNS: list[tuple[str, str, str]] = [
    # (regex, canonical_family, profile_tier)
    (r"\b(helium|hellium)\b", "antigravity_gemini_helium", "frontier_deep"),
    (r"\bneon\b", "antigravity_gemini_neon", "frontier_deep"),
    (r"\bcarbon\b", "antigravity_gemini_carbon", "balanced_studio"),
    (r"\bargon\b", "antigravity_gemini_argon", "fast_compact"),
    (r"\b(opus[\s_-]*5\.?6|claude[\s_-]*opus)\b", "claude_opus", "frontier_deep"),
    (r"\b(sonnet[\s_-]*5\.?6|seonet[\s_-]*5\.?6|seonet|claude[\s_-]*sonnet)\b", "claude_sonnet", "balanced_studio"),
    (r"\b(haiku|claude[\s_-]*haiku)\b", "claude_haiku", "fast_compact"),
    (r"\b(fable[\s_-]*5\.?2|fable)\b", "muse_fable", "frontier_deep"),
    (r"\b(astra[\s_-]*6\.?3|astra)\b", "gpt_astra", "frontier_deep"),
    (r"\b(gpt[\s_-]*5|gpt[\s_-]*4o|o1|o3|o4|codex[\s_-]*pro)\b", "gpt_frontier", "frontier_deep"),
    (r"\b(gpt[\s_-]*mini|codex[\s_-]*mini|mini|flash[\s_-]*lite|lite)\b", "compact_mini", "fast_compact"),
    (r"\b(gemini[\s_-]*pro|pro)\b", "gemini_pro", "frontier_deep"),
    (r"\b(gemini[\s_-]*flash|flash)\b", "gemini_flash", "balanced_studio"),
    (r"\bmuse\b", "muse_studio", "balanced_studio"),
    (r"\bclaude\b", "claude_studio", "balanced_studio"),
    (r"\b(gpt|codex|openai)\b", "gpt_codex_studio", "balanced_studio"),
    (r"\b(antigravity|gemini)\b", "antigravity_gemini", "balanced_studio"),
    (r"\b(ollama|llama|qwen|deepseek|mistral|local)\b", "local_llm", "text_only_safe"),
]

SUPPORTED_CATALOG = [
    ("helium / hellium", "frontier_deep", "Antigravity / Gemini Helium"),
    ("neon", "frontier_deep", "Antigravity / Gemini Neon"),
    ("carbon", "balanced_studio", "Antigravity / Gemini Carbon"),
    ("argon", "fast_compact", "Antigravity / Gemini Argon"),
    ("opus 5.6", "frontier_deep", "Claude Opus 5.6 family"),
    ("sonnet 5.6 / seonet 5.6", "balanced_studio", "Claude Sonnet 5.6 family"),
    ("haiku", "fast_compact", "Claude Haiku family"),
    ("fable 5.2", "frontier_deep", "Muse Fable 5.2 family"),
    ("astra 6.3", "frontier_deep", "GPT Astra 6.3 family"),
    ("gpt-5 / o3 / codex", "frontier_deep", "GPT / Codex family"),
    ("flash / mini", "fast_compact", "Compact fast models"),
    ("llama / qwen / deepseek / local", "text_only_safe", "Local / text-only LLMs"),
]


def resolve_model_profile(model_name: str | None = None) -> dict:
    raw = (model_name or os.environ.get("DINO_MODEL_PROFILE") or os.environ.get("AI_MODEL") or "auto").strip()
    low = raw.lower()
    if low in ("", "auto"):
        return {
            "input": raw or "auto",
            "canonical_family": "auto_adaptive",
            "explicit_tier_match": False,
            **PROFILES["balanced_studio"],
        }
    if low in PROFILES:
        return {
            "input": raw,
            "canonical_family": f"tier_{low}",
            "explicit_tier_match": True,
            **PROFILES[low],
        }
    for pat, fam, tier in MODEL_PATTERNS:
        if re.search(pat, low, re.IGNORECASE):
            return {
                "input": raw,
                "canonical_family": fam,
                "explicit_tier_match": True,
                **PROFILES[tier],
            }
    # Safe future-proof fallback for any unseen new model name!
    return {
        "input": raw,
        "canonical_family": "generic_future_model",
        "explicit_tier_match": False,
        **PROFILES["balanced_studio"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="auto", help="Model or agent name (e.g. helium, neon, carbon, argon, 'sonnet 5.6', 'opus 5.6', 'fable 5.2', 'astra 6.3', muse, claude, gpt)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        print("=== Supported AI Agents & Model Orchestration Profiles (V12.0) ===")
        for label, tier, desc in SUPPORTED_CATALOG:
            print(f"  - {label:32s} -> {tier:16s} ({desc})")
        return
    res = resolve_model_profile(args.model)
    if args.json:
        print(json.dumps(res, indent=2))
        return
    print(f"Model Input   : {res['input']}")
    print(f"Family        : {res['canonical_family']}")
    print(f"Profile Tier  : {res['tier']} — {res['description']}")
    print(f"Parallel Edits: {res['max_parallel_edits']} | Chunk Lines: {res['max_chunk_lines']}")
    print(f"Vision QA Mode: {res['vision_mode']} | Delegation: {res['qa_delegation']}")
    print(f"Review Rounds : Stage2={res['stage2_review_rounds']} | Script={res['story_rewrite_passes']}")


if __name__ == "__main__":
    main()
