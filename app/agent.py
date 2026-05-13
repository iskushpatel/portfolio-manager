from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import uuid4

from langgraph.graph import END, StateGraph

from app.mifos_client import MifosClient
from app.mock_data import MOCK_LOANS, TODAY
from app.models import ActionDecision, AgentState, AuditEntry, LoanRecord, RiskAssessment, ScanResponse
from app.risk import assess_loan
from app.store import append_audit, utc_now


def run_portfolio_scan(
    mode: Literal["mock", "mifos"] = "mock",
    autonomy_level: Literal["low", "medium", "high"] = "medium",
) -> ScanResponse:
    # ReAct-style orchestration: reason about next step, call a tool node, observe state, repeat until complete.
    workflow = StateGraph(AgentState)
    workflow.add_node("reason", reason_node)
    workflow.add_node("fetch_loans", fetch_loans_node)
    workflow.add_node("score_loans", score_loans_node)
    workflow.add_node("execute_actions", execute_actions_node)
    workflow.add_node("summarize", summarize_node)

    workflow.set_entry_point("reason")
    workflow.add_conditional_edges(
        "reason",
        route_reasoning,
        {
            "fetch_loans": "fetch_loans",
            "score_loans": "score_loans",
            "execute_actions": "execute_actions",
            "summarize": "summarize",
            "end": END,
        },
    )
    workflow.add_edge("fetch_loans", "reason")
    workflow.add_edge("score_loans", "reason")
    workflow.add_edge("execute_actions", "reason")
    workflow.add_edge("summarize", "reason")

    graph = workflow.compile()
    final_state = graph.invoke(
        {
            "mode": mode,
            "autonomy_level": autonomy_level,
        }
    )

    return ScanResponse(
        scan_id=str(uuid4()),
        generated_at=utc_now(),
        mode=mode,
        autonomy_level=autonomy_level,
        summary=final_state.get("summary", ""),
        decisions=final_state.get("decisions", []),
        assessments=final_state.get("assessments", []),
    )


def reason_node(state: AgentState) -> AgentState:
    if not state.get("portfolio"):
        return {"summary": "Reason: portfolio unavailable, fetch active loans next."}
    if not state.get("assessments"):
        return {"summary": "Reason: portfolio loaded, compute deterministic risk scores next."}
    if not state.get("decisions"):
        return {"summary": "Reason: scores available, translate risk tiers into actions next."}
    if not state.get("summary", "").startswith("Final"):
        return {"summary": "Reason: actions executed, assemble reviewer-facing summary next."}
    return {}


def route_reasoning(state: AgentState) -> str:
    if not state.get("portfolio"):
        return "fetch_loans"
    if not state.get("assessments"):
        return "score_loans"
    if not state.get("decisions"):
        return "execute_actions"
    if not state.get("summary", "").startswith("Final"):
        return "summarize"
    return "end"


def fetch_loans_node(state: AgentState) -> AgentState:
    mode = state.get("mode", "mock")
    client = MifosClient()
    if mode == "mifos" and client.enabled():
        portfolio = client.fetch_active_loans()
        source = "mifos_api.fetch_active_loans"
        reasoning = "Using live Mifos X loan endpoints with Basic Auth and tenant header to fetch active loans."
        effective_mode = "mifos"
    else:
        portfolio = MOCK_LOANS
        source = "mock_portfolio.load"
        reasoning = "Using the built-in 12-loan mock portfolio so the scan works without external credentials."
        effective_mode = "mock"

    _audit(
        tool_used=source,
        inputs={"mode": mode, "loan_count": len(portfolio)},
        output={"first_loan_id": portfolio[0].id if portfolio else None},
        reasoning=reasoning,
    )
    return {"portfolio": portfolio, "mode": effective_mode}


def score_loans_node(state: AgentState) -> AgentState:
    portfolio: list[LoanRecord] = state["portfolio"]
    as_of_date = TODAY if state.get("mode") == "mock" else date.today()
    assessments = [assess_loan(loan, as_of_date) for loan in portfolio]
    _audit(
        tool_used="risk_scorer.assess_portfolio",
        inputs={"loan_ids": [loan.id for loan in portfolio]},
        output={"assessment_count": len(assessments)},
        reasoning="Deterministic six-factor risk scoring generates auditable factor contributions for each loan.",
    )
    return {"assessments": assessments}


