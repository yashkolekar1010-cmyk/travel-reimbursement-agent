"""Agent tools.

Six deterministic, grounded tools the agent uses to evaluate a claim:

  1. policy_lookup            - RAG + numeric limits for a category/tier/grade
  2. receipt_completeness     - which line items are missing mandatory receipts
  3. limit_checker            - per-item claimed vs. policy limit -> deductions
  4. duplicate_detector       - intra-claim and vs-history duplicate detection
  5. approval_threshold_check - which approval band an amount falls into
  6. output_validator         - schema + arithmetic sanity check on the decision

Each core function is a plain callable (so it runs with zero LLM config) and is
also wrapped as a LangChain @tool so it can be bound to an LLM for tool-calling.
"""
from __future__ import annotations

from typing import Dict, List

from .config import APPROVAL, HISTORY_PATH, LIMITS, load_json
from .models import Claim, ReimbursementDecision
from .retriever import get_retriever


def city_tier(city: str) -> str:
    city = (city or "").strip().lower()
    for tier, cities in LIMITS["city_tiers"].items():
        if city in cities:
            return tier
    return "Tier 3"


def _is_non_reimbursable(category: str) -> bool:
    return category in LIMITS["non_reimbursable_categories"]


# ---------- tool 1: policy lookup (RAG + numeric limits) ----------

def policy_lookup(query: str, grade: str = "L1", tier: str = "Tier 1") -> Dict:
    """Retrieve relevant policy text and the numeric limits for a query."""
    hits = get_retriever().retrieve(query, k=3)
    limits = {
        "lodging_per_night": LIMITS["lodging_per_night"].get(grade, {}).get(tier),
        "meals_per_day": LIMITS["meals_per_day"].get(tier),
        "local_transport_per_day": LIMITS["local_transport_per_day"],
        "receipt_mandatory_threshold": LIMITS["receipt_mandatory_threshold"],
    }
    return {
        "policy_snippets": [f"\u00a7 {title}" for title, _b, _s in hits],
        "policy_text": [body for _t, body, _s in hits],
        "limits": limits,
    }


# ---------- tool 2: receipt completeness ----------

def receipt_completeness_check(claim: Claim) -> Dict:
    """Return line items missing a mandatory receipt."""
    threshold = LIMITS["receipt_mandatory_threshold"]
    always = set(LIMITS["always_receipt_categories"])
    missing: List[str] = []
    for li in claim.line_items:
        mandatory = li.category in always or li.amount >= threshold
        if mandatory and not li.receipt_attached:
            missing.append(
                f"{li.category} \u20b9{li.amount:.0f}"
                + (f" ({li.vendor})" if li.vendor else "")
            )
    return {"missing_documents": missing, "count": len(missing)}


# ---------- tool 3: limit checker ----------

def limit_checker(claim: Claim) -> Dict:
    """Compare each line item against policy limits and compute deductions."""
    tier = city_tier(claim.destination_city)
    grade = claim.grade
    days = max(1, claim.trip_days)

    deductions: List[Dict] = []
    approved = 0.0

    meals_cap = LIMITS["meals_per_day"][tier] * days
    transport_cap = LIMITS["local_transport_per_day"] * days
    lodging_cap = LIMITS["lodging_per_night"][grade][tier] * days
    meals_claimed = 0.0
    transport_claimed = 0.0

    for li in claim.line_items:
        cat = li.category
        if _is_non_reimbursable(cat):
            deductions.append({
                "item": f"{cat} \u20b9{li.amount:.0f}",
                "amount": li.amount,
                "reason": f"'{cat}' is a non-reimbursable category",
                "policy_ref": "\u00a7 8. Non-Reimbursable Categories",
            })
            continue
        if cat == "lodging":
            approved += min(li.amount, lodging_cap)
            if li.amount > lodging_cap:
                deductions.append({
                    "item": f"lodging \u20b9{li.amount:.0f}",
                    "amount": round(li.amount - lodging_cap, 2),
                    "reason": f"Exceeds lodging cap \u20b9{lodging_cap:.0f} ({grade}/{tier}, {days} night(s))",
                    "policy_ref": "\u00a7 3. Lodging",
                })
        elif cat == "meals":
            meals_claimed += li.amount
        elif cat == "local_transport":
            transport_claimed += li.amount
        elif cat == "airfare":
            approved += li.amount
        else:
            approved += li.amount

    if meals_claimed:
        approved += min(meals_claimed, meals_cap)
        if meals_claimed > meals_cap:
            deductions.append({
                "item": f"meals \u20b9{meals_claimed:.0f}",
                "amount": round(meals_claimed - meals_cap, 2),
                "reason": f"Exceeds meal per-diem \u20b9{meals_cap:.0f} ({tier}, {days} day(s))",
                "policy_ref": "\u00a7 4. Meals & Daily Per-Diem",
            })
    if transport_claimed:
        approved += min(transport_claimed, transport_cap)
        if transport_claimed > transport_cap:
            deductions.append({
                "item": f"local_transport \u20b9{transport_claimed:.0f}",
                "amount": round(transport_claimed - transport_cap, 2),
                "reason": f"Exceeds transport cap \u20b9{transport_cap:.0f} ({days} day(s))",
                "policy_ref": "\u00a7 5. Local Transport",
            })

    total_deducted = round(sum(d["amount"] for d in deductions), 2)
    return {
        "tier": tier,
        "approved_amount": round(approved, 2),
        "total_deducted": total_deducted,
        "deductions": deductions,
    }


