"""CLI demo: run every sample claim through the agent and print structured output."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from app.agent import evaluate_claim
from app.config import CLAIMS_DIR, PROVIDER


def run_one(path: Path) -> dict:
    claim = json.loads(path.read_text(encoding="utf-8"))
    decision = evaluate_claim(claim)
    return decision.model_dump()


def main():
    print(f"LLM provider: {PROVIDER}\n" + "=" * 70)
    paths = sorted(CLAIMS_DIR.glob("*.json"))
    if len(sys.argv) > 1:
        paths = [Path(sys.argv[1])]
    for p in paths:
        d = run_one(p)
        print(f"\n### {p.name}")
        print(f"Decision   : {d['decision']}  (confidence {d['confidence']})")
        print(f"Claimed    : \u20b9{d['claimed_amount']:.0f}")
        print(f"Approved   : \u20b9{d['approved_amount']:.0f}")
        print(f"Rejected   : \u20b9{d['rejected_amount']:.0f}")
        if d["deductions"]:
            print("Deductions :")
            for ded in d["deductions"]:
                print(f"   - \u20b9{ded['amount']:.0f}  {ded['reason']}  [{ded['policy_ref']}]")
        if d["missing_documents"]:
            print(f"Missing    : {d['missing_documents']}")
        print(f"Reason codes: {d['reason_codes']}")
        print(f"Why        : {d['explanation']}")
    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()
