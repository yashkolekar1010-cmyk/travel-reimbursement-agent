"""LangGraph workflow for the reimbursement agent.

State machine:

  intake -> retrieve -> run_tools -> reason -> validate -> END
                                                   |
                                        (invalid) -> force Manual Review

Design choice (see README): deterministic tools run first to gather grounded
facts (amounts, caps, duplicates), then the LLM reasoning node combines them and
decides the disposition, handling missing/conflicting info by routing to Manual
Review. A final validator guards the structured output. This keeps the numbers
reliable while still using GenAI for judgement + explanation.
"""
from __future__ import annotations

from typing import Any, Dict, List, TypedDict

from langgraph.graph import END, StateGraph

from . import tools as T
from .llm import reason as llm_reason
from .models import Claim, Deduction, AuditTrail, ReimbursementDecision


class AgentState(TypedDict, total=False):
    claim: Claim
    tier: str
    policy_context: Dict[str, Any]
    tool_results: Dict[str, Any]
    audit: Dict[str, List[str]]
    decision: ReimbursementDecision


# ---------- nodes ----------

def intake_node(state: AgentState) -> AgentState:
    claim = state["claim"]
    audit = {"tools_called": [], "intermediate_checks": [], "retrieved_context": []}
    audit["intermediate_checks"].append(
        f"Intake: {len(claim.line_items)} line item(s), total \u20b9{claim.total_claimed:.0f}"
    )
    state["audit"] = audit
    return state


def retrieve_node(state: AgentState) -> AgentState:
    claim = state["claim"]
    tier = T.city_tier(claim.destination_city)
    categories = ", ".join(sorted({li.category for li in claim.line_items}))
    query = f"reimbursement limits receipts approval for {categories} in {claim.destination_city}"
    ctx = T.policy_lookup(query, grade=claim.grade, tier=tier)
    state["tier"] = tier
    state["policy_context"] = ctx
    state["audit"]["retrieved_context"] = ctx["policy_snippets"]
    state["audit"]["tools_called"].append("policy_lookup")
    return state


def run_tools_node(state: AgentState) -> AgentState:
    claim = state["claim"]
    limit = T.limit_checker(claim)
    receipts = T.receipt_completeness_check(claim)
    dup = T.duplicate_detector(claim)
    approval = T.approval_threshold_check(limit["approved_amount"])

    state["tool_results"] = {
        "limit_checker": limit,
        "receipt_completeness": receipts,
        "duplicate_detector": dup,
        "approval_threshold": approval,
    }
    state["audit"]["tools_called"] += [
        "limit_checker", "receipt_completeness_check",
        "duplicate_detector", "approval_threshold_check",
    ]
    state["audit"]["intermediate_checks"] += [
        f"Policy-eligible amount: \u20b9{limit['approved_amount']:.0f} (deducted \u20b9{limit['total_deducted']:.0f})",
        f"Missing receipts: {receipts['count']}",
        f"Duplicate flags: {len(dup['duplicate_flags'])}",
        f"Approval band: {approval['level']}",
    ]
    return state


def reason_node(state: AgentState) -> AgentState:
    claim = state["claim"]
    limit = state["tool_results"]["limit_checker"]
    approved = limit["approved_amount"]
    claimed = claim.total_claimed

    payload = {
        "claim": {
            "claim_id": claim.claim_id,
            "grade": claim.grade,
            "destination_city": claim.destination_city,
            "tier": state["tier"],
            "trip_days": claim.trip_days,
            "total_claimed": claimed,
            "line_items": [li.model_dump() for li in claim.line_items],
        },
        "policy_snippets": state["policy_context"]["policy_snippets"],
        "tool_results": state["tool_results"],
    }
    r = llm_reason(payload)

    deductions = [Deduction(**d) for d in limit["deductions"]]
    rejected = round(sum(d.amount for d in deductions), 2)
    policy_refs = sorted(set(state["policy_context"]["policy_snippets"])
                         | {d.policy_ref for d in deductions if d.policy_ref})
    missing = state["tool_results"]["receipt_completeness"]["missing_documents"]
    dup_flags = state["tool_results"]["duplicate_detector"]["duplicate_flags"]

    decision = ReimbursementDecision(
        claim_id=claim.claim_id,
        decision=r["decision"],
        claimed_amount=claimed,
        approved_amount=approved,
        rejected_amount=rejected,
        deductions=deductions,
        missing_documents=missing,
        policy_references=policy_refs,
        reason_codes=r["reason_codes"] + (["DUPLICATE_FLAG"] if dup_flags else []),
        confidence=r["confidence"],
        explanation=r["explanation"],
        audit_trail=AuditTrail(
            retrieved_context=state["audit"]["retrieved_context"],
            tools_called=state["audit"]["tools_called"],
            intermediate_checks=state["audit"]["intermediate_checks"],
            llm_provider=r.get("_provider", "deterministic"),
        ),
    )
    state["decision"] = decision
    return state


def validate_node(state: AgentState) -> AgentState:
    decision = state["decision"]
    result = T.output_validator(decision)
    decision.audit_trail.intermediate_checks.append(
        f"Output validation: {'PASS' if result['valid'] else 'FAIL ' + str(result['issues'])}"
    )
    if not result["valid"]:
        # never emit an inconsistent decision -> defer to a human
        decision.decision = "Manual Review"
        decision.reason_codes.append("OUTPUT_VALIDATION_FAILED")
        decision.confidence = min(decision.confidence, 0.5)
    state["decision"] = decision
    return state


# ---------- graph assembly ----------

def build_graph():
    g = StateGraph(AgentState)
    g.add_node("intake", intake_node)
    g.add_node("retrieve", retrieve_node)
    g.add_node("run_tools", run_tools_node)
    g.add_node("reason", reason_node)
    g.add_node("validate", validate_node)

    g.set_entry_point("intake")
    g.add_edge("intake", "retrieve")
    g.add_edge("retrieve", "run_tools")
    g.add_edge("run_tools", "reason")
    g.add_edge("reason", "validate")
    g.add_edge("validate", END)
    return g.compile()


_APP = None


def get_app():
    global _APP
    if _APP is None:
        _APP = build_graph()
    return _APP
