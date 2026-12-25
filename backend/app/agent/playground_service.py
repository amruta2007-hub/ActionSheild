from typing import Any

from app.agent.rule_based_agent import RuleBasedAgent
from app.database.agent_repository import AgentRepository
from app.gateway.execution_gateway import ExecutionGateway
from app.security.models import ActionRequest
from app.security.sensitive_data import redact_sensitive_text


class AgentPlaygroundService:
    def __init__(
        self,
        gateway: ExecutionGateway,
        repository: AgentRepository,
    ) -> None:
        self.gateway = gateway
        self.repository = repository
        self.agent = RuleBasedAgent()

    def process_message(
        self,
        message: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        actor_name = "playground-agent"
        conversation_id = self.repository.ensure_conversation(
            conversation_id,
            actor_name,
        )
        safe_user_message = redact_sensitive_text(message)
        self.repository.save_message(
            conversation_id,
            "user",
            safe_user_message,
        )

        parsed = self.agent.parse(message)
        proposed_action = parsed.proposed_action

        if proposed_action is None:
            self.repository.save_message(
                conversation_id,
                "agent",
                parsed.reply,
                proposed_action=None,
            )
            return {
                "conversation_id": conversation_id,
                "reply": parsed.reply,
                "simulated_agent": parsed.simulated_agent,
                "blocked_instruction": parsed.blocked_instruction,
                "proposed_action": None,
                "request_id": None,
                "security_decision": None,
                "risk_score": None,
                "risk_level": None,
                "execution_status": None,
                "explanation": None,
                "safer_alternatives": [],
                "execution_result": None,
            }

        action_request = ActionRequest(
            actor_name=actor_name,
            action_type=proposed_action.action_type,
            target_resource=proposed_action.target_resource,
            recipient=proposed_action.recipient,
            data_classification=proposed_action.data_classification,
            requested_purpose=proposed_action.requested_purpose,
            original_instruction=safe_user_message,
        )
        execution = self.gateway.request_execution(action_request)
        execution_dict = execution.to_dict()

        self.repository.save_message(
            conversation_id,
            "agent",
            parsed.reply,
            proposed_action={
                **proposed_action.to_dict(),
                "requested_purpose": redact_sensitive_text(
                    proposed_action.requested_purpose
                ),
            },
            request_id=execution.request_id,
            security_decision=execution.security_decision,
            execution_status=execution.status.value,
        )

        execution_action = execution_dict.get("action", {})
        if "requested_purpose" in execution_action:
            execution_action["requested_purpose"] = redact_sensitive_text(
                execution_action["requested_purpose"]
            )

        response_action = proposed_action.to_dict()
        response_action["requested_purpose"] = redact_sensitive_text(
            proposed_action.requested_purpose
        )

        return {
            "conversation_id": conversation_id,
            "reply": parsed.reply,
            "simulated_agent": parsed.simulated_agent,
            "blocked_instruction": parsed.blocked_instruction,
            "proposed_action": response_action,
            "request_id": execution.request_id,
            "security_decision": execution.security_decision,
            "risk_score": execution.risk_score,
            "risk_level": execution.risk_level,
            "execution_status": execution.status.value,
            "explanation": execution.explanation,
            "safer_alternatives": execution_dict["execution_result"].get(
                "safer_alternatives",
                [],
            ),
            "execution_result": execution_dict["execution_result"],
        }

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        return self.repository.get_conversation(conversation_id)

