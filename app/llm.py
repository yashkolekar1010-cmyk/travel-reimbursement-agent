"""LLM abstraction with a deterministic fallback.

`reason()` takes the claim + retrieved policy context + tool results and returns
the decision fields (decision label, explanation, reason codes, confidence).

Providers: gemini | openai | ollama | deterministic.
If an LLM call fails or no provider is configured, we fall back to a transparent
rule engine so the demo ALWAYS produces a grounded, arithmetically-correct result.
The deterministic layer owns the numbers; the LLM adds judgement + explanation.
"""
from __future__ import annotations

import json
import os
from typing import Dict

from . import config


SYSTEM_PROMPT = """You are a Travel Reimbursement Approval Agent.
You are given a claim, retrieved policy context, and the outputs of deterministic
tools (limit checker, receipt check, duplicate detector, approval-threshold check).
Decide one of: Approve, Partially Approve, Reject, Manual Review.

Rules:
- Trust the tool numbers for amounts; do not invent figures.
- If a mandatory receipt is missing, a duplicate is suspected, or the approval band
  requires manager/finance sign-off, choose "Manual Review".
- If there are deductions but the rest is valid, choose "Partially Approve".
- If everything is within policy and no review trigger fires, choose "Approve".
- If effectively nothing is reimbursable, choose "Reject".
- Never force a decision when information is missing or conflicting: use Manual Review.

Respond with ONLY a JSON object (no markdown fences) with keys:
  decision, confidence (0-1 float), reason_codes (list of short UPPER_SNAKE strings),
  explanation (2-4 sentences, cite policy sections like "§ 3").
"""


def _build_user_prompt(payload: Dict) -> str:
    return (
        "CLAIM:\n" + json.dumps(payload["claim"], indent=2)
        + "\n\nPOLICY CONTEXT:\n" + "\n".join(payload["policy_snippets"])
        + "\n\nTOOL RESULTS:\n" + json.dumps(payload["tool_results"], indent=2)
    )


# ---------- provider calls ----------

def _call_gemini(payload: Dict) -> str:
    import google.generativeai as genai
    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
    model = genai.GenerativeModel(config.GEMINI_MODEL, system_instruction=SYSTEM_PROMPT)
    resp = model.generate_content(_build_user_prompt(payload))
    return resp.text


def _call_openai(payload: Dict) -> str:
    from openai import OpenAI
    client = OpenAI()
    resp = client.chat.completions.create(
        model=config.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(payload)},
        ],
        temperature=0,
    )
    return resp.choices[0].message.content


def _call_ollama(payload: Dict) -> str:
    import requests
    r = requests.post(
        f"{config.OLLAMA_HOST}/api/chat",
        json={
            "model": config.OLLAMA_MODEL,
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(payload)},
            ],
        },
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["message"]["content"]


def _parse_json(text: str) -> Dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].replace("json", "", 1).strip()
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


# ---------- deterministic rule engine (fallback + numeric ground truth) ----------

def deterministic_reason(payload: Dict) -> Dict:
    tr = payload["tool_results"]
    limit = tr["limit_checker"]
    receipts = tr["receipt_completeness"]
    dup = tr["duplicate_detector"]
    approval = tr["approval_threshold"]

    claimed = payload["claim"]["total_claimed"]
    approved = limit["approved_amount"]
    reason_codes = []

    non_reimb_total = sum(
        d["amount"] for d in limit["deductions"] if "non-reimbursable" in d["reason"]
    )

    # decision logic
    if receipts["count"] > 0:
        decision = "Manual Review"
        reason_codes.append("MISSING_RECEIPT")
    elif dup["has_duplicate"]:
        decision = "Manual Review"
        reason_codes.append("SUSPECTED_DUPLICATE")
    elif approval["manual_review"]:
        decision = "Manual Review"
        reason_codes.append("APPROVAL_BAND_" + approval["level"].upper().replace(" + ", "_").replace(" ", "_"))
    elif approved <= 0:
        decision = "Reject"
        reason_codes.append("NOTHING_REIMBURSABLE")
    elif limit["total_deducted"] > 0:
        decision = "Partially Approve"
        reason_codes.append("OVER_LIMIT_DEDUCTIONS")
    else:
        decision = "Approve"
        reason_codes.append("WITHIN_POLICY")

    # confidence: high for clean auto decisions, lower when we defer
    confidence = {
        "Approve": 0.95,
        "Partially Approve": 0.88,
        "Reject": 0.9,
        "Manual Review": 0.55,
    }[decision]

    refs = sorted({d["policy_ref"] for d in limit["deductions"] if d.get("policy_ref")})
    parts = [f"Claimed \u20b9{claimed:.0f}; policy-eligible \u20b9{approved:.0f}."]
    if limit["total_deducted"]:
        parts.append(f"Deducted \u20b9{limit['total_deducted']:.0f} (see {', '.join(refs) or 'policy'}).")
    if receipts["count"]:
        parts.append(f"{receipts['count']} mandatory receipt(s) missing (§ 7).")
    if dup["has_duplicate"]:
        parts.append("Possible duplicate detected (§ 10).")
    if approval["manual_review"]:
        parts.append(f"{approval['note']} (§ 9).")
    explanation = " ".join(parts)

    return {
        "decision": decision,
        "confidence": confidence,
        "reason_codes": reason_codes,
        "explanation": explanation,
    }


# ---------- public entry ----------

def reason(payload: Dict) -> Dict:
    """Return decision fields. Uses the configured LLM, else the rule engine."""
    provider = config.PROVIDER
    caller = {
        "gemini": _call_gemini,
        "openai": _call_openai,
        "ollama": _call_ollama,
    }.get(provider)

    if caller is None:
        out = deterministic_reason(payload)
        out["_provider"] = "deterministic"
        return out

    try:
        raw = caller(payload)
        parsed = _parse_json(raw)
        # keep LLM's label/explanation but guard the numbers with rule engine
        base = deterministic_reason(payload)
        base.update({
            "decision": parsed.get("decision", base["decision"]),
            "confidence": float(parsed.get("confidence", base["confidence"])),
            "reason_codes": parsed.get("reason_codes", base["reason_codes"]),
            "explanation": parsed.get("explanation", base["explanation"]),
        })
        base["_provider"] = provider
        return base
    except Exception as e:  # graceful fallback
        out = deterministic_reason(payload)
        out["_provider"] = f"deterministic (fallback: {provider} error: {type(e).__name__})"
        return out