# ---------- tool 4: duplicate detector ----------

def duplicate_detector(claim: Claim) -> Dict:
    """Detect duplicate line items within the claim and against settled history."""
    flags: List[str] = []
    seen = {}
    for li in claim.line_items:
        key = (li.vendor, round(li.amount, 2), li.date)
        if all(k is not None for k in key) and key in seen:
            flags.append(f"Duplicate within claim: {li.vendor} \u20b9{li.amount:.0f} on {li.date}")
        seen[key] = True

    try:
        history = load_json(HISTORY_PATH)
    except Exception:
        history = []
    hist_keys = set()
    for h in history:
        for hi in h.get("line_items", []):
            hist_keys.add((hi.get("vendor"), round(hi.get("amount", 0), 2), hi.get("date")))
    for li in claim.line_items:
        key = (li.vendor, round(li.amount, 2), li.date)
        if all(k is not None for k in key) and key in hist_keys:
            flags.append(f"Matches a settled claim: {li.vendor} \u20b9{li.amount:.0f} on {li.date}")

    return {"duplicate_flags": flags, "has_duplicate": bool(flags)}


# ---------- tool 5: approval threshold ----------

def approval_threshold_check(amount: float) -> Dict:
    """Return the approval band for an amount."""
    for band in APPROVAL["bands"]:
        if band["max"] is None or amount <= band["max"]:
            return {
                "amount": amount,
                "level": band["level"],
                "manual_review": band["manual_review"],
                "note": band["note"],
            }
    return {"amount": amount, "level": "Manager + Finance", "manual_review": True}


# ---------- tool 6: output validator ----------

def output_validator(decision: ReimbursementDecision) -> Dict:
    """Validate schema + arithmetic consistency of a decision."""
    issues: List[str] = []
    total = round(decision.approved_amount + decision.rejected_amount, 2)
    if abs(total - decision.claimed_amount) > 1.0:
        issues.append(f"approved+rejected ({total}) != claimed ({decision.claimed_amount})")
    if decision.approved_amount < 0 or decision.rejected_amount < 0:
        issues.append("negative amount")
    if not (0.0 <= decision.confidence <= 1.0):
        issues.append("confidence out of [0,1]")
    if decision.decision not in ("Approve", "Partially Approve", "Reject", "Manual Review"):
        issues.append("invalid decision label")
    return {"valid": not issues, "issues": issues}


# ---------- optional LangChain tool wrappers (for LLM tool-calling) ----------

try:
    from langchain_core.tools import tool

    @tool
    def policy_lookup_tool(query: str, grade: str = "L1", tier: str = "Tier 1") -> dict:
        """Look up relevant travel-policy sections and numeric limits."""
        return policy_lookup(query, grade, tier)

    @tool
    def approval_threshold_tool(amount: float) -> dict:
        """Return the approval band and whether manual review is required for an amount."""
        return approval_threshold_check(amount)

    LC_TOOLS = [policy_lookup_tool, approval_threshold_tool]
except Exception:
    LC_TOOLS = []
