"""FastAPI service exposing the reimbursement agent."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import config
from .agent import evaluate_claim
from .models import Claim, ReimbursementDecision

app = FastAPI(
    title="Travel Reimbursement Approval Agent",
    version="1.0.0",
    description="GenAI + LangGraph agent that evaluates travel claims against policy.",
)


@app.get("/health")
def health():
    return {"status": "ok", "llm_provider": config.PROVIDER}


@app.post("/evaluate", response_model=ReimbursementDecision)
def evaluate(claim: Claim):
    """Evaluate a single reimbursement claim and return a structured decision."""
    return evaluate_claim(claim)


@app.get("/")
def root():
    return JSONResponse({
        "service": "Travel Reimbursement Approval Agent",
        "endpoints": {"POST /evaluate": "evaluate a claim", "GET /health": "health"},
        "llm_provider": config.PROVIDER,
    })
