from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field


RiskTier = Literal["low", "watch", "high", "critical"]
AutonomyLevel = Literal["low", "medium", "high"]
DecisionStatus = Literal["completed", "pending_approval", "approved", "rejected"]


class FactorExplanation(BaseModel):
    # Fixed fields keep explanations stable enough for audits and threshold reviews.
    value: float
    normalized_score: float
    weight: float
    weighted_contribution: float
    rationale: str
    data_source: str


class LoanRecord(BaseModel):
    id: int
    account_no: str
    borrower_name: str
    branch: str
    officer_name: str
    product_name: str
    currency: str = "INR"
    principal_disbursed: float
    outstanding_amount: float
    overdue_amount: float
    days_in_arrears: int
    disbursed_on: date
    maturity_date: date
    installments_total: int
    installments_paid: int
    missed_installments: int
    upcoming_due_amount: float
    next_due_date: date
    repayment_completion_ratio: float
    collateral_coverage_ratio: float
    repayment_schedule: list[dict[str, Any]] = Field(default_factory=list)
    notes: str = ""


class RiskAssessment(BaseModel):
    loan_id: int
    risk_score: float
    risk_tier: RiskTier
    par_ratio: float
    seasoning_months: int
    explanations: dict[str, FactorExplanation]
    summary: str


class ActionDecision(BaseModel):
    loan_id: int
    borrower_name: str
    risk_score: float
    risk_tier: RiskTier
    autonomy_level: AutonomyLevel
    recommended_action: str
    executed_action: str | None = None
    requires_human_approval: bool
    status: DecisionStatus
    reasoning: str
    explanation_summary: dict[str, float]
    created_at: datetime
    updated_at: datetime


class AuditEntry(BaseModel):
    timestamp: datetime
    loan_id: int | None = None
    tool_used: str
    inputs: dict[str, Any]
    output: dict[str, Any]
    reasoning: str


class FeedbackEntry(BaseModel):
    loan_id: int
    action: Literal["approve", "reject"]
    comment: str
    autonomy_level: AutonomyLevel
    risk_score: float
    created_at: datetime


class ScanResponse(BaseModel):
    scan_id: str
    generated_at: datetime
    mode: Literal["mock", "mifos"]
    autonomy_level: AutonomyLevel
    summary: str
    decisions: list[ActionDecision]
    assessments: list[RiskAssessment]


class ApprovalRequest(BaseModel):
    action: Literal["approve", "reject"]
    comment: str = ""


class AgentState(TypedDict, total=False):
    mode: str
    autonomy_level: str
    portfolio: list[LoanRecord]
    assessments: list[RiskAssessment]
    decisions: list[ActionDecision]
    summary: str
    audit_trail: list[AuditEntry]
