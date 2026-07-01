# Travel Reimbursement Approval Agent

A working GenAI + **Agentic AI** prototype that reviews an employee travel
reimbursement claim against policy, receipts, limits, and approval rules, then
returns a structured recommendation: **Approve · Partially Approve · Reject · Manual Review**.

Built with **Python · FastAPI · LangChain · LangGraph** (matches the JD stack).

> Submission for the HCLTech GenAI Developer case study. All policy/claim data is mock.

---

## Why this design

The agent runs a **LangGraph state machine**. Deterministic, grounded **tools** run
first to establish hard facts (amounts, caps, missing receipts, duplicates), and an
**LLM reasoning node** then combines those facts with retrieved policy context to
decide the disposition — deferring to **Manual Review** on missing/conflicting info.
A final **output validator** guards the structured result.

```
intake ─► retrieve (RAG) ─► run_tools ─► reason (LLM) ─► validate ─► END
                                                              │
                                            (inconsistent) ─► force Manual Review
```

**Key judgement call:** the deterministic layer owns the *numbers* (so arithmetic is
always correct and auditable); the LLM owns *judgement + explanation*. This is more
reliable than letting the model free-hand figures, and it means **the demo runs with
zero API keys** — if no LLM is configured (or a call fails), a transparent rule engine
produces the same structured output. Plug in an LLM and it adds nuance + natural-language
reasoning without changing the schema.

---

## Features vs. assignment requirements

| Requirement | Where |
|---|---|
| Claim intake (JSON / API) | `POST /evaluate`, `run_demo.py`, `data/claims/*.json` |
| Context grounding (RAG) | `app/retriever.py` (TF-IDF over chunked policy) + `policy_lookup` tool |
| ≥ 2 meaningful tools | **6 tools** in `app/tools.py` |
| Agentic workflow | `app/graph.py` (LangGraph StateGraph) |
| Structured output | `ReimbursementDecision` in `app/models.py` |
| Manual-review routing | `reason` + `validate` nodes; triggers below |
| Audit trail (optional) | `audit_trail` in every response |
| Confidence / reason codes (optional) | `confidence`, `reason_codes` fields |
| Test / eval script (optional) | `tests/test_agent.py` |
| Simple UI (optional) | `ui/streamlit_app.py` |

### The 6 tools
1. **policy_lookup** — RAG retrieval + numeric limits for a category/tier/grade
2. **receipt_completeness_check** — flags line items missing a mandatory receipt
3. **limit_checker** — per-item claimed vs. policy cap → deductions
4. **duplicate_detector** — intra-claim + against settled-claim history
5. **approval_threshold_check** — maps amount to the approval band
6. **output_validator** — schema + arithmetic sanity check (approved + rejected = claimed)

### Manual-review triggers
Missing mandatory receipt · suspected duplicate · amount above the ₹25k auto band ·
inconsistent output · low confidence (< 0.60).

---

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Run the CLI demo (no keys needed)
```bash
python run_demo.py
# or a single claim:
python run_demo.py data/claims/claim_02_partial.json
```

### Run the API
```bash
uvicorn app.main:app --reload
# then:
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d @data/claims/claim_02_partial.json
# interactive docs at http://localhost:8000/docs
```

### Optional UI
```bash
streamlit run ui/streamlit_app.py
```

### Enable a real LLM (optional)
Copy `.env.example` → `.env` and set **one** provider, then `export` it (or use
`python-dotenv`). Supported: **Gemini** (free tier), **OpenAI**, **Ollama** (local).
```bash
export GEMINI_API_KEY=...          # provider auto-detected
# or force it:
export LLM_PROVIDER=ollama OLLAMA_MODEL=gemma2
```
With no provider set, `LLM_PROVIDER=deterministic` is used automatically.

---

## Example (claim_02 → Partially Approve)

Input: L1 employee, Mumbai (Tier 1), lodging ₹6000 + meals ₹1800 + auto ₹400 + alcohol ₹500.

```json
{
  "decision": "Partially Approve",
  "claimed_amount": 8700.0,
  "approved_amount": 5600.0,
  "rejected_amount": 3100.0,
  "deductions": [
    {"item": "lodging ₹6000", "amount": 2000.0, "reason": "Exceeds lodging cap ₹4000 (L1/Tier 1, 1 night(s))", "policy_ref": "§ 3. Lodging"},
    {"item": "alcohol ₹500",  "amount": 500.0,  "reason": "'alcohol' is a non-reimbursable category",         "policy_ref": "§ 8. Non-Reimbursable Categories"},
    {"item": "meals ₹1800",   "amount": 600.0,  "reason": "Exceeds meal per-diem ₹1200 (Tier 1, 1 day(s))",   "policy_ref": "§ 4. Meals & Daily Per-Diem"}
  ],
  "reason_codes": ["OVER_LIMIT_DEDUCTIONS"],
  "confidence": 0.88
}
```

All five sample decisions are captured in [`outputs/sample_outputs.md`](outputs/sample_outputs.md).

| Claim | Decision |
|---|---|
| `claim_01_approve` | Approve |
| `claim_02_partial` | Partially Approve |
| `claim_03_reject` | Reject |
| `claim_04_manual_missing_receipt` | Manual Review (missing receipt) |
| `claim_05_manual_highvalue_duplicate` | Manual Review (duplicate + approval band) |

---

## Project structure
```
travel-reimbursement-agent/
├── app/
│   ├── models.py        # Pydantic claim + decision schemas
│   ├── config.py        # data paths + LLM provider auto-detect
│   ├── retriever.py     # RAG over policy markdown (TF-IDF cosine)
│   ├── tools.py         # 6 tools (+ LangChain @tool wrappers)
│   ├── llm.py           # gemini/openai/ollama + deterministic fallback
│   ├── graph.py         # LangGraph workflow
│   ├── agent.py         # evaluate_claim() entry point
│   └── main.py          # FastAPI app
├── data/
│   ├── travel_policy.md, limits.json, approval_matrix.json
│   ├── settled_claims_history.json
│   └── claims/          # 5 sample claims
├── outputs/sample_outputs.{md,json}
├── tests/test_agent.py
├── ui/streamlit_app.py
├── run_demo.py
├── requirements.txt · .env.example · .gitignore
```

---

## Assumptions & limitations
- Policy, limits, and history are **mock** (INR, India tiers). No real data.
- RAG uses a dependency-free TF-IDF retriever for portability; production would use
  ChromaDB/FAISS/Pinecone + sentence-transformer embeddings (same `policy_lookup` interface).
- Duplicate detection matches on `vendor + amount + date` against a small JSON history;
  production would query the claims DB and add fuzzy matching.
- The deterministic engine guarantees the demo runs offline; with an LLM the *labels
  and explanations* can improve on genuinely ambiguous claims.

## What I'd improve next
- True LLM tool-calling loop (bind_tools) with the graph as a guardrail.
- Embeddings-based retrieval + a real vector store.
- OCR on uploaded receipt images to auto-populate line items.
- Persistence + reviewer feedback loop to tune confidence thresholds.
- MCP-based tool integration (noted as optional in the brief).
