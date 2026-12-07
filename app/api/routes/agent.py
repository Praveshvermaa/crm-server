
from fastapi import APIRouter, Depends, Request, HTTPException
import logging
import time

logger = logging.getLogger(__name__)

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.agent import (
    AgentChatRequest,
    AgentChatResponse,
    AgentApprovalRequest,
)

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.types import Command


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
        logger.info(
          "Agent request | user_id=%s | thread_id=%s | message=%s",
           current_user.id,
           chat_request.thread_id,
           chat_request.message,
        )
        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(content=chat_request.message)
                ]
            },
            config=config,
        )
        logger.info(
          "Agent execution completed | user_id=%s | thread_id=%s",      
    current_user.id,      
    chat_request.thread_id        ,
)

        logger.info(      
    "Agent returned %d messages"      ,
    len(result.get("messages",         [])),
)
        # Check whether the graph paused for approval
        interrupts = result.get("__interrupt__", [])


        if interrupts:
         logger.info(
        "HITL APPROVAL REQUESTED | user_id=%s | thread_id=%s | "
        "interrupt_count=%d | actions=%s",
        current_user.id,
        chat_request.thread_id,
        len(interrupts),
        [
            item.value.get("action")
            for item in interrupts
            if isinstance(item.value, dict)
        ],
    )

        if interrupts:
            return AgentChatResponse(
                thread_id=chat_request.thread_id,
                status="approval_required",
                pending_approval=interrupts[0].value,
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
            status="completed",
            response=last_message.content,
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Agent execution failed")

        raise HTTPException(
        status_code=500,
        detail=f"Agent execution failed: {str(e)}",
        )


@agent_router.post("/approval", response_model=AgentChatResponse)
async def handle_approval(
    approval_request: AgentApprovalRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
):
    graph = request.app.state.graph

    config = {
        "configurable": {
            "thread_id": f"user_{current_user.id}_{approval_request.thread_id}",
            "user_id": current_user.id,
        }
    }

    try:
        logger.info(
    "HITL DECISION | user_id=%s | thread_id=%s | decision=%s",
    current_user.id,
    approval_request.thread_id,
    "APPROVED" if approval_request.approved else "REJECTED",
)

        start_time = time.perf_counter()
        result = await graph.ainvoke(
            Command(resume=approval_request.approved),
            config=config,
        )
        logger.info(
    "HITL RESUMED | user_id=%s | thread_id=%s | duration=%.2fs",
    current_user.id,
    approval_request.thread_id,
    time.perf_counter() - start_time,
)

        # Check if another approval is required
        interrupts = result.get("__interrupt__", [])

        logger.info(
    "HITL EXECUTION COMPLETED | user_id=%s | thread_id=%s | decision=%s",
    current_user.id,
    approval_request.thread_id,
    "APPROVED" if approval_request.approved else "REJECTED",
)

        if interrupts:
            return AgentChatResponse(
                thread_id=approval_request.thread_id,
                status="approval_required",
                pending_approval=interrupts[0].value,
            )

        last_message = result["messages"][-1]

        if not isinstance(last_message, AIMessage):
            raise HTTPException(
                status_code=500,
                detail="Agent did not return a final response",
            )

        return AgentChatResponse(
            thread_id=approval_request.thread_id,
            status="completed",
            response=last_message.content,
        )

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Approval execution failed: {str(e)}",
        )