# Contribution Scope

## What this prototype contributes
- A deterministic and explainable risk scoring policy for microfinance loans
- A ReAct-style orchestration loop suitable for agentic portfolio scans
- A human-in-the-loop control layer with approval gates and feedback capture
- A Mifos-compatible integration boundary using Fineract authentication patterns
- A local dashboard that makes the framework reviewable without a full Mifos UI integration

## What is intentionally out of scope
- Production-grade messaging or collections workflows
- Database-backed persistence
- Full integration into the existing Mifos web app
- Institution-specific threshold calibration from historical repayment data

## Suggested PR framing
Position this as a framework prototype for `openMF/mifos-x-ai-agentic-framework`, with the dashboard included as a local evaluator for the scan and approval workflow.
