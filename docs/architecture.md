# Architecture Notes

## Purpose
This repository is structured as a prototype framework contribution for Mifos-style loan portfolio monitoring. The goal is to make the core research ideas easy to review independently from the demo surface.

## Layout
- `app/`: backend implementation
- `app/agent.py`: ReAct-style orchestration loop
- `app/risk.py`: deterministic six-factor scoring model
- `app/mifos_client.py`: Mifos X API adapter
- `app/mock_data.py`: reviewer-friendly mock portfolio with all four risk tiers
- `app/api.py`: FastAPI endpoints for scans, approvals, audit, and feedback
- `data/`: local JSON/JSONL persistence for audit and feedback
- `docs/`: architecture and contribution notes
- `tests/`: lightweight policy and scoring tests
- `index.html`: standalone dashboard for local demo review

## Review emphasis
Reviewers can focus on three layers:

1. Scoring policy
The deterministic model encodes microfinance portfolio heuristics directly and exposes per-factor explanations for every score.

2. Agent policy
The LangGraph flow performs a full scan in one pass: fetch, score, route action, and summarize. Critical loans are always escalated.

3. Governance surface
Every step produces plain-English reasoning and tool-level audit data. Human approvals are persisted for later policy tuning.
