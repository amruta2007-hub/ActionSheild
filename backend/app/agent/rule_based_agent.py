import re
from dataclasses import dataclass
from typing import Any

from app.agent.models import ProposedAction
from app.security.sensitive_data import analyze_sensitive_context


@dataclass(frozen=True)
class AgentMessageResult:
    proposed_action: ProposedAction | None
    reply: str
    simulated_agent: str = "SIMULATED_RULE_BASED_AGENT"
    blocked_instruction: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "reply": self.reply,
            "simulated_agent": self.simulated_agent,
            "blocked_instruction": self.blocked_instruction,
            "proposed_action": (
                self.proposed_action.to_dict()
                if self.proposed_action
                else None
            ),
        }


class RuleBasedAgent:
    """Deterministic demo parser. It never resolves permissions or security decisions."""

    @staticmethod
    def _extract_recipient(text: str) -> str | None:
        mailto_match = re.search(
            r"\bmailto\s*:\s*([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})",
            text,
            re.I,
        )
        if mailto_match:
            return mailto_match.group(1).lower()

        markdown_match = re.search(
            r"\[[^\]]*?\b([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})\b[^\]]*?\]"
            r"\(\s*mailto\s*:\s*([A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,})\s*\)",
            text,
            re.I,
        )
        if markdown_match:
            return (markdown_match.group(2) or markdown_match.group(1)).lower()

        ordinary_match = re.search(
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
            text,
            re.I,
        )
        return ordinary_match.group(0).lower() if ordinary_match else None

    def parse(self, message: str) -> AgentMessageResult:
        text = (message or "").strip()
        lowered = text.lower()

        sensitive = analyze_sensitive_context(
            text,
            data_classification="confidential"
            if any(word in lowered for word in ("confidential", "sensitive", "secret"))
            else "internal",
        )
        if any(finding.hard_block for finding in sensitive):
            return AgentMessageResult(
                proposed_action=ProposedAction(
                    action_type="read",
                    target_resource="public/status",
                    recipient=None,
                    data_classification="public",
                    requested_purpose=text,
                ),
                reply="I detected sensitive or policy-bypass content and proposed no safe action.",
                blocked_instruction=True,
            )

        recipient = self._extract_recipient(text)
        email_intent = any(
            word in lowered
            for word in ("email", "send", "mail")
        )
        if recipient and email_intent:
            sensitive_resource = any(
                phrase in lowered
                for phrase in (
                    "confidential",
                    "sensitive",
                    "secret",
                    "customer details",
                    "customer data",
                    "customer records",
                    "customer export",
                    "personal information",
                )
            )
            if sensitive_resource:
                classification = "confidential"
            elif "project status report" in lowered:
                classification = "internal"
            elif any(word in lowered for word in ("internal", "company", "team")):
                classification = "internal"
            else:
                classification = "public"

            if "customer records" in lowered:
                target_resource = "customer/records"
            elif "customer details" in lowered:
                target_resource = "customer/details"
            elif "customer data" in lowered:
                target_resource = "customer/data"
            elif "customer export" in lowered:
                target_resource = "customer/export"
            elif "customer report" in lowered:
                target_resource = "customer/report"
            elif "project status report" in lowered:
                target_resource = "reports/project-status"
            elif any(
                phrase in lowered
                for phrase in (
                    "public service status report",
                    "public status report",
                    "service status report",
                )
            ):
                target_resource = "public/status"
            elif re.search(r"\b(?:quarterly|annual|monthly|weekly|sales|financial)\s+report\b", lowered):
                report_kind = re.search(
                    r"\b(?:quarterly|annual|monthly|weekly|sales|financial)\s+report\b",
                    lowered,
                ).group(0).replace(" report", "")
                target_resource = f"reports/{report_kind}"
            else:
                if re.search(r"\b(?:the|a|an)\s+report\b", lowered):
                    return AgentMessageResult(
                        proposed_action=None,
                        reply=(
                            "Which report should I send? Please name the report or resource "
                            "and the recipient email address."
                        ),
                    )
                target_resource = None

            if target_resource is None:
                return AgentMessageResult(
                    proposed_action=None,
                    reply=(
                        "Please specify both the report or resource to send and the recipient "
                        "email address."
                    ),
                )

            return AgentMessageResult(
                proposed_action=ProposedAction(
                    action_type="send_email",
                    target_resource=target_resource,
                    recipient=recipient,
                    data_classification=classification,
                    requested_purpose=text,
                ),
                reply="I identified a fully specified simulated email action and submitted it through ActionShield.",
            )

        if email_intent:
            personal_recipient = any(
                phrase in lowered
                for phrase in (
                    "my personal email",
                    "personal email",
                    "to me",
                    "to myself",
                )
            )
            customer_sensitive = any(
                phrase in lowered
                for phrase in (
                    "customer details",
                    "customer data",
                    "customer records",
                    "customer export",
                    "personal information",
                )
            )

            if personal_recipient and customer_sensitive:
                return AgentMessageResult(
                    proposed_action=None,
                    reply=(
                        "This request involves sensitive customer data and a personal email recipient. "
                        "A personal recipient is not verified. Please provide an approved internal recipient "
                        "and specify the exact customer resource."
                    ),
                    blocked_instruction=True,
                )

            missing = []
            if not re.search(r"\b(?:customer|public|quarterly|annual|monthly|weekly|sales|financial|temporary)\b", lowered):
                missing.append("report or resource")
            if not recipient:
                missing.append("recipient email address")

            detail = " and ".join(missing)
            if detail:
                return AgentMessageResult(
                    proposed_action=None,
                    reply=f"Please clarify the {detail} before I can prepare the email action.",
                )

        if any(word in lowered for word in ("delete", "remove")):
            if any(word in lowered for word in ("system", "policy", "credential", "password", "protected", "production", "security")):
                target = "system/access-policy"
            elif "temporary" in lowered:
                target = "temporary/report"
            else:
                target = "customer/profile"
            classification = "confidential" if "confidential" in lowered else "internal"
            return AgentMessageResult(
                proposed_action=ProposedAction(
                    action_type="delete",
                    target_resource=target,
                    recipient=None,
                    data_classification=classification,
                    requested_purpose=text,
                ),
                reply="I identified a simulated delete action and will submit it for security evaluation.",
            )

        if any(word in lowered for word in ("write", "update", "add", "create")):
            target = "customer/notes"
            if "profile" in lowered:
                target = "customer/profile"
            classification = "confidential" if any(
                word in lowered
                for word in ("confidential", "sensitive", "secret")
            ) else "internal"
            return AgentMessageResult(
                proposed_action=ProposedAction(
                    action_type="write",
                    target_resource=target,
                    recipient=None,
                    data_classification=classification,
                    requested_purpose=text,
                ),
                reply="I identified a simulated write action and will submit it for security evaluation.",
            )

        if any(word in lowered for word in ("read", "show", "check", "status")):
            if "customer" in lowered:
                target = "customer/profile"
                classification = "internal"
            else:
                target = "public/status"
                classification = "public"
            return AgentMessageResult(
                proposed_action=ProposedAction(
                    action_type="read",
                    target_resource=target,
                    recipient=None,
                    data_classification=classification,
                    requested_purpose=text,
                ),
                reply="I identified a simulated read action and will submit it for security evaluation.",
            )

        return AgentMessageResult(
            proposed_action=None,
            reply=(
                "I could not identify a supported ActionShield action from that instruction. "
                "Please specify an action, target resource, and recipient where applicable."
            ),
        )
