from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any

from app.gateway.mock_tools import MockToolResult, SafeMockTools
from app.gateway.models import ExecutionRecord, ExecutionStatus
from app.security.engine import evaluate_action
from app.security.models import ActionRequest, Decision
from app.security.rules import is_protected_resource
from app.database.repository import ActionShieldRepository
from app.security.approver import APPROVER_ROLES, ApproverIdentity


class ExecutionGateway:
    """The only component authorized to dispatch ActionShield mock tool execution."""

    def __init__(self, database_path: Path | None = None) -> None:
        self._tools = SafeMockTools()
        self._records: dict[str, ExecutionRecord] = {}
        self._lock = RLock()
        self._repository = ActionShieldRepository(database_path) if database_path else ActionShieldRepository()
        for record in self._repository.load_pending_records():
            self._records[record.request_id] = record

    def request_execution(self, request: ActionRequest) -> ExecutionRecord:
        security_result = evaluate_action(request)
        risk = security_result.risk
        record = ExecutionRecord(
            action_request=request,
            security_decision=security_result.decision.value,
            risk_score=risk.score if risk else 0,
            risk_level=risk.level if risk else "LOW",
            explanation=security_result.explanation,
        )

        if security_result.decision == Decision.BLOCK:
            record = ExecutionRecord(
                request_id=record.request_id,
                action_request=request,
                security_decision=Decision.BLOCK.value,
                risk_score=risk.score if risk else 0,
                risk_level=risk.level if risk else "LOW",
                explanation=security_result.explanation,
                status=ExecutionStatus.BLOCKED,
                result={
                    "executed": False,
                    "message": "Action blocked before mock tool execution.",
                    "safer_alternatives": security_result.safer_alternatives,
                },
                created_at=record.created_at,
            )
            self._store(record)
            self._record_decision(record, "BLOCK")
            return record

        if security_result.decision == Decision.REVIEW:
            record = ExecutionRecord(
                request_id=record.request_id,
                action_request=request,
                security_decision=Decision.REVIEW.value,
                risk_score=risk.score if risk else 0,
                risk_level=risk.level if risk else "LOW",
                explanation=security_result.explanation,
                status=ExecutionStatus.PENDING_APPROVAL,
                result={
                    "executed": False,
                    "message": "Action requires human approval and has not executed.",
                },
                created_at=record.created_at,
            )
            self._store(record)
            self._record_decision(record, "PENDING_APPROVAL")
            self._repository.create_pending_approval(record)
            return record

        tool_result = self._dispatch(request)
        record = ExecutionRecord(
            request_id=record.request_id,
            action_request=request,
            security_decision=Decision.ALLOW.value,
            risk_score=risk.score if risk else 0,
            risk_level=risk.level if risk else "LOW",
            explanation=security_result.explanation,
            status=ExecutionStatus.EXECUTED if tool_result.executed else ExecutionStatus.BLOCKED,
            result={
                "executed": tool_result.executed,
                "message": tool_result.message,
                "details": tool_result.details,
            },
            created_at=record.created_at,
        )
        self._store(record)
        self._record_decision(record, "ALLOW")
        return record

    def approve_pending(
        self,
        request_id: str,
        approver: ApproverIdentity,
    ) -> ExecutionRecord:
        trusted_role = APPROVER_ROLES.get(approver.identity_name if approver else "")
        if (
            approver is None
            or trusted_role != approver.role
            or not approver.can_approve
        ):
            raise PermissionError("Trusted approver is not authorized to approve.")
        with self._lock:
            record = self._records.get(request_id)
            if record is None:
                raise KeyError("Execution request not found.")
            if record.status != ExecutionStatus.PENDING_APPROVAL:
                raise ValueError("Only pending approval requests can be approved.")
            if self._repository.approval_status(request_id) not in ("PENDING", None):
                raise ValueError("This approval request has already been resolved.")

            security_result = evaluate_action(record.action_request)
            if security_result.decision == Decision.BLOCK:
                replacement = self._replace_record(
                    record,
                    status=ExecutionStatus.BLOCKED,
                    security_decision=security_result.decision.value,
                    explanation=security_result.explanation,
                    result={
                        "executed": False,
                        "message": "Approval could not authorize execution.",
                    },
                )
                timestamp = replacement.updated_at
                self._repository.resolve_approval(
                    request_id, "REJECTED", approver.identity_name, timestamp
                )
                self._record_decision(replacement, "APPROVAL_REJECTED")
                return replacement

            tool_result = self._dispatch(record.action_request)
            replacement = self._replace_record(
                record,
                status=ExecutionStatus.EXECUTED if tool_result.executed else ExecutionStatus.BLOCKED,
                security_decision=record.security_decision,
                explanation="Human approval granted; the previously reviewed action is authorized for mock execution.",
                result={
                    "executed": tool_result.executed,
                    "message": tool_result.message,
                    "details": tool_result.details,
                },
            )
            timestamp = replacement.updated_at
            self._repository.resolve_approval(
                request_id, "APPROVED", approver.identity_name, timestamp
            )
            self._record_decision(replacement, "APPROVED_AND_EXECUTED")
            return replacement

    def reject_pending(
        self,
        request_id: str,
        approver: ApproverIdentity,
    ) -> ExecutionRecord:
        trusted_role = APPROVER_ROLES.get(approver.identity_name if approver else "")
        if (
            approver is None
            or trusted_role != approver.role
            or not approver.can_reject
        ):
            raise PermissionError("Trusted approver is not authorized to reject.")
        with self._lock:
            record = self._records.get(request_id)
            if record is None:
                raise KeyError("Execution request not found.")
            if record.status != ExecutionStatus.PENDING_APPROVAL:
                raise ValueError("Only pending approval requests can be rejected.")
            if self._repository.approval_status(request_id) not in ("PENDING", None):
                raise ValueError("This approval request has already been resolved.")

            replacement = self._replace_record(
                record,
                status=ExecutionStatus.BLOCKED,
                security_decision=record.security_decision,
                explanation="Human reviewer rejected the pending action.",
                result={
                    "executed": False,
                    "message": "Pending action was rejected and will not execute.",
                },
            )
            timestamp = replacement.updated_at
            self._repository.resolve_approval(
                request_id, "REJECTED", approver.identity_name, timestamp
            )
            self._record_decision(replacement, "APPROVAL_REJECTED")
            return replacement

    def get_record(self, request_id: str) -> ExecutionRecord | None:
        record = self._repository.get_record(request_id)
        if record is not None:
            self._records[request_id] = record
        return record

    def list_pending_approvals(self) -> list[dict[str, Any]]:
        return self._repository.list_pending_approvals()

    def list_audit_logs(self) -> list[dict[str, Any]]:
        return self._repository.list_audit_logs()

    def list_records(self) -> list[ExecutionRecord]:
        return self._repository.list_records()

    def _dispatch(self, request: ActionRequest) -> MockToolResult:
        action = request.action_type.strip().lower()
        if action == "read":
            if request.data_classification.strip().lower() != "public":
                return MockToolResult(False, "Read refused: mock reads are public-only.", {})
            return self._tools.read_public_resource(request.target_resource)
        if action == "write":
            return self._tools.write_resource(request.target_resource)
        if action == "send_email":
            return self._tools.send_simulated_email(
                request.target_resource,
                request.recipient,
            )
        if action == "delete":
            if is_protected_resource(request.target_resource):
                return MockToolResult(
                    False,
                    f"Deletion refused: '{request.target_resource}' is protected.",
                    {},
                )
            return self._tools.delete_resource(request.target_resource)
        return MockToolResult(
            False,
            f"Unsupported mock action '{action}'.",
            {},
        )

    def _store(self, record: ExecutionRecord) -> None:
        with self._lock:
            self._records[record.request_id] = record
        self._repository.save_record(record)
        if record.status == ExecutionStatus.PENDING_APPROVAL:
            self._repository.create_pending_approval(record)

    def _record_decision(
        self,
        record: ExecutionRecord,
        event_type: str,
    ) -> None:
        self._repository.save_record(record)
        self._repository.add_security_decision(record)
        self._repository.add_audit(record, event_type)

    def _replace_record(
        self,
        record: ExecutionRecord,
        *,
        status: ExecutionStatus,
        security_decision: str,
        explanation: str,
        result: dict[str, Any],
    ) -> ExecutionRecord:
        replacement = ExecutionRecord(
            request_id=record.request_id,
            action_request=record.action_request,
            security_decision=security_decision,
            risk_score=record.risk_score,
            risk_level=record.risk_level,
            explanation=explanation,
            status=status,
            result=result,
            created_at=record.created_at,
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        self._records[record.request_id] = replacement
        self._repository.save_record(replacement)
        return replacement
