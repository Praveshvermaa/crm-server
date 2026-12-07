
from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)
    thread_id: str = Field(min_length=1, max_length=100)


class AgentChatResponse(BaseModel):
    thread_id: str
    status: Literal["completed", "approval_required"]
    response: str | None = None
    pending_approval: dict[str, Any] | None = None

class AgentApprovalRequest(BaseModel):
    thread_id: str = Field(min_length=1, max_length=100)
    approved: bool