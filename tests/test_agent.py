"""Basic evaluation tests for the reimbursement agent.

Run:  pytest -q   (or)   python -m pytest tests/
Also runnable without pytest:  python tests/test_agent.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agent import evaluate_claim
from app.config import CLAIMS_DIR

EXPECTED = {
    "claim_01_approve.json": "Approve",
    "claim_02_partial.json": "Partially Approve",
    "claim_03_reject.json": "Reject",
    "claim_04_manual_missing_receipt.json": "Manual Review",
    "claim_05_manual_highvalue_duplicate.json": "Manual Review",
}


def _run(name):
    return evaluate_claim(json.loads((CLAIMS_DIR / name).read_text()))


def test_expected_decisions():
    for name, expected in EXPECTED.items():
        d = _run(name)
        assert d.decision == expected, f"{name}: got {d.decision}, want {expected}"


def test_arithmetic_reconciles():
    for name in EXPECTED:
        d = _run(name)
        assert abs((d.approved_amount + d.rejected_amount) - d.claimed_amount) <= 1.0


def test_manual_review_reasons():
    d = _run("claim_04_manual_missing_receipt.json")
    assert d.missing_documents, "missing docs should be listed"
    d5 = _run("claim_05_manual_highvalue_duplicate.json")
    assert any("DUPLICATE" in c for c in d5.reason_codes)


if __name__ == "__main__":
    test_expected_decisions()
    test_arithmetic_reconciles()
    test_manual_review_reasons()
    print("All tests passed.")
