import asyncio
import selectors

from langchain_core.messages import HumanMessage
from app.agent.graph import graph


async def main():
    result = await graph.ainvoke(
        {
            "messages": [
                HumanMessage(
    content="Find all leads created in the last 7 days."
) 
            ]
        },
        config={
            "configurable": {
                "user_id": 1,
            }
        },
    )

    for message in result["messages"]:
        print(f"\n{message.type}: {message.content}")

if __name__ == "__main__":
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(
            selectors.SelectSelector()
        ),
    )
