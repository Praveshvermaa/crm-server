
from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=5000,
    )
    thread_id: str = Field(
        min_length=1,
        max_length=100,
    )


class AgentChatResponse(BaseModel):
    thread_id: str
    response: str
