from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agent.playground_service import AgentPlaygroundService
from app.api.routes.gateway import gateway
from app.database.agent_repository import AgentRepository


router = APIRouter(prefix="/agent", tags=["agent-playground"])
agent_service = AgentPlaygroundService(
    gateway=gateway,
    repository=AgentRepository(),
)


class AgentChatRequest(BaseModel):
    conversation_id: str | None = Field(default=None, max_length=128)
    message: str = Field(min_length=1, max_length=4000)


@router.post("/chat")
def chat_with_agent(request: AgentChatRequest) -> dict:
    return agent_service.process_message(
        request.message,
        request.conversation_id,
    )


@router.get("/conversations/{conversation_id}")
def get_agent_conversation(conversation_id: str) -> dict:
    conversation = agent_service.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conversation