def execute_actions_node(state: AgentState) -> AgentState:
    portfolio = {loan.id: loan for loan in state["portfolio"]}
    decisions: list[ActionDecision] = []
    autonomy_level = state.get("autonomy_level", "medium")

    for assessment in state["assessments"]:
        loan = portfolio[assessment.loan_id]
        decision = decide_action(loan, assessment, autonomy_level)
        decisions.append(decision)
        _audit(
            tool_used="action_router.decide_and_log",
            inputs={
                "loan_id": loan.id,
                "risk_score": assessment.risk_score,
                "tier": assessment.risk_tier,
                "autonomy_level": autonomy_level,
            },
            output={
                "recommended_action": decision.recommended_action,
                "executed_action": decision.executed_action,
                "status": decision.status,
            },
            reasoning=decision.reasoning,
        )

    return {"decisions": decisions}


def summarize_node(state: AgentState) -> AgentState:
    decisions: list[ActionDecision] = state["decisions"]
    critical = sum(1 for item in decisions if item.risk_tier == "critical")
    high = sum(1 for item in decisions if item.risk_tier == "high")
    watch = sum(1 for item in decisions if item.risk_tier == "watch")
    low = sum(1 for item in decisions if item.risk_tier == "low")

    summary = (
        f"Final: completed portfolio scan with {len(decisions)} loans. "
        f"Low={low}, Watch={watch}, High={high}, Critical={critical}. "
        f"Critical cases were escalated behind approval gates; lower tiers followed autonomy policy."
    )

    _audit(
        tool_used="scan_summarizer.compose",
        inputs={"decision_count": len(decisions)},
        output={"summary": summary},
        reasoning="Portfolio-level summary closes the ReAct loop after no further tool calls are required.",
    )
    return {"summary": summary}


def decide_action(loan: LoanRecord, assessment: RiskAssessment, autonomy_level: str) -> ActionDecision:
    now = utc_now()
    explanation_summary = {
        factor: info.weighted_contribution for factor, info in assessment.explanations.items()
    }

    if assessment.risk_score >= 0.70:
        # Critical cases always stop at a human approval gate regardless of autonomy level.
        return ActionDecision(
            loan_id=loan.id,
            borrower_name=loan.borrower_name,
            risk_score=assessment.risk_score,
            risk_tier=assessment.risk_tier,
            autonomy_level=autonomy_level,
            recommended_action="Escalate to human loan officer for case review",
            executed_action=None,
            requires_human_approval=True,
            status="pending_approval",
            reasoning="Critical threshold breached (>= 0.70). By policy, the agent must escalate and cannot act autonomously.",
            explanation_summary=explanation_summary,
            created_at=now,
            updated_at=now,
        )

    action_map = {
        "low": {
            "low": "Log healthy status only",
            "medium": "Send friendly repayment reminder",
            "high": "Send friendly reminder and schedule routine follow-up",
        },
        "watch": {
            "low": "Create officer review task",
            "medium": "Send reminder and create officer review task",
            "high": "Send reminder and schedule borrower call",
        },
        "high": {
            "low": "Escalate to officer queue",
            "medium": "Schedule officer follow-up within 48 hours",
            "high": "Send urgent reminder and schedule officer follow-up within 24 hours",
        },
    }
    recommended = action_map[assessment.risk_tier][autonomy_level]
    return ActionDecision(
        loan_id=loan.id,
        borrower_name=loan.borrower_name,
        risk_score=assessment.risk_score,
        risk_tier=assessment.risk_tier,
        autonomy_level=autonomy_level,
        recommended_action=recommended,
        executed_action=recommended,
        requires_human_approval=False,
        status="completed",
        reasoning=f"Loan falls in {assessment.risk_tier} tier and autonomy level '{autonomy_level}' permits the configured pre-approved action.",
        explanation_summary=explanation_summary,
        created_at=now,
        updated_at=now,
    )


def _audit(tool_used: str, inputs: dict, output: dict, reasoning: str) -> None:
    append_audit(
        AuditEntry(
            timestamp=utc_now(),
            tool_used=tool_used,
            inputs=inputs,
            output=output,
            reasoning=reasoning,
        )
    )
