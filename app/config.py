"""Central configuration: data paths and LLM provider selection.

LLM provider is chosen automatically:
  - GEMINI_API_KEY set            -> provider="gemini"  (free tier)
  - OPENAI_API_KEY set            -> provider="openai"
  - OLLAMA_HOST reachable/ set    -> provider="ollama"  (local)
  - none of the above             -> provider="deterministic" (rule engine only)

You can force a provider with LLM_PROVIDER=gemini|openai|ollama|deterministic.
The agent runs fully even in "deterministic" mode, so the demo never hard-fails.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
POLICY_PATH = DATA_DIR / "travel_policy.md"
LIMITS_PATH = DATA_DIR / "limits.json"
APPROVAL_PATH = DATA_DIR / "approval_matrix.json"
HISTORY_PATH = DATA_DIR / "settled_claims_history.json"
CLAIMS_DIR = DATA_DIR / "claims"


def load_json(path: Path) -> dict | list:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


LIMITS = load_json(LIMITS_PATH)
APPROVAL = load_json(APPROVAL_PATH)


def detect_provider() -> str:
    forced = os.getenv("LLM_PROVIDER")
    if forced:
        return forced.strip().lower()
    if os.getenv("GEMINI_API_KEY"):
        return "gemini"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    if os.getenv("OLLAMA_HOST") or os.getenv("USE_OLLAMA"):
        return "ollama"
    return "deterministic"


PROVIDER = detect_provider()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma2")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
