"""High-level entry point: evaluate a claim end-to-end through the graph."""
from __future__ import annotations

from typing import Any, Dict, Union

from .graph import get_app
from .models import Claim, ReimbursementDecision


def evaluate_claim(claim: Union[Claim, Dict[str, Any]]) -> ReimbursementDecision:
    if isinstance(claim, dict):
        claim = Claim(**claim)
    final_state = get_app().invoke({"claim": claim})
    return final_state["decision"]
