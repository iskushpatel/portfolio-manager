from __future__ import annotations

import json
from datetime import UTC, datetime

from app.config import AUDIT_LOG_PATH, DATA_DIR, FEEDBACK_PATH
from app.models import AuditEntry, FeedbackEntry


def bootstrap_storage() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not FEEDBACK_PATH.exists():
        FEEDBACK_PATH.write_text("[]", encoding="utf-8")
    if not AUDIT_LOG_PATH.exists():
        AUDIT_LOG_PATH.write_text("", encoding="utf-8")


def append_audit(entry: AuditEntry) -> None:
    with AUDIT_LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(entry.model_dump_json())
        handle.write("\n")


def read_audit(limit: int = 200) -> list[dict]:
    if not AUDIT_LOG_PATH.exists():
        return []
    with AUDIT_LOG_PATH.open("r", encoding="utf-8") as handle:
        lines = [line.strip() for line in handle.readlines() if line.strip()]
    return [json.loads(line) for line in lines[-limit:]]


def append_feedback(entry: FeedbackEntry) -> None:
    existing = read_feedback()
    existing.append(entry.model_dump(mode="json"))
    FEEDBACK_PATH.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def read_feedback() -> list[dict]:
    if not FEEDBACK_PATH.exists():
        return []
    return json.loads(FEEDBACK_PATH.read_text(encoding="utf-8"))


def utc_now() -> datetime:
    return datetime.now(UTC)
