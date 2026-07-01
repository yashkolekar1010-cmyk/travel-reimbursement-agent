"""Pydantic models for claim intake and structured decision output."""
from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

Decision = Literal["Approve", "Partially Approve", "Reject", "Manual Review"]
Grade = Literal["L1", "L2", "L3", "M1"]


# ---------- Input models ----------

class LineItem(BaseModel):
    """A single expense line in a reimbursement claim."""
    category: str = Field(..., description="lodging | meals | local_transport | airfare | alcohol | ...")
    description: Optional[str] = None
    amount: float = Field(..., ge=0)
    date: Optional[str] = Field(None, description="ISO date YYYY-MM-DD")
    vendor: Optional[str] = None
    receipt_attached: bool = False
    receipt_id: Optional[str] = None

    @field_validator("category")
    @classmethod
    def _norm_category(cls, v: str) -> str:
        return v.strip().lower().replace(" ", "_")


class Claim(BaseModel):
    """A travel reimbursement claim submitted by an employee."""
    claim_id: str
    employee_id: str
    employee_name: Optional[str] = None
    grade: Grade = "L1"
    destination_city: str
    trip_start: Optional[str] = None
    trip_end: Optional[str] = None
    trip_days: int = Field(1, ge=1)
    purpose: Optional[str] = None
    line_items: List[LineItem] = Field(default_factory=list)

    @property
    def total_claimed(self) -> float:
        return round(sum(li.amount for li in self.line_items), 2)


# ---------- Output models ----------

class Deduction(BaseModel):
    item: str
    amount: float
    reason: str
    policy_ref: Optional[str] = None


class AuditTrail(BaseModel):
    retrieved_context: List[str] = Field(default_factory=list)
    tools_called: List[str] = Field(default_factory=list)
    intermediate_checks: List[str] = Field(default_factory=list)
    llm_provider: str = "deterministic"


class ReimbursementDecision(BaseModel):
    """The structured recommendation returned by the agent."""
    claim_id: str
    decision: Decision
    claimed_amount: float
    approved_amount: float
    rejected_amount: float
    deductions: List[Deduction] = Field(default_factory=list)
    missing_documents: List[str] = Field(default_factory=list)
    policy_references: List[str] = Field(default_factory=list)
    reason_codes: List[str] = Field(default_factory=list)
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    explanation: str = ""
    audit_trail: AuditTrail = Field(default_factory=AuditTrail)
