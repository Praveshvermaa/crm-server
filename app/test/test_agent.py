
import asyncio
import selectors

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.agent.graph import graph


async def main():
    config = {
        "configurable": {
            "user_id": 3,
            "thread_id": "create-lead-test-5",
        }
    }

    result = await graph.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content=("Show me the complete details of lead ID 3.")
                )
            ]
        },
        config=config,
    )

    print("\nInitial graph result:")
    print(result)

    if result.get("__interrupt__"):
        decision = input(
            "\nApprove lead creation? (y/n): "
        ).strip().lower()

        result = await graph.ainvoke(
            Command(resume=decision == "y"),
            config=config,
        )

        print("\nResumed graph result:")
        print(result)


if __name__ == "__main__":
    asyncio.run(
        main(),
        loop_factory=lambda: asyncio.SelectorEventLoop(
            selectors.SelectSelector()
        ),
    )
