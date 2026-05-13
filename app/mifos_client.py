from __future__ import annotations

import base64
from datetime import date
from typing import Any

import requests

from app.config import MIFOS_BASE_URL, MIFOS_PASSWORD, MIFOS_TENANT_ID, MIFOS_USERNAME
from app.models import LoanRecord


class MifosClient:
    def __init__(self) -> None:
        self.base_url = MIFOS_BASE_URL.rstrip("/")

    def enabled(self) -> bool:
        return bool(MIFOS_USERNAME and MIFOS_PASSWORD)

    def _headers(self) -> dict[str, str]:
        token = base64.b64encode(f"{MIFOS_USERNAME}:{MIFOS_PASSWORD}".encode("utf-8")).decode("utf-8")
        return {
            "Authorization": f"Basic {token}",
            "Fineract-Platform-TenantId": MIFOS_TENANT_ID,
            "Accept": "application/json",
        }

    def fetch_active_loans(self) -> list[LoanRecord]:
        response = requests.get(
            f"{self.base_url}/loans",
            params={"loanStatus": "active"},
            headers=self._headers(),
            timeout=20,
        )
        response.raise_for_status()
        page_items = response.json().get("pageItems", [])
        return [self._to_loan_record(item, self.fetch_loan_details(item["id"])) for item in page_items]

    def fetch_loan_details(self, loan_id: int) -> dict[str, Any]:
        response = requests.get(
            f"{self.base_url}/loans/{loan_id}",
            params={"associations": "repaymentSchedule"},
            headers=self._headers(),
            timeout=20,
        )
        response.raise_for_status()
        return response.json()

    def _to_loan_record(self, loan: dict[str, Any], details: dict[str, Any]) -> LoanRecord:
        summary = details.get("summary", {})
        timeline = details.get("timeline", {})
        schedule = details.get("repaymentSchedule", {}).get("periods", [])
        actual_disbursement = _date_from_mifos(timeline.get("actualDisbursementDate")) or date.today()
        maturity_date = _date_from_mifos(timeline.get("expectedMaturityDate")) or date.today()
        overdue_since = _date_from_mifos(summary.get("overdueSinceDate"))
        days_in_arrears = max(0, (date.today() - overdue_since).days) if overdue_since else 0
        installments_total = loan.get("numberOfRepayments", len(schedule) or 1)
        completed = sum(1 for period in schedule if period.get("complete"))
        missed = sum(
            1
            for period in schedule
            if period.get("dueDate") and not period.get("complete") and period.get("dueAmountOutstanding", 0) > 0
        )
        repayment_completion_ratio = completed / installments_total if installments_total else 0.0

        return LoanRecord(
            id=loan["id"],
            account_no=loan.get("accountNo", f"LN-{loan['id']}"),
            borrower_name=loan.get("clientName", "Unknown Borrower"),
            branch=str(loan.get("clientOfficeId", "Unknown Office")),
            officer_name="Assigned via Mifos",
            product_name=loan.get("loanProductName", "Loan Product"),
            currency=summary.get("currency", {}).get("code", "INR"),
            principal_disbursed=float(summary.get("principalDisbursed", loan.get("principal", 0))),
            outstanding_amount=float(summary.get("totalOutstanding", 0)),
            overdue_amount=float(summary.get("totalOverdue", 0)),
            days_in_arrears=days_in_arrears,
            disbursed_on=actual_disbursement,
            maturity_date=maturity_date,
            installments_total=installments_total,
            installments_paid=completed,
            missed_installments=missed,
            upcoming_due_amount=float(summary.get("totalOutstanding", 0) / installments_total if installments_total else 0),
            next_due_date=maturity_date,
            repayment_completion_ratio=round(repayment_completion_ratio, 4),
            collateral_coverage_ratio=0.0,
            repayment_schedule=schedule,
            notes="Fetched from live Mifos X endpoint.",
        )


def _date_from_mifos(parts: list[int] | None) -> date | None:
    if not parts:
        return None
    return date(parts[0], parts[1], parts[2])
