from typing import TypedDict
from app.agent.llm import llm_with_tools
from langgraph.graph import StateGraph, START, END
from langgraph.graph import MessagesState
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import ToolNode, tools_condition
from app.tools.lead_tools import (
    search_leads,
    get_lead_details,
    get_lead_activities,
    search_followups,
)

class CRMState(MessagesState):
    pass



async def call_llm(state: CRMState):
    response = await llm_with_tools.ainvoke(state["messages"])

    return {
        "messages": [response]
    }

tool_node = ToolNode([
    search_leads,
    get_lead_details,
    get_lead_activities,
    search_followups,
])

builder = StateGraph(CRMState)

builder.add_node("llm", call_llm)
builder.add_node("tools", tool_node)

builder.add_edge(START, "llm")

builder.add_conditional_edges(
    "llm",
    tools_condition,
)

builder.add_edge("tools", "llm")

graph = builder.compile()