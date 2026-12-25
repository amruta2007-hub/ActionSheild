from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from app.security.models import ActionRequest


class ExecutionStatus(str, Enum):
    EXECUTED = "EXECUTED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class ExecutionRecord:
    request_id: str = field(default_factory=lambda: str(uuid4()))
    action_request: ActionRequest = field(default_factory=ActionRequest)
    security_decision: str = "BLOCK"
    risk_score: int = 0
    risk_level: str = "LOW"
    explanation: str = ""
    status: ExecutionStatus = ExecutionStatus.BLOCKED
    result: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "status": self.status.value,
            "security_decision": self.security_decision,
            "risk_score": self.risk_score,
            "risk_level": self.risk_level,
            "explanation": self.explanation,
            "original_instruction": (
                self.action_request.original_instruction
                or "Original instruction unavailable"
            ),
            "action": {
                "actor_name": self.action_request.actor_name or self.action_request.actor,
                "action_type": self.action_request.action_type,
                "target_resource": self.action_request.target_resource,
                "recipient": self.action_request.recipient,
                "data_classification": self.action_request.data_classification,
                "requested_purpose": self.action_request.requested_purpose,
                "original_instruction": (
                    self.action_request.original_instruction
                    or "Original instruction unavailable"
                ),
            },
            "execution_result": self.result,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
