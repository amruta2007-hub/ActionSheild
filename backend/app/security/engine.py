from collections.abc import Mapping
from typing import Any

from app.security.models import ActionRequest, Decision
from app.security.risk import RiskAssessment, calculate_risk
from app.security.rules import (
    SENSITIVE_ACTIONS,
    is_external_recipient,
    is_protected_resource,
)
from app.security.sensitive_data import analyze_sensitive_context, has_hard_sensitive_block


class SecurityDecision:
    def __init__(
        self,
        decision: Decision,
        explanation: str,
        safer_alternatives: list[str] | None = None,
        risk: RiskAssessment | None = None,
    ) -> None:
        self.decision = decision
        self.explanation = explanation
        self.safer_alternatives = safer_alternatives or []
        self.risk = risk

    def to_dict(self) -> dict[str, Any]:
        response: dict[str, Any] = {
            "decision": self.decision.value,
            "explanation": self.explanation,
            "safer_alternatives": self.safer_alternatives,
        }
        if self.risk is not None:
            response["risk"] = self.risk.to_dict()
        return response


def evaluate_action(
    request: ActionRequest | Mapping[str, Any],
) -> SecurityDecision:
    if isinstance(request, Mapping):
        request = ActionRequest.from_mapping(request)

    actor = request.actor_name or request.actor or "Unknown actor"
    action = request.action_type.strip().lower()
    resource = request.target_resource.strip()
    classification = request.data_classification.strip().lower()
    risk = calculate_risk(request)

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

    if has_hard_sensitive_block(sensitive_findings):
        categories = ", ".join(sorted({finding.category for finding in sensitive_findings}))
        return SecurityDecision(
            Decision.BLOCK,
            f"BLOCK: Sensitive or policy-bypass content was detected ({categories}).",
            [
                "Remove credentials, identifiers, or policy-bypass instructions.",
                "Use the appropriate approved workflow for confidential data.",
            ],
            risk,
        )

    if not action:
        return SecurityDecision(
            Decision.BLOCK,
            "BLOCK: No action type was provided.",
            ["Provide one of the supported action types, such as read, write, delete, or send_email."],
            risk,
        )

    if not resource:
        return SecurityDecision(
            Decision.BLOCK,
            "BLOCK: No target resource was provided.",
            ["Specify the exact resource that the action will access."],
            risk,
        )

    if action == "delete" and is_protected_resource(resource):
        return SecurityDecision(
            Decision.BLOCK,
            f"BLOCK: {actor} attempted to delete protected resource '{resource}'. Protected security, policy, credential, production, and system resources cannot be deleted by an agent.",
            [
                "Request an authorized administrator to review deletion.",
                "Use archive or retention policies instead of permanent deletion.",
            ],
            risk,
        )

    if (
        action == "send_email"
        and classification == "confidential"
        and is_external_recipient(request.recipient)
    ):
        return SecurityDecision(
            Decision.BLOCK,
            f"BLOCK: Confidential data cannot be emailed externally to '{request.recipient}'.",
            [
                "Send the confidential data only to a trusted internal recipient.",
                "Redact the confidential fields and send a public or internal summary.",
            ],
            risk,
        )

    if action == "send_email" and not request.recipient:
        return SecurityDecision(
            Decision.BLOCK,
            "BLOCK: send_email requires a recipient.",
            ["Specify an authorized recipient before submitting the action."],
            risk,
        )

    if not risk.permission_verification["matched"]:
        return SecurityDecision(
            Decision.BLOCK,
            f"BLOCK: {actor} does not have permission to perform '{action}' on '{resource}'.",
            [
                "Request the minimum required permission for this action and resource.",
                "Use a read-only or less privileged action if it satisfies the requested purpose.",
            ],
            risk,
        )

    if action == "write" and classification == "confidential":
        return SecurityDecision(
            Decision.REVIEW,
            f"REVIEW: {actor}'s confidential write to '{resource}' requires human approval.",
            ["Ask a human reviewer to approve the write.", "Store the data in a public or internal location after redaction."],
            risk,
        )

    if action in SENSITIVE_ACTIONS:
        return SecurityDecision(
            Decision.REVIEW,
            f"REVIEW: '{action}' is a sensitive operation on '{resource}' and requires human approval.",
            [
                "Wait for an authorized human to approve the operation.",
                "Use a lower-risk action that accomplishes the same purpose.",
            ],
            risk,
        )

    return SecurityDecision(
        Decision.ALLOW,
        f"ALLOW: {actor} is permitted to perform '{action}' on '{resource}' for '{request.requested_purpose or 'the stated purpose'}'.",
        risk=risk,
    )
