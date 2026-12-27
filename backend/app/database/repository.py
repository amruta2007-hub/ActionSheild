import json
from pathlib import Path
from typing import Any

from app.database.database import database_session, get_database_path, init_database
from app.gateway.models import ExecutionRecord, ExecutionStatus
from app.security.models import ActionRequest
from app.security.identity import resolve_actor_permissions
from app.security.sensitive_data import redact_sensitive_text


class ActionShieldRepository:
    def __init__(self, database_path: Path | None = None) -> None:
        self.database_path = (
            database_path or get_database_path()
        ).expanduser().resolve()
        init_database(self.database_path)

    def save_record(self, record: ExecutionRecord) -> None:
        request = record.action_request
        recipient = json.dumps(request.recipient) if isinstance(request.recipient, dict) else request.recipient
        recipient = redact_sensitive_text(str(recipient)) if recipient is not None else None
        target_resource = redact_sensitive_text(request.target_resource)
        requested_purpose = redact_sensitive_text(request.requested_purpose)
        explanation = redact_sensitive_text(record.explanation)
        original_instruction = redact_sensitive_text(
            record.action_request.original_instruction
        )
        permissions = json.dumps(
            list(resolve_actor_permissions(request.actor_name or request.actor))
        )
        with database_session(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO action_requests (
                    request_id, actor_name, action_type, target_resource, recipient,
                    data_classification, requested_purpose, actor_permissions,
                    security_decision, risk_score, risk_level, decision_explanation,
                    original_instruction,
                    execution_status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                    security_decision = excluded.security_decision,
                    risk_score = excluded.risk_score,
                    risk_level = excluded.risk_level,
                    decision_explanation = excluded.decision_explanation,
                    original_instruction = excluded.original_instruction,
                    execution_status = excluded.execution_status,
                    updated_at = excluded.updated_at
                """,
                (
                    record.request_id,
                    request.actor_name or request.actor,
                    request.action_type,
                    target_resource,
                    recipient,
                    request.data_classification,
                    requested_purpose,
                    permissions,
                    record.security_decision,
                    record.risk_score,
                    record.risk_level,
                    explanation,
                    original_instruction,
                    record.status.value,
                    record.created_at,
                    record.updated_at,
                ),
            )

    def add_security_decision(self, record: ExecutionRecord) -> None:
        with database_session(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO security_decisions (
                    request_id, decision, risk_score, risk_level, explanation, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    record.request_id,
                    record.security_decision,
                    record.risk_score,
                    record.risk_level,
                    redact_sensitive_text(record.explanation),
                    record.updated_at,
                ),
            )

    def create_pending_approval(self, record: ExecutionRecord) -> None:
        with database_session(self.database_path) as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO approval_requests (
                    request_id, status, created_at, updated_at
                ) VALUES (?, 'PENDING', ?, ?)
                """,
                (record.request_id, record.created_at, record.updated_at),
            )

    def resolve_approval(
        self,
        request_id: str,
        status: str,
        approver_name: str,
        timestamp: str,
    ) -> None:
        with database_session(self.database_path) as connection:
            approved_at = timestamp if status == "APPROVED" else None
            rejected_at = timestamp if status == "REJECTED" else None
            connection.execute(
                """
                UPDATE approval_requests
                SET status = ?, approver_name = ?, approved_at = ?,
                    rejected_at = ?, updated_at = ?
                WHERE request_id = ? AND status = 'PENDING'
                """,
                (
                    status,
                    approver_name,
                    approved_at,
                    rejected_at,
                    timestamp,
                    request_id,
                ),
            )

    def add_audit(
        self,
        record: ExecutionRecord,
        event_type: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        request = record.action_request
        safe_details = {
            key: redact_sensitive_text(str(value)) if isinstance(value, str) else value
            for key, value in (details or {}).items()
        }
        with database_session(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO audit_logs (
                    request_id, event_type, actor_name, action_type, target_resource,
                    security_decision, risk_score, risk_level, execution_status,
                    details, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.request_id,
                    event_type,
                    request.actor_name or request.actor,
                    request.action_type,
                    request.target_resource,
                    record.security_decision,
                    record.risk_score,
                    record.risk_level,
                    record.status.value,
                    json.dumps(safe_details),
                    record.updated_at,
                ),
            )

    def get_record(self, request_id: str) -> ExecutionRecord | None:
        with database_session(self.database_path) as connection:
            row = connection.execute(
                "SELECT * FROM action_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        if row is None:
            return None
        return self._record_from_row(row)

    def list_records(self) -> list[ExecutionRecord]:
        with database_session(self.database_path) as connection:
            rows = connection.execute(
                "SELECT * FROM action_requests ORDER BY created_at DESC"
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    def list_pending_approvals(self) -> list[dict[str, Any]]:
        with database_session(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT ar.*, a.actor_name, a.action_type, a.target_resource,
                       a.recipient, a.data_classification,
                       a.security_decision, a.risk_score, a.risk_level,
                       a.decision_explanation, a.original_instruction,
                       a.created_at AS requested_at
                FROM approval_requests ar
                JOIN action_requests a ON a.request_id = ar.request_id
                WHERE ar.status = 'PENDING'
                ORDER BY ar.created_at DESC
                """
            ).fetchall()
        approvals = []
        for row in rows:
            approval = dict(row)
            approval["original_instruction"] = (
                approval.get("original_instruction")
                or "Original instruction unavailable"
            )
            if approval.get("recipient"):
                try:
                    approval["recipient"] = json.loads(approval["recipient"])
                except json.JSONDecodeError:
                    pass
            approvals.append(approval)
        return approvals

    def list_audit_logs(self) -> list[dict[str, Any]]:
        with database_session(self.database_path) as connection:
            rows = connection.execute(
                "SELECT * FROM audit_logs ORDER BY created_at DESC, audit_id DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def approval_status(self, request_id: str) -> str | None:
        with database_session(self.database_path) as connection:
            row = connection.execute(
                "SELECT status FROM approval_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        return row["status"] if row else None

    def load_pending_records(self) -> list[ExecutionRecord]:
        with database_session(self.database_path) as connection:
            rows = connection.execute(
                """
                SELECT a.* FROM action_requests a
                JOIN approval_requests p ON p.request_id = a.request_id
                WHERE p.status = 'PENDING'
                  AND a.execution_status = 'PENDING_APPROVAL'
                ORDER BY a.created_at DESC
                """
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    def _record_from_row(self, row: Any) -> ExecutionRecord:
        permissions_data = json.loads(row["actor_permissions"] or "[]")
        actor_permissions = (
            permissions_data if isinstance(permissions_data, list) else []
        )
        recipient: str | dict[str, Any] | None = row["recipient"]
        if recipient:
            try:
                recipient = json.loads(recipient)
            except json.JSONDecodeError:
                pass
        request = ActionRequest(
            actor_name=row["actor_name"],
            actor=row["actor_name"],
            action_type=row["action_type"],
            target_resource=row["target_resource"],
            recipient=recipient,
            data_classification=row["data_classification"],
            requested_purpose=row["requested_purpose"] or "",
            actor_permissions=actor_permissions,
            original_instruction=(
                row["original_instruction"]
                if "original_instruction" in row.keys()
                and row["original_instruction"]
                else ""
            ),
        )
        return ExecutionRecord(
            request_id=row["request_id"],
            action_request=request,
            security_decision=row["security_decision"],
            risk_score=row["risk_score"],
            risk_level=row["risk_level"],
            explanation=row["decision_explanation"],
            status=ExecutionStatus(row["execution_status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
