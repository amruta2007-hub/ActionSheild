from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping


class Decision(str, Enum):
    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    BLOCK = "BLOCK"


@dataclass(frozen=True)
class RiskBreakdown:
    action_sensitivity: int
    data_classification: int
    recipient: int
    protected_resource: int
    permission_mismatch: int
    human_approval: int
    sensitive_data: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "action_sensitivity": self.action_sensitivity,
            "data_classification": self.data_classification,
            "recipient": self.recipient,
            "protected_resource": self.protected_resource,
            "permission_mismatch": self.permission_mismatch,
            "human_approval": self.human_approval,
            "sensitive_data": self.sensitive_data,
        }


@dataclass(frozen=True)
class PermissionVerification:
    matched: bool
    action_allowed: bool
    resource_allowed: bool
    matched_permission: str | None
    explanation: str

    def to_dict(self) -> dict[str, bool | str | None]:
        return {
            "matched": self.matched,
            "action_allowed": self.action_allowed,
            "resource_allowed": self.resource_allowed,
            "matched_permission": self.matched_permission,
            "explanation": self.explanation,
        }


@dataclass(frozen=True)
class ActionRequest:
    actor_name: str = ""
    action_type: str = ""
    target_resource: str = ""
    recipient: str | Mapping[str, Any] | None = None
    data_classification: str = "internal"
    requested_purpose: str = ""
    # Deprecated compatibility field. Permission data is never read by the engine.
    actor_permissions: list[str] | tuple[str, ...] | list[Mapping[str, Any]] = field(
        default_factory=list
    )
    actor: str = ""
    sensitive_findings: list[dict[str, Any]] = field(default_factory=list)
    original_instruction: str = ""

    def __post_init__(self) -> None:
        if not self.actor_name and self.actor:
            object.__setattr__(self, "actor_name", self.actor)
        if not self.actor and self.actor_name:
            object.__setattr__(self, "actor", self.actor_name)

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "ActionRequest":
        return cls(
            actor_name=str(data.get("actor_name") or data.get("actor") or ""),
            actor=str(data.get("actor") or data.get("actor_name") or ""),
            action_type=str(data.get("action_type") or data.get("action") or "").strip().lower(),
            target_resource=str(
                data.get("target_resource")
                or data.get("resource")
                or data.get("target")
                or ""
            ),
            recipient=data.get("recipient"),
            data_classification=str(
                data.get("data_classification")
                or data.get("classification")
                or "internal"
            ).strip().lower(),
            requested_purpose=str(data.get("requested_purpose") or data.get("purpose") or ""),
            actor_permissions=[],
            sensitive_findings=[
                item
                for item in (data.get("sensitive_findings") or [])
                if isinstance(item, dict)
            ],
            original_instruction=str(
                data.get("original_instruction")
                or ""
            ),
        )
