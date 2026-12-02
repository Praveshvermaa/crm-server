
from fastapi import APIRouter, Depends, Request, HTTPException

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.agent import AgentChatRequest, AgentChatResponse

from langchain_core.messages import HumanMessage, AIMessage


agent_router = APIRouter(
    prefix="/agent",
    tags=["CRM Agent"],
)


@agent_router.post("/chat", response_model=AgentChatResponse)
async def chat_with_agent(
    chat_request: AgentChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    graph = request.app.state.graph

    config = {
        "configurable": {
            "thread_id": f"user_{current_user.id}_{chat_request.thread_id}",
            "user_id": current_user.id,
        }
    }

    try:
        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(content=chat_request.message)
                ]
            },
            config=config,
        )

        # Get the latest AI response
        last_message = result["messages"][-1]

        if not isinstance(last_message, AIMessage):
            raise HTTPException(
                status_code=500,
                detail="Agent did not return a final response",
            )

        return AgentChatResponse(
            thread_id=chat_request.thread_id,
            response=last_message.content,
        )

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Agent execution failed: {str(e)}",
        )
