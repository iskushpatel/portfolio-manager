from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.agent import run_portfolio_scan
from app.config import DEFAULT_AUTONOMY_LEVEL
from app.models import ApprovalRequest, AuditEntry, FeedbackEntry
from app.store import append_audit, append_feedback, read_audit, read_feedback, utc_now


router = APIRouter()
LATEST_SCAN = None


@router.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/api/scan")
def scan_portfolio(
    mode: str = Query("mock", pattern="^(mock|mifos)$"),
    autonomy_level: str = Query(DEFAULT_AUTONOMY_LEVEL, pattern="^(low|medium|high)$"),
):
    global LATEST_SCAN
    LATEST_SCAN = run_portfolio_scan(
        mode=mode,
        autonomy_level=autonomy_level,
    )
    return LATEST_SCAN


@router.get("/api/scan/latest")
def latest_scan():
    global LATEST_SCAN
    if LATEST_SCAN is None:
        LATEST_SCAN = run_portfolio_scan(
            mode="mock",
            autonomy_level=DEFAULT_AUTONOMY_LEVEL if DEFAULT_AUTONOMY_LEVEL in {"low", "medium", "high"} else "medium",
        )
        return LATEST_SCAN
    return LATEST_SCAN


@router.post("/api/decisions/{loan_id}")
def review_decision(loan_id: int, payload: ApprovalRequest):
    global LATEST_SCAN
    if LATEST_SCAN is None:
        raise HTTPException(status_code=404, detail="No scan available.")

    decision = next((item for item in LATEST_SCAN.decisions if item.loan_id == loan_id), None)
    if decision is None:
        raise HTTPException(status_code=404, detail="Loan decision not found.")
    if not decision.requires_human_approval:
        raise HTTPException(status_code=400, detail="This decision does not require human approval.")

    decision.status = "approved" if payload.action == "approve" else "rejected"
    decision.executed_action = (
        "Escalation accepted and assigned to human officer"
        if payload.action == "approve"
        else "Escalation rejected; hold for manual reassessment"
    )
    decision.updated_at = utc_now()

    append_feedback(
        FeedbackEntry(
            loan_id=loan_id,
            action=payload.action,
            comment=payload.comment,
            autonomy_level=decision.autonomy_level,
            risk_score=decision.risk_score,
            created_at=utc_now(),
        )
    )
    append_audit(
        AuditEntry(
            timestamp=utc_now(),
            loan_id=loan_id,
            tool_used="human_review.review_decision",
            inputs=payload.model_dump(),
            output={"status": decision.status, "executed_action": decision.executed_action},
            reasoning="Officer feedback loop recorded to support future threshold tuning and governance review.",
        )
    )
    return {"loan_id": loan_id, "status": decision.status, "executed_action": decision.executed_action}


@router.get("/api/audit")
def audit_log():
    return {"items": read_audit()}


@router.get("/api/feedback")
def feedback_log():
    return {"items": read_feedback()}
