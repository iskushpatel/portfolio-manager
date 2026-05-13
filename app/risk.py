from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.models import FactorExplanation, LoanRecord, RiskAssessment, RiskTier


@dataclass(frozen=True)
class RiskFactorDefinition:
    weight: float
    rationale: str
    data_source: str


# Deterministic factor weights make every score reproducible and auditable.
RISK_FACTORS: dict[str, RiskFactorDefinition] = {
    "days_in_arrears": RiskFactorDefinition(
        weight=0.30,
        rationale="Days in arrears is the strongest direct signal of repayment distress and is weighted highest by design.",
        data_source="Mifos loan summary.inArrears / overdueSinceDate or derived delinquency fields",
    ),
    "par_ratio": RiskFactorDefinition(
        weight=0.20,
        rationale="Portfolio at Risk operationalizes the share of outstanding exposure already overdue, a standard microfinance KPI.",
        data_source="Mifos loan summary.totalOverdue and summary.totalOutstanding",
    ),
    "seasoning_risk": RiskFactorDefinition(
        weight=0.15,
        rationale="Default pressure often peaks 12-24 months after disbursement as initial borrower buffers fade and repeat shocks accumulate.",
        data_source="Mifos loan timeline.actualDisbursementDate",
    ),
    "missed_installments": RiskFactorDefinition(
        weight=0.15,
        rationale="Repeated missed installments indicate persistent schedule slippage beyond a single late payment event.",
        data_source="Mifos repaymentSchedule plus repayment history",
    ),
    "repayment_completion_gap": RiskFactorDefinition(
        weight=0.10,
        rationale="A widening gap between expected and realized repayment completion signals catch-up risk even before charge-off.",
        data_source="Mifos repaymentSchedule and summary.totalRepayment",
    ),
    "collateral_coverage_gap": RiskFactorDefinition(
        weight=0.10,
        rationale="Lower collateral or guarantee coverage reduces recovery options when informal enterprise cash flows weaken.",
        data_source="Institutional collateral or guarantee metadata",
    ),
}


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _seasoning_score(months_since_disbursement: int) -> float:
    if months_since_disbursement < 3:
        return 0.10
    if months_since_disbursement < 6:
        return 0.20
    if months_since_disbursement < 12:
        return 0.45
    if months_since_disbursement <= 24:
        return 1.00
    if months_since_disbursement <= 36:
        return 0.65
    return 0.40


def _risk_tier(score: float) -> RiskTier:
    if score >= 0.70:
        return "critical"
    if score >= 0.55:
        return "high"
    if score >= 0.35:
        return "watch"
    return "low"


def assess_loan(loan: LoanRecord, today: date) -> RiskAssessment:
    outstanding = max(loan.outstanding_amount, 1.0)
    par_ratio = loan.overdue_amount / outstanding
    seasoning_months = max(0, int((today - loan.disbursed_on).days / 30))

    normalized = {
        "days_in_arrears": _clamp(loan.days_in_arrears / 90),
        "par_ratio": _clamp(par_ratio / 0.40),
        "seasoning_risk": _seasoning_score(seasoning_months),
        "missed_installments": _clamp(loan.missed_installments / 4),
        "repayment_completion_gap": _clamp(1 - loan.repayment_completion_ratio),
        "collateral_coverage_gap": _clamp(1 - loan.collateral_coverage_ratio),
    }

    raw_values = {
        "days_in_arrears": float(loan.days_in_arrears),
        "par_ratio": round(par_ratio, 4),
        "seasoning_risk": float(seasoning_months),
        "missed_installments": float(loan.missed_installments),
        "repayment_completion_gap": round(1 - loan.repayment_completion_ratio, 4),
        "collateral_coverage_gap": round(1 - loan.collateral_coverage_ratio, 4),
    }

    explanations: dict[str, FactorExplanation] = {}
    total_score = 0.0
    for factor, definition in RISK_FACTORS.items():
        contribution = normalized[factor] * definition.weight
        explanations[factor] = FactorExplanation(
            value=raw_values[factor],
            normalized_score=round(normalized[factor], 4),
            weight=definition.weight,
            weighted_contribution=round(contribution, 4),
            rationale=definition.rationale,
            data_source=definition.data_source,
        )
        total_score += contribution

    risk_score = round(total_score, 4)
    tier = _risk_tier(risk_score)
    summary = (
        f"{loan.borrower_name} is {tier} risk with score {risk_score:.2f}; "
        f"arrears={loan.days_in_arrears} days, PAR={par_ratio:.2%}, "
        f"seasoning={seasoning_months} months."
    )

    return RiskAssessment(
        loan_id=loan.id,
        risk_score=risk_score,
        risk_tier=tier,
        par_ratio=round(par_ratio, 4),
        seasoning_months=seasoning_months,
        explanations=explanations,
        summary=summary,
    )
