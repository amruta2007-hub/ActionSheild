import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.database.database import database_session, get_database_path, init_database
from app.security.sensitive_data import redact_sensitive_text


class AgentRepository:
    def __init__(self, database_path: Path | None = None) -> None:
        self.database_path = (
            database_path or get_database_path()
        ).expanduser().resolve()
        init_database(self.database_path)

    def ensure_conversation(
        self,
        conversation_id: str | None,
        actor_name: str,
    ) -> str:
        conversation_id = conversation_id or str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with database_session(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO agent_conversations (
                    conversation_id, actor_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET
                    updated_at = excluded.updated_at
                """,
                (conversation_id, actor_name, now, now),
            )
        return conversation_id

    def save_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        proposed_action: dict[str, Any] | None = None,
        request_id: str | None = None,
        security_decision: str | None = None,
        execution_status: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        safe_content = redact_sensitive_text(content)
        safe_action = None
        if proposed_action:
            safe_action = {
                key: redact_sensitive_text(str(value))
                if isinstance(value, str)
                else value
                for key, value in proposed_action.items()
            }
        with database_session(self.database_path) as connection:
            connection.execute(
                """
                INSERT INTO agent_messages (
                    conversation_id, role, content, proposed_action, request_id,
                    security_decision, execution_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    safe_content,
                    json.dumps(safe_action) if safe_action else None,
                    request_id,
                    security_decision,
                    execution_status,
                    now,
                ),
            )
            connection.execute(
                """
                UPDATE agent_conversations
                SET updated_at = ?
                WHERE conversation_id = ?
                """,
                (now, conversation_id),
            )

    def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        with database_session(self.database_path) as connection:
            conversation = connection.execute(
                """
                SELECT conversation_id, actor_name, created_at, updated_at
                FROM agent_conversations
                WHERE conversation_id = ?
                """,
                (conversation_id,),
            ).fetchone()
            if conversation is None:
                return None
            messages = connection.execute(
                """
                SELECT message_id, conversation_id, role, content,
                       proposed_action, request_id, security_decision,
                       execution_status, created_at
                FROM agent_messages
                WHERE conversation_id = ?
                ORDER BY message_id ASC
                """,
                (conversation_id,),
            ).fetchall()

        result = dict(conversation)
        result["messages"] = []
        for row in messages:
            message = dict(row)
            if message["proposed_action"]:
                message["proposed_action"] = json.loads(message["proposed_action"])
            result["messages"].append(message)
        return result
