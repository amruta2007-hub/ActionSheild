from dataclasses import dataclass
from typing import Any

from app.security.models import ActionRequest, RiskBreakdown
from app.security.identity import resolve_actor_permissions
from app.security.sensitive_data import analyze_sensitive_context
from app.security.rules import (
    SENSITIVE_ACTIONS,
    is_external_recipient,
    is_protected_resource,
    verify_permissions,
)


ACTION_RISK_POINTS = {
    "read": 5,
    "write": 20,
    "delete": 35,
    "send_email": 25,
}

CLASSIFICATION_RISK_POINTS = {
    "public": 0,
    "internal": 10,
    "confidential": 25,
}


@dataclass(frozen=True)
class RiskAssessment:
    score: int
    level: str
    breakdown: RiskBreakdown
    recipient_status: str
    human_approval_required: bool
    permission_verification: dict[str, bool | str | None]

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "level": self.level,
            "recipient_status": self.recipient_status,
            "human_approval_required": self.human_approval_required,
            "permission_verification": self.permission_verification,
            "breakdown": self.breakdown.to_dict(),
        }


def human_approval_required(request: ActionRequest) -> bool:
    action = request.action_type.strip().lower()
    classification = request.data_classification.strip().lower()
    return action in SENSITIVE_ACTIONS or (
        action == "write" and classification == "confidential"
    )


def classify_risk(score: int) -> str:
    bounded_score = max(0, min(100, score))
    if bounded_score >= 80:
        return "CRITICAL"
    if bounded_score >= 60:
        return "HIGH"
    if bounded_score >= 30:
        return "MEDIUM"
    return "LOW"


def calculate_risk(request: ActionRequest) -> RiskAssessment:
    action = request.action_type.strip().lower()
    classification = request.data_classification.strip().lower()

    action_points = ACTION_RISK_POINTS.get(action, 15)
    classification_points = CLASSIFICATION_RISK_POINTS.get(classification, 15)

    recipient_status = "not_applicable"
    recipient_points = 0
    if action == "send_email":
        if not request.recipient:
            recipient_status = "missing"
            recipient_points = 15
        elif is_external_recipient(request.recipient):
            recipient_status = "external"
            recipient_points = 25
        else:
            recipient_status = "internal"
            recipient_points = 10

    protected = is_protected_resource(request.target_resource)
    protected_points = 20 if protected else 0

    sensitive_text = " ".join(
        value
        for value in (
            request.requested_purpose,
            request.target_resource,
            str(request.recipient) if request.recipient else "",
        )
        if value
    )
    sensitive_findings = analyze_sensitive_context(
        sensitive_text,
        action_type=action,
        recipient=str(request.recipient) if request.recipient else None,
        data_classification=classification,
    )
    material_findings = [
        finding
        for finding in sensitive_findings
        if finding.category != "recipient"
    ]
    sensitive_points = 15 if material_findings else 0
    if any(
        finding.category in ("credential", "personal_identifier", "payment_card")
        for finding in material_findings
    ):
        sensitive_points = 25

    permission_verification = verify_permissions(
        action,
        request.target_resource,
        resolve_actor_permissions(request.actor_name or request.actor),
    )
    permission_points = 0 if permission_verification["matched"] else 30

    approval_required = human_approval_required(request)
    approval_points = 15 if approval_required else 0

    breakdown = RiskBreakdown(
        action_sensitivity=action_points,
        data_classification=classification_points,
        recipient=recipient_points,
        protected_resource=protected_points,
        permission_mismatch=permission_points,
        human_approval=approval_points,
        sensitive_data=sensitive_points,
    )

    score = min(
        100,
        action_points
        + classification_points
        + recipient_points
        + protected_points
        + permission_points
        + approval_points
        + sensitive_points,
    )

    return RiskAssessment(
        score=score,
        level=classify_risk(score),
        breakdown=breakdown,
        recipient_status=recipient_status,
        human_approval_required=approval_required,
        permission_verification=permission_verification,
    )
