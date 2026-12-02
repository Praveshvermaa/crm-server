
from typing import TypedDict

from langgraph.graph import StateGraph, START
from langgraph.graph import MessagesState
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.agent.llm import llm_with_tools, tools


class CRMState(MessagesState):
    pass


async def call_llm(state: CRMState):
    response = await llm_with_tools.ainvoke(
        state["messages"]
    )

    return {"messages": [response]}


def build_graph(checkpointer: AsyncPostgresSaver):

    builder = StateGraph(CRMState)

    builder.add_node("llm", call_llm)
    builder.add_node("tools", ToolNode(tools))

    builder.add_edge(START, "llm")

    builder.add_conditional_edges(
        "llm",
        tools_condition,
    )

    builder.add_edge("tools", "llm")

    graph = builder.compile(
        checkpointer=checkpointer
    )

    return graph
 