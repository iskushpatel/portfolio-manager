# Portfolio Health Agent

## Overview
Portfolio Health Agent is a research-oriented proof of concept for The Mifos Initiative that monitors microfinance loan portfolios, scores repayment risk deterministically, and applies pre-approved follow-up actions while forcing human review for critical cases. The prototype is designed as a credible framework contribution for Mifos-style financial inclusion operations, with explainability, officer oversight, and auditability treated as core system requirements.


## Architecture
```text
Mock Data / Mifos X API
          |
          v
  Deterministic Risk Scorer
  (6 weighted factors + explanation dict)
          |
          v
   LangGraph Agent
 Reason -> Fetch -> Score -> Act -> Observe
          |
          v
        FastAPI
   /api/scan /api/audit /api/decisions
          |
          v
      Dashboard
 risk badges + factor breakdown + approve/reject
```

## Risk scoring model
| Factor | Weight | Rationale | Data source |
| --- | ---: | --- | --- |
| Days in arrears | 0.30 | Highest weight because delinquency duration is the most direct default predictor in portfolio monitoring. | Mifos delinquency indicators or overdue date derived into days |
| PAR ratio | 0.20 | PAR is a standard microfinance KPI measuring overdue exposure against total outstanding balance. | `summary.totalOverdue / summary.totalOutstanding` |
| Loan seasoning risk | 0.15 | Default pressure often increases in months 12-24 as early borrower liquidity buffers fade. | `timeline.actualDisbursementDate` |
| Missed installments | 0.15 | Multiple missed installments capture repeated repayment slippage rather than a one-off late payment. | `repaymentSchedule` plus completion status |
| Repayment completion gap | 0.10 | A widening gap between expected and realized repayment progress signals catch-up risk. | `repaymentSchedule`, installment counts, repayment totals |
| Collateral coverage gap | 0.10 | Lower coverage weakens recovery options when borrower cash flow deteriorates. | Collateral or guarantee metadata, mocked in this PoC |

## Human-in-the-loop design
- Approval gates: every loan with risk score `>= 0.70` is marked `pending_approval`; the agent never sends reminders or schedules follow-ups autonomously for those loans.
- Autonomy levels: `low`, `medium`, and `high` autonomy alter what the agent may do for non-critical loans, ranging from logging or task creation to automated reminders and scheduled officer follow-ups.
- Feedback loop: officer approve/reject actions are stored in `data/officer_feedback.json`, and each review is also written to the audit log for future threshold tuning or governance review.

## Mifos X integration
- Base URL: `https://demo.mifos.io/fineract-provider/api/v1`
- Auth model: HTTP Basic Auth with the `Fineract-Platform-TenantId` header
- Endpoints used by this PoC:
- `GET /loans?loanStatus=active`
- `GET /loans/{id}?associations=repaymentSchedule`
- If credentials are not provided, the scan automatically falls back to the 12-loan mock portfolio so reviewers can exercise the full workflow offline.

## Repo structure
```text
app/
  agent.py
  api.py
  config.py
  mifos_client.py
  mock_data.py
  models.py
  risk.py
  store.py
docs/
  architecture.md
  contribution-scope.md
tests/
  test_policy.py
  test_risk_model.py
data/
index.html
main.py
requirements.txt
```

## How to run locally
```bash
git clone https://github.com/iskushpatel/portfolio-manager.git
pip install fastapi uvicorn langgraph python-dotenv requests pytest
uvicorn main:app --reload
```

Optional Mifos credentials:

```bash
export MIFOS_USERNAME=your_username
export MIFOS_PASSWORD=your_password
export MIFOS_TENANT_ID=default
```

Windows PowerShell equivalent:

```powershell
$env:MIFOS_USERNAME="your_username"
$env:MIFOS_PASSWORD="your_password"
```

Then open `http://127.0.0.1:8000` in your browser.

Run tests:

```bash
pytest
```

## Known limitations & next steps
- The action layer is simulated; a production version would integrate Mifos tasks, messaging, and case management APIs instead of logging pseudo-actions.
- The mock portfolio is realistic but small; production calibration would require institution-specific historical delinquency data and validation against officer outcomes.
- Collateral coverage is mocked because standard loan payloads do not always expose guarantee detail cleanly; a full deployment would pull richer borrower and group context.
- The LangGraph loop is credible for a PoC, but production governance would likely add policy versioning, per-step authorization, and tamper-evident audit storage.
- Officer feedback is persisted locally in JSON; a real deployment would store structured feedback in an operational datastore and use it for supervised threshold review, not automatic self-updating.
