from app.agent import decide_action
from app.mock_data import MOCK_LOANS, TODAY
from app.risk import assess_loan


def test_critical_loans_always_require_human_approval() -> None:
    critical_assessment = next(
        assessment
        for assessment in (assess_loan(loan, TODAY) for loan in MOCK_LOANS)
        if assessment.risk_score >= 0.70
    )
    loan = next(loan for loan in MOCK_LOANS if loan.id == critical_assessment.loan_id)
    decision = decide_action(loan, critical_assessment, "high")

    assert decision.requires_human_approval is True
    assert decision.status == "pending_approval"
    assert decision.executed_action is None


def test_non_critical_high_risk_can_execute_preapproved_action() -> None:
    high_assessment = next(
        assessment
        for assessment in (assess_loan(loan, TODAY) for loan in MOCK_LOANS)
        if assessment.risk_tier == "high"
    )
    loan = next(loan for loan in MOCK_LOANS if loan.id == high_assessment.loan_id)
    decision = decide_action(loan, high_assessment, "medium")

    assert decision.requires_human_approval is False
    assert decision.status == "completed"
    assert "follow-up" in decision.executed_action.lower()
